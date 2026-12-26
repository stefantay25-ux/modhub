"""The new 5.0 features, tried for real against the stand-in internet: porting, packs that update in place, mod settings and more."""
import hashlib, io, json, os, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import fakenet as F
GV = F.GV; T = Path("/tmp/features"); shutil.rmtree(T, ignore_errors=True); H = T / "home"; D = H / ".modhub"; D.mkdir(parents=True); J = T / "java"; J.mkdir()
ok = bad = 0
def check(what, good, more=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good: print("FAIL", what, str(more)[:600])
# ---- a tiny Minecraft, and mods compiled against it ----
def javac(out, src, cp=""):
    d = J / out; shutil.rmtree(d, ignore_errors=True); (d / "src").mkdir(parents=True)
    fs = []
    for n, t in src.items(): f = d / "src" / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t); fs.append(str(f))
    subprocess.run(["javac", "-nowarn", "-d", str(d / "c"), "-cp", cp or ".", *fs], check=True, capture_output=True); return d / "c"
def pack(classes, only="", **files):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w")
    for f in sorted(classes.rglob("*.class")):
        n = f.relative_to(classes).as_posix()
        if n.startswith(only): z.write(f, n)
    for n, t in files.items(): z.writestr(n, t)
    z.close(); return b.getvalue()
mix = {"org/spongepowered/asm/mixin/gen/Invoker.java": "package org.spongepowered.asm.mixin.gen; public @interface Invoker { String value() default \"\"; }",
       "org/spongepowered/asm/mixin/gen/Accessor.java": "package org.spongepowered.asm.mixin.gen; public @interface Accessor { String value() default \"\"; }",
       "org/spongepowered/asm/mixin/Mixin.java": "package org.spongepowered.asm.mixin; public @interface Mixin { Class<?>[] value() default {}; String[] targets() default {}; }",
       "org/spongepowered/asm/mixin/Shadow.java": "package org.spongepowered.asm.mixin; public @interface Shadow {}",
       "org/spongepowered/asm/mixin/injection/At.java": "package org.spongepowered.asm.mixin.injection; public @interface At { String value(); String target() default \"\"; }",
       "org/spongepowered/asm/mixin/injection/Inject.java": "package org.spongepowered.asm.mixin.injection; public @interface Inject { String[] method(); At at(); }"}
base = "package net.minecraft; public class Base { public int hp; public void hurt(int n) {} }"
old = {**mix, "net/minecraft/Base.java": base, "net/minecraft/Pig.java": "package net.minecraft; public class Pig extends Base { private int age; public void tick() {} public void oink() {} public void secret() {} public void shut() {} public static Pig make() { return new Pig(); } }", "net/minecraft/Gone.java": "package net.minecraft; public class Gone {}"}
new = {**mix, "net/minecraft/Base.java": base, "net/minecraft/Pig.java": "package net.minecraft; public class Pig extends Base { private int age; public void tick() {} public void snort() {} private void secret() {} private void shut() {} public static Pig make() { return new Pig(); } }"}
O, N = javac("old", old), javac("new", new)
client = pack(N, "net/minecraft/")
W = "https://"
F.EXTRA["piston-meta.mojang.com/mc/game/version_manifest_v2.json"] = {"versions": [{"id": GV, "url": W + "piston-meta.mojang.com/v.json"}]}
F.EXTRA["piston-meta.mojang.com/v.json"] = {"downloads": {"client": {"url": W + "piston-data.mojang.com/client.jar", "sha1": hashlib.sha1(client).hexdigest()}}}
F.EXTRA["piston-data.mojang.com/client.jar"] = client
def mod(pid, body, extra=None, repo=None):
    c = javac(pid, {"m/M.java": "package m; import net.minecraft.*; public class M { " + body + " }", **(extra or {})}, str(O))
    F.proj(pid, pid.lower(), pid.title())
    F.P[pid]["source_url"] = repo or ""
    F.ver(pid, "1.0", "2024-01-01", pack(c, "m/", **{"fabric.mod.json": json.dumps(F.fm(pid.lower(), "1.0", depends={"minecraft": "~1.20.1", "fabricloader": "*"})), "META-INF/X.SF": "sig"}), gvs=("1.20.1",))
