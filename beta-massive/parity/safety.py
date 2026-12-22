"""Nothing a player made is lost or changed behind their back, and an install is never left half done."""
import io, json, os, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import fakenet as F
GV, T, bad, n = F.GV, Path("/tmp/safety"), [], 0
shutil.rmtree(T, ignore_errors=True); T.mkdir(); ThreadingHTTPServer.handle_error = lambda *a: None
NET = ThreadingHTTPServer(("127.0.0.1", 7760), F.H); threading.Thread(target=NET.serve_forever, daemon=True).start()
def check(what, good, more=""):
    global n; n += 1
    if not good: bad.append(what); print("FAIL", what, "|", str(more)[:600])
def fav(p, **k): return dict(source="modrinth", id=p, slug=F.P[p]["slug"], name=F.P[p]["title"], icon="", desc="", url="https://modrinth.com/x", kind="mod", **k)
def local(i, f): return dict(source="local", id=i, name=i, kind="mod", files=[{"version": "any", "file": f}])
def jar(files):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w"); [z.writestr(k, v) for k, v in files.items()]; z.close(); return b.getvalue()
class App:
    port = 7761
    def __init__(s, name, mods, **cfg):
        App.port += 1; s.p = App.port; s.H = T / name; s.D = s.H / ".modhub"; s.D.mkdir(parents=True); s.games = s.H / "games.txt"; s.games.write_text("")
        (s.H / ".minecraft").mkdir(); (s.H / ".minecraft/launcher_profiles.json").write_text("{}"); (s.H / ".local/share/PrismLauncher/instances").mkdir(parents=True)
        (s.D / "session-key").write_text("k" * 32); (s.D / "config.json").write_text(json.dumps({"seen_newest": GV, "loadouts": {"a": {"name": "A", "favorites": [fav(m) if isinstance(m, str) else m for m in mods]}}, "active_loadout": "a", **cfg})); s.start()
    def start(s, **env):
        s.srv = subprocess.Popen([str(HERE.parent / "target/debug/modhub"), "--no-browser"], env={**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7760", "MODHUB_NO_OPEN": "1", "HOME": str(s.H), "MODHUB_DATA": str(s.D), "MODHUB_PORT": str(s.p), "MODHUB_TEST_RUNNING": str(s.games), **env}, stdout=open(s.H / "log", "a"), stderr=subprocess.STDOUT)
        for _ in range(100):
            try: s.call("/api/state"); return
            except OSError: time.sleep(.05)
    def call(s, path, body=None):
        r = urllib.request.Request(f"http://127.0.0.1:{s.p}{path}", json.dumps(body or {}).encode(), {"X-Token": "k" * 32})
        try: return json.loads(urllib.request.urlopen(r).read())
        except urllib.error.HTTPError as e: return json.loads(e.read())
    def ask(s, path, body=None):
        v = s.call(path, body)
        while "job" in v:
            j = s.call("/api/job", {"id": v["job"]})
            if j["done"]: return j["result"] if not j["error"] else {"error": j["error"]}
            time.sleep(.03)
        return v
    def install(s, **k): return s.ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "official", **k})
    def cfg(s): return json.loads((s.D / "config.json").read_text())
    def pick(s, *mods): s.call("/api/loadouts/switch", {"id": "a"}); [s.call("/api/favorites/remove", {"source": f["source"], "id": f["id"]}) for f in s.call("/api/state")["favorites"]]; [s.call("/api/favorites/add", {"mod": fav(m)}) for m in mods]
    def stop(s): s.srv.kill(); s.srv.wait()
names = lambda d: sorted(x.name for x in Path(d).iterdir() if not x.name.startswith("."))
def slow(sec):  # downloads take a while
    real = F.H.do_GET
    def get(self):
        if "cdn.modrinth.com" in self.path: time.sleep(sec)
        real(self)
    F.H.do_GET = get
    return lambda: setattr(F.H, "do_GET", real)

