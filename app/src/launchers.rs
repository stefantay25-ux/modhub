//! Every launcher and client ModHub knows: where it keeps things, and how mods get into it.
use crate::config::{launcher_path, text};
use crate::files::{home, read_json};
use crate::modrinth::list;
use serde_json::{json, Value};
use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};

/// How a launcher takes a pack.
#[derive(Clone, Copy, PartialEq)]
pub enum Way {
    /// A profile in the Minecraft Launcher's own list.
    Official,
    /// Prism Launcher and MultiMC: ModHub writes the whole instance.
    Instance,
    /// ModHub builds a .mrpack for you to import once. After that it finds the instance and changes it in place.
    Mrpack,
    /// The same with a CurseForge .zip.
    CurseZip,
    /// Mods are copied into a mods folder that's already there.
    Folder,
}

pub struct Launcher {
    pub id: &'static str,
    pub name: &'static str,
    pub desc: &'static str,
    /// Its name in Settings, under Launcher folders.
    pub path: Option<&'static str>,
    pub way: Way,
    /// Where its instances are, inside its folder.
    pub inst: &'static str,
    /// Where the game is, inside an instance.
    pub game: &'static str,
    /// How to import a pack, or where to find the mods folder. {} is Minecraft's version and loader.
    pub how: &'static str,
}
impl Launcher {
    pub fn folder(&self) -> bool {
        self.way == Way::Folder
    }
    pub fn export(&self) -> bool {
        matches!(self.way, Way::Mrpack | Way::CurseZip)
    }
    /// "the Modrinth App", but "Prism Launcher".
    pub fn the(&self) -> String {
        if self.name.ends_with(" App") || self.id == "official" { format!("the {}", self.name) } else { self.name.into() }
    }
}

