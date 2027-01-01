//! Working out what to install for a version, putting it in place, and setting up the launcher.
use crate::compat::check_and_fix;
use crate::config::{cfg, data_dir, launcher_path, local_dir, text};
use crate::files::*;
use crate::jobs::Job;
use crate::modrinth::*;
use crate::net::{download, enc, get, MODRINTH};
use crate::{err, loader_name, pmap, re, safe, Res, UserError, LOADERS};
use serde_json::{json, Map, Value};
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};

pub const MANIFEST: &str = ".modhub.json";
const VERSIONS: &str = ".modhub-versions.json";
/// Mods that were already in a folder of yours when ModHub came along. They're kept up to date, but never taken out.
const YOURS: &str = ".modhub-yours.json";
const AT_ONCE: usize = 8;

// ---- what to install ----

fn local_file_for(fav: &Value, gv: &str) -> Option<Value> {
    let fs = list(&fav["files"]);
    fs.iter().rfind(|f| f["version"] == gv).or_else(|| fs.iter().rfind(|f| f["version"] == "any")).cloned()
}

fn find_port(ports: &Value, key: &str, gv: &str, loader: &str) -> Option<Value> {
    ports.as_object()?.values().find(|p| {
        p["key"] == key && p["version"] == gv && p["jar"].as_str().is_some_and(|j| Path::new(j).exists())
            && (p["loader"] == loader || (loader == "quilt" && p["loader"] == "fabric"))
    }).cloned()
}

/// The mod that runs shaders: Iris, or Oculus on Forge.
fn shader_loader(loader: &str) -> Option<Value> {
    let slug = if loader == "forge" { "oculus" } else { "iris" };
    let p = get(&format!("{MODRINTH}/project/{slug}")).ok()?;
    p["id"].is_string().then(|| json!({"source": "modrinth", "id": p["id"], "name": p["title"].as_str().unwrap_or(slug),
        "url": format!("https://modrinth.com/mod/{}", p["slug"].as_str().unwrap_or(slug)), "icon": p["icon_url"].as_str().unwrap_or(""), "kind": "mod"}))
}

fn note(it: &mut Value, s: String) {
    it["notes"].as_array_mut().unwrap().push(json!(s));
}

fn add(order: &mut Vec<Value>, fav: &Value, dep_of: Option<&str>) {
    let key = format!("{}:{}", text(&fav["source"]), text(&fav["id"]));
    if let Some(it) = order.iter_mut().find(|i| i["key"] == key.as_str()) {
        if let Some(d) = dep_of {
            let l = it["dep_of"].as_array_mut().unwrap();
            if !l.iter().any(|x| x == d) {
                l.push(json!(d));
            }
        }
        return;
    }
    let name = Some(text(&fav["name"])).filter(|n| !n.is_empty()).unwrap_or(text(&fav["id"]));
    order.push(json!({"key": key, "source": fav["source"], "id": fav["id"], "name": name, "url": fav["url"].as_str().unwrap_or(""),
        "icon": fav["icon"].as_str().unwrap_or(""), "kind": fav["kind"].as_str().filter(|k| !k.is_empty()).unwrap_or("mod"),
        "dep_of": dep_of.map(|d| vec![d]).unwrap_or_default(), "favorite": dep_of.is_none(), "status": "pending", "version": "", "notes": [], "fav": fav}));
}

/// What Modrinth said about one item, looked up before anything is decided.
struct Found {
    version: Option<Value>,
    older: bool,
    deps: Vec<String>,
}

fn look_up(it: &Value, gv: &str, loader: &str, pins: &Value) -> Res<Found> {
    let id = text(&it["id"]);
    let kind = it["kind"].as_str().unwrap_or("mod");
    let pin = if kind == "mod" { pins[format!("{id}|{gv}|{loader}")].clone() } else { Value::Null };
    let mut version = latest_for(&id, &watch_loaders(kind, loader), gv, &pin)?;
    let mut older = false;
    if version.is_none() && kind != "mod" {
        version = latest_any(&id)?;
        older = version.is_some();
    }
    let mut deps = vec![];
    if kind == "mod" {
        for d in version.iter().flat_map(|v| list(&v["dependencies"])).filter(|d| d["dependency_type"] == "required") {
            if let Some(p) = d["project_id"].as_str() {
                deps.push(p.into());
            } else if let Some(vid) = d["version_id"].as_str() {
                if let Some(p) = get(&format!("{MODRINTH}/version/{}", enc(vid)))?["project_id"].as_str() {
                    deps.push(p.into());
                }
            }
        }
    }
    Ok(Found { version, older, deps })
}

pub fn resolve(job: &Job, favorites: &[Value], gv: &str, loader: &str, ports: &Value) -> Res<Vec<Value>> {
    let pins = cfg().0["pins"].clone();
    let mut order = vec![];
    for f in favorites {
        add(&mut order, f, None);
    }
    let sl = order.iter().any(|i| i["kind"] == "shader").then(|| shader_loader(loader)).flatten();
    let (mut i, seen) = (0, AtomicUsize::new(0));
    // each round looks up everything known so far, several at a time; what they need makes up the next round
    while i < order.len() {
        let total = order.len();
        let found = pmap(&order[i..], AT_ONCE, |it| {
            job.log(format!("Checking {}...", text(&it["name"])));
            let r = if it["source"] == "local" { Ok(None) } else { look_up(it, gv, loader, &pins).map(Some) };
            job.progress(0.05 + 0.4 * (seen.fetch_add(1, Ordering::Relaxed) + 1) as f64 / total as f64);
            r
        });
        for got in found {
            let got = got?;
            let mut it = order[i].take();
            let name = text(&it["name"]);
            let mut needs = vec![];
            match got {
                None => {
                    let id = text(&it["id"]);
                    match local_file_for(&it["fav"], gv) {
                        None => it["status"] = json!("needs_file"),
                        Some(pick) => {
                            let file = text(&pick["file"]);
                            let path = local_dir().join(&id).join(&file);
                            if path.exists() {
                                it["status"] = json!("ready");
                                it["version"] = json!(if pick["version"] == "any" { "your file (any version)" } else { "your file" });
                                it["file"] = json!({"local": path, "filename": file, "sha1": null});
                            } else {
                                it["status"] = json!("needs_file");
                                note(&mut it, "the saved file is missing, add it again".into());
                            }
                        }
                    }
                }
                Some(fd) => {
                    if it["kind"] == "shader" {
                        match &sl {
                            Some(s) => needs.push(s.clone()),
                            None => note(&mut it, "needs a shader mod for this loader. Add Iris or Oculus yourself".into()),
                        }
                    }
                    if let (true, Some(v)) = (fd.older, &fd.version) {
                        let made = list(&v["game_versions"]).last().map(text).unwrap_or("an older version".into());
                        note(&mut it, format!("made for {made}, usually still works"));
                    }
                    match fd.version.as_ref().and_then(|v| Some((v, primary_file(v)?))) {
                        None => it["status"] = json!("not_ready"),
                        Some((v, f)) => {
                            it["status"] = json!("ready");
                            it["version"] = json!(text(&v["version_number"]));
                            it["changelog"] = json!(text(&v["changelog"]).chars().take(4000).collect::<String>());
                            it["file"] = json!({"url": f["url"], "filename": f["filename"], "sha1": f["hashes"]["sha1"], "sha512": f["hashes"]["sha512"], "size": f["size"]});
                            needs.extend(fd.deps.iter().map(|p| json!({"source": "modrinth", "id": p, "name": p, "kind": "mod"})));
                        }
                    }
                }
            }
            order[i] = it;
            for n in needs {
                add(&mut order, &n, Some(&name));
            }
            i += 1;
        }
    }
    // names and links for dependencies known only by their id
    let ids: Vec<String> = order.iter().filter(|i| i["source"] == "modrinth" && i["url"] == "").map(|i| text(&i["id"])).collect();
    if !ids.is_empty() {
        let got = projects(&ids)?;
        for it in &mut order {
            if let Some(p) = got.get(&text(&it["id"])).filter(|_| it["source"] == "modrinth") {
                let f = fav(p);
                for k in ["name", "url", "icon"] {
                    it[k] = f[k].clone();
                }
            }
        }
    }
    for it in &mut order {
        if it["status"] == "not_ready" && it["kind"] == "mod" {
            if let Some(p) = find_port(ports, &text(&it["key"]), gv, loader) {
                let jar = PathBuf::from(text(&p["jar"]));
                it["status"] = json!("ready");
                it["ported"] = json!(true);
                it["version"] = json!("your port");
                it["file"] = json!({"local": jar, "filename": jar.file_name().unwrap_or_default().to_string_lossy(), "sha1": null});
                note(it, format!("{} for you. Personal use only", if p["engine"] == "builtin" { "ported by ModHub" } else { "built by Claude" }));
            }
        }
    }
    let gaps: Vec<(String, Vec<Value>)> = order.iter().filter(|i| i["status"] != "ready").map(|i| (text(&i["name"]), list(&i["dep_of"]).to_vec())).collect();
    for (name, parents) in gaps {
        for p in parents {
            if let Some(it) = order.iter_mut().rfind(|i| i["name"] == p) {
                note(it, format!("needs {name}, which isn't available for {gv}"));
            }
        }
    }
    for it in &mut order {
        it.as_object_mut().unwrap().shift_remove("fav");
    }
    Ok(order)
}

