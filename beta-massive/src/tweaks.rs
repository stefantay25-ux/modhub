//! Changing mods' settings with switches and sliders instead of editing config files by hand.
use crate::care::rec;
use crate::config::{data_dir, text};
use crate::crash::minecraft_running;
use crate::files::*;
use crate::{err, re, Res};
use serde_json::{json, Value};
use std::fs;
use std::path::{Path, PathBuf};
use toml_edit::{DocumentMut, Item};

const MAX: u64 = 400_000;

fn root(iid: &str) -> Res<PathBuf> {
    let r = rec(iid)?;
    Ok(Path::new(&text(&r["path"])).parent().map(|g| g.join("config")).unwrap_or_default())
}
fn find(iid: &str, rel: &str) -> Res<PathBuf> {
    let root = root(iid)?;
    if !kinds().contains(&ext(rel).as_str()) || rel.split(['/', '\\']).any(|p| p.is_empty() || p == ".." || p.contains(':')) {
        return err("That isn't a settings file.");
    }
    let p = root.join(rel);
    if !p.canonicalize().is_ok_and(|p| root.canonicalize().is_ok_and(|r| p.starts_with(r))) {
        return err("That settings file isn't there any more.");
    }
    Ok(p)
}
fn ext(p: &str) -> String {
    Path::new(p).extension().unwrap_or_default().to_string_lossy().to_lowercase()
}
fn kinds() -> [&'static str; 4] {
    ["json", "toml", "properties", "json5"]
}
/// The settings as they were before ModHub first changed them.
pub fn original(iid: &str, rel: &str) -> PathBuf {
    let id = &crate::net::hex(&<sha1::Sha1 as sha1::Digest>::digest(iid))[..12];
    data_dir().join("config-backups").join(id).join(rel)
}

/// "maxFrameRate" and "max_frame_rate" as "Max frame rate".
fn words(k: &str) -> String {
    let s = re!(r"([a-z0-9])([A-Z])").replace_all(k, "$1 $2").replace(['_', '-', '.'], " ");
    let mut out = vec![];
    for (i, w) in s.split_whitespace().enumerate() {
        let shout = w.len() > 1 && w.chars().all(|c| c.is_uppercase() || c.is_ascii_digit());
        let w = if shout { w.to_string() } else { w.to_lowercase() };
        out.push(if i == 0 { w.chars().next().unwrap().to_uppercase().collect::<String>() + &w[w.chars().next().unwrap().len_utf8()..] } else { w });
    }
    out.join(" ")
}

/// One setting. Mods often write the range or the choices in the comment above it.
fn entry(path: &[String], v: Value, note: &str) -> Value {
    let mut e = json!({"path": path, "name": words(path.last().map(String::as_str).unwrap_or("")), "group": path[..path.len().saturating_sub(1)].iter().map(|p| words(p)).collect::<Vec<_>>().join(" / "), "value": v});
    e["type"] = json!(match &v { Value::Bool(_) => "switch", Value::Number(n) => if n.is_f64() { "decimal" } else { "number" }, _ => "text" });
    let mut help = vec![];
    for l in note.lines().map(|l| l.trim().trim_start_matches(['#', '/', '!']).trim()).filter(|l| !l.is_empty()) {
        if let Some(m) = re!(r"(?i)range:?\s*\[?(-?[\d.]+(?:E-?\d+)?)\s*(?:~|-|to|,|\.\.)\s*(-?[\d.]+(?:E-?\d+)?)").captures(l) {
            if let (Ok(a), Ok(b)) = (m[1].parse::<f64>(), m[2].parse::<f64>()) {
                if v.is_number() && a < b {
                    e["min"] = json!(a);
                    e["max"] = json!(b);
                    continue;
                }
            }
        }
        if let Some(m) = re!(r"(?i)(?:allowed values|valid values|options|possible values):\s*\[?([^\]]+)\]?").captures(l).filter(|_| v.is_string()) {
            let c: Vec<&str> = m[1].split(',').map(|x| x.trim().trim_matches(['"', '\''])).filter(|x| !x.is_empty()).collect();
            if c.len() > 1 && c.iter().any(|x| v == *x) {
                e["choices"] = json!(c);
                e["type"] = json!("choice");
                continue;
            }
        }
        if !l.to_lowercase().starts_with("default") {
            help.push(l.to_string());
        }
    }
    e["help"] = json!(help.join(" ").chars().take(300).collect::<String>());
    e
}

