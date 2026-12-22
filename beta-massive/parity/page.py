"""Open the real page on the Rust server, visit every section, and note anything that breaks."""
import os, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
H = Path(__file__).parent; h = Path("/tmp/parity/rs"); env = {**os.environ, "MODHUB_TEST_NET": "http://127.0.0.1:7700", "HOME": str(h), "MODHUB_DATA": str(h / ".modhub"), "MODHUB_PORT": "7702", "MODHUB_NO_OPEN": "1"}
ps = [subprocess.Popen([sys.executable, H / "fakenet.py", "7700"], env=env), subprocess.Popen([H.parent / "target/debug/modhub", "--no-browser"], env=env, stdout=-3)]
time.sleep(1.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); g = b.new_page(viewport={"width": 1280, "height": 800}); errs, bad = [], []
        g.on("pageerror", lambda e: errs.append(str(e)))
        g.on("response", lambda r: bad.append((r.url.split("7702")[-1][:60], r.status, r.text()[:90] if r.request.method == "POST" else "")) if "7702" in r.url and r.status >= 400 else None)
        g.goto("http://127.0.0.1:7702/?t=" + "k" * 32); g.wait_for_timeout(3500); g.screenshot(path="/tmp/p0.png")
        ids = g.evaluate("[...document.querySelectorAll('nav [data-go], aside [data-go], [data-page], nav button, aside button')].filter(e=>e.offsetParent).map(e=>e.dataset.go||e.dataset.page||e.id||e.textContent.trim())")
        print("nav:", ids)
        g.keyboard.press("Escape"); g.wait_for_timeout(400)
        for i, n in enumerate(["library", "install", "instances", "discover", "settings"]):
            try: g.evaluate("n => go(n)", n)
            except Exception as e: print("go", n, str(e)[:100])
            g.wait_for_timeout(1300); g.screenshot(path=f"/tmp/p{i + 1}.png")
        print("page errors:", errs); print("refused:", sorted(set(bad))); b.close()
finally: [x.kill() for x in ps]
