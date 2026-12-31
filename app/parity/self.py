"""ModHub 5.0 updating itself to this version, with the real 5.0 code and the real new download.
   self.py <5.0 app, built from its tag with test hooks on> <the new download, as published>"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
WIN, MAC = os.name == "nt", sys.platform == "darwin"; old, asset = (Path(x).resolve() for x in sys.argv[1:3]); bad, n = [], 0
NEW = re.search(r'^version = "([^"]+)"', (Path(__file__).resolve().parent.parent / "Cargo.toml").read_text(), re.M)[1]; REPO = "stefantay25-ux/modhub"
T = Path(tempfile.gettempdir()).resolve() / "modhub self é"; shutil.rmtree(T, ignore_errors=True); H = T / "home"; D = H / ".modhub"; D.mkdir(parents=True)
def check(what, good, more=""):
    global n; n += 1; print("  ok  " if good else "  FAIL", what, "" if good else f"| {str(more)[:1500]}", flush=True)
    if not good: bad.append(what)
SERVE = {}
class Web(BaseHTTPRequestHandler):
    def do_GET(s):
        d = SERVE.get(s.path[1:].split("?")[0]); s.send_response(200 if d else 404); s.send_header("Content-Length", str(len(d or b""))); s.end_headers(); s.wfile.write(d or b"")
    def do_POST(s): s.rfile.read(int(s.headers.get("Content-Length") or 0)); s.send_response(404); s.send_header("Content-Length", "0"); s.end_headers()
    def log_message(*a): pass
web = ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=web.serve_forever, daemon=True).start(); real = asset.read_bytes()
def release(body=real, digest=None, tag="v" + NEW):
    u = f"github.com/{REPO}/releases/download/{tag}/{asset.name}"; SERVE[u] = body
    SERVE[f"api.github.com/repos/{REPO}/releases/latest"] = json.dumps({"tag_name": tag, "body": "- Newer", "assets": [{"name": asset.name, "browser_download_url": "https://" + u, "size": len(body), "digest": digest or "sha256:" + hashlib.sha256(body).hexdigest()}]}).encode()
if MAC: app = H / "Applications/ModHub.app"; app.parent.mkdir(); shutil.copytree(old, app, symlinks=True); exe = app / "Contents/MacOS/ModHub"
else: exe = H / "Apps" / ("ModHub.exe" if WIN else "ModHub"); exe.parent.mkdir(); shutil.copy2(old, exe); exe.chmod(0o755)
fav = lambda i, s: dict(source="modrinth", id=i, slug=s, name=s.title(), icon="", desc="", url="https://modrinth.com/mod/" + s, kind="mod")
rec = lambda id, l, name, path, export=False: {"id": id, "name": "Mine " + l, "launcher": l, "launcher_name": name, "version": "1.21.1", "loader": "fabric", "loadout": "main", "loadout_name": "My mods", "folder": path if l in ("folder", "lunar") else "", "path": path, "open": path, "export": export, "installed": "2026-12-27T10:00:00", "updated": "2026-12-27T10:00:00", "counts": {"mod": 1, "resourcepack": 0, "shader": 0}, "keys": ["modrinth:AANobbMI"], "picked": ["modrinth:AANobbMI"], "disabled": []}
lun = str(H / "lunar mods"); (H / "lunar mods").mkdir(); (H / "lunar mods/own.jar").write_bytes(b"x")
lib = {"loadouts": {"main": {"name": "My mods", "favorites": [fav("AANobbMI", "sodium")]}, "p2": {"name": "Zoë's pack", "favorites": [fav("mOgUt4GM", "modmenu")]}}, "active_loadout": "main", "installs": [rec("lunar:" + lun.lower(), "lunar", "Lunar Client", lun), rec("modrinth:mine modrinth", "modrinth", "Modrinth App", "", True)],
       "theme": {"mode": "dark", "accent": "redstone"}, "loader": "fabric", "links": False, "seen_newest": "26.4.1", "paths": {"prism": str(H / "my prism")}, "last": {"version": "1.21.1", "loader": "fabric", "launcher": "lunar", "folders": {"lunar": lun}}, "something_future": {"kept": 1}}
(D / "config.json").write_text(json.dumps(lib), encoding="utf-8")
env = {**os.environ, "HOME": str(H), "USERPROFILE": str(H), "APPDATA": str(H / "AppData/Roaming"), "LOCALAPPDATA": str(H / "AppData/Local"), "MODHUB_NO_OPEN": "1", "MODHUB_TEST_NET": f"http://127.0.0.1:{web.server_port}"}
if WIN: [(H / x).mkdir(parents=True, exist_ok=True) for x in ("AppData/Roaming/Microsoft/Windows/Start Menu/Programs", "AppData/Local", "Desktop")]
for k in ("MODHUB_DATA", "MODHUB_PORT", "XDG_DATA_HOME", "XDG_CONFIG_HOME"): env.pop(k, None)
def info():
    try: return json.loads((D / "running.json").read_text())
    except (OSError, ValueError): return None
def call(path, body=None):
    i = info(); r = urllib.request.Request(f"http://127.0.0.1:{i['port']}{path}", json.dumps(body or {}).encode(), {"X-Token": i["token"], "Content-Type": "application/json"})
    try: return json.loads(urllib.request.urlopen(r, timeout=90).read())
    except urllib.error.HTTPError as e: return json.loads(e.read())
def version():
    try: return call("/api/state")["version"]
    except Exception: return None
def wait(f, secs):
    end = time.time() + secs
    while time.time() < end:
        try:
            v = f()
            if v: return v
        except Exception: pass
        time.sleep(.5)
def start(): return subprocess.Popen([str(exe), "--no-browser"], env=env, cwd=H, stdout=open(T / "out.log", "a"), stderr=subprocess.STDOUT)
def stop(): 
    try: call("/api/quit")
    except Exception: pass
    wait(lambda: version() is None, 30); time.sleep(2)
def up():
    if version() != NEW: return False
    call("/api/window/shown"); return True
cfg = lambda: json.loads((D / "config.json").read_text(encoding="utf-8")); log = lambda: ((D / "modhub.log").read_text(errors="replace") if (D / "modhub.log").exists() else "")[-2000:] + (T / "out.log").read_text(errors="replace")[-1000:]
says = lambda: subprocess.run([str(exe), "--self-test"], capture_output=True, text=True, env=env).stdout.strip()
# ---- by hand first: bad downloads are refused ----
release(digest="sha256:" + "0" * 64); was = says(); check("this is an older ModHub 5", was.startswith("ModHub 5.") and was != "ModHub " + NEW, was); V = was.split()[-1]
c = cfg(); c["update_auto"] = False; (D / "config.json").write_text(json.dumps(c), encoding="utf-8"); start(); check("it opens", wait(lambda: version() == V, 60), log()); call("/api/window/shown")
r = call("/api/update/check"); check("it sees the new version", call("/api/state")["update"]["version"] == NEW, r); r = call("/api/update/apply"); check("a download that isn't what GitHub published is refused", "didn't match" in r.get("error", "") and says() == was, r)
release(body=b"MZ" + b"\0" * 5000); call("/api/update/check"); r = call("/api/update/apply"); check("so is one that doesn't run", "error" in r and says() == was and version() == V, r)
release(); call("/api/update/check"); before = cfg(); r = call("/api/update/apply"); check("Update now restarts into the new one", r.get("restarting") is True and wait(up, 90), (r, version(), log())); s, c = call("/api/state"), cfg()
check("every modpack and install came along", c["loadouts"] == before["loadouts"] and c["installs"] == before["installs"] and c["theme"] == before["theme"] and c["something_future"] == {"kept": 1} and c["paths"] == before["paths"] and c["last"] == before["last"], c)
check("the page shows them", [f["slug"] for f in s["favorites"]] == ["sodium"] and len(s["installs"]) == 2 and s["just_updated"] == {"from": V, "to": NEW}, s.get("just_updated")); check("with what's new", s["changelog"] and any(x["version"] == NEW for x in json.loads(json.dumps(s["changelog"])) if isinstance(x, dict)) or NEW in json.dumps(s["changelog"]), str(s["changelog"])[:300]); check("your mods are untouched", (H / "lunar mods/own.jar").read_bytes() == b"x")
check("it offers the way back", s["has_backup"] is True); call("/api/loadouts/create", {"name": "Made in the new one"}); r = call("/api/update/undo"); check("and goes back", r.get("restarting") is True and wait(lambda: version() == V, 90), (r, version(), log())); check("with what you made", "Made in the new one" in json.dumps(cfg()["loadouts"], ensure_ascii=False)); call("/api/window/shown"); check("and the new one isn't put in again behind your back", cfg().get("update_tried") == NEW, cfg().get("update_tried")); stop()
# ---- and by itself: quietly now, open next time ----
c = cfg(); c.pop("update_auto", None); c.pop("update_tried", None); (D / "config.json").write_text(json.dumps(c), encoding="utf-8"); start(); wait(lambda: version() == V, 60); call("/api/window/shown")
check("by itself, the new one is put in place while you use the old one", wait(lambda: says() == "ModHub " + NEW, 180) and version() == V, (says(), log())); check("nothing says it's updated yet", call("/api/state")["just_updated"] is None); stop(); start()
check("and it opens next time", wait(up, 90), log()); check("once", len(call("/api/state")["loadouts"]) == 3); stop()
start(); check("and stays", wait(up, 90), log()); stop(); check("closing leaves nothing behind", not info(), info())
# ---- a new one whose window never comes up gives you the old one back ----
if not MAC:
    c = cfg(); c["just_updated"] = {"from": V, "to": NEW}; c.pop("update_starts", None); (D / "config.json").write_text(json.dumps(c), encoding="utf-8"); got = []
    for _ in range(3): p = start(); wait(lambda: version(), 60); time.sleep(4); got.append(version()); (stop() if got[-1] == NEW else None)
    check("after two starts without a window, the one before is back", got == [NEW, NEW, V] or (got[:2] == [NEW, NEW] and wait(lambda: version() == V, 60)), (got, log())); stop()
print(f"{n - len(bad)} of {n} self-update checks passed"); [print("FAILED:", b) for b in bad]; sys.exit(bool(bad))
