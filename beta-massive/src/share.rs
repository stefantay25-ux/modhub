//! Sharing modpacks: codes, .modhub files, .mrpack files, links, and live packs friends can follow.
use crate::api::{downloads_dir, openable};
use crate::config::{cfg, data_dir, text};
use crate::files::*;
use crate::install;
use crate::jobs::Job;
use crate::library::{self, unique};
use crate::modrinth::{fav, list, projects};
use crate::net::{enc, get, json_tries, MODRINTH};
use crate::{err, re, Res, UserError, APP_VERSION};
use base64::engine::general_purpose::URL_SAFE_NO_PAD as B64;
use base64::Engine;
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Mutex;
use std::time::Instant;

static PENDING: Mutex<Vec<(String, Instant, Value)>> = Mutex::new(vec![]);
static INCOMING: Mutex<Option<String>> = Mutex::new(None);
static SEEN: Mutex<Vec<String>> = Mutex::new(vec![]); // codes you made or were already asked about

pub fn loadout(lid: &str) -> (String, Value) {
    let c = cfg();
    let id = if c.loadouts().contains_key(lid) { lid.to_string() } else { c.active() };
    (id.clone(), c.loadouts()[&id].clone())
}

fn data_of(lo: &Value) -> Value {
    json!({"n": lo["name"], "m": list(&lo["favorites"]).iter().filter(|f| f["source"] == "modrinth").map(|f| {
        format!("{}{}", match f["kind"].as_str() { Some("resourcepack") => "r", Some("shader") => "s", _ => "m" }, text(&f["id"]))
    }).collect::<Vec<_>>()})
}
fn ids_of(d: &Value) -> Vec<String> {
    list(&d["m"]).iter().take(500).filter_map(Value::as_str).filter(|x| re!(r"^[mrs][A-Za-z0-9]{2,32}$").is_match(x)).map(|x| x[1..].to_string()).collect()
}

/// Python writes JSON without spaces here; so does this, so both make the same pack from the same mods.
pub fn code(lid: &str) -> Res<Value> {
    let (_, lo) = loadout(lid);
    let n = list(&lo["favorites"]).iter().filter(|f| f["source"] == "modrinth").count();
    if n == 0 {
        return err(format!("\"{}\" has no Modrinth mods to share yet. Files you added yourself can't go in a share code.", text(&lo["name"])));
    }
    let mut z = flate2::write::ZlibEncoder::new(vec![], flate2::Compression::best());
    z.write_all(data_of(&lo).to_string().as_bytes())?;
    let code = format!("MH1-{}", B64.encode(z.finish()?));
    SEEN.lock().unwrap().push(code.clone());
    Ok(json!({"code": code, "name": lo["name"], "count": n, "own": list(&lo["favorites"]).len() - n}))
}

fn decode(t: &str) -> Res<Value> {
    if let Some(m) = re!(r"MH1L-([A-Za-z0-9]{10})").captures(t) {
        return live_fetch(&m[1]);
    }
    let Some(m) = re!(r"MH1-([A-Za-z0-9_-]{8,20000})").captures(t) else { return err("That doesn't look like a ModHub share code. They start with MH1-.") };
    let mut out = String::new();
    let ok = B64.decode(&m[1]).is_ok_and(|b| flate2::read::ZlibDecoder::new(&b[..]).take(200_000).read_to_string(&mut out).is_ok());
    let Some(d) = ok.then(|| serde_json::from_str::<Value>(&out).ok()).flatten() else { return err("That share code is damaged. Ask for it again, and copy all of it.") };
    let ids = ids_of(&d);
    if ids.is_empty() {
        return err("That share code has no mods in it.");
    }
    Ok(json!({"name": cut(d["n"].as_str().unwrap_or("Shared modpack"), 40), "ids": ids}))
}
fn cut(s: &str, n: usize) -> String {
    s.chars().take(n).collect()
}

