//! ModHub as an app: its own window, shortcuts, updating itself, uninstalling, its log, and developer options.
use crate::config::{cfg, data_dir, text};
use crate::files::*;
use crate::jobs::Job;
use crate::modrinth::list;
use crate::net::{download, get};
use crate::{err, re, share, version_tuple, Res, UserError, APP_NAME, APP_VERSION, REPO};
use serde_json::{json, Value};
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

pub static NATIVE: AtomicBool = AtomicBool::new(false);
pub static IN_WINDOW: AtomicBool = AtomicBool::new(false);
/// This is only the small window that waits for an older ModHub to close.
pub static WAITING: AtomicBool = AtomicBool::new(false);
static BROWSER: std::sync::atomic::AtomicU32 = std::sync::atomic::AtomicU32::new(0);
pub static MY_PORT: std::sync::atomic::AtomicU16 = std::sync::atomic::AtomicU16::new(0);
/// The note that says where ModHub is, if it's this copy it points to.
fn forget_port() {
    let p = data_dir().join("port");
    let mine = MY_PORT.load(Ordering::SeqCst);
    if mine != 0 && fs::read_to_string(&p).is_ok_and(|t| t.trim() == mine.to_string()) {
        let _ = fs::remove_file(p);
    }
}

// ---- log ----

pub fn log(s: &str) {
    println!("{s}");
    static F: Mutex<Option<fs::File>> = Mutex::new(None);
    let mut f = F.lock().unwrap_or_else(|e| e.into_inner());
    if f.is_none() {
        let p = data_dir().join("modhub.log");
        let _ = fs::create_dir_all(data_dir());
        if fs::metadata(&p).is_ok_and(|m| m.len() > 2_000_000) {
            let _ = fs::rename(&p, p.with_extension("old.log"));
        }
        *f = fs::OpenOptions::new().create(true).append(true).open(p).ok();
    }
    if let Some(f) = f.as_mut() {
        let _ = writeln!(f, "{} {s}", chrono::Local::now().format("%Y-%m-%d %H:%M:%S"));
    }
}
pub fn tail(n: usize) -> String {
    let t = fs::read(data_dir().join("modhub.log")).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
    let l: Vec<&str> = t.lines().collect();
    l[l.len().saturating_sub(n)..].join("\n")
}

// ---- window ----

/// A Chrome-like browser that can show ModHub in a window of its own.
fn browser() -> Option<PathBuf> {
    let mut c: Vec<PathBuf> = vec![];
    if cfg!(windows) {
        for r in ["PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"].iter().filter_map(std::env::var_os) {
            c.extend([r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"].iter().map(|p| PathBuf::from(&r).join(p)));
        }
    } else if cfg!(target_os = "macos") {
        for a in ["Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium"] {
            c.push(format!("/Applications/{a}.app/Contents/MacOS/{a}").into());
        }
    } else {
        c.extend(["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "microsoft-edge-stable", "brave-browser"].iter().filter_map(|n| find_program(n)));
    }
    c.into_iter().find(|p| p.exists())
}
/// Show ModHub in a browser window, and close ModHub when that window closes. Falls back to a normal tab.
fn browser_window(url: &str) {
    if let Some(b) = browser() {
        let dir = data_dir().join(if WAITING.load(Ordering::SeqCst) { "window-wait" } else { "window" });
        let t = Instant::now();
        let got = Command::new(b).args([&format!("--app={url}"), &format!("--user-data-dir={}", dir.display()), "--window-size=1280,880", "--no-first-run", "--no-default-browser-check", "--disable-features=Translate,MediaRouter", "--disable-sync"])
            .stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).spawn();
        if let Ok(mut c) = got {
            IN_WINDOW.store(true, Ordering::SeqCst);
            BROWSER.store(c.id(), Ordering::SeqCst);
            let _ = c.wait();
            // a browser that hands over to one already running ends at once: then ModHub stays until you stop it
            if t.elapsed() > Duration::from_secs(4) {
                shutdown();
            }
            IN_WINDOW.store(false, Ordering::SeqCst);
            return;
        }
    }
    open_url(url);
}

/// Shows the window and stays here until it's closed.
pub fn window(url: String) {
    #[cfg(not(target_os = "linux"))]
    if !std::env::args().any(|a| a == "--browser") {
        native(&url);
    }
    browser_window(&url);
    loop {
        std::thread::sleep(Duration::from_secs(3600));
    }
}

#[cfg(not(target_os = "linux"))]
static FOCUS: Mutex<Option<tao::event_loop::EventLoopProxy<()>>> = Mutex::new(None);

/// Closing, once everything is in place. Opening ModHub again in the meantime calls it off.
static CLOSING: AtomicBool = AtomicBool::new(false);
static RELOAD: AtomicBool = AtomicBool::new(false);
pub fn close_soon(ms: u64) {
    if !CLOSING.swap(true, Ordering::SeqCst) {
        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_millis(ms));
            if crate::safe::settle(WAIT, || CLOSING.load(Ordering::SeqCst)) {
                shutdown();
            }
        });
    }
}

/// For the log: how long it took until the window asked for its page.
pub fn page_opened() {
    static ONCE: std::sync::Once = std::sync::Once::new();
    ONCE.call_once(|| log(&format!("The page opened after {:.2}s{}", crate::started().elapsed().as_secs_f32(), if NATIVE.load(Ordering::SeqCst) { ", in ModHub's own window" } else { "" })));
}

