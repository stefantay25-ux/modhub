//! The crash helper: read a crash report, say what went wrong in plain words, and fix what can be fixed.
use crate::api::{openable, turn_off};
use crate::compat::{about, check_and_fix, check_mods, fix_problems, jar_meta, jars_in, show};
use crate::config::{cfg, text};
use crate::files::*;
use crate::install::{folder_sig, instance, is_export, MANIFEST};
use crate::jobs::{self, Job};
use crate::modrinth::{list, primary_file, search_loaders};
use crate::net::{download, enc, get, query, MODRINTH};
use crate::{err, loader_name, re, Res, UserError};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

const MARKERS: &[&str] = &["---- Minecraft Crash Report ----", "Incompatible mods found", "Incompatible mod set", "Mod resolution encountered", "Mod resolution failed", "#@!@# Game crashed!",
    "Exception in thread \"main\"", "java.lang.OutOfMemoryError", "UnsupportedClassVersionError", "Minecraft has crashed", "Failed to start the minecraft server", "Mixin apply failed", "MixinApplyError",
    "Mixin transformation of"];
const NOT_MODS: &[&str] = &["minecraft", "java", "fabricloader", "fabric-loader", "quilt_loader", "forge", "neoforge", "mixinextras", "fabric-api", "none", "unknown"];
pub const SKIP_DEPS: &[&str] = &["minecraft", "java", "fabricloader", "fabric-loader", "quilt_loader", "forge", "neoforge", "fml", "javafml"];

type Index = HashMap<String, Value>;
fn index(mods: &Path) -> Index {
    let mut idx = Index::new();
    for j in jars_in(mods) {
        let m = jar_meta(&j);
        if let Some(id) = m.main {
            let v = json!({"id": id, "name": m.name, "file": m.file});
            idx.insert(id.to_lowercase(), v.clone());
            idx.entry(m.name.to_lowercase()).or_insert(v);
        }
    }
    idx
}