const IMPORT: &str = "Builds a pack to import once. After that, ModHub updates it for you.";
pub const LAUNCHERS: &[Launcher] = &[
    Launcher { id: "official", name: "Minecraft Launcher", path: Some("official"), way: Way::Official, inst: "modhub-instances", game: "", how: "",
        desc: "Adds a new profile with its own mods folder. Fabric and Quilt are fully automatic. Forge/NeoForge need the loader installed once." },
    Launcher { id: "prism", name: "Prism Launcher", path: Some("prism"), way: Way::Instance, inst: "instances", game: "", how: "", desc: "Creates a ready-to-play instance with the right loader." },
    Launcher { id: "modrinth", name: "Modrinth App", path: Some("modrinth_app"), way: Way::Mrpack, inst: "profiles", game: "", how: "In the Modrinth App: + (Create instance) > From file, then pick it.",
        desc: "Builds a modpack file and opens it in the Modrinth App so you can import it." },
    Launcher { id: "curseforge", name: "CurseForge App", path: Some("curseforge_app"), way: Way::CurseZip, inst: "Instances", game: "", how: "In the CurseForge app: Minecraft > Create Custom Profile > Import (top right), then pick this file.",
        desc: "Builds a profile .zip. Import it with Create Custom Profile > Import." },
    Launcher { id: "lunar", name: "Lunar Client", path: Some("lunar"), way: Way::Folder, inst: "", game: "", desc: "Adds your mods to the version you play in Lunar.",
        how: "Start Minecraft {} in Lunar once, then its folder shows up here. Or open that version's settings in Lunar and press the folder icon to see where it is." },
    Launcher { id: "oneclient", name: "OneClient", path: Some("oneclient"), way: Way::Mrpack, inst: "clusters", game: "", how: "Drag the file onto OneClient's window. Or press New instance > Import > From a file.", desc: IMPORT },
    Launcher { id: "norisk", name: "NoRisk Client", path: Some("norisk"), way: Way::Mrpack, inst: "profiles", game: "", how: "Drag the file onto the NoRisk window. Or open Profiles, press Import and pick it.", desc: IMPORT },
    Launcher { id: "dawn", name: "Dawn (Feather)", path: Some("dawn"), way: Way::Mrpack, inst: "", game: "", how: "Drag the file onto Dawn's window. Or open Profiles, press Import and pick it.", desc: IMPORT },
    Launcher { id: "labymod", name: "LabyMod", path: Some("labymod"), way: Way::Folder, inst: "", game: "", desc: "Adds your mods to a modpack you made in LabyMod.",
        how: "In LabyMod's launcher, press the puzzle icon, make a modpack for Minecraft {}, then press Open Directory to see its folder." },
    Launcher { id: "multimc", name: "MultiMC", path: Some("multimc"), way: Way::Instance, inst: "instances", game: "", how: "", desc: "Creates a ready-to-play instance with the right loader." },
    Launcher { id: "atlauncher", name: "ATLauncher", path: Some("atlauncher"), way: Way::Mrpack, inst: "instances", game: "", how: "In ATLauncher: Instances > Import, then pick it.", desc: IMPORT },
    Launcher { id: "gdlauncher", name: "GDLauncher", path: Some("gdlauncher"), way: Way::Mrpack, inst: "instances", game: "instance", how: "In GDLauncher: New Instance > Import, then pick it.", desc: IMPORT },
    Launcher { id: "xmcl", name: "X Minecraft Launcher", path: Some("xmcl"), way: Way::Mrpack, inst: "instances", game: "", how: "Drag the file onto the launcher's window and say yes to importing it.", desc: IMPORT },
    Launcher { id: "hmcl", name: "HMCL", path: Some("hmcl"), way: Way::Mrpack, inst: "versions", game: "", how: "Drag the file onto HMCL's window. Or open Download > Modpacks > Install Modpack > Import from Local File.", desc: IMPORT },
    Launcher { id: "ftb", name: "FTB App", path: Some("ftb"), way: Way::Folder, inst: "instances", game: "", desc: "Adds your mods to an instance you have in the FTB App.",
        how: "In the FTB App, press Create your own and pick Minecraft {}. It shows up here once it's installed." },
    Launcher { id: "sklauncher", name: "SKlauncher", path: Some("sklauncher"), way: Way::Folder, inst: "instances", game: "", desc: "Adds your mods to an installation you made in SKlauncher.",
        how: "In SKlauncher, make an installation for Minecraft {} with Use separate instance folder ticked, and start it once. Then it shows up here." },
    Launcher { id: "technic", name: "Technic Launcher", path: Some("technic"), way: Way::Folder, inst: "modpacks", game: "", desc: "Adds your mods to a Technic pack you've installed.",
        how: "Technic only plays packs from its own website. Install one for Minecraft {} there first, then it shows up here." },
    Launcher { id: "folder", name: "Any launcher or folder", path: None, way: Way::Folder, inst: "", game: "", how: "", desc: "Copies mods into any mods folder. Works with every launcher." },
];

/// Some clients bring mods of their own. What that means for yours: always, and if your modpack has one of these.
pub fn own_mods(id: &str) -> (&'static str, &'static [&'static str], &'static str) {
    match id {
        "oneclient" => ("Your pack gets its own instance, without OneClient's own mods. Want those too? Open the instance's settings in OneClient and turn on OneClient features.", &[], ""),
        "norisk" => ("Your pack is imported without NoRisk's own mods. Want those too? Choose NoRisk Client when you import it, or later in the profile.", &[], ""),
        "lunar" => ("Lunar already comes with mods like Sodium, Iris and Fabric API on Fabric, so you don't need to add those.", &["sodium", "iris", "replaymod", "noxesium", "phosphor"],
            "Lunar already comes with {}. If Lunar says something clashes, take yours out of the modpack."),
        "dawn" => ("Dawn can add performance mods like Sodium by itself. If your pack has one of them, Dawn uses yours.", &[], ""),
        "labymod" => ("LabyMod's own features keep working next to your mods.", &["sodium", "iris"], "{} can't run together with OptiFine. If you have OptiFine turned on in LabyMod, turn it off first."),
        "ftb" | "technic" => ("These packs already have mods. If one ends up in there twice, ModHub tells you and lets you keep just one.", &[], ""),
        _ => ("", &[], ""),
    }
}

pub fn by_id(id: &str) -> Option<&'static Launcher> {
    LAUNCHERS.iter().find(|l| l.id == id)
}

