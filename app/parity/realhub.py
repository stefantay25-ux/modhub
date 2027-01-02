"""Real mods on the real GitHub: does a pasted link give the right file, for several versions and loaders?"""
import io, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; H = Path(tempfile.mkdtemp()); D = H / ".modhub"; D.mkdir(); (H / ".minecraft").mkdir(); P = 7790
(D / "session-key").write_text("k" * 32); (D / "config.json").write_text(json.dumps({"loadouts": {"a": {"name": "A", "favorites": []}}, "active_loadout": "a", "links": False}))
env = {"MODHUB_TEST_GITHUB": os.environ.get("GH_TOKEN", ""), **{k: v for k, v in os.environ.items() if k not in ("MODHUB_TEST_NET", "GH_TOKEN", "GITHUB_TOKEN")}, "MODHUB_NO_OPEN": "1", "HOME": str(H), "MODHUB_DATA": str(D), "MODHUB_PORT": str(P), "MODHUB_TEST_RUNNING": str(H / "none")}
srv = subprocess.Popen([str(HERE.parent / "target/debug/modhub"), "--no-browser"], env=env, stdout=-3, stderr=-3); time.sleep(4); bad = found = 0
def ask(path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:{P}" + path, json.dumps(body or {}).encode(), {"X-Token": "k" * 32})
    try: v = json.loads(urllib.request.urlopen(r, timeout=200).read())
    except urllib.error.HTTPError as e: v = json.loads(e.read())
    while "job" in v:
        j = ask("/api/job", {"id": v["job"]})
        if j["done"]: return j["result"] if not j["error"] else {"error": j["error"]}
        time.sleep(.2)
    return v
REPOS = ["Moulberry/NotEnoughUpdates", "hannibal002/SkyHanni", "Skytils/SkytilsMod", "Wurst-Imperium/Wurst7", "maruohon/litematica", "xpple/clientcommands", "odtheking/Odin", "TerraformersMC/ModMenu", "cabaretta/baritone", "BiscuitDevelopment/SkyblockAddons", "Dungeons-Guide/Skyblock-Dungeons-Guide", "bowser0000/SkyblockMod", "Sk1erLLC/Patcher", "ViaVersion/ViaFabricPlus", "Gaming32/world-host", "inglettronald/DulkirMod-Fabric", "Noamm9/NoammAddons"]
TRY = [("1.8.9", "forge"), ("1.20.1", "fabric"), ("1.20.1", "forge"), ("1.21.1", "fabric"), ("1.21.1", "neoforge"), ("1.21.11", "fabric"), ("26.1", "fabric"), ("26.2", "fabric")]
try:
    for repo in REPOS:
        try:
            rel = json.loads(subprocess.run(["gh", "api", f"repos/{repo}/releases?per_page=40"], capture_output=True, text=True).stdout); rel = rel if isinstance(rel, list) else []; print(f"\n== {repo}: {len(rel)} releases. Newest:", [(r["tag_name"], r["prerelease"], [a["name"] for a in r["assets"]][:5]) for r in rel[:3]])
        except Exception as e: print("\n==", repo, "can't list", e)
        for r_ in [r for r in rel if any(a["name"].endswith(".jar") for a in r["assets"])][:1]:
            a = next(a for a in r_["assets"] if a["name"].endswith(".jar")); z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(a["browser_download_url"]).read())); print("   inside", a["name"], [n for n in z.namelist() if n in ("fabric.mod.json", "mcmod.info", "META-INF/mods.toml", "META-INF/neoforge.mods.toml", "quilt.mod.json")], z.read("mcmod.info").decode(errors="replace")[:400].replace("\n", " ") if "mcmod.info" in z.namelist() else "")
        for gv, lo in TRY:
            r = ask("/api/local/link", {"link": "https://github.com/" + repo, "version": gv, "loader": lo})
            if r.get("error"): print(f"   {gv} {lo}: {r['error']}"); break
            it = r["item"]; print(f"   {gv:8}{lo:9}", it["name"], "|", r["from"], "|", r.get("file") or ("already" if r.get("already") else "nothing for it"), "|", r.get("why", ""), flush=True)
            if r["from"] == "github" and r.get("file"):
                found += 1; f = next((D / "files" / it["id"]).glob("gh-*/" + "*.jar")); n = zipfile.ZipFile(f).namelist(); want = {"fabric": ["fabric.mod.json"], "forge": ["META-INF/mods.toml", "mcmod.info"], "neoforge": ["META-INF/neoforge.mods.toml", "META-INF/mods.toml"]}[lo]
                if not any(w in n for w in want): bad += 1; print("   WRONG LOADER", f.name)
                if (v := re.findall(r"(?<![\d.])(?:1\.\d+(?:\.\d+)?|2\d\.\d+(?:\.\d+)?)(?![\d.]*\d)", f.name)) and gv not in v: print("   check this one: the name says", v)
            ask("/api/favorites/remove", {"source": it["source"], "id": it["id"]})
            if r["from"] == "modrinth": break
finally: srv.kill()
print(f"\nreal GitHub: {found} found, {bad} wrong"); sys.exit(bad > 0 or not found)