pub fn focus() -> bool {
    if CLOSING.swap(false, Ordering::SeqCst) {
        RELOAD.store(true, Ordering::SeqCst); // the page may already say goodbye
    }
    #[cfg(not(target_os = "linux"))]
    if let Some(p) = FOCUS.lock().unwrap().as_ref() {
        return p.send_event(()).is_ok();
    }
    false
}

/// ModHub's own window, drawn by the web engine that comes with Windows and macOS. Only returns if it couldn't open.
#[cfg(not(target_os = "linux"))]
fn native(url: &str) {
    use tao::dpi::LogicalSize;
    use tao::event::{Event, WindowEvent};
    use tao::event_loop::{ControlFlow, EventLoopBuilder};
    use tao::window::{Icon, WindowBuilder};
    let el = EventLoopBuilder::<()>::with_user_event().build();
    let icon = Icon::from_rgba(crate::covers::icon_rgba(64), 64, 64).ok();
    // as big as is comfortable, but never bigger than the screen
    let room = el.primary_monitor().or_else(|| el.available_monitors().next()).map(|m| m.size().to_logical::<f64>(m.scale_factor())).filter(|s| s.width > 400.0);
    let (w, h) = room.map_or((1280.0, 880.0), |s| ((s.width * 0.94).min(1280.0), (s.height - 110.0).min(880.0)));
    let b = WindowBuilder::new().with_title(APP_NAME).with_inner_size(LogicalSize::new(w, h)).with_min_inner_size(LogicalSize::new(w.min(900.0), h.min(620.0))).with_window_icon(icon.clone());
    #[cfg(windows)]
    let b = tao::platform::windows::WindowBuilderExtWindows::with_taskbar_icon(b, icon);
    let win = match b.build(&el) {
        Ok(w) => w,
        Err(e) => return log(&format!("The window couldn't open: {e}")),
    };
    let mut ctx = wry::WebContext::new(Some(data_dir().join("webview5")));
    let home = url.split("/?").next().unwrap_or(url).to_string();
    let outside = |u: &str| if u.starts_with("https://") || u.starts_with("http://") || u.starts_with("mailto:") { open_url(u) };
    let view = wry::WebViewBuilder::new_with_web_context(&mut ctx)
        .with_url(url)
        // links to anywhere else open in your normal browser
        .with_navigation_handler(move |u: String| { let ok = u.starts_with(&home) || u.starts_with("about:") || u.starts_with("blob:"); if !ok { outside(&u) } ok })
        .with_new_window_req_handler(move |u: String, _| { outside(&u); wry::NewWindowResponse::Deny })
        .build(&win);
    let view = match view {
        Ok(v) => v,
        Err(e) => return log(&format!("The window's web engine couldn't start: {e}")),
    };
    NATIVE.store(true, Ordering::SeqCst);
    IN_WINDOW.store(true, Ordering::SeqCst);
    *FOCUS.lock().unwrap() = Some(el.create_proxy());
    let start = url.to_string();
    el.run(move |ev, _, flow| {
        *flow = ControlFlow::Wait;
        match ev {
            #[cfg(target_os = "macos")]
            Event::Opened { urls } => {
                let args: Vec<String> = urls.iter().map(|u| if u.scheme() == "file" { u.to_file_path().map(|p| p.to_string_lossy().into_owned()).unwrap_or_default() } else { u.to_string() }).collect();
                if let Some(c) = share::code_from_args(&args) {
                    share::incoming(&c);
                    let _ = view.evaluate_script("window.checkPending && checkPending(false)");
                }
                win.set_visible(true); win.set_minimized(false); win.set_focus();
            }
            #[cfg(target_os = "macos")]
            Event::Reopen { .. } => { win.set_visible(true); win.set_focus(); }
            Event::UserEvent(()) => {
                if RELOAD.swap(false, Ordering::SeqCst) {
                    let _ = view.load_url(&start);
                }
                win.set_visible(true); win.set_minimized(false); win.set_focus(); }
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => {
                // the window goes right away; ModHub itself waits until your mods are whole. Opening it again brings the window back
                win.set_visible(false);
                close_soon(0);
            }
            _ => {}
        }
    });
}

/// The longest ModHub stays around to finish putting mods in place.
pub const WAIT: Duration = Duration::from_secs(900);
pub fn shutdown() -> ! {
    crate::safe::settle(WAIT, || true);
    crate::move_in::not_running();
    forget_port();
    drop(cfg()); // let a save that's under way finish
    std::process::exit(0)
}
/// The waiting window has done its job.
pub fn close_waiting() {
    let b = BROWSER.load(Ordering::SeqCst);
    if b != 0 {
        let _ = if cfg!(windows) { quiet(Command::new("taskkill").args(["/T", "/F", "/PID", &b.to_string()])).output() } else { Command::new("kill").arg(b.to_string()).output() };
    }
}
/// Start over from the beginning, now that the older ModHub is gone.
pub fn start_again() {
    close_waiting();
    if let Ok(e) = crate::me() {
        let _ = Command::new(e).args(std::env::args().skip(1).filter(|a| a != "--after-restart")).arg("--after-restart").spawn();
    }
    std::process::exit(0)
}
pub fn restart() {
    std::thread::spawn(|| {
        std::thread::sleep(Duration::from_millis(1200));
        crate::safe::settle(WAIT, || true);
        forget_port();
        crate::move_in::not_running();
        if let Ok(e) = crate::me() {
            let _ = Command::new(e).arg("--after-restart").spawn();
        }
        shutdown()
    });
}

