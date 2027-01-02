"""Mods that aren't on Modrinth, tried for real against a stand-in GitHub: by link, by file, from a folder, and kept up to date."""
import hashlib, io, json, os, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import fakenet as F
WIN = os.name == "nt"; GV = F.GV; OLD = "1.20.1"; T = Path(os.environ.get("TMPDIR", "/tmp")) / "outside"; shutil.rmtree(T, ignore_errors=True); H = T / "home"; D = H / ".modhub"; D.mkdir(parents=True); (H / ".minecraft").mkdir(); M = H / "game/mods"; M.mkdir(parents=True)
NP, AP = int(os.environ.get("TEST_PORT", "7760")), int(os.environ.get("TEST_PORT", "7760")) + 1
ok = bad = 0
def check(what, good, more=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good: print("FAIL", what, str(more)[:700])
hits = []
class Net(F.H):
    def do_GET(s): hits.append(s.path.split("?")[0][1:]); super().do_GET()
n = [100]
def release(repo, tag, assets, date="2026-01-01", pre=False, name="", body="", first=True):
    """assets: {file name: bytes}"""
    out = []
    for f, d in assets.items():
        n[0] += 1; u = f"github.com/{repo}/releases/download/{tag}/{f}"; F.EXTRA[u] = d
        out.append({"id": n[0], "name": f, "state": "uploaded", "size": len(d), "digest": "sha256:" + hashlib.sha256(d).hexdigest(), "browser_download_url": "https://" + u})
    l = F.EXTRA.setdefault(f"api.github.com/repos/{repo}/releases", []); l.insert(0 if first else len(l), {"tag_name": tag, "name": name, "draft": False, "prerelease": pre, "published_at": date + "T00:00:00Z", "body": body, "assets": out})
mod = lambda i, v, mc=None, repo=None, **k: F.jar(F.fm(i, v, **({"depends": {"minecraft": mc}} if mc else {}), **({"contact": {"sources": f"https://github.com/{repo}"}} if repo else {}), **k))
toml = lambda i, v, mc: F.jar(toml=f'[[mods]]\nmodId="{i}"\nversion="{v}"\ndisplayName="{i.title()}"\n[[dependencies.{i}]]\nmodId="minecraft"\nmandatory=true\nversionRange="{mc}"\n')
# one file per version and loader, named after them, with the source next to it
release("me/gadget", "v1.0", {f"gadget-fabric-{OLD}-1.0.jar": mod("gadget", "1.0", OLD), f"gadget-forge-{GV}-1.0.jar": toml("gadget", "1.0", f"[{GV}]"), f"gadget-fabric-{GV}-1.0-sources.jar": b"PK", f"gadget-fabric-{GV}-1.0.jar": mod("gadget", "1.0", GV)}, body="First one")
# says nothing in its names: only the file itself knows. Its own version looks like a Minecraft version
release("me/quiet", "1.20.1", {"quiet.jar": mod("quiet", "1.20.1", ">=1.21 <1.22")}); release("me/quiet", "1.20.2", {"quiet.jar": mod("quiet", "1.20.2", ">=1.22")}, date="2026-02-01")
release("me/late", "v3", {f"late-{OLD}.jar": mod("late", "3", OLD)})
release("me/loose", "v1", {"loose-1.0.jar": mod("loose", "1.0", ">=1.16")})
release("me/two", "v1", {f"other-{GV}.jar": mod("other", "1", GV), f"wanted-{GV}.jar": mod("wanted", "1", GV)})
release("me/tools", "v1", {"tool.exe": b"MZ", "notes.zip": F.jar(extra="hi")}); F.EXTRA["api.github.com/repos/me/nothing/releases"] = []
def olden(i, v, mc, **k):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w"); z.writestr("mcmod.info", json.dumps([{"modid": i, "name": i.title(), "version": v, **({"mcversion": mc} if mc else {}), **k}])); z.close(); return b.getvalue()
b = io.BytesIO(olden("many", "1", "1.8.9")); q = zipfile.ZipFile(b, "a"); q.writestr("fabric.mod.json", json.dumps(F.fm("many", "1", depends={"minecraft": "1.16.5", "wrong-loader": "*"}))); q.writestr("META-INF/mods.toml", '[[mods]]\nmodId="many"\n[[dependencies.many]]\nmodId="minecraft"\nmandatory=true\nversionRange="[1.16.5]"\n'); q.close(); release("me/many", "v1", {"Many-2.1.jar": b.getvalue()})
release("me/pvp", "v1", {f"pvp-1-{GV}-{k}.jar": F.jar(F.fm("pvp", "1", depends={"minecraft": GV}), extra=k) for k in ("cheat", "legit", "lite")}); release("me/pvp", "v2", {f"pvp-2-{GV}-{k}.jar": F.jar(F.fm("pvp", "2", depends={"minecraft": GV}), extra=k) for k in ("cheat", "legit", "lite")}, date="2026-06-01"); release("me/pvp", "v0", {f"pvp-0-{OLD}-cheat.jar": mod("pvp", "0", OLD)}, first=False)
release("me/skies", "v1.11.0", {"Skies-1.11.0.jar": olden("skies", "1.11.0", "1.8.9"), "Skies-1.11.0.jar.asc": b"sig"})
z = io.BytesIO(); q = zipfile.ZipFile(z, "w"); q.writestr("pack.mcmeta", '{"pack":{"description":"Shiny","pack_format":34}}'); q.close(); release("me/shiny", "v2", {"Shiny.zip": z.getvalue()})
release("me/sodium-too", "v1", {"sodium-copy.jar": F.F["SOD/mc1.21.1-0.6.0/sodium-mc1.21.1-0.6.0.jar"]})
release("me/beta", "v2-beta", {f"beta-{GV}-2.jar": mod("beta", "2", GV)}, pre=True); release("me/beta", "v1", {f"beta-{GV}-1.jar": mod("beta", "1", GV)}, first=False)
F.EXTRA["files.example.com/mods/My%20Mod-1.21.1.jar"] = mod("mymod", "1", GV); F.EXTRA["files.example.com/page.jar"] = b"<html>no</html>"
net = ThreadingHTTPServer(("127.0.0.1", NP), Net); threading.Thread(target=net.serve_forever, daemon=True).start()
(D / "session-key").write_text("k" * 32); (D / "config.json").write_text(json.dumps({"loadouts": {"a": {"name": "A", "favorites": []}}, "active_loadout": "a", "seen_newest": GV, "links": False}))
env = {**os.environ, "MODHUB_TEST_NET": f"http://127.0.0.1:{NP}", "MODHUB_NO_OPEN": "1", "HOME": str(H), "USERPROFILE": str(H), "MODHUB_DATA": str(D), "MODHUB_PORT": str(AP), "MODHUB_TEST_RUNNING": str(T / "none")}
srv = subprocess.Popen([str(HERE.parent / ("target/debug/modhub" + ".exe" * WIN)), "--no-browser"], env=env, stdout=-3, stderr=-3); time.sleep(2)
def ask(path, body=None, raw=None, headers=None):
    r = urllib.request.Request(f"http://127.0.0.1:{AP}" + path, raw if raw is not None else json.dumps(body or {}).encode(), {"X-Token": "k" * 32, **(headers or {})})
    try: v = json.loads(urllib.request.urlopen(r, timeout=60).read())
    except urllib.error.HTTPError as e: v = json.loads(e.read())
    while "job" in v:
        j = ask("/api/job", {"id": v["job"]})
        if j["done"]: return j["result"] if not j["error"] else {"error": j["error"]}
        time.sleep(.03)
    return v
link = lambda l, v=GV, lo="fabric": ask("/api/local/link", {"link": l, "version": v, "loader": lo})
up = lambda name, data: ask("/api/local/upload", raw=data, headers={"X-Filename": urllib.request.quote(name)})
put = lambda v=GV, lo="fabric", d=M: ask("/api/install", {"version": v, "loader": lo, "launcher": "folder", "folder": str(d)})
jars = lambda d=M: sorted(p.name for p in Path(d).glob("*.jar"))
favs = lambda: {f["name"]: f for f in ask("/api/state")["favorites"]}
def clear():
    for f in favs().values(): ask("/api/favorites/remove", {"source": f["source"], "id": f["id"]})
row = lambda r, name: next((i for i in r.get("items", []) if i["name"] == name), {})
try:
    # a GitHub link
    r = link("github.com/me/gadget"); check("a GitHub link picks the file for your version and loader", r.get("file") == f"gadget-fabric-{GV}-1.0.jar" and r["from"] == "github" and r["item"]["follow"] is True, r)
    r = put(); check("and it's installed", jars() == [f"gadget-fabric-{GV}-1.0.jar"] and row(r, "Gadget")["version"] == "v1.0", (jars(), r)); check("adding it twice does nothing", link("https://github.com/me/gadget/releases").get("already") and len(favs()) == 1)
    d2 = H / "forge/mods"; d2.mkdir(parents=True); put(lo="forge", d=d2); check("the same mod for Forge gets the Forge file", jars(d2) == [f"gadget-forge-{GV}-1.0.jar"], jars(d2)); d3 = H / "old/mods"; d3.mkdir(parents=True); put(v=OLD, d=d3); check("and for an older version, that one's file", jars(d3) == [f"gadget-fabric-{OLD}-1.0.jar"], jars(d3))
    hits.clear(); put(); check("nothing is downloaded again when it's all there", not [h for h in hits if h.endswith(".jar")], hits); check("nothing to update yet", ask("/api/mods/updates")["items"] == [])
    release("me/gadget", "v1.1", {f"gadget-fabric-{GV}-1.1.jar": mod("gadget", "1.1", GV)}, date="2026-03-01", body="Better"); u = ask("/api/mods/updates")["items"]
    check("a new release shows up as an update, only where it fits", [(x["from"], x["to"], x["changelog"], x["version"], x["loader"]) for x in u] == [("v1.0", "v1.1", "Better", GV, "fabric")], u)
    r = ask("/api/mods/update_all", {}) if False else put(); check("updating swaps the file", jars() == [f"gadget-fabric-{GV}-1.1.jar"] and [(x["from"], x["to"]) for x in r["updates"]] == [("v1.0", "v1.1")], (jars(), r.get("updates"))); check("and then it's up to date", not [x for x in ask("/api/mods/updates")["items"] if x["version"] == GV and x["loader"] == "fabric"])
    i = favs()["Gadget"]["id"]; kept = {p.name for p in (D / "files" / i).glob("*")} if (D / "files").exists() else None; check("old downloads are cleaned up", kept is None or len(kept) == 3, kept)
    release("me/gadget", "v9", {f"gadget-fabric-{GV}-9.jar": mod("impostor", "9", GV)}, date="2026-04-01"); put(); check("a different mod under the same name is never installed", jars() == [f"gadget-fabric-{GV}-1.1.jar"], jars()); hits.clear(); put(); check("and isn't downloaded every time", not [h for h in hits if h.endswith(".jar")], hits)
    x = F.EXTRA.pop("api.github.com/repos/me/gadget/releases"); r = put(); check("still installs when GitHub can't be reached", jars() == [f"gadget-fabric-{GV}-1.1.jar"] and row(r, "Gadget")["status"] == "ready", (r, jars())); F.EXTRA["api.github.com/repos/me/gadget/releases"] = x
    # a newer one of your own, and turning it off
    up(f"gadget-dev.jar", mod("gadget", "2.0-mine", GV)); ask("/api/local/version", {"id": i, "file": "gadget-dev.jar", "version": GV}); r = put(); check("your own newer file wins", jars() == ["gadget-dev.jar"], (jars(), row(r, "Gadget"))); ask("/api/local/remove_file", {"id": i, "file": "gadget-dev.jar"})
    r = ask("/api/local/follow", {"id": i, "on": False}); f = favs()["Gadget"]; check("turning updates off keeps what it has", not f["follow"] and "gh" not in f and {x["version"] for x in f["files"]} == {GV, OLD}, f); put(); check("and it still installs", jars() == [f"gadget-fabric-{GV}-1.1.jar"], jars()); put(lo="forge", d=d2); check("with the right loader", jars(d2) == [f"gadget-forge-{GV}-1.0.jar"], jars(d2)); clear(); check("taking it out removes its downloads", not (D / "files" / i).exists())
    # names that say little
    r = link("https://github.com/me/quiet.git"); check("reads the file when its name says nothing", r.get("file") == "quiet.jar" and r["item"]["gh"][f"{GV}|fabric"]["tag"] == "1.20.1", r)
    r = link("github.com/me/late"); check("not out for your version yet: added, and says so", r.get("version") is None and r["item"]["name"] == "Late", r); r = put(); check("the others still go in", jars() == ["quiet.jar"] and row(r, "Late")["status"] == "needs_file" and row(r, "Late")["follows"] and "on GitHub yet" in str(row(r, "Late")["notes"]), (jars(), row(r, "Late")))
    release("me/late", "v4", {f"late-{GV}.jar": mod("late", "4", GV)}, date="2026-05-01"); u = ask("/api/mods/updates")["items"]; check("once it's out, you hear about it", [(x["name"], x["to"]) for x in u if x["version"] == GV and x["loader"] == "fabric" and x["instance_name"]] == [("Late", "v4")], u); put(); check("and it's added", jars() == [f"late-{GV}.jar", "quiet.jar"], jars())
    r = link("github.com/me/loose"); check("'1.16 or newer' isn't taken as made for your version", r.get("version") is None and "gh" in r["item"] and not r["item"]["gh"], r)
    r = link("github.com/me/skies", "1.8.9", "forge"); check("old Forge mods, for 1.8.9", r.get("file") == "Skies-1.11.0.jar" and r["item"]["name"] == "Skies", r); r = link("github.com/me/skies"); d4 = H / "old forge/mods"; d4.mkdir(parents=True); r = put(v="1.8.9", lo="forge", d=d4); check("they install, and nothing is wrong with them", jars(d4) == ["Skies-1.11.0.jar"] and not r.get("problems"), (jars(d4), r)); r = put(); check("but not on a new version", "Skies-1.11.0.jar" not in jars() and row(r, "Skies")["status"] == "needs_file", jars())
    r = link("github.com/me/pvp"); check("never picks a cheat version by itself", r.get("file") in (f"pvp-2-{GV}-legit.jar", f"pvp-2-{GV}-lite.jar"), r); clear(); r = link("github.com/me/pvp", OLD); check("not even when it's the only one for your version", r.get("version") is None and not r["item"]["gh"], r); clear()
    link(f"https://github.com/me/pvp/releases/download/v1/pvp-1-{GV}-lite.jar"); put(); check("keeps the sort of file you chose", jars() == [f"pvp-2-{GV}-lite.jar"], jars()); clear()
    check("one file for many loaders still counts for 1.8.9", link("github.com/me/many", "1.8.9", "forge").get("file") == "Many-2.1.jar")
    check("a finished release beats a beta", link("github.com/me/beta").get("file") == f"beta-{GV}-1.jar"); clear()
    # other links
    r = link("https://files.example.com/mods/My%20Mod-1.21.1.jar?dl=1"); check("a link straight to a file", r.get("from") == "file" and r["version"] == GV and r["item"]["name"] == "Mymod" and not r["item"].get("follow"), r); r = link(f"https://github.com/me/gadget/releases/download/v1.0/gadget-fabric-{GV}-1.0.jar"); check("a link to one file on GitHub follows its page too", r["item"].get("follow") and r["item"]["repo"] == "me/gadget", r); put(); check("and gets the newest", f"gadget-fabric-{GV}-1.1.jar" in jars(), jars())
    r = link("https://github.com/me/shiny"); check("resource packs on GitHub", r.get("item", {}).get("kind") == "resourcepack" and r["version"] == "any", r); put(); check("go in the right folder", (M.parent / "resourcepacks/Shiny.zip").exists()); clear()
    r = link("https://modrinth.com/mod/sodium"); check("a Modrinth link adds it from Modrinth", r.get("from") == "modrinth" and r["item"]["id"] == "SOD", r); r = link("https://modrinth.com/mod/sodium/version/1"); check("only once", r.get("already"), r); clear()
    r = link("github.com/me/sodium-too"); check("something that's on Modrinth too comes from there", r.get("from") == "modrinth" and r["item"]["id"] == "SOD" and "Modrinth too" in r["why"], r); clear()
    for l, says in [("https://www.curseforge.com/minecraft/mc-mods/jei", "CurseForge"), ("https://example.com/some-mod", "drop it here"), ("github.com/me/tools", "no mod files"), ("github.com/me/nothing", "no mod files"), ("github.com/me/gone", "no public page"), ("https://files.example.com/page.jar", "isn't a mod"), ("https://modrinth.com/modpack/x", "whole modpack"),
                    ("http://127.0.0.1:7761/x.jar", "isn't a link"), ("http://localhost/x.jar", "isn't a link"), ("file:///etc/passwd.jar", "isn't a link"), ("https://printer.local/x.jar", "isn't a link"), ("hello", "isn't a link"), ("github.com/features/actions", "drop it here"), ("", "isn't a link")]:
        r = link(l); check(f"says what to do with {l or 'nothing'}", says in r.get("error", ""), r)
    check("none of those left anything behind", not favs() and not list((D / "files").glob("*")) if (D / "files").exists() else not favs(), list((D / "files").glob("*")) if (D / "files").exists() else favs())
    # your own files
    r = up("two.jar", mod("wanted", "0.1", GV, repo="me/two")); w = r["item"]; check("a file that says where it's from isn't changed by itself", w["repo"] == "me/two" and not w.get("follow"), w); put(); check("you get the file you added", jars() == ["two.jar"], jars())
    r = ask("/api/local/follow", {"id": w["id"], "on": True, "version": GV, "loader": "fabric"}); check("turning updates on finds the right mod among several", r["item"]["gh"][f"{GV}|fabric"]["file"] == f"wanted-{GV}.jar", r); put(); check("and installs it", jars() == [f"wanted-{GV}.jar"], jars())
    r = up("alone.jar", mod("alone", "1", GV)); r = ask("/api/local/follow", {"id": r["item"]["id"], "on": True, "link": "github.com/me/quiet", "version": GV, "loader": "fabric"}); check("somebody else's page is refused", "couldn't find Alone" in r.get("error", "") and not favs()["Alone"].get("follow"), r); clear()
    up("near.jar", mod("near", "1", ">=1.21 <1.22")); r = put(); check("a file made for 1.21.x works on 1.21.1", jars() == ["near.jar"] and row(r, "Near")["status"] == "ready", (jars(), row(r, "Near"))); clear()
    up("far.jar", mod("far", "1", "~1.20.1")); up("near.jar", mod("near", "1", GV)); r = put(); check("one for 1.20.1 doesn't", row(r, "Far")["status"] == "needs_file", row(r, "Far")); clear()
    # from a folder you already play with
    g = H / "mine/1.21.1/mods"; g.mkdir(parents=True); (g / "a.jar").write_bytes(mod("handmade", "1", ">=1.21")); (g / "b.jar").write_bytes(mod("gadget", "1.0", GV, repo="me/gadget")); (g / "s.jar").write_bytes(F.F["SOD/mc1.21.1-0.6.0/sodium-mc1.21.1-0.6.0.jar"])
    r = ask("/api/import", {"folder": str(g)}); k = ask("/api/local/add_paths", {"paths": [x["path"] for x in r["unknown"]], "version": r["folder_version"]}); check("the rest of a folder comes along", sorted(k["added"]) == ["Gadget", "Handmade"] and all(x["version"] == GV for x in k["items"]) and [x["repo"] for x in k["items"]] == [None, "me/gadget"], (r, k)); put(); check("and installs", "a.jar" in jars() and "b.jar" in jars(), jars())
    # backups, and packs to share
    ask("/api/local/follow", {"id": favs()["Gadget"]["id"], "on": True, "version": GV, "loader": "fabric"}); b = ask("/api/backup/save"); data = Path(b["path"]).read_bytes(); clear(); ask("/api/local/upload", raw=data, headers={"X-Filename": "b.zip"}); f = favs(); check("a backup brings them back, updates included", f["Gadget"]["follow"] and f["Gadget"]["repo"] == "me/gadget" and "Handmade" in f, f); put(); check("and they install again", f"gadget-fabric-{GV}-1.1.jar" in jars() and "a.jar" in jars(), jars())
    s = ask("/api/share/code", {"loadout": ask("/api/state")["active_loadout"]}); check("share codes only carry Modrinth mods, and count the rest", s["count"] == 1 and s["own"] == 2, s)
    r = ask("/api/share/mrpack", {"loadout": ask("/api/state")["active_loadout"], "version": GV, "loader": "fabric"}); p = r.get("path"); check("a .mrpack carries the files themselves", p and {f"overrides/mods/gadget-fabric-{GV}-1.1.jar", "overrides/mods/a.jar"} <= set(zipfile.ZipFile(p).namelist()), r)
finally: srv.kill()
print(f"outside Modrinth: {ok} of {ok + bad} good"); sys.exit(bad > 0)
