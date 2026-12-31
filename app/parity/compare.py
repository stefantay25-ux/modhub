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
    fl = h / "loose/mods"; fl.mkdir(parents=True)  # (mods you add yourself are left alone since 5.0: see features.py)
    procs.append(subprocess.Popen(cmd, env={**env, "HOME": str(h), "MODHUB_DATA": str(d), "MODHUB_PORT": str(port)}, stdout=open(T / f"{name}.log", "w"), stderr=subprocess.STDOUT)); S[name] = (h, port)
import socket
for port in (7700, 7701, 7702):
    for _ in range(600):
        try: socket.create_connection(("127.0.0.1", port), 1).close(); break
        except OSError: time.sleep(.05)
time.sleep(1.5)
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
WORDS = [("That loadout doesn't exist.", "That modpack doesn't exist."), ('Give the loadout a name.', 'Give the modpack a name.'), ('You already have a loadout called', 'You already have a modpack called'), ("New loadout's picture wasn't kept", "New modpack's picture wasn't kept"), ("That loadout isn't there any more.", "That modpack isn't there any more."), ('Your library is empty. Add some mods in Library first.', 'Your modpack is empty. Add some mods on My mods first.'), ('(not in the loadout any more)', '(not in the modpack any more)'), ('The loadout "', 'The modpack "'), (' is empty. Add some mods in Library first.', ' is empty. Add some mods on My mods first.'), ("The instance to copy settings from isn't there any more.", "The place to copy settings from isn't there any more."), ('Give the instance a name.', 'Give it a name.'), ("That instance isn't in the list any more.", "That isn't in the list any more."), ('You already have an instance called', 'You already have one called'), ("ModHub doesn't know that instance any more.", "ModHub doesn't know that one any more."), ('Instances appear here after you install.', 'What you install appears here.'), ("That item isn't in your library any more.", "That isn't in your modpack any more."), ('None of your instances for that version use this mod. Install for it from the Install page.', "Nothing you've installed for that version uses this mod. Add it from the Install page."), ('ModHub can only look inside instances it installed into a folder.', 'ModHub can only look inside what it installed into a folder.'), ("That mod isn't in this instance any more.", "That mod isn't in there any more."), ('ModHub can only check instances it installed into a folder.', 'ModHub can only check what it installed into a folder.'), ("That instance's folder isn't there any more.", "Its folder isn't there any more.")]  # 5.0 says these in simpler words
def reword(s):
    for a, b in WORDS: s = s.replace(a, b)
    return s
def norm(v, h):
    if isinstance(v, dict) and "accent" in v and "strength" in v: v = {k: x for k, x in v.items() if k not in ("contrast", "vision")}
    if isinstance(v, dict): return {k.replace(str(h), "$H"): norm(x, h) for k, x in v.items() if not (k in ("updated", "installed", "at", "since", "played", "modified", "changes_at", "partner_date", "created", "lastUsed", "checked_sig", "picked", "pending", "library_note", "unfinished", "since_5", "back_to_4", "tip", "hashes", "crash_sig", "orphan", "uploaded", "added_at", "crash_seen", "keys", "token", "checked", "added") and not (k == "added" and isinstance(x, (list, int))) and not (k == "keys" and isinstance(x, (int, bool))) and k != "updated_list")or (k == "updated" and isinstance(x, list))}
    if isinstance(v, list): return [norm(x, h) for x in v]
    if isinstance(v, str): return reword(v.replace(str(h), "$H"))
    return v
def plain(v, side=None):
    """ModHub picks random ids, so call each by its name instead. The version differs too."""
    names = {}
    for n in ([side] if side else S):
        try: los = json.loads((S[n][0] / ".modhub/config.json").read_text())["loadouts"]
        except (OSError, ValueError): continue
        for k, lo in los.items():
            names[k] = "loadout " + lo["name"] if len(k) == 8 else k
            for f in lo["favorites"]:
                if len(str(f["id"])) == 12: names[str(f["id"])] = "file " + f["name"]
    t = re.sub(r"\b(?:[0-9a-f]{12}|[0-9a-f]{8})\b", lambda m: names.get(m[0], "some-id"), json.dumps(v))
    return json.loads(re.sub(r"Made with ModHub [\w.-]+", "Made with ModHub", t))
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
STATE_ONLY = {"packs", "language", "feedback", "pop_share", "live_enabled", "theme_extra", "has_backup", "just_updated", "dev_features", "native_broken", "version", "changelog", "features", "frozen", "in_window", "shortcut_done", "links", "app_switch", "webview_installed", "native_prompt_dismissed", "clip_detect", "update_auto", "release_name", "update", "update_last_check", "checking", "newest_check"}
def report(label, d):
    global bad, total
    total += 1
    if d: bad += 1; print("DIFF", label); [print("    ", x) for x in d[:12]]