// ---- shortcuts ----

fn applications() -> PathBuf {
    home().join(".local/share/applications")
}
/// Shortcuts lead to a copy that won't be tidied away with your downloads.
pub fn lasting_copy() -> Res<PathBuf> {
    let me = crate::me()?;
    let l = me.to_string_lossy().to_lowercase();
    let temporary = l.contains("downloads") || me.starts_with(std::env::temp_dir()) || dirs_like(&me, "desktop");
    if cfg!(target_os = "macos") || !temporary {
        return Ok(me);
    }
    let to = install_dir().join("5").join(if cfg!(windows) { "ModHub.exe" } else { "ModHub" });
    if fs::read(&to).ok().is_some_and(|b| Some(b) == fs::read(&me).ok()) {
        return Ok(to);
    }
    fs::create_dir_all(to.parent().unwrap())?;
    let tmp = to.with_extension("copy");
    fs::copy(&me, &tmp)?;
    fs::rename(&tmp, &to)?;
    Ok(to)
}
fn dirs_like(p: &Path, n: &str) -> bool {
    p.parent().and_then(Path::file_name).is_some_and(|d| d.to_string_lossy().eq_ignore_ascii_case(n))
}
/// Where ModHub puts itself: next to the older app, which lives in the same folder.
pub fn install_dir() -> PathBuf {
    if cfg!(windows) {
        std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or(home().join(r"AppData\Local")).join("Programs").join("ModHub")
    } else {
        home().join(".local/share/ModHub")
    }
}
/// Make the shortcuts that already exist open this command. The test version's own shortcut goes away.
pub fn point_shortcuts(cmd: &[String]) -> Res<()> {
    let Some((exe, args)) = cmd.split_first() else { return Ok(()) };
    let args = args.iter().map(|a| format!("\"{a}\"")).collect::<Vec<_>>().join(" ");
    if cfg!(windows) {
        let ps = "$ws = New-Object -ComObject WScript.Shell; \
            foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'), (Join-Path $env:APPDATA 'Microsoft\\Internet Explorer\\Quick Launch\\User Pinned\\TaskBar'))) { \
            $b = Join-Path $d 'ModHub Beta Massive.lnk'; $p = Join-Path $d 'ModHub.lnk'; \
            if (Test-Path $b) { if (Test-Path $p) { Remove-Item $b } else { Move-Item $b $p } } \
            if (Test-Path $p) { $s = $ws.CreateShortcut($p); if ($s.TargetPath -like '*modhub*' -or $s.TargetPath -like '*python*') { \
            $s.TargetPath = $env:MH_TARGET; $s.Arguments = $env:MH_ARGS; $s.WorkingDirectory = $env:MH_DIR; $s.IconLocation = $env:MH_ICON; $s.Save() } } }";
        let icon = if args.is_empty() { PathBuf::from(exe) } else { data_dir().join("icons").join("modhub.ico") };
        let dir = Path::new(exe).parent().unwrap_or(Path::new("")).to_path_buf();
        let o = quiet(Command::new("powershell").args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]).env("MH_TARGET", exe).env("MH_ARGS", &args).env("MH_DIR", dir).env("MH_ICON", icon)).output()?;
        if !o.status.success() {
            return err(String::from_utf8_lossy(&o.stderr).trim().chars().take(300).collect::<String>());
        }
    } else if cfg!(target_os = "linux") {
        for d in [applications(), home().join("Desktop")] {
            let (b, p) = (d.join("modhub-beta-massive.desktop"), d.join("modhub.desktop"));
            if b.exists() {
                if p.exists() { fs::remove_file(&b)? } else { fs::rename(&b, &p)? }
            }
            if let Ok(t) = fs::read_to_string(&p) {
                let run = format!("Exec=\"{exe}\"{}{args}", if args.is_empty() { "" } else { " " });
                let t: Vec<String> = t.lines().map(|l| if l.starts_with("Exec=") { run.clone() } else { l.replace("ModHub Beta Massive", "ModHub") }).collect();
                write_atomic(&p, (t.join("\n") + "\n").as_bytes(), false)?;
                #[cfg(unix)]
                fs::set_permissions(&p, std::os::unix::fs::PermissionsExt::from_mode(0o755))?;
            }
        }
    }
    Ok(())
}
pub fn shortcuts() -> Res<Value> {
    let exe = lasting_copy()?;
    if cfg!(windows) {
        let ps = "$ws = New-Object -ComObject WScript.Shell; foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) { \
            $s = $ws.CreateShortcut((Join-Path $d ($env:MH_NAME + '.lnk'))); $s.TargetPath = $env:MH_TARGET; $s.WorkingDirectory = $env:MH_DIR; $s.IconLocation = $env:MH_TARGET; \
            $s.Description = 'Install your Minecraft mods into any version'; $s.Save() }";
        let o = quiet(Command::new("powershell").args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps]).env("MH_NAME", APP_NAME).env("MH_TARGET", &exe).env("MH_DIR", exe.parent().unwrap_or(&exe))).output()?;
        if !o.status.success() {
            return err(format!("Couldn't create the shortcuts: {}", String::from_utf8_lossy(&o.stderr).trim().chars().take(300).collect::<String>()));
        }
        return Ok(json!(["your desktop", "the Start menu"]));
    }
    if cfg!(target_os = "macos") {
        return err("Drag ModHub into your Applications folder to open it from Launchpad.");
    }
    let t = format!("[Desktop Entry]\nType=Application\nName={APP_NAME}\nComment=Install your Minecraft mods into any version\nExec=\"{}\"\nIcon={}\nTerminal=false\nCategories=Game;\n", exe.display(), crate::covers::icon_file().display());
    let mut made = vec!["your app menu"];
    write_atomic(&applications().join(desktop_name()), t.as_bytes(), false)?;
    if home().join("Desktop").is_dir() {
        write_atomic(&home().join("Desktop").join(desktop_name()), t.as_bytes(), false)?;
        made.push("your desktop");
    }
    Ok(json!(made))
}
fn desktop_name() -> String {
    format!("{}.desktop", APP_NAME.to_lowercase().replace(' ', "-"))
}

