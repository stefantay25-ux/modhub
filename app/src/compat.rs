//! Checking that mods work together, by the same rules Fabric and Forge use when the game starts.
use crate::config::{cfg, text};
use crate::files::{mcmod, loose_json, now_iso, read_json, sha1_of, write_json, zread, copy_whole, mods_toml, safe_filename};
use crate::jobs::Job;
use crate::modrinth::{latest_for, list, primary_file, search_loaders};
use crate::net::{download, enc, get, json as ask, query, MODRINTH};
use crate::{re, loader_name, version_tuple};
use serde_json::{json, Map, Value};
use std::cmp::Ordering;
use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::io::{Read, Seek};
use std::path::Path;

const LOADER_IDS: &[&str] = &["minecraft", "java", "fabricloader", "fabric-loader", "quilt_loader", "quilted_fabric_api_base", "forge", "neoforge",
                              "javafml", "lowcodefml", "mixinextras_compat"];

fn num(s: &str) -> u64 {
    s.parse().unwrap_or(0)
}

/// A sortable key for versions like 1.12.0+mc26.3 or 0.9.3-beta.2. A pre-release sorts before its release.
fn vkey(v: &str) -> (Vec<u64>, u8, Vec<u64>) {
    let v = v.trim().trim_start_matches(['v', 'V']).split('+').next().unwrap_or("");
    let (core, pre) = v.split_once('-').unwrap_or((v, ""));
    let mut nums: Vec<u64> = core.split('.').map(|p| num(&p.chars().take_while(char::is_ascii_digit).collect::<String>())).collect();
    while nums.len() > 1 && nums.last() == Some(&0) {
        nums.pop();
    }
    if pre.is_empty() { (nums, 1, vec![]) } else { (nums, 0, pre.split(['.', '-']).map(num).collect()) }
}

pub fn cmp(a: &str, b: &str) -> Ordering {
    // trailing zeros are gone from both, so comparing the lists is the same as padding them
    vkey(a).cmp(&vkey(b))
}

fn fabric_single(version: &str, c: &str) -> bool {
    let c = c.trim();
    if c.is_empty() || c == "*" {
        return true;
    }
    for op in [">=", "<=", ">", "<", "="] {
        if let Some(want) = c.strip_prefix(op) {
            let r = cmp(version, want);
            return match op {
                ">=" => r.is_ge(),
                "<=" => r.is_le(),
                ">" => r.is_gt(),
                "<" => r.is_lt(),
                _ => r.is_eq(),
            };
        }
    }
    if c.starts_with(['~', '^']) {
        let base = &c[1..];
        let mut parts: Vec<u64> = re!(r"\d+").find_iter(base.split('+').next().unwrap_or("")).map(|m| num(m.as_str())).collect();
        if parts.is_empty() {
            parts.push(0);
        }
        let upper = if c.starts_with('~') && parts.len() > 1 { vec![parts[0], parts[1] + 1] } else { vec![parts[0] + 1] };
        let upper = upper.iter().map(u64::to_string).collect::<Vec<_>>().join(".");
        return cmp(version, base).is_ge() && cmp(version, &upper).is_lt();
    }
    if re!(r"(^|\.)[xX*]($|\.)").is_match(c) {
        let pre: Vec<&str> = c.split('.').filter(|x| !matches!(*x, "x" | "X" | "*")).collect();
        let got: Vec<&str> = re!(r"\d+").find_iter(version.split('+').next().unwrap_or("")).map(|m| m.as_str()).collect();
        return got.len() >= pre.len() && got[..pre.len()] == pre[..];
    }
    cmp(version, c).is_eq()
}

/// Fabric and Quilt rules: a list means any of them; spaces inside one mean all of them.
pub fn fabric_satisfies(version: &str, pred: &Value) -> bool {
    match pred {
        Value::Null => true,
        Value::Array(a) => a.iter().any(|p| match p {
            Value::Object(o) => match o.get("versions") {
                Some(v @ Value::Array(_)) => fabric_satisfies(version, v),
                v => one_fabric(version, &v.map(text).unwrap_or("*".into())),
            },
            Value::Array(_) => fabric_satisfies(version, p),
            p => one_fabric(version, &text(p)),
        }),
        Value::Object(_) => fabric_satisfies(version, &json!([pred])),
        p => one_fabric(version, &text(p)),
    }
}
fn one_fabric(version: &str, p: &str) -> bool {
    p.split_whitespace().all(|part| fabric_single(version, part))
}

/// Forge and NeoForge ranges like [1.20,1.21) or [0.5.1,).
pub fn maven_satisfies(version: &str, rng: &str) -> bool {
    let rng = rng.trim();
    if rng.is_empty() || rng == "*" {
        return true;
    }
    for m in re!(r"([\[(])\s*([^,\])]*)\s*(?:,\s*([^\])]*))?\s*([\])])").captures_iter(rng) {
        let lo = m[2].trim();
        let Some(hi) = m.get(3).map(|h| h.as_str().trim()) else {
            if cmp(version, lo).is_eq() {
                return true;
            }
            continue;
        };
        let above = lo.is_empty() || { let c = cmp(version, lo); c.is_gt() || (&m[1] == "[" && c.is_eq()) };
        let below = hi.is_empty() || { let c = cmp(version, hi); c.is_lt() || (&m[4] == "]" && c.is_eq()) };
        if above && below {
            return true;
        }
    }
    !rng.contains(['[', '(']) && cmp(version, rng).is_ge()
}