pub fn diagnose(t: &str, mods: &Path) -> Value {
    let idx = index(mods);
    let mut found: Vec<Value> = vec![];
    let mut culprit = |x: &str| {
        let x = x.trim().trim_matches(['\'', '"']).to_lowercase();
        if let Some(v) = idx.get(&x).filter(|_| !NOT_MODS.contains(&x.as_str())) {
            if !found.contains(v) {
                found.push(v.clone());
            }
        }
    };
    let low = t.to_lowercase();
    let mut d = json!({"kind": "unknown", "title": "The game crashed", "explain": "", "fix_check": false});
    let mut say = |kind: &str, title: &str, explain: &str| {
        d["kind"] = json!(kind);
        d["title"] = json!(title);
        d["explain"] = json!(explain);
    };
    if ["Incompatible mods found", "Incompatible mod set", "Mod resolution encountered", "Mod resolution failed"].iter().any(|k| t.contains(k)) || re!(r"which is missing|requires .* but only the wrong version").is_match(&low) {
        say("clash", "Some mods don't work together", "The game stopped before it started, because some mods need other mods, or different versions of them. Fix it lets ModHub sort this out for you.");
        for m in re!(r"Mod '([^']+)' \(([^)]+)\)").captures_iter(t) {
            culprit(&m[2]);
            culprit(&m[1]);
        }
        for m in re!(r"(?:Remove|Replace) mod '([^']+)' \(([^)]+)\)").captures_iter(t) {
            culprit(&m[2]);
        }
    } else if low.contains("outofmemoryerror") || low.contains("out of memory") {
        say("memory", "Minecraft ran out of memory", "The game needed more memory (RAM) than it was given. In Prism Launcher: right-click the instance, Edit, Settings, Java, and raise Maximum memory to 4096 MB or more. In the Minecraft Launcher: Installations, edit the profile, More options, and change -Xmx2G in JVM arguments to -Xmx4G or more.");
    } else if low.contains("unsupportedclassversionerror") || low.contains("compiled by a more recent version of the java runtime") {
        say("java", "Minecraft needs a newer Java", "A mod (or Minecraft itself) needs a newer version of Java than the one the launcher used. In your launcher's settings, let it pick Java automatically, or choose the newest Java it offers.");
    } else if ["pixel format not accelerated", "glfw error 65542", "driver does not appear to support opengl", "couldn't set pixel format"].iter().any(|k| low.contains(k)) {
        say("graphics", "Your graphics driver needs an update", "Minecraft couldn't talk to your graphics card. Update your graphics driver from NVIDIA, AMD or Intel's website (or Windows Update), then restart your computer.");
    }
    for m in re!(r"Suspected Mods?:\s*(.+)").captures_iter(t) {
        for p in re!(r",\s*").split(&m[1]) {
            if let Some(m) = re!(r"^\s*(.+?)\s*\(([^)]+)\)").captures(p) {
                culprit(&m[2]);
                culprit(&m[1]);
            }
        }
    }
    for m in re!(r"(?:from mod|mod) ([a-z0-9_\-]+)[:\]\s]").captures_iter(t) {
        let at = m.get(0).unwrap().start();
        let from = (at.saturating_sub(200)..=at).find(|i| t.is_char_boundary(*i)).unwrap_or(at);
        if t[from..at].to_lowercase().contains("mixin") {
            culprit(&m[1]);
        }
    }
    for m in re!(r"Mixin (?:apply|transformation|prepare)[^\n]*?(?:for mod|from mod) ([a-z0-9_\-]+)").captures_iter(t) {
        culprit(&m[1]);
    }
    if d["kind"] == "unknown" {
        if found.is_empty() {
            let desc = re!(r"(?m)^Description:\s*(.+)$").captures(t).map(|c| format!("The report says: {}. ", c[1].trim())).unwrap_or_default();
            d["explain"] = json!(format!("ModHub couldn't tell exactly why. {desc}Copy the report and paste it to Claude to get help."));
        } else {
            let n = found.iter().take(2).map(|c| text(&c["name"])).collect::<Vec<_>>().join(" and ");
            d["kind"] = json!("mod");
            d["title"] = json!(format!("{n} crashed the game"));
            d["explain"] = json!(format!("The crash report points at {n}. Usually this means it doesn't fully support this Minecraft version yet, or it clashes with another mod. Turning it off should get you playing again."));
        }
        if let Some(e) = re!(r"(?m)^((?:java|net|com|org)\.[\w.$]+(?:Exception|Error)[^\n]*)").captures(t) {
            d["error"] = json!(e[1].chars().take(200).collect::<String>());
        }
    }
    found.truncate(4);
    d["culprits"] = json!(found);
    d["fix_check"] = json!(d["kind"] == "clash");
    d
}

/// Fabric's English ("version 1.2 or later") as a version rule.
fn pred(spec: &str) -> String {
    let s = spec.trim().trim_end_matches(['.', '!']);
    const V: &str = r"([0-9][\w.+\-]*)";
    let c = |p: String| regex::Regex::new(&p).unwrap().captures(s).map(|c| (c[1].to_string(), c.get(2).map(|m| m.as_str().to_string()).unwrap_or_default()));
    if let Some((a, b)) = c(format!("between {V} and {V}")) {
        return format!(">={a} <{b}");
    }
    for (p, op) in [(format!("{V} or later"), ">="), (format!("{V} or earlier"), "<="), (format!("(?:later than|after) {V}"), ">"), (format!("(?:earlier than|before) {V}"), "<"), (format!(r"version {V}\b"), "")] {
        if let Some((a, _)) = c(p) {
            return format!("{op}{a}");
        }
    }
    "*".into()
}

