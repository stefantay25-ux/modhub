//! Your own files, backing up your library, and the computer's own folder picker.
use crate::api::{downloads_dir, openable, versions};
use crate::config::{cfg, local_dir, text};
use crate::files::*;
use crate::modrinth::list;
use crate::{err, re, Res, APP_VERSION};
use base64::Engine;
use serde_json::{json, Value};
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Mutex;

pub const MARKER: &str = "modhub-backup.json";

pub fn mc_versions_in(s: &str) -> Vec<String> {
    let b = s.as_bytes();
    let mut out = vec![];
    let mut at = 0;
    while let Some(m) = re!(r"1\.\d{1,2}(?:\.\d{1,2})?|2\d\.\d{1,2}(?:\.\d{1,2})?").find_at(s, at) {
        let before = m.start() == 0 || !matches!(b[m.start() - 1], b'0'..=b'9' | b'.');
        // the longest form that isn't cut out of a longer number
        let mut end = m.end();
        while end > m.start() && b.get(end).is_some_and(u8::is_ascii_digit) {
            end = s[..end].rfind('.').filter(|i| *i > m.start() && s[m.start()..*i].contains('.')).unwrap_or(m.start());
        }
        if before && end > m.start() {
            out.push(s[m.start()..end].to_string());
            at = end;
        } else {
            at = m.start() + 1;
        }
    }
    out
}