// ---- uninstall: only what this copy of ModHub made ----

fn mine() -> (Vec<PathBuf>, Vec<PathBuf>) {
    let h = home();
    let mut f = vec![];
    if cfg!(windows) {
        let app = std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or(h.join(r"AppData\Roaming"));
        for d in [h.join("Desktop"), h.join("OneDrive").join("Desktop"), app.join(r"Microsoft\Windows\Start Menu\Programs")] {
            f.push(d.join(format!("{APP_NAME}.lnk")));
        }
    } else if cfg!(target_os = "linux") {
        f.extend([applications().join(desktop_name()), h.join("Desktop").join(desktop_name())]);
    }
    let ours = |p: &Path| p.file_name().is_some_and(|n| n.to_string_lossy().to_lowercase().contains("modhub"));
    f.extend(list(&cfg().0["app_copies"]).iter().map(|x| PathBuf::from(text(x))).filter(|p| ours(p) && p.is_file()));
    if let Ok(e) = crate::me() {
        if e.file_name().is_some_and(|n| n.to_string_lossy().to_lowercase().contains("modhub")) && !e.components().any(|c| c.as_os_str() == "target") {
            f.push(e);
        }
    }
    f.retain(|p| p.exists());
    let mut d = vec![data_dir()];
    if std::env::var_os("MODHUB_DATA").is_none() {
        d.push(home().join(".modhub-beta-massive"));
    }
    if !cfg!(target_os = "macos") {
        d.push(install_dir());
    } else if let Some(app) = bundle().filter(|a| ours(a)) {
        d.push(app);
        f.clear();
    }
    f.sort();
    f.dedup();
    (f, d.into_iter().filter(|p| p.exists()).collect())
}
/// What can't be downloaded again: backups of your worlds and settings, and mods you added as files.
fn only_yours() -> Vec<(&'static str, PathBuf)> {
    [("world-backups", "World backups"), ("files", "Mods you added yourself"), ("config-backups", "Mod settings from before ModHub"), ("library-backups", "Modpack lists")].into_iter()
        .map(|(d, n)| (n, data_dir().join(d))).filter(|(_, p)| { let mut v = vec![]; crate::install::walk(p, &mut v); !v.is_empty() }).collect()
}
fn kept_folder() -> PathBuf {
    let base = Some(home().join("Documents")).filter(|p| p.is_dir()).unwrap_or(home());
    (1..).map(|i| base.join(if i == 1 { "Kept from ModHub".to_string() } else { format!("Kept from ModHub {i}") })).find(|p| !p.exists()).unwrap()
}
pub fn uninstall_preview() -> Value {
    let (f, d) = mine();
    let k = only_yours();
    json!({"files": f, "folders": d, "data": data_dir(), "links": !cfg!(target_os = "macos"), "kept": k.iter().map(|x| x.0).collect::<Vec<_>>(), "kept_in": kept_folder()})
}
pub fn uninstall() -> Res<Value> {
    if !crate::safe::settle(Duration::from_secs(60), || true) {
        return err("ModHub is still putting mods in place. Try again when that's done.");
    }
    let to = kept_folder();
    for (n, p) in only_yours() {
        copy_dir(&p, &to.join(n)).map_err(|e| UserError(format!("ModHub couldn't move your {} somewhere safe, so nothing was removed. ({e})", n.to_lowercase())))?;
    }
    let (files, dirs) = mine();
    share::unregister();
    let later: Vec<PathBuf> = files.into_iter().filter(|f| fs::remove_file(f).is_err()).collect();
    if cfg!(windows) {
        let rm: Vec<String> = later.iter().map(|f| format!("del /f /q \"{}\"", f.display())).chain(dirs.iter().map(|d| format!("rmdir /s /q \"{}\"", d.display()))).collect();
        let bat = std::env::temp_dir().join(format!("remove-modhub-{}.cmd", &crate::new_id()[..8]));
        fs::write(&bat, format!("@echo off\r\nchcp 65001 >nul\r\nping 127.0.0.1 -n 5 >nul\r\n{}\r\ndel \"%~f0\"\r\n", rm.join("\r\n")))?;
        quiet(Command::new("cmd").arg("/c").arg(bat).current_dir(home())).spawn()?;
    } else {
        Command::new("sh").arg("-c").arg("sleep 3; rm -rf -- \"$@\"").arg("sh").args(later.iter().chain(&dirs)).current_dir(home()).spawn()?;
    }
    std::thread::spawn(|| { std::thread::sleep(Duration::from_millis(1200)); std::process::exit(0) });
    Ok(json!({"ok": true}))
}