pub fn check_job(job: &Job, gv: &str, loader: &str) -> Res<Value> {
    let (favs, ports) = { let c = cfg(); (c.favorites().clone(), c.0["ports"].clone()) };
    if favs.is_empty() {
        return err("Your modpack is empty. Add some mods on My mods first.");
    }
    remember(true);
    let items = resolve(job, &favs, gv, loader, &ports)?;
    let ready = items.iter().filter(|i| i["status"] == "ready").count();
    job.log(format!("Done: {ready} of {} available for {gv}.", items.len()));
    Ok(json!({ "items": items }))
}

// ---- putting it in place ----

fn map_at(p: &Path) -> Map<String, Value> {
    read_json(p).and_then(|v| v.as_object().cloned()).unwrap_or_default()
}

enum Did {
    Had,
    Put,
    Failed(String),
}

/// Several Lunar versions share .minecraft's shaders and resource packs, so there each install keeps its own record.
fn shared(mods: &Path) -> Option<String> {
    let v = mods.parent().filter(|p| p.file_name().is_some_and(|n| n.eq_ignore_ascii_case("mods")))?;
    let name = |p: &Path| p.file_name().unwrap_or_default().to_string_lossy().into_owned();
    Some(format!("{}-{}", name(v.parent().unwrap_or(v)), name(mods)))
}
/// Where ModHub writes down which files in `dir` are its own, and their versions.
pub fn book(dir: &Path, mods: &Path) -> (PathBuf, PathBuf) {
    match shared(mods).filter(|_| dir != mods) {
        Some(n) => (dir.join(format!(".modhub-for-{n}.json")), dir.join(format!(".modhub-versions-for-{n}.json"))),
        None => (dir.join(MANIFEST), dir.join(VERSIONS)),
    }
}
/// Files in here that another install still uses.
pub fn others(dir: &Path, mine: &Path) -> HashSet<String> {
    fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| {
        let n = p.file_name().unwrap_or_default().to_string_lossy().into_owned();
        p != mine && (n == MANIFEST || (n.starts_with(".modhub-for-") && n.ends_with(".json")))
    }).flat_map(|p| map_at(&p).values().map(text).collect::<Vec<_>>()).collect()
}

/// Put these items into a folder and tidy up the versions they replace. Returns the folder's record of what's whose.
fn place(job: &Job, folder: &Path, mods: &Path, items: &mut [Value], which: &[usize], managed: bool, yours: bool, from: f64, to: f64) -> Res<(Map<String, Value>, Vec<usize>)> {
    fs::create_dir_all(folder)?;
    safe::sweep(folder);
    let (mpath, vpath) = book(folder, mods);
    let (mut manifest, mut versions) = if managed { (map_at(&mpath), map_at(&vpath)) } else { Default::default() };
    let theirs = others(folder, &mpath);
    let done = AtomicUsize::new(0);
    let all: &[Value] = items;
    let known: HashSet<String> = manifest.values().map(text).chain(theirs.iter().cloned()).chain(safe::leftovers(folder)).collect();
    // a file with the same name that ModHub didn't put there is yours: keep it, under another name
    let aside = |target: &Path| -> std::io::Result<()> {
        let n = target.file_name().unwrap_or_default().to_string_lossy().into_owned();
        if !managed || !target.exists() || known.contains(&n) {
            return Ok(());
        }
        let to = (1..).map(|i| folder.join(if i == 1 { format!("{n}.before-modhub") } else { format!("{n}.before-modhub-{i}") })).find(|p| !p.exists()).unwrap();
        fs::rename(target, &to)?;
        job.log(format!("    kept your own {n} as {}", to.file_name().unwrap().to_string_lossy()));
        Ok(())
    };
    let did = pmap(which, AT_ONCE, |&i| {
        let it = &all[i];
        let (f, name, ver) = (&it["file"], text(&it["name"]), text(&it["version"]));
        let target = folder.join(text(&f["filename"]));
        let r = if let Some(src) = f["local"].as_str() {
            let label = if it["ported"] == true { "your port" } else { "your file" };
            if target.exists() && sha1_of(&target) == sha1_of(Path::new(src)) {
                job.log(format!("  = {name} ({label}, already there)"));
                Did::Had
            } else {
                match aside(&target).and_then(|_| copy_whole(Path::new(src), &target)) {
                    Ok(_) => { job.log(format!("  + {name} ({label})")); Did::Put }
                    Err(e) => Did::Failed(format!("copying it failed: {e}")),
                }
            }
        } else if target.exists() && match f["sha1"].as_str() {
            Some(s) => sha1_of(&target).is_some_and(|h| h.eq_ignore_ascii_case(s)),
            None => fs::metadata(&target).is_ok_and(|m| m.len() > 0),
        } {
            job.log(format!("  = {name} (already there)"));
            Did::Had
        } else {
            match aside(&target).map_err(UserError::from).and_then(|_| download(f["url"].as_str().unwrap_or(""), &target, f["sha1"].as_str())) {
                Ok(()) => {
                    job.log(if ver.to_lowercase().starts_with(&name.to_lowercase()) { format!("  + {ver}") } else { format!("  + {name} {ver}") });
                    Did::Put
                }
                Err(e) => Did::Failed(format!("download failed: {e}")),
            }
        };
        if let Did::Failed(e) = &r {
            job.log(format!("    ! {name}: {e}"));
        }
        job.progress(from + (to - from) * (done.fetch_add(1, Ordering::Relaxed) + 1) as f64 / which.len().max(1) as f64);
        r
    });
    let mut placed = vec![];
    for (&i, did) in which.iter().zip(did) {
        let it = &mut items[i];
        let (key, file, ver) = (text(&it["key"]), text(&it["file"]["filename"]), text(&it["version"]));
        let old = manifest.get(&key).map(text).filter(|s| !s.is_empty());
        let prev = versions.get(&key).map(text).filter(|s| !s.is_empty());
        let local = it["file"]["local"].is_string();
        match did {
            Did::Failed(e) => {
                it["status"] = json!("failed");
                note(it, e);
                continue;
            }
            Did::Put => {
                job.changed(&text(&it["name"]));
                if !local && (old.as_ref().is_some_and(|o| *o != file) || prev.as_ref().is_some_and(|p| *p != ver)) {
                    let was = prev.unwrap_or_else(|| re!(r"\.(jar|zip)$").replace(old.as_deref().unwrap_or(""), "").into_owned());
                    job.updated(json!({"key": key, "name": it["name"], "icon": it["icon"], "url": it["url"], "kind": it["kind"], "from": was, "to": ver,
                                       "changelog": it["changelog"].as_str().unwrap_or("")}));
                }
            }
            // a folder of yours, and you already had this file: it stays yours
            Did::Had if yours && managed && !known.contains(&file) => {
                if folder != mods {
                    placed.push(i);
                    continue;
                }
                let mut y = map_at(&mods.join(YOURS));
                y.insert(key.clone(), json!(file));
                let _ = write_json(&mods.join(YOURS), &Value::Object(y));
            }
            Did::Had => {}
        }
        if let Some(o) = old.filter(|o| *o != file && !o.contains(['/', '\\']) && o != ".." && folder.join(o).exists()) {
            // only ModHub's own older copy, and only if nothing else in this install uses that name
            if !theirs.contains(&o) && !manifest.iter().any(|(k, v)| *k != key && *v == o.as_str()) {
                if safe::remove(folder, &o) {
                    job.log(format!("    removed older copy {o}"));
                } else {
                    job.log(format!("    ! {o} is still in use, so it couldn't be removed yet"));
                }
            }
        }
        manifest.insert(key.clone(), json!(file));
        if !ver.is_empty() && !local {
            versions.insert(key, json!(ver));
        }
        placed.push(i);
    }
    if managed {
        let _ = write_json(&vpath, &Value::Object(versions));
    }
    Ok((manifest, placed))
}

