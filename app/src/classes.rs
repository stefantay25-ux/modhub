//! Reading what a mod's compiled code asks for, and checking that a Minecraft version really has it.
use crate::net::{download, enc, get};
use crate::{re, Res, UserError};
use serde_json::Value;
use std::collections::{BTreeSet, HashMap, HashSet};
use std::fs::File;
use std::io::{Read, Seek};
use std::path::{Path, PathBuf};

/// A member of a class: `(owner, name, descriptor)`.
pub type Member = (String, String, String);

#[derive(Default, Debug)]
pub struct Class {
    pub name: String,
    pub supers: Vec<String>,
    pub members: Vec<(String, String)>,
    pub uses_classes: BTreeSet<String>,
    pub uses: BTreeSet<Member>,
    pub strings: Vec<String>,
    /// For mixins: the classes they change, the methods they hook into, and the members they expect to find there.
    pub targets: Vec<String>,
    pub hooks: Vec<String>,
    pub shadows: Vec<(String, String)>,
    /// Members a mixin only opens up (@Accessor, @Invoker): by name.
    pub opened: Vec<String>,
    /// Members only the class itself can use.
    pub private: Vec<(String, String)>,
}

struct R<'a>(&'a [u8], usize);
impl R<'_> {
    fn n(&mut self, k: usize) -> Option<usize> {
        let s = self.0.get(self.1..self.1 + k)?;
        self.1 += k;
        Some(s.iter().fold(0, |a, b| (a << 8) | *b as usize))
    }
    fn skip(&mut self, k: usize) -> Option<()> {
        self.1 = self.1.checked_add(k)?;
        (self.1 <= self.0.len()).then_some(())
    }
}

/// The notes written on a class or member, flattened to `(note, field, value)`.
fn annotations(r: &mut R, utf: &HashMap<usize, String>) -> Option<Vec<(String, String, String)>> {
    fn note(r: &mut R, utf: &HashMap<usize, String>, out: &mut Vec<(String, String, String)>) -> Option<()> {
        let ty = utf.get(&r.n(2)?)?.clone();
        out.push((ty.clone(), String::new(), String::new()));
        for _ in 0..r.n(2)? {
            let k = utf.get(&r.n(2)?)?.clone();
            value(r, utf, &ty, &k, out)?;
        }
        Some(())
    }
    fn value(r: &mut R, utf: &HashMap<usize, String>, ty: &str, k: &str, out: &mut Vec<(String, String, String)>) -> Option<()> {
        match r.n(1)? as u8 {
            b's' | b'c' => out.push((ty.into(), k.into(), utf.get(&r.n(2)?)?.clone())),
            b'e' => r.skip(4)?,
            b'@' => note(r, utf, out)?,
            b'[' => for _ in 0..r.n(2)? { value(r, utf, ty, k, out)? },
            _ => r.skip(2)?,
        }
        Some(())
    }
    let mut out = vec![];
    for _ in 0..r.n(2)? {
        let name = utf.get(&r.n(2)?);
        let len = r.n(4)?;
        let end = r.1 + len;
        if name.is_some_and(|n| n == "RuntimeInvisibleAnnotations" || n == "RuntimeVisibleAnnotations") {
            for _ in 0..r.n(2)? {
                note(r, utf, &mut out)?;
            }
        }
        r.1 = end;
        r.skip(0)?;
    }
    Some(out)
}