/// The fixes a mod-loading error asks for, as problems the fixer understands, plus mods to turn off.
pub fn parse_errors(t: &str, mods: &Path) -> Vec<Value> {
    let idx = index(mods);
    let find = |id: &str, name: &str| idx.get(&id.to_lowercase()).or_else(|| idx.get(&name.to_lowercase())).cloned();
    let (mut out, mut seen): (Vec<Value>, Vec<(String, String)>) = (vec![], vec![]);
    let mut add = |v: Value| {
        let on = if v["on"].is_null() { text(&v["file"]) } else { text(&v["on"]) };
        let k = (text(&v["type"]), on.to_lowercase());
        if !seen.contains(&k) {
            seen.push(k);
            out.push(v);
        }
    };
    let skip = |d: &str| SKIP_DEPS.contains(&d.to_lowercase().as_str());
    let missing = |dep: &str, by: &str| (!skip(dep) && find(dep, "").is_none()).then(|| json!({"type": "missing", "on": dep, "mod": by, "file": "", "want": null, "style": "fabric", "message": format!("{by} needs {dep}, which isn't installed.")}));
    let needs = |dep: &str, dep_name: &str, have: &str, want: String, style: &str, by: &str, by_id: &str| find(dep, dep_name).map(|m| {
        let a = find(by_id, by);
        let name = a.as_ref().map(|a| text(&a["name"])).unwrap_or(by.into());
        json!({"type": "needs_version", "on": m["id"], "on_name": m["name"], "on_file": m["file"], "have": have, "want": want, "style": style, "mod": name, "mod_id": a.as_ref().map(|a| &a["id"]),
               "file": a.as_ref().unwrap_or(&m)["file"], "message": format!("{name} needs a different version of {}.", text(&m["name"]))})
    });
    // Fabric and Quilt print the solution themselves
    for m in re!(r"(?m)^\s*-\s*Install ([\w.\-]+)(?:,\s*(.+?))?\.?\s*$").captures_iter(t) {
        missing(m[1].trim_end_matches('.'), "Fabric").map(&mut add);
    }
    for m in re!(r"(?m)^\s*-\s*Replace (?:mod )?'([^']+)' \(([^)]+)\) (\S+) with (.+?)\.?\s*$").captures_iter(t) {
        needs(&m[2], &m[1], &m[3], pred(&m[4]), "fabric", "Fabric", "").map(&mut add);
    }
    for m in re!(r"(?m)^\s*-\s*Remove mod '([^']+)' \(([^)]+)\)").captures_iter(t) {
        find(&m[2], &m[1]).map(|x| json!({"type": "remove", "file": x["file"], "on_name": m[1], "on": x["id"]})).map(&mut add);
    }
    // older loaders print only the details
    for m in re!(r"Mod '([^']+)' \(([^)]+)\) \S+ requires (.+?) of (?:mod )?'?([^'(]+?)'? \(([^)]+)\), which is missing").captures_iter(t) {
        missing(&m[5], &m[1]).map(&mut add);
    }
    for m in re!(r"Mod '([^']+)' \(([^)]+)\) (\S+) requires (.+?) of (?:mod )?'([^']+)' \(([^)]+)\), but only the wrong version is present: ([^!\n]+)").captures_iter(t) {
        if m[6].eq_ignore_ascii_case("minecraft") {
            // made for another Minecraft: get the right build of it
            needs(&m[2], &m[1], &m[3], "*".into(), "fabric", &m[1], "").map(&mut add);
        } else if !skip(&m[6]) {
            needs(&m[6], &m[5], m[7].trim(), pred(&m[4]), "fabric", &m[1], &m[2]).map(&mut add);
        }
    }
    for m in re!(r"Mod '([^']+)' \(([^)]+)\) (\S+) is incompatible with (.+?) of (?:mod )?'([^']+)' \(([^)]+)\), but only the incompatible version is present: ([^!\n]+)").captures_iter(t) {
        if let (Some(a), Some(b)) = (find(&m[2], &m[1]), find(&m[6], &m[5])) {
            let have = m[7].trim();
            add(json!({"type": "conflict", "file": a["file"], "mod": a["name"], "mod_id": a["id"], "on": b["id"], "on_name": b["name"], "on_file": b["file"], "have": have,
                "want": if m[4].starts_with("any") { "*".into() } else { pred(&m[4]) }, "style": "fabric", "message": format!("{} doesn't work with {} {}.", text(&a["name"]), text(&b["name"]), show(have))}));
        }
    }
    for m in re!(r"Mod ID: '([^']+)', Requested by: '([^']+)', Expected range: '([^']+)', Actual version: '([^']+)'").captures_iter(t) {
        if skip(&m[1]) {
            continue;
        }
        let by = find(&m[2], "").map(|b| text(&b["name"])).unwrap_or(m[2].into());
        if m[4].to_uppercase().contains("MISSING") { missing(&m[1], &by) } else { needs(&m[1], "", &m[4], m[3].into(), "maven", &by, &m[2]) }.map(&mut add);
    }
    out
}