/// Where each launcher keeps its things. If there's more than one place it could be, the one that's really there.
pub fn default_paths() -> Vec<(&'static str, PathBuf)> {
    let h = home();
    let env = |k: &str, or: PathBuf| std::env::var_os(k).filter(|v| !v.is_empty()).map(PathBuf::from).unwrap_or(or);
    let (win, mac) = (cfg!(windows), cfg!(target_os = "macos"));
    let base = if win { env("APPDATA", h.join("AppData").join("Roaming")) } else if mac { h.join("Library").join("Application Support") } else { env("XDG_DATA_HOME", h.join(".local").join("share")) };
    // Electron apps on Linux keep their things in .config instead
    let electron = if win || mac { base.clone() } else { env("XDG_CONFIG_HOME", h.join(".config")) };
    let local = if win { env("LOCALAPPDATA", h.join("AppData").join("Local")) } else { base.clone() };
    let flat = |app: &str, sub: &str| h.join(".var/app").join(app).join("data").join(sub);
    let first = |v: Vec<PathBuf>| v.iter().find(|p| p.is_dir()).unwrap_or(&v[0]).clone();
    let mc = if win { base.join(".minecraft") } else if mac { base.join("minecraft") } else { h.join(".minecraft") };

    let xmcl = electron.join("xmcl");
    let xroot = fs::read_to_string(xmcl.join("root")).ok().map(|t| PathBuf::from(t.trim())).filter(|p| p.is_absolute()).unwrap_or_else(|| h.join(".minecraftx"));
    let gd = base.join("gdlauncher_carbon");
    let gdata = fs::read_to_string(gd.join("runtime_path_override")).ok().map(|t| PathBuf::from(t.trim())).filter(|p| p.is_absolute()).unwrap_or_else(|| gd.join("data"));
    let norisk = if win { base.join("norisk").join("NoRiskClientV3").join("data") } else if mac { base.join("gg.norisk.NoRiskClientV3") } else { base.join("noriskclientv3") };
    // both of these can be told to keep their things somewhere else
    let moved = |file: PathBuf, key: &str| read_json(&file).map(|s| text(&s[key])).filter(|s| !s.is_empty()).map(PathBuf::from).filter(|p| p.is_absolute());
    let norisk = moved(norisk.join("launcher_config.json"), "custom_game_directory").or_else(|| moved(norisk.with_file_name("launcher_config.json"), "custom_game_directory")).unwrap_or(norisk);
    let one_old = if win { local.join("Polyfrost").join("OneClient").join("data") } else if mac { base.join("org.Polyfrost.OneClient") } else { base.join("oneclient") };
    let one = if one_old.join("settings.json").is_file() { one_old } else { base.join("Polyfrost").join("OneClient") };
    let one = moved(one.join("settings.json"), "data_dir").unwrap_or(one);
    // HMCL plays from a .minecraft next to itself
    let hmcl = ["", "HMCL", "hmcl", "Desktop", "Desktop/HMCL", "Downloads", "Downloads/HMCL", "Documents/HMCL", "Games", "Games/HMCL"].iter().map(|d| h.join(d).join(".minecraft")).find(|p| *p != mc && p.is_dir() && p.with_file_name(".hmcl").is_dir()).unwrap_or(mc.clone());
    let mut multi = if mac {
        vec![PathBuf::from("/Applications/MultiMC.app/Data"), h.join("Applications/MultiMC.app/Data")]
    } else if win {
        vec![PathBuf::from("C:\\MultiMC"), env("ProgramFiles", "C:\\Program Files".into()).join("MultiMC"), env("ProgramFiles(x86)", "C:\\Program Files (x86)".into()).join("MultiMC"), local.join("Programs").join("MultiMC")]
    } else {
        vec![base.join("multimc")]
    };
    for d in ["MultiMC", "Desktop/MultiMC", "Downloads/MultiMC", "Documents/MultiMC", "Games/MultiMC"] {
        multi.push(h.join(d));
    }
    vec![
        ("official", mc.clone()),
        ("prism", first(vec![base.join("PrismLauncher"), flat("org.prismlauncher.PrismLauncher", "PrismLauncher")])),
        ("modrinth_app", first(vec![base.join("ModrinthApp"), flat("com.modrinth.ModrinthApp", "ModrinthApp")])),
        ("curseforge_app", if mac { h.join("Documents").join("curseforge").join("minecraft") } else { h.join("curseforge").join("minecraft") }),
        ("lunar", h.join(".lunarclient")),
        ("oneclient", one),
        ("norisk", norisk),
        ("dawn", first(vec![electron.join("Dawn"), electron.join("dawn"), electron.join("Dawn Launcher"), electron.join("dawn-launcher"), electron.join("gg.dawn"), h.join(".dawn"), electron.join(".dawn"), local.join("Dawn")])),
        ("labymod", first(vec![mc.join("labymod-neo"), base.join("LabyMod"), h.join(".var/app/net.labymod.LabyMod/data")])),
        ("multimc", first(multi)),
        ("atlauncher", first(if mac { vec![PathBuf::from("/Applications/ATLauncher.app/Contents/Java"), base.join("ATLauncher"), base.join(".atlauncher")] } else { vec![base.join(if win { "ATLauncher" } else { "atlauncher" }), base.join("ATLauncher"), h.join("ATLauncher"), flat("com.atlauncher.ATLauncher", "")] })),
        ("gdlauncher", gdata),
        ("xmcl", xroot),
        ("hmcl", hmcl),
        ("ftb", if win { local.join(".ftba") } else if mac { base.join(".ftba") } else { h.join(".ftba") }),
        ("sklauncher", mc),
        ("technic", if win { base.join(".technic") } else if mac { base.join("technic") } else { h.join(".technic") }),
    ]
}

