"""Ask the Python and the Rust ModHub the same things, and compare every answer and every file."""
import hashlib, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request, zipfile
from pathlib import Path
HERE = Path(__file__).parent; T = Path("/tmp/parity"); shutil.rmtree(T, ignore_errors=True)
sys.path.insert(0, str(HERE)); import fakenet
GV = fakenet.GV
fav = lambda p: dict(source="modrinth", id=p, slug=fakenet.P[p]["slug"], name=fakenet.P[p]["title"], icon="", desc="", url="https://modrinth.com/x", kind=fakenet.P[p]["project_type"])
env = {**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7700", "MODHUB_NO_OPEN": "1"}
procs = [subprocess.Popen([sys.executable, HERE / "fakenet.py", "7700"], env=env)]
S = {}
for name, port, cmd in [("py", 7701, [sys.executable, str(HERE / "pyrun.py"), "7701"]), ("rs", 7702, [str(HERE.parent / "target/debug/modhub"), "--no-browser"])]:
    h = T / name; d = h / ".modhub"; (d / "files/mine").mkdir(parents=True)
    (d / "session-key").write_text("k" * 32); (d / "files/mine/mine.jar").write_bytes(fakenet.jar(fakenet.fm("mymod", "1.0", "My Mod")))
    (d / "files/dupe").mkdir(); (d / "files/dupe/dupe.jar").write_bytes(fakenet.jar(fakenet.fm("modmenu", "10.0")))
    local = lambda i, n: dict(source="local", id=i, name=n, kind="mod", files=[{"version": "any", "file": i + ".jar"}])
    (d / "config.json").write_text(json.dumps({"cf_key": "zz", "mystery_setting": {"keep": 1}, "theme": {"accent": "custom", "custom": "#12AB9f", "strength": 200}, "seen_newest": "1.20.1", "active_loadout": "nope",
        "loadouts": {"a": {"name": "Everything", "cover": {"mat": 3, "letter": "E", "custom": False}, "favorites": [fav(p) for p in ("SOD", "IRIS", "LITH", "SLOW", "NEED", "OLD", "RP", "SH", "EVIL", "MM")] + [local("mine", "My Mod"), local("dupe", "Old menu"), local("lost", "Lost")]},
                     "b": {"name": "Tiny", "favorites": [fav("MM"), {"source": "curseforge", "id": 77, "name": "CF thing"}]}, "q": {"name": "Quilt", "favorites": [fav("QM"), fav("SOD")]}}}))
    mc = h / ".minecraft"; (mc / "versions/1.21.1-forge-52").mkdir(parents=True); (mc / "launcher_profiles.json").write_text('{"profiles": {"x": {"name": "Mine"}}, "settings": {"a": 1}}')
    (mc / "config").mkdir(); (mc / "config/m.toml").write_text("a=1"); (mc / "options.txt").write_text("fov:1")
    os.utime(mc / "options.txt", (1.7e9, 1.7e9))
    (h / ".local/share/PrismLauncher/instances").mkdir(parents=True)
    im = h / "Pack 1.21.1/mods"; im.mkdir(parents=True)
    for k, n in (("FAPI", "a.jar"), ("SOD", "b.jar")): (im / n).write_bytes(next(v for kk, v in fakenet.F.items() if kk.startswith(k)))
    (im / "my-own-1.21.1.jar").write_bytes(fakenet.jar(fakenet.fm("own", "1")))
    fl = h / "loose/mods"; fl.mkdir(parents=True); (fl / "forgey.jar").write_bytes(fakenet.jar(toml='[[mods]]\nmodId="forgey"\nversion="${file.jarVersion}"\n[[dependencies.forgey]]\nmodId="forge"\nmandatory=true\n', mf="Implementation-Version: 3.1\n"))
    procs.append(subprocess.Popen(cmd, env={**env, "HOME": str(h), "MODHUB_DATA": str(d), "MODHUB_PORT": str(port)}, stdout=open(T / f"{name}.log", "w"), stderr=subprocess.STDOUT)); S[name] = (h, port)
time.sleep(2.5)
def one(name, path, body):
    h, port = S[name]
    body = json.loads(json.dumps(body).replace("$H", str(h)))
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"X-Token": "k" * 32})
    try: out = json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e: out = {"HTTP": e.code, **json.loads(e.read())}
    if "job" in out:
        while True:
            j = one(name, "/api/job", {"id": out["job"]})
            if j["done"]: j.pop("lines"); j.pop("next"); return j
            time.sleep(.03)
    return out