# ---- 1. Forge and NeoForge ----
toml = lambda i, l, style=0: [f'modLoader="javafml"\nloaderVersion="[1,)"\n[[mods]]\nmodId="{i}"\nversion="1.0"\ndisplayName="{i.title()}"\ndescription=\'\'\'\nmodId="nope"\n\'\'\'\n\n[[dependencies.{i}]]\n    modId="{l}"\n    mandatory=true\n    versionRange="[1,)"\n\n[[dependencies.{i}]]\n    modId="minecraft"\n    mandatory=true\n    versionRange="[{GV}]"\n',
    f'modLoader = "javafml" #mandatory\nlicense=oops this line is broken\n[[mods]] #mandatory\n  modId = "{i}" #mandatory\n  version = "1.0" #mandatory\n[[dependencies.{i}]] #optional\n  modId="{l}" #mandatory\n  mandatory=true #mandatory\n  versionRange="[1,)" #mandatory\n[[dependencies.{i}]]\n  modId=\'minecraft\'\n  type="required"\n  versionRange="[{GV}]"\n'][style]
for l, name in (("forge", "META-INF/mods.toml"), ("neoforge", "META-INF/neoforge.mods.toml")):
    ids = [l[0].upper() + x for x in ("JEI", "JADE", "CREATE", "NEEDS")]
    for k, (p, i) in enumerate(zip(ids, ("jei", "jade", "create", "addon"))):
        t = toml(i, l, k % 2) + (f'[[dependencies.addon]]\nmodId="jei"\nmandatory=true\nversionRange="[1,)"\n[[dependencies.addon]]\nmodId="patchouli"\nmandatory=false\nversionRange="[9,)"\n' if i == "addon" else "")
        F.proj(p, f"{l}-{i}", i.title(), loaders=(l,)); F.ver(p, "1.0", "2024-01-01", jar({name: t}), loaders=(l,))
    a = App(l, ids); r = a.install(loader=l, launcher="folder", folder=str(a.H / "g/mods"))
    check(f"{l}: every mod is installed", [i["status"] for i in r["items"]] == ["ready"] * 4 and len(names(a.H / "g/mods")) == 4, (r, names(a.H / "g/mods"))); check(f"{l}: and there are no made-up problems", r["problems"] == [], r["problems"])
    r = a.ask("/api/instances/update", {"id": a.cfg()["installs"][0]["id"]}); check(f"{l}: updating keeps them", len(names(a.H / "g/mods")) == 4 and r["changes"] == [], r)
    (a.H / "g/mods/jei-by-hand.jar").write_bytes(jar({name: toml("jei", l).replace("1.0", "0.9")}))
    r = a.ask("/api/instances/check", {"id": a.cfg()["installs"][0]["id"]}); p = [x for x in r["problems"] if x["type"] == "duplicate"]; check(f"{l}: a real duplicate is still noticed, and left for you to choose", len(p) == 1 and p[0]["status"] == "open" and "yourself" in p[0]["tip"] and "jei-by-hand.jar" in names(a.H / "g/mods"), r)
    a.stop()