fn sat(style: &str, version: &str, pred: &Value) -> bool {
    if style == "fabric" { fabric_satisfies(version, pred) } else { maven_satisfies(version, &text(pred)) }
}

#[derive(Clone, Debug)]
pub struct Dep {
    on: String,
    pred: Value,
    style: &'static str,
    breaks: bool,
}
#[derive(Clone, Debug, Default)]
pub struct Meta {
    pub file: String,
    pub ids: Vec<(String, String)>,
    pub deps: Vec<Dep>,
    pub main: Option<String>,
    pub name: String,
    pub version: String,
    pub formats: Vec<&'static str>,
    /// The Minecraft version an old Forge mod names. Forge never checked it, so it only helps to pick the right file.
    old_mc: String,
}
impl Meta {
    /// The other mods this one can't run without.
    pub fn needs(&self) -> Vec<&str> {
        let s: BTreeSet<&str> = self.deps.iter().filter(|d| !d.breaks && !crate::crash::SKIP_DEPS.contains(&d.on.as_str())).map(|d| d.on.as_str()).collect();
        s.into_iter().collect()
    }
    /// Does it say it runs on this Minecraft and loader?
    pub fn accepts(&self, gv: &str, loader: &str) -> bool {
        // old Forge only reads mcmod.info, whatever else is in there for other loaders
        if loader == "forge" && old_forge(gv) && self.formats.contains(&"oldforge") {
            return true;
        }
        loads_on(&self.formats, loader, gv) && self.deps.iter().all(|d| d.on != "minecraft" || d.breaks || !says(&d.pred) || sat(d.style, gv, &d.pred))
    }
    pub fn loads(&self, loader: &str, gv: &str) -> bool {
        loads_on(&self.formats, loader, gv)
    }
    /// Does its own rule about Minecraft really mean this version? "1.20 or newer" alone doesn't mean it was made for 1.21.
    pub fn names_version(&self, gv: &str) -> bool {
        let near = |v: &str| v.split('.').take(2).eq(gv.split('.').take(2));
        if old_forge(gv) && crate::library::mc_versions_in(&self.old_mc).iter().any(|v| near(v)) {
            return true;
        }
        self.deps.iter().filter(|d| d.on == "minecraft" && !d.breaks && says(&d.pred)).any(|d| {
            let p = d.pred.to_string();
            crate::library::mc_versions_in(&p).iter().any(|v| near(v)) || if d.style == "maven" { re!(r",\s*\d").is_match(&p) } else { p.contains('<') }
        })
    }
    fn id(&mut self, id: &str, v: &str) {
        if !self.ids.iter().any(|x| x.0 == id) {
            self.ids.push((id.into(), v.into()));
        }
    }
}

/// `true` predicates count; empty ones don't say anything.
fn says(p: &Value) -> bool {
    match p {
        Value::Null => false,
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        _ => true,
    }
}

fn read_text<R: Read + Seek>(z: &mut zip::ZipArchive<R>, name: &str) -> Option<String> {
    read_bytes(z, name, 32_000_000).map(|b| String::from_utf8_lossy(&b).into_owned())
}
fn read_bytes<R: Read + Seek>(z: &mut zip::ZipArchive<R>, name: &str, limit: u64) -> Option<Vec<u8>> {
    let f = z.by_name(name).ok()?;
    if f.size() > limit {
        return None;
    }
    let mut b = vec![];
    f.take(limit).read_to_end(&mut b).ok()?;
    Some(b)
}

