"""Nothing a player made is lost or changed behind their back, and an install is never left half done."""
import io, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request, zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import fakenet as F
WIN = os.name == "nt"; GV, T, bad, n = F.GV, Path(tempfile.gettempdir()).resolve() / "safety", [], 0
MC, PRISM = ("AppData/Roaming/.minecraft", "AppData/Roaming/PrismLauncher/instances") if WIN else (".minecraft", ".local/share/PrismLauncher/instances")
shutil.rmtree(T, ignore_errors=True); T.mkdir(); ThreadingHTTPServer.handle_error = lambda *a: None
NET = ThreadingHTTPServer(("127.0.0.1", 7760), F.H); threading.Thread(target=NET.serve_forever, daemon=True).start()
def check(what, good, more=""):
    global n; n += 1
    if not good: bad.append(what); print("FAIL", what, "|", str(more)[:600], flush=True)
def fav(p, **k): return dict(source="modrinth", id=p, slug=F.P[p]["slug"], name=F.P[p]["title"], icon="", desc="", url="https://modrinth.com/x", kind="mod", **k)
def local(i, f): return dict(source="local", id=i, name=i, kind="mod", files=[{"version": "any", "file": f}])
def jar(files):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w"); [z.writestr(k, v) for k, v in files.items()]; z.close(); return b.getvalue()
class App:
    port = 7761
    def __init__(s, name, mods, **cfg):
        App.port += 1; s.p = App.port; s.H = T / name; s.D = s.H / ".modhub"; s.D.mkdir(parents=True); s.games = s.H / "games.txt"; s.games.write_text("")
        (s.H / MC).mkdir(parents=True); (s.H / MC / "launcher_profiles.json").write_text("{}"); (s.H / PRISM).mkdir(parents=True)
        (s.D / "session-key").write_text("k" * 32); (s.D / "config.json").write_text(json.dumps({"seen_newest": GV, "loadouts": {"a": {"name": "A", "favorites": [fav(m) if isinstance(m, str) else m for m in mods]}}, "active_loadout": "a", **cfg})); s.start()
    def start(s, **env):
        s.srv = subprocess.Popen([str(HERE.parent / ("target/debug/modhub" + (".exe" if WIN else ""))), "--no-browser"], env={**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7760", "MODHUB_NO_OPEN": "1", "HOME": str(s.H), "USERPROFILE": str(s.H), "APPDATA": str(s.H / "AppData/Roaming"), "MODHUB_DATA": str(s.D), "MODHUB_PORT": str(s.p), "MODHUB_TEST_RUNNING": str(s.games), **env}, stdout=open(s.H / "log", "a"), stderr=subprocess.STDOUT)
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
a = App("prism", ["MM"]); root = a.H / PRISM; own = root / "Mine"; (own / ".minecraft/saves/World").mkdir(parents=True); (own / ".minecraft/saves/World/level.dat").write_text("w")
theirs = {"formatVersion": 1, "components": [{"uid": "net.minecraft", "version": "1.21.4"}, {"uid": "custom.jar", "version": "7"}]}; (own / "mmc-pack.json").write_text(json.dumps(theirs))
r = a.install(launcher="prism", name="Mine"); check("your own Prism instance isn't touched", json.loads((own / "mmc-pack.json").read_text()) == theirs and not (own / ".minecraft/mods").exists(), names(root)); check("ModHub made another one", (root / "Mine (2)/.minecraft/mods").is_dir() and "left that one alone" in r["message"], r["message"])
pk = root / "Mine (2)/mmc-pack.json"; d = json.loads(pk.read_text()); d["components"].append({"uid": "custom.jar", "version": "7"}); [c.update(version="99.0") for c in d["components"] if c["uid"] == "net.fabricmc.fabric-loader"]; pk.write_text(json.dumps(d)); iid = a.cfg()["installs"][0]["id"]
r = a.ask("/api/instances/update", {"id": iid}); check("updating keeps what you changed in it", json.loads(pk.read_text()) == d, pk.read_text()); check("and stays in the same instance", names(root) == ["Mine", "Mine (2)"] and len(a.cfg()["installs"]) == 1, names(root))
s = root / "Mine (2)/.minecraft/saves/W"; s.mkdir(parents=True); (s / "level.dat").write_text("w"); d["components"][0]["version"] = "1.20.1"; pk.write_text(json.dumps(d)); a.ask("/api/instances/update", {"id": iid})
check("worlds are backed up before the Minecraft version moves", len(list((a.D / "world-backups").rglob("*.zip"))) == 1 and json.loads(pk.read_text())["components"][0]["version"] == GV, list(a.D.iterdir())); a.stop()

# ---- 3. settings that follow you ----
a = App("sync", ["MM"]); [a.install(launcher="prism", name=x) for x in ("One", "Two")]; ids = {i["name"]: i["id"] for i in a.cfg()["installs"]}; g = {x: a.H / PRISM / x / ".minecraft" for x in ids}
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
shutil.rmtree(a.D / "library-backups"); os.remove(a.D / "config.json.previous"); (a.D / "config.json").write_text("{oops"); a.start(); st = a.call("/api/state"); check("without a copy, ModHub says so", st["library_note"]["found"] is False, st["library_note"]); a.stop()

# ---- a second look: the modpack it was made from, and what's been deleted since ----
a = App("orphan", ["MM"], ); a.call("/api/loadouts/create", {"name": "Beta"}); [a.call("/api/favorites/add", {"mod": fav(x)}) for x in ("LITH",)]; bid = a.call("/api/state")["active_loadout"]; a.install(loadout="a"); iid = a.cfg()["installs"][0]["id"]; m = Path(a.cfg()["installs"][0]["path"]); was = names(m)
a.call("/api/loadouts/delete", {"id": "a"}); r = a.ask("/api/instances/update", {"id": iid}); check("a deleted modpack's install never gets another modpack's mods", "was deleted" in r.get("error", "") and names(m) == was and a.call("/api/state")["installs"][0]["orphan"] is True, (r, names(m))); a.stop()
a = App("gone", ["MM", "HID"]); a.install(); rec = a.cfg()["installs"][0]; m = Path(rec["path"]); os.remove(m / names(m)[0]); undo = slow(1); a.call("/api/instances/update", {"id": rec["id"]}); time.sleep(.6); a.stop(); undo(); check("(it was cut off)", (a.D / "unfinished.json").exists()); a.games.write_text("java net.minecraft.client"); a.start(); st = a.call("/api/instances/remove", {"id": rec["id"]}); check("removing it means there's nothing to finish", st["unfinished"] == [] and not (a.D / "unfinished.json").exists(), st["unfinished"]); a.stop()
a = App("gone2", ["MM", "HID"]); a.install(); rec = a.cfg()["installs"][0]; m = Path(rec["path"]); os.remove(m / names(m)[0]); undo = slow(1); a.call("/api/instances/update", {"id": rec["id"]}); time.sleep(.6); a.stop(); undo(); shutil.rmtree(m.parent); a.start(); time.sleep(3.5); check("a folder you deleted isn't built again", not m.parent.exists() and a.call("/api/state")["unfinished"] == [], a.call("/api/state")["unfinished"]); a.stop()
# added by itself, once the game is closed
F.proj("SOON", "soon", "Soon"); F.ver("SOON", "0.1", "2024-01-01", F.jar(F.fm("soon", "0.1")), gvs=("1.20.1",)); a = App("auto", ["MM", "SOON"]); a.install(); rec = a.cfg()["installs"][0]; m = Path(rec["path"]); wk = a.call("/api/state")["watch_list"][0]["wk"]; a.call("/api/watch/auto", {"wk": wk, "on": True}); F.ver("SOON", "1.0", "2024-06-01", F.jar(F.fm("soon", "1.0")))
a.games.write_text(f"java --gameDir {m.parent} net.minecraft.client"); a.call("/api/watch/check"); c = a.call("/api/state")["caught_up"]; check("while you play, a mod that came out waits", len(c) == 1 and c[0].get("auto_wait") and not c[0].get("auto_added") and not any("soon" in x for x in names(m)), c)
a.games.write_text(""); a.call("/api/dev/tick", {"what": "auto"}); c = a.call("/api/state")["caught_up"]; check("and goes in once you're done, and says so", len(c) == 1 and c[0].get("auto_added") and any("soon-1.0" in x for x in names(m)), (c, names(m))); a.stop()
# a folder you already had mods in
a = App("import", ["MM", "LITH"]); m = a.H / "g/mods"; m.mkdir(parents=True); [(m / f"{i}-old.jar").write_bytes(F.jar(F.fm(i, "0.1"))) for i in ("modmenu", "lithium")]; (m / "private.jar").write_bytes(F.jar(F.fm("private", "1"))); r = a.install(launcher="folder", folder=str(m)); iid = a.cfg()["installs"][0]["id"]; check("your older copies are left until you say so", len([p for p in r["problems"] if p["type"] == "duplicate" and p.get("tip")]) == 2 and "lithium-old.jar" in names(m), r["problems"])
r = a.ask("/api/problems/keep_ours", {"id": iid}); check("one answer sorts them all out", r["off"] == 2 and r["problems"] == [] and {"modmenu-old.jar.disabled", "lithium-old.jar.disabled", "private.jar"} <= set(names(m)), (r, names(m))); a.stop()
# worlds first, in the Minecraft Launcher too
a = App("worlds", ["MM"]); a.install(name="Same"); c = a.cfg(); rec = c["installs"][0]; g = Path(rec["path"]).parent; (g / "saves/W").mkdir(parents=True); (g / "saves/W/level.dat").write_text("w"); a.stop(); rec["version"] = "1.20.1"; (a.D / "config.json").write_text(json.dumps(c)); (a.D / "world-backups").write_text("in the way"); lp = a.H / MC / "launcher_profiles.json"; was = lp.read_text(); a.start()
r = a.install(name="Same"); check("no backup, no new Minecraft version", "back up your worlds" in r.get("error", "") and lp.read_text() == was, r); os.remove(a.D / "world-backups"); r = a.install(name="Same"); check("with a backup it goes ahead", "error" not in r and len(list((a.D / "world-backups").rglob("*.zip"))) == 1, r); a.stop()
# off stays off, whichever button you press
a = App("off2", ["MM", "HID"]); a.install(); iid = a.cfg()["installs"][0]["id"]; m = Path(a.cfg()["installs"][0]["path"]); fn = json.loads((m / ".modhub.json").read_text())["modrinth:MM"]; a.call("/api/instance/mod_off", {"id": iid, "file": fn}); a.install(); check("installing again keeps a mod off", fn not in names(m) and fn + ".disabled" in names(m), names(m)); r = a.call("/api/instance/mod_on", {"id": iid, "file": fn + ".disabled"}); check("and it can still be turned on", fn in names(m), r); a.stop()
# the library as it was a moment ago
a = App("recent", ["MM"]); a.install(); a.call("/api/loadouts/rename", {"id": "a", "name": "Latest"}); a.stop(); (a.D / "config.json").write_text("{"); a.start(); st = a.call("/api/state"); check("a damaged library loses at most the last change", len(st["installs"]) == 1 and st["library_note"]["found"] and st["library_note"]["from"], (st["library_note"], len(st["installs"]))); a.stop()
# a log that keeps growing while ModHub can't see the game
a = App("log2", ["MM"]); a.install(); lg = Path(a.cfg()["installs"][0]["path"]).parent / "logs"; lg.mkdir(); (lg / "latest.log").write_text("[1/WARN]: Mixin apply failed x.json\nfine\n"); a.call("/api/crashes/scan"); check("a log that's still being written isn't a crash", a.call("/api/state")["crashes"] == []); (lg / "latest.log").write_text("[1/ERROR]: Incompatible mods found!\n - Remove mod 'Zed' (zed) 1\n"); os.utime(lg / "latest.log", (time.time() + 5,) * 2); a.call("/api/crashes/scan"); time.sleep(.3); one = len(a.call("/api/state")["crashes"])
a.call("/api/crashes/dismiss", {"id": a.cfg()["installs"][0]["id"]}); os.utime(lg / "latest.log", (time.time() + 50,) * 2); a.call("/api/crashes/scan"); time.sleep(.3); check("a crash you closed doesn't come back", one == 1 and a.call("/api/state")["crashes"] == [], one)
# opened again while closing
undo = slow(1); m = Path(a.cfg()["installs"][0]["path"]); [os.remove(x) for x in m.glob("*.jar")]; a.call("/api/instances/update", {"id": a.cfg()["installs"][0]["id"]}); time.sleep(.3); a.call("/api/quit"); time.sleep(.5); a.call("/api/focus"); time.sleep(2.5); undo(); check("opening ModHub again calls off closing", a.srv.poll() is None and a.call("/api/ping").get("ok")); a.call("/api/quit"); a.srv.wait(10); check("and quitting still works", a.srv.poll() == 0)

# ---- 6. porting asks first ----
a = App("port", ["OLD"]); r = a.call("/api/port/start_builtin", {"key": "modrinth:OLD", "version": GV, "loader": "fabric"}); check("porting doesn't start before you agree", "Tick the box" in r.get("error", "") and "Tick the box" in a.call("/api/port/start", {"key": "modrinth:OLD", "version": GV, "loader": "fabric"}).get("error", ""), r)
(a.D / "world-backups/x").mkdir(parents=True); (a.D / "world-backups/x/w.zip").write_text("w"); (a.H / "Documents").mkdir(); p = a.call("/api/uninstall/preview"); r = a.call("/api/uninstall", {"confirm": "remove"}); a.srv.wait(15); time.sleep(4); check("removing ModHub keeps your world backups", (a.H / "Documents/Kept from ModHub/World backups/x/w.zip").exists() and not a.D.exists() and "World backups" in p["kept"], (p, r, a.D.exists()))
# ---- the page asks for many things at once: every one gets its answer ----
import http.client
a = App("many", ["MM"]); stuck = 0
for _ in range(60):
    got = []; cs = [http.client.HTTPConnection("127.0.0.1", a.p, timeout=4) for _ in range(6)]  # as many as a browser opens, each kept open
    def one(c):
        try: c.request("GET", "/cover/a.png"); got.append(len(c.getresponse().read()) > 100)
        except OSError: pass
    ts = [threading.Thread(target=one, args=(c,)) for c in cs]; [t.start() for t in ts]; [t.join() for t in ts]; stuck += 6 - sum(got); [c.close() for c in cs]
check("no request is left waiting", stuck == 0, f"{stuck} of 360 got no answer"); a.stop()
# ---- a real game, and on Windows a file that's really locked ----
if shutil.which("java"):
    a = App("real", ["MM"]); a.stop()  # this time without the pretend list of games
    a.games = None; a.srv = subprocess.Popen([str(HERE.parent / ("target/debug/modhub" + (".exe" if WIN else ""))), "--no-browser"], env={**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7760", "MODHUB_NO_OPEN": "1", "HOME": str(a.H), "USERPROFILE": str(a.H), "APPDATA": str(a.H / "AppData/Roaming"), "MODHUB_DATA": str(a.D), "MODHUB_PORT": str(a.p)}, stdout=open(a.H / "log", "a"), stderr=subprocess.STDOUT)
    for _ in range(100):
        try: a.call("/api/state"); break
        except OSError: time.sleep(.1)
    a.install(); rec = a.cfg()["installs"][0]; m = Path(rec["path"]); (T / "Sleep.java").write_text("class Sleep { public static void main(String[] a) throws Exception { Thread.sleep(600000); } }")
    game = lambda d: subprocess.Popen(["java", str(T / "Sleep.java"), "net.minecraft.client.main.Main", "--gameDir", str(d)]); g1 = game(m.parent); time.sleep(4); r = a.ask("/api/instances/update", {"id": rec["id"]}); check("a real game that's open is noticed", "Minecraft is open" in r.get("error", ""), r); g1.kill(); g1.wait()
    g1 = game(T / "elsewhere"); time.sleep(4); r = a.ask("/api/instances/update", {"id": rec["id"]}); check("and one in another folder isn't in the way", "error" not in r, r); g1.kill(); g1.wait()
    if WIN:
        fn = names(m)[0]; os.rename(m / fn, m / "modmenu-9.jar"); (m / ".modhub.json").write_text('{"modrinth:MM": "modmenu-9.jar"}'); (m / "modmenu-9.jar").write_bytes(F.jar(F.fm("modmenu", "9.0"))); held = open(m / "modmenu-9.jar", "rb"); r = a.ask("/api/instances/update", {"id": rec["id"]})
        check("a mod Windows has locked isn't called fixed", [p["status"] for p in r["problems"]] == ["open"] and "in use" in r["problems"][0]["tip"] and set(names(m)) == {fn, "modmenu-9.jar"}, (r["problems"], names(m))); held.close(); r = a.ask("/api/instances/update", {"id": rec["id"]}); check("and is gone as soon as it's free", names(m) == [fn] and r["problems"] == [], (names(m), r["problems"]))
    a.stop()
print(f"{n - len(bad)} of {n} safety checks passed", flush=True); os._exit(bool(bad))
