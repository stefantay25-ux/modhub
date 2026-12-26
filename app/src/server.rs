//! The small web server behind ModHub's window. Only this computer can reach it, and only ModHub's own page is answered.
use crate::config::{cfg, data_dir};
use crate::files::write_atomic;
use crate::{api, covers, share, UserError};
use base64::Engine;
use serde_json::{json, Value};
use std::io::Read;
use std::sync::{Arc, OnceLock};
use tiny_http::{Header, Method, Request, Response, Server};

const PAGE: &str = include_str!("../ui/index.html");
const ICON: &[u8] = include_bytes!("../ui/icon.png");
const CSP: &str = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; \
connect-src 'self'; media-src 'none'; object-src 'none'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";

fn token() -> &'static str {
    static T: OnceLock<String> = OnceLock::new();
    T.get_or_init(|| {
        let f = data_dir().join("session-key");
        if let Some(k) = std::fs::read_to_string(&f).ok().map(|k| k.trim().to_string()).filter(|k| crate::re!(r"^[A-Za-z0-9_-]{32}$").is_match(k)) {
            return k;
        }
        let k = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(rand::random::<[u8; 24]>());
        let _ = write_atomic(&f, k.as_bytes(), true);
        k
    })
}

pub fn same(a: &str, b: &str) -> bool {
    a.len() == b.len() && a.bytes().zip(b.bytes()).fold(0, |x, (a, b)| x | (a ^ b)) == 0
}

fn head(r: &Request, name: &str) -> Option<String> {
    r.headers().iter().find(|h| h.field.as_str().as_str().eq_ignore_ascii_case(name)).map(|h| h.value.as_str().to_string())
}

fn send(r: Request, code: u16, body: Vec<u8>, ctype: &str, more: &[(&str, &str)]) {
    let mut resp = Response::from_data(body).with_status_code(code);
    let base = [("Content-Type", ctype), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                ("X-Frame-Options", "DENY"), ("Cross-Origin-Opener-Policy", "same-origin"), ("Cross-Origin-Resource-Policy", "same-origin")];
    for (k, v) in base.iter().chain(more) {
        resp.add_header(Header::from_bytes(k.as_bytes(), v.as_bytes()).unwrap());
    }
    if ctype.starts_with("text/html") {
        resp.add_header(Header::from_bytes(&b"Content-Security-Policy"[..], CSP.as_bytes()).unwrap());
    }
    let _ = r.respond(resp);
}
fn send_json(r: Request, code: u16, v: Value) {
    send(r, code, v.to_string().into_bytes(), "application/json", &[]);
}

fn page() -> String {
    let t = api::theme_of(&cfg().0);
    let s = |k: &str| t[k].as_str().unwrap_or("").to_string();
    let mut css = format!("--bgk:{:.2};--ui-zoom:{:.2}", t["strength"].as_f64().unwrap_or(55.0) / 100.0, s("size").parse::<f64>().unwrap_or(100.0) / 100.0);
    if s("accent") == "custom" {
        let h = s("custom");
        let c: Vec<f64> = (0..3).map(|i| u8::from_str_radix(&h[1 + i * 2..3 + i * 2], 16).unwrap_or(0) as f64).collect();
        let mix = |w: f64, k: f64| c.iter().map(|c| (c + (w - c) * k).round_ties_even().to_string()).collect::<Vec<_>>().join(" ");
        css += &format!(";--acc:{};--acc2:{};--acc3:{}", mix(0.0, 0.0), mix(255.0, 0.18), mix(0.0, 0.28));
    }
    let attrs = [("pref", "mode"), ("accent", "accent"), ("bg", "bg"), ("dir", "dir"), ("radius", "radius"), ("side", "side"), ("motion", "motion"), ("font", "font"), ("contrast", "contrast"), ("vision", "vision")]
        .iter().map(|(a, k)| format!("data-{a}=\"{}\"", s(k))).collect::<Vec<_>>().join(" ");
    PAGE.replacen("/*__NEW_CSS__*/", include_str!("../ui/new.css"), 1).replacen("/*__LANG_JS__*/", include_str!("../ui/lang.js"), 1).replacen("/*__NEW_JS__*/", include_str!("../ui/new.js"), 1).replace("__TOKEN__", token()).replacen("<html lang=\"en\">", &format!("<html lang=\"en\" {attrs} style=\"{css}\">"), 1)
}

pub fn unquote(s: &str) -> String {
    let b = s.as_bytes();
    let (mut out, mut i) = (vec![], 0);
    while i < b.len() {
        let hex = (b[i] == b'%').then(|| b.get(i + 1..i + 3)).flatten().and_then(|h| u8::from_str_radix(std::str::from_utf8(h).ok()?, 16).ok());
        out.push(hex.unwrap_or(if b[i] == b'+' { b' ' } else { b[i] }));
        i += if hex.is_some() { 3 } else { 1 };
    }
    String::from_utf8_lossy(&out).into_owned()
}