fn preview(p: Value) -> Res<Value> {
    let ids: Vec<String> = list(&p["ids"]).iter().map(text).collect();
    let found = if ids.is_empty() { HashMap::new() } else { projects(&ids)? };
    let favs: Vec<Value> = ids.iter().filter_map(|i| found.get(i).or_else(|| found.values().find(|x| x["slug"] == i.as_str()))).map(fav).collect();
    let tok = crate::new_id();
    let own: Vec<String> = list(&p["own_files"]).iter().map(|f| Path::new(&text(f)).file_name().unwrap_or_default().to_string_lossy().into_owned()).collect();
    let out = json!({"token": tok, "name": p["name"], "items": favs, "missing": ids.len() - favs.len() + p["unmatched"].as_u64().unwrap_or(0) as usize, "own": own, "live": p["live"].is_object()});
    let mut pend = PENDING.lock().unwrap();
    pend.retain(|x| x.1.elapsed().as_secs() < 3600);
    let mut keep = p;
    keep["favorites"] = json!(favs);
    pend.push((tok, Instant::now(), keep));
    Ok(out)
}
pub fn preview_code(c: &str) -> Res<Value> {
    preview(decode(c)?)
}

/// A Modrinth modpack: each mod is found on Modrinth by its hash, and extra files it carries are kept.
fn read_mrpack(p: &Path, shown: &str) -> Res<Value> {
    let no = || UserError(format!("{shown} isn't a Modrinth modpack."));
    let mut z = zip::ZipArchive::new(fs::File::open(p)?).map_err(|_| no())?;
    let index = zread(&mut z, "modrinth.index.json").and_then(|t| serde_json::from_str::<Value>(&t).ok()).ok_or_else(no)?;
    let hashes: Vec<String> = list(&index["files"]).iter().take(1000).filter(|f| re!(r"^(mods|resourcepacks|shaderpacks)/").is_match(&text(&f["path"])))
        .filter_map(|f| f["hashes"]["sha1"].as_str()).filter(|h| re!(r"^[0-9a-fA-F]{40}$").is_match(h)).map(str::to_lowercase).collect();
    let found = if hashes.is_empty() { Value::Null } else { crate::net::json("POST", &format!("{MODRINTH}/version_files"), Some(&json!({"hashes": hashes, "algorithm": "sha1"})))? };
    let mut ids: Vec<String> = vec![];
    for h in &hashes {
        if let Some(i) = found[h]["project_id"].as_str().filter(|i| !ids.iter().any(|x| x == i)) {
            ids.push(i.into());
        }
    }
    let dir = data_dir().join("shared").join(&crate::new_id()[..8]);
    let (mut own, mut total) = (vec![], 0u64);
    for n in z.file_names().map(String::from).take(2000).collect::<Vec<_>>() {
        let Some(m) = re!(r"^(?:client-)?overrides/(?:mods|resourcepacks|shaderpacks)/([^/]+\.(?i:jar|zip))$").captures(&n) else { continue };
        let (Ok(name), Ok(mut f)) = (safe_filename(&m[1]), z.by_name(&n)) else { continue };
        total += f.size();
        if total > 300_000_000 {
            break;
        }
        fs::create_dir_all(&dir)?;
        let to = dir.join(name);
        std::io::copy(&mut f, &mut fs::File::create(&to)?)?;
        own.push(to);
    }
    if ids.is_empty() && own.is_empty() {
        return err(format!("ModHub couldn't find any of {shown}'s mods on Modrinth."));
    }
    let stem = p.file_stem().unwrap_or_default().to_string_lossy();
    let mut out = json!({"name": cut(index["name"].as_str().filter(|n| !n.is_empty()).unwrap_or(&stem), 40), "ids": ids, "own_files": own, "unmatched": hashes.len() - ids.len()});
    // remember which pack and version this is, so it can be updated later
    if let Some(sha) = sha1_of(p) {
        let v = crate::net::json("POST", &format!("{MODRINTH}/version_files"), Some(&json!({"hashes": [sha], "algorithm": "sha1"}))).unwrap_or(Value::Null);
        if let Some(pid) = v[&sha]["project_id"].as_str() {
            out["pack"] = json!({"id": pid, "version": v[&sha]["id"], "number": v[&sha]["version_number"], "date": v[&sha]["date_published"], "items": ids});
        }
    }
    Ok(out)
}

pub fn preview_file(p: &Path, shown: &str) -> Res<Value> {
    if shown.to_lowercase().ends_with(".mrpack") {
        return preview(read_mrpack(p, shown)?);
    }
    let t = fs::read(p)?;
    preview_code(&String::from_utf8_lossy(&t[..t.len().min(500_000)]))
}