/// Mods you took out of the loadout since last time leave the instance too. Files you put there yourself are never touched.
fn take_out(job: &Job, mods: &Path, before: &[Value], items: &[Value]) {
    let gone: Vec<String> = before.iter().filter(|k| !items.iter().any(|i| i["key"] == **k)).map(text).collect();
    if gone.is_empty() {
        return;
    }
    for dir in [mods.to_path_buf(), side(mods, "resourcepacks"), side(mods, "shaderpacks")] {
        let (mpath, vpath) = book(&dir, mods);
        let (mut m, mut v) = (map_at(&mpath), map_at(&vpath));
        let theirs = others(&dir, &mpath);
        let yours = map_at(&dir.join(YOURS));
        let mut hit = false;
        for k in &gone {
            let Some(f) = m.shift_remove(k).map(|f| text(&f)) else { continue };
            v.shift_remove(k);
            hit = true;
            if yours.get(k.as_str()).is_some_and(|y| *y == f.as_str()) {
                job.log(format!("    left {f} where it was: you had it before ModHub"));
                continue;
            }
            if safe_filename(&f).is_ok_and(|s| s == f) && !theirs.contains(&f) && !m.values().any(|x| *x == f.as_str()) && dir.join(&f).exists() && safe::remove(&dir, &f) {
                job.log(format!("  - {f} (not in the modpack any more)"));
                job.changed(re!(r"\.(jar|zip)$").replace(&f, "").as_ref());
            }
        }
        if hit {
            let _ = write_json(&mpath, &Value::Object(m));
            let _ = write_json(&vpath, &Value::Object(v));
        }
    }
}

/// Where resource packs and shaders go. Lunar keeps a mods folder for each version, and reads these from .minecraft.
pub fn side(mods: &Path, dir: &str) -> PathBuf {
    if shared(mods).is_some() {
        return launcher_path(&cfg().0, "official").join(dir);
    }
    mods.with_file_name(dir)
}

fn of_kind(items: &[Value], kind: &str) -> Vec<usize> {
    (0..items.len()).filter(|&i| items[i]["status"] == "ready" && items[i]["kind"] == kind).collect()
}

fn install_mods(job: &Job, mods: &Path, items: &mut [Value], managed: bool, yours: bool) -> Res<()> {
    let which = of_kind(items, "mod");
    let (mut manifest, mut placed) = place(job, mods, mods, items, &which, managed, yours, 0.5, 0.8)?;
    // the same mod twice (from Modrinth and as your own file): keep one, preferring what you picked yourself
    placed.sort_by_key(|&i| (items[i]["favorite"] != true, items[i]["source"] != "modrinth"));
    let mut seen: HashMap<String, usize> = HashMap::new();
    for i in placed {
        let path = mods.join(text(&items[i]["file"]["filename"]));
        let ids = read_mod_ids(&path);
        match ids.iter().find_map(|id| seen.get(id).copied()) {
            Some(k) if items[k]["file"]["filename"] != items[i]["file"]["filename"] && path.exists() => {
                let kept = text(&items[k]["name"]);
                safe::remove(mods, &text(&items[i]["file"]["filename"]));
                items[i]["status"] = json!("duplicate");
                note(&mut items[i], format!("same mod as {kept}, kept that one"));
                manifest.shift_remove(&text(&items[i]["key"]));
                job.log(format!("    skipped {} - same mod as {kept}", text(&items[i]["name"])));
            }
            _ => {
                for id in ids {
                    seen.insert(id, i);
                }
            }
        }
    }
    if managed {
        write_json(&mods.join(MANIFEST), &Value::Object(manifest))?;
    }
    for (kind, dir, one, many) in [("resourcepack", "resourcepacks", "resource pack", "resource packs"), ("shader", "shaderpacks", "shader", "shaders")] {
        let which = of_kind(items, kind);
        if which.is_empty() {
            continue;
        }
        job.log(format!("Adding {} {}...", which.len(), if which.len() == 1 { one } else { many }));
        let folder = side(mods, dir);
        let (m, _) = place(job, &folder, mods, items, &which, managed, yours, 0.8, 0.92)?;
        if managed {
            write_json(&book(&folder, mods).0, &Value::Object(m))?;
        }
    }
    Ok(())
}

// ---- loaders ----

pub fn loader_version(loader: &str, gv: &str) -> Res<String> {
    let no = || UserError(format!("{} doesn't support Minecraft {gv} yet.", loader_name(loader)));
    let pick = |all: Vec<String>, stable: Vec<String>| stable.into_iter().next().or(all.into_iter().next()).ok_or_else(no);
    match loader {
        "fabric" | "quilt" => {
            let base = if loader == "fabric" { "https://meta.fabricmc.net/v2" } else { "https://meta.quiltmc.org/v3" };
            let l = get(&format!("{base}/versions/loader/{}", enc(gv)))?;
            let ver = |x: &Value| text(&x["loader"]["version"]);
            let ok = |x: &&Value| if loader == "fabric" { x["loader"]["stable"] == true } else { !ver(x).contains("beta") && !ver(x).contains("pre") };
            pick(list(&l).iter().map(ver).collect(), list(&l).iter().filter(ok).map(ver).collect())
        }
        "forge" => {
            let p = &get("https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json")?["promos"];
            p[format!("{gv}-recommended")].as_str().or(p[format!("{gv}-latest")].as_str()).map(String::from).ok_or_else(no)
        }
        "neoforge" => {
            let r = get("https://maven.neoforged.net/api/maven/versions/releases/net/neoforged/neoforge")?;
            let parts: Vec<&str> = gv.split('.').collect();
            let mut pre = vec![format!("{gv}.")];
            if parts[0] == "1" && parts.len() >= 2 {
                pre.push(format!("{}.{}.", parts[1], parts.get(2).unwrap_or(&"0")));
            }
            let mut m: Vec<String> = list(&r["versions"]).iter().map(text).filter(|v| pre.iter().any(|p| v.starts_with(p))).collect();
            m.reverse(); // the newest is last
            let stable = m.iter().filter(|v| !v.contains("beta") && !v.contains("alpha")).cloned().collect();
            pick(m, stable)
        }
        _ => err(format!("Unknown loader {loader}")),
    }
}

// ---- launchers ----

pub use crate::launchers::{by_id, Launcher, Way, LAUNCHERS};

struct Ctx<'a> {
    job: &'a Job,
    cfg: Value,
    gv: String,
    loader: String,
    name: String,
    title: String,
    folder: String,
    open: PathBuf,
    message: String,
    stage: Option<tempfile::TempDir>,
    lv: String,
    /// The Minecraft version that's there now, if this is an update.
    was: String,
}