fn read_meta<R: Read + Seek>(z: &mut zip::ZipArchive<R>, out: &mut Meta, depth: u8) {
    let names: Vec<String> = z.file_names().map(String::from).collect();
    let has = |n: &str| names.iter().any(|x| x == n);
    if depth == 0 {
        for (f, tag) in [("fabric.mod.json", "fabric"), ("quilt.mod.json", "quilt"), ("META-INF/neoforge.mods.toml", "neoforge"), ("META-INF/mods.toml", "forge"), ("mcmod.info", "oldforge")] {
            if has(f) {
                out.formats.push(tag);
            }
        }
    }
    if let Some(m) = read_text(z, "fabric.mod.json").and_then(|t| loose_json(&t)) {
        if let Some(id) = m["id"].as_str().filter(|s| !s.is_empty()) {
            let ver = text(&m["version"]);
            out.id(id, &ver);
            for pv in list(&m["provides"]).iter().filter_map(Value::as_str) {
                out.id(pv, &ver);
            }
            if depth == 0 {
                out.main = Some(id.into());
                out.name = m["name"].as_str().filter(|s| !s.is_empty()).unwrap_or(id).into();
                out.version = ver;
                for (k, breaks) in [("depends", false), ("breaks", true)] {
                    for (on, pred) in m[k].as_object().into_iter().flatten() {
                        out.deps.push(Dep { on: on.clone(), pred: pred.clone(), style: "fabric", breaks });
                    }
                }
            }
        }
    }
    if let Some(m) = read_text(z, "quilt.mod.json").and_then(|t| loose_json(&t)) {
        let ql = &m["quilt_loader"];
        if let Some(id) = ql["id"].as_str().filter(|s| !s.is_empty()) {
            let ver = text(&ql["version"]);
            out.id(id, &ver);
            for pv in list(&ql["provides"]) {
                if let Some(p) = pv.as_str().or(pv["id"].as_str()) {
                    out.id(p, &ver);
                }
            }
            if depth == 0 && out.main.is_none() {
                out.main = Some(id.into());
                out.name = ql["metadata"]["name"].as_str().filter(|s| !s.is_empty()).unwrap_or(id).into();
                out.version = ver;
                let any = json!("*");
                for d in list(&ql["depends"]) {
                    if let Some(on) = d.as_str() {
                        out.deps.push(Dep { on: on.into(), pred: any.clone(), style: "fabric", breaks: false });
                    } else if let (Some(on), false) = (d["id"].as_str(), d["optional"] == true) {
                        out.deps.push(Dep { on: on.into(), pred: d.get("versions").unwrap_or(&any).clone(), style: "fabric", breaks: false });
                    }
                }
                for d in list(&ql["breaks"]) {
                    if let Some(on) = d["id"].as_str() {
                        out.deps.push(Dep { on: on.into(), pred: d.get("versions").unwrap_or(&any).clone(), style: "fabric", breaks: true });
                    }
                }
            }
        }
    }
    for toml in ["META-INF/neoforge.mods.toml", "META-INF/mods.toml"] {
        let Some(t) = read_text(z, toml) else { continue };
        let jar_ver = read_text(z, "META-INF/MANIFEST.MF").and_then(|m| re!(r"(?m)^Implementation-Version:\s*(\S+)").captures(&m).map(|c| c[1].to_string())).unwrap_or_default();
        let m = mods_toml(&t);
        for (i, (id, v, name)) in m.mods.into_iter().enumerate() {
            let v = if v.contains("${") { jar_ver.clone() } else { v };
            out.id(&id, &v);
            if depth == 0 && i == 0 && out.main.is_none() {
                out.name = if name.is_empty() { id.clone() } else { name };
                out.main = Some(id);
                out.version = v;
            }
        }
        if depth == 0 {
            for (on, rng, typ) in m.deps {
                if typ == "required" || typ == "incompatible" {
                    out.deps.push(Dep { on, pred: json!(rng), style: "maven", breaks: typ == "incompatible" });
                }
            }
        }
        break;
    }
    if let (0, Some(m)) = (depth, read_text(z, "mcmod.info").and_then(|t| mcmod(&t))) {
        out.old_mc = text(&m["mcversion"]);
        if out.main.is_none() {
            let id = text(&m["modid"]);
            let v = Some(text(&m["version"])).filter(|v| !v.contains(['$', '@', '%'])).unwrap_or_default();
            out.id(&id, &v);
            out.name = m["name"].as_str().filter(|n| !n.is_empty()).unwrap_or(&id).into();
            out.version = v;
            out.main = Some(id);
        }
    }
    if depth < 2 {
        for n in names.iter().filter(|n| (n.starts_with("META-INF/jars/") || n.starts_with("META-INF/jarjar/")) && n.ends_with(".jar")) {
            if let Some(mut inner) = read_bytes(z, n, 128_000_000).and_then(|b| zip::ZipArchive::new(std::io::Cursor::new(b)).ok()) {
                read_meta(&mut inner, out, depth + 1);
            }
        }
    }
}

pub fn jar_meta(p: &Path) -> Meta {
    let mut out = Meta { file: fname(p), name: p.file_stem().unwrap_or_default().to_string_lossy().into(), ..Default::default() };
    if let Some(mut z) = fs::File::open(p).ok().and_then(|f| zip::ZipArchive::new(f).ok()) {
        read_meta(&mut z, &mut out, 0);
    }
    out
}
fn fname(p: &Path) -> String {
    p.file_name().unwrap_or_default().to_string_lossy().into()
}

pub fn jars_in(folder: &Path) -> Vec<std::path::PathBuf> {
    let mut v: Vec<_> = fs::read_dir(folder).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "jar")).collect();
    v.sort();
    v
}

/// A version rule in words: "1.12.0 or newer", "newer than 1.12.0".
fn wanted_text(pred: &Value, style: &str, breaks: bool) -> String {
    if style == "maven" {
        let p = text(pred);
        return match re!(r"^\[\s*([^,\]]+)\s*,\s*\)$").captures(p.trim()) {
            Some(m) => format!("{} or newer", &m[1]),
            None if p.is_empty() => "any version".into(),
            None => format!("version {p}"),
        };
    }
    let p = match pred {
        Value::Array(a) => a.iter().map(text).collect::<Vec<_>>().join(" or "),
        p => text(p),
    };
    let p = p.trim();
    let m = re!(r"^(>=|<=|>|<|~|\^)\s*(\S+)$").captures(p);
    let (op, v) = m.as_ref().map(|m| (m.get(1).unwrap().as_str(), &m[2])).unwrap_or(("", ""));
    if breaks {
        return match op {
            "<=" => format!("newer than {v}"),
            "<" => format!("{v} or newer"),
            _ => format!("a version that isn't {p}"),
        };
    }
    match op {
        ">=" => format!("{v} or newer"),
        ">" => format!("newer than {v}"),
        "<=" => format!("{v} or older"),
        "<" => format!("older than {v}"),
        "~" | "^" => format!("{v} or a close newer version"),
        _ if p == "*" || p.is_empty() => "any version".into(),
        _ => format!("version {p}"),
    }
}

pub fn show(v: &str) -> &str {
    match v.split('+').next() {
        Some(s) if !s.is_empty() => s,
        _ => "an unknown version",
    }
}