# ---- 2. an instance you already had in Prism ----
a = App("prism", ["MM"]); root = a.H / ".local/share/PrismLauncher/instances"; own = root / "Mine"; (own / ".minecraft/saves/World").mkdir(parents=True); (own / ".minecraft/saves/World/level.dat").write_text("w")
theirs = {"formatVersion": 1, "components": [{"uid": "net.minecraft", "version": "1.21.4"}, {"uid": "custom.jar", "version": "7"}]}; (own / "mmc-pack.json").write_text(json.dumps(theirs))
r = a.install(launcher="prism", name="Mine"); check("your own Prism instance isn't touched", json.loads((own / "mmc-pack.json").read_text()) == theirs and not (own / ".minecraft/mods").exists(), names(root)); check("ModHub made another one", (root / "Mine (2)/.minecraft/mods").is_dir() and "left that one alone" in r["message"], r["message"])
pk = root / "Mine (2)/mmc-pack.json"; d = json.loads(pk.read_text()); d["components"].append({"uid": "custom.jar", "version": "7"}); [c.update(version="99.0") for c in d["components"] if c["uid"] == "net.fabricmc.fabric-loader"]; pk.write_text(json.dumps(d)); iid = a.cfg()["installs"][0]["id"]
r = a.ask("/api/instances/update", {"id": iid}); check("updating keeps what you changed in it", json.loads(pk.read_text()) == d, pk.read_text()); check("and stays in the same instance", names(root) == ["Mine", "Mine (2)"] and len(a.cfg()["installs"]) == 1, names(root))
s = root / "Mine (2)/.minecraft/saves/W"; s.mkdir(parents=True); (s / "level.dat").write_text("w"); d["components"][0]["version"] = "1.20.1"; pk.write_text(json.dumps(d)); a.ask("/api/instances/update", {"id": iid})
check("worlds are backed up before the Minecraft version moves", len(list((a.D / "world-backups").rglob("*.zip"))) == 1 and json.loads(pk.read_text())["components"][0]["version"] == GV, list(a.D.iterdir())); a.stop()

# ---- 3. settings that follow you ----
a = App("sync", ["MM"]); [a.install(launcher="prism", name=x) for x in ("One", "Two")]; ids = {i["name"]: i["id"] for i in a.cfg()["installs"]}; g = {x: a.H / f".local/share/PrismLauncher/instances/{x}/.minecraft" for x in ids}
def put(x, keys=None, **f):
    if keys: (g[x] / "options.txt").write_text("fov:1\n" + "".join(f"key_{k}:{v}\n" for k, v in keys.items()))
    for k, v in f.items(): (g[x] / "config").mkdir(exist_ok=True); (g[x] / "config" / (k + ".json")).write_text(v)
def tick(): time.sleep(.05); return a.call("/api/dev/tick", {"what": "sync"})
keys = lambda x: dict(l[4:].split(":", 1) for l in (g[x] / "options.txt").read_text().splitlines() if l.startswith("key_")); conf = lambda x, k: (g[x] / "config" / (k + ".json")).read_text()
put("One", {"jump": "j", "drop": "x"}, map='{"zoom": 9}', hud='{"on": 1}'); r = a.call("/api/keysync/set", {"auto": True, "members": list(ids.values()), "what": {"keys": True, "configs": True}, "source": ids["One"]}); check("switching sync on copies from the place you chose", keys("Two") == {"jump": "j", "drop": "x"} and conf("Two", "map") == '{"zoom": 9}', r)
a.call("/api/keysync/set", {"auto": False, "members": []}); shutil.rmtree(g["Two"] / "config"); (g["Two"] / "options.txt").unlink(); a.call("/api/keysync/set", {"auto": True, "members": list(ids.values()), "what": {"keys": True, "configs": True}})
put("Two", {"jump": "space", "drop": "q", "newmod": "n"}, map='{"zoom": 1}', fresh="{}"); tick(); check("a first start's default settings never replace yours", keys("One") == {"jump": "j", "drop": "x", "newmod": "n"} and conf("One", "map") == '{"zoom": 9}', (keys("One"), conf("One", "map"))); check("they get yours instead", keys("Two")["jump"] == "j" and conf("Two", "map") == '{"zoom": 9}', keys("Two"))
put("Two", {**keys("Two"), "jump": "u"}); tick(); put("One", hud='{"on": 0}'); tick(); check("a real change goes to the others", keys("One")["jump"] == "u" and conf("Two", "hud") == '{"on": 0}', (keys("One"), conf("Two", "hud"))); check("and what wasn't changed stays", keys("One")["drop"] == "x" and conf("Two", "map") == '{"zoom": 9}')
check("the settings that were replaced are kept", any(f.read_text() == '{"zoom": 1}' for f in (a.D / "sync-backups").rglob("map.json")) and any(f.read_text() == '{"zoom": 1}' for f in (a.D / "config-backups").rglob("map.json")), list(a.D.rglob("map.json"))); a.stop()