fn from_json(v: &Value, path: &mut Vec<String>, out: &mut Vec<Value>) {
    if let Some(o) = v.as_object() {
        for (k, x) in o {
            path.push(k.clone());
            match x {
                Value::Object(_) => from_json(x, path, out),
                Value::Bool(_) | Value::Number(_) | Value::String(_) if !k.starts_with(['_', '$']) => out.push(entry(path, x.clone(), "")),
                _ => {}
            }
            path.pop();
        }
    }
}
fn from_toml(t: &toml_edit::Table, path: &mut Vec<String>, out: &mut Vec<Value>) {
    for (k, x) in t.iter() {
        path.push(k.into());
        match x {
            Item::Table(s) => from_toml(s, path, out),
            Item::Value(v) => {
                let j = if let Some(b) = v.as_bool() { json!(b) } else if let Some(i) = v.as_integer() { json!(i) } else if let Some(f) = v.as_float() { json!(f) } else if let Some(s) = v.as_str() { json!(s) } else { Value::Null };
                let note = t.key(k).and_then(|k| k.leaf_decor().prefix()).and_then(|p| p.as_str()).unwrap_or("").to_string();
                if !j.is_null() {
                    out.push(entry(path, j, &note));
                }
            }
            _ => {}
        }
        path.pop();
    }
}
fn guess(s: &str) -> Value {
    match s {
        "true" => json!(true),
        "false" => json!(false),
        _ => s.parse::<i64>().map(|i| json!(i)).ok().filter(|_| !s.starts_with('+') && (s == "0" || !s.starts_with('0'))).or_else(|| s.parse::<f64>().ok().filter(|f| f.is_finite() && s.contains('.')).map(|f| json!(f))).unwrap_or(json!(s)),
    }
}
fn read(p: &Path, rel: &str) -> Option<Vec<Value>> {
    if fs::metadata(p).ok()?.len() > MAX {
        return None;
    }
    let t = fs::read_to_string(p).ok()?;
    let mut out = vec![];
    match ext(rel).as_str() {
        "json" | "json5" => from_json(&serde_json::from_str(&t).ok()?, &mut vec![], &mut out),
        "toml" => from_toml(t.parse::<DocumentMut>().ok()?.as_table(), &mut vec![], &mut out),
        _ => {
            let mut note = String::new();
            for l in t.lines() {
                if l.trim_start().starts_with(['#', '!']) {
                    note += l;
                    note.push('\n');
                } else if let Some((k, v)) = l.split_once('=').filter(|_| !l.ends_with('\\')) {
                    let mut e = entry(&[k.trim().to_string()], guess(v.trim()), &note);
                    e["group"] = json!("");
                    out.push(e);
                    note.clear();
                } else {
                    note.clear();
                }
            }
        }
    }
    Some(out)
}

/// Every mod in this instance whose settings ModHub understands.
pub fn files(iid: &str) -> Res<Value> {
    let r = rec(iid)?;
    let dir = root(iid)?;
    let mods: Vec<(String, String)> = crate::compat::jars_in(Path::new(&text(&r["path"]))).iter().map(|j| crate::compat::jar_meta(j)).filter_map(|m| Some((m.main?, m.name))).collect();
    let mut all = vec![];
    crate::install::walk(&dir, &mut all);
    all.sort();
    let mut out = vec![];
    for f in all.iter().take(2000) {
        let rel = f.strip_prefix(&dir).unwrap().to_string_lossy().replace('\\', "/");
        if !kinds().contains(&ext(&rel).as_str()) {
            continue;
        }
        let n = read(f, &rel).map(|v| v.len()).unwrap_or(0);
        if n == 0 {
            continue;
        }
        let plain = |s: &str| s.to_lowercase().replace(['-', '_', ' '], "");
        let stem = plain(rel.split('/').next().unwrap().split('.').next().unwrap());
        // the longest matching id, so "sodium-extra" isn't taken for "sodium"
        let m = mods.iter().filter(|(id, _)| stem.starts_with(&plain(id))).max_by_key(|(id, _)| id.len());
        out.push(json!({"file": rel, "mod": m.map(|m| m.1.clone()).unwrap_or(words(rel.rsplit('/').next().unwrap().rsplit_once('.').unwrap().0)), "known": m.is_some(), "count": n, "changed": original(iid, &rel).exists()}));
    }
    out.sort_by_key(|f| (f["known"] != true, text(&f["mod"]).to_lowercase()));
    Ok(json!({"files": out, "instance": r["name"], "running": minecraft_running()}))
}
pub fn open(iid: &str, rel: &str) -> Res<Value> {
    let p = find(iid, rel)?;
    match read(&p, rel) {
        Some(s) => Ok(json!({"file": rel, "settings": s, "changed": original(iid, rel).exists()})),
        None => err("ModHub can't read that settings file."),
    }
}