fn days_since(iso: &str) -> f64 {
    chrono::DateTime::parse_from_rfc3339(iso).map(|t| (chrono::Utc::now() - t.with_timezone(&chrono::Utc)).num_seconds() as f64 / 86400.0).unwrap_or(1e9)
}

/// Mods the crash points at that ModHub updated here in the last two weeks: `(mod, key, change)`.
fn suspects(rec: &Value, culprits: &[Value], dir: &Path) -> Vec<(Value, String, Value)> {
    if days_since(&text(&rec["changes_at"])) >= 15.0 {
        return vec![];
    }
    let m = read_json(&dir.join(MANIFEST)).unwrap_or(Value::Null);
    culprits.iter().filter_map(|c| {
        let key = m.as_object()?.iter().find(|(k, v)| **v == c["file"] && k.starts_with("modrinth:"))?.0.clone();
        let ch = list(&rec["last_changes"]).iter().find(|x| x["key"] == key.as_str() && !text(&x["from"]).is_empty())?.clone();
        Some((c.clone(), key, ch))
    }).collect()
}

/// A mod crashed the game right after an update: put back the version that worked, and hold it there until it's fixed.
fn roll_back(job: &Job, rec: &Value, culprits: &[Value], dir: &Path) -> Vec<String> {
    let mut done = vec![];
    let (gv, loader) = (text(&rec["version"]), text(&rec["loader"]));
    for (c, key, ch) in suspects(rec, culprits, dir) {
        let (name, file, pid) = (text(&c["name"]), text(&c["file"]), &key["modrinth:".len()..]);
        job.log(format!("{name} was updated recently and crashed the game. Putting back the version you had..."));
        let q = query(&[("loaders", json!(search_loaders(&loader)).to_string()), ("game_versions", json!([gv]).to_string())]);
        let mut vs = list(&get(&format!("{MODRINTH}/project/{}/version?{q}", enc(pid))).unwrap_or(Value::Null)).to_vec();
        vs.sort_by_key(|v| std::cmp::Reverse(text(&v["date_published"])));
        let Some(cur) = vs.iter().find(|v| list(&v["files"]).iter().any(|f| f["filename"] == file.as_str())) else { continue };
        let stem = |v: &Value| primary_file(v).map(|f| re!(r"\.(jar|zip)$").replace(&text(&f["filename"]), "").into_owned()).unwrap_or_default();
        let from = text(&ch["from"]);
        let prev = vs.iter().find(|v| v["id"] != cur["id"] && (v["version_number"] == from.as_str() || stem(v) == from)).or_else(|| vs.iter().find(|v| text(&v["date_published"]) < text(&cur["date_published"])));
        let Some((prev, f)) = prev.and_then(|p| Some((p, primary_file(p)?))) else { continue };
        let new = text(&f["filename"]);
        if download(&text(&f["url"]), &dir.join(&new), f["hashes"]["sha1"].as_str()).is_err() {
            continue;
        }
        if new != file {
            crate::safe::remove(dir, &file);
        }
        let mut m = read_json(&dir.join(MANIFEST)).unwrap_or(json!({}));
        m[&key] = json!(new);
        let _ = write_json(&dir.join(MANIFEST), &m);
        {
            let mut g = cfg();
            if !g.0["pins"].is_object() {
                g.0["pins"] = json!({});
            }
            g.0["pins"][format!("{pid}|{gv}|{loader}")] = json!({"until": prev["date_published"], "partner": pid, "partner_date": cur["date_published"], "why": format!("{name} {} crashed the game", text(&cur["version_number"]))});
            let _ = g.save();
        }
        let fix = format!("{name} crashed the game after updating to {}, so ModHub put back {}, the version that worked. It'll update again when {name} releases a fix.", show(&text(&cur["version_number"])), show(&text(&prev["version_number"])));
        job.log(format!("  fixed: {fix}"));
        job.changed(&name);
        done.push(fix);
    }
    done
}