# ---- 4. mods you added yourself ----
F.proj("SODF", "sodium-x", "Sodium X", loaders=("forge",)); a = App("hand", ["FJEI"]); m = a.H / "g/mods"; m.mkdir(parents=True); sod = next(v for k, v in F.F.items() if k.startswith("SOD/")); (m / "sodium-hand.jar").write_bytes(sod); (m / "private.jar").write_bytes(F.jar(F.fm("private", "1", "Private")))
r = a.install(loader="forge", launcher="folder", folder=str(m)); check("mods you added are left as they are", {"sodium-hand.jar", "private.jar"} <= set(names(m)) and all(p["status"] == "open" and p.get("tip") for p in r["problems"]) and len(r["problems"]) == 2, (names(m), r["problems"]))
(m / "Connector-2.0.jar").write_bytes(jar({"META-INF/mods.toml": toml("connector", "forge")})); r = a.ask("/api/instances/check", {"id": a.cfg()["installs"][0]["id"]}); check("with Sinytra Connector, Fabric mods on Forge aren't a problem", r["problems"] == [], r); a.stop()
a = App("samename", ["MM"]); m = a.H / "g/mods"; m.mkdir(parents=True); fn = F.V["MM"][-1]["files"][0]["filename"]; F_ = max(F.V["MM"], key=lambda v: v["date_published"])["files"][0]["filename"]; (m / F_).write_bytes(b"my own edit"); a.install(launcher="folder", folder=str(m)); check("your own file with the same name is kept", (m / (F_ + ".before-modhub")).read_bytes() == b"my own edit" and (m / F_).stat().st_size > 20, names(m)); a.stop()

# ---- 5. Minecraft is open ----
a = App("open", ["MM"]); a.install(); iid = a.cfg()["installs"][0]["id"]; m = Path(a.cfg()["installs"][0]["path"]); a.games.write_text(f"java --gameDir {m.parent} net.minecraft.client"); r = a.ask("/api/instances/update", {"id": iid}); check("nothing is updated while the game is open", "Minecraft is open" in r.get("error", ""), r)
r = a.ask("/api/instances/check", {"id": iid}); check("or fixed", "Minecraft is open" in r.get("error", ""), r); a.games.write_text("java --gameDir /somewhere/else net.minecraft.client"); r = a.ask("/api/instances/update", {"id": iid}); check("another game being open doesn't matter", "error" not in r, r); a.games.write_text("")
old = json.loads((m / ".modhub.json").read_text())["modrinth:MM"]; os.rename(m / old, m / "x"); shutil.rmtree(m / "modmenu-9.jar", ignore_errors=True); (m / "modmenu-9.jar").mkdir(); (m / "modmenu-9.jar/held").write_text("x"); os.remove(m / "x")
(m / ".modhub.json").write_text('{"modrinth:MM": "modmenu-9.jar"}'); a.ask("/api/instances/update", {"id": iid}); check("a file that couldn't be deleted is remembered", json.loads((m / ".modhub-cleanup.json").read_text()) == ["modmenu-9.jar"], list(m.iterdir()))
shutil.rmtree(m / "modmenu-9.jar"); (m / "modmenu-9.jar").write_bytes(F.jar(F.fm("modmenu", "9.0"))); r = a.ask("/api/instances/update", {"id": iid}); check("and goes as soon as it can", names(m) == [old] and not (m / ".modhub-cleanup.json").exists() and r["problems"] == [], (names(m), r["problems"])); a.stop()

