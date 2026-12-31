"""The real OneClient (its own command-line app, from its releases) imports a pack ModHub made. Does ModHub find it, and does OneClient see later changes?
   oneclient.py <oneclient-cli>"""
import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, shutil
from pathlib import Path
HERE = Path(__file__).resolve().parent; one = str(Path(sys.argv[1]).resolve()); bad = []; H = Path(tempfile.mkdtemp()).resolve() / "home"; D = H / ".modhub"; D.mkdir(parents=True); GV = "1.21.1"
def check(w, good, more=""): print("  ok  " if good else "  FAIL", w, "" if good else f"| {str(more)[:1500]}", flush=True); bad.append(w) if not good else None
env = {**os.environ, "HOME": str(H), "XDG_DATA_HOME": str(H / ".local/share"), "XDG_CONFIG_HOME": str(H / ".config"), "MODHUB_DATA": str(D), "MODHUB_PORT": "7799", "MODHUB_NO_OPEN": "1", "MODHUB_TEST_RUNNING": str(H / "none"), "NO_COLOR": "1"}
def cli(*a, t=600):
    r = subprocess.run([one, *a], env=env, capture_output=True, text=True, timeout=t, stdin=subprocess.DEVNULL); out = (r.stdout + r.stderr).strip(); print("$ oneclient", *a, "->", r.returncode); print("   ", out[-1800:].replace("\n", "\n    "), flush=True); return r.returncode, out
def mr(p): return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.modrinth.com/v2/" + p, headers={"User-Agent": "stefantay25-ux/modhub tests"}), timeout=60).read())
def fav(s): p = mr("project/" + s); return dict(source="modrinth", id=p["id"], slug=s, name=p["title"], icon="", desc="", url="https://modrinth.com/mod/" + s, kind="mod")
(D / "session-key").write_text("k" * 32); (D / "config.json").write_text(json.dumps({"loadouts": {"a": {"name": "Real pack", "favorites": [fav("sodium"), fav("lithium")]}}, "active_loadout": "a"}))
def call(path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:7799{path}", json.dumps(body or {}).encode(), {"X-Token": "k" * 32})
    try: return json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e: return json.loads(e.read())
def ask(path, body=None):
    v = call(path, body)
    while "job" in v:
        j = call("/api/job", {"id": v["job"]})
        if j["done"]: return j["result"] if not j["error"] else {"error": j["error"]}
        time.sleep(.3)
    return v
srv = subprocess.Popen([str(HERE.parent / "target/debug/modhub"), "--no-browser"], env=env)
try:
    time.sleep(3); cli("--version"); cli("setup", "--accept-terms", "--skip-import", "--skip-login")
    st = {l["id"]: l for l in call("/api/state")["launchers"]}; check("ModHub finds OneClient", st["oneclient"]["found"] is True, (call("/api/state")["default_paths"]["oneclient"], [str(p) for p in H.rglob("settings.json")]))
    r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "oneclient"}); check("the pack is built", r.get("export") is True, r)
    c, o = cli("import", "file", r["open"]); 
    if c: c, o = cli("import", "modpack", r["open"], "--force")
    check("OneClient imports it", c == 0, o); base = Path(call("/api/state")["default_paths"]["oneclient"]) / "clusters"
    print("clusters:", [str(p.relative_to(base)) for p in sorted(base.rglob("*")) if p.is_file() and "/assets/" not in str(p)][:80])
    cli("clusters", "list"); name = next((d.name for d in base.iterdir() if (d / "config/modhub-pack.json").exists()), None); check("ModHub's mark is where it looks for it", name, [str(p) for p in H.rglob("modhub-pack.json")])
    c, o = cli("cluster", name or "x", "package", "list"); check("OneClient knows both mods", "Lithium" in o and "Sodium" in o, o)
    # The game can't be started here (that needs a Minecraft account), so what OneClient does with changes after that isn't tested by this.
    mods = base / (name or "x") / "mods"; check("it keeps the mods to itself until the first start", not list(mods.glob("*.jar")), list(mods.glob("*")))
    u = ask("/api/instances/update", {"id": f"oneclient:real pack {GV}"}); check("so ModHub asks for that first, and changes nothing", "Start it there once" in u.get("error", "") and not list(mods.glob("*.jar")), u)
finally: srv.kill()
print("oneclient:", "all good" if not bad else bad); sys.exit(bool(bad))
