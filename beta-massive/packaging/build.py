"""Build ModHub for this computer and pack it the way it's published: dist/ModHub.exe, ModHub-mac.zip, ModHub-mac-intel.zip or ModHub-linux.tar.gz."""
import os, platform, plistlib, re, shutil, subprocess, sys, tarfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; os.chdir(ROOT); dist = ROOT / "dist"; shutil.rmtree(dist, ignore_errors=True); dist.mkdir()
v = re.search(r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(), re.M)[1]
subprocess.run(["cargo", "build", "--release", "--locked"], check=True)
exe = ROOT / "target/release" / ("modhub.exe" if os.name == "nt" else "modhub")
if os.name == "nt": app = out = dist / "ModHub.exe"; shutil.copy2(exe, out)
elif sys.platform == "darwin":
    b = dist / "ModHub.app/Contents"; (b / "MacOS").mkdir(parents=True); (b / "Resources").mkdir(); app = b / "MacOS/ModHub"; shutil.copy2(exe, app); shutil.copy2(ROOT / "packaging/modhub.icns", b / "Resources/ModHub.icns")
    (b / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "ModHub", "CFBundleDisplayName": "ModHub", "CFBundleIdentifier": "io.github.modhub-mc", "CFBundleExecutable": "ModHub", "CFBundleIconFile": "ModHub", "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": v, "CFBundleVersion": v, "LSMinimumSystemVersion": "11.0", "NSHighResolutionCapable": True, "LSApplicationCategoryType": "public.app-category.games",
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},  # the window shows a page this app itself serves, on this computer only
        "CFBundleURLTypes": [{"CFBundleURLName": "io.github.modhub-mc.pack", "CFBundleURLSchemes": ["modhub"]}],
        "CFBundleDocumentTypes": [{"CFBundleTypeName": "ModHub modpack", "CFBundleTypeExtensions": ["modhub"], "CFBundleTypeRole": "Viewer"}]}))
    subprocess.run(["codesign", "--force", "--deep", "-s", "-", str(dist / "ModHub.app")], check=True)
    out = dist / ("ModHub-mac.zip" if platform.machine() == "arm64" else "ModHub-mac-intel.zip"); subprocess.run(["ditto", "-c", "-k", "--keepParent", str(dist / "ModHub.app"), str(out)], check=True)
else:
    app = dist / "ModHub"; shutil.copy2(exe, app); app.chmod(0o755); out = dist / "ModHub-linux.tar.gz"
    with tarfile.open(out, "w:gz") as t: t.add(app, "ModHub")
said = subprocess.run([str(app), "--self-test"], capture_output=True, text=True, check=True).stdout.strip(); assert said == f"ModHub {v}", said
print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB, says {said}")
