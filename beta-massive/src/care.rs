//! Looking after your instances: the time machine, storage, settings that follow you, and popular mods.
use crate::api::openable;
use crate::compat::{jar_meta, show};
use crate::config::{cfg, data_dir, launcher_path, text};
use crate::crash::{minecraft_running, set_checked};
use crate::files::*;
use crate::install::{folder_sig, instance, is_export, walk, LAUNCHERS, MANIFEST};
use crate::jobs::Job;
use crate::modrinth::{list, search};
use crate::net::json_tries;
use crate::{err, pmap, re, Res};
use serde_json::{json, Map, Value};
use sha1::{Digest, Sha1};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{Duration, Instant, SystemTime};

pub fn rec(iid: &str) -> Res<Value> {
    let r = instance(iid).ok().filter(|r| !is_export(r) && !text(&r["path"]).is_empty());
    let Some(r) = r else { return err("ModHub can't look inside that instance.") };
    if !Path::new(&text(&r["path"])).is_dir() {
        return err("That instance's folder isn't there any more.");
    }
    Ok(r)
}
fn recs() -> Vec<Value> {
    list(&cfg().0["installs"]).iter().filter(|r| !is_export(r) && !text(&r["path"]).is_empty()).cloned().collect()
}

/// A file's hash, remembered until the file changes.
fn sha(p: &Path) -> Option<String> {
    static CACHE: Mutex<Option<HashMap<(PathBuf, u64, SystemTime), String>>> = Mutex::new(None);
    let m = fs::metadata(p).ok()?;
    let k = (p.to_path_buf(), m.len(), m.modified().ok()?);
    if let Some(h) = CACHE.lock().unwrap().get_or_insert_with(HashMap::new).get(&k) {
        return Some(h.clone());
    }
    let h = sha1_of(p)?;
    CACHE.lock().unwrap().get_or_insert_with(HashMap::new).insert(k, h.clone());
    Some(h)
}

// ---- time machine ----

static TM: Mutex<()> = Mutex::new(());
const TM_KEEP: usize = 30;
fn tm_dir() -> PathBuf {
    data_dir().join("timemachine")
}
fn tm_file(iid: &str) -> PathBuf {
    // two instances whose names only differ in odd characters must not share a timeline
    let plain = re!(r"[^A-Za-z0-9_-]").replace_all(iid, "").into_owned();
    let tag = &crate::net::hex(&Sha1::digest(iid))[..6];
    let old = tm_dir().join(format!("{plain}.json"));
    if old.exists() { old } else { tm_dir().join(format!("{plain}-{tag}.json")) }
}
fn tm_load(iid: &str) -> Vec<Value> {
    read_json(&tm_file(iid)).and_then(|v| v.as_array().cloned()).unwrap_or_default()
}
fn is_mod(n: &str) -> bool {
    n.ends_with(".jar") || n.ends_with(".jar.disabled")
}
fn tm_state(dir: &Path) -> Value {
    let mut m: BTreeMap<String, Value> = BTreeMap::new();
    for e in fs::read_dir(dir).into_iter().flatten().flatten() {
        let n = e.file_name().to_string_lossy().into_owned();
        if let (true, Some(h)) = (is_mod(&n) && e.path().is_file(), sha(&e.path())) {
            m.insert(n, json!({"sha1": h, "size": e.metadata().map(|m| m.len()).unwrap_or(0)}));
        }
    }
    json!(m)
}
fn blob(f: &Value) -> PathBuf {
    let h = text(&f["sha1"]);
    tm_dir().join("blobs").join(if re!(r"^[0-9a-f]{40}$").is_match(&h) { h } else { "none".into() })
}