pub fn parse(b: &[u8]) -> Option<Class> {
    let mut r = R(b, 0);
    if r.n(4)? != 0xCAFE_BABE {
        return None;
    }
    r.skip(4)?;
    let count = r.n(2)?;
    let mut utf: HashMap<usize, String> = HashMap::new();
    let mut one: HashMap<usize, (u8, usize, usize)> = HashMap::new();
    let mut i = 1;
    while i < count {
        let tag = r.n(1)? as u8;
        match tag {
            1 => {
                let len = r.n(2)?;
                utf.insert(i, String::from_utf8_lossy(b.get(r.1..r.1 + len)?).into_owned());
                r.skip(len)?;
            }
            3 | 4 => r.skip(4)?,
            5 | 6 => { r.skip(8)?; i += 1 }
            7 | 8 | 16 | 19 | 20 => { one.insert(i, (tag, r.n(2)?, 0)); }
            9..=12 | 17 | 18 => { one.insert(i, (tag, r.n(2)?, r.n(2)?)); }
            15 => r.skip(3)?,
            _ => return None,
        }
        i += 1;
    }
    let text = |i: usize| utf.get(&i).cloned();
    let class = |i: usize| one.get(&i).filter(|x| x.0 == 7).and_then(|x| text(x.1));
    let mut c = Class::default();
    r.skip(2)?;
    c.name = class(r.n(2)?)?;
    c.supers.extend(class(r.n(2)?));
    for _ in 0..r.n(2)? {
        c.supers.extend(class(r.n(2)?));
    }
    for _ in 0..2 {
        for _ in 0..r.n(2)? {
            let flags = r.n(2)?;
            let (n, d) = (text(r.n(2)?)?, text(r.n(2)?)?);
            let notes = annotations(&mut r, &utf)?;
            for kind in ["/gen/Accessor;", "/gen/Invoker;"] {
                if notes.iter().any(|x| x.0.ends_with(kind)) {
                    let named = notes.iter().find(|x| x.0.ends_with(kind) && x.1 == "value" && !x.2.is_empty()).map(|x| x.2.split('(').next().unwrap_or("").to_string());
                    c.opened.extend(named.or_else(|| {
                        // no name given: it's in the method's own name, like getHealth or callTick
                        // (newThing and createThing make one instead, so there's nothing to look for)
                        let m = re!(r"^(?:get|set|is|invoke|call)([A-Z].*)$").captures(&n)?;
                        let rest = m[1].to_string();
                        Some(if rest.chars().all(|c| !c.is_lowercase()) { rest } else { rest[..1].to_lowercase() + &rest[1..] })
                    }));
                }
            }
            if flags & 2 != 0 {
                c.private.push((n.clone(), d.clone()));
            }
            for (ty, key, v) in notes {
                if key == "method" {
                    c.hooks.push(v);
                } else if ty.ends_with("/mixin/Shadow;") {
                    c.shadows.push((n.clone(), d.clone()));
                }
            }
            c.members.push((n, d));
        }
    }
    for (ty, key, v) in annotations(&mut r, &utf)? {
        if ty.ends_with("/mixin/Mixin;") && (key == "value" || key == "targets") {
            c.targets.push(v.trim_start_matches('L').trim_end_matches(';').replace('.', "/"));
        }
    }
    for (tag, a, b) in one.values() {
        match tag {
            7 => c.uses_classes.extend(text(*a).map(|n| n.trim_start_matches('[').trim_start_matches('L').trim_end_matches(';').to_string())),
            9..=11 => {
                if let (Some(o), Some((12, n, d))) = (class(*a), one.get(b)) {
                    c.uses.insert((o, text(*n)?, text(*d)?));
                }
            }
            _ => {}
        }
    }
    c.strings = utf.into_values().collect();
    Some(c)
}

fn classes_in<T: Read + Seek>(z: &mut zip::ZipArchive<T>, keep: impl Fn(&str) -> bool) -> Vec<Class> {
    let names: Vec<String> = z.file_names().filter(|n| n.ends_with(".class") && keep(n)).map(String::from).collect();
    names.iter().filter_map(|n| {
        let mut b = vec![];
        z.by_name(n).ok()?.take(20_000_000).read_to_end(&mut b).ok()?;
        parse(&b)
    }).collect()
}

/// What one version of Minecraft has.
pub struct Game {
    /// Mods for older versions use stable stand-in names like class_310; newer ones use the game's own names.
    pub stand_ins: bool,
    pub classes: HashMap<String, Vec<String>>, // name -> what it extends
    pub members: HashSet<Member>,
    pub names: HashSet<(String, String)>, // (name, descriptor), wherever it lives
    pub private: HashSet<Member>,
}

fn cache(name: &str) -> PathBuf {
    crate::config::data_dir().join("game").join(name)
}

