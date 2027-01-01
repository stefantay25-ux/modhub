"""Every launcher and client: is it found, do the mods go where that launcher reads them, and do later changes go into the same place?
Each one's folders are laid out the way its own source code (or its help pages) says."""
import io, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request, zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import fakenet as F
WIN, MAC = os.name == "nt", sys.platform == "darwin"; GV, T, bad, n = F.GV, Path(tempfile.gettempdir()).resolve() / "clients", [], 0; PORT = int(os.environ.get("TEST_PORT", "7750"))
shutil.rmtree(T, ignore_errors=True); T.mkdir(); ThreadingHTTPServer.handle_error = lambda *a: None
NET = ThreadingHTTPServer(("127.0.0.1", PORT), F.H); threading.Thread(target=NET.serve_forever, daemon=True).start()
def check(what, good, more=""):
    global n; n += 1
    if not good: bad.append(what); print("FAIL", what, "|", str(more)[:700], flush=True)
def fav(p): return dict(source="modrinth", id=p, slug=F.P[p]["slug"], name=F.P[p]["title"], icon="", desc="", url="https://modrinth.com/x", kind=F.P[p]["project_type"])
H = T / "home"; D = H / ".modhub"; ROAM, LOCAL = H / "AppData/Roaming", H / "AppData/Local"; SUP, SHARE, CONF = H / "Library/Application Support", H / ".local/share", H / ".config"
pick = lambda w, m, l: w if WIN else m if MAC else l
BASE = pick(ROAM, SUP, SHARE); EL = pick(ROAM, SUP, CONF); MC = pick(ROAM / ".minecraft", SUP / "minecraft", H / ".minecraft")
D.mkdir(parents=True); MC.mkdir(parents=True); (MC / "launcher_profiles.json").write_text("{}"); (D / "session-key").write_text("k" * 32)
(D / "config.json").write_text(json.dumps({"seen_newest": GV, "loadouts": {"a": {"name": "Pack", "favorites": [fav("SOD"), fav("MM")]}}, "active_loadout": "a"}))
def call(path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT + 1}{path}", json.dumps(body or {}).encode(), {"X-Token": "k" * 32})
    try: return json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e: return json.loads(e.read())
def ask(path, body=None):
    v = call(path, body)
    while "job" in v:
        j = call("/api/job", {"id": v["job"]})
        if j["done"]: return j["result"] if not j["error"] else {"error": j["error"]}
        time.sleep(.03)
    return v
cfg = lambda: json.loads((D / "config.json").read_text(encoding="utf-8")); rec = lambda l: next((i for i in cfg()["installs"] if i["launcher"] == l), None)
srv = subprocess.Popen([str(HERE.parent / ("target/debug/modhub" + (".exe" if WIN else ""))), "--no-browser"], stdout=open(T / "log", "w"), stderr=subprocess.STDOUT,
    env={**{k: v for k, v in os.environ.items() if not k.startswith("XDG_")}, "MODHUB_TEST_NET": f"http://127.0.0.1:{PORT}", "MODHUB_NO_OPEN": "1", "HOME": str(H), "USERPROFILE": str(H), "APPDATA": str(ROAM), "LOCALAPPDATA": str(LOCAL), "MODHUB_DATA": str(D), "MODHUB_PORT": str(PORT + 1), "MODHUB_TEST_RUNNING": str(T / "none")})
for _ in range(100):
    try: call("/api/state"); break
    except OSError: time.sleep(.05)
found = lambda l: next(x["found"] for x in call("/api/state")["launchers"] if x["id"] == l)
jars = lambda d: sorted(p.name.split("-")[0] for p in Path(d).glob("*.jar"))
def mods_of(l, home):  # change the modpack twice, and see it arrive in the same place
    own = home / "mods/my-own.jar"; own.write_bytes(b"mine"); i = rec(l)["id"]
    call("/api/favorites/add", {"mod": fav("LITH")}); r = ask("/api/instances/update", {"id": i})
    check(f"{l}: a mod added later goes into the same one", "lithium" in jars(home / "mods") and not r.get("export") and "error" not in r, (r.get("error"), r.get("message"), jars(home / "mods")))
    call("/api/favorites/remove", {"source": "modrinth", "id": "LITH"}); r = ask("/api/instances/update", {"id": i})
    check(f"{l}: and one you take out leaves again, your own stays", "lithium" not in jars(home / "mods") and "sodium" in jars(home / "mods") and own.exists(), jars(home / "mods"))
    check(f"{l}: listed once", sum(x["launcher"] == l for x in cfg()["installs"]) == 1); own.unlink()
    check(f"{l}: its mods can be brought into ModHub", any(Path(f["path"]) == home / "mods" for f in call("/api/mod_folders")["folders"]), call("/api/mod_folders"))
