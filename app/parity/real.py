"""ModHub against the real internet: every launcher, adding a mod to a modpack that's already installed, porting without AI, and Minecraft itself.
   real.py launchers | ports | game"""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; WIN, MAC = os.name == "nt", sys.platform == "darwin"
T = Path(tempfile.gettempdir()).resolve() / "modhub-real"; what = sys.argv[1:] or ["launchers"]; bad, n = [], 0
UA = {"User-Agent": "stefantay25-ux/modhub tests"}
def say(*a): print(*a, flush=True)
def check(name, good, more=""):
    global n; n += 1; say("  ok  " if good else "  FAIL", name, "" if good else f"| {str(more)[:900]}")
    if not good: bad.append(name)
def web(u, raw=False):
    for i in range(4):
        try: d = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read(); return d if raw else json.loads(d)
        except Exception as e:
            if i == 3: raise
            time.sleep(2 + 3 * i)
MR = "https://api.modrinth.com/v2/"
class App:
    def __init__(s, home, mods=()):
        s.H = home; s.port = 7790; s.D = home / ".modhub-test"; home.mkdir(parents=True); s.D.mkdir()
        base = home / "AppData/Roaming" if WIN else home / "Library/Application Support" if MAC else home / ".local/share"
        s.mc = base / ".minecraft" if WIN else base / "minecraft" if MAC else home / ".minecraft"
        s.prism, s.mrapp = base / "PrismLauncher/instances", base / "ModrinthApp/profiles"; s.cf = (home / "Documents" if MAC else home) / "curseforge/minecraft/Instances"
        s.mmc = home / "MultiMC/instances"
        for d in (s.mc, s.prism, s.mmc, s.mrapp, s.cf, home / "lunar", home / "any"): d.mkdir(parents=True)
        (home / "MultiMC/multimc.cfg").write_text("Language=en\n")
        (s.mc / "launcher_profiles.json").write_text(json.dumps({"profiles": {"old": {"name": "My own profile", "type": "custom", "lastVersionId": "1.20.1"}}}))
        (s.D / "session-key").write_text("k" * 32); s.favs(mods, True)
        s.srv = subprocess.Popen([str(HERE.parent / ("target/debug/modhub" + (".exe" if WIN else ""))), "--no-browser"], stdout=open(home / "log", "a"), stderr=subprocess.STDOUT,
            env={**{k: v for k, v in os.environ.items() if k != "MODHUB_TEST_NET"}, "MODHUB_NO_OPEN": "1", "HOME": str(home), "USERPROFILE": str(home), "APPDATA": str(home / "AppData/Roaming"), "XDG_DATA_HOME": str(home / ".local/share"), "MODHUB_DATA": str(s.D), "MODHUB_PORT": str(s.port), "MODHUB_TEST_RUNNING": str(home / "none")})
        for _ in range(100):
            try: s.call("/api/state"); break
            except OSError: time.sleep(.1)
    def favs(s, mods, first=False):
        if first: (s.D / "config.json").write_text(json.dumps({"loadouts": {"a": {"name": "Test pack", "favorites": [fav(m) for m in mods]}}, "active_loadout": "a"}))
    def call(s, path, body=None):
        r = urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(body or {}).encode(), {"X-Token": "k" * 32})
        try: return json.loads(urllib.request.urlopen(r).read())
        except urllib.error.HTTPError as e: return json.loads(e.read())
    def ask(s, path, body=None):
        v = s.call(path, body)
        while "job" in v:
            j = s.call("/api/job", {"id": v["job"]})
            if j["done"]: return j["result"] if not j["error"] else {"error": j["error"], "log": j.get("log")}
            time.sleep(.2)
        return v
    def cfg(s): return json.loads((s.D / "config.json").read_text(encoding="utf-8"))
    def stop(s): s.call("/api/quit"); s.srv.wait(60)
SEEN = {}
def fav(slug):
    p = SEEN.setdefault(slug, web(MR + "project/" + slug)); return dict(source="modrinth", id=p["id"], slug=p["slug"], name=p["title"], icon=p.get("icon_url") or "", desc="", url="https://modrinth.com/mod/" + slug, kind="mod")
