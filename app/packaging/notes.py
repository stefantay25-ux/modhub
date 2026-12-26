"""The text on the Releases page: what's new, how to install, and the results of the virus scans."""
import datetime, hashlib, json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; v = re.search(r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(), re.M)[1]
scan, out = Path(sys.argv[1]), Path(sys.argv[2])
new = next(c["notes"] for c in json.loads((ROOT / "ui/changes.json").read_text(encoding="utf-8")) if c["version"] == v)
d, c, vt = (json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in sys.argv[3:6])
files = [{"file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "size": f.stat().st_size} for f in sorted(scan.iterdir())]
run = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
info = {"date": datetime.date.today().isoformat(), "run": run, "scanners": [d, c], "files": files, "virustotal": vt}
word = {"clean": "no threats found", "threat": "flagged", "error": "couldn't finish"}
t = [f"## What's new in ModHub {v}", "", *[f"- {x}" for x in new], "",
     "**Already have ModHub?** It updates by itself: open it, and it moves over the next time you start it.", "",
     "**Windows:** download **ModHub.exe** below and double-click it. If Windows says \"Windows protected your PC\", click **More info**, then **Run anyway**.", "",
     "**Mac:** download **ModHub-mac.zip** (Macs with Apple chips) or **ModHub-mac-intel.zip** (older Intel Macs), open it, and drag ModHub into Applications. The first time, macOS may say it can't check ModHub: open **System Settings > Privacy & Security**, scroll down and click **Open Anyway**.", "",
     "**Linux:** download **ModHub-linux.tar.gz**, extract it, and run **ModHub**. It opens in a Chrome or Chromium window if you have one, otherwise in your browser.", "",
     "[Code signing policy](https://modhub-mc.github.io/code-signing/) · [Privacy](https://modhub-mc.github.io/privacy/) · Open source under the [MIT licence](https://github.com/stefantay25-ux/modhub/blob/main/LICENSE).", "",
     "## Safety scan", "", f"Every download was scanned on {info['date']} before it was published.", "",
     f"- **Microsoft Defender** ({d.get('version', '')}): {word.get(d['result'], d['result'])} in ModHub.exe", f"- **ClamAV** ({c.get('version', '')}): {word.get(c['result'], c['result'])} in any file",
     *[f"- **VirusTotal**, {x['file']}: {x['flagged']} of {x['engines']} engines flagged it ([full report]({x['link']}))" for x in vt], "", f"[See the full scan log]({run})", "",
     "SHA-256 checksums, so you can check your download is the real one:", "", "```", *[f"{x['sha256']}  {x['file']}" for x in files], "```", "", "<!-- modhub-scan " + json.dumps(info) + " -->"]
out.write_text("\n".join(t) + "\n", encoding="utf-8"); print(out.read_text(encoding="utf-8"))