/// Whether it's on this computer. None means there's nothing to look for.
pub fn found(c: &Value, l: &Launcher) -> Option<bool> {
    let p = launcher_path(c, l.path?);
    let own = !text(&c["paths"][l.path?]).is_empty();
    let h = home();
    Some(match l.id {
        // these two share the Minecraft Launcher's folder, so look for something of their own
        "hmcl" => p.is_dir() && (own || hmcl_home().is_dir()),
        "sklauncher" => p.is_dir() && (own || p.join("sklauncher").exists() || p.join("sklauncher-fx.jar").exists() || p.join("sklauncher.properties").exists() || p.with_file_name("sklauncher").is_dir() || h.join(".sklauncher").is_dir()),
        "multimc" => p.join("multimc.cfg").is_file() || p.join("instances").is_dir(),
        "prism" if own => p.join("prismlauncher.cfg").is_file() || p.join("instances").is_dir(),
        _ => p.exists(),
    })
}

fn hmcl_home() -> PathBuf {
    let h = home();
    if cfg!(windows) {
        std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or(h).join(".hmcl")
    } else if cfg!(target_os = "macos") {
        h.join("Library/Application Support/hmcl")
    } else {
        std::env::var_os("XDG_DATA_HOME").filter(|v| !v.is_empty()).map(PathBuf::from).unwrap_or_else(|| h.join(".local/share")).join("hmcl")
    }
}

fn dirs(p: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = fs::read_dir(p).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect();
    v.sort();
    v
}

/// The folder Prism Launcher and MultiMC keep their instances in.
pub fn mmc_root(base: &Path, id: &str) -> PathBuf {
    let cfg = base.join(if id == "prism" { "prismlauncher.cfg" } else { "multimc.cfg" });
    let t = fs::read(cfg).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
    let d = t.lines().find_map(|l| l.strip_prefix("InstanceDir=")).map(str::trim).filter(|s| !s.is_empty()).unwrap_or("instances");
    base.join(d) // an absolute folder replaces the base
}

