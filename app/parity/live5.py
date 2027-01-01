"""A published ModHub 5, with nothing pretended: does it put the newest version in place by itself, and open it next time?  live5.py <app> <its version> <newest>"""
import json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
exe, old, new = str(Path(sys.argv[1]).resolve()), sys.argv[2], sys.argv[3].lstrip("v"); T = Path(tempfile.mkdtemp()).resolve(); H = T / "home"; D = H / ".modhub"; D.mkdir(parents=True); [(H / x).mkdir(parents=True, exist_ok=True) for x in ("AppData/Roaming/Microsoft/Windows/Start Menu/Programs", "AppData/Local", "Desktop", "Applications")]
(D / "config.json").write_text(json.dumps({"loadouts": {"main": {"name": "My mods", "favorites": [dict(source="modrinth", id="AANobbMI", slug="sodium", name="Sodium", icon="", desc="", url="https://modrinth.com/mod/sodium", kind="mod")]}}, "active_loadout": "main", "links": False}))
env = {**os.environ, "HOME": str(H), "USERPROFILE": str(H), "APPDATA": str(H / "AppData/Roaming"), "LOCALAPPDATA": str(H / "AppData/Local"), "XDG_DATA_HOME": str(H / ".local/share")}; [env.pop(k, None) for k in ("GH_TOKEN", "GITHUB_TOKEN")]
def call(p): i = json.loads((D / "running.json").read_text()); return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{i['port']}{p}", b"{}", {"X-Token": i["token"]}), timeout=90).read())
def ver():
    try: return call("/api/state")["version"]
    except Exception: return None
def up():
    subprocess.Popen([exe, "--no-browser"], env=env, cwd=H, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); t = time.time(); v = None
    while not v and time.time() - t < 90: time.sleep(1); v = ver()
    call("/api/window/shown"); return v
says = lambda: subprocess.run([exe, "--self-test"], capture_output=True, text=True, env=env).stdout.strip()
seen = []
for n in range(1, 4):
    v = up(); seen.append(v); print(f"start {n}: ModHub {v}", flush=True)
    if v == new: break
    for _ in range(60):
        if says() == "ModHub " + new: print("   put in place while it was open", flush=True); break
        time.sleep(3)
    call("/api/quit"); time.sleep(5)
s = call("/api/state"); ok = v == new and seen[0] == old and "sodium" in json.dumps(s["favorites"]); print("just updated:", s["just_updated"], "| launchers:", len(s["launchers"])); call("/api/quit"); print("LIVE UPDATE FROM " + old, "WORKS" if ok else "FAILED"); sys.exit(not ok)