fn official(c: &mut Ctx) -> Res<PathBuf> {
    let mc = launcher_path(&c.cfg, "official");
    if !mc.is_dir() {
        return err(format!("Couldn't find the Minecraft Launcher folder at {}. Set it in Settings.", mc.display()));
    }
    let profiles: Vec<PathBuf> = ["launcher_profiles.json", "launcher_profiles_microsoft_store.json"].iter().map(|f| mc.join(f)).filter(|p| p.exists()).collect();
    if profiles.is_empty() {
        return err("Found the Minecraft folder but no launcher_profiles.json. Open the Minecraft Launcher once, then try again.");
    }
    let (gv, loader, versions) = (c.gv.as_str(), c.loader.as_str(), mc.join("versions"));
    let vid = if matches!(loader, "fabric" | "quilt") {
        let lv = loader_version(loader, gv)?;
        let meta = if loader == "fabric" { "https://meta.fabricmc.net/v2" } else { "https://meta.quiltmc.org/v3" };
        let prof = get(&format!("{meta}/versions/loader/{}/{}/profile/json", enc(gv), enc(&lv)))?;
        let Some(id) = prof["id"].as_str() else { return err(format!("Couldn't get the {loader} profile for {gv}.")) };
        let id = safe_filename(id)?;
        let dir = versions.join(&id);
        write_json(&dir.join(format!("{id}.json")), &prof)?;
        let jar = dir.join(format!("{id}.jar"));
        if !jar.exists() {
            fs::write(jar, b"")?;
        }
        c.job.log(format!("Installed {loader} loader {lv} for {gv}"));
        id
    } else {
        let dirs: Vec<PathBuf> = fs::read_dir(&versions).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect();
        let nm = |p: &PathBuf| p.file_name().unwrap().to_string_lossy().into_owned();
        let mut cands: Vec<&PathBuf> = dirs.iter().filter(|d| {
            let n = nm(d);
            let l = n.to_lowercase();
            l.contains(loader) && n.contains(gv) && (loader != "forge" || !l.contains("neoforge"))
        }).collect();
        if loader == "neoforge" && cands.is_empty() {
            if let Ok(lv) = loader_version("neoforge", gv) {
                cands = dirs.iter().filter(|d| nm(d).to_lowercase() == format!("neoforge-{lv}")).collect();
            }
        }
        match cands.into_iter().max_by_key(|d| fs::metadata(d).and_then(|m| m.modified()).ok()) {
            Some(d) => nm(d),
            None => {
                let page = if loader == "forge" { "https://files.minecraftforge.net/" } else { "https://neoforged.net/" };
                return err(format!("{} for {gv} isn't installed in the Minecraft Launcher yet. Download its installer from {page}, run it once (Install client), then click Install again.", loader_name(loader)));
            }
        }
    };
    let game = mc.join("modhub-instances").join(safe_name(&c.name));
    fs::create_dir_all(&game)?;
    guard_worlds(c.job, &game, &c.was, &c.gv)?;
    for p in profiles {
        // a profiles file that can't be read is left alone rather than replaced with an empty one
        let Some(mut data) = read_json(&p).filter(Value::is_object) else {
            return err("The Minecraft Launcher's list of profiles couldn't be read. Open the launcher once, then try again.");
        };
        fs::copy(&p, p.with_extension("json.modhub-backup"))?;
        if !data["profiles"].is_object() {
            data["profiles"] = json!({});
        }
        let profs = data["profiles"].as_object_mut().unwrap();
        let dir = game.to_string_lossy();
        let id = profs.iter().find(|(_, v)| v["gameDir"] == *dir).map(|x| x.0.clone()).unwrap_or_else(crate::new_id);
        let e = profs.entry(id).or_insert(json!({}));
        let now = now_iso();
        for (k, v) in [("name", c.title.as_str()), ("type", "custom"), ("lastVersionId", &vid), ("gameDir", &dir), ("icon", "Bookshelf"), ("lastUsed", &now)] {
            e[k] = json!(v);
        }
        if e["created"].is_null() {
            e["created"] = json!(now);
        }
        write_json(&p, &data)?;
    }
    c.message = format!("Added the profile \"{}\" to the Minecraft Launcher. If the launcher was open, restart it to see it.", c.title);
    c.open = game.clone();
    Ok(game.join("mods"))
}

fn mmc_instances(cfg: &Value, id: &str) -> Res<PathBuf> {
    let base = launcher_path(cfg, id);
    if !base.is_dir() {
        let n = by_id(id).map(|l| l.name).unwrap_or(id);
        return err(format!("Couldn't find {n} at {}. Set its folder in Settings, under Launcher folders.", base.display()));
    }
    Ok(crate::launchers::mmc_root(&base, id))
}

/// Marks a Prism or MultiMC instance ModHub made, so it never takes over one of yours.
const PRISM_MARK: &str = "modhub-instance.json";
/// The name to use there: another one if you already have an instance called that.
fn mmc_name(cfg: &Value, id: &str, name: &str) -> String {
    let Ok(root) = mmc_instances(cfg, id) else { return name.into() };
    let free = |n: &str| {
        let d = root.join(safe_name(n));
        !d.exists() || d.join(PRISM_MARK).exists() || list(&cfg["installs"]).iter().any(|r| r["id"] == format!("{id}:{}", n.to_lowercase()).as_str())
    };
    std::iter::once(name.to_string()).chain((2..).map(|i| format!("{name} ({i})"))).find(|n| free(n)).unwrap()
}
/// Opening a world in another Minecraft can change it for good, so it's backed up before the version moves.
fn guard_worlds(job: &Job, game: &Path, old: &str, new: &str) -> Res<()> {
    if old.is_empty() || old == new || !game.join("saves").is_dir() {
        return Ok(());
    }
    job.log(format!("This one moves from Minecraft {old} to {new}."));
    if !crate::app::backup_worlds(job, game) {
        return err("ModHub couldn't back up your worlds, so it didn't change the Minecraft version. Check that there's enough space, then try again.");
    }
    Ok(())
}

fn mmc(c: &mut Ctx, id: &str) -> Res<PathBuf> {
    let root = mmc_instances(&c.cfg, id)?;
    let app = if id == "prism" { "Prism" } else { "MultiMC" };
    let (gv, loader) = (c.gv.as_str(), c.loader.as_str());
    let uid = match loader { "fabric" => "net.fabricmc.fabric-loader", "quilt" => "org.quiltmc.quilt-loader", "forge" => "net.minecraftforge", _ => "net.neoforged" };
    let idx = get(&format!("https://meta.{}/v1/{uid}/index.json", if id == "prism" { "prismlauncher.org" } else { "multimc.org" }))?;
    let fits: Vec<&Value> = list(&idx["versions"]).iter().filter(|v| {
        let mut mc = list(&v["requires"]).iter().filter(|r| r["uid"] == "net.minecraft").peekable();
        mc.peek().is_none() || mc.any(|r| r["equals"] == gv)
    }).collect();
    let Some(v) = fits.iter().find(|v| v["recommended"] == true).or(fits.first()) else {
        return err(format!("{} doesn't support Minecraft {gv} yet (according to {app}).", loader_name(loader)));
    };
    let lv = text(&v["version"]);
    let mut comps = vec![json!({"uid": "net.minecraft", "version": gv, "important": true})];
    if matches!(loader, "fabric" | "quilt") {
        comps.push(json!({"uid": "net.fabricmc.intermediary", "version": gv, "dependencyOnly": true}));
    }
    comps.push(json!({"uid": uid, "version": lv}));
    let inst = root.join(safe_name(&c.name));
    // an instance that's already there keeps everything you've added to it; only Minecraft and the loader move
    let mut pack = read_json(&inst.join("mmc-pack.json")).filter(|p| p["components"].is_array()).unwrap_or(json!({"formatVersion": 1, "components": []}));
    let have = pack["components"].as_array_mut().unwrap();
    let old = have.iter().find(|x| x["uid"] == "net.minecraft").map(|x| text(&x["version"])).unwrap_or_default();
    guard_worlds(c.job, &inst.join(".minecraft"), &old, &c.gv)?;
    guard_worlds(c.job, &inst.join("minecraft"), &old, &c.gv)?;
    const LOADER_UIDS: [&str; 5] = ["net.fabricmc.fabric-loader", "org.quiltmc.quilt-loader", "net.minecraftforge", "net.neoforged", "net.fabricmc.intermediary"];
    have.retain(|x| !LOADER_UIDS.iter().any(|u| x["uid"] == *u) || comps.iter().any(|y| y["uid"] == x["uid"]));
    for y in comps {
        match have.iter_mut().find(|x| x["uid"] == y["uid"]) {
            Some(x) => {
                // a newer loader that you chose yourself stays
                let keep = x["uid"] == uid && old == c.gv && crate::version_tuple(&text(&x["version"])) > crate::version_tuple(&text(&y["version"]));
                if !keep && x["version"] != y["version"] {
                    x["version"] = y["version"].clone();
                    for k in ["cachedName", "cachedVersion", "cachedRequires"] {
                        x.as_object_mut().unwrap().shift_remove(k);
                    }
                }
            }
            None => have.push(y),
        }
    }
    write_json(&inst.join("mmc-pack.json"), &pack)?;
    write_json(&inst.join(PRISM_MARK), &json!({"made_with": "ModHub"}))?;
    let ini = inst.join("instance.cfg");
    if !ini.exists() {
        // MultiMC has no sections in its files, and # starts a comment there
        let t = if id == "prism" { format!("[General]\nConfigVersion=1.2\nInstanceType=OneSix\nname={}\niconKey=default\n", c.title) } else { format!("InstanceType=OneSix\nname={}\niconKey=default\n", c.title.replace('#', "\\#")) };
        fs::write(ini, t)?;
    }
    let mut game = inst.join(".minecraft");
    if !game.exists() && inst.join("minecraft").exists() {
        game = inst.join("minecraft");
    }
    c.job.log(format!("{app} instance ready ({loader} {lv})"));
    c.message = format!("Created the {app} instance \"{}\". If {app} was open and you don't see it, restart {app}.", c.title);
    c.open = inst;
    Ok(game.join("mods"))
}