fn old_forge(gv: &str) -> bool {
    gv.starts_with("1.") && version_tuple(gv) < version_tuple("1.13")
}
fn loads_on(formats: &[&str], loader: &str, gv: &str) -> bool {
    formats.iter().any(|f| match loader {
        "quilt" => matches!(*f, "quilt" | "fabric"),
        // NeoForge still ran Forge mods before Minecraft 1.20.5
        "neoforge" => *f == "neoforge" || (*f == "forge" && !gv.is_empty() && version_tuple(gv) < version_tuple("1.20.5") && !gv.starts_with('2')),
        "forge" => *f == "forge" || (*f == "oldforge" && (gv.is_empty() || old_forge(gv))),
        l => *f == l,
    })
}

/// Mods that are missing something, too old or new for each other, made for another Minecraft or loader, or installed twice.
pub fn check_mods(folder: &Path, gv: &str, loader: &str) -> Vec<Value> {
    let mut metas: Vec<Meta> = jars_in(folder).iter().map(|j| jar_meta(j)).collect();
    let mut out = vec![];
    // Sinytra Connector runs Fabric mods on Forge and NeoForge, and works out what they need by itself
    if matches!(loader, "forge" | "neoforge") && metas.iter().any(|m| m.ids.iter().any(|x| matches!(x.0.as_str(), "connector" | "connectormod")) || m.file.to_lowercase().starts_with("connector-")) {
        metas.retain(|m| m.formats.is_empty() || loads_on(&m.formats, loader, gv));
    }
    metas.retain(|m| {
        if m.formats.is_empty() || loads_on(&m.formats, loader, gv) {
            return true;
        }
        out.push(json!({"type": "wrong_loader", "file": m.file, "mod": m.name, "mod_id": m.main, "style": "fabric",
            "message": if m.formats[0] == "oldforge" && loader == "forge" { format!("{} is made for Minecraft 1.12.2 or older, so it won't load here.", m.name) }
                else { format!("{} is made for {}, so it won't load with {}.", m.name, loader_name(if m.formats[0] == "oldforge" { "forge" } else { m.formats[0] }), loader_name(loader)) }}));
        false
    });
    let mut mains: Vec<&str> = vec![];
    for m in metas.iter().filter_map(|m| m.main.as_deref()) {
        if !mains.contains(&m) {
            mains.push(m);
        }
    }
    for id in mains {
        let c: Vec<&Meta> = metas.iter().filter(|m| m.main.as_deref() == Some(id)).collect();
        if c.len() > 1 {
            let files: Vec<&str> = c.iter().map(|m| m.file.as_str()).collect();
            out.push(json!({"type": "duplicate", "file": c[0].file, "mod": c[0].name, "mod_id": id, "copies": files,
                "versions": c.iter().map(|m| &m.version).collect::<Vec<_>>(), "style": "fabric",
                "message": format!("{} is installed {} times ({}).", c[0].name, c.len(), files.join(", "))}));
        }
    }
    let mut have: BTreeMap<&str, (&str, &Meta)> = BTreeMap::new();
    for m in &metas {
        for (id, v) in &m.ids {
            have.entry(id).or_insert((v, m));
        }
    }
    for m in &metas {
        let Some(main) = m.main.as_deref() else { continue };
        for d in &m.deps {
            let mut p = json!({"file": m.file, "mod": m.name, "mod_id": main, "want": d.pred, "style": d.style});
            let mut push = |ty: &str, msg: String| {
                p["type"] = json!(ty);
                p["message"] = json!(msg);
                out.push(p.clone());
            };
            if d.on == "minecraft" {
                if !d.breaks && !gv.is_empty() && says(&d.pred) && !sat(d.style, gv, &d.pred) {
                    let s = d.pred.to_string();
                    let made = re!(r"\d+(?:\.\d+)+").find(&s).map(|m| m.as_str()).unwrap_or("another version");
                    push("minecraft", format!("{} is made for Minecraft {made}, not {gv}.", m.name));
                }
                continue;
            }
            if LOADER_IDS.contains(&d.on.as_str()) || d.on == main {
                continue;
            }
            match have.get(d.on.as_str()) {
                None if !d.breaks => {
                    p["on"] = json!(d.on);
                    p["type"] = json!("missing");
                    p["message"] = json!(format!("{} needs {}, which isn't installed.", m.name, d.on));
                    out.push(p);
                }
                Some((ver, other)) => {
                    let ok = sat(d.style, ver, &d.pred);
                    if (!d.breaks && ok) || (d.breaks && (!says(&d.pred) || !ok)) {
                        continue;
                    }
                    p["on"] = json!(d.on);
                    p["on_name"] = json!(other.name);
                    p["on_file"] = json!(other.file);
                    p["have"] = json!(ver);
                    let want = wanted_text(&d.pred, d.style, d.breaks);
                    p["type"] = json!(if d.breaks { "conflict" } else { "needs_version" });
                    p["message"] = json!(if d.breaks {
                        format!("{} doesn't work with {} {}. It needs {} {want}.", m.name, other.name, show(ver), other.name)
                    } else {
                        format!("{} needs {} {want}, but {} is installed.", m.name, other.name, show(ver))
                    });
                    out.push(p);
                }
                _ => {}
            }
        }
    }
    out
}

/// Would this version of the other mod solve the problem?
fn ok_for(p: &Value, version: &str) -> bool {
    let s = sat(p["style"].as_str().unwrap_or("fabric"), version, &p["want"]);
    match p["type"].as_str() {
        Some("needs_version") => s,
        Some("conflict") => !s,
        _ => true,
    }
}

