//! Everything ModHub's page can ask for.
use crate::config::{cfg, data_dir, default_paths, launcher_path, local_dir, text, Cfg};
use crate::files::*;
use crate::install::{self, LAUNCHERS};
use crate::modrinth::{self as mr, list};
use crate::net::{enc, get, json as ask, json_tries, MODRINTH};
use crate::{compat, err, jobs, pmap, re, version_tuple, Res, UserError, APP_VERSION, LOADERS};
use serde_json::{json, Map, Value};
use sha1::{Digest, Sha1};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};
use std::time::{Duration, Instant};

const SECRETS: &[&str] = &["rainbow", "retro", "diamond", "nightowl", "void", "ghost", "golden", "redstone"];
/// What the page may show. Parts that aren't in Rust yet stay off, so nothing on screen leads nowhere.
const FEATURES: &[&str] = &["packmotion", "quickstart", "sounds", "why", "windowhere"];

// ---- look ----

const THEME: &[(&str, &str, &[&str])] = &[
    ("mode", "dark", &["dark", "light", "system"]),
    ("accent", "crimson", &["crimson", "emerald", "ocean", "violet", "amber", "rose", "sunset", "aurora", "nether", "ender", "cherry", "mint", "lime", "rainbow", "diamond", "owl", "mono", "ghost", "gold", "redstone", "custom"]),
    ("custom", "#d7263d", &[]),
    ("bg", "gradient", &["gradient", "vivid", "glow", "plain", "aurora", "stars", "embers", "pulse"]),
    ("dir", "top", &["top", "corner", "side", "bottom"]),
    ("strength", "", &[]),
    ("radius", "rounded", &["sharp", "rounded", "round"]),
    ("side", "glass", &["glass", "solid"]),
    ("size", "100", &["90", "100", "110", "120"]),
    ("motion", "fluid", &["fluid", "full", "less", "off"]),
    ("font", "normal", &["normal", "mono", "pixel"]),
];

pub fn theme_of(c: &Value) -> Value {
    let t = &c["theme"];
    let mut out = Map::new();
    for (k, def, allowed) in THEME {
        let got = text(&t[*k]);
        out.insert(k.to_string(), match *k {
            "strength" => json!(t[*k].as_f64().map(|f| f as i64).or(got.parse().ok()).unwrap_or(55).clamp(10, 100)),
            "custom" if re!(r"^#[0-9a-fA-F]{6}$").is_match(&got) => json!(got.to_lowercase()),
            _ if allowed.contains(&got.as_str()) => json!(got),
            _ => json!(def),
        });
    }
    Value::Object(out)
}

// ---- Minecraft versions ----

static VERSIONS: Mutex<(Option<Value>, Option<Instant>)> = Mutex::new((None, None));
static CHECKING: AtomicBool = AtomicBool::new(false);

fn versions() -> Value {
    let mut v = VERSIONS.lock().unwrap();
    if v.0.is_none() {
        v.0 = read_json(&data_dir().join("versions-cache.json")).filter(|l| !list(l).is_empty() && list(l).iter().all(|x| x["v"].is_string()));
    }
    v.0.clone().unwrap_or(json!([]))
}

fn fetch_versions() {
    let Ok(tags) = json_tries("GET", &format!("{MODRINTH}/tag/game_version"), None, 2) else { return };
    if list(&tags).is_empty() {
        return;
    }
    let l = json!(list(&tags).iter().map(|t| json!({"v": t["version"], "type": t["version_type"].as_str().unwrap_or("release")})).collect::<Vec<_>>());
    let _ = write_atomic(&data_dir().join("versions-cache.json"), l.to_string().as_bytes(), false);
    *VERSIONS.lock().unwrap() = (Some(l), Some(Instant::now()));
    notice_new_version();
}

pub fn newest_release() -> Option<String> {
    list(&versions()).iter().find(|v| v["type"] == "release").map(|v| text(&v["v"]))
}

fn unix() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

/// When a newer Minecraft shows up, count how many of your mods are ready for it.
fn notice_new_version() {
    let Some(new) = newest_release() else { return };
    let (favs, loader, ports) = {
        let mut c = cfg();
        let seen = text(&c.0["seen_newest"]);
        if seen.is_empty() {
            c.0["seen_newest"] = json!(new);
            let _ = c.save();
            return;
        }
        let k = &c.0["newest_check"];
        let stale = k["version"] != new.as_str() || unix() - k["at"].as_f64().unwrap_or(0.0) > 6.0 * 3600.0;
        if version_tuple(&new) <= version_tuple(&seen) || !stale || c.favorites().is_empty() {
            return;
        }
        let l = c.0["last"]["loader"].as_str().or(c.0["loader"].as_str()).unwrap_or("fabric").to_string();
        (c.favorites().clone(), l, c.0["ports"].clone())
    };
    if CHECKING.swap(true, Ordering::SeqCst) {
        return;
    }
    if let Ok(items) = install::resolve(&jobs::Job::default(), &favs, &new, &loader, &ports) {
        let mine: Vec<&Value> = items.iter().filter(|i| i["favorite"] == true).collect();
        let not: Vec<&Value> = mine.iter().filter(|i| i["status"] != "ready").map(|i| &i["name"]).collect();
        let mut c = cfg();
        c.0["newest_check"] = json!({"version": new, "at": unix(), "ready": mine.len() - not.len(), "total": mine.len(), "not_ready": not.iter().take(12).collect::<Vec<_>>()});
        let _ = c.save();
    }
    CHECKING.store(false, Ordering::SeqCst);
}

fn versions_view() -> Value {
    let newest = newest_release();
    let c = cfg();
    let seen = text(&c.0["seen_newest"]);
    let new = newest.clone().filter(|n| !seen.is_empty() && version_tuple(n) > version_tuple(&seen));
    let chk = c.0["newest_check"].clone();
    json!({"versions": versions(), "newest": newest, "new_version": new,
           "newest_check": if new.is_some() && chk["version"].as_str() == new.as_deref() { chk } else { Value::Null }, "checking": CHECKING.load(Ordering::SeqCst)})
}

// ---- everything the page needs to draw itself ----