pub fn import(token: &str, new: bool, name: &str) -> Res<Value> {
    let p = {
        let mut pend = PENDING.lock().unwrap();
        let Some(i) = pend.iter().position(|x| x.0 == token) else { return err("That share has expired. Open the code or file again.") };
        pend.remove(i).2
    };
    let live = p["live"].is_object() && new;
    let (added, target) = {
        let mut c = cfg();
        if new {
            let want = [name.trim(), p["name"].as_str().unwrap_or("")].into_iter().find(|n| !n.is_empty()).unwrap_or("Shared modpack").to_string();
            let base = cut(&want, 40);
            let (mut nm, mut n) = (base.clone(), 2);
            while c.loadouts().values().any(|v| text(&v["name"]).to_lowercase() == nm.to_lowercase()) {
                let tail = format!(" {n}");
                nm = cut(&base, 40 - tail.len()) + &tail;
                n += 1;
            }
            let id = crate::new_id()[..8].to_string();
            let mut lo = json!({"name": nm, "favorites": []});
            if live {
                lo["live"] = json!({"id": p["live"]["id"], "rev": p["live"]["rev"], "items": p["ids"], "checked": now_iso(), "pack_name": p["name"]});
            }
            if p["pack"].is_object() {
                lo["pack"] = p["pack"].clone();
            }
            c.loadouts_mut().insert(id.clone(), lo);
            c.0["active_loadout"] = json!(id);
        }
        let mut n = 0;
        for f in list(&p["favorites"]) {
            if !c.favorites().iter().any(|h| h["source"] == "modrinth" && h["id"] == f["id"]) {
                c.favorites_mut().push(f.clone());
                n += 1;
            }
        }
        c.save()?;
        let a = c.active();
        (n, c.loadouts()[&a]["name"].clone())
    };
    let mut own = 0;
    for f in list(&p["own_files"]).iter().map(|f| PathBuf::from(text(f))) {
        let n = f.file_name().unwrap_or_default().to_string_lossy().into_owned();
        own += library::add(&f, &n, None, None, false).is_ok() as u32;
        let _ = fs::remove_file(&f);
        let _ = f.parent().map(fs::remove_dir);
    }
    Ok(json!({"added": added, "own": own, "loadout": target, "following": live}))
}

fn saved(out: &Path) -> Value {
    openable(out);
    json!({"path": out, "file": out.file_name().unwrap().to_string_lossy(), "where": out.parent().and_then(Path::file_name).unwrap_or_default().to_string_lossy()})
}

pub fn save_file(lid: &str) -> Res<Value> {
    let c = code(lid)?;
    let id = loadout(lid).0;
    let live = cfg().0["live_hosted"][&id]["id"].as_str().map(|i| format!("MH1L-{i}"));
    let out = unique(&downloads_dir(), &text(&c["name"]), ".modhub");
    write_json(&out, &json!({"format": "modhub-pack", "version": 1, "name": c["name"], "code": live.map(|l| json!(l)).unwrap_or(c["code"].clone()), "made_with": format!("ModHub {APP_VERSION}")}))?;
    let mut s = saved(&out);
    s["count"] = c["count"].clone();
    s["own"] = c["own"].clone();
    Ok(s)
}

