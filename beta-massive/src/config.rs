//! Your library and settings, in one JSON file. Anything this version doesn't know is kept as it is,
//! so switching between ModHub versions never loses a setting.
use crate::files::{expand, home, read_json, write_atomic};
use crate::Res;
use serde_json::{json, Map, Value};
use std::path::PathBuf;
use std::sync::{Mutex, MutexGuard, OnceLock};

/// Beta Massive keeps its own folder, so it can't harm the library the public version uses.
pub fn data_dir() -> PathBuf {
    std::env::var_os("MODHUB_DATA").map(PathBuf::from).unwrap_or_else(|| home().join(".modhub-beta-massive"))
}
pub fn local_dir() -> PathBuf {
    data_dir().join("files")
}

pub struct Cfg(pub Value);

static CFG: OnceLock<Mutex<Cfg>> = OnceLock::new();

pub fn cfg() -> MutexGuard<'static, Cfg> {
    CFG.get_or_init(|| Mutex::new(Cfg::load())).lock().unwrap_or_else(|e| e.into_inner())
}

/// First run: bring a copy of the public version's library along. The original is only read.
pub fn first_run_copy() {
    let (old, new) = (home().join(".modhub"), data_dir());
    if new.join("config.json").exists() || std::env::var_os("MODHUB_DATA").is_some() {
        return;
    }
    let Some(mut c) = read_json(&old.join("config.json")) else { return };
    if let Some(o) = c.as_object_mut() {
        // your GitHub token stays with the public version; the rest describes that copy, not this one
        for k in ["dev_github_token", "native_broken", "app_switch", "update_last_check", "just_updated", "live_hosted"] {
            o.remove(k);
        }
    }
    for d in ["files", "covers"] {
        if old.join(d).is_dir() {
            if let Err(e) = crate::files::copy_dir(&old.join(d), &new.join(d)) {
                eprintln!("Couldn't copy all of your {d}: {e}");
            }
        }
    }
    if let Err(e) = write_atomic(&new.join("config.json"), serde_json::to_string_pretty(&c).unwrap().as_bytes(), true) {
        eprintln!("Couldn't copy your mods: {e}");
    }
}

fn previous() -> PathBuf {
    data_dir().join("config.json.previous")
}
/// Copies of your library from the last days, oldest first.
fn backups() -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = std::fs::read_dir(data_dir().join("library-backups")).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "json")).collect();
    v.sort();
    v
}
/// Every few hours, put the last good library aside before it changes. Keys and tokens stay out of the copies.
fn keep_copy() {
    let old = backups();
    let fresh = |p: &PathBuf| std::fs::metadata(p).and_then(|m| m.modified()).ok().and_then(|t| t.elapsed().ok()).is_none_or(|a| a.as_secs() < 4 * 3600);
    if old.last().is_some_and(fresh) {
        return;
    }
    let Some(mut c) = read_json(&data_dir().join("config.json")) else { return };
    if let Some(o) = c.as_object_mut() {
        for k in ["dev_github_token", "gemini", "cf_key", "library_note"] {
            o.remove(k);
        }
    }
    let to = data_dir().join("library-backups").join(format!("{}.json", chrono::Local::now().format("%Y-%m-%d %H-%M-%S")));
    if write_atomic(&to, c.to_string().as_bytes(), true).is_ok() {
        for p in old.iter().rev().skip(11) {
            let _ = std::fs::remove_file(p);
        }
    }
}

fn default(o: &mut Map<String, Value>, k: &str, v: Value) {
    if !o.contains_key(k) {
        o.insert(k.into(), v);
    }
}

