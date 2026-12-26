"""Start-up, memory and install time with 60 ms added to every request, like a normal home connection."""
import json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
H = Path(__file__).parent; sys.path.insert(0, str(H)); import fakenet
T = Path("/tmp/speed"); shutil.rmtree(T, ignore_errors=True)
env = {**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7710", "DELAY": "0.06"}
net = subprocess.Popen([sys.executable, H / "fakenet.py", "7710"], env=env); time.sleep(1)
for name, port, cmd in (("python", 7711, [sys.executable, str(H / "pyrun.py"), "7711"]), ("rust", 7712, [str(H.parent / "target/debug/modhub"), "--no-browser"])):
    h = T / name; d = h / ".modhub"; d.mkdir(parents=True); (d / "session-key").write_text("k" * 32)
    fav = lambda p: dict(source="modrinth", id=p, slug=p, name=p, url="u", kind="mod")
    (d / "config.json").write_text(json.dumps({"loadouts": {"a": {"name": "A", "favorites": [fav(p) for p in ("SOD", "LITH", "MM", "HID", "FAPI", "SLOW")]}}}))
    (d / "versions-cache.json").write_text('[{"v":"1.21.1","type":"release"}]')
    t = time.time(); p = subprocess.Popen(cmd, env={**env, "HOME": str(h), "MODHUB_DATA": str(d), "MODHUB_PORT": str(port)}, stdout=-3, stderr=-3)
    def ask(path, body={}):
        r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"X-Token": "k" * 32}); return json.loads(urllib.request.urlopen(r).read())
    while True:
        try: ask("/api/state"); break
        except OSError: time.sleep(.002)
    start = time.time() - t
    t = time.time(); j = ask("/api/install", {"version": "1.21.1", "loader": "fabric", "launcher": "folder", "folder": str(h / "mods")})["job"]
    while not (v := ask("/api/job", {"id": j}))["done"]: time.sleep(.01)
    took = time.time() - t; mem = next(l for l in open(f"/proc/{p.pid}/status") if l.startswith("VmRSS")).split()[1]
    print(f"{name}: ready in {start:.2f}s, install {took:.2f}s ({v['error'] or 'ok'}), memory {int(mem) / 1024:.0f} MB"); p.kill()
net.kill()