fn upload(r: &mut Request, path: &str, q: &str) -> crate::Res<Value> {
    let n = r.body_length().unwrap_or(0) as u64;
    if n == 0 || n > 300_000_000 {
        return crate::err("That file is empty or too big.");
    }
    let name = crate::files::safe_filename(&unquote(&head(r, "X-Filename").unwrap_or("file.jar".into()).replace('+', "%2B")))?;
    let low = name.to_lowercase();
    let Some(ext) = ["jar", "zip", "mrpack", "modhub"].iter().find(|e| low.ends_with(&format!(".{e}"))) else {
        return crate::err(format!("{name} isn't a mod (.jar), resource pack (.zip) or modpack (.mrpack)."));
    };
    std::fs::create_dir_all(data_dir())?;
    let mut t = tempfile::Builder::new().suffix(&format!(".{ext}")).tempfile_in(data_dir())?;
    if std::io::copy(&mut r.as_reader().take(n), &mut t)? != n {
        return crate::err("That file didn't arrive whole. Try again.");
    }
    let arg = |k: &str| q.split('&').filter_map(|p| p.split_once('=')).find(|x| x.0 == k).map(|x| unquote(x.1)).filter(|v| !v.is_empty());
    api::upload(t.path(), &name, arg("version"), arg("item"), path.ends_with("restore"))
}

fn handle(mut r: Request, port: u16) {
    let host_ok = head(&r, "Host").is_some_and(|h| matches!(h.split(':').next(), Some("127.0.0.1" | "localhost")));
    let url = r.url().to_string();
    let (path, q) = url.split_once('?').unwrap_or((&url, ""));
    if !host_ok {
        return send_json(r, 403, json!({"error": "forbidden"}));
    }
    match r.method() {
        Method::Get => {
            if path == "/icon.png" {
                return send(r, 200, ICON.to_vec(), "image/png", &[]);
            }
            if let Some(id) = crate::re!(r"^/cover/([A-Za-z0-9_-]{1,64})\.png$").captures(path).map(|c| c[1].to_string()) {
                return send(r, 200, covers::cover(&id), "image/png", &[]);
            }
            if path == "/cover-preview.png" {
                let v: serde_json::Map<String, Value> = q.split('&').filter_map(|p| p.split_once('=')).map(|(k, v)| (k.to_string(), json!(unquote(v)))).collect();
                return send(r, 200, covers::preview(Value::Object(v)), "image/png", &[]);
            }
            if path == "/" {
                let given = q.split('&').find_map(|p| p.strip_prefix("t=")).unwrap_or("");
                if same(given, token()) {
                    crate::app::page_opened();
                    return send(r, 200, page().into_bytes(), "text/html; charset=utf-8", &[]);
                }
                // only navigations the browser itself started get the key; websites can't fake this header
                if head(&r, "Sec-Fetch-Site").as_deref() == Some("none") && head(&r, "Sec-Fetch-Mode").as_deref() == Some("navigate") {
                    return send(r, 302, vec![], "text/plain", &[("Location", &format!("/?t={}", token()))]);
                }
                return send(r, 403, b"This ModHub window is out of date. Close it and open ModHub again.".to_vec(), "text/plain", &[]);
            }
            send_json(r, 404, json!({"error": "not found"}))
        }
        Method::Post => {
            let origin_ok = head(&r, "Origin").is_none_or(|o| o == format!("http://127.0.0.1:{port}") || o == format!("http://localhost:{port}"));
            if !origin_ok || !head(&r, "X-Token").is_some_and(|t| same(&t, token())) {
                return send_json(r, 403, json!({"error": "forbidden"}));
            }
            if path == "/api/local/upload" || path == "/api/backup/restore" {
                return match upload(&mut r, path, q) {
                    Ok(v) => send_json(r, 200, v),
                    Err(e) => send_json(r, 400, json!({"error": e.0})),
                };
            }
            let mut b = vec![];
            if r.as_reader().take(2_000_001).read_to_end(&mut b).is_err() {
                return send_json(r, 400, json!({"error": "Bad request."}));
            }
            if b.len() > 2_000_000 {
                return send_json(r, 413, json!({"error": "Request too big."}));
            }
            let body = if b.is_empty() { Some(json!({})) } else { serde_json::from_slice(&b).ok().filter(Value::is_object) };
            let got = match body {
                None => Err(UserError("Bad request.".into())),
                Some(body) => std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| api::call(path, &body)))
                    .unwrap_or_else(|_| Err(UserError("Something went wrong. Try again.".into()))),
            };
            match got {
                Ok(v) => send_json(r, 200, v),
                Err(e) => send_json(r, 400, json!({"error": e.0})),
            }
        }
        _ => send_json(r, 405, json!({"error": "not allowed"})),
    }
}