SKIP = {"changelog_all", "version", "frozen", "features"}
def norm(v, h):
    if isinstance(v, dict): return {k: norm(x, h) for k, x in v.items() if not (k in ("updated", "installed", "at", "since", "played", "modified", "changes_at", "partner_date", "created", "lastUsed", "checked_sig", "uploaded") and k != "updated_list")or (k == "updated" and isinstance(x, list))}
    if isinstance(v, list): return [norm(x, h) for x in v]
    if isinstance(v, str): return v.replace(str(h), "$H")
    return v
bad = total = 0
def diff(a, b, p=""):
    if type(a) != type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))): return [f"{p}: py={str(a)[:150]!r} rs={str(b)[:150]!r}"]
    if isinstance(a, dict):
        r = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b: r.append(f"{p}.{k}: only in {'rs' if k in b else 'py'} = {str(a.get(k, b.get(k)))[:120]}")
            else: r += diff(a[k], b[k], f"{p}.{k}")
        return r
    if isinstance(a, list):
        if len(a) != len(b): return [f"{p}: {len(a)} vs {len(b)} items: py={str(a)[:300]} rs={str(b)[:300]}"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f"{p}[{i}]")]
    return [] if a == b else [f"{p}: py={str(a)[:200]!r} rs={str(b)[:200]!r}"]
STATE_ONLY = {"version", "changelog", "features", "frozen", "in_window", "shortcut_done", "links", "app_switch", "webview_installed", "native_prompt_dismissed", "clip_detect", "update_auto", "release_name", "update", "update_last_check", "checking", "newest_check"}
def report(label, d):
    global bad, total
    total += 1
    if d: bad += 1; print("DIFF", label); [print("    ", x) for x in d[:12]]
def both(path, body=None, label=None):
    a, b = (norm(one(n, path, body or {}), S[n][0]) for n in S)
    if "loadouts" in a and "launchers" in a:
        for x in (a, b): [x.pop(k, None) for k in STATE_ONLY]
    report(label or f"{path} {json.dumps(body or {})[:90]}", diff(a, b)); return a, b
def tree(name):
    h = S[name][0]; out = {}
    for f in sorted(h.rglob("*")):
        rel = str(f.relative_to(h))
        if not f.is_file() or rel.startswith((".modhub/icons", ".modhub/session", ".modhub/startup", ".modhub/port", ".cache", ".modhub/versions")) or rel.endswith((".tmp", ".log")): continue
        if f.suffix in (".json", ".modhub-backup"):
            v = norm(json.loads(f.read_text()), h)
            if rel == ".modhub/config.json": [v.pop(k, None) for k in ("update_last_check", "notice", "newest_check", "endpoints")]
            if "profiles" in v: v["profiles"] = sorted(v["profiles"].values(), key=str)
            out[rel] = v
        elif f.suffix in (".mrpack",) or "curseforge" in rel:
            z = zipfile.ZipFile(f); out[rel] = {n: (norm(json.loads(z.read(n)), h) if n.endswith(".json") else hashlib.sha1(z.read(n)).hexdigest()) for n in z.namelist()}
        else: out[rel] = hashlib.sha1(f.read_bytes()).hexdigest()
    return out
