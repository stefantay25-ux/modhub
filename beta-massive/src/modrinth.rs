//! Modrinth: search, project pages, and picking the right build of a mod.
use crate::config::{cfg, text};
use crate::files::safe_filename;
use crate::net::{enc, get, query, MODRINTH};
use crate::{Res, UserError, LOADERS};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::sync::Mutex;
use std::time::{Duration, Instant};

pub fn search_loaders(loader: &str) -> Vec<&str> {
    if loader == "quilt" { vec!["quilt", "fabric"] } else { vec![loader] }
}
pub fn watch_loaders<'a>(kind: &str, loader: &'a str) -> Vec<&'a str> {
    match kind {
        "resourcepack" => vec!["minecraft"],
        "shader" => vec!["iris", "optifine", "canvas"],
        _ => search_loaders(loader),
    }
}

pub fn https(v: &Value) -> &str {
    v.as_str().filter(|s| s.starts_with("https://")).unwrap_or("")
}
fn or<'a>(v: &'a Value, d: &'a str) -> &'a str {
    v.as_str().filter(|s| !s.is_empty()).unwrap_or(d)
}
pub fn list(v: &Value) -> &[Value] {
    v.as_array().map(Vec::as_slice).unwrap_or(&[])
}
pub fn kind_of(p: &Value) -> &str {
    p["project_type"].as_str().filter(|k| matches!(*k, "resourcepack" | "shader")).unwrap_or("mod")
}

pub fn search(q: &str, loader: Option<&str>, limit: u32, kind: &str, version: Option<&str>, index: Option<&str>) -> Res<Vec<Value>> {
    let mut facets = vec![vec![format!("project_type:{kind}")]];
    if let (Some(l), "mod") = (loader, kind) {
        facets.push(search_loaders(l).iter().map(|l| format!("categories:{l}")).collect());
    }
    if let Some(v) = version.filter(|v| !v.is_empty()) {
        facets.push(vec![format!("versions:{v}")]);
    }
    let mut params = vec![("limit", limit.to_string()), ("facets", serde_json::to_string(&facets).unwrap())];
    if !q.is_empty() {
        params.push(("query", q.into()));
    }
    if let Some(i) = index {
        params.push(("index", i.into()));
    }
    let r = get(&format!("{MODRINTH}/search?{}", query(&params)))?;
    Ok(list(&r["hits"]).iter().map(|h| card(h, kind)).collect())
}
/// Mods for a version that match one extra filter, with their dates.
pub fn hits(gv: &str, loader: &str, facet: &str, index: &str) -> Res<Vec<Value>> {
    let mut f = vec![vec!["project_type:mod".to_string()], search_loaders(loader).iter().map(|l| format!("categories:{l}")).collect(), vec![facet.to_string()]];
    if !gv.is_empty() {
        f.push(vec![format!("versions:{gv}")]);
    }
    let r = get(&format!("{MODRINTH}/search?{}", query(&[("limit", "20".into()), ("facets", json!(f).to_string()), ("index", index.into())])))?;
    Ok(list(&r["hits"]).iter().map(|h| { let mut c = card(h, "mod"); c["date_created"] = h["date_created"].clone(); c["date_modified"] = h["date_modified"].clone(); c }).collect())
}
fn card(h: &Value, kind: &str) -> Value {
        let shot = if h["featured_gallery"].as_str().is_some_and(|s| !s.is_empty()) { &h["featured_gallery"] } else { &h["gallery"][0] };
        json!({"source": "modrinth", "id": h["project_id"], "slug": h["slug"], "name": h["title"], "desc": or(&h["description"], ""),
               "icon": or(&h["icon_url"], ""), "downloads": h["downloads"].as_u64().unwrap_or(0), "author": or(&h["author"], ""), "kind": kind,
               "shot": https(shot), "url": format!("https://modrinth.com/{kind}/{}", or(&h["slug"], or(&h["project_id"], "")))})
}