// ---- updates ----

static FOUND: Mutex<Option<Value>> = Mutex::new(None);
fn asset() -> &'static str {
    if cfg!(windows) { "ModHub.exe" } else if cfg!(target_os = "macos") { if cfg!(target_arch = "aarch64") { "ModHub-mac.zip" } else { "ModHub-mac-intel.zip" } } else { "ModHub-linux.tar.gz" }
}
pub fn update_found() -> Value {
    FOUND.lock().unwrap().clone().unwrap_or(Value::Null)
}
/// Look at the newest public release. Beta builds only move to it once it's newer than they are.
pub fn check_update() -> Value {
    let mut r = json!({"at": now_iso()});
    match get(&format!("https://api.github.com/repos/{REPO}/releases/latest")) {
        Ok(v) if v["tag_name"].is_string() => {
            let ver = text(&v["tag_name"]).trim_start_matches('v').to_string();
            r["version"] = json!(ver);
            let a = list(&v["assets"]).iter().find(|a| a["name"] == asset());
            let newer = version_tuple(&ver) > version_tuple(APP_VERSION);
            r["status"] = json!(if newer { "available" } else { "up_to_date" });
            *FOUND.lock().unwrap() = a.filter(|_| newer).map(|a| json!({"version": ver, "where": "online", "url": a["browser_download_url"], "digest": a["digest"], "size": a["size"],
                "changes": [{"version": ver, "notes": text(&v["body"]).lines().filter_map(|l| l.trim().strip_prefix(['-', '*'])).map(|l| l.trim().to_string()).take(12).collect::<Vec<_>>()}]}));
        }
        Ok(_) => r["status"] = json!("up_to_date"),
        Err(_) => { r["status"] = json!("error"); r["message"] = json!("couldn't connect. Check your internet"); }
    }
    let mut c = cfg();
    c.0["update_last_check"] = r.clone();
    let _ = c.save();
    r
}
pub fn apply_update(now: bool) -> Res<Value> {
    let u = update_found();
    let url = text(&u["url"]);
    if !url.starts_with(&format!("https://github.com/{REPO}/releases/download/")) {
        return err("You're on the newest version.");
    }
    if crate::jobs::busy() {
        return err("Wait until ModHub has finished what it's doing, then try again.");
    }
    let me = crate::me()?;
    let dir = data_dir().join("updates");
    fs::create_dir_all(&dir)?;
    let file = dir.join(asset());
    download(&url, &file, None)?;
    let sum = crate::net::hex(&<sha2::Sha256 as sha2::Digest>::digest(fs::read(&file)?));
    if u["digest"].as_str() != Some(&format!("sha256:{sum}")) {
        let _ = fs::remove_file(&file);
        no_good(&u);
        return err("The download didn't match what GitHub says it should be, so ModHub didn't install it. Try again later.");
    }
    if cfg!(target_os = "macos") {
        let Some(app) = bundle() else { return err("Download the new version from ModHub's website, and put it in Applications.") };
        let out = dir.join("mac");
        let _ = fs::remove_dir_all(&out);
        let ok = Command::new("ditto").args(["-x", "-k"]).arg(&file).arg(&out).status().is_ok_and(|s| s.success());
        let new = out.join("ModHub.app");
        if !ok || !works(&new.join("Contents/MacOS/ModHub")) {
            no_good(&u);
            return err("The new version doesn't open on this Mac, so ModHub didn't install it.");
        }
        let old = dir.join("ModHub before.app");
        let _ = fs::remove_dir_all(&old);
        let mv = |a: &Path, b: &Path| fs::rename(a, b).is_ok(); // the whole app at once, or not at all
        if !mv(&app, &old) {
            return err("ModHub can't change the folder it's in. Download the new version from its website, and put it in Applications.");
        }
        if !mv(&new, &app) {
            mv(&old, &app);
            return err("The new version couldn't be put in place, so ModHub kept this one.");
        }
        return updated(&u, now);
    }
    let new = if file.extension().is_some_and(|e| e == "gz") {
        let mut a = tar::Archive::new(flate2::read::GzDecoder::new(fs::File::open(&file)?));
        let out = dir.join("ModHub.new");
        let mut ok = false;
        for e in a.entries()? {
            let mut e = e?;
            if e.path()?.file_name().is_some_and(|n| n == "ModHub" || n == "modhub") && e.header().entry_type().is_file() {
                std::io::copy(&mut e, &mut fs::File::create(&out)?)?;
                ok = true;
            }
        }
        if !ok {
            return err("The download doesn't have ModHub in it.");
        }
        out
    } else {
        file
    };
    // put the new one next to this one first, so the swap itself is quick and can be undone
    let (next, old) = (me.with_extension("new"), me.with_extension("old"));
    fs::copy(&new, &next)?;
    #[cfg(unix)]
    fs::set_permissions(&next, std::os::unix::fs::PermissionsExt::from_mode(0o755))?;
    if !works(&next) {
        let _ = fs::remove_file(&next);
        no_good(&u);
        return err("The new version doesn't open on this computer, so ModHub didn't install it.");
    }
    let _ = fs::remove_file(&old);
    fs::rename(&me, &old)?;
    if let Err(e) = fs::rename(&next, &me) {
        let _ = fs::rename(&old, &me);
        return Err(e.into());
    }
    let _ = fs::remove_file(new);
    updated(&u, now)
}
fn updated(u: &Value, now: bool) -> Res<Value> {
    {
        let mut c = cfg();
        c.0["just_updated"] = json!({"from": APP_VERSION, "to": u["version"]});
        c.save()?;
    }
    if now {
        restart();
    } else {
        *FOUND.lock().unwrap() = None;
        log(&format!("ModHub {} is in place. It opens next time.", text(&u["version"])));
    }
    Ok(json!({"version": u["version"], "restarting": now}))
}
/// This version doesn't work on this computer: not tried again by itself. The button in Settings still can.
fn no_good(u: &Value) {
    let mut c = cfg();
    c.0["update_tried"] = u["version"].clone();
    let _ = c.save();
}
/// A new version is started once, just to see that it runs here, before it replaces this one.
fn works(exe: &Path) -> bool {
    quiet(Command::new(exe).arg("--self-test")).output().is_ok_and(|o| o.status.success() && String::from_utf8_lossy(&o.stdout).contains("ModHub "))
}
/// ModHub.app, when this runs from one.
fn bundle() -> Option<PathBuf> {
    let e = crate::me().ok()?;
    e.ancestors().nth(3).filter(|a| a.extension().is_some_and(|x| x == "app")).map(Path::to_path_buf)
}
/// Automatic updates: a new version is put in place quietly, and opens the next time you start ModHub.
pub fn auto_update() {
    if check_update()["status"] != "available" || cfg().0["update_auto"] == false {
        return;
    }
    let u = update_found();
    if u.is_null() || text(&cfg().0["update_tried"]) == text(&u["version"]) || crate::jobs::busy() {
        return;
    }
    if let Err(e) = apply_update(false) {
        log(&format!("The update didn't go in: {}", e.0));
    }
}
/// Run at every start: if the last update went in but its page never came up, twice in a row, the version before comes back.
pub fn check_last_update() {
    let mut c = cfg();
    if c.0["just_updated"]["to"] != APP_VERSION || !own_backup() {
        if !c.0["update_starts"].is_null() {
            c.0.as_object_mut().unwrap().shift_remove("update_starts");
            let _ = c.save();
        }
        return;
    }
    let n = c.0["update_starts"].as_u64().unwrap_or(0) + 1;
    c.0["update_starts"] = json!(n);
    if n > 2 {
        c.0["update_tried"] = json!(APP_VERSION);
        let o = c.0.as_object_mut().unwrap();
        o.shift_remove("update_starts");
        o.shift_remove("just_updated");
    }
    let _ = c.save();
    drop(c);
    if n > 2 {
        log("This version's window didn't come up twice, so the version before is back.");
        let _ = undo_update();
        std::thread::sleep(Duration::from_secs(60));
    }
}
/// The version before the last update: next to this one, or on a Mac with ModHub's own things.
fn before() -> Option<PathBuf> {
    if cfg!(target_os = "macos") && bundle().is_some() {
        return Some(data_dir().join("updates").join("ModHub before.app")).filter(|p| p.is_dir());
    }
    crate::me().ok().map(|e| e.with_extension("old")).filter(|p| p.is_file())
}
pub fn own_backup() -> bool {
    before().is_some()
}
pub fn has_backup() -> bool {
    own_backup() || crate::move_in::can_go_back()
}
/// Going back to the version before: this one doesn't make itself at home any more.
pub static LEAVING: AtomicBool = AtomicBool::new(false);
pub fn undo_update() -> Res<Value> {
    let Some(old) = before() else {
        return if crate::move_in::can_go_back() { crate::move_in::go_back() } else { err("There's no earlier version to go back to.") };
    };
    // if ModHub also keeps a copy somewhere lasting, that's the newer one: it mustn't open instead of the one you go back to.
    // The older one makes itself at home again when it starts
    let mark = || {
        LEAVING.store(true, Ordering::SeqCst);
        let mut g = cfg();
        if g.0["five"].is_object() {
            g.0["five"]["ok"] = json!(false);
        }
        // you went back for a reason: this version isn't put in again by itself, only when you press Update
        g.0["update_tried"] = json!(APP_VERSION);
        let _ = g.save();
    };
    if let Some(app) = bundle().filter(|_| cfg!(target_os = "macos")) {
        let aside = old.with_file_name("ModHub undone.app");
        let _ = fs::remove_dir_all(&aside);
        fs::rename(&app, &aside)?;
        if let Err(e) = fs::rename(&old, &app) {
            let _ = fs::rename(&aside, &app);
            return Err(e.into());
        }
        mark();
        restart();
        return Ok(json!({"restarting": true}));
    }
    let me = crate::me()?;
    let tmp = me.with_extension("swap");
    fs::rename(&me, &tmp)?;
    if let Err(e) = fs::rename(&old, &me) {
        let _ = fs::rename(&tmp, &me);
        return Err(e.into());
    }
    let _ = fs::rename(&tmp, me.with_extension("undone"));
    mark();
    restart();
    Ok(json!({"restarting": true}))
}