fn changelog() -> &'static Value {
    static C: OnceLock<Value> = OnceLock::new();
    C.get_or_init(|| {
        let mut c: Value = serde_json::from_str(include_str!("../ui/changes.json")).unwrap();
        c.as_array_mut().unwrap().insert(0, json!({"version": APP_VERSION, "notes": [
            "Beta Massive: the first test version of ModHub 5.0, rebuilt from the ground up.",
            "This version keeps its own copy of your library, so your normal ModHub isn't changed.",
            "Still being moved over: porting, crash helper, sharing, live packs, loadout covers, keybind sync, adding your own files and automatic updates."
        ]}));
        c
    })
}

fn py_json(v: &Value) -> String {
    // the same text Python writes, so covers keep the same version mark
    match v {
        Value::Object(o) => {
            let mut k: Vec<_> = o.iter().collect();
            k.sort_by_key(|x| x.0);
            format!("{{{}}}", k.iter().map(|(k, v)| format!("{}: {}", json!(k), py_json(v))).collect::<Vec<_>>().join(", "))
        }
        Value::Array(a) => format!("[{}]", a.iter().map(py_json).collect::<Vec<_>>().join(", ")),
        v => v.to_string(),
    }
}

fn loadouts_view(c: &Cfg) -> Vec<Value> {
    c.loadouts().iter().map(|(k, v)| {
        let cv = v["cover"].as_object().cloned().unwrap_or_default();
        let mark = if cv.is_empty() { "0".into() } else { crate::net::hex(&Sha1::digest(py_json(&v["cover"])))[..8].to_string() };
        let shown: Map<String, Value> = cv.iter().filter(|(k, _)| ["mat", "hex", "pattern", "emblem", "letter"].contains(&k.as_str())).map(|(k, v)| (k.clone(), v.clone())).collect();
        json!({"id": k, "name": v["name"], "count": list(&v["favorites"]).len(), "cv": mark, "mat": cv.get("mat"),
               "custom": cv.get("custom").is_some_and(|x| x == true), "cover": shown})
    }).collect()
}

fn state() -> Res<Value> {
    let vv = versions_view();
    let c = cfg();
    let o = &c.0;
    let launchers: Vec<Value> = LAUNCHERS.iter().map(|l| {
        let found = match l.path {
            Some(p) => Some(launcher_path(o, p).exists()),
            None if l.id == "lunar" => Some(home().join(".lunarclient").exists()),
            None => None,
        };
        json!({"id": l.id, "name": l.name, "desc": l.desc, "found": found, "folder": l.folder})
    }).collect();
    let mut watch: Vec<Value> = o["watch"].as_object().into_iter().flatten().map(|(k, w)| { let mut w = w.clone(); w["wk"] = json!(k); w }).collect();
    watch.sort_by_key(|w| std::cmp::Reverse(text(&w["since"])));
    let n = &o["notice"];
    let notice = if n.is_object() && !list(&o["notices_dismissed"]).contains(&n["id"]) && (text(&n["until"]).is_empty() || text(&n["until"]).as_str() >= &now_iso()[..10]) { n.clone() } else { Value::Null };
    let dev = o["dev_mode"] == true;
    let os = if cfg!(windows) { "Windows" } else if cfg!(target_os = "macos") { "Darwin" } else { "Linux" };
    let paths: Map<String, Value> = default_paths().into_iter().map(|(k, p)| (k.into(), json!(p))).collect();
    let mut s = json!({
        "favorites": c.favorites(), "loader": o["loader"], "paths": o["paths"], "default_paths": paths, "last": o["last"], "launchers": launchers,
        "data_dir": data_dir(), "in_window": false, "shortcut_done": true, "platform": os, "native": false, "webview_installed": true, "native_broken": null,
        "version": APP_VERSION, "update": null, "changelog": changelog(), "has_backup": false,
        "loadouts": loadouts_view(&c), "active_loadout": o["active_loadout"], "installs": o["installs"], "caught_up": o["caught_up"],
        "watching": watch.len(), "crashes": o["crashes"], "watch_list": watch, "live_packs": [], "live_enabled": false,
        "clip_detect": false, "pop_share": o.get("pop_share").unwrap_or(&json!(true)), "features": FEATURES, "links": {"ask": false, "on": null},
        "update_source": "stefantay25-ux/modhub", "update_auto": false, "update_last_check": null, "just_updated": null,
        "mod_updates": o["mod_updates"], "dev_mode": dev, "dev_features": if dev { dev_features(o) } else { json!({}) }, "notice": notice,
        "dev_has_token": false, "pinned": false, "theme": theme_of(o),
        "secrets": list(&o["secrets"]).iter().filter(|x| SECRETS.iter().any(|s| *x == s)).collect::<Vec<_>>(), "frozen": true, "os": os,
        "app_switch": {"available": false, "status": "", "message": "", "gave_up": false}, "native_prompt_dismissed": true, "release_name": crate::RELEASE_NAME
    });
    for (k, v) in vv.as_object().unwrap() {
        s[k] = v.clone();
    }
    Ok(s)
}

fn dev_features(o: &Value) -> Value {
    let got = &o["dev_features"];
    json!([("stats", true), ("downloads", true), ("beta", false), ("versions", true), ("previews", true), ("announce", true), ("debug", true)]
        .iter().map(|(k, d)| (k.to_string(), json!(got[*k].as_bool().unwrap_or(*d)))).collect::<Map<_, _>>())
}

// ---- finding what's already installed ----