pub fn mrpack(job: &Job, lid: &str, gv: &str, loader: &str) -> Res<Value> {
    if gv.is_empty() || !crate::LOADERS.contains(&loader) {
        return err("Pick a Minecraft version and a loader.");
    }
    let lo = loadout(lid).1;
    let name = text(&lo["name"]);
    if list(&lo["favorites"]).is_empty() {
        return err(format!("\"{name}\" is empty."));
    }
    job.log(format!("Working out {name} for Minecraft {gv} ({loader})..."));
    let ports = cfg().0["ports"].clone();
    let items = install::resolve(job, list(&lo["favorites"]), gv, loader, &ports)?;
    if !items.iter().any(|i| i["status"] == "ready") {
        return err(format!("Nothing in \"{name}\" is out for {gv} yet."));
    }
    let lv = install::loader_version(loader, gv)?;
    let (mut files, mut extra) = (vec![], vec![]);
    for it in items.iter().filter(|i| i["status"] == "ready") {
        let f = &it["file"];
        let path = format!("{}/{}", match it["kind"].as_str() { Some("resourcepack") => "resourcepacks", Some("shader") => "shaderpacks", _ => "mods" }, text(&f["filename"]));
        if let Some(l) = f["local"].as_str() {
            extra.push((PathBuf::from(l), format!("overrides/{path}")));
        } else if f["sha1"].is_string() && f["sha512"].is_string() {
            files.push(json!({"path": path, "hashes": {"sha1": f["sha1"], "sha512": f["sha512"]}, "env": {"client": "required", "server": "required"}, "downloads": [f["url"]], "fileSize": f["size"].as_u64().unwrap_or(0)}));
        }
    }
    let mut deps = json!({ "minecraft": gv });
    deps[match loader { "fabric" => "fabric-loader", "quilt" => "quilt-loader", l => l }] = json!(lv);
    let out = unique(&downloads_dir(), &format!("{name} {gv}"), ".mrpack");
    let bad = |e: zip::result::ZipError| UserError(format!("Couldn't build the pack file. ({e})"));
    let part = out.with_extension("part");
    let mut z = zip::ZipWriter::new(fs::File::create(&part)?);
    let opt = zip::write::SimpleFileOptions::default();
    z.start_file("modrinth.index.json", opt).map_err(bad)?;
    let n = files.len() + extra.len();
    z.write_all(serde_json::to_string_pretty(&json!({"formatVersion": 1, "game": "minecraft", "versionId": "1.0", "name": name, "summary": format!("Made with ModHub {APP_VERSION}"), "files": files, "dependencies": deps})).unwrap().as_bytes())?;
    for (src, arc) in extra.iter().filter(|x| x.0.is_file()) {
        z.start_file(arc.as_str(), opt).map_err(bad)?;
        std::io::copy(&mut fs::File::open(src)?, &mut z)?;
    }
    z.finish().map_err(bad)?;
    fs::rename(part, &out)?;
    job.log(format!("Saved {}", out.file_name().unwrap().to_string_lossy()));
    let mut s = saved(&out);
    s["count"] = json!(n);
    s["left_out"] = json!(items.iter().filter(|i| i["status"] != "ready" && i["favorite"] == true).map(|i| json!({"name": i["name"], "status": i["status"]})).collect::<Vec<_>>());
    Ok(s)
}

// ---- opening a pack from a link, a file or a copied code ----

pub fn find_code(t: &str) -> Option<String> {
    let t = t.replace("%2D", "-").replace("%2d", "-");
    re!(r"MH1L-[A-Za-z0-9]{10}|MH1-[A-Za-z0-9_-]{8,}").find(&t).map(|m| m.as_str().into())
}
pub fn code_from_args(args: &[String]) -> Option<String> {
    args.iter().find_map(|a| {
        let l = a.to_lowercase();
        if l.starts_with("modhub:") { find_code(a) } else if l.ends_with(".modhub") { find_code(&String::from_utf8_lossy(&fs::read(a).ok()?)) } else { None }
    })
}
pub fn incoming(t: &str) -> bool {
    let c = find_code(t);
    let ok = c.is_some();
    if ok {
        *INCOMING.lock().unwrap() = c;
    }
    ok
}
pub fn pending(clip: bool) -> Value {
    if let Some(c) = INCOMING.lock().unwrap().take() {
        return json!({"code": c, "from": "link"});
    }
    if !clip || cfg().0["clip_detect"] == false {
        return json!({ "code": null });
    }
    // the clipboard is only checked for a ModHub code; it's never kept or sent anywhere
    let Some(c) = arboard::Clipboard::new().and_then(|mut c| c.get_text()).ok().and_then(|t| find_code(&cut(&t, 200_000))) else { return json!({ "code": null }) };
    let mut seen = SEEN.lock().unwrap();
    if seen.contains(&c) {
        return json!({ "code": null });
    }
    seen.push(c.clone());
    json!({"code": c, "from": "clipboard"})
}