/// Carry out what the game's error asked for, then check the whole instance.
pub fn autofix(job: &Job, iid: &str, t: &str) -> Res<Value> {
    let rec = instance(iid).ok().filter(|r| !text(&r["path"]).is_empty()).ok_or(UserError("ModHub can't change that instance.".into()))?;
    let dir = PathBuf::from(text(&rec["path"]));
    let _held = crate::safe::hold(job, iid);
    if running_in(dir.parent().unwrap_or(&dir)) {
        return err("Minecraft is open, and it keeps its mods in use. Close it, then try again.");
    }
    let (gv, loader) = (text(&rec["version"]), text(&rec["loader"]));
    let actions = parse_errors(t, &dir);
    let d = diagnose(t, &dir);
    let mut done = if d["kind"] != "clash" { roll_back(job, &rec, list(&d["culprits"]), &dir) } else { vec![] };
    let mut problems: Vec<Value> = actions.iter().filter(|a| a["type"] != "remove").cloned().collect();
    if !problems.is_empty() {
        job.log("Doing what the game asked for...");
        problems = fix_problems(job, &dir, problems, &gv, &loader, true);
    }
    // turning a mod off is the last resort: only if moving versions didn't sort it out
    let low = |v: &Value| text(v).to_lowercase();
    let sorted: Vec<String> = problems.iter().filter(|p| p["status"] == "fixed").flat_map(|p| [low(&p["mod_id"]), low(&p["on"])]).collect();
    for a in actions.iter().filter(|a| a["type"] == "remove") {
        let on = low(&a["on"]);
        if sorted.contains(&on) || !dir.join(text(&a["file"])).exists() {
            continue;
        }
        // a mod you added yourself is only turned off by you
        if !read_json(&dir.join(MANIFEST)).is_some_and(|m| m.as_object().is_some_and(|m| m.values().any(|v| *v == a["file"]))) {
            continue;
        }
        let wrong = check_mods(&dir, &gv, &loader).iter().map(about).any(|k| k.1 == on || k.2 == on);
        if (problems.is_empty() || wrong) && turn_off(iid, &text(&a["file"])).is_ok() {
            done.push(format!("Turned off {}, which doesn't work with your other mods.", text(&a["on_name"])));
            job.log(format!("  turned off {}", text(&a["on_name"])));
        }
    }
    let more = check_and_fix(job, &dir, &gv, &loader, true);
    for p in problems.iter().chain(&more).filter(|p| p["status"] == "fixed" && p["fix"].is_string()) {
        let f = text(&p["fix"]);
        if !done.contains(&f) {
            done.push(f);
        }
    }
    let mut still: Vec<Value> = vec![];
    for p in more.iter().chain(&problems).filter(|p| p["status"] == "open" && !text(&p["message"]).is_empty()) {
        if !still.iter().any(|s| s["message"] == p["message"]) {
            still.push(p.clone());
        }
    }
    Ok(json!({"fixed": done, "still": still, "install_id": iid, "instance": rec["name"]}))
}

fn short(ps: &[Value]) -> Vec<Value> {
    ps.iter().map(|p| { let mut o = json!({"message": p["message"], "file": p["file"], "mod": p["mod"]}); for k in ["tip", "copies"] { if !p[k].is_null() { o[k] = p[k].clone(); } } o }).collect()
}
fn outcome(fixed: usize, still: usize) -> &'static str {
    if fixed == 0 { "failed" } else if still == 0 { "fixed" } else { "partly" }
}

pub fn start_autofix(iid: &str, t: String) -> Value {
    let iid = iid.to_string();
    let set = |iid: &str, v: Value| {
        let mut c = cfg();
        for x in c.0["crashes"].as_array_mut().unwrap().iter_mut().filter(|x| x["install_id"] == iid) {
            x["autofix"] = v.clone();
        }
        let _ = c.save();
    };
    set(&iid, json!({"status": "fixing"}));
    jobs::start(move |j| {
        let r = autofix(j, &iid, &t);
        set(&iid, match &r {
            Ok(r) => { let (f, s) = (list(&r["fixed"]), list(&r["still"])); json!({"status": outcome(f.len(), s.len()), "fixed": f, "still": short(s)}) }
            Err(e) => json!({"status": "failed", "error": e.0}),
        });
        r
    })
}

