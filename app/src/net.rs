//! Talking to the internet: JSON requests with retries, and downloads that are checked before they're kept.
use crate::{Res, UserError, APP_VERSION};
use serde_json::Value;
use sha1::{Digest, Sha1};
use std::io::{Read, Write};
use std::path::Path;
use std::sync::OnceLock;
use std::time::Duration;

pub const MODRINTH: &str = "https://api.modrinth.com/v2";

fn agent() -> &'static ureq::Agent {
    static A: OnceLock<ureq::Agent> = OnceLock::new();
    A.get_or_init(|| {
        ureq::AgentBuilder::new()
            .timeout_connect(Duration::from_secs(15))
            .timeout_read(Duration::from_secs(60))
            .user_agent(&format!("modhub/{APP_VERSION} (personal mod manager)"))
            .build()
    })
}

/// Tests point every address at a local stand-in server. Release builds don't contain this.
#[cfg(debug_assertions)]
fn route(url: &str) -> String {
    match std::env::var("MODHUB_TEST_NET") {
        Ok(base) => format!("{base}/{}", url.trim_start_matches("https://")),
        Err(_) => url.to_string(),
    }
}
#[cfg(not(debug_assertions))]
fn route(url: &str) -> String {
    url.to_string()
}

fn host(url: &str) -> &str {
    url.split("://").nth(1).unwrap_or(url).split('/').next().unwrap_or(url)
}

/// Ask for JSON. A 404 is `Null`; busy servers and dropped connections are tried again.
pub fn json(method: &str, url: &str, body: Option<&Value>) -> Res<Value> {
    json_tries(method, url, body, 4)
}

pub fn json_tries(method: &str, url: &str, body: Option<&Value>, tries: u32) -> Res<Value> {
    let mut last = String::new();
    for attempt in 0..tries {
        let req = agent().request(method, &route(url)).set("Accept", "application/json");
        // GitHub's test machines share one small allowance. Release builds don't contain this.
        #[cfg(debug_assertions)]
        let req = match std::env::var("MODHUB_TEST_GITHUB") {
            Ok(t) if url.starts_with("https://api.github.com/") => req.set("Authorization", &format!("Bearer {t}")),
            _ => req,
        };
        let got = match body {
            Some(b) => req.send_json(b),
            None => req.call(),
        };
        let wait = match got {
            Ok(r) => {
                let mut text = String::new();
                match r.into_reader().take(64_000_000).read_to_string(&mut text) {
                    Ok(_) if text.is_empty() => return Ok(Value::Null),
                    Ok(_) => return serde_json::from_str(&text).map_err(|e| UserError(format!("{} sent something ModHub couldn't read. ({e})", host(url)))),
                    Err(e) => {
                        last = e.to_string();
                        1 << attempt
                    }
                }
            }
            Err(ureq::Error::Status(404, _)) => return Ok(Value::Null),
            Err(ureq::Error::Status(code, r)) if code == 429 || code >= 500 => {
                last = format!("error {code}");
                r.header("X-Ratelimit-Reset").and_then(|v| v.parse::<u64>().ok()).unwrap_or(1 << attempt).clamp(1, 60)
            }
            Err(ureq::Error::Status(code, _)) => return Err(UserError(format!("{} answered with error {code}.", host(url)))),
            Err(e) => {
                last = e.to_string();
                1 << attempt
            }
        };
        if attempt + 1 < tries {
            std::thread::sleep(Duration::from_secs(wait));
        }
    }
    Err(UserError(format!("Couldn't reach {} - check your internet. ({last})", host(url))))
}

pub fn get(url: &str) -> Res<Value> {
    json("GET", url, None)
}

pub fn enc(s: &str) -> String {
    let mut out = String::new();
    for b in s.bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => out.push(b as char),
            _ => out.push_str(&format!("%{b:02X}")),
        }
    }
    out
}

pub fn query(pairs: &[(&str, String)]) -> String {
    pairs.iter().map(|(k, v)| format!("{k}={}", enc(v))).collect::<Vec<_>>().join("&")
}

/// Download with retries. The file only appears under its real name once it's complete and its hash matches.
pub fn download(url: &str, dest: &Path, sha1: Option<&str>) -> Res<()> {
    if !url.starts_with("https://") {
        return Err(UserError("Refused to download over an insecure connection.".into()));
    }
    let mut last = String::new();
    for n in 0..3u32 {
        match download_once(url, dest, sha1) {
            Ok(()) => return Ok(()),
            Err(e) => last = e.to_string(),
        }
        if n < 2 {
            std::thread::sleep(Duration::from_millis(1500 * (n as u64 + 1)));
        }
    }
    Err(UserError(last))
}

fn download_once(url: &str, dest: &Path, sha1: Option<&str>) -> Result<(), Box<dyn std::error::Error>> {
    let r = agent().get(&route(url)).call()?;
    let expected_len = r.header("Content-Length").and_then(|v| v.parse::<u64>().ok());
    let mut tmp = tempfile::Builder::new().suffix(".part").tempfile_in(dest.parent().ok_or("no folder")?)?;
    let (mut h, mut buf, mut body, mut total) = (Sha1::new(), vec![0u8; 1 << 16], r.into_reader(), 0u64);
    loop {
        let n = body.read(&mut buf)?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
        tmp.write_all(&buf[..n])?;
        total += n as u64;
    }
    if expected_len.is_some_and(|l| l != total) {
        return Err("the download was cut off".into());
    }
    if sha1.is_some_and(|want| !want.eq_ignore_ascii_case(&hex(&h.finalize()))) {
        return Err("file failed its hash check".into());
    }
    crate::files::readable(tmp.path());
    tmp.persist(dest)?;
    Ok(())
}

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