impl Cfg {
    fn load() -> Cfg {
        let path = data_dir().join("config.json");
        let mut raw = read_json(&path).filter(Value::is_object);
        if raw.is_none() && path.exists() {
            // never write over a file that couldn't be read: put it aside, and go back to the last good copy
            let aside = path.with_extension("json.unreadable");
            if std::fs::rename(&path, &aside).is_err() {
                let _ = std::fs::copy(&path, &aside);
            }
            // first the one from just before the last change, then the copies from the last days
            let good = std::iter::once(previous()).chain(backups().into_iter().rev()).find_map(|p| Some((read_json(&p).filter(|c| c["loadouts"].is_object())?, p)));
            let when = |p: &PathBuf| std::fs::metadata(p).and_then(|m| m.modified()).ok().map(|t| chrono::DateTime::<chrono::Local>::from(t).format("%Y-%m-%d %H-%M").to_string());
            let note = json!({"found": good.is_some(), "from": good.as_ref().and_then(|g| when(&g.1))});
            let mut c = good.map(|g| g.0).unwrap_or_else(|| json!({}));
            c["library_note"] = note;
            raw = Some(c);
        }
        let mut c = raw.unwrap_or_else(|| json!({}));
        let o = c.as_object_mut().unwrap();
        if !o.get("loadouts").and_then(Value::as_object).is_some_and(|l| !l.is_empty()) {
            let favs = o.get("favorites").filter(|f| f.is_array()).cloned().unwrap_or(json!([]));
            o.insert("loadouts".into(), json!({"main": {"name": "My mods", "favorites": favs}}));
            o.insert("active_loadout".into(), json!("main"));
        }
        o.remove("favorites"); // the active loadout's list is the only one
        let had_cf = o.remove("cf_key").is_some();
        let active = o.get("active_loadout").and_then(Value::as_str).unwrap_or("").to_string();
        let los = o["loadouts"].as_object_mut().unwrap();
        let first = los.keys().next().cloned().unwrap();
        let known = los.contains_key(&active);
        for lo in los.values_mut() {
            if !lo["favorites"].is_array() {
                lo["favorites"] = json!([]);
            }
            for f in lo["favorites"].as_array_mut().unwrap() {
                if f["kind"].is_null() {
                    f["kind"] = json!("mod");
                }
                if f["source"] == "curseforge" {
                    let id = format!("cf{}", text(&f["id"]));
                    f["source"] = json!("local");
                    f["id"] = json!(id);
                    f["files"] = json!([]);
                    f["from_curseforge"] = json!(true);
                }
            }
        }
        if !known {
            o.insert("active_loadout".into(), json!(first));
        }
        for (k, v) in [("loader", json!("fabric")), ("paths", json!({})), ("last", json!({})), ("ports", json!({})), ("installs", json!([])),
                       ("watch", json!({})), ("caught_up", json!([])), ("crashes", json!([]))] {
            default(o, k, v);
        }
        if o.get("fluid_default").and_then(Value::as_bool) != Some(true) {
            o.insert("fluid_default".into(), json!(true));
            if let Some(t) = o.get_mut("theme").and_then(Value::as_object_mut) {
                if t.get("motion").and_then(Value::as_str).unwrap_or("full") == "full" {
                    t.insert("motion".into(), json!("fluid"));
                }
            }
        }
        let c = Cfg(c);
        if had_cf {
            let _ = c.save();
        }
        c
    }

    pub fn save(&self) -> Res<()> {
        keep_copy();
        let path = data_dir().join("config.json");
        if path.exists() {
            let _ = std::fs::copy(&path, previous());
        }
        write_atomic(&data_dir().join("config.json"), serde_json::to_string_pretty(&self.0).unwrap().as_bytes(), true)?;
        Ok(())
    }

    pub fn active(&self) -> String {
        self.0["active_loadout"].as_str().unwrap_or("").to_string()
    }
    pub fn favorites(&self) -> &Vec<Value> {
        self.0["loadouts"][&self.active()]["favorites"].as_array().unwrap()
    }
    pub fn favorites_mut(&mut self) -> &mut Vec<Value> {
        let a = self.active();
        self.0["loadouts"][&a]["favorites"].as_array_mut().unwrap()
    }
    pub fn loadouts(&self) -> &Map<String, Value> {
        self.0["loadouts"].as_object().unwrap()
    }
    pub fn loadouts_mut(&mut self) -> &mut Map<String, Value> {
        self.0["loadouts"].as_object_mut().unwrap()
    }
    /// The ids of your own files that some loadout still uses.
    pub fn local_ids(&self) -> Vec<String> {
        self.loadouts().values().flat_map(|l| l["favorites"].as_array().unwrap()).filter(|f| f["source"] == "local").map(|f| text(&f["id"])).collect()
    }
}

/// An id or name as text, whether it was saved as text or a number.
pub fn text(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Null => String::new(),
        o => o.to_string(),
    }
}

pub fn default_paths() -> Vec<(&'static str, PathBuf)> {
    let h = home();
    let base = if cfg!(windows) {
        std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or_else(|| h.join("AppData").join("Roaming"))
    } else if cfg!(target_os = "macos") {
        h.join("Library").join("Application Support")
    } else {
        h.join(".local").join("share")
    };
    let official = if cfg!(windows) { base.join(".minecraft") } else if cfg!(target_os = "macos") { base.join("minecraft") } else { h.join(".minecraft") };
    let mut prism = base.join("PrismLauncher");
    if cfg!(target_os = "linux") && !prism.exists() {
        let flat = h.join(".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher");
        if flat.exists() {
            prism = flat;
        }
    }
    let cf = if cfg!(target_os = "macos") { h.join("Documents").join("curseforge").join("minecraft") } else { h.join("curseforge").join("minecraft") };
    vec![("official", official), ("prism", prism), ("modrinth_app", base.join("ModrinthApp")), ("curseforge_app", cf)]
}

pub fn launcher_path(c: &Value, key: &str) -> PathBuf {
    match c["paths"][key].as_str().filter(|s| !s.is_empty()) {
        Some(p) => expand(p),
        None => default_paths().into_iter().find(|(k, _)| *k == key).map(|(_, p)| p).unwrap_or_default(),
    }
}