try:
    # ---- the ones that import a pack file once ----
    gd = BASE / "gdlauncher_carbon"; xm = EL / "xmcl"; games = H / "Games/xmcl"
    EXPORT = {
        "modrinth": (BASE / "ModrinthApp", "profiles/{}", {}), "curseforge": (H / ("Documents/curseforge/minecraft" if MAC else "curseforge/minecraft"), "Instances/{}", {}),
        "oneclient": (BASE / "Polyfrost/OneClient", "clusters/{}", {".instance.json": {"name": "N", "mc_version": GV, "mc_loader": "fabric"}}),
        "norisk": (pick(ROAM / "norisk/NoRiskClientV3/data", SUP / "gg.norisk.NoRiskClientV3", SHARE / "noriskclientv3"), "profiles/{}", {}),
        "atlauncher": (pick(ROAM / "ATLauncher", SUP / "ATLauncher", SHARE / "atlauncher"), "instances/{}", {"instance.json": {"id": GV, "launcher": {"name": "N", "loaderVersion": {"type": "Fabric"}}}}),
        "gdlauncher": (gd / "data", "instances/{}/instance", {"../instance.json": {"name": "N", "game_configuration": {"version": {"release": GV, "modloaders": [{"type": "Fabric", "version": "0.16"}]}}}}),
        "xmcl": (games, "instances/{}", {"instance.json": {"name": "N", "runtime": {"minecraft": GV, "fabricLoader": "0.16"}}}),
        "hmcl": (MC, "versions/{}", {}), "dawn": (EL / "Dawn", "profiles/{}", {})}
    for l, (root, inst, meta) in EXPORT.items():
        if l != "hmcl": check(f"{l}: not found before it's there", found(l) is False)
        root.mkdir(parents=True, exist_ok=True)
        if l == "xmcl": xm.mkdir(parents=True); (xm / "root").write_text(str(games))
        if l == "hmcl": pick(ROAM / ".hmcl", SUP / "hmcl", SHARE / "hmcl").mkdir(parents=True)
        check(f"{l}: found", found(l) is True, call("/api/state")["default_paths"])
        r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": l}); check(f"{l}: builds a pack", r.get("export") is True and Path(r["open"]).is_file() and r["launcher"] == l, r)
        if "error" in r: continue
        z = zipfile.ZipFile(r["open"]); x = json.loads(z.read("manifest.json" if l == "curseforge" else "modrinth.index.json"))
        check(f"{l}: with the right Minecraft and loader", (x["minecraft"]["version"] == GV and x["minecraft"]["modLoaders"][0]["id"] == "fabric-0.16") if l == "curseforge" else x["dependencies"] == {"minecraft": GV, "fabric-loader": "0.16"}, x)
        check(f"{l}: says how to import it", len(r["message"]) > 60 and ("Drag" in r["message"] or ">" in r["message"]), r["message"])
        if l == "atlauncher":  # built again while the launcher still has the file open
            h_ = open(r["open"], "rb"); r2 = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": l}); h_.close(); check("a file that's still open doesn't stop a new one", "error" not in r2 and Path(r2["open"]).is_file(), r2)
        check(f"{l}: its file isn't another launcher's", len({Path(i["open"]).name for i in cfg()["installs"] if i["export"]} | {Path(r["open"]).name}) == len([i for i in cfg()["installs"] if i["export"]]) or l == "atlauncher", [i["open"] for i in cfg()["installs"]])
        home = root / inst.format("Pack " + GV); (root / inst.format("Someone else's") / "mods").mkdir(parents=True)
        for f in z.namelist():
            if f.startswith("overrides/") and not f.startswith("overrides/mods/" if l == "oneclient" else "-"): p = home / f[10:]; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(z.read(f))
        for k, v in meta.items(): (home / k).resolve().write_text(json.dumps(v))
        if l == "oneclient":  # it fills the mods folder the first time you start the game
            (home / "mods").mkdir()  # there, but empty: what the real one does
            r = ask("/api/instances/update", {"id": rec(l)["id"]}); check("oneclient: asks you to start it once first", "Start it there once" in r.get("error", "") and rec(l)["export"] is True and not jars(home / "mods"), r)
            for f in z.namelist():
                if f.startswith("overrides/mods/"): (home / f[10:]).write_bytes(z.read(f))
        for _ in range(60):
            if not rec(l)["export"]: break
            time.sleep(.5)
        check(f"{l}: ModHub notices it's been imported", rec(l)["export"] is False and Path(rec(l)["path"]) == home / "mods", rec(l))
        if Path(rec(l)["path"] or "x") == home / "mods": mods_of(l, home)
        check(f"{l}: the other one is left alone", not list((root / inst.format("Someone else's") / "mods").iterdir()))
        # another Minecraft version is a new pack, and never overwrites this one
    r = ask("/api/install", {"version": GV, "loader": "quilt", "launcher": "gdlauncher", "name": "Pack " + GV}); check("another loader builds a new pack instead of mixing", r.get("export") is True or "error" in r, r)

    # ---- the ones ModHub writes itself ----
    r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "multimc"}); check("multimc: says where it looked", "Couldn't find MultiMC" in r.get("error", ""), r); check("multimc: asks where it is", next(x for x in call("/api/state")["launchers"] if x["id"] == "multimc")["asks"] is True)
    odd = H / "My Stuff/MultiMC"; odd.mkdir(parents=True); call("/api/settings", {"paths": {"multimc": str(odd)}}); check("multimc: an empty folder isn't it", found("multimc") is False)
    (odd / "multimc.cfg").write_text("InstanceDir=packs\nLanguage=en\n"); (odd / "packs/Mine").mkdir(parents=True); (odd / "packs/Mine/instance.cfg").write_text("InstanceType=OneSix\nname=Mine\n"); check("multimc: found where you said", found("multimc") is True)
    r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "multimc", "name": "Fun #1"}); i = odd / "packs/Fun #1"; p = json.loads((i / "mmc-pack.json").read_text()) if i.exists() else {}
    check("multimc: a ready instance", p.get("components", [{}])[0].get("version") == GV and "name=Fun \\#1" in (i / "instance.cfg").read_text() and "[General]" not in (i / "instance.cfg").read_text() and jars(i / ".minecraft/mods") == ["modmenu", "sodium"], (r, p)); mods_of("multimc", i / ".minecraft")
    call("/api/instances/rename", {"id": rec("multimc")["id"], "name": "Funnier #2"}); check("multimc: renaming works", "name=Funnier \\#2" in (i / "instance.cfg").read_text() and "InstanceType=OneSix" in (i / "instance.cfg").read_text(), (i / "instance.cfg").read_text())
    r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "multimc", "name": "Mine"}); check("multimc: never takes over your own", not (odd / "packs/Mine/mmc-pack.json").exists() and (odd / "packs/Mine (2)/mmc-pack.json").exists(), r)

    # ---- the ones you choose a folder in: the right one is offered ----
    def offered(l, gv=GV, lo="fabric"): return call("/api/launcher/folders", {"launcher": l, "version": gv, "loader": lo})["folders"]
    lun = H / ".lunarclient/profiles"
    for v, d in (("1.21", f"fabric-{GV}"), ("1.21", "fabric-1.21.11"), ("1.8", "forge-1.8.9")): (lun / v / "mods" / d).mkdir(parents=True)
    ftb = pick(LOCAL, SUP, H) / ".ftba"; far = H / "Big disk/ftb"
    for r_, v, name in ((ftb / "instances", GV, "Skies"), (ftb / "instances", "1.20.1", "Old one"), (far, GV, "On the big disk")): d = r_ / name.lower(); d.mkdir(parents=True); (d / "instance.json").write_text(json.dumps({"name": name, "mcVersion": v, "modLoader": f"{v}-fabric-0.16"}))
    (ftb / "storage").mkdir(); (ftb / "storage/settings.json").write_text(json.dumps({"instanceLocation": str(far)}))
    (MC / "sklauncher").mkdir(); (MC / "instances" / f"My_{GV}").mkdir(parents=True)
    tech = pick(ROAM / ".technic", SUP / "technic", H / ".technic"); (tech / f"modpacks/pack-{GV}/mods").mkdir(parents=True)
    lab = MC / "labymod-neo"; (lab / f"fabric/{GV}/mods").mkdir(parents=True); (lab / "assets").mkdir()
    for l, name, want in (("lunar", f"1.21 fabric-{GV}", lun / f"1.21/mods/fabric-{GV}"), ("ftb", "Skies", ftb / "instances/skies/mods"), ("sklauncher", f"My_{GV}", MC / f"instances/My_{GV}/mods"), ("technic", f"pack-{GV}", tech / f"modpacks/pack-{GV}/mods"), ("labymod", f"fabric {GV}", lab / f"fabric/{GV}/mods")):
        check(f"{l}: found", found(l) is True); fs = offered(l); fit = [f for f in fs if f["fits"]]
        check(f"{l}: offers the folder for your version first", fs and Path(fs[0]["path"]) == want or l == "ftb" and any(Path(f["path"]) == want for f in fit), fs); check(f"{l}: with a name you'd know", any(f["name"] == name for f in fit), fs)
        r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": l, "folder": str(want)}); check(f"{l}: the mods are in", jars(want) == ["modmenu", "sodium"], r)
        if l != "lunar": mods_of(l, want.parent)
    check("ftb: also where you moved them to", any(Path(f["path"]) == far / "on the big disk/mods" for f in offered("ftb")), offered("ftb")); check("ftb: the other version isn't offered as a match", [f["name"] for f in offered("ftb") if not f["fits"]] == ["Old one"], offered("ftb"))
    call("/api/favorites/add", {"mod": fav("SH")}); w = lun / f"1.21/mods/fabric-{GV}"; r = ask("/api/instances/update", {"id": rec("lunar")["id"]}); check("lunar: shaders go where Lunar reads them", any((MC / "shaderpacks").glob("bsl*")) and not (lun / "1.21/mods/shaderpacks").exists(), r)
    call("/api/favorites/remove", {"source": "modrinth", "id": "SH"}); ask("/api/instances/update", {"id": rec("lunar")["id"]}); check("lunar: and leave again", not any((MC / "shaderpacks").glob("bsl*")))
    r = ask("/api/install", {"version": GV, "loader": "neoforge", "launcher": "lunar", "folder": str(w)}); check("lunar: only what Lunar can run", "Lunar Client runs Fabric mods" in r.get("error", ""), r); check("lunar: 1.8.9 with Forge is offered", any(f["fits"] and "1.8.9" in f["path"] for f in offered("lunar", "1.8.9", "forge")), offered("lunar", "1.8.9", "forge"))
    # several Lunar versions share .minecraft's shaders: each install only ever takes out its own
    sp = MC / "shaderpacks"; w2 = lun / "1.21/mods/fabric-1.21.11"; lid = rec("lunar")["id"]; keep = lambda: sorted(p.name for p in sp.glob("*.zip"))
    call("/api/favorites/add", {"mod": fav("SH")}); ask("/api/instances/update", {"id": lid}); had = keep(); bsl = (sp / had[0]).read_bytes()
    call("/api/favorites/remove", {"source": "modrinth", "id": "SH"}); ask("/api/instances/update", {"id": lid}); check("lunar: the shader is gone again", had and not keep(), (had, keep()))
    (sp / had[0]).write_bytes(bsl); call("/api/favorites/add", {"mod": fav("SH")}); ask("/api/instances/update", {"id": lid}); call("/api/favorites/remove", {"source": "modrinth", "id": "SH"}); ask("/api/instances/update", {"id": lid}); check("lunar: a shader you already had is never deleted", keep() == had, keep()); (sp / had[0]).unlink()
    call("/api/favorites/add", {"mod": fav("SH")}); ask("/api/instances/update", {"id": lid}); (sp / ".modhub-for-1.20-fabric-1.20.1.json").write_text(json.dumps({"modrinth:SH": had[0]})); call("/api/favorites/remove", {"source": "modrinth", "id": "SH"}); ask("/api/instances/update", {"id": lid}); check("lunar: nor one that another Lunar version uses", keep() == had, keep())
    # HMCL with its usual folder, next to itself; Prism in a folder that isn't Prism's; a pack whose version nobody wrote down
    hm = H / "Downloads/HMCL"; (hm / ".hmcl").mkdir(parents=True); (hm / ".minecraft/versions").mkdir(parents=True); check("hmcl: its own folder is found", Path(call("/api/state")["default_paths"]["hmcl"]) == hm / ".minecraft", call("/api/state")["default_paths"]["hmcl"])
    call("/api/settings", {"paths": {"hmcl": str(hm)}}); call("/api/loadouts/create", {"name": "H"}); call("/api/favorites/add", {"mod": fav("SOD")}); r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "hmcl"}); z = zipfile.ZipFile(r["open"]); g = hm / f".minecraft/versions/H {GV}"
    for f in z.namelist():
        if f.startswith("overrides/"): p = g / f[10:]; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(z.read(f))
    z.close(); hid = f"hmcl:h {GV}"; r = ask("/api/instances/update", {"id": hid}); check("hmcl: also when you chose HMCL's own folder", not r.get("export") and "error" not in r, r)
    (H / "x").mkdir(); (H / "x/prismlauncher.exe").write_bytes(b""); call("/api/settings", {"paths": {"prism": str(H / "x")}}); check("prism: a folder without its instances isn't it", found("prism") is False); call("/api/settings", {"paths": {}})
    (tech / "modpacks/tekkit").mkdir(); f = next(f for f in offered("technic") if f["name"] == "tekkit"); check("a pack of unknown version says so", f["version"] == "" and f["fits"] is False, f)
    # OneClient puts everything back if three or more mods all vanish at once: one is left as switched off, so it sees they were changed
    one = next(i for i in cfg()["installs"] if i["launcher"] == "oneclient"); o = Path(one["path"]); call("/api/loadouts/switch", {"id": one["loadout"]}); call("/api/favorites/add", {"mod": fav("LITH")}); ask("/api/instances/update", {"id": one["id"]})
    def ages(which):  # as if these were installed in older versions
        m = json.loads((o / ".modhub.json").read_text())
        for i, (k, f) in enumerate(list(m.items())[:which]): (o / f).unlink(); (o / f"old-{i}.jar").write_bytes(b"old%d" % i); m[k] = f"old-{i}.jar"
        (o / ".modhub.json").write_text(json.dumps(m)); ask("/api/instances/update", {"id": one["id"]}); return sorted(p.name for p in o.iterdir())
    n0 = len(jars(o)); left = ages(n0); check("oneclient: when every mod is new, it's told so", n0 >= 3 and len(jars(o)) == n0 and [x for x in left if x.startswith("old-")] == ["old-0.jar.disabled"] and ".modhub-one-old" not in left, (n0, left)); (o / "old-0.jar.disabled").unlink()
    left = ages(n0 - 1); check("oneclient: and not when one stayed", not [x for x in left if "old" in x], left)
    left = ages(n0); ages(n0); left = [x for x in sorted(p.name for p in o.iterdir()) if x.endswith(".disabled")]; check("oneclient: and what's left behind doesn't pile up", len(left) == 1, left)
    # a folder of yours that already had some of the same things
    y = H / "yours"; (y / "mods").mkdir(parents=True); (y / "shaderpacks").mkdir(); call("/api/loadouts/create", {"name": "Y"}); [call("/api/favorites/add", {"mod": fav(k)}) for k in ("SOD", "MM", "SH")]
    own = next((odd / "packs/Mine (2)/.minecraft/mods").glob("modmenu*")); shutil.copy(own, y / "mods"); (y / "shaderpacks" / had[0]).write_bytes(bsl); put = lambda: ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "folder", "folder": str(y / "mods")})
    r = put(); check("yours: installing into it works", {"modmenu", "sodium"} <= set(jars(y / "mods")) and "error" not in r, jars(y / "mods")); put(); [call("/api/favorites/remove", {"source": "modrinth", "id": k}) for k in ("SOD", "MM", "SH")]; call("/api/favorites/add", {"mod": fav("LITH")}); put()
    check("yours: what you already had stays when it leaves the modpack", (y / "mods" / own.name).exists() and (y / "shaderpacks" / had[0]).exists(), jars(y / "mods")); check("yours: what ModHub added leaves", jars(y / "mods") == ["fabric", "lithium", "modmenu"], jars(y / "mods"))
    call("/api/favorites/add", {"mod": fav("MM")}); put(); m = json.loads((y / "mods/.modhub.json").read_text()); (y / "mods" / own.name).rename(y / "mods/modmenu-0.1.jar"); m["modrinth:MM"] = "modmenu-0.1.jar"; (y / "mods/.modhub.json").write_text(json.dumps(m)); (y / "mods/.modhub-yours.json").write_text(json.dumps({"modrinth:MM": "modmenu-0.1.jar"})); put(); check("yours: but an update still replaces the old version", [p.name for p in (y / "mods").glob("modmenu*")] == [own.name], jars(y / "mods"))
    call("/api/instances/remove", {"id": rec("lunar")["id"]}); check("lunar: taken off the list, it doesn't hold on to shaders", not list(sp.glob(".modhub-for-1.21-*")), list(sp.iterdir()))
    # clients with mods of their own, and packs that already have some
    st = {x["id"]: x for x in call("/api/state")["launchers"]}; check("clients with mods of their own say what that means", all(len(st[x]["own"]) > 30 for x in ("oneclient", "norisk", "lunar", "dawn", "labymod", "ftb", "technic")) and not any(st[x]["own"] for x in ("official", "prism", "multimc", "modrinth", "curseforge", "atlauncher", "gdlauncher", "xmcl", "hmcl", "sklauncher", "folder")), {k: v["own"] for k, v in st.items()}); check("and the ones that can clash are named", "sodium" in st["lunar"]["has"] and "{}" in st["lunar"]["clash"] and "iris" in st["labymod"]["has"] and "OptiFine" in st["labymod"]["clash"])
    d = ftb / "instances/skies/mods"; [p.unlink() for p in d.glob("sodium*")]; theirs = next((odd / "packs/Mine (2)/.minecraft/mods").glob("sodium*")); m = json.loads((d / ".modhub.json").read_text()); m = {k: v for k, v in m.items() if not v.startswith("sodium")}; (d / ".modhub.json").write_text(json.dumps(m)); shutil.copy(theirs, d / "sodium-from-the-pack.jar")
    call("/api/loadouts/create", {"name": "Twice"}); call("/api/favorites/add", {"mod": fav("SOD")}); r = ask("/api/install", {"version": GV, "loader": "fabric", "launcher": "ftb", "folder": str(d)}); check("ftb: a mod the pack already has is pointed out", any(p["type"] == "duplicate" for p in r.get("problems", [])) and (d / "sodium-from-the-pack.jar").exists(), (r.get("problems"), jars(d)))
    r = ask("/api/problems/keep_ours", {"id": rec("ftb")["id"]}); check("ftb: and you can keep just one", len(list(d.glob("sodium*.jar"))) == 1 and (d / "sodium-from-the-pack.jar.disabled").exists(), sorted(p.name for p in d.iterdir()))
    check("nothing to offer is fine", offered("folder") == [] and offered("nope") == [])
    s = call("/api/state"); check("every launcher has a name, a description and a folder", all(x["name"] and x["desc"] and (x["key"] or x["id"] == "folder") for x in s["launchers"]) and len({x["id"] for x in s["launchers"]}) == len(s["launchers"]) == 18 and all(x["key"] in s["default_paths"] for x in s["launchers"] if x["key"]), len(s["launchers"]))
finally: srv.kill()
print(f"clients: {n - len(bad)} of {n} good"); sys.exit(bool(bad))