def files(label): report("files after " + label, diff(tree("py"), tree("rs")))
try:
    both("/api/state")
    for b in ({"q": "sod", "loader": "fabric"}, {"q": "", "kind": "shader"}, {"q": "é&x=1"}): both("/api/search", b)
    both("/api/discover", {"version": GV, "loader": "fabric"}); both("/api/discover", {"version": "", "loader": "zzz", "kind": "shader"})
    for i in ("SOD", "lithium", "nope", "../x"): both("/api/project", {"id": i, "version": GV, "loader": "fabric"})
    both("/api/check", {"version": GV, "loader": "fabric"}); both("/api/check", {"version": GV, "loader": "quilt"}); both("/api/check", {"version": "1.20.1", "loader": "forge"})
    both("/api/install", {"version": GV, "loader": "fabric", "launcher": "official", "settings_from": "$H/.minecraft"}); files("install to Minecraft Launcher"); both("/api/state")
    both("/api/instances/update", {"id": f"official:everything {GV}"}, "install again changes nothing"); files("installing again")
    both("/api/install", {"version": GV, "loader": "fabric", "launcher": "prism", "name": "My: Pack?", "title": "Shown"}); files("install to Prism")
    both("/api/install", {"version": GV, "loader": "fabric", "launcher": "folder", "folder": "$H/loose/mods", "loadout": "b"}); files("install to a folder")
    for l in ("modrinth", "curseforge"): both("/api/install", {"version": GV, "loader": "fabric", "launcher": l, "loadout": "b"}); files("export for " + l)
    for b in ({"version": "", "loader": "fabric"}, {"version": GV, "loader": "x"}, {"version": GV, "loader": "fabric", "launcher": "x"}, {"version": GV, "loader": "forge", "launcher": "lunar", "folder": "$H/l"},
              {"version": "9.9", "loader": "fabric", "launcher": "official"}, {"version": GV, "loader": "quilt", "launcher": "folder", "folder": "$H/q/mods", "loadout": "q"}): both("/api/install", b)
    files("odd installs")
    for n in S:  # one copy goes stale: an older Sodium by hand, as if installed weeks ago
        m = S[n][0] / "loose/mods"; man = json.loads((m / ".modhub.json").read_text()); old = man["modrinth:MM"]; os.replace(m / old, m / "modmenu-9.jar"); man["modrinth:MM"] = "modmenu-9.jar"
        (m / ".modhub.json").write_text(json.dumps(man)); (m / ".modhub-versions.json").write_text('{"modrinth:MM": "9"}')
    both("/api/mods/updates"); both("/api/mods/updates/apply", {}); files("applying updates"); both("/api/state")
    both("/api/instances/update_all"); both("/api/instances/check", {"id": f"prism:my: pack?"}); files("update all")
    both("/api/mod_folders"); both("/api/settings_sources"); both("/api/import", {"folder": "$H/Pack 1.21.1/mods"}); both("/api/import", {"folder": "$H/none"}); files("import")
    both("/api/perf", {"loader": "fabric", "version": GV}); both("/api/perf/add", {"ids": ["LITH", "SOD"]})
    both("/api/favorites/add", {"mod": fav("QM")}); both("/api/favorites/add", {"mod": {"id": 1}}); both("/api/favorites/remove", {"source": "local", "id": "mine"}); files("removing your own file")
    both("/api/loadouts/create", {"name": " tiny "}); both("/api/loadouts/rename", {"id": "b", "name": "Small"}); both("/api/loadouts/switch", {"id": "b"}); both("/api/loadouts/switch", {"id": "zz"}); both("/api/loadouts/delete", {"id": "b"}); files("loadout changes")
    both("/api/watch/add", {"mod": fav("OLD"), "version": GV, "loader": "fabric", "auto": True}); both("/api/watch/add", {"mod": fav("MM"), "version": GV}); both("/api/watch/auto", {"wk": f"modrinth:OLD|{GV}|fabric", "on": False}); both("/api/watch/check"); both("/api/caught_up/dismiss", {"key": "modrinth:MM", "version": GV}); both("/api/watch/remove", {"wk": f"modrinth:OLD|{GV}|fabric"})
    for b in ({"accent": "ocean", "strength": "33"}, {"accent": "<x>", "mode": "light", "junk": 1}, {"reset": True}): both("/api/theme", b)
    both("/api/settings", {"loader": "quilt", "paths": {"prism": " /x ", "official": ""}}); both("/api/settings", {"paths": {}})
    both("/api/secret", {"name": "void"}); both("/api/secret", {"name": "zz"}); both("/api/problems/turn_off", {"id": "folder:" + "$H/loose/mods".lower(), "file": "x.jar"}); both("/api/versions"); both("/api/versions/seen"); both("/api/notice/dismiss")
    iid = next(r["id"] for r in one("py", "/api/state", {})["installs"] if r["launcher"] == "official")
    both("/api/problems/turn_off", {"id": iid, "file": "../../modmenu-11.0.jar"}); both("/api/instances/update", {"id": iid}); files("turning a mod off"); both("/api/instances/remove", {"id": iid}); files("everything")
finally:
    [p.kill() for p in procs]
print(f"{total - bad} of {total} checks identical")