fn describe(prev: &Value, cur: &Value, dir: &Path) -> String {
    let ids = |files: &Value| -> BTreeMap<String, (String, String, String)> {
        files.as_object().into_iter().flatten().map(|(n, f)| {
            let live = dir.join(n);
            let m = jar_meta(if live.exists() { live } else { blob(f) }.as_path());
            let name = if m.main.is_some() { m.name } else { n.clone() };
            (m.main.unwrap_or(n.clone()), (n.clone(), name, m.version))
        }).collect()
    };
    let (a, b) = (ids(prev), ids(cur));
    let mut parts: [(&str, Vec<String>); 5] = [("Added", vec![]), ("Updated", vec![]), ("Removed", vec![]), ("Turned off", vec![]), ("Turned on", vec![])];
    for (k, (f, n, v)) in &b {
        let Some((of, _, ov)) = a.get(k) else { parts[0].1.push(n.clone()); continue };
        let (off, was) = (f.ends_with(".disabled"), of.ends_with(".disabled"));
        if off != was {
            parts[if off { 3 } else { 4 }].1.push(n.clone());
        } else if prev[of]["sha1"] != cur[f]["sha1"] {
            parts[1].1.push(if !ov.is_empty() && !v.is_empty() && ov != v { format!("{n} {} → {}", show(ov), show(v)) } else { n.clone() });
        }
    }
    parts[2].1 = a.iter().filter(|(k, _)| !b.contains_key(*k)).map(|(_, x)| x.1.clone()).collect();
    let t: Vec<String> = parts.iter().filter(|p| !p.1.is_empty()).map(|(w, xs)| format!("{w} {}{}", xs.iter().take(4).cloned().collect::<Vec<_>>().join(", "), if xs.len() > 4 { format!(" and {} more", xs.len() - 4) } else { String::new() })).collect();
    if t.is_empty() { "Small changes".into() } else { t.join("; ") }
}

