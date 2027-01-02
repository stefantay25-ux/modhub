//! Mods that aren't on Modrinth: added with a link, and kept up to date from the GitHub page they're published on.
use crate::compat::{cmp, jar_meta, Meta};
use crate::config::{cfg, data_dir, local_dir, text};
use crate::files::*;
use crate::library::{self, mc_versions_in};
use crate::modrinth::{self as mr, list};
use crate::net::{download, json_tries, MODRINTH};
use crate::{err, re, Res};
use serde_json::{json, Map, Value};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const MOST: u64 = 300_000_000;
const TRIES: usize = 5; // files looked inside before giving up on finding the right one

/// "owner/name" from a link to GitHub.
pub fn repo_in(s: &str) -> Option<String> {
    let m = re!(r"(?i)^\s*(?:https?://)?(?:www\.)?github\.com/([a-z0-9][a-z0-9-]{0,38})/([a-z0-9._-]{1,100})").captures(s)?;
    let name = m[2].trim_end_matches(".git").trim_end_matches('.');
    let not_a_person = ["features", "about", "topics", "orgs", "sponsors", "marketplace", "search", "settings", "apps", "collections"];
    (!name.is_empty() && !not_a_person.contains(&m[1].to_lowercase().as_str())).then(|| format!("{}/{name}", &m[1]))
}
fn repo_of(it: &Value) -> Option<String> {
    repo_in(&format!("github.com/{}", it["repo"].as_str()?))
}
pub fn follows(it: &Value) -> bool {
    it["source"] == "local" && it["follow"] == true && repo_of(it).is_some()
}

/// What someone put up for download on GitHub, newest first. Asked at most once every ten minutes.
fn releases(repo: &str) -> Res<Value> {
    static KNOWN: Mutex<Option<HashMap<String, (Instant, Value)>>> = Mutex::new(None);
    let k = repo.to_lowercase();
    let had = KNOWN.lock().unwrap().get_or_insert_default().get(&k).cloned();
    let keep = if cfg!(debug_assertions) && std::env::var("MODHUB_TEST_NET").is_ok() { 0 } else { 600 };
    if let Some((_, v)) = had.as_ref().filter(|h| h.0.elapsed() < Duration::from_secs(keep)) {
        return Ok(v.clone());
    }
    let ask = || json_tries("GET", &format!("https://api.github.com/repos/{repo}/releases?per_page=40"), None, 1);
    let got = ask().or_else(|e| if e.0.contains("error 4") { Err(e) } else { std::thread::sleep(Duration::from_secs(1)); ask() });
    match got {
        Ok(v) => {
            KNOWN.lock().unwrap().get_or_insert_default().insert(k, (Instant::now(), v.clone()));
            Ok(v)
        }
        Err(e) => match had {
            Some((_, v)) => Ok(v),
            None if e.0.contains("403") || e.0.contains("429") => err("GitHub is busy right now. Try again in an hour."),
            None => Err(e),
        },
    }
}

/// One at a time for each mod: two versions of it looked up at once would tidy away each other's downloads.
fn turn(id: &str) -> Arc<Mutex<()>> {
    static ALL: Mutex<Option<HashMap<String, Arc<Mutex<()>>>>> = Mutex::new(None);
    ALL.lock().unwrap().get_or_insert_default().entry(id.into()).or_default().clone()
}

fn family(v: &str) -> String {
    v.split('.').take(2).collect::<Vec<_>>().join(".")
}
fn loaders_in(s: &str) -> Vec<&'static str> {
    let s = s.to_lowercase();
    let mut out = vec![];
    for l in ["neoforge", "fabric", "quilt"] {
        if s.contains(l) {
            out.push(l);
        }
    }
    if s.replace("neoforge", "").contains("forge") {
        out.push("forge");
    }
    out
}
/// The name says a loader, and it isn't yours.
fn other_loader(s: &str, loader: &str) -> bool {
    let l = loaders_in(s);
    !l.is_empty() && !l.iter().any(|x| *x == loader || (loader == "quilt" && *x == "fabric") || (loader == "neoforge" && *x == "forge"))
}

