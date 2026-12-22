"""Use the real page like a person would, on the Rust server: every section and every new feature, checked for errors."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import fakenet as F
T = Path("/tmp/page"); shutil.rmtree(T, ignore_errors=True); h = T / "home"; d = h / ".modhub"; d.mkdir(parents=True); (h / ".minecraft").mkdir(); (h / ".minecraft/launcher_profiles.json").write_text("{}")
fav = lambda p: dict(source="modrinth", id=p, slug=F.P[p]["slug"], name=F.P[p]["title"], icon="", desc="", url="https://modrinth.com/x", kind="mod")
(d / "session-key").write_text("k" * 32); (d / "config.json").write_text(json.dumps({"seen_newest": F.GV, "links": False, "shortcut_done": True, "last": {"version": F.GV, "loader": "fabric", "launcher": "official"}, "loadouts": {"a": {"name": "Library", "favorites": [fav(p) for p in ("LITH", "MM", "OLD", "HID")], "pack": {"id": "x", "number": "1", "update": {"version": "v2", "number": "2.0", "added": [fav("SOD")], "removed": [], "yours": ["Mod Menu"], "items": []}}}}}))
env = {**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7740", "HOME": str(h), "MODHUB_DATA": str(d), "MODHUB_PORT": "7742", "MODHUB_NO_OPEN": "1"}
ps = [subprocess.Popen([sys.executable, HERE / "fakenet.py", "7740"], env=env), subprocess.Popen([HERE.parent / "target/debug/modhub", "--no-browser"], env=env, stdout=-3, stderr=-3)]
time.sleep(1.5); fails = []
def ok(what, good, more=""):
    if not good: fails.append(what); print("FAIL", what, str(more)[:300])
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport={"width": 1280, "height": 860}); g = c.new_page(); errs, bad = [], []
        g.on("pageerror", lambda e: errs.append(str(e))); g.on("response", lambda r: bad.append((r.url.split("7742")[-1], r.text()[:120])) if "7742/api" in r.url and r.status >= 400 else None)
        c.route("https://**", lambda r: r.abort())
        shot = lambda n: g.screenshot(path=f"/tmp/page/{n}.png")
        def load(): g.goto("http://127.0.0.1:7742/?t=" + "k" * 32); g.wait_for_timeout(2600)
        def tab(n): g.evaluate("n => { closeModals(); go(n); }", n); g.wait_for_timeout(900)
        load(); tab("home"); g.wait_for_timeout(700); shot("home"); ok("this week shows", g.locator("#homeWeek .hpick").count() > 3); ok("pack update card", "Keeps the 1 mod you added" in g.inner_text("#catchUp"), g.inner_text("#catchUp"))
        tab("install"); g.click("#installBtn"); g.wait_for_selector("#availModal:not(.hidden)"); g.wait_for_timeout(400); ok("says what's missing first", g.inner_text("#availTitle") == "4 of 5 mods ready" or "ready" in g.inner_text("#availTitle"), g.inner_text("#availTitle")); ok("nothing installed yet", not (h / ".minecraft/modhub-instances").exists())
        g.click("[data-a=alt]"); g.wait_for_timeout(700); shot("missing"); ok("alternatives load", g.locator(".av-alt").count() + g.locator(".av-alts .help").count() > 0); g.click("[data-a=skip]"); g.keyboard.press("Escape"); g.wait_for_timeout(500); ok("Escape cancels", g.is_hidden("#availModal") and g.is_enabled("#installBtn") and not (h / ".minecraft/modhub-instances").exists())
        g.click("#installBtn"); g.wait_for_selector("#availModal:not(.hidden)"); g.click("#availGo"); g.wait_for_selector("#outcome .banner", timeout=20000); g.wait_for_timeout(500); shot("installed"); ok("then it installs", "Installed" in g.inner_text("#outcome"), g.inner_text("#outcome")); g.evaluate("closeModals()")
        inst = next((h / ".minecraft/modhub-instances").iterdir()); (inst / "config").mkdir(exist_ok=True); (inst / "config/lithium.toml").write_text('# How far mobs look.\n#Range: 2 ~ 32\nlookDistance = 8\n# Which engine to use.\n#Allowed Values: FAST, FANCY\nengine = "FAST"\nfasterRedstone = true\n[client]\ntitle = "Hi"\nscale = 1.5\n'); (inst / "config/modmenu.json").write_text('{"showBadges": true}')
        tab("instances"); g.click("[data-itools]"); g.wait_for_timeout(500); shot("why"); g.click("[data-ttab=cfg]"); g.wait_for_selector(".cfg-file"); shot("cfgfiles"); g.click(".cfg-file >> nth=0"); g.wait_for_selector(".cfg-row"); shot("cfg")
        g.click("input[role=switch][data-ci]"); g.wait_for_timeout(400); ok("a switch saves", "fasterRedstone = false" in (inst / "config/lithium.toml").read_text()); g.fill("input[type=number][data-ci] >> nth=0", "99"); g.keyboard.press("Tab"); g.wait_for_timeout(400); ok("too big is refused and put back", "lookDistance = 8" in (inst / "config/lithium.toml").read_text() and g.input_value("input[type=number][data-ci] >> nth=0") == "8"); g.click("#cfgReset"); g.click("#cfgReset"); g.wait_for_timeout(400); ok("reset", "fasterRedstone = true" in (inst / "config/lithium.toml").read_text())
        g.click("[data-ttab=tm]"); g.wait_for_timeout(400); tab("ports"); shot("ports"); tab("discover"); tab("library"); shot("library")
        tab("settings"); shot("settings"); g.click("#a11yContrast"); g.click("#a11yVision"); g.click("#a11yCard [data-v='135']"); g.wait_for_timeout(700); shot("contrast"); tab("home"); shot("contrasthome"); tab("settings"); g.click("#a11yCard [data-v='100']"); g.click("#a11yContrast"); g.click("#a11yVision"); g.click("#a11yMotion"); g.wait_for_timeout(300); ok("less motion", g.evaluate("document.documentElement.dataset.motion") == "less"); ok("quieter sounds", g.evaluate("(document.querySelector('#a11ySound').click(), document.querySelector('#sfxVol').value)") == "25")
        g.keyboard.press("Control+k"); g.keyboard.type("contrast"); g.wait_for_timeout(200); ok("search finds settings", "High contrast" in g.inner_text("#palList")); shot("search"); g.keyboard.press("Enter"); g.wait_for_timeout(500); ok("and jumps there", g.evaluate("document.activeElement.id") == "a11yContrast", g.evaluate("document.activeElement.outerHTML.slice(0,200)"))
        with c.expect_page() as pop: g.click("#fbBtn")
        ok("feedback opens the form", True); pop.value.close()
        for l in ("es", "de", "fr", "pt", "zh", "ms"):
            g.evaluate("l => api('/api/language', {language: l})", l); load(); tab("home"); t = g.inner_text(".side"); ok(f"{l}: the sidebar is translated, your loadout's name isn't", "Discover" not in t and "Library" in g.inner_text("#spList"), t); tab("install"); shot("lang-" + l); ok(f"{l}: patterns work", "Install 4 mods" not in g.inner_text("#installBtn"), g.inner_text("#installBtn")); ok(f"{l}: nothing spills out", g.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        g.evaluate("api('/api/language', {language: ''})"); g.set_viewport_size({"width": 720, "height": 700}); load()
        for t in ("home", "settings", "install"): tab(t); shot("small-" + t); ok(f"{t} fits a small window", g.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), g.evaluate("document.documentElement.scrollWidth"))
        g.set_viewport_size({"width": 1280, "height": 860}); load(); tab("settings"); g.locator("#a11yCard").scroll_into_view_if_needed(); g.wait_for_timeout(300); shot("a11y"); g.evaluate("api('/api/language', {language: 'de'})"); load(); tab("home"); shot("de-home")
        ok("no page errors", not errs, errs); ok("nothing refused that shouldn't be", [x for x in bad if "config/set" not in x[0]] == [], bad); b.close()
finally: [x.kill() for x in ps]
print("page test:", "all good" if not fails else f"{len(fails)} problems"); sys.exit(bool(fails))
