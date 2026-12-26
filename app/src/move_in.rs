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
    let r = ureq::post(&format!("http://127.0.0.1:{port}{path}")).timeout(Duration::from_secs(3)).set("X-Token", token).send_json(json!({})).ok()?;
    serde_json::from_str(&r.into_string().ok()?).ok()
}
/// An older ModHub that's open right now: (port, key, version).
fn older() -> Option<(u64, String, String)> {
    let n = read_json(&note())?;
    let (port, token) = (n["port"].as_u64()?, text(&n["token"]));
    if ask(port, &token, "/api/ping")?["app"] != "modhub" {
        return None;
    }
    let v = text(&ask(port, &token, "/api/state")?["version"]);
    (version_tuple(&v) < version_tuple("5.0-beta.1")).then_some((port, token, v))
}

/// Two ModHubs at once would write over each other's changes, so an older one that's open is asked to close first.
pub fn take_over(after_restart: bool) -> Res<()> {
    let end = Instant::now() + Duration::from_secs(if after_restart { 20 } else { 0 });
    while Instant::now() < end && note().exists() && older().is_some() {
        std::thread::sleep(Duration::from_millis(250));
    }
    let Some((port, token, v)) = older() else { return Ok(()) };
    log(&format!("ModHub {v} is open. Asking it to close."));
    ask(port, &token, "/api/quit");
    let end = Instant::now() + Duration::from_secs(20);
    while Instant::now() < end {
        std::thread::sleep(Duration::from_millis(250));
        if ask(port, &token, "/api/ping").is_none() {
            std::thread::sleep(Duration::from_millis(400));
            return Ok(());
        }
    }
    err(format!("ModHub {v} is still open. Close it, then open ModHub 5 again."))
}
pub fn running(port: u16, token: &str) {
    let _ = write_atomic(&note(), json!({"port": port, "token": token, "pid": std::process::id()}).to_string().as_bytes(), true);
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

/// It started: older copies open this one from now on, and shortcuts to them lead here.
pub fn settled() {
    let Ok(exe) = crate::me() else { return };
    if exe.components().any(|c| c.as_os_str() == "target") && std::env::var_os("MODHUB_SETTLE").is_none() {
        return; // being worked on
    }
    {
        let mut g = cfg();
        let f = &g.0["five"];
        if f["ok"] == true && f["path"] == json!(exe) && f["version"] == APP_VERSION && g.0["stay_on_4"].is_null() {
            return;
        }
        let old = f["old"].clone();
        g.0["five"] = json!({"version": APP_VERSION, "path": exe, "ok": true});
        if old.is_array() {
            g.0["five"]["old"] = old;
        }
        if cfg!(windows) {
            g.0["app_switch"] = json!({"path": exe, "ok": true});
        }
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
        g.0.as_object_mut().unwrap().shift_remove("just_updated");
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