fn subdirs(p: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = fs::read_dir(p).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect();
    v.sort();
    v
}
fn last(p: &Path) -> String {
    p.file_name().unwrap_or_default().to_string_lossy().into()
}
fn mtime(p: &Path) -> f64 {
    fs::metadata(p).and_then(|m| m.modified()).ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

fn mod_folders(c: &Value) -> Vec<Value> {
    let mut out: Vec<Value> = vec![];
    let mut add = |name: &str, launcher: &str, p: PathBuf| {
        let n = files_like(&p, &["jar"]).len();
        if n > 0 {
            out.push(json!({"name": name, "launcher": launcher, "path": p, "count": n, "modified": mtime(&p)}));
        }
    };
    let mc = launcher_path(c, "official");
    add("Default (.minecraft)", "Minecraft Launcher", mc.join("mods"));
    for d in subdirs(&mc.join("modhub-instances")) {
        add(&last(&d), "Minecraft Launcher", d.join("mods"));
    }
    for d in install::prism_instances(c).map(|p| subdirs(&p)).unwrap_or_default() {
        let t = fs::read(d.join("instance.cfg")).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
        let name = re!(r"(?m)^name=(.+)$").captures(&t).map(|m| m[1].trim().to_string()).unwrap_or(last(&d));
        if let Some(m) = [".minecraft", "minecraft"].iter().map(|s| d.join(s).join("mods")).find(|p| p.is_dir()) {
            add(&name, "Prism Launcher", m);
        }
    }
    for (key, sub, name) in [("modrinth_app", "profiles", "Modrinth App"), ("curseforge_app", "Instances", "CurseForge App")] {
        for d in subdirs(&launcher_path(c, key).join(sub)) {
            add(&last(&d), name, d.join("mods"));
        }
    }
    let lunar = home().join(".lunarclient").join("profiles");
    for a in subdirs(&lunar) {
        for b in std::iter::once(a.clone()).chain(subdirs(&a)) {
            if b.join("mods").is_dir() {
                let n = b.strip_prefix(&lunar).unwrap().iter().map(|x| x.to_string_lossy()).collect::<Vec<_>>().join(" ");
                add(&n, "Lunar Client", b.join("mods"));
            }
        }
    }
    out.sort_by(|a, b| b["modified"].as_f64().partial_cmp(&a["modified"].as_f64()).unwrap());
    out.truncate(30);
    out
}

fn settings_sources(c: &Value) -> Vec<Value> {
    let (mut seen, mut out) = (vec![], vec![]);
    let mut add = |g: &Path, name: &str, launcher: &str| {
        let Ok(k) = g.canonicalize() else { return };
        let k = k.to_string_lossy().to_lowercase();
        if seen.contains(&k) || !g.join("options.txt").exists() {
            return;
        }
        seen.push(k);
        out.push(json!({"path": g, "name": name, "launcher": launcher, "played": mtime(&g.join("options.txt"))}));
    };
    for f in mod_folders(c).iter().chain(list(&c["installs"]).iter().filter(|r| !text(&r["path"]).is_empty())) {
        if let Some(g) = Path::new(&text(&f["path"])).parent() {
            add(g, &text(&f["name"]), f["launcher_name"].as_str().or(f["launcher"].as_str()).unwrap_or(""));
        }
    }
    add(&launcher_path(c, "official"), "Default (.minecraft)", "Minecraft Launcher");
    out.sort_by(|a: &Value, b| b["played"].as_f64().partial_cmp(&a["played"].as_f64()).unwrap());
    out.truncate(20);
    out
}

fn files_like(dir: &Path, ext: &[&str]) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path())
        .filter(|p| p.extension().is_some_and(|e| ext.iter().any(|x| e.eq_ignore_ascii_case(x)))).collect();
    v.sort();
    v
}

const MC_VERSION: &str = r"(1\.\d{1,2}(?:\.\d{1,2})?|2\d\.\d{1,2}(?:\.\d{1,2})?)";
fn mc_versions_in(s: &str) -> Vec<String> {
    let b = s.as_bytes();
    re!(MC_VERSION).find_iter(s).filter(|m| {
        (m.start() == 0 || !matches!(b[m.start() - 1], b'0'..=b'9' | b'.')) && b.get(m.end()).is_none_or(|c| !c.is_ascii_digit())
    }).map(|m| m.as_str().to_string()).collect()
}

fn folder_version(p: &Path) -> Option<String> {
    let inst = p.parent()?;
    for up in [Some(inst), inst.parent()].into_iter().flatten() {
        if let Some(v) = read_json(&up.join("mmc-pack.json")).and_then(|d| list(&d["components"]).iter().find(|c| c["uid"] == "net.minecraft").map(|c| text(&c["version"]))) {
            return Some(v);
        }
        if let Some(d) = read_json(&up.join("profile.json")) {
            return d["game_version"].as_str().or(d["metadata"]["game_version"].as_str()).map(String::from);
        }
    }
    mc_versions_in(&p.to_string_lossy()).pop()
}

fn import(job: &jobs::Job, folder: &str) -> Res<Value> {
    let p = expand(folder);
    if !p.is_dir() {
        return err(format!("Folder not found: {}", p.display()));
    }
    let base = if last(&p).eq_ignore_ascii_case("mods") { p.parent().unwrap_or(&p).to_path_buf() } else { p.clone() };
    let (jars, packs, shaders) = match last(&p).to_lowercase().as_str() {
        "resourcepacks" => (vec![], files_like(&p, &["zip"]), vec![]),
        "shaderpacks" => (vec![], vec![], files_like(&p, &["zip"])),
        _ => (files_like(&p, &["jar"]), files_like(&base.join("resourcepacks"), &["zip"]), files_like(&base.join("shaderpacks"), &["zip"])),
    };
    if jars.is_empty() && packs.is_empty() && shaders.is_empty() {
        return err("No mods (.jar), resource packs or shaders (.zip) in that folder.");
    }
    job.log(format!("Reading {} mods, {} resource packs and {} shaders...", jars.len(), packs.len(), shaders.len()));
    let files: Vec<PathBuf> = jars.iter().chain(&packs).chain(&shaders).cloned().collect();
    let hashes: Vec<(String, PathBuf)> = pmap(&files, 4, |f| sha1_of(f)).into_iter().zip(files).filter_map(|(h, f)| Some((h?, f))).collect();
    job.progress(0.4);
    let mut cur = Map::new();
    for c in hashes.chunks(100) {
        let hs: Vec<&String> = c.iter().map(|x| &x.0).collect();
        if let Value::Object(o) = ask("POST", &format!("{MODRINTH}/version_files"), Some(&json!({"hashes": hs, "algorithm": "sha1"})))? {
            cur.extend(o);
        }
    }
    let mut ids: Vec<String> = cur.values().map(|v| text(&v["project_id"])).collect();
    ids.sort();
    ids.dedup();
    let projs = if ids.is_empty() { Default::default() } else { mr::projects(&ids)? };
    let found: Vec<Value> = ids.iter().filter_map(|i| projs.get(i)).map(mr::fav).collect();
    job.progress(0.8);
    let loader = compat::guess_loader(&jars);
    let mut c = cfg();
    let new: Vec<Value> = found.iter().filter(|f| !c.favorites().iter().any(|h| h["source"] == "modrinth" && h["id"] == f["id"])).cloned().collect();
    c.favorites_mut().extend(new.iter().cloned());
    if let Some(l) = loader {
        c.0["loader"] = json!(l);
        c.0["last"]["loader"] = json!(l);
    }
    c.save()?;
    job.log(format!("Added {} to your library.", new.len()));
    let unknown: Vec<Value> = hashes.iter().filter(|(h, _)| !cur.contains_key(h)).map(|(_, f)| json!({"name": last(f), "path": f, "guess": mc_versions_in(&last(f)).pop()})).collect();
    Ok(json!({"added": new.iter().map(|f| &f["name"]).collect::<Vec<_>>(), "already": found.len() - new.len(), "loader": loader, "unknown": unknown, "folder_version": folder_version(&p)}))
}

