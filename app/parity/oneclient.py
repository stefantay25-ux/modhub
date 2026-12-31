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
    cli("cluster", name or "x", "package", "list"); cli("cluster", name or "x", "--help"); cli("cluster", name or "x", "launch", "--help")
    if name and not (base / name / "mods").is_dir(): u = ask("/api/instances/update", {"id": f"oneclient:real pack {GV}"}); check("before the first start, ModHub asks for it", "Start it there once" in u.get("error", ""), u); cli("cluster", name, "launch", "--offline") if "--offline" in cli("cluster", name, "launch", "--help")[1] else cli("cluster", name, "launch")
    mods = base / (name or "x") / "mods"; print("mods:", sorted(p.name for p in mods.glob("*")) if mods.exists() else "none")
    if mods.is_dir():
        call("/api/favorites/add", {"mod": fav("modmenu")}); call("/api/favorites/remove", {"source": "modrinth", "id": fav("lithium")["id"]}); u = ask("/api/instances/update", {"id": f"oneclient:real pack {GV}"}); names = sorted(p.name for p in mods.glob("*.jar"))
        check("ModHub changes it in place", not u.get("export") and "error" not in u and any("modmenu" in x for x in names) and not any("lithium" in x for x in names), (u.get("error"), names)); c, o = cli("cluster", name, "package", "list"); cli("cluster", name, "launch"); c, o = cli("cluster", name, "package", "list"); names = sorted(p.name for p in mods.glob("*.jar")); print("after OneClient looked:", names)
        check("OneClient keeps those changes", any("modmenu" in x for x in names) and not any("lithium" in x for x in names), (names, o))
finally: srv.kill()
print("oneclient:", "all good" if not bad else bad); sys.exit(bool(bad))
