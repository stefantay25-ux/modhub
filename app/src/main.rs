//! ModHub: all your Minecraft mods in one place.
#![recursion_limit = "256"]
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
mod api;
mod app;
mod care;
mod classes;
mod compat;
mod config;
mod covers;
mod crash;
mod files;
mod install;
mod jobs;
mod launchers;
mod library;
mod modrinth;
mod move_in;
mod net;
mod outside;
mod porting;
mod safe;
mod server;
mod share;
mod tweaks;

use std::fmt;
use std::sync::atomic::{AtomicUsize, Ordering};

pub const APP_VERSION: &str = "5.2.0";
pub const APP_NAME: &str = "ModHub";
pub const REPO: &str = "stefantay25-ux/modhub";
pub const LOADERS: [&str; 4] = ["fabric", "quilt", "forge", "neoforge"];

/// An error with a message meant for the person using ModHub.
#[derive(Debug)]
pub struct UserError(pub String);
impl fmt::Display for UserError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str(&self.0)
    }
}
impl std::error::Error for UserError {}
impl From<std::io::Error> for UserError {
    fn from(e: std::io::Error) -> Self {
        UserError(format!("Couldn't read or write a file. ({e})"))
    }
}
pub type Res<T> = Result<T, UserError>;
pub fn err<T>(s: impl Into<String>) -> Res<T> {
    Err(UserError(s.into()))
}

pub fn loader_name(l: &str) -> &str {
    match l {
        "fabric" => "Fabric",
        "quilt" => "Quilt",
        "forge" => "Forge",
        "neoforge" => "NeoForge",
        o => o,
    }
}

/// 4.2.1 < 4.3-beta.1 < 4.3-beta.2 < 4.3 < 4.3.1
pub fn version_tuple(v: &str) -> ([u64; 4], u8, u64) {
    let mut core = [0; 4];
    let n = |s: &str| s.parse().unwrap_or(0);
    let Some(m) = re!(r"(?i)^\s*(\d+(?:\.\d+)*)(?:[-. ]?(beta|b)[-. ]?(\d+)?)?").captures(v) else {
        for (c, d) in core.iter_mut().zip(re!(r"\d+").find_iter(v)) {
            *c = n(d.as_str());
        }
        return (core, 1, 0);
    };
    for (c, d) in core.iter_mut().zip(m[1].split('.')) {
        *c = n(d);
    }
    if m.get(2).is_some() { (core, 0, m.get(3).map(|x| n(x.as_str())).unwrap_or(0)) } else { (core, 1, 0) }
}

pub fn new_id() -> String {
    format!("{:032x}", rand::random::<u128>())
}

/// Do something to every item, several at a time, keeping the answers in order.
pub fn pmap<T: Sync, R: Send>(items: &[T], at_once: usize, f: impl Fn(&T) -> R + Sync) -> Vec<R> {
    let next = AtomicUsize::new(0);
    let mut out: Vec<Option<R>> = items.iter().map(|_| None).collect();
    std::thread::scope(|s| {
        let hs: Vec<_> = (0..at_once.min(items.len())).map(|_| s.spawn(|| {
            let mut mine = vec![];
            loop {
                let i = next.fetch_add(1, Ordering::Relaxed);
                let Some(it) = items.get(i) else { return mine };
                mine.push((i, f(it)));
            }
        })).collect();
        for h in hs {
            for (i, r) in h.join().unwrap_or_else(|e| std::panic::resume_unwind(e)) {
                out[i] = Some(r);
            }
        }
    });
    out.into_iter().map(Option::unwrap).collect()
}

/// This app's own file, as it was when it started: an update moves it aside while it's running.
pub fn me() -> std::io::Result<std::path::PathBuf> {
    static ME: std::sync::OnceLock<Option<std::path::PathBuf>> = std::sync::OnceLock::new();
    ME.get_or_init(|| std::env::current_exe().ok()).clone().ok_or_else(|| std::io::Error::other("ModHub can't tell where it is"))
}

pub fn started() -> std::time::Instant {
    static T: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
    *T.get_or_init(std::time::Instant::now)
}

fn main() {
    started();
    let _ = me();
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--version" || a == "--self-test") {
        println!("ModHub {APP_VERSION}");
        return;
    }
    server::run(!args.iter().any(|a| a == "--no-browser"), share::code_from_args(&args));
}
