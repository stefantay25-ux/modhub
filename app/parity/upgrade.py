"""The move from ModHub 4.9 to 5.0, for real: the published 4.9.12 updates itself, hands over to 5.0, and can go back.
   upgrade.py <4.9.12 as modhub.py or the app> <stepping stone modhub.py> <the 5.0 download, as published>"""
import hashlib, json, os, platform, re, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
WIN, MAC = os.name == "nt", sys.platform == "darwin"
old, bridge, asset = (Path(x).resolve() for x in sys.argv[1:4]); bad, n = [], 0
V5 = re.search(r'^version = "([^"]+)"', (Path(__file__).resolve().parent.parent / "Cargo.toml").read_text(), re.M)[1]; T = Path(tempfile.gettempdir()).resolve() / "modhub upgrade é"; shutil.rmtree(T, ignore_errors=True); H = T / "home"; D = H / ".modhub"; (D / "app").mkdir(parents=True)
def check(what, good, more=""):
    global n; n += 1; print("  ok  " if good else "  FAIL", what, "" if good else f"| {str(more)[:1200]}", flush=True)
    if not good: bad.append(what)
SERVE = {}
class Web(BaseHTTPRequestHandler):
    def do_GET(s):
        d = SERVE.get(s.path.split("?")[0]); s.send_response(200 if d else 404); s.send_header("Content-Length", str(len(d or b""))); s.end_headers(); s.wfile.write(d or b"")
    def log_message(*a): pass
web = ThreadingHTTPServer(("127.0.0.1", 0), Web); base = f"http://127.0.0.1:{web.server_port}"; threading.Thread(target=web.serve_forever, daemon=True).start()
blob = asset.read_bytes()
def release(digest=None, body=blob, tag="v" + V5):
    SERVE["/" + asset.name] = body; SERVE["/release.json"] = json.dumps({"tag_name": tag, "body": "## New\n- Rebuilt\n- Faster\n\n## Safety scan\n- clean", "assets": [{"name": asset.name, "browser_download_url": f"{base}/{asset.name}", "digest": digest or "sha256:" + hashlib.sha256(body).hexdigest()}]}).encode()
SERVE["/modhub.py"] = bridge.read_bytes()
app = H / "Apps"; app.mkdir()
if old.suffix == ".py": exe = app / "modhub.py"; shutil.copy2(old, exe); cmd = [sys.executable, str(exe)]
elif MAC: (H / "Applications").mkdir(); shutil.copytree(old, H / "Applications/ModHub.app", symlinks=True); cmd = [str(H / "Applications/ModHub.app/Contents/MacOS/ModHub")]
else: exe = app / ("ModHub.exe" if WIN else "ModHub"); shutil.copy2(old, exe); cmd = [str(exe)]
fav = lambda i, s: dict(source="modrinth", id=i, slug=s, name=s.title(), icon="", desc="", url="https://modrinth.com/mod/" + s, kind="mod")
lib = {"loadouts": {"main": {"name": "My mods", "favorites": [fav("AANobbMI", "sodium"), fav("gvQqBUqZ", "lithium")]}, "p2": {"name": "Zoë's pack", "favorites": [fav("mOgUt4GM", "modmenu")]}}, "active_loadout": "p2",
       "installs": [{"id": "folder:x", "name": "Mine", "launcher": "folder", "launcher_name": "Any launcher or folder", "version": "1.21.1", "loader": "fabric", "loadout": "main", "loadout_name": "My mods", "folder": str(H / "g/mods"), "path": str(H / "g/mods"), "open": str(H / "g/mods"), "export": False, "installed": "2026-11-01T10:00:00", "updated": "2026-11-01T10:00:00", "counts": {"mod": 2, "resourcepack": 0, "shader": 0}, "keys": ["modrinth:AANobbMI", "modrinth:gvQqBUqZ"]}],
       "theme": {"mode": "dark", "accent": "redstone", "bg": "pulse", "dir": "bottom", "font": "pixel"}, "loader": "fabric", "links": False, "seen_newest": "26.4.1", "something_future": {"kept": 1}}
