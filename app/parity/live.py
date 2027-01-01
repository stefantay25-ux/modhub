"""The published 4.9.12, with nothing pretended: does it find 5.0 by itself and move over?"""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
cmd = [str(Path(x).resolve()) if i == 0 or x.endswith(".py") else x for i, x in enumerate(sys.argv[1:])]; WIN = os.name == "nt"
T = Path(tempfile.mkdtemp()).resolve(); H = T / "home"; D = H / ".modhub"; D.mkdir(parents=True); [(H / x).mkdir(parents=True, exist_ok=True) for x in ("AppData/Roaming", "AppData/Local", "Desktop", "Applications")]
(D / "config.json").write_text(json.dumps({"loadouts": {"main": {"name": "My mods", "favorites": [dict(source="modrinth", id="AANobbMI", slug="sodium", name="Sodium", icon="", desc="", url="https://modrinth.com/mod/sodium", kind="mod")]}}, "active_loadout": "main", "links": False}))
env = {**os.environ, "HOME": str(H), "USERPROFILE": str(H), "APPDATA": str(H / "AppData/Roaming"), "LOCALAPPDATA": str(H / "AppData/Local"), "XDG_DATA_HOME": str(H / ".local/share"), "PYTHONUTF8": "1"}
def call(p): i = json.loads((D / "running.json").read_text()); return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{i['port']}{p}", b"{}", {"X-Token": i["token"]}), timeout=90).read())
def ver():
    try: return call("/api/state")["version"]
    except Exception: return None
def start(): subprocess.Popen([*cmd, "--no-browser"], env=env, cwd=H, stdout=open(T / "out.log", "a"), stderr=subprocess.STDOUT)
def limit():  # GitHub answers 60 questions an hour for each internet address, and these machines share theirs
    try: r = json.loads(urllib.request.urlopen("https://api.github.com/rate_limit", timeout=30).read())["resources"]["core"]; return f"{r['remaining']} of {r['limit']} left, new ones in {round((r['reset'] - time.time()) / 60)} min"
    except Exception as e: return repr(e)
print("GitHub's limit here:", limit(), flush=True)
for n in range(1, 6):
    start(); t = time.time(); v = None
    while not v and time.time() - t < 90: time.sleep(1); v = ver()
    print(f"start {n}: ModHub {v}", flush=True)
    if (v or "").startswith("5"): break
    for _ in range(40):
        c = json.loads((D / "config.json").read_text(encoding="utf-8")); 
        if list((D / "updates").glob("modhub-4.9.13.py")) or (c.get("five") or {}).get("version"): break
        time.sleep(3)
    print("   ready next time:", [x.name for x in (D / "updates").glob("modhub-*.py")], c.get("five", {}).get("version"), c.get("update_last_check"), flush=True)
    if (c.get("update_last_check") or {}).get("status") == "error": print("   GitHub's limit here:", limit(), "\n   ", "\n    ".join((T / "out.log").read_text(errors="replace").strip().splitlines()[-4:]), flush=True)
    try: call("/api/quit")
    except Exception: pass
    time.sleep(5)
s = call("/api/state"); print("modpacks:", [(l["name"], l["count"]) for l in s["loadouts"]] if isinstance(s["loadouts"], list) else s["loadouts"], "| just updated:", s["just_updated"]); call("/api/quit"); ok = (v or "").startswith("5") and "sodium" in json.dumps(s["favorites"]); print("LIVE UPDATE", "WORKS" if ok else "FAILED"); sys.exit(not ok)