pub fn links_state(c: &Value) -> Value {
    if cfg!(target_os = "macos") { json!({"ask": false, "on": null}) } else { json!({"ask": c["links"].is_null(), "on": c["links"]}) }
}
pub fn set_links(on: bool) -> Res<()> {
    {
        let mut c = cfg();
        c.0["links"] = json!(on);
        c.save()?;
    }
    if on { register() } else { unregister() }
    Ok(())
}
const CLASSES: &str = r"HKCU\Software\Classes";
fn reg(args: &[&str]) -> Option<String> {
    let o = quiet(Command::new("reg").args(args)).output().ok()?;
    o.status.success().then(|| String::from_utf8_lossy(&o.stdout).into_owned())
}
fn desktop_dir() -> PathBuf {
    home().join(".local/share/applications")
}
/// Let modhub:// links and .modhub files open ModHub, only for you and only after you said yes.
pub fn register() {
    if cfg().0["links"] != true {
        return;
    }
    let Ok(exe) = std::env::current_exe() else { return };
    let exe = exe.to_string_lossy().into_owned();
    if cfg!(windows) {
        let run = format!("\"{exe}\" \"%1\"");
        let icon = format!("\"{exe}\",0");
        for (key, name, val) in [("modhub", "", "URL:ModHub pack"), ("modhub", "URL Protocol", ""), (r"modhub\shell\open\command", "", &run), (r"modhub\DefaultIcon", "", &icon), (".modhub", "", "ModHub.Pack"),
                                 ("ModHub.Pack", "", "ModHub modpack"), (r"ModHub.Pack\shell\open\command", "", &run), (r"ModHub.Pack\DefaultIcon", "", &icon)] {
            let k = format!(r"{CLASSES}\{key}");
            let mut a = vec!["add", &k];
            if name.is_empty() { a.push("/ve") } else { a.extend(["/v", name]) }
            a.extend(["/t", "REG_SZ", "/d", val, "/f"]);
            reg(&a);
        }
    } else if cfg!(target_os = "linux") {
        let p = desktop_dir().join("modhub-links.desktop");
        let t = format!("[Desktop Entry]\nType=Application\nName=ModHub\nNoDisplay=true\nExec=\"{exe}\" %u\nMimeType=x-scheme-handler/modhub;\n");
        if fs::read_to_string(&p).ok().as_deref() != Some(&t) && write_atomic(&p, t.as_bytes(), false).is_ok() && which("xdg-mime") {
            let _ = Command::new("xdg-mime").args(["default", "modhub-links.desktop", "x-scheme-handler/modhub"]).output();
        }
    }
}
pub fn unregister() {
    if cfg!(windows) {
        for k in ["modhub", "ModHub.Pack"] {
            reg(&["delete", &format!(r"{CLASSES}\{k}"), "/f"]);
        }
        let ext = format!(r"{CLASSES}\.modhub");
        if reg(&["query", &ext, "/ve"]).is_some_and(|o| o.contains("ModHub.Pack")) {
            reg(&["delete", &ext, "/f"]);
        }
    } else if cfg!(target_os = "linux") {
        let _ = fs::remove_file(desktop_dir().join("modhub-links.desktop"));
    }
}

// ---- live packs ----