// ---- mods that catch up, and updates ----

fn check_watched() -> Vec<Value> {
    let watching: Vec<(String, Value)> = cfg().0["watch"].as_object().into_iter().flatten().map(|(k, v)| (k.clone(), v.clone())).collect();
    let got = pmap(&watching, 8, |(_, w)| {
        let l = text(&w["loader"]);
        mr::latest_for(&text(&w["id"]), &mr::watch_loaders(w["kind"].as_str().unwrap_or("mod"), &l), &text(&w["version"]), &Value::Null).ok().flatten()
    });
    let mut out = vec![];
    let mut c = cfg();
    for ((wk, w), v) in watching.into_iter().zip(got) {
        let Some(v) = v else { continue };
        let mut w = w;
        w["at"] = json!(now_iso());
        w["release"] = json!(text(&v["version_number"]));
        c.0["watch"].as_object_mut().unwrap().shift_remove(&wk);
        let cu = c.0["caught_up"].as_array_mut().unwrap();
        cu.retain(|x| !(x["key"] == w["key"] && x["version"] == w["version"]));
        if w["auto"] == true {
            w["auto_added"] = json!(true);
        }
        cu.push(w.clone());
        if w["auto"] == true && !c.favorites().iter().any(|f| f["source"] == "modrinth" && f["id"] == w["id"]) {
            c.favorites_mut().push(json!({"source": "modrinth", "id": w["id"], "slug": text(&w["slug"]), "name": w["name"], "icon": text(&w["icon"]),
                                          "desc": text(&w["desc"]), "url": text(&w["url"]), "kind": w["kind"]}));
        }
        out.push(w);
    }
    if !out.is_empty() {
        let _ = c.save();
    }
    drop(c);
    for w in out.iter().filter(|w| w["auto"] == true) {
        let (k, v) = (text(&w["key"]), text(&w["version"]));
        if list(&cfg().0["installs"]).iter().any(|r| r["version"] == v.as_str() && r["export"] != true) {
            jobs::start(move |j| apply_caught_up(j, &k, &v));
        }
    }
    out
}

fn apply_caught_up(job: &jobs::Job, key: &str, version: &str) -> Res<Value> {
    let recs: Vec<Value> = {
        let c = cfg();
        let hit = list(&c.0["caught_up"]).iter().find(|x| x["key"] == key && x["version"] == version).cloned();
        list(&c.0["installs"]).iter().filter(|r| {
            r["version"] == version && r["export"] != true && hit.as_ref().is_none_or(|h| h["loader"].is_null() || h["loader"] == r["loader"])
                && list(&c.0["loadouts"][&text(&r["loadout"])]["favorites"]).iter().any(|f| format!("{}:{}", text(&f["source"]), text(&f["id"])) == key)
        }).cloned().collect()
    };
    if recs.is_empty() {
        return err("None of your instances for that version use this mod. Install for it from the Install page.");
    }
    for r in &recs {
        job.log(format!("--- {}", text(&r["name"])));
        install::install(job, &install::request(r), false)?;
    }
    let mut c = cfg();
    c.0["caught_up"].as_array_mut().unwrap().retain(|x| !(x["key"] == key && x["version"] == version));
    c.save()?;
    Ok(json!({"instances": recs.iter().map(|r| &r["name"]).collect::<Vec<_>>(), "changes": job.changes()}))
}

/// Look up the newest build of every mod in every instance, without changing anything.
fn mod_updates(job: &jobs::Job) -> Res<Value> {
    let (recs, pins, names) = {
        let c = cfg();
        let recs: Vec<Value> = list(&c.0["installs"]).iter().filter(|r| r["export"] != true && Path::new(&text(&r["path"])).is_dir()).cloned().collect();
        let names: Map<String, Value> = c.loadouts().values().flat_map(|l| list(&l["favorites"])).map(|f| (format!("{}:{}", text(&f["source"]), text(&f["id"])), f.clone())).collect();
        (recs, c.0["pins"].clone(), names)
    };
    let mut rows = vec![]; // instance, kind, key, file, version
    for r in &recs {
        let mods = PathBuf::from(text(&r["path"]));
        for (kind, dir) in [("mod", mods.clone()), ("resourcepack", mods.with_file_name("resourcepacks")), ("shader", mods.with_file_name("shaderpacks"))] {
            let (m, v) = (read_json(&dir.join(install::MANIFEST)).unwrap_or(Value::Null), read_json(&dir.join(".modhub-versions.json")).unwrap_or(Value::Null));
            for (k, f) in m.as_object().into_iter().flatten().filter(|(k, _)| k.starts_with("modrinth:") && !list(&r["disabled"]).iter().any(|d| d == k.as_str())) {
                if dir.join(text(f)).exists() {
                    rows.push((r, kind, k.clone(), text(f), text(&v[k])));
                }
            }
        }
    }
    job.log(format!("Checking {} mods across {} instances...", rows.len(), recs.len()));
    let done = std::sync::atomic::AtomicUsize::new(0);
    let got = pmap(&rows, 8, |(r, kind, k, _, _)| {
        let (pid, gv, l) = (&k["modrinth:".len()..], text(&r["version"]), text(&r["loader"]));
        let pin = if *kind == "mod" { pins[format!("{pid}|{gv}|{l}")].clone() } else { Value::Null };
        let v = mr::latest_for(pid, &mr::watch_loaders(kind, &l), &gv, &pin).ok().flatten();
        job.progress(0.05 + 0.85 * (done.fetch_add(1, Ordering::Relaxed) + 1) as f64 / rows.len() as f64);
        v
    });
    let mut items = vec![];
    for ((r, kind, k, file, ver), v) in rows.iter().zip(got) {
        let Some((v, f)) = v.as_ref().and_then(|v| Some((v, mr::primary_file(v)?))) else { continue };
        if f["filename"] == file.as_str() {
            continue;
        }
        let fav = names.get(k).cloned().unwrap_or(json!({}));
        let from = if ver.is_empty() { re!(r"\.(jar|zip)$").replace(file, "").into_owned() } else { ver.clone() };
        items.push(json!({"instance": r["id"], "instance_name": r["name"], "version": r["version"], "loader": r["loader"], "key": k, "kind": kind, "name": text(&fav["name"]),
            "icon": text(&fav["icon"]), "url": text(&fav["url"]), "from": from, "to": text(&v["version_number"]),
            "date": text(&v["date_published"]).chars().take(10).collect::<String>(), "changelog": text(&v["changelog"]).chars().take(1500).collect::<String>()}));
    }
    let mut ids: Vec<String> = items.iter().filter(|i| i["name"] == "").map(|i| text(&i["key"])["modrinth:".len()..].to_string()).collect();
    ids.sort();
    ids.dedup();
    let known = if ids.is_empty() { Default::default() } else { mr::projects(&ids).unwrap_or_default() };
    for it in items.iter_mut().filter(|i| i["name"] == "") {
        let pid = text(&it["key"])["modrinth:".len()..].to_string();
        it["name"] = json!(pid);
        if let Some(f) = known.get(&pid).map(mr::fav) {
            for k in ["name", "icon", "url"] {
                it[k] = f[k].clone();
            }
        }
    }
    let out = json!({"at": now_iso(), "items": items, "instances": recs.len()});
    let mut c = cfg();
    c.0["mod_updates"] = out.clone();
    c.save()?;
    Ok(out)
}