struct Cand {
    id: String,
    name: String,
    url: String,
    digest: String,
    tag: String,
    date: String,
    notes: String,
    /// 3: its name says exactly this Minecraft version. 2: a close one. 1: says nothing. 0: only says others.
    says: u8,
}

/// A file's name without its numbers, to tell "mod-legit-1.2.jar" and "mod-cheat-1.3.jar" apart.
fn kind_of_file(n: &str) -> String {
    re!(r"[^a-z]+").replace_all(&n.to_lowercase(), " ").trim().to_string()
}
/// The sort of file you have already: the next one should be the same sort.
fn had_kinds(it: &Value) -> Vec<String> {
    list(&it["files"]).iter().chain(it["gh"].as_object().into_iter().flatten().map(|x| x.1)).map(|f| kind_of_file(&text(&f["file"]))).collect()
}

/// Files that could be it, most likely first: the newest ones that don't say they're for something else.
fn candidates(rel: &Value, gv: &str, loader: &str, ext: &str, had: &[String]) -> Vec<Cand> {
    let fits = |s: &str| {
        let v = mc_versions_in(s);
        if v.iter().any(|x| x == gv) { 3 } else if v.iter().any(|x| family(x) == family(gv)) { 2 } else if v.is_empty() { 1 } else { 0 }
    };
    let mut out: Vec<Cand> = vec![];
    for early in [false, true] {
        for r in list(rel).iter().filter(|r| r["draft"] != true && (r["prerelease"] == true) == early) {
            let about = format!("{} {}", text(&r["tag_name"]), text(&r["name"]));
            let mut here: Vec<Cand> = list(&r["assets"]).iter().filter_map(|a| {
                let (name, url) = (text(&a["name"]), text(&a["browser_download_url"]));
                let low = name.to_lowercase();
                if !low.ends_with(ext) || re!(r"(^|[-_.])(sources?|src|dev|javadocs?|slim|all-dev)\.jar$").is_match(&low) || a["size"].as_u64().unwrap_or(0) > MOST || !url.starts_with("https://github.com/") {
                    return None;
                }
                if ext == ".jar" && !loader.is_empty() && other_loader(if loaders_in(&name).is_empty() { &about } else { &name }, loader) {
                    return None;
                }
                let says = match (fits(&name), fits(&about)) { (1, a) => a.max(1), (0, 3) => 3, (n, _) => n };
                Some(Cand { id: text(&a["id"]), name, url, digest: text(&a["digest"]), tag: text(&r["tag_name"]), date: text(&r["published_at"]).chars().take(10).collect(),
                            notes: text(&r["body"]).chars().take(4000).collect(), says })
            }).collect();
            // several that fit: the sort you have first
            here.sort_by_key(|c| (std::cmp::Reverse(c.says), !had.contains(&kind_of_file(&c.name)), c.name.to_lowercase().contains("debug"), re!(r"(?i)[-_.]api[-_.]").is_match(&c.name), c.name.len()));
            out.extend(here);
        }
    }
    // a page with normal and cheat files: never the cheat one unless you chose it, because it can get you banned
    let cheat = |c: &Cand| re!(r"(?i)cheat|hack").is_match(&c.name) && !had.contains(&kind_of_file(&c.name));
    if out.iter().any(|c| !cheat(c)) {
        out.retain(|c| !cheat(c));
    }
    out.sort_by_key(|c| c.says == 0); // stays newest first otherwise
    out
}

/// Files already looked inside that turned out to be something else, so they aren't downloaded over and over.
static NOT_IT: Mutex<Option<Map<String, Value>>> = Mutex::new(None);
fn not_it(key: &str, add: bool) -> bool {
    let p = data_dir().join("github-checked.json");
    let mut g = NOT_IT.lock().unwrap();
    let m = g.get_or_insert_with(|| read_json(&p).and_then(|v| v.as_object().cloned()).unwrap_or_default());
    if add {
        if m.len() > 3000 {
            m.clear();
        }
        m.insert(key.into(), json!(1));
        let _ = write_json(&p, &Value::Object(m.clone()));
    }
    m.contains_key(key)
}