/// The new value in the same shape as the old one: a mod expecting a whole number must not get text.
fn fit(old: &Value, new: &Value) -> Option<Value> {
    match old {
        Value::Bool(_) => new.as_bool().map(|b| json!(b)),
        Value::Number(n) if n.is_f64() => new.as_f64().filter(|f| f.is_finite()).map(|f| json!(f)),
        Value::Number(_) => new.as_f64().filter(|f| f.fract() == 0.0 && f.abs() < 9e15).map(|f| json!(f as i64)),
        Value::String(_) => new.as_str().filter(|s| s.len() < 4000 && !s.contains(['\n', '\r'])).map(|s| json!(s)),
        _ => None,
    }
}
pub fn set(iid: &str, rel: &str, path: &Value, new: &Value) -> Res<Value> {
    let p = find(iid, rel)?;
    if minecraft_running() {
        return err("Close Minecraft first. Mods save their settings when the game closes, which would undo this.");
    }
    let keys: Vec<String> = crate::modrinth::list(path).iter().map(text).collect();
    let all = read(&p, rel).unwrap_or_default();
    let Some(cur) = all.iter().find(|e| e["path"] == *path) else { return err("That setting isn't there any more. Open the settings again.") };
    let Some(v) = fit(&cur["value"], new) else { return err("That value doesn't fit this setting.") };
    if let (Some(a), Some(b), Some(x)) = (cur["min"].as_f64(), cur["max"].as_f64(), v.as_f64()) {
        if x < a || x > b {
            return err(format!("Pick a number from {a} to {b}."));
        }
    }
    let old = fs::read_to_string(&p)?;
    let t = match ext(rel).as_str() {
        "toml" => {
            let mut d: DocumentMut = old.parse().map_err(|_| crate::UserError("ModHub can't read that settings file.".into()))?;
            let mut it = d.as_item_mut();
            for k in &keys {
                it = it.get_mut(k.as_str()).ok_or(crate::UserError("That setting isn't there any more.".into()))?;
            }
            let val = it.as_value_mut().unwrap();
            let decor = val.decor().clone(); // keeps the spacing and the comment behind it
            *val = match &v { Value::Bool(b) => (*b).into(), Value::Number(n) if n.is_f64() => n.as_f64().unwrap().into(), Value::Number(n) => n.as_i64().unwrap().into(), v => text(v).into() };
            *val.decor_mut() = decor;
            d.to_string()
        }
        "properties" => old.lines().map(|l| match l.split_once('=') {
            Some((k, _)) if k.trim() == keys[0] && !l.trim_start().starts_with(['#', '!']) => format!("{k}={}", text(&v)),
            _ => l.into(),
        }).collect::<Vec<_>>().join("\n") + "\n",
        _ => {
            let mut d: Value = serde_json::from_str(&old).map_err(|_| crate::UserError("ModHub can't read that settings file.".into()))?;
            let mut it = &mut d;
            for k in &keys {
                it = it.get_mut(k).ok_or(crate::UserError("That setting isn't there any more.".into()))?;
            }
            *it = v;
            serde_json::to_string_pretty(&d).unwrap()
        }
    };
    let keep = original(iid, rel);
    if !keep.exists() {
        write_atomic(&keep, old.as_bytes(), false)?;
    }
    write_atomic(&p, t.as_bytes(), false)?;
    open(iid, rel)
}
pub fn reset(iid: &str, rel: &str) -> Res<Value> {
    let p = find(iid, rel)?;
    if minecraft_running() {
        return err("Close Minecraft first.");
    }
    let keep = original(iid, rel);
    if !keep.exists() {
        return err("ModHub hasn't changed these settings.");
    }
    write_atomic(&p, &fs::read(&keep)?, false)?;
    fs::remove_file(keep)?;
    open(iid, rel)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn names_and_ranges() {
        assert_eq!(words("maxFrameRate"), "Max frame rate");
        assert_eq!(words("use_HUD_text"), "Use HUD text");
        let e = entry(&["a".into(), "renderDistance".into()], json!(8), "# How far.\n#Range: 2 ~ 32\n#Default: 12");
        assert_eq!((e["min"].as_f64(), e["max"].as_f64(), text(&e["help"])), (Some(2.0), Some(32.0), "How far.".into()));
        assert_eq!(entry(&["m".into()], json!("FAST"), "#Allowed Values: FAST, FANCY")["choices"], json!(["FAST", "FANCY"]));
        assert_eq!((guess("007"), guess("1.5"), guess("-3")), (json!("007"), json!(1.5), json!(-3)));
        assert!(fit(&json!(3), &json!(1.5)).is_none() && fit(&json!(true), &json!("x")).is_none());
    }
}