mod("FINE", "void f() { Pig p = Pig.make(); p.tick(); p.hurt(2); p.hp = 3; p.hashCode(); }")
mod("GEN", "", {"m/G.java": "package m; import net.minecraft.*; public class G<T extends Pig, M extends java.util.List<T>> { T t; M m; }"})
gen = "package m; import org.spongepowered.asm.mixin.*; import org.spongepowered.asm.mixin.gen.*; import net.minecraft.*; "
mod("ACC", "", {"m/A.java": gen + "@Mixin(Pig.class) public interface A { @Accessor int getGone(); }"})
mod("ACCOK", "", {"m/A.java": gen + "@Mixin(Pig.class) public interface A { @Accessor(\"age\") int modAge(); @Accessor int getAge(); }"})
mod("OPENED", "void f() { Pig.make().shut(); }")
mod("MAKER", "", {"m/A.java": gen + "@Mixin(Pig.class) public interface A { @Invoker Pig newPig(); }"})
mod("PRIV", "void f() { Pig.make().secret(); }")
mod("LISTS", "Pig[] f(Pig p, int a, int b, String s) { Pig.make().tick(); return null; }", {"m/L.java": "package m; public interface L { void go(net.minecraft.Pig p, int a, int b, int c, String s, java.util.List<net.minecraft.Pig> l); }"})
inner = pack(javac("inner", {"i/I.java": "package i; public class I { void f() { net.minecraft.Pig.make().tick(); } }"}, str(O)), "i/", **{"fabric.mod.json": json.dumps(F.fm("inner", "1.0", depends={"minecraft": "1.20.1"}))})
F.proj("NEST", "nest", "Nest"); F.P["NEST"]["source_url"] = ""
z_ = io.BytesIO(); z = zipfile.ZipFile(z_, "w"); z.writestr("META-INF/jars/inner.jar", inner); z.writestr("fabric.mod.json", json.dumps({**F.fm("nest", "1.0", depends={"minecraft": "~1.20.1"}), "breaks": {"minecraft": ">1.20.1"}, "jars": [{"file": "META-INF/jars/inner.jar"}]})); z.close()
F.ver("NEST", "1.0", "2024-01-01", z_.getvalue(), gvs=("1.20.1",))
mod("LOST", "void f() { new Gone(); }")
mod("MOVED", "void f() { Pig.make().oink(); }", repo="https://github.com/x/moved")
imp = "package m; import org.spongepowered.asm.mixin.*; import org.spongepowered.asm.mixin.injection.*; import net.minecraft.*; "
mod("MIXOK", "", {"m/X.java": imp + "@Mixin(Pig.class) public abstract class X { @Shadow private int age; @Inject(method = \"tick\", at = @At(\"HEAD\")) void a() {} }"})
mod("MIXBAD", "", {"m/X.java": imp + "@Mixin(Pig.class) public abstract class X { @Shadow private int gone; @Inject(method = \"oink()V\", at = @At(value = \"INVOKE\", target = \"Lnet/minecraft/Gone;x()V\")) void a() {} }"})
# ---- a mod's source, whose Gradle is a script that builds what its files ask for ----
fixed = pack(javac("fixed", {"m/M.java": "package m; public class M { void f() { net.minecraft.Pig.make().snort(); } }"}, str(N)), "m/", **{"fabric.mod.json": json.dumps(F.fm("moved", "1.1", depends={"minecraft": GV}))})
broken = F.V["MOVED"][0]
def source(rule_fixes):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w")
    def w(n, t, x=0o644): i = zipfile.ZipInfo("moved-main/" + n); i.external_attr = x << 16; z.writestr(i, t)
    w("gradle.properties", "# versions\nminecraft_version=1.20.1\nloader_version=0.1\nmod_version=1.1\n"); w("src/main/java/M.java", "class M { void f() { pig.oink(); oinker(); } }"); w("fixed.jar", fixed); w("old.jar", F.F["MOVED/1.0/moved-1.0.jar"])
    w("gradlew", "#!/bin/sh\nmkdir -p build/libs\nif grep -q minecraft_version=" + GV + " gradle.properties && grep -q 'pig.snort' src/main/java/M.java; then cp fixed.jar build/libs/moved-1.1.jar; echo BUILD SUCCESSFUL; elif [ -f force ]; then cp old.jar build/libs/moved-1.0.jar; echo BUILD SUCCESSFUL; else echo 'M.java:1: error: cannot find symbol'; exit 1; fi\n", 0o755)
    z.writestr("moved-main/../../evil.txt", "no"); z.close(); F.EXTRA["codeload.github.com/x/moved/zip/HEAD"] = b.getvalue()
    F.EXTRA[f"raw.githubusercontent.com/stefantay25-ux/modhub/main/port-rules/{GV}.json"] = {"replace": [{"find": "oink", "with": "snort"}]} if rule_fixes else {}