/// Fabric's list of stand-in names for a version, or the game itself where it isn't scrambled any more.
pub fn game(gv: &str) -> Res<Game> {
    let safe = crate::files::safe_filename(gv)?;
    let tiny = cache(&format!("names-{safe}.jar"));
    std::fs::create_dir_all(tiny.parent().unwrap())?;
    let url = format!("https://maven.fabricmc.net/net/fabricmc/intermediary/{0}/intermediary-{0}-v2.jar", enc(gv));
    if tiny.exists() || download(&url, &tiny, None).is_ok() {
        let mut t = String::new();
        zip::ZipArchive::new(File::open(&tiny)?).ok().and_then(|mut z| z.by_name("mappings/mappings.tiny").ok()?.read_to_string(&mut t).ok());
        if let Some(g) = from_tiny(&t).filter(|g| g.classes.len() > 1000 || cfg!(debug_assertions)) {
            return Ok(g);
        }
    }
    let jar = cache(&format!("client-{safe}.jar"));
    if !jar.exists() {
        let all = get("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")?;
        let url = crate::modrinth::list(&all["versions"]).iter().find(|v| v["id"] == gv).and_then(|v| v["url"].as_str()).ok_or(UserError(format!("Mojang doesn't list Minecraft {gv}.")))?.to_string();
        let v = get(&url)?;
        let c = &v["downloads"]["client"];
        download(c["url"].as_str().unwrap_or(""), &jar, c["sha1"].as_str())?;
    }
    let mut z = zip::ZipArchive::new(File::open(&jar)?).map_err(|_| UserError("The game file couldn't be read.".into()))?;
    let cs = classes_in(&mut z, |n| n.starts_with("net/minecraft/") || n.starts_with("com/mojang/"));
    if cs.len() < if cfg!(debug_assertions) { 1 } else { 1000 } {
        return Err(UserError(format!("ModHub can't check mods for Minecraft {gv}.")));
    }
    let mut g = Game { stand_ins: false, classes: HashMap::new(), members: HashSet::new(), names: HashSet::new(), private: HashSet::new() };
    for c in cs {
        g.private.extend(c.private.iter().map(|(n, d)| (c.name.clone(), n.clone(), d.clone())));
        for (n, d) in c.members {
            g.names.insert((n.clone(), d.clone()));
            g.members.insert((c.name.clone(), n, d));
        }
        g.classes.insert(c.name, c.supers);
    }
    Ok(g)
}

pub fn from_tiny(t: &str) -> Option<Game> {
    let mut lines = t.lines();
    if !lines.next()?.starts_with("tiny\t2") {
        return None;
    }
    let lines: Vec<&str> = lines.collect();
    let map: HashMap<&str, &str> = lines.iter().filter_map(|l| l.strip_prefix("c\t")?.split_once('\t')).collect();
    let desc = |d: &str| re!(r"L([^;]+);").replace_all(d, |c: &regex::Captures| format!("L{};", map.get(&c[1]).unwrap_or(&c.get(1).unwrap().as_str()))).into_owned();
    let mut g = Game { stand_ins: true, classes: map.values().map(|v| (v.to_string(), vec![])).collect(), members: HashSet::new(), names: HashSet::new(), private: HashSet::new() };
    for l in lines {
        let p: Vec<&str> = l.split('\t').collect();
        if p.len() >= 5 && p[0].is_empty() && (p[1] == "m" || p[1] == "f") {
            g.names.insert((p[4].into(), desc(p[2])));
        }
    }
    Some(g)
}

/// The game code a piece of text names. "Lnet/minecraft/A;tick()V" is something inside a class. A list of types, like
/// "(Lnet/minecraft/A;IILjava/lang/String;)V" or "<T:Lnet/minecraft/A;M:Ljava/lang/Object;>", names classes only:
/// what follows a class there is the next type, not something inside that class.
fn named_in(s: &str) -> Vec<(&str, Option<&str>, Option<&str>)> {
    if let Some(m) = re!(r"^L(net/minecraft/[\w/$]+);([\w$<>]+)(\([^)]*\)[\w/$;\[]+|:[\w/$;\[]+)?$").captures(s) {
        let n = m.get(2).unwrap().as_str();
        if m.get(3).is_some() || re!(r"[a-z]").is_match(n) && !n.contains(['<', '>']) { // "Lnet/minecraft/A;II" is types again
            return vec![(m.get(1).unwrap().as_str(), Some(n), m.get(3).map(|x| x.as_str()))];
        }
    }
    re!(r"L(net/minecraft/[\w/$]+);").captures_iter(s).map(|m| (m.get(1).unwrap().as_str(), None, None)).collect()
}