// ---- developer options (only after the developer code) ----

const SALT: &str = "06fbacc3e74c6ab2b71ad339b4f2bf6b"; // only a one-way fingerprint of the code is here, never the code
const HASH: &str = "785800f460486ebdec61b52f897a6994a058e8b9e59406edd7b007c0427bb2a6";
pub fn dev_code(code: &str) -> bool {
    std::thread::sleep(Duration::from_millis(600)); // keeps guessing slow
    if code.len() > 200 {
        return false;
    }
    let salt: Vec<u8> = (0..16).map(|i| u8::from_str_radix(&SALT[i * 2..i * 2 + 2], 16).unwrap()).collect();
    let mut out = [0u8; 32];
    pbkdf2::pbkdf2_hmac::<sha2::Sha256>(code.trim().to_lowercase().as_bytes(), &salt, 300_000, &mut out);
    crate::server::same(&crate::net::hex(&out), HASH)
}
const DEV: &[(&str, bool)] = &[("stats", true), ("downloads", true), ("beta", false), ("versions", true), ("previews", true), ("announce", true), ("debug", true)];
pub fn dev_features(c: &Value) -> Value {
    Value::Object(DEV.iter().map(|(k, d)| (k.to_string(), json!(c["dev_features"][*k].as_bool().unwrap_or(*d)))).collect())
}
pub fn need(k: &str) -> Res<()> {
    let c = cfg();
    if c.0["dev_mode"] == true && dev_features(&c.0)[k] == true { Ok(()) } else { err("That developer option is off.") }
}
fn gh(method: &str, path: &str, body: Option<Value>, token: &str) -> Res<Value> {
    let mut r = ureq::request(method, &format!("https://api.github.com/{path}")).timeout(Duration::from_secs(20)).set("Accept", "application/vnd.github+json").set("User-Agent", "modhub");
    if !token.is_empty() {
        r = r.set("Authorization", &format!("Bearer {token}"));
    }
    match match body { Some(b) => r.send_json(b), None => r.call() } {
        Ok(r) => { let mut t = String::new(); r.into_reader().take(20_000_000).read_to_string(&mut t)?; Ok(serde_json::from_str(&t).unwrap_or(Value::Null)) }
        Err(ureq::Error::Status(404, _)) => Ok(Value::Null),
        Err(ureq::Error::Status(403 | 429, _)) => err("GitHub's hourly limit for checks was reached. It resets within the hour."),
        Err(ureq::Error::Status(c, _)) => err(format!("GitHub answered with error {c}.")),
        Err(_) => err("Couldn't reach GitHub right now. Try again in a minute."),
    }
}
fn token() -> String {
    text(&cfg().0["dev_github_token"])
}
fn releases() -> Res<Value> {
    static C: Mutex<Option<(Instant, Value)>> = Mutex::new(None);
    if let Some(h) = C.lock().unwrap().as_ref().filter(|h| h.0.elapsed().as_secs() < 600) {
        return Ok(h.1.clone());
    }
    let v = gh("GET", &format!("repos/{REPO}/releases?per_page=100"), None, &token())?;
    *C.lock().unwrap() = Some((Instant::now(), v.clone()));
    Ok(v)
}
fn count(r: &Value) -> u64 {
    list(&r["assets"]).iter().filter_map(|a| a["download_count"].as_u64()).sum()
}
pub fn stats() -> Res<Value> {
    need("stats")?;
    let r = releases()?;
    let l = list(&r).first().map(|r| json!({"tag": r["tag_name"], "downloads": count(r)}));
    Ok(json!({"downloads": list(&r).iter().map(count).sum::<u64>(), "latest": l, "releases": list(&r).len(), "at": now_iso()}))
}
pub fn downloads() -> Res<Value> {
    need("downloads")?;
    let r = releases()?;
    let mut total = json!({"windows": 0, "mac": 0, "linux": 0});
    let rows: Vec<Value> = list(&r).iter().map(|r| {
        let mut row = json!({"version": text(&r["tag_name"]).trim_start_matches('v'), "windows": 0, "mac": 0, "linux": 0});
        for a in list(&r["assets"]) {
            let k = match a["name"].as_str() { Some("ModHub.exe") => "windows", Some("ModHub-mac.zip" | "ModHub-mac-intel.zip") => "mac", Some("ModHub-linux.tar.gz") => "linux", _ => continue };
            let n = a["download_count"].as_u64().unwrap_or(0);
            row[k] = json!(row[k].as_u64().unwrap() + n);
            total[k] = json!(total[k].as_u64().unwrap() + n);
        }
        row
    }).collect();
    Ok(json!({"all": total.as_object().unwrap().values().filter_map(Value::as_u64).sum::<u64>(), "total": total, "versions": rows[..rows.len().min(12)]}))
}
pub fn versions() -> Res<Value> {
    need("versions")?;
    let r = releases()?;
    // the versions before 5.0 are a different app, so they can't be swapped in here
    let v: Vec<Value> = list(&r).iter().filter(|r| version_tuple(text(&r["tag_name"]).trim_start_matches('v')) >= version_tuple("5.0-beta.1")).map(|r| json!({"version": text(&r["tag_name"]).trim_start_matches('v'), "sha": r["tag_name"], "date": text(&r["published_at"]).chars().take(10).collect::<String>()})).collect();
    Ok(json!({"versions": v, "current": APP_VERSION, "pinned": false}))
}
pub fn debug(action: &str) -> Res<Value> {
    need("debug")?;
    let t = match action {
        "log" => Some(tail(400)).filter(|t| !t.is_empty()).unwrap_or("The log is empty.".into()),
        "config" => {
            let mut c = cfg().0.clone();
            // keys and tokens never leave this computer, even when you copy this to someone
            fn hide(v: &mut Value) {
                if let Some(o) = v.as_object_mut() {
                    for (k, x) in o.iter_mut() {
                        if x.is_string() && (k == "key" && x.as_str().unwrap().len() > 20 || k.contains("token")) { *x = json!("(hidden)") } else { hide(x) }
                    }
                }
            }
            hide(&mut c);
            serde_json::to_string_pretty(&c).unwrap()
        }
        "clear" => { let _ = fs::remove_file(data_dir().join("versions-cache.json")); let _ = fs::remove_dir_all(data_dir().join("game")); "Cleared ModHub's caches. Fresh data loads the next time it's needed.".into() }
        "replay" => {
            let mut c = cfg();
            for k in ["shortcut_done", "seen_newest", "mod_updates", "links"] {
                c.0.as_object_mut().unwrap().shift_remove(k);
            }
            c.save()?;
            "First-run screens and prompts will show again.".into()
        }
        _ => return err("Unknown debug action."),
    };
    Ok(json!({ "text": t }))
}
pub fn publish_notice(b: &Value) -> Res<Value> {
    need("announce")?;
    let s = |k: &str, n: usize| text(&b[k]).trim().chars().take(n).collect::<String>();
    if !s("token", 400).is_empty() {
        let mut c = cfg();
        c.0["dev_github_token"] = json!(s("token", 400));
        c.save()?;
    }
    let t = token();
    if t.is_empty() {
        return err("Add your GitHub access token first.");
    }
    let (msg, link) = (s("text", 280), s("link", 300));
    if !link.is_empty() && !link.starts_with("https://") {
        return err("Links need to start with https://");
    }
    let label = if link.is_empty() { String::new() } else { re!(r"\s+").replace_all(&s("label", 30), " ").into_owned() };
    let n = if msg.is_empty() { json!({"id": "none", "text": ""}) } else { json!({"id": crate::new_id()[..10], "text": msg, "link": link, "label": label, "until": s("until", 10)}) };
    let path = format!("repos/{REPO}/contents/notice.json");
    let mut req = json!({"message": if msg.is_empty() { "Remove announcement" } else { "Announcement" }, "content": base64::Engine::encode(&base64::engine::general_purpose::STANDARD, serde_json::to_string_pretty(&n).unwrap())});
    if let Some(sha) = gh("GET", &path, None, &t)?["sha"].as_str() {
        req["sha"] = json!(sha);
    }
    let r = gh("PUT", &path, Some(req), &t).and_then(|r| if r.is_null() { err("not found") } else { Ok(r) });
    r.map_err(|e| UserError(format!("GitHub didn't accept it ({}). Check the token has Contents: Read and write for the modhub repo.", e.0.trim_end_matches('.'))))?;
    let shown = if msg.is_empty() { Value::Null } else { n };
    let mut c = cfg();
    c.0["notice"] = shown.clone();
    c.save()?;
    Ok(json!({"ok": true, "notice": shown}))
}