pub fn fav(p: &Value) -> Value {
    json!({"source": "modrinth", "id": p["id"], "slug": p["slug"], "name": p["title"], "icon": or(&p["icon_url"], ""), "desc": or(&p["description"], ""),
           "kind": kind_of(p), "url": format!("https://modrinth.com/{}/{}", or(&p["project_type"], "mod"), or(&p["slug"], or(&p["id"], "")))})
}

pub fn projects(ids: &[String]) -> Res<HashMap<String, Value>> {
    let mut out = HashMap::new();
    for c in ids.chunks(100) {
        for p in list(&get(&format!("{MODRINTH}/projects?{}", query(&[("ids", json!(c).to_string())])))?) {
            out.insert(text(&p["id"]), p.clone());
        }
    }
    Ok(out)
}

fn date(v: &Value) -> &str {
    v["date_published"].as_str().unwrap_or("")
}

fn versions(pid: &str, loaders: &[&str], gv: &str) -> Res<Vec<Value>> {
    let q = query(&[("loaders", json!(loaders).to_string()), ("game_versions", json!([gv]).to_string())]);
    let url = format!("{MODRINTH}/project/{}/version?{q}", enc(pid));
    let known = FRESH.lock().unwrap().as_ref().filter(|f| f.0.elapsed().as_secs() < 90).and_then(|f| f.1.get(&url).cloned());
    if let Some(v) = known {
        return Ok(v);
    }
    let v = list(&get(&url)?).to_vec();
    if let Some(f) = FRESH.lock().unwrap().as_mut() {
        f.1.insert(url, v.clone());
    }
    Ok(v)
}

type Fresh = (Instant, HashMap<String, Vec<Value>>);
static FRESH: Mutex<Option<Fresh>> = Mutex::new(None);
/// ModHub checks what's available right before it installs. For a moment it remembers the answers, so nothing is asked twice.
pub fn remember(on: bool) {
    *FRESH.lock().unwrap() = on.then(|| (Instant::now(), HashMap::new()));
}

/// Has this mod put out something newer than `since`? (Then a hold on its partner can lift.)
fn partner_moved(pid: &str, loaders: &[&str], gv: &str, since: &str) -> bool {
    static CACHE: Mutex<Option<HashMap<String, (Instant, String)>>> = Mutex::new(None);
    let k = format!("{pid}|{loaders:?}|{gv}");
    if let Some((at, d)) = CACHE.lock().unwrap().get_or_insert_with(HashMap::new).get(&k) {
        if at.elapsed() < Duration::from_secs(600) {
            return !d.is_empty() && d.as_str() > since;
        }
    }
    let newest = versions(pid, loaders, gv).unwrap_or_default().iter().map(|v| date(v).to_string()).max().unwrap_or_default();
    let moved = !newest.is_empty() && newest.as_str() > since;
    CACHE.lock().unwrap().get_or_insert_with(HashMap::new).insert(k, (Instant::now(), newest));
    moved
}

/// A pin is a date (stay on this fix or newer) or a hold (this version or older, until the mod it clashed with moves on).
fn apply_pin(vs: Vec<Value>, pin: &Value, loaders: &[&str], gv: &str) -> Vec<Value> {
    let keep: Vec<Value> = if let Some(d) = pin.as_str().filter(|d| !d.is_empty()) {
        vs.iter().filter(|v| date(v) >= d).cloned().collect()
    } else if let Some(until) = pin["until"].as_str().filter(|d| !d.is_empty()) {
        if pin["partner"].as_str().is_some_and(|p| !p.is_empty() && partner_moved(p, loaders, gv, pin["partner_date"].as_str().unwrap_or(""))) {
            return vs;
        }
        vs.iter().filter(|v| date(v) <= until).cloned().collect()
    } else {
        return vs;
    };
    if keep.is_empty() { vs } else { keep }
}