fn apply_mod_updates(job: &jobs::Job, ids: Option<Vec<String>>) -> Res<Value> {
    let recs: Vec<Value> = {
        let c = cfg();
        let want = ids.filter(|i| !i.is_empty()).unwrap_or_else(|| list(&c.0["mod_updates"]["items"]).iter().map(|u| text(&u["instance"])).collect());
        list(&c.0["installs"]).iter().filter(|r| r["export"] != true && want.contains(&text(&r["id"]))).cloned().collect()
    };
    if recs.is_empty() {
        return err("Everything is already up to date.");
    }
    let mut sum = vec![];
    for (n, r) in recs.iter().enumerate() {
        job.log(format!("--- {} ({} of {})", text(&r["name"]), n + 1, recs.len()));
        sum.push(match install::install(job, &install::request(r), false) {
            Ok(x) => json!({"name": r["name"], "install_id": r["id"], "updates": x["updates"], "problems": x["problems"]}),
            Err(e) => json!({"name": r["name"], "error": e.0}),
        });
    }
    Ok(json!({"summary": sum, "mod_updates": cfg().0["mod_updates"]}))
}

// ---- instances ----

fn instance_mods(iid: &str) -> Res<Value> {
    let r = install::instance(iid)?;
    let dir = PathBuf::from(text(&r["path"]));
    if text(&r["path"]).is_empty() || !dir.is_dir() {
        return err("ModHub can only look inside instances it installed into a folder.");
    }
    let m = read_json(&dir.join(install::MANIFEST)).unwrap_or(Value::Null);
    let key_of = |f: &str| m.as_object().into_iter().flatten().find(|(_, v)| *v == f).map(|x| x.0.clone());
    let (favs, names) = {
        let c = cfg();
        let k = |f: &Value| format!("{}:{}", text(&f["source"]), text(&f["id"]));
        let names: Map<String, Value> = c.loadouts().values().flat_map(|l| list(&l["favorites"])).map(|f| (k(f), f.clone())).collect();
        let mine: Vec<String> = list(&c.0["loadouts"][&text(&r["loadout"])]["favorites"]).iter().map(k).collect();
        (if mine.is_empty() { names.keys().cloned().collect() } else { mine }, names)
    };
    let mut all: Vec<PathBuf> = fs::read_dir(&dir)?.flatten().map(|e| e.path()).filter(|p| last(p).ends_with(".jar") || last(p).ends_with(".jar.disabled")).collect();
    all.sort_by_key(|p| last(p).to_lowercase());
    let metas: Vec<compat::Meta> = all.iter().map(|p| compat::jar_meta(p)).collect();
    let mut mods: Vec<Value> = all.iter().zip(&metas).map(|(p, meta)| {
        let file = last(p);
        let on = file.ends_with(".jar");
        let key = key_of(&file).or_else(|| key_of(file.trim_end_matches(".disabled")));
        let f = key.as_ref().and_then(|k| names.get(k)).cloned().unwrap_or(json!({}));
        let source = match &key { Some(k) if favs.contains(k) => "library", Some(_) => "dependency", None => "hand" };
        json!({"file": file, "on": on, "id": meta.main.clone().unwrap_or_else(|| p.file_stem().unwrap().to_string_lossy().into()), "provides": meta.ids.iter().map(|x| &x.0).collect::<Vec<_>>(),
               "name": f["name"].as_str().unwrap_or(&meta.name), "icon": text(&f["icon"]), "version": meta.version, "source": source, "size": fs::metadata(p).map(|m| m.len()).unwrap_or(0),
               "needs": meta.needs()})
    }).collect();
    let mut by: Vec<(String, String)> = vec![];
    for m in &mods {
        for id in std::iter::once(&m["id"]).chain(list(&m["provides"])) {
            if !by.iter().any(|b| b.0 == text(id)) {
                by.push((text(id), text(&m["file"])));
            }
        }
    }
    for m in &mut mods {
        let nf: Vec<String> = list(&m["needs"]).iter().filter_map(|n| by.iter().find(|b| *n == b.0.as_str())).map(|b| b.1.clone()).filter(|f| m["file"] != f.as_str()).collect();
        m["needs_files"] = json!(nf);
    }
    let snap = mods.clone();
    for m in &mut mods {
        let nb: Vec<&Value> = snap.iter().filter(|o| o["on"] == true && list(&o["needs_files"]).contains(&m["file"])).map(|o| &o["file"]).collect();
        m["unneeded"] = json!(m["source"] == "dependency" && m["on"] == true && nb.is_empty());
        m["needed_by"] = json!(nb);
    }
    Ok(json!({"mods": mods, "instance": r["name"]}))
}