fn folder(c: &mut Ctx, lunar: bool) -> Res<PathBuf> {
    if c.folder.trim().trim_matches('"').is_empty() {
        return err("Pick the mods folder to install into.");
    }
    let p = expand(&c.folder);
    if p.file_name().is_none_or(|n| !n.eq_ignore_ascii_case("mods")) && crate::compat::jars_in(&p).is_empty() && !p.join("mods").exists() {
        c.job.log(format!("Note: {} isn't called 'mods'. Installing there anyway.", p.display()));
    }
    c.message = format!("Copied your mods into {}.{}", p.display(), if lunar { " Some mods don't work together with Lunar's own, so a few may not show up in game." } else { "" });
    c.open = p.clone();
    Ok(p)
}

fn zip_pack(c: &Ctx, out: &Path, index_name: &str, index: &Value) -> Res<PathBuf> {
    fs::create_dir_all(out.parent().unwrap())?;
    let root = c.stage.as_ref().unwrap().path().join("overrides");
    let mut files = vec![];
    walk(&root, &mut files);
    files.sort();
    let tmp = out.with_extension("part");
    let mut z = zip::ZipWriter::new(fs::File::create(&tmp)?);
    let opt = zip::write::SimpleFileOptions::default().large_file(false);
    let bad = |e: zip::result::ZipError| UserError(format!("Couldn't build the pack file. ({e})"));
    z.start_file(index_name, opt).map_err(bad)?;
    z.write_all(serde_json::to_string_pretty(index).unwrap().as_bytes())?;
    for f in files.iter().filter(|f| f.file_name().is_some_and(|n| n != MANIFEST)) {
        let rel = f.strip_prefix(&root).unwrap().components().map(|p| p.as_os_str().to_string_lossy()).collect::<Vec<_>>().join("/");
        z.start_file(format!("overrides/{rel}"), opt).map_err(bad)?;
        std::io::copy(&mut fs::File::open(f)?, &mut z)?;
    }
    z.finish().map_err(bad)?;
    // the last one may still be open in the launcher: then this one gets another name
    let out = std::iter::once(out.to_path_buf()).chain((2..10).map(|i| out.with_file_name(format!("{} ({i}).{}", out.file_stem().unwrap().to_string_lossy(), out.extension().unwrap().to_string_lossy()))))
        .find(|o| fs::rename(&tmp, o).is_ok());
    out.ok_or(UserError("Couldn't save the pack file. If it's open somewhere, close it and try again.".into()))
}

pub fn walk(dir: &Path, out: &mut Vec<PathBuf>) {
    for e in fs::read_dir(dir).into_iter().flatten().flatten() {
        match e.file_type() {
            Ok(t) if t.is_dir() => walk(&e.path(), out),
            Ok(t) if t.is_file() => out.push(e.path()),
            _ => {}
        }
    }
}

fn export(c: &mut Ctx, l: &Launcher) -> Res<()> {
    let dir = data_dir().join("exports");
    let out = if l.way == Way::Mrpack {
        let key = match c.loader.as_str() { "fabric" => "fabric-loader", "quilt" => "quilt-loader", l => l };
        let mut deps = json!({ "minecraft": c.gv });
        deps[key] = json!(c.lv);
        // each launcher gets its own file, so one you haven't imported yet isn't replaced
        let whose = if l.id == "modrinth" { String::new() } else { format!(" for {}", l.name) };
        let out = dir.join(safe_name(&format!("{}{whose}", c.name)) + ".mrpack");
        zip_pack(c, &out, "modrinth.index.json", &json!({"formatVersion": 1, "game": "minecraft", "versionId": chrono::Local::now().format("%Y.%m.%d").to_string(),
            "name": c.title, "summary": "Made with ModHub", "files": [], "dependencies": deps}))?
    } else {
        let out = dir.join(format!("{}-curseforge.zip", safe_name(&c.name)));
        zip_pack(c, &out, "manifest.json", &json!({"minecraft": {"version": c.gv, "modLoaders": [{"id": format!("{}-{}", c.loader, c.lv), "primary": true}]},
            "manifestType": "minecraftModpack", "manifestVersion": 1, "name": c.title, "version": "1.0", "author": "ModHub", "files": [], "overrides": "overrides"}))?
    };
    let n = out.file_name().unwrap().to_string_lossy().into_owned();
    // only the Modrinth App opens these files itself; for the others, show the file so it can be dragged in
    c.message = if l.id == "modrinth" && (std::env::var_os("MODHUB_NO_OPEN").is_some() || open_path(&out)) {
        format!("Built {n} and sent it to the Modrinth App. Confirm the import there. If nothing opened: Modrinth App > + (Create instance) > From file, then pick it.")
    } else {
        format!("Built {n}. {}", l.how)
    };
    if !matches!(l.id, "modrinth" | "curseforge") {
        c.message += " You only do this once: later changes go straight in.";
    }
    c.open = out;
    Ok(())
}

/// Copy settings into a new instance, never over ones already there.
fn copy_settings(job: &Job, src: &Path, dst: &Path) -> Res<Vec<String>> {
    if !src.is_dir() {
        return err("The place to copy settings from isn't there any more.");
    }
    fs::create_dir_all(dst)?;
    if src.canonicalize().ok() == dst.canonicalize().ok() {
        return Ok(vec![]);
    }
    let mut out = vec![];
    for (f, label) in [("options.txt", "video settings and keybinds"), ("optionsof.txt", "OptiFine settings"), ("optionsshaders.txt", "shader settings"), ("servers.dat", "server list")] {
        if src.join(f).is_file() && !dst.join(f).exists() && fs::copy(src.join(f), dst.join(f)).is_ok() {
            out.push(label.to_string());
        }
    }
    let (mut files, mut n) = (vec![], 0);
    walk(&src.join("config"), &mut files);
    for f in files {
        let to = dst.join(f.strip_prefix(src).unwrap());
        if to.exists() || fs::metadata(&f).is_ok_and(|m| m.len() > 20_000_000) {
            continue;
        }
        fs::create_dir_all(to.parent().unwrap())?;
        n += fs::copy(&f, &to).is_ok() as usize;
    }
    if n > 0 {
        out.push(format!("{n} mod setting {}", if n == 1 { "file" } else { "files" }));
    }
    if !out.is_empty() {
        job.log(format!("Brought along: {}", out.join(", ")));
    }
    Ok(out)
}