/// The copy that's already open, if there is one. Two at once would write over each other's changes.
fn running() -> Option<u16> {
    let port: u16 = std::fs::read_to_string(data_dir().join("port")).ok()?.trim().parse().ok()?;
    let r = crate::move_in::here().post(&format!("http://127.0.0.1:{port}/api/ping")).timeout(std::time::Duration::from_secs(2)).set("X-Token", token()).send_string("{}").ok()?;
    let v: Value = serde_json::from_str(&r.into_string().ok()?).ok()?;
    (v["app"] == "modhub").then_some(port)
}

/// Another ModHub 5 is open: hand it the link, and bring it to the front.
fn show(port: u16, open: bool, code: Option<String>) {
    println!("ModHub is already open.");
    let tell = |p: &str, v: Value| crate::move_in::here().post(&format!("http://127.0.0.1:{port}{p}")).timeout(std::time::Duration::from_secs(3)).set("X-Token", token()).send_json(v).ok()?.into_json::<Value>().ok();
    if let Some(c) = code {
        tell("/api/share/incoming", json!({ "code": c }));
    }
    let there = tell("/api/focus", json!({})).is_some_and(|v| v["focused"] == true);
    if open && !there {
        crate::files::open_url(&format!("http://127.0.0.1:{port}/?t={}", token()));
    }
}

/// An older ModHub is still open. This says so in a small window, and carries on by itself once that one is closed.
fn waiting(why: &'static str, open: bool) {
    crate::app::log(why);
    // the other one is gone: carry on. If another ModHub 5 got there first, that's the one to look at
    let wait = move || loop {
        if let Some(port) = running() {
            crate::app::close_waiting();
            show(port, open, None);
            std::process::exit(0);
        }
        if crate::move_in::free_now() {
            crate::app::start_again();
        }
        std::thread::sleep(std::time::Duration::from_millis(600));
    };
    if !open {
        return wait();
    }
    let Ok(srv) = Server::http(("127.0.0.1", 0)) else { return };
    let url = format!("http://127.0.0.1:{}/", srv.server_addr().to_ip().map_or(0, |a| a.port()));
    std::thread::spawn(wait);
    crate::app::WAITING.store(true, std::sync::atomic::Ordering::SeqCst);
    std::thread::spawn(move || for r in srv.incoming_requests() {
        let page = include_str!("../ui/wait.html").replace("__WHY__", why);
        send(r, 200, page.into_bytes(), "text/html; charset=utf-8", &[]);
    });
    crate::app::window(url);
}

pub fn run(open: bool, code: Option<String>) {
    if let Some(port) = running() {
        return show(port, open, code);
    }
    if let Some(newer) = crate::move_in::newer_here() {
        crate::app::log("A newer ModHub is set up here. Opening that one.");
        if std::process::Command::new(newer).args(std::env::args().skip(1)).spawn().is_ok() {
            return;
        }
    }
    match crate::move_in::my_turn(std::env::args().any(|a| a == "--after-restart"), running) {
        crate::move_in::Turn::Mine => {}
        crate::move_in::Turn::Open(port) => return show(port, open, code),
        crate::move_in::Turn::Later(why) => return waiting(why, open),
    }
    crate::move_in::first_time();
    crate::app::check_last_update();
    let want: u16 = std::env::var("MODHUB_PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(0);
    let srv = match Server::http(("127.0.0.1", want)) {
        Ok(s) => Arc::new(s),
        Err(e) => {
            eprintln!("ModHub couldn't start: {e}");
            std::process::exit(1);
        }
    };
    let port = srv.server_addr().to_ip().map(|a| a.port()).unwrap_or(want);
    let url = format!("http://127.0.0.1:{port}/?t={}", token());
    crate::app::log(&format!("ModHub {} is running", crate::APP_VERSION));
    println!("{url}");
    crate::app::MY_PORT.store(port, std::sync::atomic::Ordering::SeqCst);
    let _ = write_atomic(&data_dir().join("port"), port.to_string().as_bytes(), true);
    crate::move_in::running(port, token());
    std::thread::spawn(api::background);
    if let Some(c) = code {
        share::incoming(&c);
    }
    let serve = move || for r in srv.incoming_requests() {
        std::thread::spawn(move || handle(r, port));
    };
    if open {
        // a window has to run on the main thread, so the server moves to one of its own
        std::thread::spawn(serve);
        crate::app::window(url);
    } else {
        serve();
    }
}