/// Download one into its own folder next to your files, unless it's there already.
fn fetch(id: &str, c: &Cand) -> Res<PathBuf> {
    let dir = local_dir().join(id).join(format!("gh-{}", c.id));
    let to = dir.join(safe_filename(&c.name)?);
    if !to.is_file() {
        fs::create_dir_all(&dir)?;
        download(&c.url, &to, None)?;
        if let Some(want) = c.digest.strip_prefix("sha256:") {
            if crate::net::hex(&<sha2::Sha256 as sha2::Digest>::digest(fs::read(&to)?)) != want {
                let _ = fs::remove_dir_all(&dir);
                return err(format!("{} didn't download properly. Try again.", c.name));
            }
        }
    }
    Ok(to)
}

/// Does this file say it's for this Minecraft, clearly enough to trust?
fn made_for(m: &Meta, gv: &str, loader: &str, says: u8) -> bool {
    m.accepts(gv, loader) && (says == 3 || m.names_version(gv))
}

fn same_mod(it: &Value, m: &Meta) -> bool {
    let want = list(&it["mod_ids"]);
    m.main.as_ref().is_some_and(|i| want.is_empty() || want.iter().any(|w| w == i.as_str()))
}

fn slot(it: &Value, gv: &str, loader: &str) -> String {
    if it["kind"].as_str().unwrap_or("mod") == "mod" { format!("{gv}|{loader}") } else { "any".into() }
}
fn entry(c: &Cand, path: &Path, ver: &str) -> Value {
    json!({"asset": c.id, "file": path.file_name().unwrap().to_string_lossy(), "tag": c.tag, "version": ver, "date": c.date, "notes": c.notes})
}
pub fn path_of(id: &str, e: &Value) -> PathBuf {
    local_dir().join(id).join(format!("gh-{}", text(&e["asset"]))).join(text(&e["file"]))
}

/// The newest file on its GitHub page for this Minecraft version and loader.
fn newest(it: &Value, gv: &str, loader: &str) -> Res<Option<Value>> {
    let Some(repo) = repo_of(it) else { return Ok(None) };
    let (id, had) = (text(&it["id"]), &it["gh"][slot(it, gv, loader)]);
    let pack = it["kind"].as_str().unwrap_or("mod") != "mod";
    let rel = releases(&repo)?;
    if rel.is_null() {
        return err("its GitHub page is gone");
    }
    let (mut tried, mine) = (0, turn(&id));
    let _mine = mine.lock().unwrap_or_else(|e| e.into_inner());
    for c in candidates(&rel, gv, loader, if pack { ".zip" } else { ".jar" }, &had_kinds(it)) {
        if had["asset"] == c.id.as_str() && path_of(&id, had).is_file() {
            return Ok(Some(had.clone()));
        }
        let k = format!("{id}|{}|{gv}|{loader}", c.id);
        if not_it(&k, false) {
            continue;
        }
        if tried == TRIES {
            break;
        }
        tried += 1;
        let p = fetch(&id, &c)?;
        let (ok, ver) = if pack {
            (real_pack(&p).is_some(), String::new())
        } else {
            let m = jar_meta(&p);
            (same_mod(it, &m) && made_for(&m, gv, loader, c.says), m.version)
        };
        if ok {
            let e = entry(&c, &p, &ver);
            keep(&id, &slot(it, gv, loader), &e);
            return Ok(Some(e));
        }
        not_it(&k, true);
        tidy(&id);
    }
    Ok(None)
}