/// Every game folder in a launcher, with the name it goes by.
pub fn games(c: &Value, l: &Launcher) -> Vec<(String, PathBuf)> {
    let Some(key) = l.path else { return vec![] };
    let base = launcher_path(c, key);
    let last = |p: &Path| p.file_name().unwrap_or_default().to_string_lossy().into_owned();
    match l.id {
        "prism" | "multimc" => dirs(&mmc_root(&base, l.id)).into_iter().filter_map(|d| {
            let t = fs::read(d.join("instance.cfg")).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
            let name = t.lines().find_map(|l| l.strip_prefix("name=")).map(|s| s.trim().to_string()).filter(|s| !s.is_empty()).unwrap_or(last(&d));
            [".minecraft", "minecraft"].iter().map(|s| d.join(s)).find(|p| p.is_dir()).map(|g| (name, g))
        }).collect(),
        "lunar" => {
            // profiles/1.21/mods/fabric-1.21.11
            let root = base.join("profiles");
            deep_mods(&root, 3).into_iter().map(|m| (m.strip_prefix(&root).unwrap().iter().map(|x| x.to_string_lossy()).filter(|x| *x != "mods").collect::<Vec<_>>().join(" "), m)).collect()
        }
        "dawn" | "labymod" => deep_mods(&base, 5).into_iter().filter_map(|m| Some((m.parent()?.strip_prefix(&base).ok()?.iter().map(|x| x.to_string_lossy()).collect::<Vec<_>>().join(" "), m.parent()?.to_path_buf()))).collect(),
        _ => {
            let mut roots = vec![base.join(l.inst)];
            if l.id == "hmcl" {
                roots.extend(default_paths().into_iter().find(|p| p.0 == "official").map(|p| p.1.join("versions")));
                roots.push(base.join(".minecraft/versions")); // HMCL's own folder was chosen in Settings
                let d = read_json(&hmcl_home().join("config/user-game-directories.json")).unwrap_or(Value::Null);
                roots.extend(list(&d["directories"]).iter().map(|x| PathBuf::from(text(&x["path"])).join("versions")).filter(|p| p.is_absolute()));
            }
            if l.id == "ftb" {
                let own = read_json(&base.join("storage/settings.json")).map(|s| text(&s["instanceLocation"])).filter(|s| !s.is_empty()).map(PathBuf::from).filter(|p| p.is_absolute());
                roots.extend(own);
            }
            let mut seen = HashSet::new();
            let mut out: Vec<(String, PathBuf)> = vec![];
            for d in roots.iter().flat_map(|r| dirs(r)) {
                let g = if l.game.is_empty() { d.clone() } else { d.join(l.game) };
                if g.is_dir() && seen.insert(g.canonicalize().unwrap_or(g.clone())) {
                    let meta = ["instance.json", ".instance.json"].iter().find_map(|f| read_json(&d.join(f))).unwrap_or(Value::Null);
                    let name = [&meta["name"], &meta["launcher"]["name"]].into_iter().find_map(|v| v.as_str()).filter(|s| !s.trim().is_empty()).map(String::from).unwrap_or(last(&d));
                    out.push((name, g));
                }
            }
            if l.id == "sklauncher" {
                out.insert(0, ("Shared by every installation".into(), base));
            }
            out
        }
    }
}

/// Folders that hold mods, or could: `mods` itself, or one per version and loader inside it.
fn deep_mods(root: &Path, deep: usize) -> Vec<PathBuf> {
    let mut out = vec![];
    for d in dirs(root) {
        let n = d.file_name().unwrap_or_default().to_string_lossy().to_lowercase();
        if n == "mods" {
            let inner: Vec<PathBuf> = dirs(&d).into_iter().filter(|x| {
                let n = x.file_name().unwrap_or_default().to_string_lossy().to_lowercase();
                crate::LOADERS.iter().any(|l| n.starts_with(l)) && n.contains('.')
            }).collect();
            if inner.is_empty() { out.push(d) } else { out.extend(inner) }
        } else if deep > 1 && !n.starts_with('.') && !matches!(n.as_str(), "saves" | "assets" | "libraries" | "logs" | "cache" | "resourcepacks" | "shaderpacks" | "config" | "node_modules") {
            out.extend(deep_mods(&d, deep - 1));
        }
    }
    out
}