(D / "config.json").write_text(json.dumps(lib), encoding="utf-8"); (H / "g/mods").mkdir(parents=True); (H / "g/mods/own.jar").write_bytes(b"x"); (D / "files").mkdir(); (D / "files/mine.jar").write_bytes(b"mine"); (D / "world-backups").mkdir(); (D / "world-backups/w.zip").write_bytes(b"w")
PS = lambda c: subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", c], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env).stdout.strip()
LNK = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; $s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'ModHub.lnk')); "
if not WIN and not MAC:
    (H / "Desktop").mkdir(); (H / ".local/share/applications").mkdir(parents=True); (H / "Desktop/modhub.desktop").write_text(f'[Desktop Entry]\nType=Application\nName=ModHub\nExec="{cmd[0]}"\n')
env = {**os.environ, "HOME": str(H), "USERPROFILE": str(H), "APPDATA": str(H / "AppData/Roaming"), "LOCALAPPDATA": str(H / "AppData/Local"), "XDG_DATA_HOME": str(H / ".local/share"), "MODHUB_UPDATE_SOURCE": base + "/modhub.py", "MODHUB_FIVE_TEST": base + "/release.json", "MODHUB_NO_OPEN": "1", "PYTHONUTF8": "1", "MODHUB_SETTLE": "1"}
for k in ("MODHUB_DATA", "MODHUB_PORT"): env.pop(k, None)
if WIN: (H / "Desktop").mkdir(exist_ok=True); [(H / x).mkdir(parents=True, exist_ok=True) for x in ("AppData/Roaming/Microsoft/Windows/Start Menu/Programs", "AppData/Local")]; PS(LNK + f"$s.TargetPath = '{cmd[0]}'; $s.Arguments = '{' '.join(cmd[1:])}'; $s.Save()")  # a shortcut as 4.9 makes it
def info():
    try: return json.loads((D / "running.json").read_text())
    except (OSError, ValueError): return None
def call(path, body=None, i=None):
    i = i or info(); r = urllib.request.Request(f"http://127.0.0.1:{i['port']}{path}", json.dumps(body or {}).encode(), {"X-Token": i["token"], "Content-Type": "application/json"})
    try: return json.loads(urllib.request.urlopen(r, timeout=60).read())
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
def start(c=None): return subprocess.Popen((c or cmd) + ["--no-browser"], env=env, cwd=H, stdout=open(T / "out.log", "a"), stderr=subprocess.STDOUT)
def stop():
    i = info(); 
    try: call("/api/quit")
    except Exception: pass
    wait(lambda: not alive(i), 30)
def up():  # 5.0 answers, and its page came up
    if version() != V5: return False
    call("/api/window/shown"); time.sleep(2); return True
def alive(i):
    try: call("/api/ping", i=i); return True
    except Exception: return False
def cfg(): return json.loads((D / "config.json").read_text(encoding="utf-8"))
def log(): return (D / "modhub.log").read_text(errors="replace")[-2500:] if (D / "modhub.log").exists() else (T / "out.log").read_text(errors="replace")[-2500:]