/// Every copy of one of your items, in every modpack.
fn each(id: &str, f: impl Fn(&mut Value)) -> Res<()> {
    let mut c = cfg();
    for lo in c.loadouts_mut().values_mut() {
        for it in lo["favorites"].as_array_mut().into_iter().flatten().filter(|f| f["source"] == "local" && f["id"] == id) {
            f(it);
        }
    }
    c.save()
}
fn keep(id: &str, slot: &str, e: &Value) {
    let _ = each(id, |it| {
        if !it["gh"].is_object() {
            it["gh"] = json!({});
        }
        it["gh"][slot] = e.clone();
    });
    tidy(id);
}
/// Downloads nothing points at any more.
fn tidy(id: &str) {
    let used: Vec<String> = cfg().loadouts().values().flat_map(|l| list(&l["favorites"])).filter(|f| f["source"] == "local" && f["id"] == id)
        .flat_map(|f| f["gh"].as_object().into_iter().flatten().map(|(_, e)| format!("gh-{}", text(&e["asset"]))).collect::<Vec<_>>()).collect();
    if used.is_empty() {
        return; // it's still being added
    }
    for d in fs::read_dir(local_dir().join(id)).into_iter().flatten().flatten() {
        let n = d.file_name().to_string_lossy().into_owned();
        if n.starts_with("gh-") && !used.contains(&n) {
            let _ = fs::remove_dir_all(d.path());
        }
    }
}

/// What to install for one of your own items: the file, what to call its version, and anything worth knowing.
pub struct Choice {
    pub path: PathBuf,
    pub version: String,
    pub notes: String,
    pub date: String,
    pub github: bool,
}

/// Your file for this Minecraft version: one you set to it, then any version, then one made for a close version that says it works.
fn yours(it: &Value, gv: &str, loader: &str) -> (Option<Choice>, Option<String>) {
    let dir = local_dir().join(text(&it["id"]));
    let fs = list(&it["files"]);
    let at = |f: &Value| dir.join(text(&f["file"]));
    let best = |want: &str| {
        let all: Vec<&Value> = fs.iter().filter(|f| f["version"] == want).collect();
        let fit = (all.len() > 1).then(|| all.iter().rfind(|f| jar_meta(&at(f)).loads(loader, gv)).copied()).flatten();
        fit.or(all.last().copied())
    };
    let mut note = None;
    let pick = best(gv).or_else(|| best("any")).or_else(|| {
        let f = fs.iter().rfind(|f| { let v = text(&f["version"]); v != "unknown" && family(&v) == family(gv) && { let m = jar_meta(&at(f)); m.accepts(gv, loader) && m.names_version(gv) } })?;
        note = Some(format!("your file is for {}, and it says it works on {gv} too", text(&f["version"])));
        Some(f)
    });
    let Some(f) = pick else { return (None, None) };
    if !at(f).exists() {
        return (None, Some("the saved file is missing, add it again".into()));
    }
    (Some(Choice { path: at(f), version: if f["version"] == "any" { "your file (any version)" } else { "your file" }.into(), notes: String::new(), date: String::new(), github: false }), note)
}

pub fn choose(it: &Value, gv: &str, loader: &str) -> (Option<Choice>, Option<String>) {
    let (mine, note) = yours(it, gv, loader);
    if !follows(it) {
        return (mine, note);
    }
    let id = text(&it["id"]);
    let from = |e: &Value| Choice { path: path_of(&id, e), version: text(&e["tag"]), notes: text(&e["notes"]), date: text(&e["date"]), github: true };
    match newest(it, gv, loader) {
        Ok(Some(e)) => match mine {
            // you added one yourself that's newer than what's on the page
            Some(m) if !text(&e["version"]).is_empty() && cmp(&jar_meta(&m.path).version, &text(&e["version"])).is_gt() => (Some(m), Some("yours is newer than the one on GitHub".into())),
            _ => (Some(from(&e)), None),
        },
        // taken off the page, or the page can't be reached: the copy that's already here still works
        r => {
            let had = &it["gh"][slot(it, gv, loader)];
            let why = r.err().map(|e| format!("couldn't look for a newer one: {}", e.0));
            match (had.is_object() && path_of(&id, had).is_file()).then(|| from(had)) {
                Some(h) => (Some(h), why),
                None if mine.is_some() => (mine, why.or(note)),
                None => (None, why.or_else(|| Some(format!("not out for {gv} on GitHub yet")))),
            }
        }
    }
}

// ---- adding one ----

fn real_pack(p: &Path) -> Option<Value> {
    let z = zip::ZipArchive::new(fs::File::open(p).ok()?).ok()?;
    let info = library::file_info(p, &p.file_name()?.to_string_lossy()).ok()?;
    (info["kind"] == "shader" || z.index_for_name("pack.mcmeta").is_some()).then_some(info)
}