for v in (17, 21, 25): (D / f"java/{v}/bin").mkdir(parents=True); (D / f"java/{v}/bin/java").write_text("")
script = []; seen = []
def gemini(b): seen.append(b); s = script.pop(0) if script else ("give_up", {"reason": "nothing left"}); return {"candidates": [{"content": {"role": "model", "parts": [{"text": "Working."}, {"functionCall": {"name": s[0], "args": s[1]}}]}}]}
F.GEMINI = gemini; F.EXTRA["v1beta/models"] = {"models": [{"name": "models/gemini-3.5-flash", "supportedGenerationMethods": ["generateContent"]}, {"name": "models/gemini-3-flash", "supportedGenerationMethods": ["generateContent"]}]}
# ---- a modpack on Modrinth ----
def mrpack(ver, mods):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w")
    z.writestr("modrinth.index.json", json.dumps({"name": "Cool Pack", "files": [{"path": "mods/x.jar", "hashes": {"sha1": F.V[m][0]["files"][0]["hashes"]["sha1"]}} for m in mods], "v": ver})); z.close(); return b.getvalue()
F.proj("PACK", "cool-pack", "Cool Pack", kind="modpack"); p1, p2 = mrpack(1, ["MM", "HID"]), mrpack(2, ["MM", "FAPI"]); F.ver("PACK", "1", "2024-01-01", p1, fname="p.mrpack")
b_ = io.BytesIO(); z = zipfile.ZipFile(b_, "w"); z.writestr("fabric.mod.json", json.dumps({**F.fm("fabric-api", "9.9"), "accessWidener": "api.accesswidener"})); z.writestr("api.accesswidener", "accessWidener v2 named\ntransitive-accessible method net/minecraft/Pig shut ()V\n"); z.close(); F.ver("FAPI", "9.9", "2025-01-01", b_.getvalue())
F.ver("SOD", "mc1.21.1-0.5.5", "2024-02-02", F.jar(F.fm("sodium", "0.5.5")))
ThreadingHTTPServer.handle_error = lambda *a: None
net = ThreadingHTTPServer(("127.0.0.1", 7730), F.H); threading.Thread(target=net.serve_forever, daemon=True).start()
fav = lambda p: dict(source="modrinth", id=p, slug=F.P[p]["slug"], name=F.P[p]["title"], icon="", desc="", url="https://modrinth.com/x", kind="mod")
(D / "session-key").write_text("k" * 32); (D / "config.json").write_text(json.dumps({"loadouts": {"a": {"name": "A", "favorites": [fav("SLOW"), fav("MM")]}, "p": {"name": "P", "favorites": [fav("MM"), fav("FINE")]}}, "active_loadout": "a", "seen_newest": GV}))
(H / ".local/share/ModrinthApp/profiles").mkdir(parents=True); (H / ".minecraft").mkdir()
srv = subprocess.Popen([str(HERE.parent / "target/debug/modhub"), "--no-browser"], env={**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7730", "MODHUB_GEMINI_API": "http://127.0.0.1:7730", "MODHUB_NO_OPEN": "1", "HOME": str(H), "MODHUB_DATA": str(D), "MODHUB_PORT": "7731"}, stdout=open(T / "log", "w"), stderr=subprocess.STDOUT)
time.sleep(1.5)
def ask(path, body=None, raw=None, headers=None):
    r = urllib.request.Request("http://127.0.0.1:7731" + path, raw if raw is not None else json.dumps(body or {}).encode(), {"X-Token": "k" * 32, **(headers or {})})
    try: v = json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e: v = json.loads(e.read())
    while "job" in v:
        j = ask("/api/job", {"id": v["job"]})
        if j["done"]: return j["result"] if not j["error"] else {"error": j["error"]}
        time.sleep(.03)
    return v
def port(pid, loader="fabric"):
    r = ask("/api/port/start_builtin", {"agree": True, "key": "modrinth:" + pid, "version": GV, "loader": loader})
    if "error" in r: return r
    for _ in range(600):
        p = next(p for p in ask("/api/ports")["ports"] if p["id"] == r["id"])
        if p["status"] != "working": return p
        time.sleep(.05)
    return p
changed = lambda p: (Path(p["dir"]) / "CHANGED_IN_GAME.txt").read_text() if (Path(p["dir"]) / "CHANGED_IN_GAME.txt").exists() else ""
try:
    # built-in porting
    p = port("FINE"); check("only the version limit was in the way", p["status"] == "built" and p.get("how") == "limit" and "Unofficial" in p["notes"], p)
    z = zipfile.ZipFile(p["jar"]); m = json.loads(z.read("fabric.mod.json")); check("the copy's limit now includes this version", GV in m["depends"]["minecraft"] and "META-INF/X.SF" not in z.namelist() and m["id"] == "fine", m)
    p = port("LISTS"); check("a list of types isn't mistaken for something missing", p["status"] == "built", (p, (Path(p["dir"]) / "CHANGED_IN_GAME.txt").read_text() if (Path(p["dir"]) / "CHANGED_IN_GAME.txt").exists() else ""))
    p = port("NEST"); check("a mod packed inside another gets its limit changed too", p["status"] == "built", p); z = zipfile.ZipFile(p["jar"]); m = json.loads(z.read("fabric.mod.json")); j = m["jars"][0]["file"]; check("and the outer one points at the changed copy", j in z.namelist() and GV in str(json.loads(zipfile.ZipFile(io.BytesIO(z.read(j))).read("fabric.mod.json"))["depends"]["minecraft"]) and "minecraft" not in m["breaks"], (m, z.namelist()))
    p = port("MIXOK"); check("a mixin whose targets are still there passes", p["status"] == "built", p)
    p = port("LOST"); check("a missing class is caught, and with no source it stops", p["status"] == "failed" and "source" in p["error"], p); txt = (Path(p["dir"]) / "CHANGED_IN_GAME.txt").read_text(); check("and it names what's gone", "net.minecraft.Gone" in txt, txt)
    p = port("MIXBAD"); txt = (Path(p["dir"]) / "CHANGED_IN_GAME.txt").read_text(); check("a mixin's missing hook, field and call are all caught", p["status"] == "failed" and all(x in txt for x in ("Pig.oink", "Pig.gone", "Gone")), txt)
    source(True); p = port("MOVED"); check("rename rules and a rebuild fix it, with no AI", p["status"] == "built" and p.get("how") == "rebuild" and not seen, p); check("nothing escapes the folder", not list(T.rglob("evil.txt")))
    src = (Path(p["dir"]) / "src/main/java/M.java").read_text(); check("rules only change whole names", "pig.snort()" in src and "oinker()" in src, src)
    source(False); p = port("MOVED"); check("without a key it waits for one", p["status"] == "paused" and "Gemini" in p["step"], p)
    ask("/api/port/settings", {"key": "A" * 39}); jar = "build/libs/moved-1.1.jar"
    script[:] = [("read_file", {"path": "../../config.json"}), ("fetch_url", {"url": "https://evil.example/x"}), ("write_file", {"path": "force", "content": "x"}), ("run_build", {}), ("finish", {"jar": "build/libs/moved-1.0.jar", "notes": "bad"}),
                 ("edit_file", {"path": "src/main/java/M.java", "old": "pig.oink()", "new": "pig.snort()"}), ("edit_file", {"path": "gradle.properties", "old": "1.20.1", "new": GV}), ("run_build", {"task": "build"}), ("finish", {"jar": jar, "notes": "Renamed it."})]
    ask("/api/port/continue", {"id": p["id"]}); time.sleep(.2)
    for _ in range(400):
        p = next(x for x in ask("/api/ports")["ports"] if x["id"] == p["id"])
        if p["status"] != "working": break
        time.sleep(.05)
    t = json.dumps(seen[-1]); check("the AI takes over and finishes", p["status"] == "built" and p.get("how") == "ai" and "Renamed it" in p["notes"], p)
    check("it can't read outside the folder or visit other sites", "outside the mod's folder" in t and "only reads pages from known" in t); check("a jar that would crash is refused", "would crash" in t, t[-1500:])
    check("the key never goes into the chat", "A" * 39 not in t)
    F.P["LOST"]["license"] = {"id": "ARR"}; check("all rights reserved is respected", "rights" in port("LOST").get("error", ""))
    p = port("GEN"); check("type names in generics aren't mistaken for fields", p["status"] == "built", (p, changed(p)))
    p = port("ACC"); check("an accessor whose field is gone is caught", p["status"] == "failed" and "Pig.gone" in changed(p), changed(p))
    p = port("ACCOK"); check("and one whose field is there is fine", p["status"] == "built", (p, changed(p)))
    p = port("PRIV"); check("a member that became private is caught", p["status"] == "failed" and "Pig.secret" in changed(p), changed(p))
    p = port("OPENED"); check("what Fabric API opens up may be used", p["status"] == "built", (p, changed(p)))
    p = port("MAKER"); check("an invoker that makes something is fine", p["status"] == "built", (p, changed(p)))
    check("Forge ports to old versions say why not", "26.1" in ask("/api/port/start_builtin", {"agree": True, "key": "modrinth:FINE", "version": GV, "loader": "forge"}).get("error", ""))
    # a port gets installed, and taken out again when it crashes
    prism = H / ".local/share/PrismLauncher/instances"; prism.mkdir(parents=True); g = prism / "P/.minecraft"; (g / "saves/World").mkdir(parents=True); (g / "saves/World/level.dat").write_text("world"); (prism / "P/modhub-instance.json").write_text("{}")  # one ModHub made earlier
    r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "prism", "name": "P", "loadout": "p"}); it = next(i for i in r["items"] if i["id"] == "FINE"); check("a port fills the gap", it["status"] == "ready" and it.get("ported"), it)
    check("worlds are backed up first", [zipfile.ZipFile(x).namelist() for x in (D / "world-backups").rglob("*.zip")] == [["World/level.dat"]])
    (g / "crash-reports").mkdir(); f = g / "crash-reports/crash-1.txt"; f.write_text("---- Minecraft Crash Report ----\nSuspected Mods: Fine (fine)\n"); os.utime(f, (time.time() + 9,) * 2); ask("/api/crashes/scan")
    check("a port that crashes is taken out", not list((g / "mods").glob("fine*")) and next(p for p in ask("/api/ports")["ports"] if p["name"] == "Fine")["status"] == "failed", list((g / "mods").iterdir()))
    # time machine
    iid = "prism:p"; ask("/api/problems/turn_off", {"id": iid, "file": "modmenu-11.0.jar"})
    # packs that update in place
    r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "modrinth", "name": "In App"}); check("the first time builds a pack file", r.get("export") is True and r["open"].endswith(".mrpack"), r)
    prof = H / ".local/share/ModrinthApp/profiles/In App (1)"; z = zipfile.ZipFile(r["open"]); [z.extract(n, T / "imp") for n in z.namelist() if n.startswith("overrides/")]; shutil.copytree(T / "imp/overrides", prof); (prof / "mods/hand.jar").write_bytes(b"mine"); (prof / "saves").mkdir()
    F.ver("MM", "12.0", "2025-01-01", F.jar(F.fm("modmenu", "12.0", "Mod Menu"))); r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "modrinth", "name": "In App"})
    have = sorted(x.name for x in (prof / "mods").glob("*.jar")); check("after importing, changes go straight in", r.get("export") is False and "modmenu-12.0.jar" in have and "modmenu-11.0.jar" not in have and "hand.jar" in have, (have, r.get("message")))
    check("and it shows what was updated", any(u["name"] == "Mod Menu" for u in r["updates"]), r["updates"]); st = ask("/api/state"); rec = next(x for x in st["installs"] if x["name"] == "In App"); check("it's a normal instance from now on", rec["path"] == str(prof / "mods") and not rec["export"], rec)
    r = ask("/api/instances/update", {"id": rec["id"]}); check("updating it again is fine", "error" not in r and r["changes"] == [], r)
    # follow a Modrinth modpack and keep your own mods
    s = ask("/api/local/upload", raw=p1, headers={"X-Filename": "p.mrpack"})["share"]; ask("/api/share/import", {"token": s["token"], "mode": "new"}); lid = ask("/api/state")["active_loadout"]; ask("/api/favorites/add", {"mod": fav("SLOW")})
    ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "folder", "folder": str(H / "cp/mods")}); check("nothing new yet", ask("/api/packs/check")["found"] == [])
    F.ver("PACK", "2", "2025-01-01", p2, fname="p.mrpack"); r = ask("/api/packs/check"); u = r["found"][0]["update"]; check("the author's new version is found", [x["name"] for x in u["added"]] == ["Fabric API"] and [x["name"] for x in u["removed"]] == ["Hidden Lib"] and "Slow Mod" in u["yours"], u)
    r = ask("/api/packs/apply", {"loadout": lid}); names = sorted(f["name"] for f in ask("/api/state")["favorites"]); check("the update keeps your own mods", names == ["Fabric API", "Mod Menu", "Slow Mod"], names); check("and reaches your instances", not list((H / "cp/mods").glob("hidden*")) and list((H / "cp/mods").glob("fabric-api*")) and list((H / "cp/mods").glob("slowmod*")), [x.name for x in (H / "cp/mods").iterdir()]); check("then it's up to date", ask("/api/packs/check")["found"] == [])
    # mod settings
    [os.rename(x, str(x)[:-9]) for x in (g / "mods").glob("*.disabled")]; c = g / "config"; c.mkdir(); (c / "modmenu.json").write_text('{"showIcons": true, "deep": {"size": 4, "ratio": 0.5}, "list": [1]}'); (c / "slow.toml").write_text('# Top\n[general]\n\t# How far to look.\n\t#Range: 2 ~ 32\n\trenderDistance = 8 # keep me\n\t#Allowed Values: FAST, FANCY\n\tmode = "FAST"\n\tid = "007"\n'); (c / "x.properties").write_text("#hi\non=true\nname=a=b\n"); (c / "bad.json").write_text("{nope")
    fs = ask("/api/config/files", {"id": iid})["files"]; check("finds the settings it understands", [f["file"] for f in fs] == ["modmenu.json", "slow.toml", "x.properties"] and fs[0]["mod"] == "Mod Menu", fs)
    o = ask("/api/config/open", {"id": iid, "file": "slow.toml"})["settings"]; check("reads ranges, choices and help", o[0]["min"] == 2 and o[0]["max"] == 32 and o[0]["help"] == "How far to look." and o[1]["type"] == "choice" and o[1]["choices"] == ["FAST", "FANCY"], o)
    sv = lambda f, p, v: ask("/api/config/set", {"id": iid, "file": f, "path": p, "value": v}); sv("slow.toml", ["general", "renderDistance"], 16); check("changes one value and keeps the comments", (c / "slow.toml").read_text() == '# Top\n[general]\n\t# How far to look.\n\t#Range: 2 ~ 32\n\trenderDistance = 16 # keep me\n\t#Allowed Values: FAST, FANCY\n\tmode = "FAST"\n\tid = "007"\n', (c / "slow.toml").read_text())
    check("refuses what doesn't fit", "error" in sv("slow.toml", ["general", "renderDistance"], 99) and "error" in sv("slow.toml", ["general", "renderDistance"], "x") and "error" in sv("modmenu.json", ["showIcons"], 3)); sv("modmenu.json", ["deep", "size"], 7); check("json", json.loads((c / "modmenu.json").read_text())["deep"] == {"size": 7, "ratio": 0.5}); sv("x.properties", ["on"], False); check("properties", (c / "x.properties").read_text() == "#hi\non=false\nname=a=b\n")
    ask("/api/config/reset", {"id": iid, "file": "slow.toml"}); check("reset brings the old settings back", "renderDistance = 8 # keep me" in (c / "slow.toml").read_text()); (H / ".local/share/PrismLauncher/instances/P/.minecraft/secret.json").write_text('{"a":1}'); check("can't reach other files", all("error" in ask("/api/config/open", {"id": iid, "file": x}) for x in ("../secret.json", "/etc/passwd", "..\\secret.json", "bad.json", "nope.json")))
    # the rest
    w = ask("/api/week", {"version": GV, "loader": "fabric"}); check("this week leaves out old mods", w["new"] and w["updated"] and all(x["id"] != "OLD" for x in w["updated"]), w); a = ask("/api/alternatives", {"id": "OLD", "version": GV, "loader": "fabric"}); check("alternatives never include itself or what you have", all(x["id"] not in ("OLD", "SLOW") for x in a["mods"]), a)
    check("languages", ask("/api/language", {"language": "es"}) == {"language": "es"} and "error" in ask("/api/language", {"language": "xx"})); t = ask("/api/theme", {"contrast": "high", "vision": "safe", "size": "150"})["theme"]; check("accessibility settings stick", (t["contrast"], t["vision"], t["size"]) == ("high", "safe", "150"), t)
    time.sleep(1); h = {k: v for k, v in urllib.request.urlopen("http://127.0.0.1:7731/icon.png").headers.items()}; check("pages can't be framed", h.get("X-Frame-Options") == "DENY")
    try: urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:7731/api/state", b"{}", {"X-Token": "wrong"})); check("needs the key", False)
    except urllib.error.HTTPError as e: check("needs the key", e.code == 403)
finally: srv.kill()
print(f"{ok} of {ok + bad} new-feature checks passed"); sys.exit(bad > 0)