/// World backups, made before a port goes into an instance you've already played.
pub fn backup_worlds(job: &Job, game: &Path) -> bool {
    let saves = game.join("saves");
    let mut files = vec![];
    crate::install::walk(&saves, &mut files);
    if files.is_empty() {
        return true;
    }
    job.log("Backing up your worlds first...");
    let go = || -> Res<()> {
        let name = safe_name(&game.file_name().unwrap_or_default().to_string_lossy());
        let dir = data_dir().join("world-backups").join(&name);
        fs::create_dir_all(&dir)?;
        let out = dir.join(format!("{}.zip", chrono::Local::now().format("%Y-%m-%d %H-%M-%S")));
        let part = out.with_extension("part");
        let mut z = zip::ZipWriter::new(fs::File::create(&part)?);
        let bad = |e: zip::result::ZipError| UserError(e.to_string());
        for f in &files {
            let rel = f.strip_prefix(&saves).unwrap().to_string_lossy().replace('\\', "/");
            if rel.ends_with("session.lock") {
                continue;
            }
            z.start_file(rel, zip::write::SimpleFileOptions::default().large_file(true)).map_err(bad)?;
            std::io::copy(&mut fs::File::open(f)?, &mut z)?;
        }
        z.finish().map_err(bad)?;
        fs::rename(part, out)?;
        let mut old: Vec<PathBuf> = fs::read_dir(&dir)?.flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "zip")).collect();
        old.sort();
        for p in old.iter().rev().skip(3) {
            let _ = fs::remove_file(p);
        }
        Ok(())
    };
    match go() {
        Ok(()) => { job.log("Your worlds are backed up."); true }
        Err(e) => { job.log(format!("Couldn't back up your worlds: {e}")); false }
    }
}