def ids(mods):  # what's really inside the jars
    out = {}
    for f in sorted(Path(mods).glob("*.jar")):
        try: z = zipfile.ZipFile(f)
        except Exception: out[f.name] = f.name; continue
        if "fabric.mod.json" in z.namelist(): out[json.loads(z.read("fabric.mod.json").decode("utf-8", "replace"), strict=False)["id"]] = f.name
        else:
            t = next((z.read(x).decode() for x in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml") if x in z.namelist()), ""); m = re.search(r'modId\s*=\s*"([^"]+)"', t); out[m[1] if m else f.name] = f.name
    return out
shutil.rmtree(T, ignore_errors=True); T.mkdir(parents=True)
VERS = [v["version"] for v in web(MR + "tag/game_version") if v["version_type"] == "release"]
say("Newest Minecraft:", VERS[:6])

if "launchers" in what:
    GV = "1.21.1"; a = App(T / "l", ["sodium", "lithium"])
    for lid in ("official", "prism", "multimc", "modrinth", "curseforge", "lunar", "folder"):
        say(f"== {lid}"); a.call("/api/loadouts/switch", {"id": "a"})
        have = {f["slug"] for f in a.call("/api/state")["favorites"]}
        for f in a.call("/api/state")["favorites"]:
            if f["slug"] not in ("sodium", "lithium"): a.call("/api/favorites/remove", {"source": f["source"], "id": f["id"]})
        for s in ("sodium", "lithium"):
            if s not in have: a.call("/api/favorites/add", {"mod": fav(s)})
        r = a.ask("/api/install", {"version": GV, "loader": "fabric", "launcher": lid, "folder": str(a.H / {"lunar": "lunar", "folder": "any"}.get(lid, "")) if lid in ("lunar", "folder") else ""})
        check("installs", "error" not in r, r)
        if "error" in r: continue
        if r.get("export"):  # do what the app does when you import the file
            z = zipfile.ZipFile(r["open"]); home = (a.mrapp if lid == "modrinth" else a.cf) / "Test pack 1.21.1"
            idx = json.loads(z.read("modrinth.index.json" if lid == "modrinth" else "manifest.json")); check("the pack file is one the app can read", (idx["dependencies"].get("minecraft") if lid == "modrinth" else idx["minecraft"]["version"]) == GV, idx)
            for x in z.namelist():
                if x.startswith("overrides/") and not x.endswith("/"): f = home / x[10:]; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(z.read(x))
            mods = home / "mods"
        else: mods = Path(a.cfg()["installs"][-1]["path"]) if a.cfg()["installs"][-1]["launcher"] == lid else Path(next(i["path"] for i in a.cfg()["installs"] if i["launcher"] == lid))
        got = ids(mods); check("the mods are there", {"sodium", "lithium"} <= set(got), got)
        own = mods / "my-own.jar"; own.write_bytes(b"mine"); (mods.parent / "options.txt").write_text("fov:0.5\n"); w = mods.parent / "saves/World"; w.mkdir(parents=True, exist_ok=True); (w / "level.dat").write_bytes(b"world")
        homes = lambda: sorted(p.name for r in (a.prism, a.mmc, a.mrapp, a.cf) for p in r.iterdir()); before = homes()
        # add one to the modpack that's already installed, then press Update
        a.call("/api/favorites/add", {"mod": fav("modmenu")}); rec = next(i for i in a.cfg()["installs"] if i["launcher"] == lid); r = a.ask("/api/instances/update", {"id": rec["id"]})
        got = ids(mods); check("a mod added to the modpack goes into the same one", "modmenu" in got and {"sodium", "lithium"} <= set(got), (r, got)); check("no second one appears, and nothing to import again", homes() == before and not r.get("export"), (homes(), r.get("message")))
        a.call("/api/favorites/remove", {"source": "modrinth", "id": fav("lithium")["id"]}); r = a.ask("/api/instances/update", {"id": rec["id"]}); got = ids(mods); check("a mod taken out of the modpack goes away", "lithium" not in got and "modmenu" in got, (r, got))
        check("your own mod, settings and world stay", own.read_bytes() == b"mine" and (mods.parent / "options.txt").read_text() == "fov:0.5\n" and (w / "level.dat").read_bytes() == b"world")
        own.unlink()
    pr = json.loads((a.mc / "launcher_profiles.json").read_text())["profiles"]; check("the Minecraft Launcher keeps your own profile, and has one from ModHub", len(pr) == 2 and pr["old"]["name"] == "My own profile", pr)
    for l, gv in (("neoforge", GV), ("quilt", GV), ("forge", "1.20.1"), ("fabric", VERS[0])):  # MultiMC keeps its own list of loaders
        a.call("/api/loadouts/create", {"name": "mmc " + l}); a.call("/api/favorites/add", {"mod": fav("jade")}); r = a.ask("/api/install", {"version": gv, "loader": l, "launcher": "multimc"}); check(f"multimc: {l} {gv}", "error" not in r or "yet" in r["error"], r); say("        ", r.get("error") or json.loads((a.mmc / f"mmc {l} {gv}" / "mmc-pack.json").read_text())["components"])
    for loader, want in (("neoforge", "sodium"), ("quilt", "sodium"), ("forge", "embeddium")):
        gv = "1.20.1" if loader == "forge" else GV; a.call("/api/loadouts/create", {"name": loader.title()}); a.call("/api/favorites/add", {"mod": fav(want)}); (a.H / loader).mkdir()
        r = a.ask("/api/install", {"version": gv, "loader": loader, "launcher": "folder", "folder": str(a.H / loader)}); d = Path(a.cfg()["installs"][-1]["path"]); g1 = ids(d); check(f"{loader}: installs", want in g1 or "embeddium" in g1, (r.get("error"), g1))
        a.call("/api/favorites/add", {"mod": fav("jade")}); rec = next(i for i in a.cfg()["installs"] if i["path"] == str(d)); r = a.ask("/api/instances/update", {"id": rec["id"]}); g2 = ids(d); check(f"{loader}: a mod added later goes in too", "jade" in g2 and set(g1) <= set(g2), (r.get("error"), g2))
    for path, b, f in (("/api/search", {"q": "minimap", "loader": "fabric"}, lambda r: len(r["results"]) > 5), ("/api/discover", {"kind": "mod", "version": VERS[0], "loader": "fabric"}, lambda r: len(r["popular"]) > 3 or len(r["updated"]) > 3), ("/api/project", {"id": "sodium", "version": GV, "loader": "fabric"}, lambda r: "error" not in r), ("/api/week", {"version": GV, "loader": "fabric"}, lambda r: "error" not in r), ("/api/versions", {}, lambda r: "error" not in r)):
        r = a.ask(path, b)
        try: good = f(r)
        except Exception as e: good = False; r = (repr(e), str(r)[:500])
        check(f"{path} works with the real Modrinth", good, r)
    a.stop()

# ---- a real game: the profile ModHub made, started the way the Minecraft Launcher starts it (no account, nothing online) ----
def java_for(want):
    for v in sorted({want, 17, 21, 25}):
        if v >= want and os.environ.get(f"JAVA_HOME_{v}_X64"): return os.environ[f"JAVA_HOME_{v}_X64"] + "/bin/java"
    return "java"
def get(u, f):
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); d = web(u, True); t = f.with_name(f.name + ".part"); t.write_bytes(d); t.replace(f)
def rule(o): 
    ok = not o.get("rules")
    for r in o.get("rules", []):
        if "features" in r: continue
        if r.get("os", {}).get("name", "linux") == "linux" and "arch" not in r.get("os", {}): ok = r["action"] == "allow"
    return ok
# this machine has no graphics card, so the newest Minecraft needs some help to get a window. The first way that works is kept
WAYS = [{}, {"SDL_VIDEO_FORCE_EGL": "1", "SDL_VIDEO_X11_FORCE_EGL": "1"}, {"MESA_GL_VERSION_OVERRIDE": "4.6", "MESA_GLSL_VERSION_OVERRIDE": "460", "LIBGL_ALWAYS_SOFTWARE": "1", "SDL_VIDEO_FORCE_EGL": "1"}, {"WAY": "x32"}, {"WAY": "wayland"}]
def play(a, rec, secs=150):
    for w in list(WAYS):
        ok, info, t = play_once(a, rec, secs, w)
        if ok or not re.search(r"Failed to create window|No Vulkan|matching GLX", t): break
    if ok and WAYS != [w]: WAYS[:] = [w]; say("        a window opens with", w)
    return ok, {**info, "way": w}, t
def play_once(a, rec, secs, way):
    V = T / "vanilla"; prof = [p for p in json.loads((a.mc / "launcher_profiles.json").read_text())["profiles"].values() if p.get("gameDir") and Path(p["gameDir"]) == Path(rec["path"]).parent][0]
    vid = prof["lastVersionId"]; fj = json.loads((a.mc / f"versions/{vid}/{vid}.json").read_text()); gv = fj["inheritsFrom"]
    vj = web(next(v["url"] for v in web("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")["versions"] if v["id"] == gv)); want = vj["javaVersion"]["majorVersion"]
    cp, jobs = {}, []
    for l in fj["libraries"] + vj["libraries"]:
        if not rule(l): continue
        g, art, ver, *cl = l["name"].split(":"); rel = f"{g.replace('.', '/')}/{art}/{ver}/{art}-{ver}{'-' + cl[0] if cl else ''}.jar"; k = (g, art, *cl)
        if k in cp: continue
        d = l.get("downloads", {}).get("artifact"); u = d["url"] if d else l.get("url", "https://libraries.minecraft.net/").rstrip("/") + "/" + rel
        cp[k] = V / "libraries" / rel; jobs.append((u, cp[k]))
    jar = V / f"{gv}.jar"; jobs.append((vj["downloads"]["client"]["url"], jar)); ix = V / f"assets/indexes/{vj['assetIndex']['id']}.json"; get(vj["assetIndex"]["url"], ix)
    for o in json.loads(ix.read_text())["objects"].values(): h = o["hash"]; jobs.append((f"https://resources.download.minecraft.net/{h[:2]}/{h}", V / f"assets/objects/{h[:2]}/{h}"))
    jobs = list({str(f): (u, f) for u, f in jobs}.values())
    with ThreadPoolExecutor(32) as ex: list(ex.map(lambda j: get(*j), jobs))
    jvm = [x for x in fj.get("arguments", {}).get("jvm", []) if isinstance(x, str)]; gd = Path(prof["gameDir"]); (gd / "options.txt").write_text("onboardAccessibility:false\nskipMultiplayerWarning:true\nmaxFps:10\n")
    log = gd / "game.log"
    screen = {"x32": "-screen 0 1024x768x24+32 +extension GLX +render -noreset"}.get(way.get("WAY"), "-screen 0 1024x768x24")
    front = ["weston", "--backend=headless", "--width=1024", "--height=768", "--shell=kiosk", "--"] if way.get("WAY") == "wayland" else ["xvfb-run", "-a", "-s", screen]
    p = subprocess.Popen([*front, java_for(want), "-Xmx2500M", *[x.strip() for x in jvm], "-cp", ":".join(map(str, [*cp.values(), jar])), fj["mainClass"], "--username", "Test", "--version", vid, "--gameDir", str(gd), "--assetsDir", str(V / "assets"), "--assetIndex", vj["assetIndex"]["id"], "--uuid", "0" * 32, "--accessToken", "0", "--versionType", "release"], stdout=open(log, "w"), stderr=subprocess.STDOUT, cwd=gd, start_new_session=True, env={**os.environ, "XDG_RUNTIME_DIR": str(T), **way})
    t0 = time.time(); up = False
    while time.time() - t0 < secs and p.poll() is None:
        time.sleep(2); t = log.read_text(errors="replace")
        if not up and re.search(r"Created: \d+x\d+.*atlas|Sound engine started", t): up = time.time()
        if up and time.time() - up > 25: break
        if not up and re.search(r"Failed to create window for OpenGL|No Vulkan capable", t) and re.search(r"matching GLX|EGL|Failed to create window", t) and time.time() - t0 > 30: break
    alive = p.poll() is None
    if alive: os.killpg(p.pid, 15); time.sleep(3)
    t = log.read_text(errors="replace"); m = re.search(r"Loading (\d+) mods:", t); return alive and bool(up), {"minecraft": gv, "loader says": m and m[0], "seconds": round(time.time() - t0)}, t
def tail(t): 
    k = [l for l in t.splitlines() if re.search(r"Exception|EGL|GLX|Error|Incompatible|requires|Caused by|Mixin", l)]; return "\n        ".join((k or t.splitlines())[-14:])[:2600]

if "game" in what:
    for gv, slugs in ((VERS[0], ["fabric-api"]), ("1.21.1", ["sodium", "lithium", "modmenu", "iris", "appleskin", "jade"]), ("1.20.1", ["sodium", "lithium", "modmenu", "journeymap"])):
        say(f"== Minecraft {gv} with real mods"); a = App(T / f"g{gv}", slugs); r = a.ask("/api/install", {"version": gv, "loader": "fabric", "launcher": "official"}); check("installs", "error" not in r, r); rec = a.cfg()["installs"][-1]
        ok, info, t = play(a, rec); check(f"Minecraft {gv} starts with what ModHub installed", ok, tail(t)); say("       ", info)
        a.call("/api/favorites/add", {"mod": fav("clumps")}); r = a.ask("/api/instances/update", {"id": rec["id"]}); ok, info2, t = play(a, rec); check("and again after adding a mod to it", ok and "clumps" in t.lower() and info2["loader says"], tail(t)); say("       ", info2); a.stop()

if "ports" in what:
    new = VERS[0]; prev = next(v for v in VERS if ".".join(v.split(".")[:2]) != ".".join(new.split(".")[:2])); say(f"== mods that haven't updated to {new}"); found = []
    for v in (VERS[1], VERS[2], prev, "1.21.11", "1.21.8", "1.21.1"):
        q = urllib.parse.quote(json.dumps([["categories:fabric"], [f"versions:{v}"], ["project_type:mod"]])); k = 0
        for off in range(0, 500, 100):
            for h in web(MR + f"search?limit=100&offset={off}&index=downloads&facets={q}")["hits"]:
                if new not in h["versions"] and h["slug"] not in found and k < 5: found.append(h["slug"]); k += 1
            if k >= 5: break
    say("   ", ", ".join(found)); a = App(T / "p", found); done = {}
    for s in found:
        f = fav(s); r = a.ask("/api/port/start_builtin", {"agree": True, "key": "modrinth:" + f["id"], "version": new, "loader": "fabric"})
        if "error" in r: done[s] = ("no", r["error"]); say("   ", s, "->", done[s]); continue
        t0 = time.time()
        while time.time() - t0 < 900:
            p = next(x for x in a.ask("/api/ports")["ports"] if x["id"] == r["id"])
            if p["status"] != "working": break
            time.sleep(1)
        else: a.call("/api/port/stop", {"id": r["id"]}); p = {**p, "status": "too slow"}
        done[s] = (p["status"], p.get("how"), (p.get("error") or p.get("step") or "")[:170]); say("   ", s, "->", done[s], f"{time.time() - t0:.0f}s")
        d = Path(p.get("dir") or "x")
        for f in ("CHANGED_IN_GAME.txt", "build.log", "port.log"):
            if (d / f).exists(): say("        |", f, "\n        | ".join((d / f).read_text(errors="replace").splitlines()[:26 if "GAME" in f else -1][-26:])[:3500])
        say("        | log:", str(p.get("log"))[-1500:].replace("\n", "\n        |   ")); say("        | files:", sorted(x.name for x in d.iterdir())[:30] if d.exists() else "")
    built = [s for s in found if done[s][0] == "built"]; say(f"    {len(built)} of {len(found)} ported with no AI")
    check("every port ends with an answer", all(d[0] in ("built", "paused", "failed", "no") for d in done.values()), done)
    for s in built[:8]:
        a.call("/api/loadouts/create", {"name": s[:20]}); a.call("/api/favorites/add", {"mod": fav(s)}); r = a.ask("/api/install", {"version": new, "loader": "fabric", "launcher": "official"})
        if "error" in r: check(f"{s}: the port installs", False, r); continue
        rec = a.cfg()["installs"][-1]; ok, info, t = play(a, rec); said = [p for p in r.get("problems") or [] if p["status"] == "open"]
        check(f"{s}: Minecraft {new} starts with the port" if ok or not said else f"{s}: needs a mod that hasn't updated either, and ModHub says so", ok or bool(said), tail(t)); say("       ", info, [p.get("title") or p.get("text") or p.get("tip") for p in said][:2])
    a.stop()
say(f"{n - len(bad)} of {n} real-world checks passed"); [say("FAILED:", b) for b in bad]; sys.exit(bool(bad))