/// Remember an instance's mods as they are now, if they changed.
pub fn tm_snapshot(r: &Value, label: Option<String>) -> Res<()> {
    let _g = TM.lock().unwrap_or_else(|e| e.into_inner());
    let (id, dir) = (text(&r["id"]), PathBuf::from(text(&r["path"])));
    if !dir.is_dir() {
        return Ok(());
    }
    let mut snaps = tm_load(&id);
    let cur = tm_state(&dir);
    if snaps.last().is_some_and(|s| s["files"] == cur) {
        return Ok(());
    }
    fs::create_dir_all(tm_dir().join("blobs"))?;
    for (n, f) in cur.as_object().unwrap() {
        let to = blob(f);
        if !to.exists() {
            // a link takes no extra space, but only where nothing edits the original in place; mods are always replaced whole
            if fs::hard_link(dir.join(n), &to).is_err() {
                fs::copy(dir.join(n), &to)?;
            }
        }
    }
    let what = snaps.last().map(|s| describe(&s["files"], &cur, &dir)).unwrap_or("When ModHub started keeping track".into());
    let detail = if label.is_some() { what.clone() } else { String::new() };
    snaps.push(json!({"at": now_iso(), "label": label.unwrap_or(what), "detail": detail, "files": cur, "manifest": fs::read_to_string(dir.join(MANIFEST)).ok()}));
    let drop = snaps.len().saturating_sub(TM_KEEP);
    write_atomic(&tm_file(&id), json!(snaps[drop..]).to_string().as_bytes(), false)?;
    if drop > 0 {
        prune();
    }
    Ok(())
}
fn timelines() -> Vec<PathBuf> {
    fs::read_dir(tm_dir()).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "json")).collect()
}
fn prune() {
    let mut keep = HashSet::new();
    for f in timelines() {
        let Some(s) = read_json(&f) else { return }; // delete nothing if a timeline can't be read
        keep.extend(list(&s).iter().flat_map(|s| s["files"].as_object().into_iter().flatten().map(|(_, x)| text(&x["sha1"]))));
    }
    for e in fs::read_dir(tm_dir().join("blobs")).into_iter().flatten().flatten() {
        if !keep.contains(&*e.file_name().to_string_lossy()) {
            let _ = fs::remove_file(e.path());
        }
    }
}
pub fn tm_view(iid: &str) -> Res<Value> {
    let r = rec(iid)?;
    let cur = tm_state(Path::new(&text(&r["path"])));
    let snaps: Vec<Value> = tm_load(iid).iter().rev().map(|s| {
        let all = s["files"].as_object().map(Map::len).unwrap_or(0);
        let on = s["files"].as_object().into_iter().flatten().filter(|(n, _)| n.ends_with(".jar")).count();
        json!({"at": s["at"], "label": s["label"], "detail": text(&s["detail"]), "mods": on, "off": all - on, "current": s["files"] == cur})
    }).collect();
    Ok(json!({"snapshots": snaps, "instance": r["name"], "running": minecraft_running()}))
}
pub fn tm_restore(job: &Job, iid: &str, at: &str) -> Res<Value> {
    let r = rec(iid)?;
    if minecraft_running() {
        return err("Close Minecraft first, then go back.");
    }
    let dir = PathBuf::from(text(&r["path"]));
    let Some(t) = tm_load(iid).into_iter().find(|s| s["at"] == at) else { return err("That point in the timeline isn't there any more.") };
    let when = chrono::DateTime::parse_from_rfc3339(at).map(|d| d.with_timezone(&chrono::Local).format("%d %b, %H:%M").to_string()).unwrap_or(at.into());
    let files = t["files"].as_object().cloned().unwrap_or_default();
    // everything needed must be here, undamaged, before anything is touched
    let gone: Vec<&String> = files.iter().filter(|(n, f)| safe_filename(n).is_err() || sha(&blob(f)).as_deref() != f["sha1"].as_str()).map(|x| x.0).take(3).collect();
    if !gone.is_empty() {
        return err(format!("Some files from then are gone ({}), so ModHub can't go back to it.", gone.iter().map(|s| s.as_str()).collect::<Vec<_>>().join(", ")));
    }
    tm_snapshot(&r, Some(format!("Before going back to {when}")))?;
    job.log(format!("Taking {} back to {when}...", text(&r["name"])));
    for (n, f) in tm_state(&dir).as_object().unwrap() {
        if files.get(n).is_none_or(|x| x["sha1"] != f["sha1"]) {
            fs::remove_file(dir.join(n))?;
        }
    }
    for (n, f) in &files {
        if !dir.join(n).exists() {
            fs::copy(blob(f), dir.join(n))?;
        }
    }
    if let Some(m) = t["manifest"].as_str() {
        write_atomic(&dir.join(MANIFEST), m.as_bytes(), false)?;
    }
    tm_snapshot(&r, Some(format!("Went back to {when}")))?;
    set_checked(iid, &folder_sig(&dir));
    job.log("Done");
    Ok(json!({"instance": r["name"], "when": when}))
}
pub fn tm_tick() {
    if cfg().0["timemachine"] == false {
        return;
    }
    for r in recs() {
        let _ = tm_snapshot(&r, None);
    }
}

// ---- storage ----