fn turn_off(iid: &str, file: &str) -> Res<Value> {
    let r = install::instance(iid).ok().filter(|r| !text(&r["path"]).is_empty());
    let Some(r) = r else { return err("ModHub can't change that instance.") };
    let dir = PathBuf::from(text(&r["path"]));
    let name = file.rsplit(['/', '\\']).next().unwrap_or("");
    let p = dir.join(name);
    if name.is_empty() || !name.to_lowercase().ends_with(".jar") || !p.is_file() {
        return err("That mod isn't in this instance any more.");
    }
    let key = read_json(&dir.join(install::MANIFEST)).and_then(|m| m.as_object()?.iter().find(|(_, v)| *v == name).map(|x| x.0.clone()));
    fs::rename(&p, dir.join(format!("{name}.disabled")))?;
    let mut c = cfg();
    if let (Some(k), Some(rec)) = (key, c.0["installs"].as_array_mut().unwrap().iter_mut().find(|r| r["id"] == iid)) {
        let mut d = list(&rec["disabled"]).to_vec();
        if !d.iter().any(|x| *x == k.as_str()) {
            d.push(json!(k));
        }
        rec["disabled"] = json!(d);
    }
    c.save()?;
    Ok(json!({"ok": true, "file": name}))
}

const PERF: &[(&str, &str)] = &[
    ("sodium", "Much faster graphics. Often doubles your FPS."), ("embeddium", "Faster graphics for Forge, based on Sodium."),
    ("lithium", "Faster game logic, so less lag from mobs, redstone and farms."), ("ferrite-core", "Uses noticeably less memory (RAM)."),
    ("entityculling", "Skips drawing mobs and block entities you can't see."), ("immediatelyfast", "Draws text, maps and the HUD faster."),
    ("modernfix", "Faster loading and lower memory use."), ("dynamic-fps", "Lowers FPS when the game is in the background, to save power."),
];
static PERF_CACHE: Mutex<Vec<Value>> = Mutex::new(vec![]);

fn perf(loader: &str, gv: &str) -> Vec<Value> {
    let missing: Vec<&str> = { let c = PERF_CACHE.lock().unwrap(); PERF.iter().map(|p| p.0).filter(|s| !c.iter().any(|p| p["slug"] == *s)).collect() };
    let got: Vec<Value> = pmap(&missing, 8, |s| get(&format!("{MODRINTH}/project/{s}"))).into_iter().flatten().filter(|p| !p.is_null()).collect();
    let all = { let mut c = PERF_CACHE.lock().unwrap(); c.extend(got); c.clone() };
    let have: Vec<String> = cfg().favorites().iter().filter(|f| f["source"] == "modrinth").map(|f| text(&f["id"])).collect();
    PERF.iter().filter(|(s, _)| *s != "embeddium" || loader == "forge").filter_map(|(s, why)| {
        let p = all.iter().find(|p| p["slug"] == *s)?;
        let runs = list(&p["loaders"]).iter().any(|l| mr::search_loaders(loader).iter().any(|x| l == x));
        let reason = if !runs { Some(format!("not made for {}", crate::loader_name(loader))) }
            else if !gv.is_empty() && !list(&p["game_versions"]).iter().any(|g| g == gv) { Some(format!("not out for {gv} yet")) } else { None };
        let mut f = mr::fav(p);
        f["why"] = json!(why);
        f["available"] = json!(reason.is_none());
        f["reason"] = json!(reason);
        f["in_library"] = json!(have.contains(&text(&p["id"])));
        Some(f)
    }).collect()
}

fn fetch_notice() {
    let Ok(raw) = json_tries("GET", &format!("https://raw.githubusercontent.com/stefantay25-ux/modhub/main/notice.json?t={}", unix() as u64 / 300), None, 1) else { return };
    let cut = |k: &str, n: usize| text(&raw[k]).trim().chars().take(n).collect::<String>();
    let notice = if raw["id"].is_string() && !cut("text", 280).is_empty() {
        json!({"id": cut("id", 40), "text": cut("text", 280), "link": Some(cut("link", 300)).filter(|l| l.starts_with("https://")).unwrap_or_default(), "label": cut("label", 30), "until": cut("until", 20)})
    } else {
        Value::Null
    };
    let mut c = cfg();
    if c.0["notice"] != notice {
        c.0["notice"] = notice;
        let _ = c.save();
    }
}

/// Quiet work while ModHub is open.
pub fn background() {
    fetch_versions();
    fetch_notice();
    let mut n = 0u32;
    loop {
        std::thread::sleep(Duration::from_secs(30 * 60));
        n += 1;
        fetch_versions();
        fetch_notice();
        if n % 2 == 0 {
            check_watched();
        }
    }
}

// ---- requests ----

fn favorites() -> Res<Value> {
    Ok(json!({"favorites": cfg().favorites()}))
}
fn change(f: impl FnOnce(&mut Cfg) -> Res<()>) -> Res<()> {
    let mut c = cfg();
    f(&mut c)?;
    c.save()
}
/// Your own files that no loadout uses any more.
fn drop_unused(gone: &[Value]) {
    let used = cfg().local_ids();
    for id in gone.iter().filter(|f| f["source"] == "local").map(|f| text(&f["id"])).filter(|i| !used.contains(i) && re!(r"^[\w-]+$").is_match(i)) {
        let _ = fs::remove_dir_all(local_dir().join(id));
    }
}
fn clean_fav(m: &Value) -> Value {
    let mut o = Map::new();
    for k in ["source", "id", "slug", "name", "icon", "desc", "url", "kind"] {
        o.insert(k.into(), m[k].clone());
    }
    if text(&m["kind"]).is_empty() {
        o.insert("kind".into(), json!("mod"));
    }
    Value::Object(o)
}