/// The newest stable build for this version, or the newest of any kind if there's no stable one.
pub fn latest_for(pid: &str, loaders: &[&str], gv: &str, pin: &Value) -> Res<Option<Value>> {
    let mut vs = apply_pin(versions(pid, loaders, gv)?, pin, loaders, gv);
    vs.sort_by(|a, b| date(b).cmp(date(a)));
    let i = vs.iter().position(|v| v["version_type"] == "release").unwrap_or(0);
    Ok(if vs.is_empty() { None } else { Some(vs.swap_remove(i)) })
}

pub fn latest_any(pid: &str) -> Res<Option<Value>> {
    let mut vs = list(&get(&format!("{MODRINTH}/project/{}/version", enc(pid)))?).to_vec();
    vs.sort_by(|a, b| date(b).cmp(date(a)));
    Ok(vs.into_iter().next())
}

pub fn primary_file(v: &Value) -> Option<Value> {
    let fs = list(&v["files"]);
    let mut f = fs.iter().find(|f| f["primary"] == true).or(fs.first())?.clone();
    f["filename"] = json!(safe_filename(f["filename"].as_str()?).ok()?);
    Some(f)
}

const GOES_WITH: &[(&str, &[(&str, &str)])] = &[
    ("sodium", &[("lithium", "faster game logic"), ("ferrite-core", "uses less memory"), ("entityculling", "skips drawing what you can't see"), ("immediatelyfast", "faster text and HUD")]),
    ("embeddium", &[("ferrite-core", "uses less memory"), ("modernfix", "faster loading")]),
    ("iris", &[("complementary-reimagined", "a favourite shader for Iris"), ("bsl-shaders", "a classic shader for Iris")]),
    ("fabric-api", &[("modmenu", "see and set up your mods in game")]),
    ("create", &[("jei", "look up Create's recipes")]),
    ("xaeros-minimap", &[("xaeros-world-map", "a full map to go with it")]),
    ("journeymap", &[("waystones", "travel between the places you mark")]),
];

pub fn discover(kind: &str, version: &str, loader: &str) -> Res<Value> {
    static CACHE: Mutex<Option<HashMap<String, (Instant, Value)>>> = Mutex::new(None);
    let key = format!("{kind}|{version}|{loader}");
    let hit = CACHE.lock().unwrap().get_or_insert_with(HashMap::new).get(&key).filter(|h| h.0.elapsed() < Duration::from_secs(600)).map(|h| h.1.clone());
    let feed = match hit {
        Some(f) => f,
        None => {
            // both lists at once: the page opens in half the time
            let (a, b) = std::thread::scope(|s| {
                let up = s.spawn(|| search("", Some(loader), 12, kind, Some(version), Some("updated")));
                (search("", Some(loader), 18, kind, Some(version), Some("follows")), up.join().unwrap())
            });
            let f = json!({"popular": a?, "updated": b?});
            CACHE.lock().unwrap().get_or_insert_with(HashMap::new).insert(key, (Instant::now(), f.clone()));
            f
        }
    };
    let mine: Vec<(String, String)> = cfg().favorites().iter().filter(|f| f["source"] == "modrinth").map(|f| (text(&f["slug"]).to_lowercase(), text(&f["name"]))).collect();
    let mut wanted: Vec<(String, String)> = vec![];
    for (slug, name) in &mine {
        for (sug, why) in GOES_WITH.iter().find(|g| g.0 == slug).map(|g| g.1).unwrap_or(&[]) {
            if !mine.iter().any(|m| m.0 == *sug) && !wanted.iter().any(|w| w.0 == *sug) {
                wanted.push((sug.to_string(), format!("Goes with {name}: {why}")));
            }
        }
    }
    let mut picks = vec![];
    if !wanted.is_empty() {
        let ids: Vec<&String> = wanted.iter().map(|w| &w.0).collect();
        let got = get(&format!("{MODRINTH}/projects?{}", query(&[("ids", json!(ids).to_string())]))).unwrap_or(Value::Null);
        let lds = watch_loaders(kind, loader);
        for p in list(&got) {
            let (gvs, pl) = (list(&p["game_versions"]), list(&p["loaders"]));
            if kind_of(p) != kind || (!version.is_empty() && !gvs.is_empty() && !gvs.iter().any(|g| g == version))
                || (!pl.is_empty() && !pl.iter().any(|l| lds.iter().any(|x| l == x))) {
                continue;
            }
            let mut it = fav(p);
            it["why"] = json!(wanted.iter().find(|w| w.0 == text(&p["slug"]).to_lowercase()).map(|w| w.1.as_str()).unwrap_or(""));
            it["downloads"] = json!(p["downloads"].as_u64().unwrap_or(0));
            picks.push(it);
        }
    }
    Ok(json!({"picks": picks, "popular": feed["popular"], "updated": feed["updated"]}))
}