/// A fingerprint of a mods folder, the same one the public version uses, so the two agree on whether it changed.
pub fn folder_sig(folder: &Path) -> String {
    use sha1::{Digest, Sha1};
    let mut v: Vec<(String, u64, u64)> = fs::read_dir(folder).into_iter().flatten().flatten().filter(|e| e.path().extension().is_some_and(|x| x.eq_ignore_ascii_case("jar"))).filter_map(|e| {
        let m = e.metadata().ok()?;
        Some((e.file_name().to_string_lossy().into_owned(), m.len(), m.modified().ok()?.duration_since(std::time::UNIX_EPOCH).ok()?.as_secs()))
    }).collect();
    v.sort();
    let mut t = String::new();
    for (n, size, at) in v {
        let name: String = json!(n).to_string().chars().flat_map(|c| if c.is_ascii() { vec![c.to_string()] } else { let mut b = [0u16; 2]; c.encode_utf16(&mut b).iter().map(|u| format!("\\u{u:04x}")).collect() }).collect();
        t += &format!("{}[{name}, {size}, {at}]", if t.is_empty() { "" } else { ", " });
    }
    crate::net::hex(&Sha1::digest(format!("[{t}]")))
}

pub fn install(job: &Job, req: &Value, remember: bool) -> Res<Value> {
    let mut begun = None;
    let r = put_in(job, req, remember, &mut begun);
    if let (Err(e), Some(id)) = (&r, &begun) {
        safe::failed(id, &e.0); // some files may have changed already: offer to finish it
    }
    r
}
fn put_in(job: &Job, req: &Value, remember: bool, begun: &mut Option<String>) -> Res<Value> {
    let s = |k: &str| text(&req[k]).trim().to_string();
    let (gv, loader, launcher) = (s("version"), s("loader"), s("launcher"));
    if gv.is_empty() {
        return err("Pick a Minecraft version.");
    }
    if !LOADERS.contains(&loader.as_str()) {
        return err("Pick a mod loader.");
    }
    let Some(l) = by_id(&launcher) else { return err("Pick a launcher.") };
    if l.id == "lunar" && loader != "fabric" && !(loader == "forge" && matches!(gv.as_str(), "1.8.9" | "1.12.2")) {
        return err("Lunar Client runs Fabric mods, and Forge mods for Minecraft 1.8.9 and 1.12.2. Change the loader to Fabric.");
    }
    let (lid, lname) = {
        let mut c = cfg();
        if remember {
            if crate::api::newest_release().as_deref() == Some(&gv) {
                c.0["seen_newest"] = json!(gv);
            }
            c.0["loader"] = json!(loader);
            let mut folders = c.0["last"]["folders"].as_object().cloned().unwrap_or_default();
            if !s("folder").is_empty() {
                folders.insert(launcher.clone(), json!(s("folder")));
            }
            c.0["last"] = json!({"version": gv, "loader": loader, "launcher": launcher, "settings_from": s("settings_from"), "folders": folders});
            c.save()?;
        }
        let lid = if s("loadout").is_empty() { c.active() } else { s("loadout") };
        if !c.loadouts().contains_key(&lid) {
            return err("The modpack this was made from was deleted, so ModHub left it as it is. To change its mods, install another modpack.");
        }
        let n = text(&c.loadouts()[&lid]["name"]);
        (lid, n)
    };
    let name = Some(s("name")).filter(|n| !n.is_empty()).unwrap_or_else(|| if lname == "My mods" { format!("ModHub {gv}") } else { format!("{lname} {gv}") });
    let wanted = name;
    let name = if l.way == Way::Instance { mmc_name(&cfg().0.clone(), l.id, &wanted) } else { wanted.clone() };
    let title = Some(s("title").chars().take(40).collect::<String>()).filter(|t| !t.is_empty() && name == wanted).unwrap_or(name.clone());
    // one change at a time in each place; what you've picked is read after the last one is done
    let iid = install_id(l, &s("folder"), &name);
    let _held = safe::hold(job, &iid);
    let (snap, favs) = {
        let c = cfg();
        (c.0.clone(), c.loadouts().get(&lid).map(|l| list(&l["favorites"]).to_vec()).unwrap_or_default())
    };
    if favs.is_empty() {
        return err(format!("The modpack \"{lname}\" is empty. Add some mods on My mods first."));
    }
    let before = list(&snap["installs"]).iter().find(|r| r["id"] == iid.as_str()).cloned().unwrap_or(Value::Null);
    let there = if l.folder() { expand(&s("folder")) } else { PathBuf::from(text(&before["path"])) };
    if !crate::compat::jars_in(&there).is_empty() && crate::crash::running_in(there.parent().unwrap_or(&there)) {
        return err("Minecraft is open, and it keeps its mods in use. Close it, then try again.");
    }
    let mut c = Ctx { job, cfg: snap, gv: gv.clone(), loader: loader.clone(), name, title, folder: s("folder"), open: PathBuf::new(), message: String::new(), stage: None, lv: String::new(), was: text(&before["version"]) };
    job.log(format!("Installing {lname} for Minecraft {gv} ({loader}) -> {}", l.name));
    let u0 = job.updates().len();
    let ports = c.cfg["ports"].clone();
    let mut items = resolve(job, &favs, &gv, &loader, &ports)?;
    crate::modrinth::remember(false);
    let skip: HashSet<String> = list(&req["skip"]).iter().map(text).chain(still_off(&before).iter().map(text)).collect();
    for it in items.iter_mut().filter(|i| skip.contains(&text(&i["key"]))) {
        it["status"] = json!("off");
        note(it, "turned off for this instance".into());
    }
    let ready = items.iter().filter(|i| i["status"] == "ready").count();
    if ready == 0 {
        return err(format!("Nothing in \"{lname}\" has been updated to {gv} for {loader} yet. Nothing was installed."));
    }
    job.progress(0.48);
    let home = if l.export() { imported(&c.cfg, l, &iid, &gv, &loader) } else { None };
    if home.as_ref().is_some_and(|p| !set_up(l, p)) {
        return err(format!("{} hasn't finished setting up \"{}\" yet. Start it there once, close Minecraft, then press Update again.", l.name, c.title));
    }
    let export_now = l.export() && home.is_none();
    let mods = match () {
        _ if home.is_some() => {
            let p = home.unwrap();
            c.message = format!("Updated {} in {}. There's nothing to import again.", c.title, l.the());
            c.open = p.clone();
            p.join("mods")
        }
        _ if l.way == Way::Official => official(&mut c)?,
        _ if l.way == Way::Instance => mmc(&mut c, l.id)?,
        _ if l.way == Way::Folder => folder(&mut c, l.id == "lunar")?,
        _ => {
            c.lv = loader_version(&loader, &gv)?;
            let t = tempfile::Builder::new().prefix("modhub-").tempdir()?;
            let p = t.path().join("overrides").join("mods");
            c.stage = Some(t);
            p
        }
    };
    if c.name != wanted {
        c.message += &format!(" You already had an instance called \"{wanted}\", so ModHub left that one alone.");
    }
    if !export_now {
        if !matches!(l.way, Way::Instance | Way::Official) && before["path"] == json!(mods) {
            guard_worlds(job, mods.parent().unwrap_or(&mods), &text(&before["version"]), &gv)?;
        }
        let mut again = req.clone();
        for (k, v) in [("loadout", &lid), ("name", &c.name), ("title", &c.title)] {
            again[k] = json!(v);
        }
        fs::create_dir_all(&mods)?;
        safe::begin(&iid, &c.title, &again, &mods);
        *begun = Some(iid.clone());
    }
    let mut brought = vec![];
    if !s("settings_from").is_empty() && launcher != "lunar" {
        match copy_settings(job, Path::new(&s("settings_from")), mods.parent().unwrap_or(&mods)) {
            Ok(b) => brought = b,
            Err(e) => job.log(format!("Couldn't bring settings along: {e}")),
        }
    }
    if items.iter().any(|i| i["ported"] == true && i["status"] == "ready" && !mods.join(text(&i["file"]["filename"])).exists()) {
        crate::app::backup_worlds(job, mods.parent().unwrap_or(&mods));
    }
    let _all_new;
    if !export_now {
        _all_new = AllNew::before(l, &mods);
        let was = list(&c.cfg["installs"]).iter().find(|r| r["id"] == iid.as_str() && r["loadout"] == lid.as_str() && r["path"] == json!(mods));
        take_out(job, &mods, was.map(|r| list(&r["keys"])).unwrap_or(&[]), &items);
    }
    job.log(format!("Downloading {ready} items..."));
    install_mods(job, &mods, &mut items, !export_now, l.folder())?;
    job.progress(0.93);
    let problems = check_and_fix(job, &mods, &gv, &loader, !export_now);
    if export_now {
        job.progress(0.95);
        let mut files = json!({"mod": {}, "resourcepack": {}, "shader": {}});
        for it in items.iter().filter(|i| i["status"] == "ready") {
            files[text(&it["kind"])][text(&it["key"])] = it["file"]["filename"].clone();
        }
        let at = c.stage.as_ref().unwrap().path().join("overrides").join("config").join(PACK_MARK);
        write_json(&at, &json!({"made_with": "ModHub", "id": iid, "version": gv, "loader": loader, "files": files}))?;
        export(&mut c, l)?;
    }
    let added = items.iter().filter(|i| i["status"] == "ready").count();
    job.log(format!("Done! {added} installed."));
    let updates = job.updates()[u0..].to_vec();
    record(&c, l, &iid, export_now, &lid, &lname, &mods, &items, &updates)?;
    safe::finished(&iid);
    Ok(json!({"items": items, "message": c.message, "open": c.open, "changes": job.changes(), "install_id": iid, "problems": problems,
              "export": export_now, "launcher": l.id, "brought": brought, "updates": updates}))
}