fn size(p: &Path) -> u64 {
    if p.is_file() {
        return fs::metadata(p).map(|m| m.len()).unwrap_or(0);
    }
    let mut v = vec![];
    walk(p, &mut v);
    v.iter().filter_map(|f| fs::symlink_metadata(f).ok()).map(|m| m.len()).sum()
}
fn in_dir(dir: &Path, ok: impl Fn(&str) -> bool) -> Vec<PathBuf> {
    fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.is_file() && ok(&p.file_name().unwrap().to_string_lossy())).collect()
}
fn older(p: &Path, days: u64) -> bool {
    fs::metadata(p).and_then(|m| m.modified()).ok().and_then(|t| t.elapsed().ok()).is_some_and(|a| a > Duration::from_secs(days * 86400))
}
fn cleanups() -> Vec<(&'static str, &'static str, &'static str, Vec<PathBuf>)> {
    let (mut logs, mut temp) = (vec![], vec![]);
    for r in recs() {
        let mods = PathBuf::from(text(&r["path"]));
        let game = mods.parent().unwrap_or(&mods).to_path_buf();
        logs.extend(in_dir(&game.join("logs"), |n| n != "latest.log" && (n.ends_with(".log") || n.ends_with(".log.gz"))).into_iter().chain(in_dir(&game.join("crash-reports"), |n| n.ends_with(".txt"))).filter(|p| older(p, 14)));
        temp.extend(in_dir(&mods, |n| n.ends_with(".tmp") || n.ends_with(".part")).into_iter().filter(|p| older(p, 1)));
    }
    let mut old = in_dir(&data_dir().join("updates"), |_| true);
    old.sort_by_key(|p| fs::metadata(p).and_then(|m| m.modified()).ok());
    old.pop();
    vec![("logs", "Old game logs and crash reports", "From more than two weeks ago, in every instance.", logs), ("temp", "Leftover temporary files", "Half-finished downloads and test files in mods folders.", temp),
         ("updates", "Old ModHub downloads", "Earlier ModHub updates and backups it doesn't need any more.", old)]
}
pub fn storage(job: &Job) -> Res<Value> {
    let all = recs();
    let mut out = vec![];
    for (i, r) in all.iter().enumerate() {
        let Some(game) = Path::new(&text(&r["path"])).parent().filter(|g| g.is_dir()).map(Path::to_path_buf) else { continue };
        job.log(format!("Measuring {}...", text(&r["name"])));
        let parts: Map<String, Value> = ["mods", "resourcepacks", "shaderpacks", "saves", "screenshots", "logs", "crash-reports"].iter().map(|k| (k.to_string(), json!(size(&game.join(k))))).collect();
        let played = fs::metadata(game.join("logs/latest.log")).and_then(|m| m.modified()).map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339()).unwrap_or_default();
        openable(&game);
        out.push(json!({"id": r["id"], "name": r["name"], "version": r["version"], "path": game, "total": parts.values().filter_map(Value::as_u64).sum::<u64>(), "parts": parts, "played": played}));
        job.progress((i + 1) as f64 / (all.len() + 1) as f64);
    }
    out.sort_by_key(|x| std::cmp::Reverse(x["total"].as_u64()));
    let d = data_dir();
    Ok(json!({"instances": out, "modhub": {"Time machine": size(&tm_dir()), "Built packs": size(&d.join("exports")), "Updates and backups": size(&d.join("updates")), "Window and icons": size(&d.join("webview")) + size(&d.join("icons"))},
        "cleanups": cleanups().iter().map(|(k, a, b, f)| json!({"key": k, "label": a, "desc": b, "count": f.len(), "size": f.iter().map(|p| size(p)).sum::<u64>()})).collect::<Vec<_>>()}))
}
pub fn clean(keys: &[String]) -> Value {
    let (mut freed, mut n) = (0, 0);
    for f in cleanups().into_iter().filter(|c| keys.iter().any(|k| k == c.0)).flat_map(|c| c.3) {
        let s = size(&f);
        if fs::remove_file(f).is_ok() {
            freed += s;
            n += 1;
        }
    }
    if keys.iter().any(|k| k == "tm") {
        let before = size(&tm_dir());
        let cut = (chrono::Utc::now() - chrono::Duration::days(30)).format("%Y-%m-%dT%H:%M:%S").to_string();
        let _g = TM.lock().unwrap_or_else(|e| e.into_inner());
        for f in timelines() {
            let Some(s) = read_json(&f) else { continue };
            let mut keep: Vec<Value> = list(&s).iter().filter(|s| text(&s["at"]) >= cut).cloned().collect();
            if keep.is_empty() {
                keep.extend(list(&s).last().cloned());
            }
            let _ = write_atomic(&f, json!(keep).to_string().as_bytes(), false);
        }
        prune();
        freed += before.saturating_sub(size(&tm_dir()));
    }
    json!({"freed": freed, "files": n})
}

// ---- keybinds and mod settings that follow you ----