pub fn page(pid: &str, version: &str, loader: &str) -> Res<Value> {
    let p = get(&format!("{MODRINTH}/project/{}", enc(pid)))?;
    if p.is_null() {
        return Err(UserError("Modrinth doesn't have that project any more.".into()));
    }
    let id = text(&p["id"]);
    let mut out = fav(&p);
    let mut gal: Vec<&Value> = list(&p["gallery"]).iter().collect();
    gal.sort_by_key(|g| (g["featured"] != true, g["ordering"].as_i64().unwrap_or(0)));
    let mut links = serde_json::Map::new();
    for k in ["source_url", "issues_url", "wiki_url", "discord_url"] {
        if !https(&p[k]).is_empty() {
            links.insert(k.into(), p[k].clone());
        }
    }
    let rel = list(&p["game_versions"]).iter().filter_map(Value::as_str).filter(|v| crate::re!(r"^\d+(\.\d+)+$").is_match(v)).max_by_key(|v| crate::version_tuple(v));
    out["body"] = json!(or(&p["body"], "").chars().take(20000).collect::<String>());
    out["downloads"] = json!(p["downloads"].as_u64().unwrap_or(0));
    out["followers"] = json!(p["followers"].as_u64().unwrap_or(0));
    out["categories"] = json!(list(&p["categories"]).iter().filter(|c| !LOADERS.iter().any(|l| *c == l)).take(8).collect::<Vec<_>>());
    out["loaders"] = json!(list(&p["loaders"]));
    out["gallery"] = json!(gal.iter().filter(|g| !https(&g["url"]).is_empty()).take(10).map(|g| {
        let raw = https(&g["raw_url"]);
        json!({"url": https(&g["url"]), "full": if raw.is_empty() { https(&g["url"]) } else { raw }, "title": or(&g["title"], ""), "featured": g["featured"] == true})
    }).collect::<Vec<_>>());
    out["license"] = json!(or(&p["license"]["name"], or(&p["license"]["id"], "")));
    out["updated"] = json!(or(&p["updated"], ""));
    out["links"] = Value::Object(links);
    out["newest_mc"] = json!(rel.unwrap_or(""));
    out["ready"] = Value::Null;
    out["needs"] = json!([]);
    if !version.is_empty() {
        if let Ok(Some(v)) = latest_for(&id, &watch_loaders(kind_of(&p), loader), version, &Value::Null) {
            out["ready"] = json!({"version": or(&v["version_number"], ""), "type": or(&v["version_type"], "release")});
            let need: Vec<String> = list(&v["dependencies"]).iter().filter(|d| d["dependency_type"] == "required" && d["project_id"].is_string()).map(|d| text(&d["project_id"])).collect();
            if !need.is_empty() {
                let got = projects(&need)?;
                out["needs"] = json!(need.iter().filter_map(|i| got.get(i)).map(fav).collect::<Vec<_>>());
            }
        }
    }
    let team = get(&format!("{MODRINTH}/project/{}/members", enc(&id))).unwrap_or(Value::Null);
    let owner = list(&team).iter().find(|m| m["role"] == "Owner").or(list(&team).first());
    out["author"] = json!(owner.map(|o| or(&o["user"]["username"], "")).unwrap_or(""));
    Ok(out)
}