/// The Minecraft version and loader an instance is for, as its launcher wrote it down.
pub fn made_for(game: &Path) -> (String, String) {
    let loader = |t: &str| {
        let t = t.to_lowercase();
        ["neoforge", "forge", "fabric", "quilt"].iter().find(|l| t.contains(**l)).map(|l| l.to_string()).unwrap_or_default()
    };
    for up in [Some(game), game.parent()].into_iter().flatten() {
        if let Some(d) = read_json(&up.join("mmc-pack.json")) {
            let has = |u: &str| list(&d["components"]).iter().find(|c| c["uid"] == u).map(|c| text(&c["version"]));
            if let Some(v) = has("net.minecraft") {
                let l = [("net.neoforged", "neoforge"), ("net.minecraftforge", "forge"), ("net.fabricmc.fabric-loader", "fabric"), ("org.quiltmc.quilt-loader", "quilt")].iter().find(|(u, _)| has(u).is_some()).map(|x| x.1).unwrap_or("");
                return (v, l.into());
            }
        }
        if let Some(d) = read_json(&up.join(".instance.json")) {
            if d["mc_version"].is_string() {
                return (text(&d["mc_version"]), loader(&text(&d["mc_loader"])));
            }
        }
        if let Some(d) = read_json(&up.join("instance.json")) {
            let rel = &d["game_configuration"]["version"]; // GDLauncher
            if rel["release"].is_string() {
                return (text(&rel["release"]), list(&rel["modloaders"]).first().map(|m| loader(&text(&m["type"]))).unwrap_or_default());
            }
            if d["runtime"]["minecraft"].is_string() { // X Minecraft Launcher
                let r = &d["runtime"];
                let l = [("neoForged", "neoforge"), ("forge", "forge"), ("fabricLoader", "fabric"), ("quiltLoader", "quilt")].iter().find(|(k, _)| !text(&r[*k]).is_empty()).map(|x| x.1).unwrap_or("");
                return (text(&r["minecraft"]), l.into());
            }
            if d["mcVersion"].is_string() { // FTB
                return (text(&d["mcVersion"]), loader(&text(&d["modLoader"])));
            }
            if d["launcher"].is_object() && d["id"].is_string() { // ATLauncher
                return (text(&d["id"]), loader(&text(&d["launcher"]["loaderVersion"]["type"])));
            }
        }
        if let Some(d) = read_json(&up.join("profile.json")) {
            if let Some(v) = d["game_version"].as_str().or(d["metadata"]["game_version"].as_str()) {
                return (v.into(), loader(&text(&d["loader"])));
            }
        }
    }
    // HMCL keeps the version file next to the game, named after the folder
    if let Some(d) = game.file_name().and_then(|n| read_json(&game.join(format!("{}.json", n.to_string_lossy())))) {
        let p = list(&d["patches"]);
        if let Some(v) = p.iter().find(|x| x["id"] == "game").map(|x| text(&x["version"])) {
            return (v, p.iter().find_map(|x| Some(loader(&text(&x["id"]))).filter(|l| !l.is_empty())).unwrap_or_default());
        }
    }
    (String::new(), String::new())
}

/// Mods folders already in a launcher, the ones for this Minecraft first.
pub fn folders(c: &Value, id: &str, gv: &str, loader: &str) -> Vec<Value> {
    let Some(l) = by_id(id).filter(|l| l.folder()) else { return vec![] };
    let mut out: Vec<Value> = games(c, l).into_iter().map(|(name, g)| {
        // Lunar's folders are the mods folders themselves
        let inner = g.parent().and_then(Path::file_name).is_some_and(|n| n.eq_ignore_ascii_case("mods")) || g.file_name().is_some_and(|n| n.eq_ignore_ascii_case("mods"));
        let mods = if inner { g.clone() } else { g.join("mods") };
        let (mut v, mut lo) = made_for(&g);
        let near = name.to_lowercase();
        if v.is_empty() {
            v = crate::library::mc_versions_in(&near).pop().unwrap_or_default();
        }
        if lo.is_empty() {
            lo = ["neoforge", "forge", "fabric", "quilt"].iter().find(|x| near.contains(**x)).map(|x| x.to_string()).unwrap_or_default();
        }
        let fits = v == gv && (lo.is_empty() || lo == loader);
        json!({"name": name, "path": mods, "version": v, "loader": lo, "fits": fits, "count": crate::compat::jars_in(&mods).len()})
    }).collect();
    out.sort_by_key(|f| (f["fits"] != true, text(&f["name"]).to_lowercase()));
    out.truncate(40);
    out
}
