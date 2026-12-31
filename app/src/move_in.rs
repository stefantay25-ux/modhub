//! Coming from ModHub 4.9 or a 5.0 test version: taking over the library, and the way back.
use crate::app::log;
use crate::config::{cfg, data_dir, text};
use crate::files::*;
use crate::modrinth::list;
use crate::{err, version_tuple, Res, UserError, APP_VERSION};
use serde_json::{json, Map, Value};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{Duration, Instant};

/// Where 4.9 writes down how to reach it while it's open. ModHub 5 does the same, so either one finds the other.
fn note() -> PathBuf {
    data_dir().join("running.json")
}
fn ask(port: u64, token: &str, path: &str) -> Option<Value> {
    let r = here().post(&format!("http://127.0.0.1:{port}{path}")).timeout(Duration::from_secs(3)).set("X-Token", token).send_json(json!({})).ok()?;
    serde_json::from_str(&r.into_string().ok()?).ok()
}
/// This computer answers at once, or there's nobody there. (Windows would keep knocking for two seconds.)
pub fn here() -> ureq::Agent {
    ureq::AgentBuilder::new().timeout_connect(Duration::from_millis(300)).build()
}
/// An older ModHub that's open right now.
struct Older {
    port: u64,
    token: String,
    /// Only 4.9.13 can say whether it's in the middle of something.
    busy: Option<bool>,
}
fn older() -> Option<Older> {
    let n = read_json(&note())?;
    if n["five"] == true {
        return None;
    }
    let (port, token) = (n["port"].as_u64()?, text(&n["token"]));
    let p = ask(port, &token, "/api/ping")?;
    (p["app"] == "modhub").then(|| Older { port, token, busy: p["busy"].as_bool() })
}

/// One ModHub at a time: two would write over each other's changes. 4.9 uses the same lock.
/// The system lets go of it by itself when the program ends, however it ends.
static LOCK: std::sync::OnceLock<std::fs::File> = std::sync::OnceLock::new();
fn take_lock() -> bool {
    if LOCK.get().is_some() {
        return true;
    }
    let _ = std::fs::create_dir_all(data_dir());
    let Ok(f) = std::fs::OpenOptions::new().create(true).append(true).read(true).open(data_dir().join("running.lock")) else { return true }; // can't be made: go on, as 4.9 does
    match f.try_lock() {
        Ok(()) => { let _ = LOCK.set(f); true }
        Err(std::fs::TryLockError::WouldBlock) => false,
        Err(_) => true, // this disk has no locks
    }
}