/// The same file on Modrinth, if it's there too. Its own updates and needed mods work better from there.
fn on_modrinth(p: &Path) -> Option<Value> {
    let h = sha1_of(p)?;
    let v = crate::net::json("POST", &format!("{MODRINTH}/version_files"), Some(&json!({"hashes": [h], "algorithm": "sha1"}))).ok()?;
    let pid = v[&h]["project_id"].as_str()?.to_string();
    mr::projects(&[pid.clone()]).ok()?.get(&pid).map(mr::fav)
}
fn add_modrinth(f: Value, why: &str) -> Res<Value> {
    let mut c = cfg();
    let had = c.favorites().iter().any(|h| h["source"] == "modrinth" && h["id"] == f["id"]);
    if !had {
        c.favorites_mut().push(f.clone());
        c.save()?;
    }
    Ok(json!({"from": "modrinth", "item": f, "already": had, "why": why, "favorites": c.favorites()}))
}

pub fn add_link(link: &str, gv: &str, loader: &str) -> Res<Value> {
    let l = link.trim().trim_matches(['<', '>', '"', '\'']);
    let url = match l.split_once("://") {
        Some((s, r)) if s.eq_ignore_ascii_case("https") || s.eq_ignore_ascii_case("http") => format!("https://{r}"),
        Some(_) => return err("That isn't a link to a web page."),
        None => format!("https://{l}"),
    };
    let host = url[8..].split(['/', '?', '#']).next().unwrap_or("").to_lowercase();
    if !re!(r"^([a-z0-9-]+\.)+[a-z]{2,}$").is_match(&host) || host.ends_with(".local") {
        return err("That isn't a link to a web page.");
    }
    let host = host.trim_start_matches("www.");
    if host == "modrinth.com" {
        let Some(m) = re!(r"(?i)modrinth\.com/(mod|plugin|datapack|resourcepack|shader|modpack)/([\w.-]+)").captures(&url) else { return err("Open the mod's own page on Modrinth, and copy that link.") };
        if &m[1] == "modpack" {
            return err("That's a whole modpack. Download its .mrpack file on Modrinth and drop it into ModHub.");
        }
        let p = crate::net::get(&format!("{MODRINTH}/project/{}", crate::net::enc(&m[2])))?;
        return if p["id"].is_string() { add_modrinth(mr::fav(&p), "") } else { err("ModHub couldn't find that on Modrinth. Check the link.") };
    }
    if host.ends_with("curseforge.com") || host.ends_with("forgecdn.net") {
        return err("CurseForge doesn't let other apps download from a link. Download the file there, then drop it here.");
    }
    let path = url.split(['?', '#']).next().unwrap_or("").to_lowercase();
    let file = path.ends_with(".jar") || path.ends_with(".zip");
    match repo_in(&url) {
        Some(repo) if !file => add_repo(&repo, gv, loader),
        repo if file => add_file(&url.replace("/blob/", "/raw/"), repo),
        _ => err("ModHub can't download from that page by itself. Download the file there, then drop it here."),
    }
}

/// A link straight to a file, on any website.
fn add_file(url: &str, repo: Option<String>) -> Res<Value> {
    let clean = url.split(['?', '#']).next().unwrap_or("");
    let name = safe_filename(&crate::server::unquote(&clean.rsplit('/').next().unwrap_or("").replace('+', "%2B")))?;
    fs::create_dir_all(data_dir())?;
    let tmp = tempfile::tempdir_in(data_dir())?;
    let p = tmp.path().join(&name);
    download(url, &p, None)?;
    if let Some(f) = on_modrinth(&p) {
        return add_modrinth(f, "It's on Modrinth too, so ModHub added it from there.");
    }
    if name.to_lowercase().ends_with(".zip") && real_pack(&p).is_none() {
        return err(format!("{name} isn't a resource pack or shader."));
    }
    if name.to_lowercase().ends_with(".jar") && jar_meta(&p).main.is_none() {
        return err(format!("{name} isn't a mod ModHub can read."));
    }
    let r = library::add(&p, &name, None, None, false)?;
    let id = text(&r["item"]["id"]);
    let (page, by_repo) = (repo.as_ref().map(|r| format!("https://github.com/{r}")), repo.is_some() && url.contains("/releases/download/"));
    each(&id, |it| {
        if let Some(r) = repo.as_ref().filter(|_| by_repo) {
            it["repo"] = json!(r);
            it["follow"] = json!(true);
        }
        if let Some(p) = page.as_ref().filter(|_| text(&it["url"]).is_empty()) {
            it["url"] = json!(p);
        }
    })?;
    done(&id, if by_repo { "github" } else { "file" }, r["version"].clone(), r["file"].clone())
}

