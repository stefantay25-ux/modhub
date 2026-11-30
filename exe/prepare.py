"""Before building ModHub.exe: make the icon and the release notes from modhub.py."""
import ast
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
out = root / "build"
out.mkdir(exist_ok=True)
src = (root / "modhub.py").read_text("utf-8")

# release notes: this version's entry in APP_CHANGES
version, notes = "", []
for node in ast.parse(src).body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "APP_VERSION" for t in node.targets):
        version = ast.literal_eval(node.value)
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "APP_CHANGES" for t in node.targets):
        entries = ast.literal_eval(node.value)
        notes = next((e["notes"] for e in entries if e["version"] == version), [])
body = "\n".join(f"- {n}" for n in notes) or "- Improvements and fixes."
(out / "notes.md").write_text(
    f"## What's new in ModHub {version}\n\n{body}\n\n"
    "**Windows:** download **ModHub.exe** below and double-click it. If Windows says \"Windows protected your PC\", "
    "click **More info**, then **Run anyway**.\n\n"
    "**Mac:** download **ModHub-mac.zip** (Macs with Apple chips) or **ModHub-mac-intel.zip** (older Intel Macs), "
    "open it, and drag ModHub into Applications. The first time, macOS may say it can't check ModHub: open "
    "**System Settings > Privacy & Security**, scroll down and click **Open Anyway**.\n\n"
    "**Linux:** download **ModHub-linux.tar.gz**, extract it, and run **ModHub** (double-click it, or `./ModHub` in a terminal). "
    "It opens in a Chrome or Chromium window if you have one, otherwise in your browser. Choose **Add shortcut** in ModHub to put it in your app menu.\n\n"
    "You only need to do that once. ModHub keeps itself up to date after that.\n\n"
    "[Code signing policy](https://modhub-mc.github.io/code-signing/) · [Privacy](https://modhub-mc.github.io/privacy/) · "
    "Open source under the [MIT licence](https://github.com/stefantay25-ux/modhub/blob/main/LICENSE).\n",
    "utf-8")

# Windows file details (Properties > Details): name, description, publisher and version.
# A file without them looks more suspicious to some antivirus programs.
nums = [int(x) for x in __import__("re").findall(r"\d+", version)][:4]
nums += [0] * (4 - len(nums))
vt = tuple(nums)
(out / "version.txt").write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={vt}, prodvers={vt}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'ModHub'),
      StringStruct('FileDescription', 'ModHub - installs your Minecraft mods into any version'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'ModHub'),
      StringStruct('LegalCopyright', 'ModHub contributors. Open source: github.com/stefantay25-ux/modhub'),
      StringStruct('OriginalFilename', 'ModHub.exe'),
      StringStruct('ProductName', 'ModHub'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""", "utf-8")

# Windows application manifest: gives the .exe a real app identity and name, instead of the
# generic unnamed PyInstaller binary that heuristic scanners treat as suspicious.
mvers = ".".join(str(n) for n in (vt))
(out / "modhub.manifest").write_text(f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity type="win32" name="ModHub.ModHub" version="{mvers}" processorArchitecture="amd64"/>
  <description>ModHub - installs your Minecraft mods into any Minecraft version</description>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
      </requestedPrivileges>
    </security>
  </trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1">
    <application>
      <supportedOS Id="{{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}}"/>
      <supportedOS Id="{{1f676c76-80e1-4239-95bb-83d0f6d0da78}}"/>
    </application>
  </compatibility>
</assembly>
""", "utf-8")

# icon: ModHub draws its own
sys.path.insert(0, str(root))
import modhub  # noqa: E402
icons = modhub.write_icons()
shutil.copy2(icons / "modhub.ico", out / "modhub.ico")
shutil.copy2(icons / "modhub.icns", out / "modhub.icns")
print(f"ModHub {version}: icon and notes ready")