release(tag="v4.9.12"); start(); check("4.9.12 opens with your library", wait(lambda: version() == "4.9.12", 60), log())
check("it finds the next version by itself", wait(lambda: list((D / "updates").glob("modhub-4.9.13.py")), 60), log()); stop()
start(); check("and is 4.9.13 the next time", wait(lambda: version() == "4.9.13", 60), log())
call("/api/update/check"); check("with no 5.0 out, it stays 4.9.13", call("/api/state")["update"] is None and not cfg().get("five"), cfg().get("five"))
release(digest="sha256:" + "0" * 64); r = call("/api/update/check"); check("a download that isn't what GitHub published is refused", r["update"] is None and r["update_last_check"]["status"] == "error", r)
junk = b"MZ" + b"\0" * 4000; real = asset.name; release(body=junk); r = call("/api/update/check"); check("one that doesn't run is refused, and 4.9 carries on", r["update"] is None and version() == "4.9.13", r)
release(); r = call("/api/update/check"); check("5.0 is fetched and tried", (r["update"] or {}).get("version") == V5 and r["update"]["path"] == "five" and r["update"]["changes"][0]["notes"] == ["Rebuilt", "Faster"], (r, log()))
before = cfg(); stop(); check("nothing is running", not info(), info()); start()
check("the next start is ModHub 5.0", wait(up, 60), log()); time.sleep(3); s, c = call("/api/state"), cfg()
check("every modpack came along", c["loadouts"] == before["loadouts"] and c["active_loadout"] == "p2", c["loadouts"]); check("and every install, setting and theme", c["installs"] == before["installs"] and c["theme"] == before["theme"] and c["something_future"] == {"kept": 1}, c)
check("5.0 reads them right", [f["slug"] for f in s["favorites"]] == ["modmenu"] and len(s["installs"]) == 1 and s["just_updated"] == {"from": "4.9.13", "to": V5}, {k: s.get(k) for k in ("favorites", "installs", "just_updated")})
check("your files are untouched", (D / "files/mine.jar").read_bytes() == b"mine" and (D / "world-backups/w.zip").exists() and (H / "g/mods/own.jar").read_bytes() == b"x"); check("the 4.9 library is kept as it was", json.loads((D / "backups/before-5.0/config.json").read_text(encoding="utf-8"))["loadouts"] == before["loadouts"])
five = c["five"]["path"]; check("5.0 is where it should be", Path(five).is_file() and c["five"]["ok"] is True and (("Applications" in five) if MAC else ("ModHub" in five and str(H) in five)), five)
if WIN: same = lambda: (lambda g: os.path.exists(g) and os.path.samefile(g, five))(PS(LNK + "$s.TargetPath")); check("the shortcut opens 5.0", wait(same, 40), (PS(LNK + "$s.TargetPath"), PS("[Environment]::GetFolderPath('Desktop')"), five, log()))
if not WIN and not MAC: check("the shortcut opens 5.0", f'Exec="{five}"' in (H / "Desktop/modhub.desktop").read_text(), (H / "Desktop/modhub.desktop").read_text())
if MAC and old.suffix != ".py": check("the app in Applications is 5.0, and 4.9 is kept", subprocess.run([str(H / "Applications/ModHub.app/Contents/MacOS/ModHub"), "--version"], capture_output=True, text=True).stdout.strip() == "ModHub " + V5 and (D / "app/ModHub 4.9.app").exists())
i = info(); start(cmd if not (MAC and old.suffix != ".py") else [five]).wait(60); time.sleep(3); check("opening the old copy brings 5.0 up, not a second ModHub", info() == i and version() == V5, (info(), i, log()))
check("5.0 offers the way back", s["has_backup"] is True and s["back_to_4"] is True); call("/api/loadouts/create", {"name": "Made in 5"}); r = call("/api/update/undo"); check("it goes back", r.get("restarting") is True, r)
check("4.9 opens again", wait(lambda: version() == "4.9.13", 90), log()); s = call("/api/state"); check("nothing leads back to 5.0 by itself", "/5/" not in str((cfg().get("app_switch") or {}).get("path")).replace("\\", "/"), cfg().get("app_switch")); check("with what you made in 5.0", "Made in 5" in json.dumps(s["loadouts"]), s["loadouts"]); stop(); start(cfg()["five"]["old"]); check("and stays on 4.9 until you say so", wait(lambda: version() == "4.9.13", 60), log())
u = call("/api/state")["update"]; r = call("/api/update/apply", {"path": "five"}); check("5.0 is one click away", (u or {}).get("path") == "five" and wait(up, 90), (u, r, log())); check("nothing was lost on the way", {k: v for k, v in cfg()["loadouts"].items() if k in before["loadouts"]} == before["loadouts"])
stop(); check("closing leaves nothing behind", not info())
# 4.9 is open, and someone opens a 5.0 they downloaded from the website
start([*cfg()["five"]["old"], "--no-auto-update"]); check("(4.9 is open)", wait(lambda: version() == "4.9.13", 60), log()); i = info(); start([five]); check("5.0 asks 4.9 to close, and takes over", wait(lambda: up() and not alive(i), 60), log()); stop()