fn done(id: &str, from: &str, version: Value, file: Value) -> Res<Value> {
    let c = cfg();
    let it = c.favorites().iter().find(|f| f["source"] == "local" && f["id"] == id).cloned().unwrap_or(Value::Null);
    Ok(json!({"from": from, "item": it, "version": version, "file": file, "favorites": c.favorites()}))
}

/// A mod's GitHub page: find its file, and keep following the page from then on.
fn add_repo(repo: &str, gv: &str, loader: &str) -> Res<Value> {
    let rel = releases(repo)?;
    if rel.is_null() {
        return err(format!("There's no public page at github.com/{repo}. Check the link."));
    }
    let had = cfg().favorites().iter().find(|f| f["source"] == "local" && f["repo"].as_str().is_some_and(|r| r.eq_ignore_ascii_case(repo)) && f["follow"] == true).cloned();
    if let Some(it) = had {
        return done(&text(&it["id"]), "github", Value::Null, Value::Null).map(|mut r| { r["already"] = json!(true); r });
    }
    let id = crate::new_id()[..12].to_string();
    let r = look(repo, &rel, &id, gv, loader);
    if !matches!(&r, Ok(v) if v["item"]["id"] == id.as_str()) {
        let _ = fs::remove_dir_all(local_dir().join(&id));
    }
    r
}

fn look(repo: &str, rel: &Value, id: &str, gv: &str, loader: &str) -> Res<Value> {
    let page = format!("https://github.com/{repo}");
    let (mut any, mut hit, mut tried) = (None, None, 0);
    // the right file for what you play first; otherwise any file, to know which mod this is
    for (l, most) in [(loader, TRIES), ("", TRIES + 2)] {
        for c in candidates(rel, gv, l, ".jar", &[]) {
            if hit.is_some() || tried >= most || (l.is_empty() && any.is_some()) {
                break;
            }
            tried += 1;
            let p = fetch(id, &c)?;
            let m = jar_meta(&p);
            if m.main.is_none() {
                continue;
            }
            if !l.is_empty() && made_for(&m, gv, l, c.says) {
                hit = Some(entry(&c, &p, &m.version));
                any = Some(p);
            } else if any.is_none() {
                any = Some(p);
            }
        }
    }
    let mut slot = format!("{gv}|{loader}");
    if any.is_none() {
        for c in candidates(rel, gv, "", ".zip", &[]).into_iter().take(2) {
            let p = fetch(id, &c)?;
            if real_pack(&p).is_some() {
                hit = Some(entry(&c, &p, ""));
                any = Some(p);
                slot = "any".into();
                break;
            }
        }
    }
    let Some(p) = any else {
        return err(format!("There are no mod files to download on {repo}'s Releases page. If the mod is on another website, download it there and drop the file here."));
    };
    if let Some(f) = on_modrinth(&p) {
        return add_modrinth(f, "It's on Modrinth too, so ModHub added it from there.");
    }
    let info = library::file_info(&p, &p.file_name().unwrap().to_string_lossy())?;
    let version = if hit.is_some() { json!(if slot == "any" { "any" } else { gv }) } else { Value::Null };
    let file = hit.as_ref().map(|h| h["file"].clone()).unwrap_or(Value::Null);
    let mut c = cfg();
    let ids = list(&info["mod_ids"]).to_vec();
    // one you added as a file before: it's the same one, now with updates
    let old = c.favorites().iter().find(|f| f["source"] == "local" && list(&f["mod_ids"]).iter().any(|m| ids.contains(m))).map(|f| text(&f["id"]));
    if let Some(o) = old {
        drop(c);
        each(&o, |it| { it["repo"] = json!(repo); it["follow"] = json!(true); it["url"] = json!(page); })?;
        return done(&o, "github", version, file);
    }
    let mut it = json!({"source": "local", "id": id, "name": info["name"], "icon": info["icon"], "desc": info["desc"].as_str().unwrap_or(""), "url": page, "kind": info["kind"],
                        "files": [], "mod_ids": ids, "repo": repo, "follow": true, "gh": {}});
    if let Some(h) = hit {
        it["gh"][slot] = h;
    }
    c.favorites_mut().push(it);
    c.save()?;
    drop(c);
    tidy(id);
    done(id, "github", version, file)
}