/// Is the game open? (Then ModHub leaves its files alone.)
pub fn minecraft_running() -> bool {
    !running().is_empty()
}
/// Is the game open in this folder? If a game doesn't say which folder it uses, it could be this one.
pub fn running_in(game: &Path) -> bool {
    let path = |p: &Path| p.to_string_lossy().to_lowercase().replace('\\', "/");
    // Prism names the instance's folder, one up from the game's own
    let inst = game.parent().filter(|_| game.file_name().is_some_and(|n| n == ".minecraft" || n == "minecraft") && game.parent().is_some_and(|p| p.join("instance.cfg").exists()));
    let mine: Vec<String> = std::iter::once(game).chain(inst).map(path).collect();
    running().iter().any(|l| {
        let here = |m: &String| l.match_indices(m.as_str()).any(|(i, _)| !l[i + m.len()..].starts_with(|c: char| c.is_alphanumeric() || c == ' ' && l[i + m.len()..].starts_with(" (")));
        mine.iter().any(here) || !(l.contains("--gamedir") || l.contains("/natives"))
    })
}
fn running() -> Vec<String> {
    if cfg!(debug_assertions) {
        if let Ok(t) = std::env::var("MODHUB_TEST_RUNNING") {
            return fs::read_to_string(t).unwrap_or_default().lines().map(|l| l.to_lowercase().replace('\\', "/")).collect(); // tests: a pretend list of open games
        }
    }
    let out = |c: &mut Command| quiet(c).output().map(|o| String::from_utf8_lossy(&o.stdout).to_lowercase()).unwrap_or_default();
    let lines = if cfg!(windows) {
        // a quick look first; asking Windows for full command lines is slower, so only if some Java program is open
        let java = |t: &str| t.contains("javaw.exe") || t.contains("java.exe");
        if !java(&out(Command::new("tasklist").args(["/FO", "CSV", "/NH"]))) {
            return vec![];
        }
        let ask = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-CimInstance Win32_Process -Filter \"Name='javaw.exe' OR Name='java.exe'\" | ForEach-Object { $_.CommandLine }";
        let t = out(Command::new("powershell").args(["-NoProfile", "-NonInteractive", "-Command", ask]));
        // no answer: go by the window titles
        if t.trim().is_empty() { out(Command::new("tasklist").args(["/V", "/FO", "CSV", "/NH"])).lines().filter(|l| java(l)).collect::<Vec<_>>().join("\n") } else { t }
    } else {
        // only programs that are Java themselves: another program may just have those words in what it was asked to do
        let split = |t: &str| t.lines().filter_map(|l| l.trim_start().split_once(' ').map(|(p, c)| (p.to_string(), c.trim().to_string()))).collect::<Vec<_>>();
        let java: Vec<String> = split(&out(Command::new("ps").args(["-axo", "pid=,comm="]))).into_iter().filter(|(_, c)| matches!(c.rsplit('/').next(), Some("java" | "javaw"))).map(|x| x.0).collect();
        if java.is_empty() {
            return vec![];
        }
        split(&out(Command::new("ps").args(["-axo", "pid=,command="]))).into_iter().filter(|(p, _)| java.contains(p)).map(|x| x.1).collect::<Vec<_>>().join("\n")
    };
    lines.replace('\\', "/").lines().filter(|l| is_game(l)).map(String::from).collect()
}
fn is_game(l: &str) -> bool {
    !l.contains("gradle") && ["minecraft", "net.fabricmc", "org.quiltmc", "neoforge", "prismlauncher", "multimc", "newlaunch.jar", "lunarclient"].iter().any(|w| l.contains(w))
}

fn stamp(p: &Path) -> f64 {
    fs::metadata(p).and_then(|m| m.modified()).ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}
fn read_lossy(p: &Path) -> Option<String> {
    fs::read(p).ok().map(|b| String::from_utf8_lossy(&b).into_owned())
}
fn tail(s: &str, n: usize) -> &str {
    let at = s.len().saturating_sub(n);
    &s[(at..s.len()).find(|i| s.is_char_boundary(*i)).unwrap_or(s.len())..]
}
pub fn head(s: &str, n: usize) -> &str {
    &s[..(0..=n.min(s.len())).rev().find(|i| s.is_char_boundary(*i)).unwrap_or(0)]
}