pub enum Turn {
    /// This copy is the one that runs.
    Mine,
    /// Another ModHub 5 is open, at this port.
    Open(u16),
    /// An older one is open and has to finish first. The text says so.
    Later(&'static str),
}
pub fn my_turn(after_restart: bool, open: impl Fn() -> Option<u16>) -> Turn {
    let end = Instant::now() + Duration::from_secs(if after_restart { 25 } else { 12 });
    let mut asked = false;
    loop {
        let old = older();
        if old.is_none() && take_lock() {
            return Turn::Mine;
        }
        if !after_restart {
            if let Some(p) = open() {
                return Turn::Open(p);
            }
        }
        if let Some(o) = &old {
            if o.busy == Some(false) && !asked {
                log("An older ModHub is open. Asking it to close.");
                ask(o.port, &o.token, "/api/quit");
                asked = true;
            } else if !after_restart && !asked {
                return Turn::Later(if o.busy == Some(true) { "ModHub 4.9 is still putting mods in place." } else { "ModHub 4.9 is still open. Close it when you're done there." });
            }
        }
        if Instant::now() > end {
            if let Some(p) = open() {
                return Turn::Open(p);
            }
            return Turn::Later(if old.is_some() { "ModHub 4.9 is still open. Close it when you're done there." } else { "ModHub is still finishing up." });
        }
        std::thread::sleep(Duration::from_millis(150));
    }
}
/// While waiting: has the other one gone?
pub fn free_now() -> bool {
    match older() {
        Some(o) => {
            if o.busy == Some(false) {
                ask(o.port, &o.token, "/api/quit");
            }
            false
        }
        None => take_lock(),
    }
}

/// A newer ModHub 5 may be set up on this computer already. An old download opens that one instead.
pub fn newer_here() -> Option<PathBuf> {
    let c = read_json(&data_dir().join("config.json"))?;
    let (p, v) = (PathBuf::from(text(&c["five"]["path"])), text(&c["five"]["version"]));
    (c["five"]["ok"] == true && c["five"]["tries"].as_u64().unwrap_or(0) == 0 && version_tuple(&v) > version_tuple(APP_VERSION) && p.is_file() && Some(&p) != crate::me().ok().as_ref()).then_some(p)
}
pub fn running(port: u16, token: &str) {
    let _ = write_atomic(&note(), json!({"port": port, "token": token, "pid": std::process::id(), "five": true}).to_string().as_bytes(), true);
}
pub fn not_running() {
    if read_json(&note()).is_some_and(|n| n["pid"] == std::process::id()) {
        let _ = std::fs::remove_file(note());
    }
}

/// The first time ModHub 5 opens a 4.9 library, it keeps a copy of it as it was.
pub fn first_time() {
    let (d, keep) = (data_dir(), data_dir().join("backups").join("before-5.0"));
    let c = read_json(&d.join("config.json"));
    let new_here = c.as_ref().is_none_or(|c| !c["since_5"].is_string());
    if !new_here {
        return;
    }
    if c.is_some() {
        if let Err(e) = copy_whole(&d.join("config.json"), &keep.join("config.json")).and_then(|_| if d.join("covers").is_dir() { copy_dir(&d.join("covers"), &keep.join("covers")) } else { Ok(()) }) {
            log(&format!("Couldn't keep a copy of the 4.9 library: {e}"));
        }
        #[cfg(unix)]
        let _ = std::fs::set_permissions(keep.join("config.json"), std::os::unix::fs::PermissionsExt::from_mode(0o600));
    }
    let beta = home().join(".modhub-beta-massive");
    let b = if std::env::var_os("MODHUB_DATA").is_some() { None } else { read_json(&beta.join("config.json")).filter(Value::is_object) };
    let mut g = cfg();
    if let Some(b) = b {
        // file names and folders inside it point at the test version's folder: they move along
        let (from, to) = (beta.to_string_lossy().into_owned(), d.to_string_lossy().into_owned());
        let q = |s: &str| { let j = json!(s).to_string(); j[1..j.len() - 1].to_string() };
        let b = serde_json::from_str(&b.to_string().replace(&q(&from), &q(&to))).unwrap_or(b);
        for s in ["files", "covers", "ports", "timemachine", "world-backups", "config-backups", "sync-backups"] {
            if let Err(e) = add_missing(&beta.join(s), &d.join(s)) {
                log(&format!("Couldn't bring all of {s} along from the test version: {e}"));
            }
        }
        let n = bring_beta(&mut g.0, &b, c.is_none());
        log(&format!("Brought {n} modpacks along from the 5.0 test version."));
    }
    g.0["since_5"] = json!(now_iso());
    let _ = g.save();
}
/// Copy what isn't there yet. Nothing that's there already is changed.
fn add_missing(from: &Path, to: &Path) -> std::io::Result<()> {
    if !from.is_dir() {
        return Ok(());
    }
    std::fs::create_dir_all(to)?;
    for e in std::fs::read_dir(from)?.flatten() {
        let t = to.join(e.file_name());
        if !t.exists() {
            if e.path().is_dir() { copy_dir(&e.path(), &t)? } else { copy_whole(&e.path(), &t)? }
        }
    }
    Ok(())
}
/// What you made in a test version joins your library. A modpack you have in both, but different, comes in next to yours.
pub fn bring_beta(c: &mut Value, b: &Value, only: bool) -> usize {
    if only {
        // nothing from 4.9 here: the test version's library is the library
        let keep: Map<String, Value> = b.as_object().unwrap().iter().filter(|(k, _)| !["native_broken", "app_switch", "update_last_check", "just_updated"].contains(&k.as_str())).map(|(k, v)| (k.clone(), v.clone())).collect();
        *c = Value::Object(keep);
        return c["loadouts"].as_object().map_or(0, Map::len);
    }
    let ids = |l: &Value| { let mut v: Vec<String> = list(&l["favorites"]).iter().map(|f| format!("{}:{}", text(&f["source"]), text(&f["id"]))).collect(); v.sort(); v };
    let mut moved = Map::new();
    let mut n = 0;
    for (id, l) in b["loadouts"].as_object().into_iter().flatten() {
        let mine = &c["loadouts"][id];
        if mine.is_object() && ids(mine) == ids(l) || ids(l).is_empty() {
            continue;
        }
        let mut l = l.clone();
        let mut to = id.clone();
        if mine.is_object() {
            to = crate::new_id()[..12].to_string();
            l["name"] = json!(format!("{} (from the beta)", text(&l["name"]).chars().take(28).collect::<String>()));
            moved.insert(id.clone(), json!(to));
        }
        c["loadouts"][&to] = l;
        n += 1;
    }
    let mut ins = list(&c["installs"]).to_vec();
    for r in list(&b["installs"]) {
        let mut r = r.clone();
        if let Some(to) = moved.get(&text(&r["loadout"])) {
            r["loadout"] = to.clone();
            r["loadout_name"] = c["loadouts"][text(to).as_str()]["name"].clone();
        }
        // the same place was used by both: whoever installed last knows what's in it
        match ins.iter().position(|x| x["id"] == r["id"]) {
            Some(i) if text(&ins[i]["updated"]) < text(&r["updated"]) => ins[i] = r,
            Some(_) => {}
            None => ins.push(r),
        }
    }
    c["installs"] = json!(ins);
    for k in ["ports", "watch"] {
        for (id, v) in b[k].as_object().into_iter().flatten() {
            if c[k][id].is_null() {
                if !c[k].is_object() { c[k] = json!({}) }
                c[k][id] = v.clone();
            }
        }
    }
    if c["gemini"].is_null() && !b["gemini"].is_null() {
        c["gemini"] = b["gemini"].clone();
    }
    n
}

/// The page is up, so it works here: older copies open this one from now on, and shortcuts to them lead here.
pub fn settled() {
    static ONCE: std::sync::Once = std::sync::Once::new();
    ONCE.call_once(|| {
        std::thread::spawn(settle_in);
    });
}
fn settle_in() {
    let Ok(me) = crate::me() else { return };
    if me.components().any(|c| c.as_os_str() == "target") && std::env::var_os("MODHUB_SETTLE").is_none() {
        return; // being worked on
    }
    let exe = crate::app::lasting_copy().unwrap_or(me);
    {
        let mut g = cfg();
        if crate::app::LEAVING.load(std::sync::atomic::Ordering::SeqCst) {
            return;
        }
        let f = g.0["five"].clone();
        if f["ok"] == true && f["path"] == json!(exe) && f["version"] == APP_VERSION && f["tries"].as_u64().unwrap_or(0) == 0 && g.0["stay_on_4"].is_null() {
            return;
        }
        let mut n = json!({"version": APP_VERSION, "path": exe, "ok": true});
        if f["old"].is_array() {
            n["old"] = f["old"].clone();
        }
        if cfg!(windows) {
            // a modhub.py that hands over to "the app" finds this one. What was there before comes back if you go back to 4.9
            let was = &g.0["app_switch"];
            n["was_switch"] = if was["path"] == json!(exe) { f["was_switch"].clone() } else { was.clone() };
            g.0["app_switch"] = json!({"path": exe, "ok": true});
        }
        g.0["five"] = n;
        g.0.as_object_mut().unwrap().shift_remove("stay_on_4");
        let _ = g.save();
    }
    if let Err(e) = crate::app::point_shortcuts(&[exe.to_string_lossy().into_owned()]) {
        log(&format!("Couldn't update the shortcuts: {}", e.0));
    }
}

/// How to start the 4.9 this came from, if it's still here.
fn old_command() -> Option<Vec<String>> {
    let v: Vec<String> = list(&cfg().0["five"]["old"]).iter().map(text).collect();
    (!v.is_empty() && v.iter().all(|p| Path::new(p).is_file())).then_some(v)
}
pub fn can_go_back() -> bool {
    old_command().is_some()
}
pub fn go_back() -> Res<Value> {
    let Some(v) = old_command() else { return err("There's no earlier version to go back to.") };
    if crate::jobs::busy() {
        return err("Wait until ModHub has finished what it's doing, then try again.");
    }
    {
        let mut g = cfg();
        g.0["stay_on_4"] = json!(true);
        let was = g.0["five"]["was_switch"].clone();
        let o = g.0.as_object_mut().unwrap();
        o.shift_remove("just_updated");
        o.shift_remove("app_switch");
        if was.is_object() {
            o.insert("app_switch".into(), was);
        }
        g.save()?;
    }
    let _ = crate::app::point_shortcuts(&v);
    std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(1000));
        crate::safe::settle(crate::app::WAIT, || true);
        let headless = std::env::args().any(|a| a == "--no-browser");
        let mut c = Command::new(&v[0]);
        c.args(&v[1..]).args(headless.then_some("--no-browser")).arg("--after-restart").current_dir(home());
        if let Err(e) = c.spawn() {
            log(&format!("ModHub 4.9 couldn't start: {e}"));
        }
        crate::app::shutdown()
    });
    Ok(json!({"restarting": true}))
}