pub type Key = (String, String, String);
/// Problems by what they're about, not by file name (which changes when a mod is swapped).
pub fn about(x: &Value) -> Key {
    let s = |a: &str, b: &str| { let t = text(&x[a]); if t.is_empty() { text(&x[b]) } else { t }.to_lowercase() };
    (text(&x["type"]), s("mod_id", "mod"), s("on", "on"))
}
fn by_file_key(x: &Value) -> Key {
    (text(&x["type"]), text(&x["file"]), text(&x["on"]))
}

/// Which Modrinth project a file belongs to: `(project, ModHub's own key for it)`.
fn find_project(folder: &Path, file: &str, mod_id: &str, manifest: &Map<String, Value>) -> Option<(String, Option<String>)> {
    if let Some(k) = manifest.iter().find(|(k, v)| *v == file && k.starts_with("modrinth:")).map(|x| x.0) {
        return Some((k["modrinth:".len()..].into(), Some(k.clone())));
    }
    if let Some(pid) = project_by_hash(&folder.join(file)) {
        return Some((pid, None));
    }
    if mod_id.is_empty() {
        return None;
    }
    get(&format!("{MODRINTH}/project/{}", enc(mod_id))).ok()?["id"].as_str().map(|s| (s.into(), None))
}
fn project_by_hash(p: &Path) -> Option<String> {
    let sha = sha1_of(p)?;
    let found = ask("POST", &format!("{MODRINTH}/version_files"), Some(&json!({"hashes": [sha], "algorithm": "sha1"}))).ok()?;
    found[&sha]["project_id"].as_str().map(String::from)
}

/// The mod's own version inside Modrinth's version number ("mc1.21-0.6.3" is 0.6.3), to skip hopeless downloads.
fn guess_version(v: &Value, gv: &str) -> Option<String> {
    let games: Vec<&str> = list(&v["game_versions"]).iter().filter_map(Value::as_str).chain([gv]).collect();
    let num = text(&v["version_number"]);
    re!(r"\d+(?:\.\d+)+(?:[-+.][A-Za-z0-9.]+)?").find_iter(&num).map(|m| m.as_str()).find(|t| {
        let core = re!(r"^\d+(?:\.\d+)+").find(t).unwrap().as_str();
        !games.iter().any(|g| core == *g || g.starts_with(&format!("{core}.")))
    }).map(String::from)
}

/// Does this build accept the other mod at the version that's installed?
fn rule_kept(m: &Meta, on: &str, have: &str, gv: &str) -> bool {
    m.deps.iter().all(|d| {
        if d.on == "minecraft" {
            d.breaks || !says(&d.pred) || sat(d.style, gv, &d.pred)
        } else {
            d.on != on || !says(&d.pred) || sat(d.style, have, &d.pred) != d.breaks
        }
    })
}

/// How many other mods rely on this one. One that lots of others need is the last to be moved back.
fn dependents(folder: &Path, id: &str) -> usize {
    jars_in(folder).iter().map(|j| jar_meta(j)).filter(|m| m.main.as_deref() != Some(id) && m.deps.iter().any(|d| d.on == id && !d.breaks)).count()
}

const CLASH_TRIES: usize = 8;

struct Side {
    on: bool,
    pid: String,
    key: Option<String>,
    file: String,
    name: String,
    cur_date: String,
    cur_ver: String,
    deps: usize,
}