pub fn live_url() -> String {
    std::env::var("MODHUB_PACKS_URL").map(|u| u.trim_end_matches('/').to_string()).unwrap_or_else(|_| text(&cfg().0["endpoints"]["packs"]))
}
/// Where the live-pack server is. Kept in the repo, so it can be switched on without a new release.
pub fn fetch_endpoints() {
    let Ok(r) = json_tries("GET", &format!("https://raw.githubusercontent.com/{}/main/endpoints.json", crate::REPO), None, 1) else { return };
    let u = Some(text(&r["packs"])).map(|u| u.trim_end_matches('/').to_string()).filter(|u| u.len() < 200 && re!(r"^https://[A-Za-z0-9.-]+(/[A-Za-z0-9._/-]*)?$").is_match(u)).unwrap_or_default();
    let mut c = cfg();
    if text(&c.0["endpoints"]["packs"]) != u {
        c.0["endpoints"] = json!({ "packs": u });
        let _ = c.save();
    }
}
fn live(method: &str, path: &str, body: Option<Value>, key: &str) -> Res<Value> {
    let base = live_url();
    if base.is_empty() {
        return err("Live packs aren't switched on yet. Check back soon.");
    }
    let mut r = ureq::request(method, &format!("{base}{path}")).timeout(std::time::Duration::from_secs(20)).set("User-Agent", &format!("modhub/{APP_VERSION}"));
    if !key.is_empty() {
        r = r.set("Authorization", &format!("Bearer {key}"));
    }
    let got = match body { Some(b) => r.send_json(b), None => r.call() };
    match got {
        Ok(r) => { let mut t = String::new(); r.into_reader().take(100_000).read_to_string(&mut t)?; Ok(serde_json::from_str(&t).unwrap_or(Value::Null)) }
        Err(ureq::Error::Status(404, _)) => Ok(Value::Null),
        Err(ureq::Error::Status(c, r)) => {
            let m = r.into_string().ok().and_then(|t| serde_json::from_str::<Value>(&t).ok()).and_then(|v| v["error"].as_str().map(String::from)).unwrap_or(c.to_string());
            err(format!("The live pack server said no: {m}."))
        }
        Err(e) => err(format!("Couldn't reach the live pack server. Check your internet. ({e})")),
    }
}
fn live_fetch(id: &str) -> Res<Value> {
    let r = live("GET", &format!("/p/{id}"), None, "")?;
    if r.is_null() {
        return err("That live pack isn't shared any more. Ask your friend for a new code.");
    }
    let ids = ids_of(&r["pack"]);
    if ids.is_empty() {
        return err("That live pack is empty.");
    }
    Ok(json!({"name": cut(r["pack"]["n"].as_str().unwrap_or("Shared modpack"), 40), "ids": ids, "live": {"id": id, "rev": r["rev"].as_u64().unwrap_or(1)}}))
}
fn mark(d: &Value) -> String {
    crate::net::hex(&Sha256::digest(crate::api::py_json(d)))[..20].into()
}
pub fn live_start(lid: &str) -> Res<Value> {
    let (id, lo) = loadout(lid);
    let mut pid = text(&cfg().0["live_hosted"][&id]["id"]);
    if pid.is_empty() {
        let d = data_of(&lo);
        if list(&d["m"]).is_empty() {
            return err(format!("\"{}\" has no Modrinth mods to share yet.", text(&lo["name"])));
        }
        let r = live("POST", "/p", Some(json!({ "pack": d })), "")?;
        pid = text(&r["id"]);
        if !re!(r"^[A-Za-z0-9]{10}$").is_match(&pid) || !re!(r"^[0-9a-f]{64}$").is_match(&text(&r["key"])) {
            return err("The live pack server gave a strange answer. Try again later.");
        }
        let mut c = cfg();
        if !c.0["live_hosted"].is_object() {
            c.0["live_hosted"] = json!({});
        }
        c.0["live_hosted"][&id] = json!({"id": pid, "key": r["key"], "rev": r["rev"].as_u64().unwrap_or(1), "hash": mark(&d), "since": now_iso()});
        c.save()?;
    }
    let code = format!("MH1L-{pid}");
    SEEN.lock().unwrap().push(code.clone());
    Ok(json!({"code": code, "name": lo["name"]}))
}
pub fn live_stop(lid: &str) -> Res<()> {
    let h = {
        let mut c = cfg();
        let h = c.0.get_mut("live_hosted").and_then(Value::as_object_mut).and_then(|o| o.shift_remove(lid));
        c.save()?;
        h
    };
    if let Some(h) = h {
        let _ = live("DELETE", &format!("/p/{}", text(&h["id"])), None, &text(&h["key"]));
    }
    Ok(())
}
/// Send changes from the packs you host. Only talks to the server when something changed.
pub fn live_push() {
    let (hosted, los) = { let c = cfg(); (c.0["live_hosted"].as_object().cloned().unwrap_or_default(), c.0["loadouts"].clone()) };
    for (lid, h) in hosted {
        if los[&lid].is_null() {
            let _ = live_stop(&lid);
            continue;
        }
        let d = data_of(&los[&lid]);
        if h["hash"] == mark(&d).as_str() || list(&d["m"]).is_empty() {
            continue;
        }
        let Ok(r) = live("PUT", &format!("/p/{}", text(&h["id"])), Some(json!({ "pack": d })), &text(&h["key"])) else { continue };
        let mut c = cfg();
        if r.is_null() {
            c.0["live_hosted"].as_object_mut().unwrap().shift_remove(&lid);
        } else if let Some(x) = c.0["live_hosted"].get_mut(&lid) {
            x["hash"] = json!(mark(&d));
            x["pushed"] = json!(now_iso());
            if r["rev"].is_u64() {
                x["rev"] = r["rev"].clone();
            }
        }
        let _ = c.save();
    }
}
/// Look for changes to the packs you follow. Anything that adds or removes mods asks first.
pub fn live_check(only: &str) {
    if live_url().is_empty() {
        return;
    }
    let follow: Vec<(String, Value)> = cfg().loadouts().iter().filter(|(k, v)| v["live"].is_object() && v["live"]["ended"] != true && (only.is_empty() || k.as_str() == only)).map(|(k, v)| (k.clone(), v["live"].clone())).collect();
    for (k, lv) in follow {
        let Ok(r) = live("GET", &format!("/p/{}", text(&lv["id"])), None, "") else { continue };
        let ids = ids_of(&r["pack"]);
        let rev = r["rev"].as_u64().unwrap_or(0);
        let old: Vec<String> = list(&lv["items"]).iter().map(text).collect();
        let new = !r.is_null() && rev > lv["rev"].as_u64().unwrap_or(0) && lv["pending"]["rev"].as_u64() != Some(rev);
        let added: Vec<String> = if new { ids.iter().filter(|i| !old.contains(i)).cloned().collect() } else { vec![] };
        let removed: Vec<&String> = if new { old.iter().filter(|i| !ids.contains(i)).collect() } else { vec![] };
        let found = if added.is_empty() { HashMap::new() } else { match projects(&added) { Ok(f) => f, Err(_) => continue } };
        let mut c = cfg();
        let Some(lo) = c.loadouts_mut().get_mut(&k).filter(|l| l["live"].is_object()) else { continue };
        let favs = list(&lo["favorites"]).to_vec();
        let l = lo["live"].as_object_mut().unwrap();
        l.insert("checked".into(), json!(now_iso()));
        if r.is_null() {
            l.insert("ended".into(), json!(true));
            l.shift_remove("pending");
        } else if new && added.is_empty() && removed.is_empty() {
            l.insert("rev".into(), json!(rev));
            l.insert("items".into(), json!(ids));
            l.shift_remove("pending");
        } else if new {
            let rem: Vec<Value> = removed.iter().filter_map(|i| favs.iter().find(|f| f["id"] == i.as_str())).map(|f| json!({"id": f["id"], "name": f["name"], "icon": text(&f["icon"])})).collect();
            l.insert("pending".into(), json!({"rev": rev, "items": ids, "at": now_iso(), "added": added.iter().filter_map(|i| found.get(i)).map(fav).collect::<Vec<_>>(), "removed": rem, "name": cut(&text(&r["pack"]["n"]), 40)}));
        }
        let _ = c.save();
    }
}
/// Change a loadout the way its pack changed, then update the instances that use it. Mods you added stay.
fn apply_change(job: &Job, lid: &str, added: &[Value], removed: &[Value], done: impl FnOnce(&mut Map<String, Value>)) -> Res<Value> {
    let (name, n, recs) = {
        let mut c = cfg();
        let lo = c.loadouts_mut().get_mut(lid).ok_or(UserError("That modpack isn't there any more.".into()))?;
        let favs = lo["favorites"].as_array_mut().unwrap();
        favs.retain(|f| !(f["source"] == "modrinth" && removed.iter().any(|r| r["id"] == f["id"])));
        let new: Vec<Value> = added.iter().filter(|a| !favs.iter().any(|f| f["source"] == "modrinth" && f["id"] == a["id"])).cloned().collect();
        let n = new.len();
        favs.extend(new);
        done(lo.as_object_mut().unwrap());
        let name = text(&lo["name"]);
        let recs: Vec<Value> = list(&c.0["installs"]).iter().filter(|r| r["loadout"] == lid && !install::is_export(r)).cloned().collect();
        c.save()?;
        (name, n, recs)
    };
    job.log(format!("{name}: added {n}, removed {}", removed.len()));
    let (mut ok, mut wait) = (vec![], vec![]);
    for (i, r) in recs.iter().enumerate() {
        if !Path::new(&text(&r["path"])).parent().is_some_and(Path::exists) {
            continue;
        }
        job.log(format!("--- {}", text(&r["name"])));
        match install::install(job, &install::request(r), false) {
            Ok(_) => ok.push(r["name"].clone()),
            Err(e) => { job.log(format!("{}: {e}", text(&r["name"]))); wait.push(json!({"name": r["name"], "why": e.0})) }
        }
        job.progress((i + 1) as f64 / recs.len() as f64);
    }
    let mut out = json!({"added": n, "removed": removed.len(), "instances": ok, "loadout": name});
    if !wait.is_empty() {
        out["waiting"] = json!(wait);
    }
    Ok(out)
}
pub fn live_apply(job: &Job, lid: &str) -> Res<Value> {
    let p = cfg().0["loadouts"][lid]["live"]["pending"].clone();
    if p.is_null() {
        return err("That pack is already up to date.");
    }
    apply_change(job, lid, list(&p["added"]), list(&p["removed"]), |lo| {
        let l = lo["live"].as_object_mut().unwrap();
        l.insert("rev".into(), p["rev"].clone());
        l.insert("items".into(), p["items"].clone());
        l.shift_remove("pending");
    })
}
pub fn live_view(c: &Value) -> Vec<Value> {
    let mut out = vec![];
    for (lid, h) in c["live_hosted"].as_object().into_iter().flatten().filter(|(k, _)| !c["loadouts"][k.as_str()].is_null()) {
        out.push(json!({"loadout": lid, "name": c["loadouts"][lid]["name"], "role": "host", "code": format!("MH1L-{}", text(&h["id"])), "since": text(&h["since"]), "pushed": text(&h["pushed"])}));
    }
    for (lid, lo) in c["loadouts"].as_object().unwrap().iter().filter(|(_, v)| v["live"].is_object()) {
        let l = &lo["live"];
        let p = &l["pending"];
        let pend = if p.is_object() { json!({"added": p["added"], "removed": p["removed"], "rev": p["rev"], "at": p["at"], "later": p["later"] == true}) } else { Value::Null };
        out.push(json!({"loadout": lid, "name": lo["name"], "role": "follow", "code": format!("MH1L-{}", text(&l["id"])), "checked": text(&l["checked"]), "ended": l["ended"] == true, "pending": pend}));
    }
    out
}