/// Name, kind, in-game id, icon and Minecraft version, read from inside a .jar or .zip.
pub fn file_info(path: &Path, shown: &str) -> Res<Value> {
    let is_zip = path.extension().is_some_and(|e| e.eq_ignore_ascii_case("zip"));
    let stem = Path::new(shown).file_stem().unwrap_or_default().to_string_lossy().into_owned();
    let mut info = json!({"name": stem, "kind": if is_zip { "resourcepack" } else { "mod" }, "mod_ids": [], "icon": "", "version": null});
    let Some(mut z) = fs::File::open(path).ok().and_then(|f| zip::ZipArchive::new(f).ok()) else {
        return err(format!("{shown} isn't a valid mod, resource pack or shader file."));
    };
    let names: Vec<String> = z.file_names().map(String::from).collect();
    let has = |n: &str| names.iter().any(|x| x == n);
    let (mut icon, mut cands) = (None::<String>, mc_versions_in(shown));
    if is_zip && names.iter().any(|n| re!(r"(^|/)shaders/[^/]+\.(fsh|vsh|glsl|csh|gsh|properties)$").is_match(n)) {
        info["kind"] = json!("shader");
    } else if is_zip && has("pack.mcmeta") {
        icon = has("pack.png").then(|| "pack.png".into());
        if let Some(d) = zread(&mut z, "pack.mcmeta").and_then(|t| loose_json(&t)).and_then(|v| v["pack"]["description"].as_str().map(String::from)).filter(|d| !d.trim().is_empty() && d.chars().count() < 80) {
            info["desc"] = json!(re!(r"§.").replace_all(&d, ""));
        }
    }
    let quilt = has("quilt.mod.json");
    if let Some(m) = zread(&mut z, if quilt { "quilt.mod.json" } else { "fabric.mod.json" }).and_then(|t| loose_json(&t)) {
        let (id, md, mc) = if quilt {
            let q = &m["quilt_loader"];
            let mc: Vec<Value> = list(&q["depends"]).iter().filter(|d| d["id"] == "minecraft").map(|d| d["versions"].clone()).collect();
            (&q["id"], &q["metadata"], json!(mc))
        } else {
            (&m["id"], &m, m["depends"]["minecraft"].clone())
        };
        info["mod_ids"] = if id.is_string() { json!([id]) } else { json!([]) };
        if let Some(n) = md["name"].as_str().filter(|n| !n.is_empty()) {
            info["name"] = json!(n);
        }
        cands.extend(mc_versions_in(&mc.to_string()));
        for k in ["sources", "source", "homepage", "issues"] {
            if let (true, Some(r)) = (info["repo"].is_null(), md["contact"][k].as_str().and_then(crate::outside::repo_in)) {
                info["repo"] = json!(r);
            }
        }
        icon = match &md["icon"] {
            Value::Object(o) => o.iter().max_by_key(|(k, _)| k.parse::<u64>().unwrap_or(0)).and_then(|x| x.1.as_str()).map(String::from),
            v => v.as_str().map(String::from),
        }.or(icon);
    }
    for t in ["META-INF/neoforge.mods.toml", "META-INF/mods.toml"] {
        let Some(t) = zread(&mut z, t) else { continue };
        let one = |r: &regex::Regex| r.captures(&t).map(|c| c[1].to_string());
        if let Some(id) = one(re!(r#"(?m)^\s*modId\s*=\s*"([^"]+)""#)) {
            info["mod_ids"] = json!([id]);
        }
        if let Some(n) = one(re!(r#"(?m)^\s*displayName\s*=\s*"([^"]+)""#)) {
            info["name"] = json!(n);
        }
        for r in [re!(r#"(?m)^\s*displayURL\s*=\s*"([^"]+)""#), re!(r#"(?m)^\s*issueTrackerURL\s*=\s*"([^"]+)""#)] {
            if let (true, Some(r)) = (info["repo"].is_null(), one(r).as_deref().and_then(crate::outside::repo_in)) {
                info["repo"] = json!(r);
            }
        }
        icon = one(re!(r#"(?m)^\s*logoFile\s*=\s*"([^"]+)""#)).or(icon);
        cands.extend(one(re!(r#"(?s)modId\s*=\s*"minecraft"[^\[]*?versionRange\s*=\s*"([^"]+)""#)).iter().flat_map(|r| mc_versions_in(r)));
        break;
    }
    if let (true, Some(m)) = (list(&info["mod_ids"]).is_empty() && !is_zip, zread(&mut z, "mcmod.info").and_then(|t| mcmod(&t))) {
        info["mod_ids"] = json!([m["modid"]]);
        if let Some(n) = m["name"].as_str().filter(|n| !n.is_empty()) {
            info["name"] = json!(n);
        }
        cands.extend(mc_versions_in(&text(&m["mcversion"])));
        icon = m["logoFile"].as_str().filter(|l| !l.is_empty()).map(String::from).or(icon);
        if let Some(r) = ["url", "updateUrl"].iter().find_map(|k| m[*k].as_str().and_then(crate::outside::repo_in)) {
            info["repo"] = json!(r);
        }
    }
    if let Some(i) = icon {
        let mut b = vec![];
        if z.by_name(i.trim_start_matches('/')).is_ok_and(|f| f.take(150_000).read_to_end(&mut b).is_ok()) && b.len() < 150_000 && b.starts_with(b"\x89PNG\r\n\x1a\n") {
            info["icon"] = json!(format!("data:image/png;base64,{}", base64::engine::general_purpose::STANDARD.encode(b)));
        }
    }
    let v = versions();
    let known: Vec<&str> = list(&v).iter().filter_map(|x| x["v"].as_str()).collect();
    info["version"] = json!(cands.iter().find(|c| known.is_empty() || known.contains(&c.as_str())).or(cands.first()));
    Ok(info)
}

/// Keep a copy of a file you added, and put it in your library.
pub fn add(src: &Path, filename: &str, version: Option<String>, item: Option<&str>, explicit: bool) -> Res<Value> {
    let info = file_info(src, filename)?;
    let pack = info["kind"] != "mod";
    let version = if pack && !explicit { Some("any".into()) } else { version.filter(|v| !v.is_empty()).or(info["version"].as_str().map(String::from)).or(pack.then(|| "any".into())) };
    let mut safe = safe_name(filename.rsplit(['/', '\\']).next().unwrap_or(""));
    if !safe.to_lowercase().ends_with(".jar") && !safe.to_lowercase().ends_with(".zip") {
        safe += &format!(".{}", src.extension().unwrap_or_default().to_string_lossy());
    }
    let mut c = cfg();
    let ids = list(&info["mod_ids"]);
    let favs = c.favorites_mut();
    let name = |v: &Value| text(&v["name"]).trim().to_lowercase();
    let at = item.and_then(|i| favs.iter().position(|f| f["source"] == "local" && f["id"] == i))
        .or_else(|| favs.iter().position(|f| f["source"] == "local" && list(&f["mod_ids"]).iter().any(|m| ids.contains(m))))
        .or_else(|| favs.iter().position(|f| f["source"] == "local" && f["from_curseforge"] == true && name(f) == name(&info)))
        .unwrap_or_else(|| {
            favs.push(json!({"source": "local", "id": crate::new_id()[..12], "name": info["name"], "icon": info["icon"], "desc": info["desc"].as_str().unwrap_or(""), "url": "",
                             "kind": info["kind"], "files": [], "mod_ids": ids}));
            favs.len() - 1
        });
    let it = &mut favs[at];
    if !text(&info["icon"]).is_empty() && !text(&it["icon"]).starts_with("data:") && !text(&it["icon"]).starts_with("https:") {
        it["icon"] = info["icon"].clone();
    }
    if list(&it["mod_ids"]).is_empty() {
        it["mod_ids"] = json!(ids);
    }
    if it["repo"].is_null() && info["repo"].is_string() {
        it["repo"] = info["repo"].clone(); // only known, not followed: what you added stays what you get
    }
    let dir = local_dir().join(text(&it["id"]));
    fs::create_dir_all(&dir)?;
    fs::copy(src, dir.join(&safe))?;
    let mut files: Vec<Value> = list(&it["files"]).iter().filter(|f| f["file"] != safe.as_str()).cloned().collect();
    files.push(json!({"file": safe, "version": version.as_deref().unwrap_or("unknown"), "added": now_iso()}));
    it["files"] = json!(files);
    let out = it.clone();
    c.save()?;
    Ok(json!({"item": out, "file": safe, "version": version, "guessed": !info["version"].is_null()}))
}

pub fn change_file(id: &str, file: &str, version: Option<&str>) -> Res<()> {
    let mut c = cfg();
    let Some(it) = c.favorites_mut().iter_mut().find(|f| f["source"] == "local" && f["id"] == id) else { return err("That isn't in your modpack any more.") };
    let mut files = list(&it["files"]).to_vec();
    match version {
        Some(v) => for f in files.iter_mut().filter(|f| f["file"] == file) {
            f["version"] = json!(if v.trim().is_empty() { "unknown" } else { v.trim() });
        },
        None => {
            // only a file this item really lists, so a made-up name can't reach anything else
            if files.iter().any(|f| f["file"] == file) && safe_filename(file).is_ok_and(|s| s == file) {
                let _ = fs::remove_file(local_dir().join(id).join(file));
            }
            files.retain(|f| f["file"] != file);
        }
    }
    it["files"] = json!(files);
    c.save()
}

pub fn unique(dir: &Path, stem: &str, ext: &str) -> PathBuf {
    let s = re!(r#"[\\/:*?"<>|]+"#).replace_all(stem, "").trim().to_string();
    let s = if s.is_empty() { "ModHub".into() } else { s };
    let mut out = dir.join(format!("{s}{ext}"));
    let mut n = 2;
    while out.exists() {
        out = dir.join(format!("{s} ({n}){ext}"));
        n += 1;
    }
    out
}

pub fn backup() -> Res<Value> {
    let (los, data) = {
        let c = cfg();
        let mut set = json!({});
        for k in ["update_auto", "loader"] {
            if !c.0[k].is_null() {
                set[k] = c.0[k].clone();
            }
        }
        (c.0["loadouts"].clone(), json!({"format": 1, "app": "ModHub", "app_version": APP_VERSION, "created": now_iso(), "loadouts": c.0["loadouts"], "active_loadout": c.0["active_loadout"], "settings": set}))
    };
    let dir = downloads_dir();
    let base = format!("ModHub-backup-{}", chrono::Local::now().format("%Y-%m-%d"));
    let mut out = dir.join(format!("{base}.zip"));
    let mut n = 2;
    while out.exists() {
        out = dir.join(format!("{base}-{n}.zip"));
        n += 1;
    }
    let bad = |e: zip::result::ZipError| crate::UserError(format!("Couldn't save the backup. ({e})"));
    let part = out.with_extension("part");
    let mut z = zip::ZipWriter::new(fs::File::create(&part)?);
    let opt = zip::write::SimpleFileOptions::default();
    z.start_file(MARKER, opt).map_err(bad)?;
    z.write_all(serde_json::to_string_pretty(&data).unwrap().as_bytes())?;
    let (mut files, mut items, mut done) = (0, 0, vec![]);
    for f in los.as_object().unwrap().values().flat_map(|l| list(&l["favorites"])) {
        items += 1;
        let id = text(&f["id"]);
        if f["source"] != "local" || !re!(r"^[\w-]+$").is_match(&id) {
            continue;
        }
        for x in list(&f["files"]) {
            let name = format!("files/{id}/{}", text(&x["file"]));
            let p = local_dir().join(&id).join(text(&x["file"]));
            if p.is_file() && !done.contains(&name) {
                z.start_file(&name, opt).map_err(bad)?;
                std::io::copy(&mut fs::File::open(p)?, &mut z)?;
                done.push(name);
                files += 1;
            }
        }
    }
    z.finish().map_err(bad)?;
    fs::rename(part, &out)?;
    openable(&out);
    Ok(json!({"path": out, "file": out.file_name().unwrap().to_string_lossy(), "where": dir.file_name().unwrap_or_default().to_string_lossy(), "loadouts": los.as_object().unwrap().len(), "items": items, "files": files}))
}

/// Add a backup to this ModHub. Nothing is removed: loadouts with the same name are merged.
pub fn restore(p: &Path) -> Res<Value> {
    let no = || crate::UserError("That isn't a ModHub backup file.".into());
    let mut z = zip::ZipArchive::new(fs::File::open(p)?).map_err(|_| no())?;
    if z.index_for_name(MARKER).is_none() {
        return Err(no());
    }
    let Some(data) = zread(&mut z, MARKER).and_then(|t| serde_json::from_str::<Value>(&t).ok()) else { return err("That backup file is damaged.") };
    if data["app"] != "ModHub" || !data["loadouts"].is_object() {
        return Err(no());
    }
    let mut files = 0;
    for name in z.file_names().map(String::from).collect::<Vec<_>>() {
        let Some(m) = re!(r"^files/([\w-]+)/([^/\\]+\.(?i:jar|zip))$").captures(&name) else { continue };
        let to = local_dir().join(&m[1]).join(safe_filename(&m[2])?);
        if to.exists() {
            continue;
        }
        fs::create_dir_all(to.parent().unwrap())?;
        if let Ok(f) = z.by_name(&name) {
            const MOST: u64 = 1 << 30; // no mod or resource pack is anywhere near this
            let mut tmp = tempfile::NamedTempFile::new_in(to.parent().unwrap())?;
            if std::io::copy(&mut std::io::Read::take(f, MOST + 1), &mut tmp)? > MOST {
                return err("A file in that backup is far too big, so ModHub stopped.");
            }
            readable(tmp.path());
            tmp.persist(&to).map_err(|e| crate::UserError(format!("Couldn't put a file back: {e}")))?;
            files += 1;
        }
    }
    let (mut added, mut merged, mut items) = (vec![], vec![], 0);
    let mut c = cfg();
    for lo in data["loadouts"].as_object().unwrap().values() {
        let name: String = lo["name"].as_str().filter(|n| !n.is_empty()).unwrap_or("Restored").trim().chars().take(40).collect();
        let favs: Vec<Value> = list(&lo["favorites"]).iter().filter(|f| (f["source"] == "modrinth" || f["source"] == "local") && !text(&f["id"]).is_empty()).cloned().collect();
        let mine = c.loadouts_mut().values_mut().find(|v| text(&v["name"]).to_lowercase() == name.to_lowercase());
        if let Some(mine) = mine {
            let have = mine["favorites"].as_array_mut().unwrap();
            let new: Vec<Value> = favs.into_iter().filter(|f| !have.iter().any(|h| h["source"] == f["source"] && text(&h["id"]) == text(&f["id"]))).collect();
            items += new.len();
            if !new.is_empty() {
                merged.push(name);
            }
            have.extend(new);
        } else {
            items += favs.len();
            c.loadouts_mut().insert(crate::new_id()[..8].into(), json!({"name": name, "favorites": favs}));
            added.push(name);
        }
    }
    c.save()?;
    Ok(json!({"loadouts_added": added, "loadouts_merged": merged, "items": items, "files": files, "from": text(&data["created"]).chars().take(10).collect::<String>()}))
}

/// The computer's own folder or file picker. `None` if you cancel.
pub fn pick(kind: &str, title: &str, start: &str) -> Res<Option<String>> {
    static ONE: Mutex<()> = Mutex::new(());
    let Ok(_one) = ONE.try_lock() else { return err("A folder picker is already open. Look for it behind this window.") };
    let start = if !start.is_empty() && Path::new(start).exists() { start } else { "" };
    let folder = kind == "folder";
    let run = |c: &mut Command| -> Option<String> { Some(String::from_utf8_lossy(&c.output().ok()?.stdout).trim().to_string()).filter(|s| !s.is_empty()) };
    if cfg!(windows) {
        let ps = if folder {
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; $f = New-Object System.Windows.Forms.FolderBrowserDialog; $f.Description = $env:MH_TITLE; \
             $f.ShowNewFolderButton = $true; if ($env:MH_START) { $f.SelectedPath = $env:MH_START }; $o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true}; \
             if ($f.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($f.SelectedPath) }"
        } else {
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; $f = New-Object System.Windows.Forms.OpenFileDialog; $f.Title = $env:MH_TITLE; \
             $f.Filter = 'Mod files (*.jar)|*.jar'; if ($env:MH_START) { $f.InitialDirectory = $env:MH_START }; $o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true}; \
             if ($f.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($f.FileName) }"
        };
        return Ok(run(quiet(Command::new("powershell").args(["-STA", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]).env("MH_TITLE", title).env("MH_START", start))));
    }
    if cfg!(target_os = "macos") {
        let q = |s: &str| s.replace('\\', "").replace('"', "'");
        let what = if folder { "folder" } else { "file of type {\"jar\", \"public.data\"}" };
        let loc = if start.is_empty() { String::new() } else { format!(" default location (POSIX file \"{}\")", q(start)) };
        return Ok(run(Command::new("osascript").arg("-e").arg(format!("POSIX path of (choose {what} with prompt \"{}\"{loc})", q(title)))));
    }
    if which("zenity") {
        let mut c = Command::new("zenity");
        c.args(["--file-selection", &format!("--title={title}"), if folder { "--directory" } else { "--file-filter=Mod files | *.jar" }]);
        if !start.is_empty() {
            c.arg(format!("--filename={}/", start.trim_end_matches('/')));
        }
        return Ok(run(&mut c));
    }
    if which("kdialog") {
        let s = if start.is_empty() { home().to_string_lossy().into_owned() } else { start.into() };
        let mut c = Command::new("kdialog");
        c.args(["--title", title, if folder { "--getexistingdirectory" } else { "--getopenfilename" }, &s]);
        if !folder {
            c.arg("*.jar");
        }
        return Ok(run(&mut c));
    }
    err("Couldn't open a folder picker on this computer. Paste the path into the box instead.")
}