/// Two mods' versions don't fit together. Newer versions of either come first; failing that, one moves back to the newest
/// version that fits. Every swap is tried for real, and undone if it causes a new problem.
fn resolve_clash(job: &Job, folder: &Path, pr: &mut Value, gv: &str, loader: &str, manifest: &mut Map<String, Value>, tmp: &Path, managed: bool) {
    let loaders = search_loaders(loader);
    let (name_a, name_b, on, on_file) = (text(&pr["mod"]), text(&pr["on_name"]), text(&pr["on"]), text(&pr["on_file"]));
    let side = |is_on, (pid, key): (String, Option<String>), file: String, name: &str| Side { on: is_on, pid, key, file, name: name.into(), cur_date: "".into(), cur_ver: "".into(), deps: 0 };
    let mut sides = vec![];
    // a mod you put there yourself stays as it is: only ModHub's own files are swapped
    let ours = |f: &(String, Option<String>)| !managed || f.1.is_some();
    if let Some(f) = find_project(folder, &on_file, &on, manifest).filter(ours) {
        sides.push(side(true, f, on_file.clone(), &name_b));
    }
    let (a_file, a_id) = (text(&pr["file"]), text(&pr["mod_id"]));
    if a_file != on_file && !a_id.is_empty() && folder.join(&a_file).exists() {
        if let Some(f) = find_project(folder, &a_file, &a_id, manifest).filter(ours) {
            if sides.first().is_none_or(|b| b.pid != f.0) {
                sides.push(side(false, f, a_file, &name_a));
            }
        }
    }
    if sides.is_empty() {
        return;
    }
    job.log(format!("Working out versions of {name_a} and {name_b} that work together..."));
    let baseline: BTreeSet<Key> = check_mods(folder, gv, loader).iter().map(about).collect();
    let this = about(pr);
    let mut options: Vec<(usize, Value, Value, bool)> = vec![]; // side, version, file, newer?
    for (i, sd) in sides.iter_mut().enumerate() {
        let q = query(&[("loaders", json!(loaders).to_string()), ("game_versions", json!([gv]).to_string())]);
        let vs = get(&format!("{MODRINTH}/project/{}/version?{q}", enc(&sd.pid))).unwrap_or(Value::Null);
        let cur = list(&vs).iter().find(|v| list(&v["files"]).iter().any(|f| f["filename"] == sd.file.as_str()));
        sd.cur_date = cur.map(|c| text(&c["date_published"])).unwrap_or_default();
        sd.cur_ver = Some(jar_meta(&folder.join(&sd.file)).version).filter(|v| !v.is_empty()).unwrap_or_else(|| cur.map(|c| text(&c["version_number"])).unwrap_or_default());
        sd.deps = dependents(folder, if sd.on { &on } else { &a_id });
        for v in list(&vs) {
            let Some(f) = primary_file(v) else { continue };
            if f["filename"] == sd.file.as_str() || cur.is_some_and(|c| std::ptr::eq(c, v)) || (sd.on && guess_version(v, gv).is_some_and(|g| !ok_for(pr, &g))) {
                continue;
            }
            let up = sd.cur_date.is_empty() || v["date_published"].as_str().unwrap_or("") > sd.cur_date.as_str();
            options.push((i, v.clone(), f, up));
        }
    }
    // newer first; then moving back: the mod fewer others need, by the smallest step
    options.sort_by_cached_key(|(i, v, _, up)| {
        let s = &sides[*i];
        let back = if *up { (0, false) } else { (s.deps, s.on) };
        (!*up, back, v["version_type"] != "release", std::cmp::Reverse(text(&v["date_published"])))
    });
    for (i, v, f, up) in options.iter().take(CLASH_TRIES) {
        let sd = &sides[*i];
        let file = text(&f["filename"]);
        let cand = tmp.join(&file);
        if download(f["url"].as_str().unwrap_or(""), &cand, f["hashes"]["sha1"].as_str()).is_err() {
            continue;
        }
        let meta = jar_meta(&cand);
        let vnum = text(&v["version_number"]);
        let (cver, fits) = if sd.on {
            let c = meta.ids.iter().find(|x| x.0 == on).map(|x| x.1.clone()).unwrap_or(vnum);
            let ok = ok_for(pr, &c);
            (c, ok)
        } else {
            (if meta.version.is_empty() { vnum } else { meta.version.clone() }, rule_kept(&meta, &on, &text(&pr["have"]), gv))
        };
        if !fits {
            let _ = fs::remove_file(&cand);
            continue;
        }
        // swap it in for real, check everything, and undo if anything new goes wrong
        let (old, parked, placed) = (folder.join(&sd.file), folder.join(format!("{}.modhub-trial", sd.file)), folder.join(&file));
        if fs::rename(&old, &parked).is_err() {
            continue;
        }
        if fs::copy(&cand, &placed).is_err() {
            let _ = fs::remove_file(&placed);
            let _ = fs::rename(&parked, &old);
            continue;
        }
        let after: BTreeSet<Key> = check_mods(folder, gv, loader).iter().map(about).collect();
        if after.contains(&this) || after.difference(&baseline).next().is_some() {
            let _ = fs::remove_file(&placed);
            let _ = fs::rename(&parked, &old);
            job.log(format!("  {} {} would cause other problems, so not that one", sd.name, show(&cver)));
            continue;
        }
        let _ = fs::remove_file(&parked);
        if let (true, Some(k)) = (managed, &sd.key) {
            manifest.insert(k.clone(), json!(file));
        }
        let beta = if v["version_type"] == "release" { String::new() } else { format!(" ({})", text(&v["version_type"])) };
        let other = sides.iter().find(|x| x.on != sd.on);
        let other_name = if sd.on { &name_a } else { &name_b };
        let pin = if *up {
            v["date_published"].clone()
        } else {
            let d = other.map(|o| o.cur_date.clone()).filter(|d| !d.is_empty()).unwrap_or_else(now_iso);
            json!({"until": v["date_published"], "partner": other.map(|o| &o.pid), "partner_date": d,
                   "why": format!("{} {} is the newest version that works with {other_name}", sd.name, show(&cver))})
        };
        {
            let mut c = cfg();
            if !c.0["pins"].is_object() {
                c.0["pins"] = json!({});
            }
            c.0["pins"][format!("{}|{gv}|{loader}", sd.pid)] = pin;
            let _ = c.save();
        }
        let fix = if *up {
            format!("Updated {} from {} to {}{beta}, which works with {other_name}.", sd.name, show(&sd.cur_ver), show(&cver))
        } else {
            format!("Moved {} back from {} to {}{beta}, the newest version that works with {other_name}. ModHub keeps it there until {other_name} gets an update.",
                    sd.name, show(&sd.cur_ver), show(&cver))
        };
        job.log(format!("  fixed: {fix}"));
        job.changed(&sd.name);
        pr["status"] = json!("fixed");
        pr["fix"] = json!(fix);
        pr["changed"] = json!(sd.name);
        pr["direction"] = json!(if *up { "up" } else { "down" });
        return;
    }
    job.log(format!("  no versions of {name_a} and {name_b} for {gv} work together"));
}

fn fixed(job: &Job, pr: &mut Value, fix: String, name: &str) {
    job.log(format!("  fixed: {fix}"));
    job.changed(name);
    pr["status"] = json!("fixed");
    pr["fix"] = json!(fix);
}

