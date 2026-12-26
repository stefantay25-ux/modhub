"""Open the app the way a player does, and check that its own window comes up and draws the page. Prints a small screenshot for the log."""
import base64, io, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
exe = Path(sys.argv[1]).resolve(); D = Path.home() / ".modhub"; r = None; subprocess.Popen([str(exe)], cwd=str(Path.home()))
def call(path): i = json.loads((D / "running.json").read_text()); return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{i['port']}{path}", b"{}", {"X-Token": i["token"]}), timeout=10).read())
for _ in range(60):
    time.sleep(1); t = (D / "modhub.log").read_text(errors="replace") if (D / "modhub.log").exists() else ""
    if "The page opened" in t: break
time.sleep(12); s = call("/api/state"); print((D / "modhub.log").read_text(errors="replace"))
try:
    from PIL import Image, ImageGrab
    im = ImageGrab.grab().convert("RGB"); im.thumbnail((1100, 800)); b = io.BytesIO(); im.save(b, "JPEG", quality=62); print("SHOT:" + base64.b64encode(b.getvalue()).decode())
except Exception as e: print("no screenshot:", e)
print("own window:", s["native"], "| in window:", s["in_window"]); call("/api/quit"); ok = "in ModHub's own window" in (D / "modhub.log").read_text(errors="replace"); time.sleep(3)
subprocess.Popen([str(exe)], cwd=str(Path.home())); time.sleep(20); print("second start:", [l for l in (D / "modhub.log").read_text(errors="replace").splitlines() if "The page opened" in l][-1]); call("/api/quit"); time.sleep(3)
print("window test:", "passed" if ok else "FAILED"); sys.exit(not ok)
