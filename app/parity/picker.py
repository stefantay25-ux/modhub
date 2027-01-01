"""The launcher picker, clicked through in a real browser. Run clients.py first: it makes the computer with every launcher on it."""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
TMP=Path(tempfile.gettempdir()).resolve(); A=Path(__file__).resolve().parent.parent; T=TMP/"pick"; shutil.rmtree(T,ignore_errors=True); T.mkdir(); SRC=TMP/"clients/home"; bad=[]
def ok(w,g,m=""): print("ok  " if g else "FAIL",w,"" if g else m); (None if g else bad.append(w))
net=subprocess.Popen([sys.executable,A/"parity/fakenet.py","7840"])
fav=json.loads((SRC/".modhub/config.json").read_text())["loadouts"]["a"]["favorites"]
def run(name,setup,last,fn):
    H=T/name/"home"; D=H/".modhub"; D.mkdir(parents=True); setup(H); (D/"session-key").write_text("k"*32)
    (D/"config.json").write_text(json.dumps({"seen_newest":"1.21.1","shortcut_done":True,"links":False,"loadouts":{"a":{"name":"Cozy survival","favorites":fav}},"active_loadout":"a","last":last,"paths":{}}))
    env={k:v for k,v in os.environ.items() if not k.startswith("XDG_")}; env.update(MODHUB_TEST_NET="http://127.0.0.1:7840",HOME=str(H),MODHUB_DATA=str(D),MODHUB_PORT="7842",MODHUB_NO_OPEN="1")
    s=subprocess.Popen([A/"target/debug/modhub","--no-browser"],env=env,stdout=-3,stderr=-3); time.sleep(1.2)
    try:
        g=b.new_page(viewport={"width":1180,"height":900}); g.on("pageerror",lambda e:bad.append(str(e))); g.route("https://**",lambda r:r.abort()); g.goto("http://127.0.0.1:7842/?t="+"k"*32); g.wait_for_timeout(1800); g.evaluate("closeModals();go('install')"); g.wait_for_timeout(1200); fn(g,H); g.close()
    finally: s.kill(); s.wait()
shot=lambda g,n: g.screenshot(path=str(T/f"{n}.png"),full_page=True)
def two(H): (H/".minecraft").mkdir(); (H/".lunarclient/profiles/1.21/mods/fabric-1.21.11").mkdir(parents=True)
def f2(g,H):
    shot(g,"two"); ok("two found, rest folded",g.locator(".lopt:visible").count()==3)
    g.click('[data-l=lunar]'); g.wait_for_timeout(500); ok("lunar: nothing for this version yet",g.input_value("#folder")=="" and g.locator("#folderPicks").is_visible())
    (H/".lunarclient/profiles/1.21/mods/fabric-1.21.1").mkdir(); g.wait_for_timeout(1600); g.evaluate("window.dispatchEvent(new Event('focus'))"); g.wait_for_timeout(700); ok("coming back finds the new folder",g.input_value("#folder").endswith("fabric-1.21.1"),g.input_value("#folder")); shot(g,"lunar")
    (H/".local/share/Polyfrost/OneClient").mkdir(parents=True); g.wait_for_timeout(1600); g.evaluate("window.dispatchEvent(new Event('focus'))"); g.wait_for_timeout(700); ok("a launcher you just installed moves up",g.locator('.lgroup:first-child [data-l=oneclient]').count()==1)
    g.click('#moreLaunchers summary'); g.wait_for_timeout(300); g.click('#moreLaunchers summary'); g.wait_for_timeout(300); g.click('#moreLaunchers summary'); g.wait_for_timeout(300); shot(g,"open"); g.click('[data-l=multimc]'); g.wait_for_timeout(300); ok("stays open after choosing in it",g.evaluate("document.querySelector('#moreLaunchers').open")); g.fill("#whereIs","/somewhere"); shot(g,"multi"); g.click('[data-l=prism]'); g.wait_for_timeout(300); ok("the place you typed doesn't carry over",g.input_value("#whereIs")=="")
    g.click('[data-l=folder]'); g.fill("#folder","/new pack/mods"); g.select_option("#verSel",index=1); g.wait_for_timeout(500); ok("your own folder stays when the version changes",g.input_value("#folder")=="/new pack/mods",g.input_value("#folder"))
    g.click('[data-l=lunar]'); g.wait_for_timeout(500); ok("and isn't used for another launcher","new pack" not in g.input_value("#folder"))
    own=lambda l:(g.evaluate("showAllLaunchers=true;renderLaunchers()"),g.click(f'[data-l={l}]'),g.wait_for_timeout(200),g.inner_text("#launcherOwn"))[-1]
    ok("lunar names the mods you both have","Sodium" in own("lunar") and "already comes with Sodium" in own("lunar"),own("lunar")); shot(g,"own"); ok("labymod warns about OptiFine","Sodium can't run together with OptiFine" in own("labymod"),own("labymod")); ok("oneclient explains its own mods","OneClient features" in own("oneclient"),own("oneclient")); ok("plain launchers say nothing",own("prism")=="" and own("official")=="")
    g.locator('[data-l=folder]').focus(); g.keyboard.press("Enter"); g.wait_for_timeout(200); ok("works with the keyboard",g.evaluate("launcher")=="folder" and g.evaluate("document.activeElement.dataset.l")=="folder")
def many(H): shutil.rmtree(H); shutil.copytree(SRC,H); (H/".modhub/config.json").unlink()
def fm(g,H):
    shot(g,"many"); g.evaluate("window.scrollTo(0,500)"); g.wait_for_timeout(900); g.screenshot(path=str(T/"scrolled.png")); g.evaluate("window.scrollTo(0,0)")
    g.set_viewport_size({"width":560,"height":900}); g.wait_for_timeout(400); shot(g,"narrow"); ok("nothing sticks out",g.evaluate("document.documentElement.scrollWidth<=innerWidth"))
def none(H): pass
def fn(g,H): shot(g,"none"); ok("with none found, all are shown",g.locator(".lopt:visible").count()==18,g.locator(".lopt:visible").count())
try:
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get("CHROME")); L={"version":"1.21.1","loader":"fabric","launcher":"official","folders":{"folder":"/old pack/mods"}}
        run("two",two,L,f2); run("many",many,{**L,"launcher":"oneclient"},fm); run("none",none,{},fn); b.close()
finally: net.kill()
print("picker:","all good" if not bad else bad); sys.exit(bool(bad))