struct Place {
    id: String,
    name: String,
    sub: String,
    dir: PathBuf,
}
fn places() -> Vec<Place> {
    let mc = launcher_path(&cfg().0, "official");
    let mut out: Vec<Place> = vec![];
    let mut seen = vec![];
    if mc.is_dir() {
        seen.push(mc.canonicalize().ok());
        out.push(Place { id: "official".into(), name: "Minecraft Launcher".into(), sub: "The game's own .minecraft folder".into(), dir: mc });
    }
    for r in recs() {
        let Some(g) = Path::new(&text(&r["path"])).parent().map(Path::to_path_buf) else { continue };
        let real = g.canonicalize().ok();
        if real.is_none() || seen.contains(&real) {
            continue;
        }
        seen.push(real);
        let l = LAUNCHERS.iter().find(|l| r["launcher"] == l.id).map(|l| format!(", {}", l.name)).unwrap_or_default();
        out.push(Place { id: text(&r["id"]), name: text(&r["name"]), sub: format!("Minecraft {}{l}", text(&r["version"])), dir: g });
    }
    out
}
fn keys_of(opts: &Path) -> BTreeMap<String, String> {
    let t = fs::read(opts).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
    t.lines().filter(|l| l.starts_with("key_")).filter_map(|l| l.split_once(':')).map(|(a, b)| (a.into(), b.into())).collect()
}
fn configs(game: &Path) -> BTreeMap<String, String> {
    let root = game.join("config");
    let mut v = vec![];
    walk(&root, &mut v);
    v.into_iter().filter(|f| fs::metadata(f).is_ok_and(|m| m.len() <= 2_000_000) && !["tmp", "lock", "bak"].iter().any(|e| f.extension().is_some_and(|x| x == *e)))
        .filter_map(|f| Some((f.strip_prefix(&root).ok()?.to_string_lossy().replace('\\', "/"), sha(&f)?))).collect()
}
fn mark(m: &BTreeMap<String, String>) -> String {
    if m.is_empty() { String::new() } else { crate::net::hex(&Sha1::digest(crate::api::py_json(&json!(m))))[..16].into() }
}
fn wanted(ks: &Value) -> (bool, bool) {
    if ks["what"].is_object() { (ks["what"]["keys"] == true, ks["what"]["configs"] == true) } else { (true, true) }
}
fn sync_state(p: &Place, what: (bool, bool)) -> String {
    let mut parts = vec![];
    if what.0 {
        parts.push(mark(&keys_of(&p.dir.join("options.txt"))));
    }
    if what.1 {
        parts.push(mark(&configs(&p.dir)));
    }
    if parts.iter().all(String::is_empty) { String::new() } else { parts.join("|") }
}
fn hashes(ps: &[Place], what: (bool, bool)) -> Value {
    json!(ps.iter().map(|p| (p.id.clone(), sync_state(p, what))).collect::<BTreeMap<_, _>>())
}
pub fn sync_view() -> Value {
    let ks = cfg().0["keysync"].clone();
    let what = wanted(&ks);
    let ps: Vec<Value> = places().iter().map(|p| {
        let mut n = vec![];
        walk(&p.dir.join("config"), &mut n);
        json!({"id": p.id, "name": p.name, "sub": p.sub, "keys": keys_of(&p.dir.join("options.txt")).len(), "played": p.dir.join("options.txt").exists(), "configs": n.len(), "member": list(&ks["members"]).iter().any(|m| m == p.id.as_str())})
    }).collect();
    json!({"places": ps, "auto": ks["auto"] == true, "what": {"keys": what.0, "configs": what.1}, "running": minecraft_running(), "last": ks["last"]})
}
fn write_keys(opts: &Path, keys: &BTreeMap<String, String>) -> Res<()> {
    let old = fs::read(opts).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
    let bak = opts.with_file_name("options.txt.before-modhub");
    if opts.exists() && !bak.exists() {
        fs::copy(opts, bak)?;
    }
    let mut done = HashSet::new();
    let mut out: Vec<String> = old.lines().map(|l| match l.split_once(':').filter(|x| x.0.starts_with("key_")).and_then(|x| Some((x.0, keys.get(x.0)?))) {
        Some((k, v)) => { done.insert(k.to_string()); format!("{k}:{v}") }
        None => l.into(),
    }).collect();
    out.extend(keys.iter().filter(|(k, _)| !done.contains(*k)).map(|(k, v)| format!("{k}:{v}")));
    write_atomic(opts, (out.join("\n") + "\n").as_bytes(), false)?;
    Ok(())
}
fn ks_mut(c: &mut Value) -> &mut Value {
    if !c["keysync"].is_object() {
        c["keysync"] = json!({});
    }
    &mut c["keysync"]
}
pub fn sync_copy(source: &str, targets: &[String], auto: bool, what: &Value) -> Res<Value> {
    if minecraft_running() {
        return err("Close Minecraft first: it rewrites its settings when it quits, which would undo this.");
    }
    let what = if what.is_object() { (what["keys"] == true, what["configs"] == true) } else { wanted(&cfg().0["keysync"]) };
    if what == (false, false) {
        return err("Choose keybinds, mod settings, or both.");
    }
    let ps = places();
    let Some(src) = ps.iter().find(|p| p.id == source) else { return err("Pick where your keybinds and settings are set up.") };
    let keys = if what.0 { keys_of(&src.dir.join("options.txt")) } else { Default::default() };
    let conf = if what.1 { configs(&src.dir) } else { Default::default() };
    if keys.is_empty() && conf.is_empty() {
        return err(format!("{} has nothing to copy yet. Play it once, then try again.", src.name));
    }
    let (mut copied, mut files) = (vec![], 0);
    for t in ps.iter().filter(|p| p.id != source && targets.contains(&p.id)) {
        if !keys.is_empty() {
            write_keys(&t.dir.join("options.txt"), &keys)?;
        }
        let have = configs(&t.dir);
        for (rel, h) in conf.iter().filter(|(r, h)| have.get(*r) != Some(h)) {
            let _ = h;
            let to = t.dir.join("config").join(rel);
            fs::create_dir_all(to.parent().unwrap())?;
            fs::copy(src.dir.join("config").join(rel), to)?;
            files += 1;
        }
        copied.push(t.name.clone());
    }
    {
        let h = hashes(&ps, what);
        let mut c = cfg();
        let ks = ks_mut(&mut c.0);
        ks["hashes"] = h;
        ks["last"] = json!({"from": src.name, "to": copied, "at": now_iso(), "reason": if auto { "auto" } else { "manual" }, "keys": !keys.is_empty(), "files": files});
        c.save()?;
    }
    let mut v = sync_view();
    v["copied"] = json!(copied);
    v["from"] = json!(src.name);
    v["keys"] = json!(keys.len());
    v["files"] = json!(files);
    Ok(v)
}
pub fn sync_set(b: &Value) -> Res<Value> {
    let ps = places();
    let ks = {
        let mut c = cfg();
        let ks = ks_mut(&mut c.0);
        ks["auto"] = json!(b["auto"] == true);
        ks["members"] = json!(list(&b["members"]).iter().filter(|m| ps.iter().any(|p| **m == p.id.as_str())).collect::<Vec<_>>());
        if b["what"].is_object() {
            ks["what"] = json!({"keys": b["what"]["keys"] == true, "configs": b["what"]["configs"] == true});
        }
        ks.clone()
    };
    let h = hashes(&ps, wanted(&ks));
    let mut c = cfg();
    ks_mut(&mut c.0)["hashes"] = h;
    c.save()?;
    drop(c);
    Ok(sync_view())
}
/// If you changed keys or settings in one synced place, copy them to the others. The newest change wins.
pub fn sync_tick() {
    let ks = cfg().0["keysync"].clone();
    let members: Vec<String> = list(&ks["members"]).iter().map(text).collect();
    if ks["auto"] != true || members.len() < 2 || minecraft_running() {
        return;
    }
    let what = wanted(&ks);
    let ps: Vec<Place> = places().into_iter().filter(|p| members.contains(&p.id)).collect();
    if !ks["hashes"].is_object() {
        let h = hashes(&ps, what);
        let mut c = cfg();
        ks_mut(&mut c.0)["hashes"] = h;
        let _ = c.save();
        return;
    }
    let newest = |p: &Place| {
        let mut v = vec![];
        walk(&p.dir.join("config"), &mut v);
        v.push(p.dir.join("options.txt"));
        v.iter().filter_map(|f| fs::metadata(f).ok()?.modified().ok()).max()
    };
    let src = ps.iter().filter(|p| { let s = sync_state(p, what); !s.is_empty() && ks["hashes"][&p.id] != s.as_str() }).max_by_key(|p| newest(p));
    if let Some(s) = src {
        let _ = sync_copy(&s.id, &members, true, &json!({"keys": what.0, "configs": what.1}));
    }
}

