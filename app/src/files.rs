//! Small helpers for files and names.
use crate::{Res, UserError};
use regex::Regex;
use serde_json::Value;
use sha1::{Digest, Sha1};
use std::collections::BTreeSet;
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};

/// Compile a pattern once.
#[macro_export]
macro_rules! re {
    ($p:expr) => {{
        static R: std::sync::OnceLock<regex::Regex> = std::sync::OnceLock::new();
        R.get_or_init(|| regex::Regex::new($p).unwrap())
    }};
}

pub fn home() -> PathBuf {
    std::env::var_os(if cfg!(windows) { "USERPROFILE" } else { "HOME" }).map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."))
}

pub fn sha1_of(p: &Path) -> Option<String> {
    let mut f = fs::File::open(p).ok()?;
    let (mut h, mut buf) = (Sha1::new(), vec![0u8; 1 << 20]);
    loop {
        match f.read(&mut buf).ok()? {
            0 => return Some(crate::net::hex(&h.finalize())),
            n => h.update(&buf[..n]),
        }
    }
}

/// Write a file so that a crash halfway can never leave a broken one behind.
pub fn write_atomic(p: &Path, data: &[u8], private: bool) -> std::io::Result<()> {
    let dir = p.parent().unwrap_or(Path::new("."));
    fs::create_dir_all(dir)?;
    let mut tmp = tempfile::NamedTempFile::new_in(dir)?;
    std::io::Write::write_all(&mut tmp, data)?;
    tmp.as_file().sync_all()?;
    if !private {
        readable(tmp.path());
    }
    tmp.persist(p).map_err(|e| e.error)?;
    Ok(())
}

/// Copy a file so that the new one appears whole, as a file of its own. (Writing over the old one would also change
/// the time machine's copy, which can be the very same file on disk.)
pub fn copy_whole(from: &Path, to: &Path) -> std::io::Result<()> {
    let dir = to.parent().unwrap_or(Path::new("."));
    fs::create_dir_all(dir)?;
    let mut tmp = tempfile::NamedTempFile::new_in(dir)?;
    std::io::copy(&mut fs::File::open(from)?, &mut tmp)?;
    readable(tmp.path());
    tmp.persist(to).map_err(|e| e.error)?;
    Ok(())
}

/// Temporary files start out private; ones that end up in a game folder should look like any other file.
pub fn readable(_p: &Path) {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = fs::set_permissions(_p, fs::Permissions::from_mode(0o644));
    }
}

pub fn read_json(p: &Path) -> Option<Value> {
    serde_json::from_str(&fs::read_to_string(p).ok()?).ok()
}

pub fn write_json(p: &Path, v: &Value) -> std::io::Result<()> {
    write_atomic(p, serde_json::to_string_pretty(v).unwrap().as_bytes(), false)
}

/// A file name from the internet, safe to write into a mods folder: no folders, no tricks.
pub fn safe_filename(name: &str) -> Res<String> {
    let base = name.replace('\\', "/").rsplit('/').next().unwrap_or("").trim().to_string();
    let bad = base.is_empty() || base.starts_with('.') || base.chars().any(|c| (c as u32) < 32 || "<>:\"|?*".contains(c)) || base.chars().count() > 200;
    if bad {
        return Err(UserError(format!("Skipped a file with an unsafe name: '{}'", name.chars().take(80).collect::<String>())));
    }
    Ok(base)
}

pub fn safe_name(name: &str) -> String {
    let s: String = name.chars().filter(|c| (*c as u32) >= 32 && !"<>:\"/\\|?*".contains(*c)).collect();
    let s = s.trim().trim_end_matches('.').to_string();
    if s.is_empty() { "ModHub".into() } else { s }
}

/// `~`, `$NAME` and `%NAME%` in a folder someone typed.
pub fn expand(p: &str) -> PathBuf {
    let p = p.trim().trim_matches('"');
    let p = match p.strip_prefix('~') {
        Some(r) if r.is_empty() || r.starts_with(['/', '\\']) => format!("{}{r}", home().display()),
        _ => p.to_string(),
    };
    let sub = |re: &Regex, s: String| re.replace_all(&s, |c: &regex::Captures| std::env::var(&c[1]).unwrap_or_else(|_| c[0].to_string())).into_owned();
    let p = sub(re!(r"\$\{?(\w+)\}?"), p);
    PathBuf::from(if cfg!(windows) { sub(re!(r"%(\w+)%"), p) } else { p })
}