fn install_id(l: &Launcher, folder: &str, name: &str) -> String {
    format!("{}:{}", l.id, if l.folder() { folder.trim() } else { name }.to_lowercase())
}

#[allow(clippy::too_many_arguments)]
fn record(c: &Ctx, l: &Launcher, iid: &str, export: bool, lid: &str, lname: &str, mods: &Path, items: &[Value], updates: &[Value]) -> Res<()> {
    let folder = c.folder.trim();
    let now = now_iso();
    let count = |k: &str| items.iter().filter(|i| i["status"] == "ready" && i["kind"] == k).count();
    let mut r = json!({"id": iid, "name": c.title, "launcher": l.id, "launcher_name": l.name, "version": c.gv, "loader": c.loader, "loadout": lid, "loadout_name": lname,
        "folder": folder, "path": if export { "".into() } else { mods.to_string_lossy() }, "open": c.open, "export": export, "updated": now,
        "counts": {"mod": count("mod"), "resourcepack": count("resourcepack"), "shader": count("shader")}});
    let mut g = cfg();
    let old = list(&g.0["installs"]).iter().find(|r| r["id"] == iid).cloned().unwrap_or(json!({}));
    r["installed"] = old.get("installed").cloned().unwrap_or(json!(now));
    if c.title != c.name {
        r["key_name"] = json!(c.name);
    }
    r["keys"] = json!(items.iter().map(|i| &i["key"]).collect::<Vec<_>>());
    // what you had picked, so ModHub can tell when your modpack has changed since
    r["picked"] = json!(list(&g.0["loadouts"][lid]["favorites"]).iter().map(|f| format!("{}:{}", text(&f["source"]), text(&f["id"]))).collect::<Vec<_>>());
    r["disabled"] = json!(still_off(&old));
    let sig = folder_sig(mods);
    if !export && !sig.is_empty() {
        r["checked_sig"] = json!(sig);
    }
    if !updates.is_empty() {
        r["last_changes"] = json!(updates.iter().take(40).map(|u| {
            let mut u = u.clone();
            u["changelog"] = json!(text(&u["changelog"]).chars().take(1500).collect::<String>());
            u
        }).collect::<Vec<_>>());
        r["changes_at"] = json!(now);
    } else if old["id"].is_string() {
        r["last_changes"] = old.get("last_changes").cloned().unwrap_or(json!([]));
        r["changes_at"] = old["changes_at"].clone();
    }
    let ins = g.0["installs"].as_array_mut().unwrap();
    ins.retain(|x| x["id"] != iid);
    ins.push(r);
    if let Some(a) = g.0.get_mut("mod_updates").and_then(|m| m.get_mut("items")).and_then(Value::as_array_mut) {
        a.retain(|u| u["instance"] != iid);
    }
    // watch what isn't out yet; stop watching what is
    for it in items.iter().filter(|i| i["favorite"] == true && i["source"] == "modrinth") {
        let wk = format!("{}|{}|{}", text(&it["key"]), c.gv, c.loader);
        let watch = g.0["watch"].as_object_mut().unwrap();
        if it["status"] == "not_ready" {
            let w = watch.entry(wk).or_insert(json!({}));
            for k in ["key", "id", "kind", "name", "icon", "url"] {
                w[k] = it[k].clone();
            }
            w["version"] = json!(c.gv);
            w["loader"] = json!(c.loader);
            if w["since"].is_null() {
                w["since"] = json!(now);
            }
        } else {
            watch.shift_remove(&wk);
            g.0["caught_up"].as_array_mut().unwrap().retain(|x| !(x["key"] == it["key"] && x["version"] == c.gv.as_str()));
        }
    }
    g.save()
}

/// A pack file ModHub built for an app, whose folder it hasn't found yet.
pub fn is_export(r: &Value) -> bool {
    r["export"] == true || text(&r["path"]).is_empty()
}

/// Give an instance a new name in ModHub and in its launcher. Its folder stays where it is.
pub fn rename(iid: &str, name: &str) -> Res<String> {
    let name: String = name.split_whitespace().collect::<Vec<_>>().join(" ").chars().filter(|c| !c.is_control()).take(40).collect();
    if name.is_empty() {
        return err("Give it a name.");
    }
    let Ok(r) = instance(iid) else { return err("That isn't in the list any more.") };
    let c = cfg().0.clone();
    if list(&c["installs"]).iter().any(|x| x["id"] != iid && text(&x["name"]).to_lowercase() == name.to_lowercase()) {
        return err(format!("You already have one called {name}."));
    }
    let old = text(&r["name"]);
    let mut say = String::new();
    if r["launcher"] == "official" && !is_export(&r) {
        let game = Path::new(&text(&r["path"])).parent().map(|p| p.to_string_lossy().into_owned()).unwrap_or_default();
        let mut hit = false;
        for f in ["launcher_profiles.json", "launcher_profiles_microsoft_store.json"] {
            let p = launcher_path(&c, "official").join(f);
            let Some(mut d) = read_json(&p) else { continue };
            let mut here = false;
            for x in d["profiles"].as_object_mut().into_iter().flatten().filter(|x| x.1["gameDir"] == game.as_str()) {
                x.1["name"] = json!(name);
                here = true;
            }
            if here {
                fs::copy(&p, p.with_extension("json.modhub-backup"))?;
                write_json(&p, &d)?;
                hit = true;
            }
        }
        say = if hit { " If the Minecraft Launcher is open, restart it to see the new name." } else { " Couldn't find its profile in the Minecraft Launcher, so only ModHub shows the new name." }.into();
    } else if by_id(&text(&r["launcher"])).is_some_and(|l| l.way == Way::Instance) {
        let app = if r["launcher"] == "prism" { "Prism" } else { "MultiMC" };
        let p = Path::new(&text(&r["open"])).join("instance.cfg");
        if let Ok(b) = fs::read(&p) {
            let t = String::from_utf8_lossy(&b).into_owned();
            let line = format!("name={}", if app == "Prism" { name.clone() } else { name.replace('#', "\\#") });
            let t = if re!(r"(?m)^name=").is_match(&t) { re!(r"(?m)^name=.*$").replace(&t, regex::NoExpand(&line)).into_owned() } else { re!(r"(?m)^\[General\]\s*$").replace(&t, regex::NoExpand(&format!("[General]\n{line}"))).into_owned() };
            write_atomic(&p, t.as_bytes(), false)?;
            say = format!(" If {app} is open, restart it to see the new name.");
        } else {
            say = format!(" Couldn't find it in {app}, so only ModHub shows the new name.");
        }
    } else if is_export(&r) {
        say = " The next pack you build for it uses the new name.".into();
    }
    let mut c = cfg();
    for x in c.0["installs"].as_array_mut().unwrap().iter_mut().filter(|x| x["id"] == iid) {
        if text(&x["key_name"]).is_empty() {
            x["key_name"] = json!(old);
        }
        x["name"] = json!(name);
        if x["key_name"] == name.as_str() {
            x.as_object_mut().unwrap().shift_remove("key_name");
        }
    }
    for x in c.0["crashes"].as_array_mut().unwrap().iter_mut().filter(|x| x["install_id"] == iid) {
        x["instance"] = json!(name);
    }
    c.save()?;
    Ok(format!("Renamed {old} to {name}.{say}"))
}

