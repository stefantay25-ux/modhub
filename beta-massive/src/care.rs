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
        return err("Its folder isn't there any more.");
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
        // (a copy that no longer matches is replaced)
        if to.exists() && fs::metadata(&to).map(|m| m.len()).ok() != fs::metadata(dir.join(n)).map(|m| m.len()).ok() {
            let _ = fs::remove_file(&to);
        }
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
    let _held = crate::safe::hold(job, iid);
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
fn wanted(ks: &Value) -> (bool, bool) {
    if ks["what"].is_object() { (ks["what"]["keys"] == true, ks["what"]["configs"] == true) } else { (true, true) }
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

/// What every synced place looked like last time: `{place: {"keys": {...}, "files": {name: fingerprint}}}`.
fn sync_file() -> PathBuf {
    data_dir().join("sync-state.json")
}
type Side = (BTreeMap<String, String>, BTreeMap<String, String>);
fn side(p: &Place, what: (bool, bool)) -> Side {
    (if what.0 { keys_of(&p.dir.join("options.txt")) } else { Default::default() }, if what.1 { configs(&p.dir) } else { Default::default() })
}
fn sync_remember(ps: &[&Place], what: (bool, bool)) {
    let v: Map<String, Value> = ps.iter().map(|p| { let (k, f) = side(p, what); (p.id.clone(), json!({"keys": k, "files": f})) }).collect();
    let _ = write_atomic(&sync_file(), json!(v).to_string().as_bytes(), false);
}
/// Before a settings file is replaced: keep the very first version (Reset in Mod settings brings it back), and the last few.
fn keep_settings(p: &Place, rel: &str, when: &str) -> Res<()> {
    let from = p.dir.join("config").join(rel);
    if !from.exists() {
        return Ok(());
    }
    let first = crate::tweaks::original(&p.id, rel);
    if !first.exists() {
        copy_whole(&from, &first)?;
    }
    let dir = data_dir().join("sync-backups").join(crate::net::hex(&Sha1::digest(&p.id))[..12].to_string());
    copy_whole(&from, &dir.join(when).join("config").join(rel))?;
    let mut old: Vec<PathBuf> = fs::read_dir(&dir)?.flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect();
    old.sort();
    for o in old.iter().rev().skip(5) {
        let _ = fs::remove_dir_all(o);
    }
    Ok(())
}
/// Put these keys and settings files into one place. Returns how many files changed.
fn sync_put(t: &Place, keys: &BTreeMap<String, String>, files: &[(&Place, String)], when: &str) -> Res<usize> {
    if !keys.is_empty() {
        write_keys(&t.dir.join("options.txt"), keys)?;
    }
    for (from, rel) in files {
        keep_settings(t, rel, when)?;
        copy_whole(&from.dir.join("config").join(rel), &t.dir.join("config").join(rel))?;
    }
    Ok(files.len())
}
fn stamp_now() -> String {
    chrono::Local::now().format("%Y-%m-%d %H-%M-%S").to_string()
}
fn sync_done(from: &str, to: &[String], auto: bool, keys: bool, files: usize) -> Res<()> {
    let mut c = cfg();
    let ks = ks_mut(&mut c.0);
    ks["last"] = json!({"from": from, "to": to, "at": now_iso(), "reason": if auto { "auto" } else { "manual" }, "keys": keys, "files": files});
    c.save()
}
pub fn sync_copy(source: &str, targets: &[String], what: &Value) -> Res<Value> {
    if minecraft_running() {
        return err("Close Minecraft first: it rewrites its settings when it quits, which would undo this.");
    }
    let ks = cfg().0["keysync"].clone();
    let what = if what.is_object() { (what["keys"] == true, what["configs"] == true) } else { wanted(&ks) };
    if what == (false, false) {
        return err("Choose keybinds, mod settings, or both.");
    }
    let ps = places();
    let Some(src) = ps.iter().find(|p| p.id == source) else { return err("Pick where your keybinds and settings are set up.") };
    let (keys, conf) = side(src, what);
    if keys.is_empty() && conf.is_empty() {
        return err(format!("{} has nothing to copy yet. Play it once, then try again.", src.name));
    }
    let (mut copied, mut files, when) = (vec![], 0, stamp_now());
    for t in ps.iter().filter(|p| p.id != source && targets.contains(&p.id)) {
        let have = configs(&t.dir);
        let new: Vec<(&Place, String)> = conf.iter().filter(|(r, h)| have.get(*r) != Some(h)).map(|(r, _)| (src, r.clone())).collect();
        files += sync_put(t, &keys, &new, &when)?;
        copied.push(t.name.clone());
    }
    sync_done(&src.name, &copied, false, !keys.is_empty(), files)?;
    if ks["auto"] == true {
        let members: Vec<&Place> = ps.iter().filter(|p| list(&ks["members"]).iter().any(|m| *m == p.id.as_str())).collect();
        sync_remember(&members, wanted(&ks));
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
    let members: Vec<String> = list(&b["members"]).iter().map(text).filter(|m| ps.iter().any(|p| p.id == *m)).collect();
    let was = cfg().0["keysync"].clone();
    // switching it on: the place you chose is the starting point, and the others get its settings right away
    let source = text(&b["source"]);
    let mut first = Value::Null;
    if b["auto"] == true && was["auto"] != true && members.len() > 1 && !source.is_empty() {
        first = sync_copy(&source, &members, &b["what"])?;
    }
    let ks = {
        let mut c = cfg();
        let ks = ks_mut(&mut c.0);
        ks["auto"] = json!(b["auto"] == true);
        ks["members"] = json!(members);
        if b["what"].is_object() {
            ks["what"] = json!({"keys": b["what"]["keys"] == true, "configs": b["what"]["configs"] == true});
        }
        ks.as_object_mut().unwrap().shift_remove("hashes"); // how older versions kept track
        let ks = ks.clone();
        c.save()?;
        ks
    };
    sync_remember(&ps.iter().filter(|p| members.contains(&p.id)).collect::<Vec<_>>(), wanted(&ks));
    let mut v = sync_view();
    if first["copied"].is_array() {
        v["copied"] = first["copied"].clone();
    }
    Ok(v)
}
/// If you changed a key or a settings file in one synced place, copy that one to the others. What a place has never had
/// before (like the settings a mod writes the first time it runs) isn't a choice you made, so it never replaces yours.
pub fn sync_tick() {
    let ks = cfg().0["keysync"].clone();
    let members: Vec<String> = list(&ks["members"]).iter().map(text).collect();
    if ks["auto"] != true || members.len() < 2 || minecraft_running() {
        return;
    }
    let what = wanted(&ks);
    let all = places();
    let ps: Vec<&Place> = all.iter().filter(|p| members.contains(&p.id)).collect();
    let Some(prev) = read_json(&sync_file()).filter(Value::is_object) else { return sync_remember(&ps, what) };
    let now: Vec<Side> = ps.iter().map(|p| side(p, what)).collect();
    let at = |p: &Path| fs::metadata(p).and_then(|m| m.modified()).ok();
    // for one key or file: which place has the value everyone should get, if anything happened to it
    let pick = |part: &str, name: &str, get: &dyn Fn(usize) -> Option<String>, when: &dyn Fn(usize) -> Option<std::time::SystemTime>| -> Option<usize> {
        let have: Vec<usize> = (0..ps.len()).filter(|&i| get(i).is_some()).collect();
        let old = |i: usize| prev[&ps[i].id][part][name].as_str().map(String::from);
        let changed: Vec<usize> = have.iter().copied().filter(|&i| old(i).is_some() && old(i) != get(i)).collect();
        let new: Vec<usize> = have.iter().copied().filter(|&i| old(i).is_none()).collect();
        let from = if !changed.is_empty() { changed } else if new.is_empty() { return None } else if new.len() < have.len() { have.into_iter().filter(|i| !new.contains(i)).collect() } else { new };
        from.into_iter().max_by_key(|&i| when(i))
    };
    let mut keys: Vec<BTreeMap<String, String>> = vec![Default::default(); ps.len()];
    let mut files: Vec<Vec<(&Place, String)>> = ps.iter().map(|_| vec![]).collect();
    let mut from: Vec<&str> = vec![];
    for k in now.iter().flat_map(|s| s.0.keys()).collect::<std::collections::BTreeSet<_>>() {
        let Some(i) = pick("keys", k, &|i| now[i].0.get(k).cloned(), &|i| at(&ps[i].dir.join("options.txt"))) else { continue };
        for t in (0..ps.len()).filter(|&t| t != i && now[t].0.get(k) != now[i].0.get(k) && !now[t].0.is_empty()) {
            keys[t].insert(k.clone(), now[i].0[k].clone());
            from.push(&ps[i].name);
        }
    }
    for f in now.iter().flat_map(|s| s.1.keys()).collect::<std::collections::BTreeSet<_>>() {
        let Some(i) = pick("files", f, &|i| now[i].1.get(f).cloned(), &|i| at(&ps[i].dir.join("config").join(f))) else { continue };
        for t in (0..ps.len()).filter(|&t| t != i && now[t].1.get(f) != now[i].1.get(f)) {
            files[t].push((ps[i], f.clone()));
            from.push(&ps[i].name);
        }
    }
    let (when, mut to, mut n) = (stamp_now(), vec![], 0);
    for (t, p) in ps.iter().enumerate().filter(|(t, _)| !keys[*t].is_empty() || !files[*t].is_empty()) {
        match sync_put(p, &keys[t], &files[t], &when) {
            Ok(k) => { n += k; to.push(p.name.clone()) }
            Err(e) => return crate::app::log(&format!("Couldn't sync settings to {}: {e}", p.name)),
        }
    }
    if !to.is_empty() {
        let main = from.iter().max_by_key(|a| from.iter().filter(|b| b == a).count()).copied().unwrap_or("");
        let _ = sync_done(main, &to, true, keys.iter().any(|k| !k.is_empty()), n);
    }
    sync_remember(&ps, what);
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