// ---- popular with ModHub players (only counts you if you switch it on) ----

const TALLY: &str = "https://abacus.jasoncameron.dev";
const NS: &str = "modhub-mc";
pub fn pop_count() {
    let (todo, mut sent) = {
        let c = cfg();
        if c.0["pop_share"] != true {
            return;
        }
        let sent: Vec<String> = list(&c.0["pop_sent"]).iter().map(text).collect();
        let mut t: Vec<String> = c.loadouts().values().flat_map(|l| list(&l["favorites"])).filter(|f| f["source"] == "modrinth").map(|f| text(&f["id"])).filter(|i| !sent.contains(i) && re!(r"^[A-Za-z0-9]{2,32}$").is_match(i)).collect();
        t.sort();
        t.dedup();
        t.truncate(25);
        (t, sent)
    };
    let before = sent.len();
    for p in todo {
        if json_tries("GET", &format!("{TALLY}/hit/{NS}/pop-{p}"), None, 1).is_err() {
            break;
        }
        sent.push(p);
    }
    if sent.len() > before {
        let mut c = cfg();
        c.0["pop_sent"] = json!(sent[sent.len().saturating_sub(2000)..]);
        let _ = c.save();
    }
}
pub fn popular(gv: &str, loader: &str) -> Res<Value> {
    static CACHE: Mutex<Option<HashMap<String, (Instant, Value)>>> = Mutex::new(None);
    let k = format!("{gv}|{loader}");
    if let Some(h) = CACHE.lock().unwrap().get_or_insert_with(HashMap::new).get(&k).filter(|h| h.0.elapsed().as_secs() < 6 * 3600) {
        return Ok(h.1.clone());
    }
    let mut c = search("", Some(loader), 40, "mod", Some(gv), Some("follows"))?;
    c.extend(search("", Some(loader), 20, "mod", Some(gv), Some("newest"))?);
    c.extend(cfg().favorites().iter().filter(|f| f["source"] == "modrinth").cloned());
    let mut seen = HashSet::new();
    c.retain(|m| seen.insert(text(&m["id"])));
    c.truncate(72);
    let n = pmap(&c, 6, |m| json_tries("GET", &format!("{TALLY}/get/{NS}/pop-{}", text(&m["id"])), None, 1).ok().and_then(|v| v["value"].as_u64()).unwrap_or(0));
    let mut out: Vec<Value> = c.into_iter().zip(n).filter(|x| x.1 > 0).map(|(mut m, n)| { m["players"] = json!(n); m }).collect();
    out.sort_by_key(|m| std::cmp::Reverse(m["players"].as_u64()));
    out.truncate(12);
    let v = json!(out);
    CACHE.lock().unwrap().get_or_insert_with(HashMap::new).insert(k, (Instant::now(), v.clone()));
    Ok(v)
}