/// Fabric API gives some of the game's classes more to work with. Mods made for it use those as if they were the game's.
pub fn with_api(g: &mut Game, jar: &Path) {
    fn add<T: Read + Seek>(g: &mut Game, z: &mut zip::ZipArchive<T>, depth: u8) {
        let meta = { let mut t = String::new(); z.by_name("fabric.mod.json").ok().and_then(|mut f| f.read_to_string(&mut t).ok()).and_then(|_| crate::files::loose_json(&t)) }.unwrap_or(Value::Null);
        for (c, l) in meta["custom"]["loom:injected_interfaces"].as_object().into_iter().flatten() {
            let more = crate::modrinth::list(l).iter().filter_map(Value::as_str).map(|i| i.split('<').next().unwrap_or(i).to_string());
            if let Some(s) = g.classes.get_mut(c) {
                s.extend(more);
            }
        }
        // private parts of the game it opens up for every mod
        if let Some(f) = meta["accessWidener"].as_str() {
            let mut t = String::new();
            let _ = z.by_name(f).ok().and_then(|mut f| f.read_to_string(&mut t).ok());
            for l in t.lines().filter(|l| l.starts_with("transitive-")) {
                let w: Vec<&str> = l.split_whitespace().collect();
                if let [_, "method" | "field", o, n, d, ..] = w[..] {
                    g.private.remove(&(o.to_string(), n.to_string(), d.to_string()));
                }
            }
        }
        for c in classes_in(z, |_| true) {
            for (n, d) in &c.members {
                g.members.insert((c.name.clone(), n.clone(), d.clone()));
            }
            g.classes.entry(c.name).or_insert(c.supers);
        }
        if depth < 3 {
            for n in z.file_names().filter(|n| n.starts_with("META-INF/jars/") && n.ends_with(".jar")).map(String::from).collect::<Vec<_>>() {
                let mut b = vec![];
                if z.by_name(&n).is_ok_and(|f| f.take(50_000_000).read_to_end(&mut b).is_ok()) {
                    if let Ok(mut inner) = zip::ZipArchive::new(std::io::Cursor::new(b)) {
                        add(g, &mut inner, depth + 1);
                    }
                }
            }
        }
    }
    if let Some(mut z) = File::open(jar).ok().and_then(|f| zip::ZipArchive::new(f).ok()) {
        add(g, &mut z, 0);
    }
}

fn is_game(c: &str) -> bool {
    c.starts_with("net/minecraft/") || c.starts_with("com/mojang/blaze3d/")
}

/// Everything the mod uses that this Minecraft doesn't have. Empty means the check passed.
pub fn check(jar: &Path, g: &Game) -> Res<Vec<String>> {
    let mut z = zip::ZipArchive::new(File::open(jar)?).map_err(|_| UserError("That mod's file couldn't be read.".into()))?;
    let cs = classes_in(&mut z, |_| true);
    let mut bad = BTreeSet::new();
    // what the mod's own access files open up for it
    let opens: String = z.file_names().filter(|n| re!(r"(?i)\.(accesswidener|classtweaker|aw)$|accesstransformer.*\.cfg$").is_match(n)).map(String::from).collect::<Vec<_>>().iter().filter_map(|n| crate::files::zread(&mut z, n)).collect();
    // does this class, or anything it extends, have the member? Unknown parents (Java's own classes) might
    fn has(g: &Game, c: &str, n: &str, d: &str, depth: u8) -> bool {
        g.members.contains(&(c.into(), n.into(), d.into())) || depth > 20 || match g.classes.get(c) {
            Some(s) => s.iter().any(|p| if g.classes.contains_key(p) { has(g, p, n, d, depth + 1) } else { p != "java/lang/Object" || matches!(n, "hashCode" | "equals" | "toString" | "getClass" | "clone" | "finalize" | "notify" | "notifyAll" | "wait") }),
            None => true,
        }
    }
    let stand_in = |n: &str| n.starts_with("method_") || n.starts_with("field_") || n.starts_with("comp_");
    for c in &cs {
        for u in c.uses_classes.iter().filter(|u| is_game(u) && !u.starts_with("com/mojang/") || (!g.stand_ins && is_game(u))) {
            if !g.classes.contains_key(u) {
                bad.insert(u.replace('/', "."));
            }
        }
        for (o, n, d) in &c.uses {
            let ok = if g.stand_ins { !stand_in(n) || g.names.contains(&(n.clone(), d.clone())) } else { !is_game(o) || !g.classes.contains_key(o) || has(g, o, n, d, 0) };
            let hidden = !g.stand_ins && !opens.contains(n.as_str()) && g.private.contains(&(o.clone(), n.clone(), d.clone()));
            if !ok || hidden {
                bad.insert(format!("{}.{n}", o.replace('/', ".")));
            }
        }
        // a mixin's hooks and borrowed members must exist in the classes it changes
        let known: Vec<&String> = c.targets.iter().filter(|t| g.classes.contains_key(*t)).collect();
        bad.extend(c.targets.iter().filter(|t| is_game(t) && !known.contains(t)).map(|t| t.replace('/', ".")));
        if !g.stand_ins && !known.is_empty() {
            for h in &c.hooks {
                let Some(m) = re!(r"^(?:L[\w/$]+;)?([\w$]+|<init>|<clinit>)(\(.*)?$").captures(h) else { continue };
                let there = |t: &str| g.members.iter().any(|x| x.0 == t && x.1 == m[1] && m.get(2).is_none_or(|d| d.as_str() == x.2));
                if !known.iter().any(|t| there(t)) {
                    bad.insert(format!("{}.{}", known[0].replace('/', "."), &m[1]));
                }
            }
            for n in &c.opened {
                if n != "<init>" && !known.iter().any(|t| g.members.iter().any(|x| x.0 == **t && x.1 == *n)) {
                    bad.insert(format!("{}.{n}", known[0].replace('/', ".")));
                }
            }
            for (n, d) in &c.shadows {
                let n = n.trim_start_matches("shadow$");
                if !known.iter().any(|t| has(g, t, n, d, 0)) {
                    bad.insert(format!("{}.{n}", known[0].replace('/', ".")));
                }
            }
        }
        // mixins name the code they change in text: "Lnet/minecraft/class_310;method_1574()V", or "tick" on a target class
        for s in &c.strings {
            for (o, n, d) in named_in(s) {
                bad.extend(missing(g, o, n, d));
            }
            if g.stand_ins {
                for m in re!(r"^(method_\d+|field_\d+)(\([^)]*\)[\w/$;\[]+)?$").captures_iter(s) {
                    bad.extend(missing(g, "", Some(&m[1]), m.get(2).map(|x| x.as_str())));
                }
            }
        }
    }
    // the list that translates mixin targets, where a mod carries one
    for n in z.file_names().filter(|n| n.to_lowercase().contains("refmap") && n.ends_with(".json")).map(String::from).collect::<Vec<_>>() {
        let v = crate::files::zread(&mut z, &n).and_then(|t| serde_json::from_str::<Value>(&t).ok()).unwrap_or(Value::Null);
        for (_, m) in v["mappings"].as_object().into_iter().flatten() {
            for t in m.as_object().into_iter().flatten().filter_map(|x| x.1.as_str()) {
                if let Some(m) = re!(r"^(?:L(net/minecraft/[\w/$]+);)?([\w$<>]+)(\([^)]*\)[\w/$;\[]+|:[\w/$;\[]+)?$").captures(t) {
                    bad.extend(missing(g, m.get(1).map(|x| x.as_str()).unwrap_or(""), Some(&m[2]), m.get(3).map(|x| x.as_str())));
                } else if is_game(t) && !g.classes.contains_key(t) {
                    bad.insert(t.replace('/', "."));
                }
            }
        }
    }
    Ok(bad.into_iter().collect())
}