pub fn zread(z: &mut zip::ZipArchive<fs::File>, name: &str) -> Option<String> {
    let f = z.by_name(name).ok()?;
    if f.size() > 32_000_000 {
        return None;
    }
    let mut b = Vec::new();
    f.take(32_000_001).read_to_end(&mut b).ok()?;
    Some(String::from_utf8_lossy(&b).into_owned())
}

/// Some mods put raw line breaks inside their JSON text. Minecraft's loaders accept that, so ModHub does too.
pub fn loose_json(s: &str) -> Option<Value> {
    if let Ok(v) = serde_json::from_str(s) {
        return Some(v);
    }
    let (mut out, mut inside, mut esc) = (String::with_capacity(s.len()), false, false);
    for c in s.chars() {
        if inside && (c as u32) < 32 {
            out.push_str(&format!("\\u{:04x}", c as u32));
            esc = false;
            continue;
        }
        if inside && !esc && c == '"' {
            inside = false;
        } else if !inside && c == '"' {
            inside = true;
        }
        esc = inside && c == '\\' && !esc;
        out.push(c);
    }
    serde_json::from_str(&out).ok()
}

/// The parts of a Forge or NeoForge `mods.toml` that ModHub needs. Read properly first; a file that isn't quite valid is
/// read block by block instead.
#[derive(Default, Debug)]
pub struct ModsToml {
    /// id, version, name
    pub mods: Vec<(String, String, String)>,
    /// needs, version range, kind ("required", "optional", "incompatible", ...)
    pub deps: Vec<(String, String, String)>,
}
pub fn mods_toml(t: &str) -> ModsToml {
    use toml_edit::{Item, TableLike};
    let mut out = ModsToml::default();
    let s = |t: &dyn TableLike, k: &str| t.get(k).and_then(Item::as_str).unwrap_or("").trim().to_string();
    let kind = |typ: String, must: bool| if typ.is_empty() { if must { "required" } else { "optional" }.to_string() } else { typ.to_lowercase() };
    fn tables(i: &Item) -> Vec<&dyn TableLike> {
        if let Some(a) = i.as_array_of_tables() {
            a.iter().map(|t| t as &dyn TableLike).collect()
        } else if let Some(a) = i.as_array() {
            a.iter().filter_map(|v| v.as_inline_table().map(|t| t as &dyn TableLike)).collect()
        } else {
            vec![]
        }
    }
    if let Ok(d) = t.trim_start_matches('\u{feff}').parse::<toml_edit::DocumentMut>() {
        for m in d.get("mods").map(tables).unwrap_or_default() {
            let id = s(m, "modId");
            if !id.is_empty() {
                out.mods.push((id, s(m, "version"), s(m, "displayName")));
            }
        }
        for (_, l) in d.get("dependencies").and_then(Item::as_table_like).into_iter().flat_map(|t| t.iter()) {
            for x in tables(l) {
                let on = s(x, "modId");
                if !on.is_empty() {
                    out.deps.push((on, s(x, "versionRange"), kind(s(x, "type"), x.get("mandatory").and_then(Item::as_bool) != Some(false))));
                }
            }
        }
        if !out.mods.is_empty() {
            return out;
        }
    }
    let mut out = ModsToml::default();
    let val = |b: &str, k: &str| Regex::new(&format!(r#"(?m)^\s*{k}\s*=\s*["']([^"']*)["']"#)).unwrap().captures(b).map(|c| c[1].trim().to_string()).unwrap_or_default();
    // each block runs from its [[heading]] to the next one
    let heads: Vec<(usize, usize, String)> = re!(r"(?m)^\s*\[\[?\s*([^\]\n]+?)\s*\]\]?[^\n]*$").captures_iter(t).map(|c| { let m = c.get(0).unwrap(); (m.start(), m.end(), c[1].to_string()) }).collect();
    for (i, (_, from, head)) in heads.iter().enumerate() {
        let b = &t[*from..heads.get(i + 1).map(|h| h.0).unwrap_or(t.len())];
        let id = val(b, "modId");
        if id.is_empty() {
            continue;
        }
        if head == "mods" {
            out.mods.push((id, val(b, "version"), val(b, "displayName")));
        } else if head.starts_with("dependencies") {
            out.deps.push((id, val(b, "versionRange"), kind(val(b, "type"), !re!(r"(?m)^\s*mandatory\s*=\s*false").is_match(b))));
        }
    }
    out
}

/// What Forge mods for Minecraft 1.12.2 and older say about themselves.
pub fn mcmod(t: &str) -> Option<Value> {
    let v = loose_json(t)?;
    let l = if v.is_array() { &v } else { &v["modList"] };
    l.as_array()?.iter().find(|m| m["modid"].as_str().is_some_and(|i| !i.is_empty())).cloned()
}

/// The in-game id a jar goes by, for each loader it's made for: how the same mod from two places is spotted.
pub fn read_mod_ids(jar: &Path) -> BTreeSet<String> {
    let mut ids = BTreeSet::new();
    let Some(mut z) = fs::File::open(jar).ok().and_then(|f| zip::ZipArchive::new(f).ok()) else { return ids };
    if let Some(id) = zread(&mut z, "fabric.mod.json").and_then(|t| loose_json(&t)).and_then(|v| v["id"].as_str().map(String::from)) {
        ids.insert(id);
    }
    if let Some(id) = zread(&mut z, "quilt.mod.json").and_then(|t| loose_json(&t)).and_then(|v| v["quilt_loader"]["id"].as_str().map(String::from)) {
        ids.insert(id);
    }
    for toml in ["META-INF/neoforge.mods.toml", "META-INF/mods.toml"] {
        if let Some(t) = zread(&mut z, toml) {
            // only the mod itself: every Forge mod also lists "forge" and "minecraft" as things it needs
            ids.extend(mods_toml(&t).mods.into_iter().next().map(|m| m.0));
            break;
        }
    }
    if ids.is_empty() {
        ids.extend(zread(&mut z, "mcmod.info").and_then(|t| mcmod(&t)).and_then(|m| m["modid"].as_str().map(String::from)));
    }
    ids
}

pub fn open_path(p: &Path) -> bool {
    let cmd = if cfg!(windows) { "explorer" } else if cfg!(target_os = "macos") { "open" } else { "xdg-open" };
    std::process::Command::new(cmd).arg(p).spawn().is_ok()
}

/// Open a web address in the person's browser.
pub fn open_url(url: &str) {
    let mut c = if cfg!(windows) {
        let mut c = std::process::Command::new("rundll32");
        c.arg("url.dll,FileProtocolHandler");
        c
    } else {
        std::process::Command::new(if cfg!(target_os = "macos") { "open" } else { "xdg-open" })
    };
    let _ = c.arg(url).spawn();
}

pub fn copy_dir(from: &Path, to: &Path) -> std::io::Result<()> {
    fs::create_dir_all(to)?;
    for e in fs::read_dir(from)? {
        let e = e?;
        let t = e.file_type()?;
        if t.is_dir() {
            copy_dir(&e.path(), &to.join(e.file_name()))?;
        } else if t.is_file() {
            fs::copy(e.path(), to.join(e.file_name()))?;
        }
    }
    Ok(())
}

pub fn now_iso() -> String {
    chrono::Utc::now().format("%Y-%m-%dT%H:%M:%S.000Z").to_string()
}

/// Is this program installed? Returns true if it's somewhere on the PATH.
pub fn which(name: &str) -> bool {
    find_program(name).is_some()
}
pub fn find_program(name: &str) -> Option<PathBuf> {
    let ext: &[&str] = if cfg!(windows) { &["exe", "cmd", "bat"] } else { &[""] };
    std::env::split_paths(&std::env::var_os("PATH")?).flat_map(|d| ext.iter().map(move |e| if e.is_empty() { d.join(name) } else { d.join(format!("{name}.{e}")) })).find(|p| p.is_file())
}

/// Run something on Windows without a black window flashing up.
pub fn quiet(c: &mut std::process::Command) -> &mut std::process::Command {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        c.creation_flags(0x0800_0000);
    }
    c
}
