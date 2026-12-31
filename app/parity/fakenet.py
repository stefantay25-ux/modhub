"""A stand-in for Modrinth, Fabric, Prism and friends, with real little mods to download."""
import hashlib, io, json, os, re, sys, time, urllib.parse, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
DELAY = float(os.environ.get("DELAY", "0"))
GV = "1.21.1"
P, V, F = {}, {}, {}
def jar(meta=None, quilt=None, toml=None, nest=None, extra="", mf=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        def w(n, d): z.writestr(zipfile.ZipInfo(n, (2024, 1, 1, 0, 0, 0)), d)
        if meta: w("fabric.mod.json", json.dumps(meta) if isinstance(meta, dict) else meta)
        if quilt: w("quilt.mod.json", json.dumps(quilt))
        if toml: w("META-INF/mods.toml", toml)
        if mf: w("META-INF/MANIFEST.MF", mf)
        for n, d in (nest or {}).items(): w("META-INF/jars/" + n, d)
        w("x.txt", extra)
    return b.getvalue()
def proj(pid, slug, title, kind="mod", loaders=("fabric",), **k):
    P[pid] = dict(id=pid, slug=slug, title=title, description=f"About {title}", project_type=kind, loaders=list(loaders), game_versions=["1.20.1", GV],
                  icon_url=f"https://cdn.modrinth.com/{slug}.png", downloads=1000 + len(P), followers=5, categories=["utility", "fabric"], body="# Hi é", license={"id": "MIT", "name": ""},
                  gallery=[{"url": "https://cdn.modrinth.com/a.png", "featured": False, "ordering": 1}, {"url": "https://cdn.modrinth.com/b.png", "raw_url": "https://cdn.modrinth.com/raw.png", "featured": True, "title": "B"}],
                  source_url="https://github.com/x", updated="2026-01-01", **k)
def ver(pid, num, date, data, deps=(), gvs=(GV,), loaders=("fabric",), typ="release", fname=None):
    fn = fname or f"{P[pid]['slug']}-{num}." + ("jar" if P[pid]["project_type"] == "mod" else "zip")
    F[f"{pid}/{num}/" + fn.replace("../", "up-")] = data
    vid = f"{pid}v{num}"
    V.setdefault(pid, []).append(dict(id=vid, project_id=pid, version_number=num, version_type=typ, date_published=date, game_versions=list(gvs), loaders=list(loaders),
        changelog=f"What's new in {num}", dependencies=list(deps),
        files=[dict(url=f"https://cdn.modrinth.com/{pid}/{num}/{urllib.parse.quote(fn.replace('../', 'up-'))}", filename=fn, primary=True, size=len(data), hashes=dict(sha1=hashlib.sha1(data).hexdigest(), sha512="s"))]))
def fm(i, v, name=None, **k): return dict(schemaVersion=1, id=i, version=v, name=name or i.title(), **k)
req = lambda p: dict(project_id=p, dependency_type="required")
proj("FAPI", "fabric-api", "Fabric API"); ver("FAPI", "0.100.0+1.21.1", "2024-06-01", jar(fm("fabric-api", "0.100.0+1.21.1", "Fabric API"), nest={"b.jar": jar(fm("fabric-base", "1.0"))}))
proj("SOD", "sodium", "Sodium")
for n, d, t in [("mc1.21.1-0.5.0", "2024-01-01", "release"), ("mc1.21.1-0.6.0", "2024-05-01", "release"), ("mc1.21.1-0.7.0-beta.1", "2024-09-01", "beta")]:
    ver("SOD", n, d, jar(fm("sodium", n.split("-", 1)[1] + "+mc1.21.1", "Sodium", depends={"minecraft": ">=1.21 <1.22"})), typ=t)
proj("IRIS", "iris", "Iris Shaders")   # latest Iris only works with sodium 0.5.x: Sodium has to move back
ver("IRIS", "1.8.0", "2024-06-01", jar(fm("iris", "1.8.0", "Iris", depends={"sodium": "0.5.x"}, breaks={"badmod": "*"})), deps=[req("SOD")])
proj("LITH", "lithium", "Lithium"); ver("LITH", "0.12.0", "2024-05-01", jar('{"id":"lithium","version":"0.12.0","name":"Lith\nium","breaks":{"slowmod":"<2.0"}}'), deps=[{"version_id": "FAPIv0.100.0+1.21.1", "dependency_type": "required"}])
proj("SLOW", "slowmod", "Slow Mod")    # an older build is installed as latest release; a beta fixes the clash
ver("SLOW", "1.5.0", "2024-02-01", jar(fm("slowmod", "1.5.0"))); ver("SLOW", "2.0.0", "2024-07-01", jar(fm("slowmod", "2.0.0")), typ="beta")
proj("NEED", "needy", "Needy"); ver("NEED", "1.0", "2024-02-01", jar(fm("needy", "1.0", depends={"fabric-api": "*", "hidden-lib": ">=1", "gone-lib": "*"})))
proj("HID", "hidden-lib", "Hidden Lib"); ver("HID", "1.2", "2024-02-01", jar(fm("hidden-lib", "1.2")))
proj("OLD", "oldmod", "Old Mod"); ver("OLD", "3.0", "2023-02-01", jar(fm("oldmod", "3.0")), gvs=("1.20.1",))
proj("QM", "quilty", "Quilty", loaders=("quilt",)); ver("QM", "1.0", "2024-02-01", jar(quilt=dict(quilt_loader=dict(id="quilty", version="1.0", metadata=dict(name="Quilty"), depends=["quilt_loader", {"id": "sodium", "versions": ">=0.4"}], breaks=[{"id": "x", "versions": "*"}]))), loaders=("quilt",))
proj("RP", "faithful", "Faithful", kind="resourcepack", loaders=("minecraft",)); ver("RP", "r1", "2023-01-01", b"PK-notreal", gvs=("1.20.1",), loaders=("minecraft",))
proj("SH", "bsl-shaders", "BSL", kind="shader", loaders=("iris",)); ver("SH", "8.2", "2024-01-01", b"shader", loaders=("iris",))
proj("EVIL", "evil", "Evil"); ver("EVIL", "1", "2024-01-01", b"x", fname="../../evil.jar")
proj("MM", "modmenu", "Mod Menu"); ver("MM", "11.0", "2024-01-01", jar(fm("modmenu", "11.0", "Mod Menu")))
EXTRA = {}  # whole answers a test wants for an address: "host/path" -> bytes or JSON
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def out(s, v, code=200):
        d = v if isinstance(v, bytes) else json.dumps(v).encode()
        s.send_response(code); s.send_header("Content-Length", str(len(d))); s.end_headers(); s.wfile.write(d)
    def do_GET(s):
        time.sleep(DELAY)
        u = urllib.parse.urlparse(s.path); host, _, path = u.path[1:].partition("/")
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if u.path[1:] in EXTRA: return s.out(EXTRA[u.path[1:]])
        if host == "cdn.modrinth.com":
            d = F.get(urllib.parse.unquote(path)); return s.out(d) if d else s.out({}, 404)
        if host == "api.modrinth.com":
            r = path[3:]
            if r == "tag/game_version": return s.out([{"version": "24w40a", "version_type": "snapshot"}, {"version": GV, "version_type": "release"}, {"version": "1.20.1", "version_type": "release"}])
            if r == "search":
                f = json.loads(q["facets"]); kind = f[0][0].split(":")[1]
                hits = [p for p in P.values() if p["project_type"] == kind and q.get("query", "").lower() in p["title"].lower()]
                if q.get("index") == "updated": hits = hits[::-1]
                return s.out({"hits": [dict(project_id=p["id"], slug=p["slug"], title=p["title"], description=p["description"], icon_url=p["icon_url"], downloads=p["downloads"], author="me", date_created=time.strftime("%Y-%m-%dT00:00:00Z"), date_modified=time.strftime("%Y-%m-%dT00:00:00Z") if p["id"] != "OLD" else "2020-01-01",
                                            featured_gallery=None, gallery=["https://cdn.modrinth.com/a.png"]) for p in hits[:int(q["limit"])]]})
            if r == "projects":
                ids = json.loads(q["ids"]); return s.out([p for p in P.values() if p["id"] in ids or p["slug"] in ids])
            m = re.fullmatch(r"project/([^/]+)(/version|/members)?", r)
            if m:
                k = urllib.parse.unquote(m[1]); p = P.get(k) or next((x for x in P.values() if x["slug"] == k), None)
                if not p: return s.out({}, 404)
                if not m[2]: return s.out(p)
                if m[2] == "/members": return s.out([{"role": "Dev", "user": {"username": "a"}}, {"role": "Owner", "user": {"username": "boss"}}])
                vs = V.get(p["id"], [])
                if "loaders" in q: vs = [v for v in vs if set(json.loads(q["loaders"])) & set(v["loaders"])]
                if "game_versions" in q: vs = [v for v in vs if set(json.loads(q["game_versions"])) & set(v["game_versions"])]
                return s.out(vs)
            m = re.fullmatch(r"version/(.+)", r)
            if m: return s.out(next(v for vs in V.values() for v in vs if v["id"] == urllib.parse.unquote(m[1])))
        if host == "meta.fabricmc.net":
            if path.endswith("profile/json"): return s.out({"id": f"fabric-loader-0.16-{GV}", "inheritsFrom": GV})
            return s.out([{"loader": {"version": "0.17-beta", "stable": False}}, {"loader": {"version": "0.16", "stable": True}}] if GV in path else [])
        if host == "meta.quiltmc.org": return s.out([{"loader": {"version": "0.27-beta"}}, {"loader": {"version": "0.26"}}])
        if host in ("meta.prismlauncher.org", "meta.multimc.org"): return s.out({"versions": [{"version": "0.17", "requires": []}, {"version": "0.16", "recommended": True}, {"version": "9", "recommended": True, "requires": [{"uid": "net.minecraft", "equals": "1.0"}]}]})
        s.out({}, 404)
    def do_POST(s):
        time.sleep(DELAY)
        b = json.loads(s.rfile.read(int(s.headers["Content-Length"])))
        if "generateContent" in s.path: return s.out(GEMINI(b))
        by = {f["hashes"]["sha1"]: v for vs in V.values() for v in vs for f in v["files"]}
        s.out({h: by[h] for h in b["hashes"] if h in by})
if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