def both(path, body=None, label=None):
    a, b = (norm(one(n, path, body or {}), S[n][0]) for n in S)
    if "loadouts" in a and "launchers" in a:
        for x in (a, b): [x.pop(k, None) for k in STATE_ONLY]
        # 5.1 knows many more launchers: the ones both have still have to be the same
        old = {l["id"]: l for l in a["launchers"]}; b["launchers"] = [{k: v for k, v in l.items() if k in old[l["id"]]} for l in b["launchers"] if l["id"] in old]
        for l in a["launchers"] + b["launchers"]: l.pop("desc") if l["id"] == "lunar" else None
        b["default_paths"] = {k: v for k, v in b["default_paths"].items() if k in a["default_paths"]}
    if isinstance(b.get("result"), dict) and path == "/api/install" or path == "/api/instances/update": b["result"].pop("launcher", None) if isinstance(b.get("result"), dict) else None
    a, b = plain(a), plain(b)
    report(label or f"{path} {json.dumps(body or {})[:90]}", diff(a, b)); return a, b
def tree(name):
    h = S[name][0]; out = {}
    for f in sorted(h.rglob("*")):
        rel = str(f.relative_to(h))
        if not f.is_file() or rel.startswith((".modhub/library-backups", ".modhub/backups/before-5", ".modhub/running.json", ".modhub/running.lock", ".modhub/sync-", ".modhub/config-backups", ".modhub/unfinished", ".modhub/config.json.previous", ".modhub/icons", ".modhub/session", ".modhub/startup", ".modhub/port", ".cache", ".modhub/versions")) or rel.endswith((".tmp", ".log", "modhub-pack.json", "modhub-instance.json", ".modhub", ".pickle")) or rel.startswith((".modhub/timemachine", ".modhub/game", ".modhub/share")): continue
        if f.suffix in (".json", ".modhub-backup"):
            v = norm(json.loads(f.read_text()), h)
            if rel == ".modhub/config.json": [v.pop(k, None) for k in ("update_last_check", "notice", "newest_check", "endpoints")]
            if "profiles" in v: v["profiles"] = sorted(v["profiles"].values(), key=str)
            out[rel] = v
        elif f.suffix in (".mrpack",) or "curseforge" in rel:
            z = zipfile.ZipFile(f); out[rel] = {n: (norm(json.loads(z.read(n)), h) if n.endswith(".json") else hashlib.sha1(z.read(n)).hexdigest()) for n in z.namelist() if not n.endswith("modhub-pack.json")}
        elif f.suffix == ".zip" and "backup" in rel:
            z = zipfile.ZipFile(f); out[rel] = {n: (norm(json.loads(z.read(n)), h) if n.endswith(".json") else hashlib.sha1(z.read(n)).hexdigest()) for n in sorted(z.namelist())}; out[rel]["modhub-backup.json"].pop("app_version")
        else: out[rel] = hashlib.sha1(f.read_bytes()).hexdigest()
    return plain(out, name)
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
    for b in ({"version": "", "loader": "fabric"}, {"version": GV, "loader": "x"}, {"version": GV, "loader": "fabric", "launcher": "x"},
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
    both("/api/problems/turn_off", {"id": iid, "file": "../../modmenu-11.0.jar"}); 
    for n in S:  # 5.0 takes mods you removed out of the instance; the old version left them, so start both without it
        m = S[n][0] / ".minecraft/modhub-instances" / f"Everything {GV}/mods"; (m / "mine.jar").unlink(); j = json.loads((m / ".modhub.json").read_text()); j.pop("local:mine"); (m / ".modhub.json").write_text(json.dumps(j))
    both("/api/instances/update", {"id": iid}); files("turning a mod off"); both("/api/instances/remove", {"id": iid}); files("everything")
    # ---- the rest of ModHub ----
    from PIL import Image; import base64, io
    def get(name, path):
        try: return urllib.request.urlopen(f"http://127.0.0.1:{S[name][1]}{path}").read()
        except urllib.error.HTTPError as e: return str(e.code).encode()
    def pic(path):
        a, b = (Image.open(io.BytesIO(get(n, path))).convert("RGBA").tobytes() for n in S); report("picture " + path, [] if a == b else ["pixels differ"])
    pic("/icon.png")
    for i in range(24): pic(f"/cover/lo{i}.png")
    for p in ("ore", "bricks", "planks", "checks", "stripes", "smooth", "junk"): pic(f"/cover-preview.png?id=x{p}&pattern={p}&emblem=sword&mat=3"); pic(f"/cover-preview.png?id=a&pattern={p}&emblem=letter&hex=%2312ab{len(p):02x}")
    for e in ("pickaxe", "heart", "star", "gem", "flame", "leaf", "shield", "house", "potion", "none"): pic(f"/cover-preview.png?id=z&emblem={e}&seed=abc")
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789": pic(f"/cover-preview.png?emblem=letter&letter={ch}")
    b1 = io.BytesIO(); Image.new("RGB", (32, 32), (9, 99, 200)).save(b1, "PNG"); png = base64.b64encode(b1.getvalue()).decode()
    act = one("py", "/api/state", {})["active_loadout"]
    for b in ({"action": "material", "mat": 2}, {"action": "material", "mat": 99}, {"action": "set", "opts": {"hex": "#AABBCC", "emblem": "gem", "x": 1}}, {"action": "zz"}, {"action": "image", "data": "nope"}, {"action": "reset"}): both("/api/loadouts/cover", {"id": act, **b})
    both("/api/loadouts/cover", {"id": "nope", "action": "reset"})
    for n in S: one(n, "/api/loadouts/cover", {"id": act, "action": "image", "data": png})
    pic(f"/cover/{act}.png"); [one(n, "/api/loadouts/cover", {"id": act, "action": "reset"}) for n in S]
    def up(name, fn, data, q="", path="/api/local/upload"):
        r = urllib.request.Request(f"http://127.0.0.1:{S[name][1]}{path}{q}", data, {"X-Token": "k" * 32, "X-Filename": urllib.parse.quote(fn)})
        try: return json.loads(urllib.request.urlopen(r).read())
        except urllib.error.HTTPError as e: return {"HTTP": e.code, **json.loads(e.read())}
    def upload(fn, data, q=""):
        ids = {}; out = []
        for n in S:
            v = norm(up(n, fn, data, q), S[n][0]); [v.pop(k, None) for k in STATE_ONLY]; ids = {}
            out.append(json.loads(re.sub(r"\b[0-9a-f]{12}\b", lambda m: ids.setdefault(m[0], f"id{len(ids)}"), json.dumps(v))))
        report(f"upload {fn}", diff(*out)); return out
    J = fakenet.jar
    upload("cool-mod-1.21.1.jar", J(fakenet.fm("cool", "2.0", "Cool", icon="i.png", depends={"minecraft": "~1.20"}))); upload("cool 2.jar", J(fakenet.fm("cool", "2.1", "Cool")), "?version=1.20.1")
    upload("forge-thing.jar", J(toml='[[mods]]\nmodId="ft"\nversion="1"\ndisplayName="Forge Thing"\nlogoFile="l.png"\n[[dependencies.ft]]\nmodId="minecraft"\nversionRange="[1.20.1,1.21)"\n'))
    upload("q.jar", J(quilt=dict(quilt_loader=dict(id="qq", version="1", metadata=dict(name="QQ", icon={"16": "a.png", "128": "b.png"}), depends=[{"id": "minecraft", "versions": ">=1.21.1"}]))))
    def zz(**f):
        b = io.BytesIO(); z = zipfile.ZipFile(b, "w"); [z.writestr(zipfile.ZipInfo(k.replace("__", "/").replace("_dot_", ".")), v) for k, v in f.items()]; z.close(); return b.getvalue()
    upload("pack.zip", zz(pack_dot_mcmeta='{"pack":{"description":"\u00a7aNice pack"}}', pack_dot_png=b1.getvalue())); upload("sh.zip", zz(shaders__final_dot_fsh="x")); upload("bad.jar", b"nope"); upload("x.exe", b"nope"); upload("noid-26.1.jar", J())
    files("uploads")
    ids = {n: [f["id"] for f in one(n, "/api/state", {})["favorites"] if f["source"] == "local"] for n in S}
    for path, extra in (("/api/local/version", {"version": "1.19"}), ("/api/local/remove_file", {})):
        for n in S: one(n, path, {"id": ids[n][-1], "file": "noid-26.1.jar", **extra})
        files(path)
    both("/api/local/remove_file", {"id": "nope", "file": "x"})
    # sharing: each reads the other's codes
    codes = {n: one(n, "/api/share/code", {"loadout": "a"}) for n in S}
    import zlib; read = lambda c: json.loads(zlib.decompress(base64.urlsafe_b64decode(c["code"][4:] + "=" * (-len(c["code"][4:]) % 4))))
    report("share codes hold the same pack", diff(read(codes["py"]), read(codes["rs"]))); report("share code counts", diff({k: v for k, v in codes["py"].items() if k != "code"}, {k: v for k, v in codes["rs"].items() if k != "code"}))
    for c in (codes["rs"]["code"], "hey look " + codes["py"]["code"] + " !", "MH1-abcdefghijk", "hello", "MH1L-abcdefghij"): both("/api/share/preview", {"code": c})
    def imp(mode, name=None):
        r = {n: one(n, "/api/share/import", {"token": one(n, "/api/share/preview", {"code": codes["py"]["code"]})["token"], "mode": mode, "name": name}) for n in S}
        report("import " + mode, diff({k: r["py"][k] for k in ("added", "own", "loadout", "following")}, {k: r["rs"][k] for k in ("added", "own", "loadout", "following")}))
    imp("new"); imp("new"); imp("add"); imp("new", " Mine "); both("/api/share/import", {"token": "x"}); both("/api/share/mrpack", {"loadout": "a", "version": GV, "loader": "fabric"}); both("/api/share/mrpack", {"loadout": "a", "version": "", "loader": "fabric"})
    mr = {n: next((S[n][0] / ".modhub/exports").glob("Everything*.mrpack"), None) or next(S[n][0].rglob("Everything*.mrpack")) for n in S}
    a, b = ({x: (json.loads(z.read(x)) if x.endswith(".json") else len(z.read(x))) for x in z.namelist()} for z in (zipfile.ZipFile(mr[n]) for n in S)); [x["modrinth.index.json"].pop("summary") for x in (a, b)]; report("mrpack contents", diff(a, b))
    prev = [up(n, "p.mrpack", mr["rs"].read_bytes())["share"] for n in S]; [p.pop("token") for p in prev]; report("open a .mrpack", diff(*prev))
    both("/api/backup/save"); bk = {n: next(p for p in S[n][0].rglob("ModHub-backup-*.zip")) for n in S}
    for n in S: one(n, "/api/loadouts/rename", {"id": "a", "name": "Renamed"})
    rs = [up(n, "b.zip", bk[n].read_bytes())["restored"] for n in S]; report("restore a backup", diff(*rs)); report("a normal zip isn't a backup", diff(*(up(n, "b.zip", b"x", path="/api/backup/restore") for n in S)))
    # crashes
    both("/api/install", {"version": GV, "loader": "fabric", "launcher": "prism", "name": "Crashy", "loadout": "a"})
    T1 = {"clash": "Incompatible mods found!\n\t - Install hidden-lib, version 1 or later.\n\t - Replace mod 'Sodium' (sodium) 0.5.0 with version 0.6 or later.\n\t - Remove mod 'Slowmod' (slowmod) 2.0\nMod 'Iris' (iris) 1.8.0 requires version 0.6 or later of mod 'Sodium' (sodium), but only the wrong version is present: 0.5.0!\nMod 'Needy' (needy) 1.0 requires any version of wow-lib, which is missing!\n",
          "memory": "java.lang.OutOfMemoryError: Java heap space", "java": "java.lang.UnsupportedClassVersionError: x", "graphics": "Exception in thread \"main\" GLFW error 65542",
          "mod": "---- Minecraft Crash Report ----\nDescription: Ticking entity\njava.lang.NullPointerException: oops\nSuspected Mods: Mod Menu (modmenu), Lith (lithium)\n", "mixin": "Mixin apply for mod slowmod failed x.json:Y from mod slowmod\n",
          "neo": "Mod ID: 'sodium', Requested by: 'iris', Expected range: '[0.7,)', Actual version: '0.5.0'\nMod ID: 'zzz', Requested by: 'iris', Expected range: '[1,)', Actual version: '[MISSING]' which is missing", "unknown": "---- Minecraft Crash Report ----\nDescription: Rendering é\n"}
    inst = {n: next(r for r in one(n, "/api/state", {})["installs"] if r["name"] == "Crashy") for n in S}
    t0 = time.time() + 5
    for i, (k, v) in enumerate(T1.items()):
        for n in S:
            d = Path(inst[n]["path"]).parent / "crash-reports"; d.mkdir(exist_ok=True); f = d / f"crash-{i}.txt"; f.write_text(v); os.utime(f, (t0 + i * 5,) * 2)
        r = []
        for n in S:
            one(n, "/api/crashes/scan", {}); time.sleep(.1)
            for _ in range(200):
                c = next((c for c in one(n, "/api/state", {})["crashes"] if c["instance"] == "Crashy"), {})
                if (c.get("autofix") or {}).get("status") != "fixing": break
                time.sleep(.05)
            r.append(norm(c, S[n][0]))
        report("crash: " + k, diff(*r)); files("crash " + k); both("/api/crashes/excerpt", {"id": inst["py"]["id"]})
    both("/api/crashes/fix", {"id": "nope"}); both("/api/crashes/dismiss", {"id": inst["py"]["id"]})
    # time machine, storage, settings that follow you
    for n in S:
        p = one(n, "/api/state", {}); m = Path(inst[n]["path"]); one(n, "/api/problems/turn_off", {"id": inst[n]["id"], "file": "modmenu-11.0.jar"})
    both("/api/keysync")
    for n in S:
        g = Path(inst[n]["path"]).parent; (g / "options.txt").write_text("fov:0.5\nkey_key.jump:key.keyboard.j\nkey_new:key.a\n"); (g / "config").mkdir(exist_ok=True); (g / "config/s.json").write_text("{}")
    both("/api/keysync"); both("/api/keysync/copy", {"source": inst["py"]["id"], "targets": ["official"]}); files("copying keybinds"); both("/api/keysync/copy", {"source": "zz", "targets": []}); both("/api/keysync/copy", {"source": "official", "targets": [], "what": {"keys": False}})
    both("/api/keysync/set", {"auto": True, "members": ["official", inst["py"]["id"], "zz"], "what": {"keys": True, "configs": True}}); files("sync settings")
    for nm in ("New  name", "", "Shown", "Crashy"): both("/api/instances/rename", {"id": inst["py"]["id"], "name": nm})
    both("/api/instances/rename", {"id": "zz", "name": "a"}); files("renaming")
    for path, b in (("/api/secret/dev", {"code": "wrong"}), ("/api/dev/stats", {}), ("/api/dev/features", {"set": {"beta": True}}), ("/api/port/info", {"key": "local:x", "version": GV}), ("/api/port/info", {"key": "modrinth:SOD", "version": GV, "loader": "fabric"}), ("/api/port/settings", {}), ("/api/port/settings", {"key": "sk-ant-x"}), ("/api/port/settings", {"key": "short"}), ("/api/port/settings", {"engine": "claude_code"}), ("/api/port/continue", {"id": "x"}), ("/api/port/relaunch", {"id": "x"}), ("/api/port/add_jar", {"key": "modrinth:OLD", "name": "Old Mod", "version": GV, "loader": "fabric", "path": "$H/loose/mods/modmenu-11.0.jar"}), ("/api/ports", {}), ("/api/check", {"version": GV, "loader": "fabric"}), ("/api/port/remove", {"id": f"modrinth-OLD-{GV}-fabric-manual"}), ("/api/links", {"on": False}), ("/api/share/clip_setting", {"on": False}), ("/api/share/live/start", {"loadout": "a"}), ("/api/uninstall", {}), ("/api/pick", {"kind": "folder"}), ("/api/nope", {})): both(path, b)
    files("everything, again")
finally:
    [p.kill() for p in procs]
print(f"{total - bad} of {total} checks identical")