fn off(folder: &Path, file: &str) -> bool {
    fs::rename(folder.join(file), folder.join(format!("{file}.disabled"))).is_ok()
}

pub fn fix_problems(job: &Job, folder: &Path, mut problems: Vec<Value>, gv: &str, loader: &str, managed: bool) -> Vec<Value> {
    let mpath = folder.join(crate::install::MANIFEST);
    let mut manifest = read_json(&mpath).and_then(|v| v.as_object().cloned()).unwrap_or_default();
    let loaders = search_loaders(loader);
    let ln = loader_name(loader);
    let later = crate::safe::leftovers(folder);
    // files ModHub put there. Anything else is the player's: say what's wrong, and let them choose
    let ours = |m: &Map<String, Value>, f: &str| !managed || m.values().any(|v| v == f) || later.iter().any(|l| l == f);
    const YOURS: &str = "You added this one yourself, so ModHub left it alone.";
    const IN_USE: &str = "The file is still in use. Close Minecraft, then press Fix problems again.";
    let Ok(tmp) = tempfile::Builder::new().prefix("modhub-fix-").tempdir() else { return problems };
    for pr in &mut problems {
        pr["status"] = json!("open");
        let name = text(&pr["mod"]);
        let key_of = |m: &Map<String, Value>, f: &str| m.iter().find(|(_, v)| *v == f).map(|x| x.0.clone());
        match pr["type"].as_str().unwrap_or("") {
            "needs_version" | "conflict" => {
                resolve_clash(job, folder, pr, gv, loader, &mut manifest, tmp.path(), managed);
                if pr["status"] == "open" && [&pr["file"], &pr["on_file"]].iter().any(|f| f.is_string() && !ours(&manifest, &text(f))) {
                    pr["tip"] = json!("One of these is a file you added yourself, so ModHub left it alone. Update it, or turn one of them off.");
                }
            }
            "duplicate" => {
                let copies: Vec<String> = list(&pr["copies"]).iter().map(text).collect();
                let keep = copies.iter().find(|c| key_of(&manifest, c).is_some()).cloned().unwrap_or_else(|| {
                    // the newest wins; the first of equals, like before
                    let mut best = 0;
                    let rank = |i: usize| (version_tuple(&text(&pr["versions"][i])), fs::metadata(folder.join(&copies[i])).and_then(|m| m.modified()).ok());
                    for i in 1..copies.len() {
                        if rank(i) > rank(best) {
                            best = i;
                        }
                    }
                    copies[best].clone()
                });
                let extra: Vec<&String> = copies.iter().filter(|c| **c != keep).collect();
                let stuck = extra.iter().filter(|c| ours(&manifest, c)).filter(|c| !off(folder, c)).count();
                if stuck > 0 {
                    pr["tip"] = json!(IN_USE);
                } else if extra.iter().any(|c| !ours(&manifest, c)) {
                    pr["tip"] = json!("You added one of these yourself, so ModHub left both. Choose which one to turn off.");
                } else {
                    fixed(job, pr, format!("Turned off the extra copy of {name}, kept {keep}."), &name);
                }
            }
            "wrong_loader" => {
                let file = text(&pr["file"]);
                if !ours(&manifest, &file) {
                    pr["tip"] = json!(YOURS);
                    continue;
                }
                job.log(format!("Looking for the {ln} version of {name}..."));
                let v = project_by_hash(&folder.join(&file)).and_then(|pid| latest_for(&pid, &loaders, gv, &Value::Null).ok().flatten());
                match v.as_ref().and_then(primary_file) {
                    Some(f) => {
                        let new = text(&f["filename"]);
                        let taken = new != file && folder.join(&new).exists() && !ours(&manifest, &new);
                        if !taken && download(f["url"].as_str().unwrap_or(""), &folder.join(&new), f["hashes"]["sha1"].as_str()).is_ok() {
                            if let (true, Some(k)) = (managed, key_of(&manifest, &file)) {
                                manifest.insert(k, json!(new));
                            }
                            if new != file && !crate::safe::remove(folder, &file) {
                                pr["tip"] = json!(IN_USE);
                                continue;
                            }
                            fixed(job, pr, format!("Swapped {name} for its {ln} version."), &name);
                        }
                    }
                    None if off(folder, &file) => fixed(job, pr, format!("Turned off {name}: there's no {ln} version of it yet."), &name),
                    None => pr["tip"] = json!(IN_USE),
                }
            }
            "missing" => {
                let on = text(&pr["on"]);
                job.log(format!("Looking for {on}, which {name} needs..."));
                let proj = get(&format!("{MODRINTH}/project/{}", enc(&on))).unwrap_or(Value::Null);
                let v = proj["id"].as_str().and_then(|id| latest_for(id, &loaders, gv, &Value::Null).ok().flatten());
                if let Some(f) = v.as_ref().and_then(primary_file) {
                    let new = text(&f["filename"]);
                    // a page with the right address can still be a different mod: look inside before adding it
                    let same = |s: &str| s.to_lowercase().replace('_', "-");
                    let cand = tmp.path().join(&new);
                    let right = safe_filename(&new).is_ok_and(|s| s == new) && download(f["url"].as_str().unwrap_or(""), &cand, f["hashes"]["sha1"].as_str()).is_ok()
                        && jar_meta(&cand).ids.iter().any(|x| same(&x.0) == same(&on));
                    if !right {
                        job.log(format!("  the mod Modrinth has under that name isn't {on}, so it wasn't added"));
                    } else if folder.join(&new).exists() && !ours(&manifest, &new) {
                        pr["tip"] = json!(YOURS);
                    } else if copy_whole(&cand, &folder.join(&new)).is_ok() {
                        if managed {
                            manifest.insert(format!("modrinth:{}", text(&proj["id"])), json!(new));
                        }
                        let title = Some(text(&proj["title"])).filter(|t| !t.is_empty()).unwrap_or(on);
                        fixed(job, pr, format!("Added {title}."), &title);
                        pr["on_name"] = json!(title);
                    }
                }
            }
            _ => {}
        }
    }
    if managed {
        let _ = write_json(&mpath, &Value::Object(manifest));
    }
    // anything still open? look again, because one fix can solve (or reveal) another
    let left = check_mods(folder, gv, loader);
    let open: BTreeSet<Key> = left.iter().map(by_file_key).collect();
    for pr in &mut problems {
        // never say it's fixed when it's still there
        if pr["status"] == "fixed" && open.contains(&by_file_key(pr)) {
            pr["status"] = json!("open");
            pr.as_object_mut().unwrap().shift_remove("fix");
        }
        if pr["status"] == "open" && !open.contains(&by_file_key(pr)) {
            pr["status"] = json!("fixed");
            if pr["fix"].is_null() {
                pr["fix"] = json!("Sorted out by another fix.");
            }
        }
    }
    let known: BTreeSet<Key> = problems.iter().map(by_file_key).collect();
    for mut x in left {
        if !known.contains(&by_file_key(&x)) {
            x["status"] = json!("open");
            problems.push(x);
        }
    }
    problems
}

