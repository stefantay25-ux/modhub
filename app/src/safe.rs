//! Keeping installs whole: one at a time in each place, picked up again if ModHub was closed partway,
//! and an old file that's still in use is remembered until it's really gone.
use crate::config::{data_dir, text};
use crate::files::{read_json, safe_filename, write_json};
use crate::install::{install, MANIFEST};
use crate::jobs::{self, Job};
use crate::{Res, UserError};
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::fs;
use std::path::Path;
use std::sync::{Condvar, Mutex, MutexGuard};
use std::thread::ThreadId;
use std::time::{Duration, Instant};

// ---- one at a time ----

static BUSY: Mutex<BTreeMap<String, (ThreadId, usize)>> = Mutex::new(BTreeMap::new());
static FREE: Condvar = Condvar::new();
fn busy() -> MutexGuard<'static, BTreeMap<String, (ThreadId, usize)>> {
    BUSY.lock().unwrap_or_else(|e| e.into_inner())
}

/// While this exists, nothing else changes that instance's files. The same piece of work may ask again.
pub struct Held(String);
impl Drop for Held {
    fn drop(&mut self) {
        let mut b = busy();
        if let Some(x) = b.get_mut(&self.0) {
            x.1 -= 1;
            if x.1 == 0 {
                b.remove(&self.0);
            }
        }
        FREE.notify_all();
    }
}
fn take(b: &mut BTreeMap<String, (ThreadId, usize)>, id: &str) -> Option<Held> {
    let me = std::thread::current().id();
    let x = b.entry(id.into()).or_insert((me, 0));
    (x.0 == me).then(|| { x.1 += 1; Held(id.into()) })
}
pub fn try_hold(id: &str) -> Res<Held> {
    take(&mut busy(), id).ok_or(UserError("ModHub is still working on this one. Try again in a moment.".into()))
}
pub fn hold(job: &Job, id: &str) -> Held {
    let mut b = busy();
    let mut told = false;
    loop {
        if let Some(h) = take(&mut b, id) {
            return h;
        }
        if !told {
            job.log("Waiting for the last change to this one to finish...");
            told = true;
        }
        b = FREE.wait(b).unwrap_or_else(|e| e.into_inner());
    }
}
/// Before ModHub closes: let anything that's being put in place finish.
pub fn settle(max: Duration, keep_waiting: impl Fn() -> bool) -> bool {
    let t = Instant::now();
    while !busy().is_empty() && t.elapsed() < max {
        if !keep_waiting() {
            return false;
        }
        std::thread::sleep(Duration::from_millis(100));
    }
    busy().is_empty() && keep_waiting()
}

// ---- old files that are still in use ----

const LATER: &str = ".modhub-cleanup.json";
pub fn leftovers(dir: &Path) -> Vec<String> {
    read_json(&dir.join(LATER)).and_then(|v| Some(v.as_array()?.iter().map(text).collect())).unwrap_or_default()
}
/// Delete one of ModHub's own files. If something still has it open, remember it and try again next time.
pub fn remove(dir: &Path, name: &str) -> bool {
    let p = dir.join(name);
    if fs::remove_file(&p).is_ok() || !p.exists() {
        return true;
    }
    let mut l = leftovers(dir);
    if !l.iter().any(|x| x == name) {
        l.push(name.into());
        let _ = write_json(&dir.join(LATER), &json!(l));
    }
    false
}
pub fn sweep(dir: &Path) {
    let l = leftovers(dir);
    if l.is_empty() {
        return;
    }
    let used = read_json(&dir.join(MANIFEST)).unwrap_or(Value::Null);
    let used = |n: &str| used.as_object().is_some_and(|m| m.values().any(|v| v == n));
    let left: Vec<String> = l.into_iter().filter(|n| safe_filename(n).is_ok_and(|s| s == *n) && !used(n) && dir.join(n).exists() && fs::remove_file(dir.join(n)).is_err()).collect();
    if left.is_empty() {
        let _ = fs::remove_file(dir.join(LATER));
    } else {
        let _ = write_json(&dir.join(LATER), &json!(left));
    }
}

// ---- installs that didn't get to finish ----

/// Only these are shown: left over from last time, or stopped by an error. An install that's simply running isn't one.
static SHOW: Mutex<BTreeMap<String, String>> = Mutex::new(BTreeMap::new());
static FILE: Mutex<()> = Mutex::new(());
fn show() -> MutexGuard<'static, BTreeMap<String, String>> {
    SHOW.lock().unwrap_or_else(|e| e.into_inner())
}
fn load() -> Map<String, Value> {
    read_json(&data_dir().join("unfinished.json")).and_then(|v| v.as_object().cloned()).unwrap_or_default()
}
fn edit(f: impl FnOnce(&mut Map<String, Value>)) {
    let _g = FILE.lock().unwrap_or_else(|e| e.into_inner());
    let (p, mut m) = (data_dir().join("unfinished.json"), load());
    f(&mut m);
    let _ = if m.is_empty() { fs::remove_file(p) } else { write_json(&p, &Value::Object(m)) };
}
pub fn begin(id: &str, name: &str, req: &Value, mods: &Path) {
    edit(|m| { m.insert(id.into(), json!({"name": name, "request": req, "dir": mods, "at": crate::files::now_iso()})); });
}
pub fn finished(id: &str) {
    edit(|m| { m.shift_remove(id); });
    show().remove(id);
}
pub fn failed(id: &str, why: &str) {
    if load().contains_key(id) {
        show().insert(id.into(), why.into());
    }
}
pub fn view() -> Value {
    let (m, s) = (load(), show().clone());
    let b = busy();
    json!(s.iter().filter_map(|(id, why)| Some(json!({"id": id, "name": m.get(id)?["name"], "working": b.contains_key(id), "error": why}))).collect::<Vec<_>>())
}
pub fn finish(id: &str) -> Res<Value> {
    let Some(x) = load().get(id).cloned() else { return Err(UserError("That one is already finished.".into())) };
    let id = id.to_string();
    Ok(jobs::start(move |j| install(j, &x["request"], false).inspect_err(|e| failed(&id, &e.0))))
}
/// At the start: what was cut off last time is finished now, once Minecraft is closed.
pub fn resume() {
    let old = load();
    for id in old.keys() {
        show().insert(id.clone(), String::new());
    }
    std::thread::sleep(Duration::from_secs(2)); // let the page open first
    for (id, x) in old {
        while crate::crash::minecraft_running() {
            std::thread::sleep(Duration::from_secs(20));
        }
        if !load().contains_key(&id) {
            continue; // finished, dismissed or removed in the meantime
        }
        if !Path::new(&text(&x["dir"])).is_dir() {
            finished(&id); // you deleted it: there's nothing to finish
            continue;
        }
        let j = Job::default();
        j.log(format!("ModHub was closed before {} was finished. Finishing it now...", text(&x["name"])));
        let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| install(&j, &x["request"], false))).unwrap_or(Err(UserError("Something went wrong. Try again.".into())));
        if let Err(e) = r {
            j.log(format!("Couldn't finish it: {e}"));
            failed(&id, &e.0);
        }
    }
}