# ---- 7, 13. closed partway, and two at once ----
a = App("cut", ["MM", "HID", "LITH"]); a.install(); m = Path(a.cfg()["installs"][0]["path"]); full = names(m); man = json.loads((m / ".modhub.json").read_text())
for k, f in man.items(): os.rename(m / f, m / ("old-" + f)); man[k] = "old-" + f
for f in m.glob("old-*"): f.write_bytes(F.jar(F.fm("x" + f.stem[:8], "0.1")))
(m / ".modhub.json").write_text(json.dumps(man)); undo = slow(1.2); a.call("/api/instances/update", {"id": a.cfg()["installs"][0]["id"]}); time.sleep(.8); a.stop(); undo()
half = names(m); a.start(); st = a.call("/api/state")["unfinished"]; check("an install that was cut off is noticed", (a.D / "unfinished.json").exists() and len(st) == 1 and st[0]["name"] and half != full, (st, half))
for _ in range(100):
    if not a.call("/api/state")["unfinished"]: break
    time.sleep(.1)
check("and finished by itself", names(m) == full and not (a.D / "unfinished.json").exists(), (half, names(m)))
undo = slow(.8); t = threading.Thread(target=lambda: a.call("/api/quit")); os.remove(m / full[0]); a.call("/api/instances/update", {"id": a.cfg()["installs"][0]["id"]}); time.sleep(.6); t.start(); a.srv.wait(20); undo(); check("closing waits until your mods are whole", names(m) == full and not (a.D / "unfinished.json").exists(), names(m))
a.start(); undo = slow(1); os.remove(m / full[0]); iid = a.cfg()["installs"][0]["id"]; j1 = a.call("/api/instances/update", {"id": iid}); time.sleep(.3); a.pick("MM"); r2 = a.ask("/api/instances/update", {"id": iid}); undo(); a.ask("/api/state"); r1 = a.ask("/api/job", {"id": j1["job"]})
check("two changes to one place happen one after the other", len([x for x in names(m) if "modmenu" in x]) == 1 and not any("lithium" in x for x in names(m)) and set(json.loads((m / ".modhub.json").read_text())) >= {"modrinth:MM"} and "modrinth:LITH" not in json.loads((m / ".modhub.json").read_text()), (names(m), r2)); a.stop()

# ---- 8. crashes that aren't ----
a = App("log", ["MM"]); a.install(); g1 = Path(a.cfg()["installs"][0]["path"]).parent; (g1 / "logs").mkdir(); log = g1 / "logs/latest.log"
def scan(t, open_=False): log.write_text(t); os.utime(log, (time.time() + 9,) * 2); a.games.write_text("java net.minecraft --gameDir x" if open_ else ""); a.call("/api/crashes/scan"); time.sleep(.2); return a.call("/api/state")["crashes"]
harmless = "[main/WARN]: Mixin apply failed x.json:Y\n" + "[Render thread/INFO]: fine\n" * 300
check("a harmless line while you play isn't a crash", scan(harmless, True) == []); check("or after you closed the game", scan(harmless + "[Render thread/INFO]: Stopping!\n") == []); check("or far back in a log that just ends", scan(harmless) == [])
c = scan("x\n[main/ERROR]: Incompatible mods found!\n\t - Replace mod 'Zed' (zed) 1 with version 2.\n"); check("a real one is still caught", len(c) == 1, c); a.stop()

# ---- 9. the right missing mod ----
F.proj("NEEDX", "needx", "Need X"); F.ver("NEEDX", "1.0", "2024-01-01", F.jar(F.fm("needx", "1.0", "Need X", depends={"wantedlib": "*"}))); F.proj("WRONG", "wantedlib", "Totally Different Mod"); F.ver("WRONG", "1.0", "2024-01-01", F.jar(F.fm("somethingelse", "1.0")))
a = App("missing", ["NEEDX"]); r = a.install(); check("a different mod under the same name isn't added", [p["status"] for p in r["problems"]] == ["open"] and not any("wantedlib" in x for x in names(a.cfg()["installs"][0]["path"])), r["problems"]); a.stop()