/// A log that's still being written to belongs to a game that's still open, even if ModHub can't see it.
fn log_quiet(f: &Path, t: &str) -> bool {
    let need = if MARKERS.iter().any(|m| !m.starts_with("Mixin") && t.contains(m)) { 10 } else { 90 };
    fs::metadata(f).and_then(|m| m.modified()).ok().and_then(|t| t.elapsed().ok()).is_none_or(|a| a.as_secs() >= need)
}
/// Which error this was, so that the same line in the same run of the game is only reported once.
fn crash_sig(f: &Path, t: &str) -> Option<String> {
    let l = t.lines().rfind(|l| MARKERS.iter().any(|m| l.contains(m)))?;
    f.ends_with("latest.log").then(|| crate::net::hex(&<sha1::Sha1 as sha1::Digest>::digest(l))[..16].to_string())
}

/// Did this run of the game end in an error? Plenty of harmless problems are logged while playing, so an error only
/// counts if the game didn't close normally after it, and the milder ones only right at the end.
fn ended_badly(log: &str) -> bool {
    let Some(at) = MARKERS.iter().filter_map(|m| log.rfind(m)).max() else { return false };
    if log.rfind("Stopping!").is_some_and(|s| s > at) {
        return false;
    }
    let mild = |m: &str| m.starts_with("Mixin");
    MARKERS.iter().any(|m| !mild(m) && log.contains(m)) || log[at..].lines().count() < 120
}

/// The newest crash report, or the game log if the last run ended in an error.
fn newest_crash(game: &Path, after: f64) -> Option<(PathBuf, String)> {
    let mut c: Vec<PathBuf> = fs::read_dir(game.join("crash-reports")).into_iter().flatten().flatten().map(|e| e.path())
        .filter(|p| { let n = p.file_name().unwrap().to_string_lossy(); n.starts_with("crash-") && n.ends_with(".txt") }).collect();
    c.push(game.join("logs").join("latest.log"));
    c.sort_by(|a, b| stamp(b).total_cmp(&stamp(a)));
    for f in c {
        if stamp(&f) <= after {
            return None;
        }
        let Some(t) = read_lossy(&f) else { continue };
        if f.ends_with("latest.log") {
            let t = tail(&t, 60000);
            if log_quiet(&f, t) && ended_badly(t) {
                return Some((f.clone(), t.into()));
            }
            continue;
        }
        return Some((f, head(&t, 200_000).into()));
    }
    None
}

pub fn scan() {
    let recs: Vec<Value> = list(&cfg().0["installs"]).iter().filter(|r| !is_export(r)).cloned().collect();
    if recs.is_empty() || minecraft_running() {
        return; // nothing to say, or change, until the game is closed
    }
    for r in recs {
        let mods = PathBuf::from(text(&r["path"]));
        let since = chrono::DateTime::parse_from_rfc3339(&text(&r["updated"])).map(|t| t.timestamp() as f64).unwrap_or(0.0);
        let Some((f, t)) = mods.parent().and_then(|g| newest_crash(g, since.max(r["crash_seen"].as_f64().unwrap_or(0.0)))) else { continue };
        let sig = crash_sig(&f, &t);
        if sig.is_some() && r["crash_sig"].as_str() == sig.as_deref() {
            continue;
        }
        let mut d = diagnose(&t, &mods);
        let at = chrono::DateTime::from_timestamp(stamp(&f) as i64, 0).unwrap_or_default().format("%Y-%m-%dT%H:%M:%S.000Z").to_string();
        for (k, v) in [("install_id", r["id"].clone()), ("instance", r["name"].clone()), ("version", r["version"].clone()), ("loader", r["loader"].clone()), ("file", json!(f)), ("at", json!(at))] {
            d[k] = v;
        }
        openable(&f);
        let id = text(&r["id"]);
        let auto = {
            let mut c = cfg();
            for x in c.0["installs"].as_array_mut().unwrap().iter_mut().filter(|x| x["id"] == r["id"]) {
                x["crash_seen"] = json!(stamp(&f));
                if let Some(s) = &sig {
                    x["crash_sig"] = json!(s);
                }
            }
            let l = c.0["crashes"].as_array_mut().unwrap();
            l.retain(|x| x["install_id"] != r["id"]);
            l.push(d.clone());
            let _ = c.save();
            c.0["autofix_mods"] != false
        };
        crate::porting::note_crash(&r, &d);
        if auto && (d["kind"] == "clash" || (d["kind"] == "mod" && !suspects(&r, list(&d["culprits"]), &mods).is_empty())) {
            start_autofix(&id, t);
        }
    }
}