impl From<serde_json::Error> for UserError {
    fn from(e: serde_json::Error) -> Self {
        UserError(e.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn beta_joins_without_losing_anything() {
        let f = |id: &str| json!({"source": "modrinth", "id": id});
        let mut c = json!({"loadouts": {"a": {"name": "A", "favorites": [f("1")]}, "b": {"name": "B", "favorites": [f("2")]}}, "active_loadout": "a", "installs": [{"id": "x", "loadout": "a", "updated": "2026-01-02"}, {"id": "y", "loadout": "b", "updated": "2026-01-09"}]});
        let b = json!({"loadouts": {"a": {"name": "A", "favorites": [f("1"), f("3")]}, "b": {"name": "B", "favorites": [f("2")]}, "n": {"name": "New", "favorites": [f("4")]}, "e": {"name": "Empty", "favorites": []}},
            "installs": [{"id": "x", "loadout": "a", "updated": "2026-01-05"}, {"id": "y", "loadout": "b", "updated": "2026-01-03"}, {"id": "z", "loadout": "n", "updated": "2026-01-03"}], "gemini": {"key": "k"}});
        assert_eq!(bring_beta(&mut c, &b, false), 2);
        assert_eq!(c["loadouts"]["a"]["favorites"], json!([f("1")]));
        let new = text(&c["installs"][0]["loadout"]);
        assert_eq!((c["loadouts"][&new]["name"].as_str(), list(&c["loadouts"][&new]["favorites"]).len()), (Some("A (from the beta)"), 2));
        assert_eq!((c["installs"][1]["updated"].as_str(), list(&c["installs"]).len(), c["gemini"]["key"].as_str()), (Some("2026-01-09"), 3, Some("k")));
        assert_eq!(c["loadouts"].as_object().unwrap().len(), 4);
        let mut e = json!({"loadouts": {"main": {"name": "My mods", "favorites": []}}});
        assert_eq!(bring_beta(&mut e, &b, true), 4);
        assert_eq!(e["loadouts"], b["loadouts"]);
    }
}