fn missing(g: &Game, owner: &str, name: Option<&str>, desc: Option<&str>) -> Option<String> {
    let show = |o: &str, n: &str| if o.is_empty() { n.to_string() } else { format!("{}.{n}", o.replace('/', ".")) };
    if !owner.is_empty() && !g.classes.contains_key(owner) {
        return Some(owner.replace('/', "."));
    }
    let n = name?;
    let d = desc.map(|d| d.trim_start_matches(':'));
    let known = if g.stand_ins {
        !(n.starts_with("method_") || n.starts_with("field_")) || match d { Some(d) => g.names.contains(&(n.into(), d.into())), None => g.names.iter().any(|x| x.0 == n) }
    } else if owner.is_empty() || n.starts_with('<') {
        true
    } else {
        // it may live in a parent class, so look at the name and shape anywhere in the game
        match d { Some(d) => g.names.contains(&(n.into(), d.into())), None => g.names.iter().any(|x| x.0 == n) }
    };
    (!known).then(|| show(owner, n))
}

#[cfg(test)]
mod tests {
    use super::named_in;
    #[test]
    fn lists_of_types_are_not_members() {
        for s in ["(Lnet/minecraft/A;IIIILjava/lang/String;)V", "(Lnet/minecraft/A;Lnet/minecraft/B;)Lnet/minecraft/C;", "Ljava/util/List<Lnet/minecraft/A;>;", "<T:Lnet/minecraft/A;M:Lnet/minecraft/B<TT;>;>Ljava/lang/Object;", "Lnet/minecraft/A;II", "Lnet/minecraft/A;"] {
            assert!(named_in(s).iter().all(|x| x.1.is_none()), "{s}: {:?}", named_in(s));
        }
        assert_eq!(named_in("Lnet/minecraft/A;tick()V"), [("net/minecraft/A", Some("tick"), Some("()V"))]);
        assert_eq!(named_in("Lnet/minecraft/A;hp:I"), [("net/minecraft/A", Some("hp"), Some(":I"))]);
        assert_eq!(named_in("Lnet/minecraft/A;tick"), [("net/minecraft/A", Some("tick"), None)]);
        assert_eq!(named_in("Lnet/minecraft/A;<init>(Lnet/minecraft/B;)V").iter().map(|x| x.1).collect::<Vec<_>>(), [Some("<init>")]);
    }
}