# two at once: only one runs, and nothing made in either is lost
for gap in (0, .15, .6):
    ps = [start([five]), time.sleep(gap), start([five])]; wait(up, 60); time.sleep(3); left = [p for p in ps if p and p.poll() is None]; check(f"opened twice {gap}s apart, one ModHub runs", len(left) == 1, len(left)); stop()
# 4.9 is open with 5.0 ready, and the player clicks again and again: they get the one that's open
start([*cfg()["five"]["old"], "--no-auto-update"]); wait(lambda: version() == "4.9.13", 60); i = info(); more = []
for _ in range(3): more.append(start(cfg()["five"]["old"])); time.sleep(1)
time.sleep(5); check("clicking again while 4.9 is open shows 4.9", info() == i and version() == "4.9.13" and all(p.poll() is not None for p in more), (info(), i, [p.poll() for p in more], log())); stop()
# an older one that's in the middle of something is never told to quit
class Old(BaseHTTPRequestHandler):
    busy, asked = True, []
    def do_POST(s):
        s.rfile.read(int(s.headers.get("Content-Length") or 0)); Old.asked.append(s.path); d = json.dumps({"ok": True, "app": "modhub", **({} if Old.busy is None else {"busy": Old.busy})}).encode(); s.send_response(200); s.send_header("Content-Length", str(len(d))); s.end_headers(); s.wfile.write(d)
    def log_message(*a): pass
for busy, what in ((True, "a 4.9 that's putting mods in place"), (None, "a 4.9.12, which can't say whether it's busy")):
    Old.busy, Old.asked = busy, []; o = ThreadingHTTPServer(("127.0.0.1", 0), Old); threading.Thread(target=o.serve_forever, daemon=True).start(); note = json.dumps({"port": o.server_port, "token": "x", "pid": 1}); (D / "running.json").write_text(note)
    start([five]); time.sleep(6); check(f"{what} is left to finish", "/api/ping" in Old.asked and "/api/quit" not in Old.asked and (D / "running.json").read_text() == note, Old.asked); o.shutdown(); o.server_close(); check("and 5.0 opens by itself after that", wait(up, 60), log()); stop()
# opened several times while 4.9 is open: once that's closed there's one ModHub, and closing it means closed
Old.busy, Old.asked = None, []; o = ThreadingHTTPServer(("127.0.0.1", 0), Old); threading.Thread(target=o.serve_forever, daemon=True).start(); (D / "running.json").write_text(json.dumps({"port": o.server_port, "token": "x", "pid": 1}))
ps = []
for _ in range(3): ps.append(start([five])); time.sleep(.7)
time.sleep(4); o.shutdown(); o.server_close(); wait(up, 60); time.sleep(6); i = info(); check("three waiting windows become one ModHub", up() and info() == i and all(p.poll() is not None for p in ps), [p.poll() for p in ps]); port = (D / "port").read_text(); check("and its own note is still there", port == str(i["port"]), (port, i))
stop(); time.sleep(12); check("closed means closed", version() is None, log())
if not WIN and not MAC:  # a 5.0 whose window never comes up doesn't leave you with nothing
    good = Path(five).read_bytes(); Path(five).write_bytes(b"#!/bin/sh\nexit 1\n"); got = []
    for _ in range(3): start(cmd); time.sleep(5); got.append(version()); 
    check("after two starts that lead nowhere, 4.9 is back", got == [None, None, "4.9.13"], (got, log())); stop(); tmp = Path(five).with_suffix(".x"); tmp.write_bytes(good); tmp.chmod(0o755); tmp.replace(five)
print(f"{n - len(bad)} of {n} upgrade checks passed"); [print("FAILED:", b) for b in bad]; sys.exit(bool(bad))