/// You chose ModHub's copies over older ones you had: those are turned off, not deleted.
pub fn keep_ours(folder: &Path, gv: &str, loader: &str) -> usize {
    let m = read_json(&folder.join(crate::install::MANIFEST)).unwrap_or(Value::Null);
    let ours = |f: &Value| m.as_object().is_some_and(|m| m.values().any(|v| v == f));
    check_mods(folder, gv, loader).iter().filter(|p| p["type"] == "duplicate" && list(&p["copies"]).iter().any(ours))
        .flat_map(|p| list(&p["copies"]).iter().filter(|f| !ours(f)).map(text).collect::<Vec<_>>()).filter(|f| off(folder, f)).count()
}

pub fn check_and_fix(job: &Job, folder: &Path, gv: &str, loader: &str, managed: bool) -> Vec<Value> {
    job.log("Checking that your mods work together...");
    if managed {
        crate::safe::sweep(folder);
    }
    let mut problems = check_mods(folder, gv, loader);
    if !problems.is_empty() {
        problems = fix_problems(job, folder, problems, gv, loader, managed);
    }
    let still = problems.iter().filter(|p| p["status"] == "open").count();
    job.log(if still == 0 { "All your mods work together.".into() } else { format!("{still} problem(s) need you.") });
    problems
}

/// The loader most of these jars are made for.
pub fn guess_loader(jars: &[std::path::PathBuf]) -> Option<&'static str> {
    let mut votes: BTreeMap<&str, usize> = BTreeMap::new();
    let mut order: Vec<&'static str> = vec![];
    for j in jars {
        let Some(mut z) = fs::File::open(j).ok().and_then(|f| zip::ZipArchive::new(f).ok()) else { continue };
        for (f, l) in [("quilt.mod.json", "quilt"), ("fabric.mod.json", "fabric"), ("META-INF/neoforge.mods.toml", "neoforge"), ("META-INF/mods.toml", "forge"), ("mcmod.info", "forge")] {
            if zread(&mut z, f).is_some() {
                *votes.entry(l).or_default() += 1;
                if !order.contains(&l) {
                    order.push(l);
                }
                break;
            }
        }
    }
    let n = |l: &str| votes.get(l).copied().unwrap_or(0);
    let top = votes.values().max().copied()?;
    if n("quilt") > 0 && n("quilt") + n("fabric") >= top {
        return Some("quilt");
    }
    order.into_iter().find(|l| n(l) == top)
}

#[cfg(test)]
mod tests {
    use super::*;
    /// Answers worked out by the Python version: `parity/rules.py` writes them.
    #[test]
    fn same_answers_as_python() {
        // written by parity/rules.py, which needs the Python version next to it
        let Ok(t) = fs::read_to_string("parity/rules.jsonl") else { return eprintln!("skipped: no parity/rules.jsonl") };
        let mut n = 0;
        for l in t.lines() {
            let v: Value = serde_json::from_str(l).unwrap();
            let (ver, p) = (v[1].as_str().unwrap(), &v[2]);
            let got = match v[0].as_str().unwrap() {
                "cmp" => json!(cmp(ver, p.as_str().unwrap()) as i8),
                "fabric" => json!(fabric_satisfies(ver, p)),
                "maven" => json!(maven_satisfies(ver, p.as_str().unwrap())),
                "words" => json!(wanted_text(p, ver, false)),
                "wordsb" => json!(wanted_text(p, ver, true)),
                _ => { let (a, b) = (version_tuple(ver), version_tuple(p.as_str().unwrap())); json!(a.cmp(&b) as i8) }
            };
            assert_eq!(got, v[3], "{l}");
            n += 1;
        }
        assert!(n > 10000);
    }
}