// ---- new in 5.0: update a modpack you imported, and keep the mods you added ----

/// Look for a newer version of the Modrinth packs your loadouts came from.
pub fn check_packs() -> Res<Vec<Value>> {
    let packs: Vec<(String, Value)> = cfg().loadouts().iter().filter(|(_, v)| v["pack"]["id"].is_string()).map(|(k, v)| (k.clone(), v.clone())).collect();
    let mut out = vec![];
    for (lid, lo) in packs {
        let p = &lo["pack"];
        let vs = get(&format!("{MODRINTH}/project/{}/version", enc(&text(&p["id"]))))?;
        let cur = list(&vs).iter().find(|v| v["id"] == p["version"]);
        let ld = |v: &Value| v["loaders"].clone();
        let new = list(&vs).iter().filter(|v| v["version_type"] == "release" && text(&v["date_published"]) > text(&p["date"]) && cur.is_none_or(|c| ld(c) == ld(v))).max_by_key(|v| text(&v["date_published"]));
        let Some(v) = new else { continue };
        if p["update"]["version"] == v["id"] {
            out.push(json!({"loadout": lid, "name": lo["name"], "update": p["update"]}));
            continue;
        }
        let Some(f) = crate::modrinth::primary_file(v) else { continue };
        let tmp = tempfile::tempdir()?;
        let path = tmp.path().join("pack.mrpack");
        crate::net::download(&text(&f["url"]), &path, f["hashes"]["sha1"].as_str())?;
        let got = read_mrpack(&path, "That pack")?;
        // files packed inside a modpack stay with the pack; only mods from Modrinth are compared here
        for x in list(&got["own_files"]) {
            let _ = fs::remove_file(text(x));
        }
        let ids: Vec<String> = list(&got["ids"]).iter().map(text).collect();
        let old: Vec<String> = list(&p["items"]).iter().map(text).collect();
        let add: Vec<String> = ids.iter().filter(|i| !old.contains(i)).cloned().collect();
        let found = if add.is_empty() { HashMap::new() } else { projects(&add)? };
        let favs = list(&lo["favorites"]);
        let mine: Vec<&Value> = favs.iter().filter(|f| f["source"] != "modrinth" || !old.contains(&text(&f["id"]))).map(|f| &f["name"]).collect();
        let up = json!({"version": v["id"], "number": v["version_number"], "date": v["date_published"], "items": ids, "game_versions": v["game_versions"], "changelog": cut(&text(&v["changelog"]), 1500),
            "added": add.iter().filter_map(|i| found.get(i)).map(fav).collect::<Vec<_>>(),
            "removed": favs.iter().filter(|f| old.contains(&text(&f["id"])) && !ids.contains(&text(&f["id"]))).map(|f| json!({"id": f["id"], "name": f["name"], "icon": f["icon"]})).collect::<Vec<_>>(), "yours": mine});
        out.push(json!({"loadout": lid, "name": lo["name"], "update": up}));
        let mut c = cfg();
        if let Some(l) = c.loadouts_mut().get_mut(&lid) {
            l["pack"]["update"] = up;
        }
        c.save()?;
    }
    Ok(out)
}
pub fn apply_pack(job: &Job, lid: &str) -> Res<Value> {
    let u = cfg().0["loadouts"][lid]["pack"]["update"].clone();
    if u.is_null() {
        return err("That pack is already up to date.");
    }
    // the pack may have moved to a newer Minecraft: instances stay on theirs, so your worlds are never moved without you asking
    apply_change(job, lid, list(&u["added"]), list(&u["removed"]), |lo| {
        let p = lo["pack"].as_object_mut().unwrap();
        for k in ["version", "number", "date", "items"] {
            p.insert(k.into(), u[k].clone());
        }
        p.shift_remove("update");
    })
}