# ---- 10. going back in time ----
a = App("time", [local("mine", "mine.jar")]); (a.D / "files/mine").mkdir(parents=True); f = a.D / "files/mine/mine.jar"; v1, v2 = F.jar(F.fm("mymod", "1.0")), F.jar(F.fm("mymod", "2.0")); f.write_bytes(v1); a.install(); m = Path(a.cfg()["installs"][0]["path"]); a.call("/api/dev/tick", {"what": "tm"}); iid = a.cfg()["installs"][0]["id"]
f.write_bytes(v2); a.ask("/api/instances/update", {"id": iid}); check("your new file is in", (m / "mine.jar").read_bytes() == v2); a.call("/api/dev/tick", {"what": "tm"}); sn = a.call("/api/tm", {"id": iid})["snapshots"]; r = a.ask("/api/tm/restore", {"id": iid, "at": sn[-1]["at"]}); check("and going back brings the old one", (m / "mine.jar").read_bytes() == v1, r); a.stop()

# ---- 11. off and on again ----
a = App("off", ["MM", "HID"]); a.install(); iid = a.cfg()["installs"][0]["id"]; m = Path(a.cfg()["installs"][0]["path"]); fn = json.loads((m / ".modhub.json").read_text())["modrinth:MM"]; a.call("/api/instance/mod_off", {"id": iid, "file": fn}); a.ask("/api/instances/update", {"id": iid}); check("a mod that's off stays off", fn + ".disabled" in names(m) and fn not in names(m), names(m))
r = a.call("/api/instance/mod_on", {"id": iid, "file": fn + ".disabled"}); check("it can be turned on again", fn in names(m) and a.cfg()["installs"][0]["disabled"] == [], (names(m), r)); a.call("/api/instance/mod_off", {"id": iid, "file": fn}); os.rename(m / (fn + ".disabled"), m / fn); r = a.ask("/api/instances/update", {"id": iid}); check("also by renaming the file", a.cfg()["installs"][0]["disabled"] == [] and next(i for i in r["items"] if i["id"] == "MM")["status"] == "ready", a.cfg()["installs"][0]); a.stop()

# ---- 12. a damaged library ----
a = App("damaged", ["MM", "HID"], gemini={"key": "secret-key"}); a.call("/api/loadouts/rename", {"id": "a", "name": "My pack"}); a.stop(); bk = list((a.D / "library-backups").iterdir()); check("copies of the library are kept, without your key", len(bk) == 1 and "secret-key" not in bk[0].read_text(), bk); c = (a.D / "config.json").read_text(); (a.D / "config.json").write_text(c[:len(c) // 2]); a.start(); st = a.call("/api/state")
check("a damaged library comes back from the last copy", len(st["favorites"]) == 2 and st["library_note"]["found"] is True, st["library_note"]); check("and the damaged file is kept", (a.D / "config.json.unreadable").read_text() == c[:len(c) // 2]); st = a.call("/api/library_note/dismiss"); check("the message can be closed", st["library_note"] is None); a.stop()
shutil.rmtree(a.D / "library-backups"); (a.D / "config.json").write_text("{oops"); a.start(); st = a.call("/api/state"); check("without a copy, ModHub says so", st["library_note"]["found"] is False, st["library_note"]); a.stop()

# ---- 6. porting asks first ----
a = App("port", ["OLD"]); r = a.call("/api/port/start_builtin", {"key": "modrinth:OLD", "version": GV, "loader": "fabric"}); check("porting doesn't start before you agree", "Tick the box" in r.get("error", ""), r)
(a.D / "world-backups/x").mkdir(parents=True); (a.D / "world-backups/x/w.zip").write_text("w"); (a.H / "Documents").mkdir(); p = a.call("/api/uninstall/preview"); r = a.call("/api/uninstall", {"confirm": "remove"}); a.srv.wait(15); time.sleep(4); check("removing ModHub keeps your world backups", (a.H / "Documents/Kept from ModHub/World backups/x/w.zip").exists() and not a.D.exists() and p["kept"] == ["World backups"], (p, r, a.D.exists()))
print(f"{n - len(bad)} of {n} safety checks passed"); os._exit(bool(bad))