pub fn call(path: &str, b: &Value) -> Res<Value> {
    let s = |k: &str| text(&b[k]).trim().to_string();
    let kind = || match b["kind"].as_str() { Some(k @ ("resourcepack" | "shader")) => k, _ => "mod" };
    let loader = || LOADERS.iter().find(|l| b["loader"] == **l).copied().unwrap_or("fabric");
    match path {
        "/api/ping" => Ok(json!({"ok": true, "app": "modhub"})),
        "/api/state" => state(),
        "/api/versions" => {
            let old = VERSIONS.lock().unwrap().1.is_none_or(|t| t.elapsed() > Duration::from_secs(60));
            if b["refresh"] == true && old {
                fetch_versions();
            }
            Ok(versions_view())
        }
        "/api/versions/seen" => {
            let n = newest_release();
            change(|c| {
                if let Some(n) = n {
                    c.0["seen_newest"] = json!(n);
                }
                c.0.as_object_mut().unwrap().shift_remove("newest_check");
                Ok(())
            })?;
            Ok(versions_view())
        }
        "/api/search" => Ok(match mr::search(&s("q"), b["loader"].as_str().filter(|l| !l.is_empty()), 20, kind(), None, None) {
            Ok(r) => json!({"results": r, "errors": []}),
            Err(e) => json!({"results": [], "errors": [format!("Modrinth search didn't work: {e}")]}),
        }),
        "/api/discover" => mr::discover(kind(), &s("version"), loader()),
        "/api/project" => {
            if !re!(r"^[\w.-]{1,64}$").is_match(&s("id")) {
                return err("Bad project.");
            }
            mr::page(&s("id"), &s("version"), loader())
        }
        "/api/favorites/add" => {
            let m = &b["mod"];
            if m["source"] != "modrinth" || text(&m["id"]).is_empty() {
                return err("Bad mod.");
            }
            change(|c| {
                if !c.favorites().iter().any(|f| f["source"] == m["source"] && text(&f["id"]) == text(&m["id"])) {
                    c.favorites_mut().push(clean_fav(m));
                }
                Ok(())
            })?;
            favorites()
        }
        "/api/favorites/remove" => {
            let mut gone = vec![];
            change(|c| {
                c.favorites_mut().retain(|f| {
                    let hit = f["source"] == b["source"] && text(&f["id"]) == s("id");
                    if hit {
                        gone.push(f.clone());
                    }
                    !hit
                });
                Ok(())
            })?;
            drop_unused(&gone);
            favorites()
        }
        "/api/loadouts/switch" => {
            change(|c| {
                if !c.loadouts().contains_key(&s("id")) {
                    return err("That loadout doesn't exist.");
                }
                c.0["active_loadout"] = json!(s("id"));
                Ok(())
            })?;
            state()
        }
        "/api/loadouts/create" | "/api/loadouts/rename" => {
            let name: String = s("name").chars().take(40).collect();
            let new = path.ends_with("create");
            change(|c| {
                if name.is_empty() || (!new && !c.loadouts().contains_key(&s("id"))) {
                    return err("Give the loadout a name.");
                }
                if c.loadouts().iter().any(|(k, v)| (new || *k != s("id")) && text(&v["name"]).to_lowercase() == name.to_lowercase()) {
                    return err(format!("You already have a loadout called {name}."));
                }
                if new {
                    let id = crate::new_id()[..8].to_string();
                    let favs = if b["copy"] == true { json!(c.favorites()) } else { json!([]) };
                    c.loadouts_mut().insert(id.clone(), json!({"name": name, "favorites": favs}));
                    c.0["active_loadout"] = json!(id);
                } else {
                    c.loadouts_mut()[&s("id")]["name"] = json!(name);
                    for r in c.0["installs"].as_array_mut().unwrap().iter_mut().filter(|r| r["loadout"] == s("id").as_str()) {
                        r["loadout_name"] = json!(name);
                    }
                }
                Ok(())
            })?;
            state()
        }
        "/api/loadouts/delete" => {
            let mut gone = Value::Null;
            change(|c| {
                if !c.loadouts().contains_key(&s("id")) {
                    return err("That loadout doesn't exist.");
                }
                if c.loadouts().len() == 1 {
                    return err("You need at least one loadout.");
                }
                gone = c.loadouts_mut().shift_remove(&s("id")).unwrap();
                if c.active() == s("id") {
                    c.0["active_loadout"] = json!(c.loadouts().keys().next().unwrap());
                }
                Ok(())
            })?;
            if re!(r"^[A-Za-z0-9_-]{1,64}$").is_match(&s("id")) {
                let _ = fs::remove_file(data_dir().join("covers").join(format!("{}.png", s("id"))));
            }
            drop_unused(list(&gone["favorites"]));
            state()
        }
        "/api/theme" => {
            let mut t = json!({});
            change(|c| {
                let cur = theme_of(&c.0);
                let mut want = cur.clone();
                if b["reset"] == true {
                    want = json!({"mode": cur["mode"]});
                } else {
                    for (k, v) in b.as_object().unwrap() {
                        if cur.get(k).is_some() {
                            want[k] = v.clone();
                        }
                    }
                }
                t = theme_of(&json!({ "theme": want }));
                c.0["theme"] = t.clone();
                Ok(())
            })?;
            Ok(json!({ "theme": t }))
        }
        "/api/settings" => {
            change(|c| {
                if LOADERS.iter().any(|l| b["loader"] == *l) {
                    c.0["loader"] = b["loader"].clone();
                }
                if let Some(p) = b["paths"].as_object() {
                    c.0["paths"] = Value::Object(p.iter().filter_map(|(k, v)| Some((k.clone(), json!(v.as_str().map(str::trim).filter(|v| !v.is_empty())?)))).collect());
                }
                Ok(())
            })?;
            state()
        }
        "/api/check" => {
            let (v, l) = (s("version"), loader());
            Ok(jobs::start(move |j| install::check_job(j, &v, l)))
        }
        "/api/install" => {
            let b = b.clone();
            Ok(jobs::start(move |j| install::install(j, &b, true)))
        }
        "/api/import" => {
            let f = s("folder");
            Ok(jobs::start(move |j| import(j, &f)))
        }
        "/api/job" => jobs::view(&s("id"), b["since"].as_u64().unwrap_or(0) as usize),
        "/api/open" => {
            // only folders ModHub itself installed into, or its own
            let ok = { let c = cfg(); list(&c.0["installs"]).iter().any(|r| !s("path").is_empty() && r["open"] == s("path").as_str()) };
            if !ok {
                return err("Not allowed");
            }
            let p = PathBuf::from(s("path"));
            open_path(if p.is_dir() { &p } else { p.parent().unwrap_or(&p) });
            Ok(json!({"ok": true}))
        }
        "/api/mod_folders" => { let c = cfg().0.clone(); Ok(json!({"folders": mod_folders(&c)})) }
        "/api/settings_sources" => { let c = cfg().0.clone(); Ok(json!({"sources": settings_sources(&c)})) }
        "/api/instances/update" => { let i = s("id"); Ok(jobs::start(move |j| install::update_one(j, &i))) }
        "/api/instances/update_all" => Ok(jobs::start(install::update_all)),
        "/api/instances/check" => {
            let i = s("id");
            Ok(jobs::start(move |j| {
                let r = install::instance(&i)?;
                let dir = PathBuf::from(text(&r["path"]));
                if r["export"] == true || text(&r["path"]).is_empty() {
                    return err("ModHub can only check instances it installed into a folder.");
                }
                if !dir.is_dir() {
                    return err(format!("{}'s mods folder is gone.", text(&r["name"])));
                }
                let p = compat::check_and_fix(j, &dir, &text(&r["version"]), &text(&r["loader"]), true);
                Ok(json!({"problems": p, "install_id": i, "instance": r["name"]}))
            }))
        }
        "/api/instances/remove" => {
            change(|c| { c.0["installs"].as_array_mut().unwrap().retain(|r| r["id"] != s("id").as_str()); Ok(()) })?;
            state()
        }
        "/api/instance/mods" => instance_mods(&s("id")),
        "/api/instance/mod_off" => { turn_off(&s("id"), &s("file"))?; instance_mods(&s("id")) }
        "/api/problems/turn_off" => turn_off(&s("id"), &s("file")),
        "/api/mods/updates" => Ok(jobs::start(mod_updates)),
        "/api/mods/updates/apply" => {
            let ids = b["instances"].as_array().map(|a| a.iter().map(text).collect());
            Ok(jobs::start(move |j| apply_mod_updates(j, ids)))
        }
        "/api/perf" => Ok(json!({"mods": perf(loader(), &s("version"))})),
        "/api/perf/add" => {
            let all = PERF_CACHE.lock().unwrap().clone();
            let mut added = vec![];
            change(|c| {
                for p in all.iter().filter(|p| list(&b["ids"]).contains(&p["id"])) {
                    if !c.favorites().iter().any(|f| f["source"] == "modrinth" && f["id"] == p["id"]) {
                        c.favorites_mut().push(clean_fav(&mr::fav(p)));
                        added.push(p["title"].clone());
                    }
                }
                Ok(())
            })?;
            Ok(json!({"added": added, "favorites": cfg().favorites()}))
        }
        "/api/watch/check" => {
            let f = check_watched();
            let c = cfg();
            Ok(json!({"found": f, "caught_up": c.0["caught_up"], "watching": c.0["watch"].as_object().map(Map::len)}))
        }
        "/api/watch/add" => {
            let (m, v) = (&b["mod"], s("version"));
            let pid = text(&m["id"]);
            if !re!(r"^[\w.-]{1,64}$").is_match(&pid) || !re!(r"^[\w.+-]{1,40}$").is_match(&v) {
                return err("Pick a Minecraft version first.");
            }
            let cut = |k: &str, n: usize| text(&m[k]).chars().take(n).collect::<String>();
            let k = match m["kind"].as_str() { Some(k @ ("resourcepack" | "shader")) => k, _ => "mod" };
            let name = Some(cut("name", 80)).filter(|n| !n.is_empty()).unwrap_or(pid.clone());
            change(|c| {
                let w = c.0["watch"].as_object_mut().unwrap().entry(format!("modrinth:{pid}|{v}|{}", loader())).or_insert(json!({}));
                let since = w["since"].as_str().map(String::from).unwrap_or_else(now_iso);
                *w = json!({"key": format!("modrinth:{pid}"), "id": pid, "kind": k, "name": name, "icon": cut("icon", 400), "url": cut("url", 400), "slug": cut("slug", 80),
                            "desc": cut("desc", 300), "version": v, "loader": loader(), "since": since, "manual": true, "auto": b["auto"] == true});
                Ok(())
            })?;
            state()
        }
        "/api/watch/remove" => { change(|c| { c.0["watch"].as_object_mut().unwrap().shift_remove(&s("wk")); Ok(()) })?; state() }
        "/api/watch/auto" => {
            change(|c| { if let Some(w) = c.0["watch"].get_mut(s("wk")) { w["auto"] = json!(b["on"] == true); } Ok(()) })?;
            state()
        }
        "/api/caught_up/apply" => { let (k, v) = (s("key"), s("version")); Ok(jobs::start(move |j| apply_caught_up(j, &k, &v))) }
        "/api/caught_up/dismiss" => {
            change(|c| { c.0["caught_up"].as_array_mut().unwrap().retain(|x| !(x["key"] == s("key").as_str() && x["version"] == s("version").as_str())); Ok(()) })?;
            state()
        }
        "/api/crashes/dismiss" => {
            change(|c| { c.0["crashes"].as_array_mut().unwrap().retain(|x| x["install_id"] != s("id").as_str()); Ok(()) })?;
            Ok(json!({"crashes": cfg().0["crashes"]}))
        }
        "/api/notice/dismiss" => {
            change(|c| {
                let id = c.0["notice"]["id"].clone();
                if id.is_string() {
                    let mut d = list(&c.0["notices_dismissed"]).to_vec();
                    d.push(id);
                    c.0["notices_dismissed"] = json!(d[d.len().saturating_sub(21)..]);
                }
                Ok(())
            })?;
            Ok(json!({"notice": null}))
        }
        "/api/secret" => {
            let n = s("name");
            if !SECRETS.contains(&n.as_str()) {
                return err("That's not a secret.");
            }
            let mut found: Vec<Value> = list(&cfg().0["secrets"]).to_vec();
            let new = !found.iter().any(|x| *x == n.as_str());
            if new {
                found.push(json!(n));
                change(|c| { c.0["secrets"] = json!(found); Ok(()) })?;
            }
            Ok(json!({"secrets": found, "new": new}))
        }
        "/api/focus" => Ok(json!({"focused": false})),
        "/api/update/status" | "/api/update/check" => Ok(json!({"update": null, "update_last_check": null})),
        "/api/crashes/scan" => Ok(json!({"crashes": cfg().0["crashes"]})),
        "/api/share/pending" => Ok(json!({"code": null})),
        "/api/quit" => {
            std::thread::spawn(|| { std::thread::sleep(Duration::from_millis(300)); std::process::exit(0) });
            Ok(json!({"ok": true}))
        }
        p if p.starts_with("/api/") => {
            let _ = enc; // every address the page knows ends up here until it's moved over
            Err(UserError("This part isn't in Beta Massive yet. It still works in your normal ModHub.".into()))
        }
        _ => err("Not found"),
    }
}