/// Turn updates from GitHub on or off for something you added.
pub fn follow(id: &str, on: bool, link: &str, gv: &str, loader: &str) -> Res<Value> {
    let Some(mut it) = cfg().favorites().iter().find(|f| f["source"] == "local" && f["id"] == id).cloned() else { return err("That isn't in your modpack any more.") };
    if !on {
        // what it downloaded stays yours
        let mine = turn(id);
        let _mine = mine.lock().unwrap_or_else(|e| e.into_inner());
        let dir = local_dir().join(id);
        let mut files = list(&it["files"]).to_vec();
        for (k, e) in it["gh"].as_object().into_iter().flatten() {
            let v = k.split('|').next().unwrap_or("any");
            let mut name = text(&e["file"]);
            if files.iter().any(|f| f["file"] == name.as_str()) || dir.join(&name).exists() {
                name = safe_name(&format!("{}-{name}", k.replace('|', "-")));
            }
            if fs::copy(path_of(id, e), dir.join(&name)).is_ok() {
                files.push(json!({"file": name, "version": v, "added": now_iso()}));
            }
        }
        each(id, |it| { it["follow"] = json!(false); it["files"] = json!(files); it.as_object_mut().unwrap().shift_remove("gh"); })?;
        let _ = fs::read_dir(&dir).map(|d| d.flatten().filter(|d| d.file_name().to_string_lossy().starts_with("gh-")).for_each(|d| { let _ = fs::remove_dir_all(d.path()); }));
        return done(id, "github", Value::Null, Value::Null);
    }
    if !link.is_empty() {
        let Some(r) = repo_in(link) else { return err("That isn't a link to a GitHub page.") };
        it["repo"] = json!(r);
    }
    let Some(repo) = repo_of(&it) else { return err("ModHub doesn't know its GitHub page. Paste the link first.") };
    let rel = releases(&repo)?;
    if rel.is_null() {
        return err(format!("There's no public page at github.com/{repo}. Check the link."));
    }
    it["follow"] = json!(true);
    let found = newest(&it, gv, loader)?;
    if found.is_none() && it["kind"] == "mod" {
        // nothing for what you play now: is it this mod's page at all?
        let known = candidates(&rel, gv, "", ".jar", &[]).into_iter().take(3).any(|c| fetch(id, &c).is_ok_and(|p| same_mod(&it, &jar_meta(&p))));
        tidy_unsaved(id, &it);
        if !known {
            return err(format!("ModHub couldn't find {} on that page's downloads, so nothing changed.", text(&it["name"])));
        }
    }
    each(id, |x| {
        x["repo"] = json!(repo);
        x["follow"] = json!(true);
        if text(&x["url"]).is_empty() {
            x["url"] = json!(format!("https://github.com/{repo}"));
        }
    })?;
    done(id, "github", found.as_ref().map(|f| f["tag"].clone()).unwrap_or(Value::Null), Value::Null)
}
fn tidy_unsaved(id: &str, it: &Value) {
    if it["gh"].as_object().is_none_or(Map::is_empty) {
        let _ = fs::read_dir(local_dir().join(id)).map(|d| d.flatten().filter(|d| d.file_name().to_string_lossy().starts_with("gh-")).for_each(|d| { let _ = fs::remove_dir_all(d.path()); }));
    } else {
        tidy(id);
    }
}