// ---- packs you import yourself update in place after that ----

/// Goes into every pack file ModHub builds. Once the app has imported the pack, this is how ModHub knows its folder.
const PACK_MARK: &str = "modhub-pack.json";

/// The folder the app made for this pack, if you've imported it. Its own mods list comes along, so old versions can be tidied up.
fn imported(c: &Value, l: &Launcher, iid: &str, gv: &str, loader: &str) -> Option<PathBuf> {
    let mut hits: Vec<(PathBuf, Value)> = crate::launchers::games(c, l).into_iter().filter_map(|(_, p)| {
        let m = [p.join(PACK_MARK), p.join("config").join(PACK_MARK)].iter().find_map(|f| read_json(f))?;
        (m["id"] == iid && m["version"] == gv && m["loader"] == loader).then_some((p, m))
    }).collect();
    // imported more than once: the newest is the one in use
    hits.sort_by_key(|(p, _)| fs::metadata(p.join("mods")).or_else(|_| fs::metadata(p)).and_then(|m| m.modified()).ok());
    let (p, m) = hits.pop()?;
    for (dir, list) in [("mods", "mod"), ("resourcepacks", "resourcepack"), ("shaderpacks", "shader")] {
        let f = p.join(dir).join(MANIFEST);
        if !f.exists() && m["files"][list].is_object() && p.join(dir).is_dir() {
            write_json(&f, &m["files"][list]).ok()?;
        }
    }
    Some(p)
}

/// Whether the launcher has put the mods in place yet. OneClient keeps them to itself until the game's first start:
/// a mod taken out before that would come straight back.
fn set_up(l: &Launcher, game: &Path) -> bool {
    let mods = game.join("mods");
    mods.is_dir() && (l.id != "oneclient" || !crate::compat::jars_in(&mods).is_empty())
}

/// If three or more of its mods are all gone at once, OneClient takes that for a broken folder and puts them back, next to the new ones.
/// One of them left behind as switched off tells it they were changed on purpose.
const ONE_LEFT: &str = ".modhub-one-left";
struct AllNew {
    mods: PathBuf,
    had: Vec<PathBuf>,
    keep: PathBuf,
}
impl AllNew {
    fn before(l: &Launcher, mods: &Path) -> Option<AllNew> {
        let had = if l.id == "oneclient" { crate::compat::jars_in(mods) } else { vec![] };
        let keep = mods.join(".modhub-one-old");
        // the one left behind last time has done its job
        if l.id == "oneclient" {
            let note = mods.join(ONE_LEFT);
            if let Some(n) = fs::read_to_string(&note).ok().filter(|n| safe_filename(n).is_ok_and(|s| s == *n) && n.ends_with(".disabled")) {
                let _ = fs::remove_file(mods.join(n));
            }
            let _ = fs::remove_file(note);
        }
        (had.len() >= 3 && fs::copy(&had[0], &keep).is_ok()).then(|| AllNew { mods: mods.into(), had, keep })
    }
}
impl Drop for AllNew {
    fn drop(&mut self) {
        let name = format!("{}.disabled", self.had[0].file_name().unwrap_or_default().to_string_lossy());
        let off = self.mods.join(&name);
        if self.had.iter().any(|p| p.exists()) || off.exists() || fs::rename(&self.keep, off).is_err() {
            let _ = fs::remove_file(&self.keep);
        } else {
            let _ = fs::write(self.mods.join(ONE_LEFT), name);
        }
    }
}

/// Notice packs you've imported since, so they're looked after like everything else.
pub fn settle() {
    let c = cfg().0.clone();
    for r in list(&c["installs"]).iter().filter(|r| is_export(r)) {
        let Some(l) = by_id(&text(&r["launcher"])).filter(|l| l.export()) else { continue };
        let Some(p) = imported(&c, l, &text(&r["id"]), &text(&r["version"]), &text(&r["loader"])).filter(|p| set_up(l, p)) else { continue };
        let mut g = cfg();
        for x in g.0["installs"].as_array_mut().unwrap().iter_mut().filter(|x| x["id"] == r["id"] && is_export(x)) {
            x["path"] = json!(p.join("mods"));
            x["open"] = json!(p);
            x["export"] = json!(false);
        }
        let _ = g.save();
    }
}

/// The mods you turned off here. One whose file is back under its own name has been turned on again.
pub fn still_off(r: &Value) -> Vec<Value> {
    let dir = PathBuf::from(text(&r["path"]));
    let m = map_at(&dir.join(MANIFEST));
    list(&r["disabled"]).iter().filter(|k| !k.as_str().and_then(|k| m.get(k)).is_some_and(|f| dir.join(text(f)).is_file())).cloned().collect()
}

pub fn request(r: &Value) -> Value {
    json!({"version": r["version"], "loader": r["loader"], "launcher": r["launcher"], "name": r["key_name"].as_str().filter(|s| !s.is_empty()).unwrap_or(r["name"].as_str().unwrap_or("")),
           "title": r["name"], "folder": r["folder"], "loadout": r["loadout"], "skip": still_off(r)})
}

pub fn update_one(job: &Job, iid: &str) -> Res<Value> {
    let r = instance(iid)?;
    if !is_export(&r) && !Path::new(&text(&r["path"])).parent().is_some_and(Path::exists) {
        return err(format!("{}'s folder is gone. Remove it from the list, or install it again.", text(&r["name"])));
    }
    let mut res = install(job, &request(&r), false)?;
    res["instance"] = r["name"].clone();
    Ok(res)
}

pub fn instance(iid: &str) -> Res<Value> {
    list(&cfg().0["installs"]).iter().find(|r| r["id"] == iid).cloned().ok_or(UserError("ModHub doesn't know that one any more.".into()))
}

pub fn update_all(job: &Job) -> Res<Value> {
    let recs: Vec<Value> = list(&cfg().0["installs"]).iter().filter(|r| r["export"] != true).cloned().collect();
    if recs.is_empty() {
        return err("There's nothing to update yet. What you install appears here.");
    }
    let mut sum = vec![];
    for (n, r) in recs.iter().enumerate() {
        job.log(format!("--- {} ({} of {})", text(&r["name"]), n + 1, recs.len()));
        let before = job.changes().len();
        sum.push(match install(job, &request(r), false) {
            Ok(res) => json!({"name": r["name"], "changes": job.changes()[before..], "install_id": r["id"], "problems": res["problems"], "updates": res["updates"]}),
            Err(e) => json!({"name": r["name"], "error": e.0}),
        });
        job.progress((n + 1) as f64 / recs.len() as f64);
    }
    Ok(json!({ "summary": sum }))
}