fn find(iid: &str) -> Res<Value> {
    list(&cfg().0["crashes"]).iter().find(|c| c["install_id"] == iid).cloned().ok_or(UserError("That crash isn't here any more.".into()))
}
pub fn fix(iid: &str) -> Res<Value> {
    let c = find(iid)?;
    let t = read_lossy(Path::new(&text(&c["file"]))).unwrap_or_default();
    Ok(start_autofix(iid, tail(&t, 200_000).into()))
}
pub fn excerpt(iid: &str) -> Res<Value> {
    let c = find(iid)?;
    let p = PathBuf::from(text(&c["file"]));
    let Some(t) = read_lossy(&p) else { return err("The crash report is gone.") };
    let part = if p.ends_with("latest.log") {
        let l: Vec<&str> = t.lines().collect();
        let hit = l.iter().rposition(|x| MARKERS.iter().any(|m| x.contains(m))).unwrap_or(l.len().saturating_sub(80));
        l[hit.saturating_sub(30)..(hit + 90).min(l.len())].join("\n")
    } else {
        head(&t, 12000).to_string()
    };
    Ok(json!({"text": format!("My modded Minecraft ({}, {}) crashed. Can you tell me why and how to fix it? Here's the crash report:\n\n{part}", text(&c["version"]), loader_name(&text(&c["loader"])))}))
}

/// When an instance's mods change, even outside ModHub, check and fix them before you play.
pub fn precheck() {
    let (recs, auto): (Vec<Value>, bool) = { let c = cfg(); (list(&c.0["installs"]).iter().filter(|r| !is_export(r)).cloned().collect(), c.0["autofix_mods"] != false) };
    if !auto || recs.is_empty() || jobs::busy() || minecraft_running() {
        return;
    }
    for r in recs {
        let dir = PathBuf::from(text(&r["path"]));
        let sig = folder_sig(&dir);
        if !dir.is_dir() || r["checked_sig"] == sig.as_str() {
            continue;
        }
        if r["checked_sig"].is_null() {
            set_checked(&text(&r["id"]), &sig);
            continue;
        }
        let Ok(_held) = crate::safe::try_hold(&text(&r["id"])) else { continue };
        let j = Job::default();
        j.log(format!("{}'s mods changed. Checking them before you play...", text(&r["name"])));
        let ps = check_and_fix(&j, &dir, &text(&r["version"]), &text(&r["loader"]), true);
        set_checked(&text(&r["id"]), &folder_sig(&dir));
        let fixed: Vec<&Value> = ps.iter().filter(|p| p["status"] == "fixed" && p["fix"].is_string()).map(|p| &p["fix"]).collect();
        let still: Vec<Value> = ps.iter().filter(|p| p["status"] == "open").cloned().collect();
        if fixed.is_empty() && still.is_empty() {
            continue;
        }
        let e = json!({"install_id": r["id"], "instance": r["name"], "version": r["version"], "loader": r["loader"], "file": "", "at": now_iso(), "kind": "precheck", "title": "Some mods wouldn't have worked together",
            "fix_check": true, "explain": "", "culprits": [], "autofix": {"status": if still.is_empty() { "fixed" } else { outcome(fixed.len(), still.len()) }, "fixed": fixed, "still": short(&still)}});
        let mut c = cfg();
        let l = c.0["crashes"].as_array_mut().unwrap();
        l.retain(|x| x["install_id"] != r["id"]);
        l.push(e);
        let _ = c.save();
    }
}
pub fn set_checked(iid: &str, sig: &str) {
    let mut c = cfg();
    for x in c.0["installs"].as_array_mut().unwrap().iter_mut().filter(|x| x["id"] == iid) {
        x["checked_sig"] = json!(sig);
    }
    let _ = c.save();
}
