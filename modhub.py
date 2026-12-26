#!/usr/bin/env python3
"""
ModHub - your go-to Minecraft mods, installed into any version and launcher.

Double-click modhub.py (or run: python modhub.py). It opens in its own app window
using Edge or Chrome's app mode. If neither is installed, it opens in a browser tab.
Close the window to quit. In the app you can add a desktop / Start menu shortcut.

The first time, build your mod library by searching Modrinth + CurseForge, or by
importing an existing mods folder. After that, pick a Minecraft version and a
launcher and click Install.

Mods, resource packs and shaders come from Modrinth, or from files you add yourself (for example
ones you downloaded from CurseForge: drag them into ModHub).

Launchers:
  Minecraft Launcher  creates a new profile with its own mods folder
                      (Fabric/Quilt fully automatic, Forge/NeoForge need the loader installed once)
  Prism Launcher      creates a ready-to-play instance
  Modrinth App        builds a .mrpack modpack and opens it in the app to import
  CurseForge App      builds a profile .zip to import (Create Custom Profile -> Import)
  Lunar Client        copies Fabric mods into the Lunar mods folder you choose
  Any folder          copies mods into any mods folder (works with every launcher)

Mods that aren't out for your version can optionally be ported by ModHub (or with Claude Code).

Options: --tab (open in a normal browser tab), --console (Windows: keep the console window)

Only needs Python 3.8+. No extra packages. Your library + settings live in ~/.modhub/
"""

import ast
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_VERSION = "4.9.13"
FROZEN = bool(getattr(sys, "frozen", False))  # running inside ModHub.exe
# What's new in each version of ModHub, newest first. Shown after an update, before one, and in Settings.
APP_CHANGES = [
    {"version": "4.9.13", "notes": [
        "ModHub 5.0 is a new app, rebuilt from the ground up. This version fetches it, checks it, and switches over. Your modpacks and settings come along.",
    ]},
    {"version": "4.9.8", "notes": [
        "ModHub opens much faster on Windows: its window appears in about a second and a half, down from around six.",
        "Confirm boxes in ModHub's own style, and new loadouts open the full editor, picture included.",
    ]},
    {"version": "4.9.1", "notes": [
        "A tidier Settings page: smaller theme tiles (point at one to see what it's like), cards that line up, and a calmer Remove ModHub.",
        "Porting is set up on the Ports page.",
    ]},
    {"version": "4.9", "notes": [
        "Port with Claude is now called Port with ModHub, with a tidier Ports page.",
        "There's a step-by-step guide to installing Claude Code, Git and Java on Windows, Mac and Linux, with commands you can copy.",
    ]},
    {"version": "4.8.3", "notes": [
        "Dropdown lists open in ModHub's own style, with a tick on your current choice. Long lists get a search box, and the arrow keys work.",
        "\"Bring my settings along from\" groups your instances by launcher, so it's easier to find the right one.",
    ]},
    {"version": "4.8.2", "notes": [
        "A tidier colour picker for pack pictures, in ModHub's own style: drag to pick a shade, slide for the colour, or type a colour code.",
    ]},
    {"version": "4.8.1", "notes": [
        "More ways to style your pack pictures: six patterns, any colour you like, and an emblem such as a sword, a heart or your pack's first letter.",
        "ModHub starts faster: it reuses its compiled code instead of reading itself again, and on Windows the window no longer unpacks a second copy of ModHub.",
        "The sounds on the right side of the window are a little easier to hear.",
    ]},
    {"version": "4.8", "notes": [
        "Switching packs in the sidebar is smooth now: the highlight glides to the pack you pick, and quick clicks are never missed.",
        "Give each pack its own picture. Edit a loadout to pick a colour, shuffle the pattern, or use a picture of your own.",
        "Soft sound effects as you move around ModHub. Turn them up, down or off in Settings, under Appearance.",
    ]},
    {"version": "4.7.1", "notes": [
        "Installs are named after your loadout, so you don't have to type the name twice. You can still type your own under More options.",
    ]},
    {"version": "4.7", "notes": [
        "Your packs are in the sidebar now. Each loadout gets its own little block picture, and one click switches to it.",
        "ModHub opens faster: it remembers the list of Minecraft versions instead of waiting for Modrinth every time.",
        "Fixed a window that said \"Open ModHub from its shortcut\" after a restart or an update. Old windows now just work.",
        "The Library shows one setup suggestion at a time instead of a stack of them.",
    ]},
    {"version": "4.6.2", "notes": [
        "Double-clicking the ModHub icon no longer opens two windows.",
    ]},
    {"version": "4.6.1", "notes": [
        "Fixed a stripe across cards in the Nether and Redstone themes. Cards there also slide in smoothly again.",
    ]},
    {"version": "4.6", "notes": [
        "A fresh look: rounder corners, softer shadows and neater spacing everywhere.",
        "New animations: pages slide in piece by piece, cards follow your cursor with a soft glow, sidebar icons bounce when you pick them, and pop-ups spring into place.",
        "Prefer things calmer? Settings, More options, Animations still lets you tone it down or turn it off.",
    ]},
    {"version": "4.5.1", "notes": [
        "Rename your instances. On the Instances page, click the pencil next to a name, type a new one and press Enter. The Minecraft Launcher and Prism show the new name too, and updates keep it.",
    ]},
    {"version": "4.5", "notes": [
        "Sync your keybinds and mod settings. On the Instances page, choose Sync settings, pick the instance that's set up the way you like, and copy its keys and mod settings to your other instances in one click.",
        "Turn on Keep them in sync and, whenever you change a key or a mod setting in one instance, ModHub copies it to the others after you quit the game.",
        "Only keybinds and mod settings are copied. Your video settings, worlds and everything else stay as they are, and ModHub keeps a copy of each original settings file.",
    ]},
    {"version": "4.4", "notes": [
        "ModHub no longer counts its users. It doesn't send anything about you or your computer anywhere.",
        "ModHub now asks before setting itself up to open shared pack links and .modhub files. You can change your answer in Settings, App.",
        "You can remove ModHub completely with one button, at the bottom of Settings. It removes its shortcuts, link setup, data folder and every ModHub file you downloaded, and leaves your Minecraft instances and mods alone.",
        "ModHub is now open source under the MIT licence.",
    ]},
    {"version": "4.3", "notes": [
        "When an update check fails, ModHub now says why, instead of always blaming your internet.",
        "Tidier suggestion cards in Discover.",
        "Fixed Show folder on the Instances page not working after ModHub restarts.",
        "Hovering a mod in your Library shows a card with its icon and description, plus Open on Modrinth and Copy link. The Library's mod tiles have a fresher look too.",
        "Small pixel-art mod icons now stay sharp instead of looking blurry, and no longer flicker after you hover them.",
        "Mod pages show descriptions properly: pictures and GIFs, italics, lists and links, without stray badge links.",
    ]},
    {"version": "4.2.1", "notes": [
        "Share modpacks with a link. Your friends click it to see what's in the pack and open it straight in ModHub, with nothing to paste.",
        "Double-click a .modhub file to open it in ModHub.",
        "Copied a pack link from a chat? Switch to ModHub and it offers to open it. You can turn this off in the Share window.",
    ]},
    {"version": "4.2", "notes": [
        "Smarter fixes for mods that don't work together. When two mods' versions clash, ModHub now looks at both of them: it updates either one if a newer version fixes it, and otherwise moves one back to the newest version that works.",
        "Each fix is tested before it's kept. If a version would cause a different problem, ModHub undoes it and tries the next one.",
        "Mods that ModHub moves back stay on that version until the other mod gets an update, so the next round of updates doesn't bring the clash back.",
        "If a mod crashes the game shortly after an update, ModHub puts back the version that worked and updates it again once a fix is released.",
        "ModHub now reads more of Fabric's \"Incompatible mods found!\" messages, and only turns a mod off when changing versions can't fix the problem.",
    ]},
    {"version": "4.1", "notes": [
        "Watch for mods that aren't out yet. When a mod isn't available for your Minecraft version, open its page and choose Tell me when it's out. ModHub checks every hour and lets you know as soon as it's released.",
        "Optionally, ModHub can add a watched mod to your library and your instances automatically the moment it's released.",
        "A new Watching card on the Home page lists every mod you're waiting for, including the ones in your library. You can check them or stop watching them from there.",
    ]},
    {"version": "4.0.2", "notes": [
        "ModHub is now available for Linux. Download it from the website, extract the archive and run ModHub.",
    ]},
    {"version": "4.0", "notes": [
        "Introducing the Home page: mod updates, your instances, recent fixes and suggested mods, all on one screen. Home is now the first page ModHub opens to.",
        "Mod updates in one place. ModHub checks every instance for newer versions of your mods, shows the changelog for each one, and updates them all with a single click.",
        "Modpack sharing. Share any loadout as a short code or a .modhub file, and anyone can add it to ModHub in one step.",
        "Modrinth modpack support. Export a loadout as a .mrpack for Prism, the Modrinth App and other launchers, or open any .mrpack to add it to ModHub.",
    ]},
    {"version": "3.8.1", "notes": [
        "Fluid animations are now the default, with smoother page transitions, collapsing page titles, cards that ease into view and refined pop-up windows.",
        "If you chose Fewer or Off, your setting is kept. The previous animations remain available as Classic under More options.",
    ]},
    {"version": "3.8", "notes": [
        "A refreshed interface with more spacing, shorter page introductions, softer cards and a cleaner sidebar.",
        "What's new has moved to the sidebar, below How to use.",
        "New Fluid animations, available as a preview under Settings, More options, Animations.",
        "Fixed an issue where the ModHub logo kept spinning after it was clicked.",
    ]},
    {"version": "3.7.3", "notes": [
        "Added a new hidden theme with its own pixel font.",
    ]},
    {"version": "3.7.2", "notes": [
        "ModHub now checks for updates every 30 minutes, and again when you return to it, so new versions arrive sooner.",
        "You're notified as soon as a new version is ready to install.",
        "Added more hidden themes. Settings now shows how many you've found.",
    ]},
    {"version": "3.7.1", "notes": [
        "Seven new themes: Sunset, Aurora, Nether, The End, Deep sea, Cherry and Mint.",
        "Aurora, Nether, The End and Deep sea have animated backgrounds. Set Animations to Off in More options to keep them still.",
        "Added a few hidden themes to discover.",
    ]},
    {"version": "3.7", "notes": [
        "ModHub now checks an instance whenever its mods change, including mods added by hand, and fixes problems before you launch the game.",
        "Duplicate copies of the same mod are detected, and the extra copy is turned off.",
        "Mods built for a different loader, such as a NeoForge mod in a Fabric instance, are replaced with the correct version or turned off if none exists.",
    ]},
    {"version": "3.6", "notes": [
        "ModHub now resolves \"Incompatible mods found!\" errors automatically. When Fabric, Quilt, NeoForge or Forge stops the game, ModHub adds missing mods, swaps in compatible versions and turns off conflicting ones.",
        "Progress appears at the top of ModHub, followed by a summary of every change. Then launch Minecraft again.",
        "Failed or corrupted downloads are now retried automatically.",
    ]},
    {"version": "3.5", "notes": [
        "On Windows, the Python version of ModHub now upgrades itself to the ModHub app, so it always opens in its own window.",
        "Desktop and Start menu shortcuts, and modhub.py itself, now open the app.",
    ]},
    {"version": "3.4", "notes": [
        "Added How to use: a short four-step guide at the bottom of the sidebar, with shortcuts to each page.",
    ]},
    {"version": "3.3", "notes": [
        "ModHub is now available for Mac, for both Apple silicon and Intel Macs.",
        "More options under Appearance is reorganised into two panels, Colours and Layout.",
    ]},
    {"version": "3.2", "notes": [
        "Appearance is simpler: choose from nine ready-made themes, or pick any colour with Your colour. Detailed options remain under More options.",
        "Discover now shows a sharp mod icon when a mod has no screenshots, instead of a blurred image.",
        "ModHub is now available as a standalone Windows app (ModHub.exe), with no Python required. It updates itself automatically.",
    ]},
    {"version": "3.1", "notes": [
        "Gradient backgrounds that fade your colour into black in dark mode or white in light mode, with Gradient, Vivid, Glow and Plain styles, direction and strength controls.",
        "Custom colours: choose any colour under Colour.",
        "More customisation: corner style, a translucent sidebar, four interface sizes and animation levels.",
        "Updates are now delivered directly from GitHub, with no setup required.",
        "Settings and the Install page are now organised into clear sections.",
        "Higher-resolution images: mod pages open with the featured image and full-size screenshots, and Discover shows a screenshot for each mod.",
    ]},
    {"version": "3.0", "notes": [
        "Introducing Discover: popular and recently updated mods for your Minecraft version, plus recommendations based on your library.",
        "Mod pages: view screenshots, descriptions, requirements and version availability for any mod.",
        "Light mode, dark mode or match your system, plus six colour themes, under Settings, Appearance.",
        "A cleaner layout with fewer buttons in Library, a tidier sidebar and Settings grouped into sections.",
        "Fixed the logo darkening on hover.",
    ]},
    {"version": "2.6", "notes": [
        "Added a What's new button showing recent updates or the full history.",
        "A red dot indicates an update you haven't read about yet.",
    ]},
    {"version": "2.5", "notes": [
        "After an update, ModHub shows what changed. You can also preview what's coming before you update.",
        "The full update history is available under Settings, Updates.",
    ]},
    {"version": "2.4", "notes": [
        "Quick search: press Ctrl+K, or click Search in the sidebar, to jump to any page, mod, loadout or action.",
        "Installs show a progress ring, with each mod listed as it completes.",
        "Refined switches, dropdowns and button feedback.",
        "The page title becomes a compact bar as you scroll.",
        "Tooltips on mod slots, illustrated empty states and an animated logo on start-up.",
    ]},
    {"version": "2.3", "notes": [
        "What changed: after updating an instance, view each mod's changelog.",
        "Library backups: save your entire library to one file and restore it on another computer.",
    ]},
    {"version": "2.2", "notes": [
        "Crash helper: when Minecraft crashes, ModHub identifies the responsible mod and offers a fix.",
        "Performance boost: add a trusted set of mods for higher FPS in one click.",
        "Bring your settings, keybinds and server list into a new instance.",
    ]},
    {"version": "2.1", "notes": [
        "ModHub now checks that your mods are compatible and fixes what it can, such as mismatched Sodium and Iris versions.",
        "Anything that can't be fixed automatically is listed, with an option to turn that mod off.",
    ]},
    {"version": "2.0", "notes": [
        "Loadouts: keep separate sets of mods, such as PvP or Building.",
        "Update my instances: bring everything you've installed up to date in one click.",
        "Notifications when a mod that wasn't ready for your version is released.",
    ]},
    {"version": "1.x", "notes": [
        "Resource packs and shaders, CurseForge file import, automatic detection of new Minecraft versions, a dedicated app window, automatic updates from GitHub, and Port with Claude.",
    ]},
]
USER_AGENT = f"modhub/{APP_VERSION} (personal mod manager script)"
MODRINTH = "https://api.modrinth.com/v2"
LOADERS = ("fabric", "quilt", "forge", "neoforge")
LOADER_NAMES_PY = {"fabric": "Fabric", "quilt": "Quilt", "forge": "Forge", "neoforge": "NeoForge"}
DATA_DIR = Path.home() / ".modhub"
CONFIG_PATH = DATA_DIR / "config.json"
EXPORT_DIR = DATA_DIR / "exports"
PORTS_DIR = DATA_DIR / "ports"
LOCAL_DIR = DATA_DIR / "files"
UPDATES_DIR = DATA_DIR / "updates"
PORT_TASK_FILE = "MODHUB_PORT_TASK.md"
PORT_OUTPUT = "modhub-output"
CLAUDE_PROMPT = "Read MODHUB_PORT_TASK.md in this folder and do the port it describes."
MANIFEST_NAME = ".modhub.json"
VERSIONS_NAME = ".modhub-versions.json"

try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass


class UserError(Exception):
    """An error with a message meant for the user."""


# =========================================================================== #
# HTTP
# =========================================================================== #
def http_json(method, url, body=None, headers=None, retries=4):
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (401, 403) and "curseforge" in url:
                raise UserError("CurseForge rejected the API key. Check it in Settings.")
            if e.code == 429 or e.code >= 500:
                reset = e.headers.get("X-Ratelimit-Reset")
                time.sleep(min(max(int(reset) if reset and reset.isdigit() else 2 ** attempt, 1), 60))
                last = e
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(2 ** attempt)
    raise UserError(f"Couldn't reach {urllib.parse.urlparse(url).netloc} - check your internet. ({last})")


def zread(z, name, limit=32_000_000):
    """Read a file inside a .jar/.zip, refusing absurd sizes (a crafted file could otherwise exhaust memory)."""
    info = z.getinfo(name) if isinstance(name, str) else name
    if info.file_size > limit:
        raise ValueError(f"{info.filename} is too big to read")
    return z.read(info)


def safe_filename(name):
    """A file name from the internet, safe to write into a mods folder: no folders, no tricks."""
    base = str(name or "").replace("\\", "/").split("/")[-1].strip()
    if not base or base in (".", "..") or base.startswith(".") or any(ord(c) < 32 for c in base) \
            or re.search(r'[<>:"|?*]', base) or len(base) > 200:
        raise UserError(f"Skipped a file with an unsafe name: {str(name)[:80]!r}")
    return base


def download(url, dest: Path, expected_sha1=None, attempts=3):
    """Download with a few automatic retries: a dropped connection or a damaged file is tried again."""
    for n in range(attempts):
        try:
            return _download_once(url, dest, expected_sha1)
        except UserError:
            raise
        except Exception:
            if n == attempts - 1:
                raise
            time.sleep(1.5 * (n + 1))


def _download_once(url, dest: Path, expected_sha1=None):
    if not str(url).startswith("https://"):
        raise UserError("Refused to download over an insecure connection.")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    fd, tmp = tempfile.mkstemp(dir=dest.parent, suffix=".part")
    h = hashlib.sha1()
    try:
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(req, timeout=120) as r:
            for chunk in iter(lambda: r.read(1 << 16), b""):
                h.update(chunk)
                out.write(chunk)
        if expected_sha1 and h.hexdigest().lower() != expected_sha1.lower():
            raise RuntimeError("file failed its hash check")
        os.replace(tmp, dest)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def chunks(seq, n):
    seq = list(seq)
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def q(params):
    return urllib.parse.urlencode(params)


# =========================================================================== #
# Local file helpers
# =========================================================================== #
def sha1_of(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_mod_ids(jar):
    """The in-game mod id(s) a jar declares, used to catch the same mod coming from two sites."""
    ids = set()
    try:
        with zipfile.ZipFile(jar) as z:
            names = set(z.namelist())
            if "fabric.mod.json" in names:
                try:
                    ids.add(json.loads(zread(z, "fabric.mod.json").decode("utf-8", "replace"), strict=False)["id"])
                except Exception:
                    pass
            if "quilt.mod.json" in names:
                try:
                    ids.add(json.loads(zread(z, "quilt.mod.json").decode("utf-8", "replace"))["quilt_loader"]["id"])
                except Exception:
                    pass
            for toml in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml"):
                if toml in names:
                    text = zread(z, toml).decode("utf-8", "replace")
                    ids.update(re.findall(r'^\s*modId\s*=\s*"([^"]+)"', text, re.M))
                    break
    except Exception:
        pass
    return ids


def safe_name(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip().rstrip(".") or "ModHub"


def open_path(path):
    path = str(path)
    if platform.system() == "Windows":
        os.startfile(path)  # noqa
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


# =========================================================================== #
# Config
# =========================================================================== #
def default_paths():
    home = Path.home()
    system = platform.system()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        return {"official": appdata / ".minecraft", "prism": appdata / "PrismLauncher",
                "modrinth_app": appdata / "ModrinthApp", "curseforge_app": home / "curseforge" / "minecraft"}
    if system == "Darwin":
        base = home / "Library" / "Application Support"
        return {"official": base / "minecraft", "prism": base / "PrismLauncher",
                "modrinth_app": base / "ModrinthApp", "curseforge_app": home / "Documents" / "curseforge" / "minecraft"}
    prism = home / ".local/share/PrismLauncher"
    flatpak = home / ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher"
    return {"official": home / ".minecraft", "prism": prism if prism.exists() or not flatpak.exists() else flatpak,
            "modrinth_app": home / ".local/share/ModrinthApp", "curseforge_app": home / "curseforge" / "minecraft"}


def load_config():
    cfg = {}
    try:
        cfg = json.loads(CONFIG_PATH.read_text("utf-8"))
    except Exception:
        pass
    # loadouts: several named libraries. CFG["favorites"] is always the active loadout's list.
    if not isinstance(cfg.get("loadouts"), dict) or not cfg["loadouts"]:
        cfg["loadouts"] = {"main": {"name": "My mods", "favorites": cfg.get("favorites") or []}}
        cfg["active_loadout"] = "main"
    if cfg.get("active_loadout") not in cfg["loadouts"]:
        cfg["active_loadout"] = next(iter(cfg["loadouts"]))
    for lo in cfg["loadouts"].values():
        lo.setdefault("favorites", [])
    cfg["favorites"] = cfg["loadouts"][cfg["active_loadout"]]["favorites"]
    all_favs = [f for lo in cfg["loadouts"].values() for f in lo["favorites"]]
    had_cf = "cf_key" in cfg or any(f.get("source") == "curseforge" for f in all_favs)
    cfg.pop("cf_key", None)
    for f in all_favs:
        f.setdefault("kind", "mod")
        if f.get("source") == "curseforge":  # CurseForge search was removed: keep the mod, ask for its file
            f.update(source="local", id=f"cf{f['id']}", files=[], from_curseforge=True)
    cfg.setdefault("loader", "fabric")
    cfg.setdefault("paths", {})
    cfg.setdefault("last", {})
    cfg.setdefault("ports", {})
    cfg.setdefault("installs", [])
    cfg.setdefault("watch", {})
    cfg.setdefault("caught_up", [])
    cfg.setdefault("crashes", [])
    migrated = False
    if not cfg.get("fluid_default"):  # 3.8.1: Fluid animations became the default, so move everyone still on the old default
        cfg["fluid_default"] = True
        if isinstance(cfg.get("theme"), dict) and cfg["theme"].get("motion", "full") == "full":
            cfg["theme"]["motion"] = "fluid"
        migrated = CONFIG_PATH.exists()
    if had_cf or migrated:
        try:
            save_config(cfg)  # wipe the old CurseForge key from disk
        except OSError:
            pass
    return cfg


def save_config(cfg):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps({k: v for k, v in cfg.items() if k != "favorites"}, indent=2), "utf-8")
    private(tmp)
    os.replace(tmp, CONFIG_PATH)


def private(path):
    """Only you can read it (on Mac and Linux; Windows keeps your user folder private already)."""
    try:
        if os.name != "nt":
            os.chmod(path, 0o600)
    except OSError:
        pass


def launcher_path(cfg, key):
    custom = (cfg.get("paths") or {}).get(key)
    return Path(os.path.expandvars(os.path.expanduser(custom))) if custom else default_paths()[key]


CFG_LOCK = threading.Lock()
CFG = load_config()


# =========================================================================== #
# Modrinth
# =========================================================================== #
def search_loaders(loader):
    return ["quilt", "fabric"] if loader == "quilt" else [loader]


def mr_search(query, loader=None, limit=20, kind="mod", version=None, index=None):
    facets = [[f"project_type:{kind}"]]
    if loader and kind == "mod":
        facets.append([f"categories:{l}" for l in search_loaders(loader)])
    if version:
        facets.append([f"versions:{version}"])
    params = {"limit": limit, "facets": json.dumps(facets)}
    if query:
        params["query"] = query
    if index in ("relevance", "downloads", "follows", "newest", "updated"):
        params["index"] = index
    r = http_json("GET", f"{MODRINTH}/search?" + q(params)) or {}
    return [{"source": "modrinth", "id": h["project_id"], "slug": h.get("slug"), "name": h.get("title"),
             "desc": h.get("description", ""), "icon": h.get("icon_url") or "", "downloads": h.get("downloads", 0),
             "author": h.get("author", ""), "kind": kind,
             "shot": _https(h.get("featured_gallery") or next(iter(h.get("gallery") or []), "")),
             "url": f"https://modrinth.com/{kind}/{h.get('slug') or h['project_id']}"}
            for h in r.get("hits") or []]


# ---- Discover: what's out for your version, and what goes with your library ----
GOES_WITH = {  # slug in your library -> (slug to suggest, why)
    "sodium": [("lithium", "faster game logic"), ("ferrite-core", "uses less memory"),
               ("entityculling", "skips drawing what you can't see"), ("immediatelyfast", "faster text and HUD")],
    "embeddium": [("ferrite-core", "uses less memory"), ("modernfix", "faster loading")],
    "iris": [("complementary-reimagined", "a favourite shader for Iris"), ("bsl-shaders", "a classic shader for Iris")],
    "fabric-api": [("modmenu", "see and set up your mods in game")],
    "create": [("jei", "look up Create's recipes")],
    "xaeros-minimap": [("xaeros-world-map", "a full map to go with it")],
    "journeymap": [("waystones", "travel between the places you mark")],
}
DISCOVER_CACHE = {}


def discover_feed(kind, version, loader):
    key = (kind, version, loader)
    hit_ = DISCOVER_CACHE.get(key)
    if hit_ and time.time() - hit_[0] < 600:
        feed = hit_[1]
    else:
        feed = {"popular": mr_search("", loader, 18, kind, version, "follows"),
                "updated": mr_search("", loader, 12, kind, version, "updated")}
        DISCOVER_CACHE[key] = (time.time(), feed)
    with CFG_LOCK:
        mine = {(f.get("slug") or "").lower(): f.get("name") for f in CFG.get("favorites", []) if f.get("source") == "modrinth"}
    wanted = {}
    for slug, name in mine.items():
        for sug, why in GOES_WITH.get(slug, []):
            if sug not in mine and sug not in wanted:
                wanted[sug] = f"Goes with {name}: {why}"
    picks = []
    if wanted:
        try:
            got = http_json("GET", f"{MODRINTH}/projects?" + q({"ids": json.dumps(list(wanted))})) or []
        except Exception:
            got = []
        lds = set(watch_loaders(kind, loader))
        for pr in got:
            ptype = pr.get("project_type") if pr.get("project_type") in ("resourcepack", "shader") else "mod"
            if ptype != kind:
                continue
            if version and pr.get("game_versions") and version not in pr["game_versions"]:
                continue
            if pr.get("loaders") and not lds & set(pr["loaders"]):
                continue
            item = mr_fav(pr)
            item.update(why=wanted.get((pr.get("slug") or "").lower(), ""), downloads=pr.get("downloads", 0))
            picks.append(item)
    return {"picks": picks, **feed}


def _release_like(v):
    return bool(re.fullmatch(r"\d+(\.\d+)+", v or ""))


def project_page(pid, version, loader):
    """Everything the mod page shows: details, pictures, and whether it's out for your version."""
    p = http_json("GET", f"{MODRINTH}/project/{urllib.parse.quote(pid)}")
    if not p:
        raise UserError("Modrinth doesn't have that project any more.")
    kind = p.get("project_type") if p.get("project_type") in ("resourcepack", "shader") else "mod"
    out = mr_fav(p)
    out.update(body=(p.get("body") or "")[:20000], downloads=p.get("downloads", 0), followers=p.get("followers", 0),
               categories=[c for c in p.get("categories") or [] if c not in LOADERS][:8], loaders=p.get("loaders") or [],
               gallery=[{"url": _https(g.get("url")), "full": _https(g.get("raw_url")) or _https(g.get("url")),
                         "title": g.get("title") or "", "featured": bool(g.get("featured"))}
                        for g in sorted(p.get("gallery") or [], key=lambda g: (not g.get("featured"), g.get("ordering", 0)))
                        if isinstance(g, dict) and _https(g.get("url"))][:10],
               license=(p.get("license") or {}).get("name") or (p.get("license") or {}).get("id") or "",
               updated=p.get("updated") or "", links={k: p.get(k) for k in ("source_url", "issues_url", "wiki_url", "discord_url")
                                                       if str(p.get(k) or "").startswith("https://")})
    rel = [v for v in p.get("game_versions") or [] if _release_like(v)]
    out["newest_mc"] = max(rel, key=version_tuple) if rel else ""
    out["ready"] = None
    out["needs"] = []
    if version:
        try:
            v = mr_latest_for(p["id"], watch_loaders(kind, loader), version)
        except Exception:
            v = None
        if v:
            out["ready"] = {"version": v.get("version_number") or "", "type": v.get("version_type") or "release"}
            need = [d["project_id"] for d in v.get("dependencies") or [] if d.get("dependency_type") == "required" and d.get("project_id")]
            if need:
                projs = mr_projects(need)
                out["needs"] = [mr_fav(projs[i]) for i in need if i in projs]
    try:
        team = http_json("GET", f"{MODRINTH}/project/{p['id']}/members") or []
        owner = next((m for m in team if m.get("role") == "Owner"), team[0] if team else None)
        out["author"] = ((owner or {}).get("user") or {}).get("username", "")
    except Exception:
        out["author"] = ""
    return out


def _https(u):
    return u if isinstance(u, str) and u.startswith("https://") else ""


def mr_projects(ids):
    out = {}
    for c in chunks(ids, 100):
        for p in http_json("GET", f"{MODRINTH}/projects?" + q({"ids": json.dumps(c)})) or []:
            out[p["id"]] = p
    return out


def mr_fav(p):
    return {"source": "modrinth", "id": p["id"], "slug": p.get("slug"), "name": p.get("title"),
            "icon": p.get("icon_url") or "", "desc": p.get("description", ""),
            "kind": p.get("project_type") if p.get("project_type") in ("resourcepack", "shader") else "mod",
            "url": f"https://modrinth.com/{p.get('project_type', 'mod')}/{p.get('slug') or p['id']}"}


PARTNER_CACHE = {}


def _partner_moved(pid, loaders, gv, since):
    """Has this mod put out a version newer than `since` for this Minecraft? (Then a hold on its partner can lift.)"""
    k = (pid, tuple(loaders), gv)
    hit = PARTNER_CACHE.get(k)
    if not hit or time.time() - hit[0] > 600:
        try:
            vs = http_json("GET", f"{MODRINTH}/project/{pid}/version?" +
                           q({"loaders": json.dumps(list(loaders)), "game_versions": json.dumps([gv])})) or []
            newest = max((v.get("date_published", "") for v in vs), default="")
        except Exception:
            newest = ""
        hit = PARTNER_CACHE[k] = (time.time(), newest)
    return bool(hit[1]) and hit[1] > (since or "")


def _apply_pin(versions, pin, loaders, gv):
    """A pin is either a date (stay on this fix or newer) or a hold (stay on this version or older,
    until the mod it clashed with releases something new)."""
    if isinstance(pin, str) and pin:
        return [v for v in versions if v.get("date_published", "") >= pin] or versions
    if isinstance(pin, dict) and pin.get("until"):
        if pin.get("partner") and _partner_moved(pin["partner"], loaders, gv, pin.get("partner_date", "")):
            return versions
        return [v for v in versions if v.get("date_published", "") <= pin["until"]] or versions
    return versions


def mr_latest_for(project_id, loaders, gv, since=None):
    """Newest stable build for this version. `since` (a pin) keeps a version ModHub chose to fix a clash."""
    versions = http_json("GET", f"{MODRINTH}/project/{project_id}/version?" +
                         q({"loaders": json.dumps(loaders), "game_versions": json.dumps([gv])})) or []
    versions = _apply_pin(versions, since, loaders, gv)
    if not versions:
        return None
    versions.sort(key=lambda v: v.get("date_published", ""), reverse=True)
    releases = [v for v in versions if v.get("version_type") == "release"]
    return (releases or versions)[0]


def mr_latest_any(project_id):
    versions = http_json("GET", f"{MODRINTH}/project/{project_id}/version") or []
    versions.sort(key=lambda v: v.get("date_published", ""), reverse=True)
    return versions[0] if versions else None


def mr_primary_file(version):
    files = version.get("files") or []
    f = next((f for f in files if f.get("primary")), files[0]) if files else None
    if not f:
        return None
    try:  # a file name with folders or tricks in it is never written anywhere
        return {**f, "filename": safe_filename(f.get("filename"))}
    except UserError:
        return None


def mr_game_versions():
    tags = http_json("GET", f"{MODRINTH}/tag/game_version") or []
    return [{"v": t["version"], "type": t.get("version_type", "release")} for t in tags]


# =========================================================================== #
# Loader versions
# =========================================================================== #
def loader_version(loader, gv):
    if loader == "fabric":
        lst = http_json("GET", f"https://meta.fabricmc.net/v2/versions/loader/{urllib.parse.quote(gv)}") or []
        if not lst:
            raise UserError(f"Fabric doesn't support Minecraft {gv} yet.")
        stable = [x for x in lst if (x.get("loader") or {}).get("stable")]
        return (stable or lst)[0]["loader"]["version"]
    if loader == "quilt":
        lst = http_json("GET", f"https://meta.quiltmc.org/v3/versions/loader/{urllib.parse.quote(gv)}") or []
        if not lst:
            raise UserError(f"Quilt doesn't support Minecraft {gv} yet.")
        stable = [x for x in lst if "beta" not in x["loader"]["version"] and "pre" not in x["loader"]["version"]]
        return (stable or lst)[0]["loader"]["version"]
    if loader == "forge":
        promos = (http_json("GET", "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json") or {}).get("promos", {})
        v = promos.get(f"{gv}-recommended") or promos.get(f"{gv}-latest")
        if not v:
            raise UserError(f"Forge doesn't support Minecraft {gv} yet.")
        return v
    if loader == "neoforge":
        r = http_json("GET", "https://maven.neoforged.net/api/maven/versions/releases/net/neoforged/neoforge") or {}
        versions = r.get("versions") or []
        parts = gv.split(".")
        prefixes = [gv + "."]
        if parts[0] == "1" and len(parts) >= 2:
            prefixes.append(f"{parts[1]}.{parts[2] if len(parts) > 2 else 0}.")
        match = [v for v in versions if any(v.startswith(p) for p in prefixes)]
        stable = [v for v in match if "beta" not in v and "alpha" not in v]
        if not match:
            raise UserError(f"NeoForge doesn't support Minecraft {gv} yet.")
        return (stable or match)[-1]
    raise UserError(f"Unknown loader {loader}")


# =========================================================================== #
# Jobs (long-running work reported to the UI)
# =========================================================================== #
JOBS = {}
OPENABLE = set()  # paths the UI is allowed to ask us to open


class Job:
    def __init__(self):
        self.id = secrets.token_hex(6)
        self.lines = []
        self.progress = 0.0
        self.done = False
        self.error = None
        self.result = None
        self.changes = []
        self.updates = []

    def log(self, msg):
        self.lines.append(msg)
        print(msg)

    def view(self, since=0):
        return {"lines": self.lines[since:], "next": len(self.lines), "progress": round(self.progress, 3),
                "done": self.done, "error": self.error, "result": self.result if self.done else None}


def start_job(fn, *args):
    job = Job()
    JOBS[job.id] = job

    def runner():
        try:
            job.result = fn(job, *args)
        except UserError as e:
            job.error = str(e)
        except Exception as e:
            traceback.print_exc()
            job.error = f"Something went wrong: {e}"
        finally:
            job.progress = 1.0
            job.done = True
    threading.Thread(target=runner, daemon=True).start()
    return job.id


# =========================================================================== #
# Resolving your library for a version
# =========================================================================== #
def resolve(job, favorites, gv, loader, ports=None):
    """Work out what to install for this version: mods, resource packs and your own files."""
    loaders = search_loaders(loader)
    with CFG_LOCK:
        pins = dict(CFG.get("pins") or {})
    items, order = {}, []

    def add(fav, dep_of=None):
        k = f"{fav['source']}:{fav['id']}"
        if k in items:
            if dep_of and dep_of not in items[k]["dep_of"]:
                items[k]["dep_of"].append(dep_of)
            return
        it = {"key": k, "source": fav["source"], "id": fav["id"], "name": fav.get("name") or fav["id"],
              "url": fav.get("url", ""), "icon": fav.get("icon", ""), "kind": fav.get("kind") or "mod",
              "dep_of": [dep_of] if dep_of else [], "favorite": dep_of is None,
              "status": "pending", "version": "", "notes": [], "fav": fav}
        items[k] = it
        order.append(it)

    for f in favorites:
        add(f)

    i = 0
    while i < len(order):
        it = order[i]
        i += 1
        job.progress = 0.05 + 0.4 * i / len(order)
        job.log(f"Checking {it['name']}...")
        if it["source"] == "local":
            pick = local_file_for(it["fav"], gv)
            if not pick:
                it["status"] = "needs_file"
                continue
            path = LOCAL_DIR / it["id"] / pick["file"]
            if not path.exists():
                it["status"] = "needs_file"
                it["notes"].append("the saved file is missing, add it again")
                continue
            it.update(status="ready", version="your file" if pick["version"] != "any" else "your file (any version)",
                      file={"local": str(path), "filename": pick["file"], "sha1": None})
            continue
        if it["kind"] == "shader":
            sl = shader_loader(loader)
            if sl:
                add(sl, dep_of=it["name"])
            else:
                it["notes"].append("needs a shader mod for this loader. Add Iris or Oculus yourself")
            v = mr_latest_for(it["id"], ["iris", "optifine", "canvas"], gv)
            if not v:
                v = mr_latest_any(it["id"])
                if v:
                    made = ", ".join((v.get("game_versions") or [])[-1:]) or "an older version"
                    it["notes"].append(f"made for {made}, usually still works")
            if not v:
                it["status"] = "not_ready"
                continue
        elif it["kind"] == "resourcepack":
            v = mr_latest_for(it["id"], ["minecraft"], gv)
            if not v:
                v = mr_latest_any(it["id"])
                if v:
                    made = ", ".join((v.get("game_versions") or [])[-1:]) or "an older version"
                    it["notes"].append(f"made for {made}, usually still works")
            if not v:
                it["status"] = "not_ready"
                continue
        else:
            v = mr_latest_for(it["id"], loaders, gv, since=(pins or {}).get(f"{it['id']}|{gv}|{loader}"))
            if not v:
                it["status"] = "not_ready"
                continue
        f = mr_primary_file(v)
        if not f:
            it["status"] = "not_ready"
            continue
        it.update(status="ready", version=v.get("version_number", ""), changelog=(v.get("changelog") or "")[:4000],
                  file={"url": f["url"], "filename": safe_filename(f["filename"]), "sha1": (f.get("hashes") or {}).get("sha1"),
                        "sha512": (f.get("hashes") or {}).get("sha512"), "size": f.get("size")})
        if it["kind"] == "mod":
            for d in v.get("dependencies") or []:
                if d.get("dependency_type") != "required":
                    continue
                pid = d.get("project_id")
                if not pid and d.get("version_id"):
                    dv = http_json("GET", f"{MODRINTH}/version/{d['version_id']}")
                    pid = dv and dv.get("project_id")
                if pid:
                    add({"source": "modrinth", "id": pid, "name": pid, "kind": "mod"}, dep_of=it["name"])

    # names/links for dependencies we only know by id
    mr_missing = [it["id"] for it in order if it["source"] == "modrinth" and not it["url"]]
    if mr_missing:
        for pid, pr in mr_projects(mr_missing).items():
            fav = mr_fav(pr)
            for it in order:
                if it["key"] == f"modrinth:{pid}":
                    it.update(name=fav["name"], url=fav["url"], icon=fav["icon"])

    # mods you ported with Claude fill the gaps
    for it in order:
        if it["status"] == "not_ready" and it["kind"] == "mod":
            pt = find_port(ports or {}, it["key"], gv, loader)
            if pt:
                jar = Path(pt["jar"])
                it.update(status="ready", ported=True, version="your port",
                          file={"local": str(jar), "filename": jar.name, "sha1": None})
                it["notes"].append(("ported by ModHub for you" if pt.get("engine") == "builtin" else "built by Claude for you") + ". Personal use only")

    by_name = {it["name"]: it for it in order}
    for it in order:
        if it["dep_of"] and it["status"] != "ready":
            for parent in it["dep_of"]:
                if parent in by_name:
                    by_name[parent]["notes"].append(f"needs {it['name']}, which isn't available for {gv}")
    for it in order:
        it.pop("fav", None)
    return order


SHADER_LOADERS = {"fabric": "iris", "quilt": "iris", "neoforge": "iris", "forge": "oculus"}
_SHADER_LOADER_CACHE = {}


def shader_loader(loader):
    """The mod that runs shaders: Iris (Fabric, Quilt, NeoForge) or Oculus (Forge)."""
    slug = SHADER_LOADERS.get(loader)
    if not slug:
        return None
    if slug not in _SHADER_LOADER_CACHE:
        try:
            pr = http_json("GET", f"{MODRINTH}/project/{slug}")
        except Exception:
            return None
        _SHADER_LOADER_CACHE[slug] = ({"source": "modrinth", "id": pr["id"], "name": pr.get("title") or slug,
                                       "url": f"https://modrinth.com/mod/{pr.get('slug') or slug}",
                                       "icon": pr.get("icon_url") or "", "kind": "mod"} if pr else None)
    return _SHADER_LOADER_CACHE[slug]


def check_job(job, gv, loader):
    with CFG_LOCK:
        favs, ports = list(CFG["favorites"]), dict(CFG.get("ports") or {})
    if not favs:
        raise UserError("Your library is empty. Add some mods in Library first.")
    items = resolve(job, favs, gv, loader, ports)
    ready = sum(1 for i in items if i["status"] == "ready")
    job.log(f"Done: {ready} of {len(items)} available for {gv}.")
    return {"items": items}


# =========================================================================== #
# Writing mods into a folder
# =========================================================================== #
def _place(job, folder: Path, items, managed, progress):
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {}
    mpath = folder / MANIFEST_NAME
    if managed:
        try:
            manifest = json.loads(mpath.read_text("utf-8"))
        except Exception:
            manifest = {}
    placed = []
    vpath = folder / VERSIONS_NAME
    versions = {}
    if managed:
        try:
            versions = json.loads(vpath.read_text("utf-8"))
        except Exception:
            versions = {}
    for n, it in enumerate(items, 1):
        job.progress = progress[0] + (progress[1] - progress[0]) * n / max(len(items), 1)
        f = it["file"]
        target = folder / f["filename"]
        old = manifest.get(it["key"])
        prev = versions.get(it["key"])
        if f.get("local"):
            src = Path(f["local"])
            label = "your port" if it.get("ported") else "your file"
            if target.exists() and sha1_of(target) == sha1_of(src):
                job.log(f"  = {it['name']} ({label}, already there)")
            else:
                job.log(f"  + {it['name']} ({label})")
                shutil.copy2(src, target)
                job.changes.append(it["name"])
        elif target.exists() and (sha1_of(target) == f["sha1"].lower() if f.get("sha1") else target.stat().st_size > 0):
            job.log(f"  = {it['name']} (already there)")
        else:
            ver = it["version"]
            job.log(f"  + {ver}" if ver.lower().startswith(it["name"].lower()) else f"  + {it['name']} {ver}")
            try:
                download(f["url"], target, f.get("sha1"))
                job.changes.append(it["name"])
                if (old and old != f["filename"]) or (prev and prev != it["version"]):
                    job.updates.append({"key": it["key"], "name": it["name"], "icon": it.get("icon", ""),
                                        "url": it.get("url", ""), "kind": it.get("kind", "mod"),
                                        "from": prev or re.sub(r"\.(jar|zip)$", "", old or ""), "to": it["version"],
                                        "changelog": it.get("changelog", "")})
            except Exception as e:
                it["status"] = "failed"
                it["notes"].append(f"download failed: {e}")
                job.log(f"    ! failed: {e}")
                continue
        if old and old != f["filename"] and Path(old).name == old and (folder / old).exists():
            (folder / old).unlink()
            job.log(f"    removed older copy {old}")
        manifest[it["key"]] = f["filename"]
        if it.get("version") and not f.get("local"):
            versions[it["key"]] = it["version"]
        placed.append((it, target))
    if managed:
        try:
            vpath.write_text(json.dumps(versions, indent=2), "utf-8")
        except OSError:
            pass
    return manifest, mpath, placed


KIND_FOLDERS = {"resourcepack": "resourcepacks", "shader": "shaderpacks"}
KIND_WORDS = {"resourcepack": ("resource pack", "resource packs"), "shader": ("shader", "shaders")}


def install_mods(job, mods_dir: Path, items, managed=True):
    """Mods go in mods_dir; resource packs and shaders go in the resourcepacks/shaderpacks folders next to it."""
    ready = [i for i in items if i["status"] == "ready"]
    mods = [i for i in ready if i.get("kind", "mod") == "mod"]
    manifest, mpath, placed = _place(job, mods_dir, mods, managed, (0.5, 0.8))

    # the same mod added twice (say from Modrinth and as your own file) -> keep one
    seen = {}
    for it, path in sorted(placed, key=lambda q: (not q[0]["favorite"], q[0]["source"] != "modrinth")):
        ids = read_mod_ids(path)
        clash = next((seen[i] for i in ids if i in seen), None)
        if clash and path.exists():
            path.unlink()
            it["status"] = "duplicate"
            it["notes"].append(f"same mod as {clash['name']}, kept that one")
            manifest.pop(it["key"], None)
            job.log(f"    skipped {it['name']} - same mod as {clash['name']}")
        else:
            for i in ids:
                seen[i] = it
    if managed:
        mpath.write_text(json.dumps(manifest, indent=2), "utf-8")
    for kind, folder in KIND_FOLDERS.items():
        these = [i for i in ready if i.get("kind") == kind]
        if not these:
            continue
        one, many = KIND_WORDS[kind]
        job.log(f"Adding {len(these)} {one if len(these) == 1 else many}...")
        pman, ppath, _ = _place(job, mods_dir.parent / folder, these, managed, (0.8, 0.92))
        if managed:
            ppath.write_text(json.dumps(pman, indent=2), "utf-8")


# =========================================================================== #
# Checking that mods work together (the same rules Fabric/Forge use when the game starts)
# =========================================================================== #
LOADER_IDS = {"minecraft", "java", "fabricloader", "fabric-loader", "quilt_loader", "quilted_fabric_api_base",
              "forge", "neoforge", "javafml", "lowcodefml", "mixinextras_compat"}


def _vkey(v):
    """A sortable key for versions like 1.12.0+mc26.3, 0.9.3-beta.2, 26.3."""
    v = str(v or "").strip().lstrip("vV")
    v = v.split("+", 1)[0]
    core, _, pre = v.partition("-")
    nums = []
    for part in re.split(r"[.]", core):
        m = re.match(r"(\d+)", part)
        nums.append(int(m.group(1)) if m else 0)
    while len(nums) > 1 and nums[-1] == 0:
        nums.pop()
    # a pre-release (1.2.0-beta) sorts before the release (1.2.0)
    return (tuple(nums), 0 if pre else 1, tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", pre)) if pre else ())


def _cmp(a, b):
    ka, kb = _vkey(a), _vkey(b)
    na, nb = list(ka[0]), list(kb[0])
    n = max(len(na), len(nb))
    na += [0] * (n - len(na)); nb += [0] * (n - len(nb))
    ka, kb = (tuple(na),) + ka[1:], (tuple(nb),) + kb[1:]
    return (ka > kb) - (ka < kb)


def _fabric_single(version, c):
    c = c.strip()
    if c in ("", "*"):
        return True
    for op in (">=", "<=", ">", "<", "="):
        if c.startswith(op):
            r = _cmp(version, c[len(op):])
            return {">=": r >= 0, "<=": r <= 0, ">": r > 0, "<": r < 0, "=": r == 0}[op]
    if c[0] in "~^":
        base = c[1:]
        parts = [int(x) if x.isdigit() else 0 for x in re.findall(r"\d+", base.split("+")[0])] or [0]
        if c[0] == "~":
            upper = parts[:2] if len(parts) > 1 else [parts[0] + 1]
            if len(upper) == 2:
                upper[1] += 1
        else:
            upper = [parts[0] + 1]
        return _cmp(version, base) >= 0 and _cmp(version, ".".join(map(str, upper))) < 0
    if re.search(r"(^|\.)[xX*]($|\.)", c):
        pre = [x for x in c.split(".") if x not in ("x", "X", "*")]
        got = re.findall(r"\d+", str(version).split("+")[0])
        return got[:len(pre)] == pre
    return _cmp(version, c) == 0


def fabric_satisfies(version, pred):
    """Fabric/Quilt version rules: a list means any of them; spaces inside one mean all of them."""
    if pred is None:
        return True
    preds = pred if isinstance(pred, list) else [pred]
    for p_ in preds:
        if isinstance(p_, dict):  # quilt {"versions": ...}
            p_ = p_.get("versions", "*")
        if isinstance(p_, list):
            if fabric_satisfies(version, p_):
                return True
            continue
        if all(_fabric_single(version, part) for part in str(p_).split()):
            return True
    return False


def maven_satisfies(version, rng):
    """Forge/NeoForge versionRange like [1.20,1.21) or [0.5.1,)."""
    rng = (rng or "").strip()
    if not rng or rng == "*":
        return True
    for m in re.finditer(r"([\[(])\s*([^,\])]*)\s*(?:,\s*([^\])]*))?\s*([\])])", rng):
        lo_inc, lo, hi, hi_inc = m.group(1) == "[", m.group(2).strip(), m.group(3), m.group(4) == "]"
        if hi is None:  # [1.2] means exactly 1.2
            if _cmp(version, lo) == 0:
                return True
            continue
        hi = hi.strip()
        ok = (not lo or (_cmp(version, lo) >= 0 if lo_inc else _cmp(version, lo) > 0)) and \
             (not hi or (_cmp(version, hi) <= 0 if hi_inc else _cmp(version, hi) < 0))
        if ok:
            return True
    if not re.search(r"[\[(]", rng):  # a bare version means "this or newer" for Forge
        return _cmp(version, rng) >= 0
    return False


def _read_meta_from_zip(z, out, nested=True, depth=0):
    names = set(z.namelist())
    if depth == 0:
        fm = out.setdefault("formats", [])
        for f, tag in (("fabric.mod.json", "fabric"), ("quilt.mod.json", "quilt"),
                       ("META-INF/neoforge.mods.toml", "neoforge"), ("META-INF/mods.toml", "forge")):
            if f in names:
                fm.append(tag)
    if "fabric.mod.json" in names:
        try:
            m = json.loads(zread(z, "fabric.mod.json").decode("utf-8", "replace"), strict=False)
            mid, ver = m.get("id"), str(m.get("version", ""))
            if mid:
                out["ids"].setdefault(mid, ver)
                for pv in m.get("provides") or []:
                    out["ids"].setdefault(pv, ver)
                if depth == 0:
                    out.update(main=mid, name=m.get("name") or mid, version=ver)
                    for dep, pred in (m.get("depends") or {}).items():
                        out["deps"].append({"on": dep, "pred": pred, "style": "fabric", "type": "requires"})
                    for dep, pred in (m.get("breaks") or {}).items():
                        out["deps"].append({"on": dep, "pred": pred, "style": "fabric", "type": "breaks"})
        except Exception:
            pass
    if "quilt.mod.json" in names:
        try:
            ql = json.loads(zread(z, "quilt.mod.json").decode("utf-8", "replace")).get("quilt_loader", {})
            mid, ver = ql.get("id"), str(ql.get("version", ""))
            if mid:
                out["ids"].setdefault(mid, ver)
                for pv in ql.get("provides") or []:
                    out["ids"].setdefault(pv if isinstance(pv, str) else pv.get("id"), ver)
                if depth == 0 and not out.get("main"):
                    out.update(main=mid, name=(ql.get("metadata") or {}).get("name") or mid, version=ver)
                    for d in ql.get("depends") or []:
                        if isinstance(d, str):
                            out["deps"].append({"on": d, "pred": "*", "style": "fabric", "type": "requires"})
                        elif isinstance(d, dict) and not d.get("optional"):
                            out["deps"].append({"on": d.get("id"), "pred": d.get("versions", "*"), "style": "fabric", "type": "requires"})
                    for d in ql.get("breaks") or []:
                        if isinstance(d, dict):
                            out["deps"].append({"on": d.get("id"), "pred": d.get("versions", "*"), "style": "fabric", "type": "breaks"})
        except Exception:
            pass
    for toml in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml"):
        if toml not in names:
            continue
        text = zread(z, toml).decode("utf-8", "replace")
        jar_ver = ""
        if "META-INF/MANIFEST.MF" in names:
            mm = re.search(r"^Implementation-Version:\s*(\S+)", zread(z, "META-INF/MANIFEST.MF").decode("utf-8", "replace"), re.M)
            jar_ver = mm.group(1) if mm else ""
        mods = re.split(r"^\s*\[\[mods\]\]\s*$", text, flags=re.M)[1:]
        for i, block in enumerate(mods):
            mid = re.search(r'^\s*modId\s*=\s*"([^"]+)"', block, re.M)
            ver = re.search(r'^\s*version\s*=\s*"([^"]+)"', block, re.M)
            if not mid:
                continue
            v = ver.group(1) if ver else ""
            if "${" in v:
                v = jar_ver
            out["ids"].setdefault(mid.group(1), v)
            if depth == 0 and i == 0 and not out.get("main"):
                dn = re.search(r'^\s*displayName\s*=\s*"([^"]+)"', block, re.M)
                out.update(main=mid.group(1), name=dn.group(1) if dn else mid.group(1), version=v)
        if depth == 0:
            for blk in re.split(r"^\s*\[\[dependencies\.[^\]]+\]\]\s*$", text, flags=re.M)[1:]:
                dep = re.search(r'^\s*modId\s*=\s*"([^"]+)"', blk, re.M)
                rng = re.search(r'^\s*versionRange\s*=\s*"([^"]*)"', blk, re.M)
                typ = re.search(r'^\s*type\s*=\s*"([^"]+)"', blk, re.M)
                mand = re.search(r'^\s*mandatory\s*=\s*(true|false)', blk, re.M)
                if not dep:
                    continue
                t = (typ.group(1).lower() if typ else ("required" if not mand or mand.group(1) == "true" else "optional"))
                if t in ("required", "incompatible"):
                    out["deps"].append({"on": dep.group(1), "pred": rng.group(1) if rng else "", "style": "maven",
                                        "type": "requires" if t == "required" else "breaks"})
        break
    if nested and depth < 2:  # mods bundled inside mods (jar-in-jar)
        for n in names:
            if (n.startswith("META-INF/jars/") or n.startswith("META-INF/jarjar/")) and n.endswith(".jar"):
                try:
                    import io
                    with zipfile.ZipFile(io.BytesIO(zread(z, n, 128_000_000))) as inner:
                        _read_meta_from_zip(inner, out, nested=True, depth=depth + 1)
                except Exception:
                    pass


def jar_meta(path: Path):
    out = {"file": path.name, "ids": {}, "deps": [], "main": None, "name": path.stem, "version": ""}
    try:
        with zipfile.ZipFile(path) as z:
            _read_meta_from_zip(z, out)
    except Exception:
        pass
    return out


def _wanted_text(pred, style, breaks=False):
    """Turn a version rule into words: '1.12.0 or newer', 'newer than 1.12.0'..."""
    if style == "maven":
        m = re.fullmatch(r"\[\s*([^,\]]+)\s*,\s*\)", (pred or "").strip())
        if m:
            return f"{m.group(1)} or newer"
        return f"version {pred}" if pred else "any version"
    p_ = pred if isinstance(pred, str) else " or ".join(map(str, pred)) if isinstance(pred, list) else str(pred)
    p_ = p_.strip()
    if breaks:
        m = re.fullmatch(r"<=\s*(\S+)", p_)
        if m:
            return f"newer than {m.group(1)}"
        m = re.fullmatch(r"<\s*(\S+)", p_)
        if m:
            return f"{m.group(1)} or newer"
        return f"a version that isn't {p_}"
    for pat, fmt in ((r">=\s*(\S+)", "{} or newer"), (r">\s*(\S+)", "newer than {}"), (r"<=\s*(\S+)", "{} or older"),
                     (r"<\s*(\S+)", "older than {}"), (r"[~^]\s*(\S+)", "{} or a close newer version")):
        m = re.fullmatch(pat, p_)
        if m:
            return fmt.format(m.group(1))
    return "any version" if p_ in ("*", "") else f"version {p_}"


def _mc_from(pred):
    found = re.findall(r"\d+(?:\.\d+)+", json.dumps(pred))
    return found[0] if found else "another version"


def _show(v):
    return str(v or "").split("+", 1)[0] or "an unknown version"


def loads_on(formats, loader, gv=None):
    """Can a mod built for these loaders run on this one?"""
    ok = {"fabric": {"fabric"}, "quilt": {"quilt", "fabric"}, "forge": {"forge"},
          "neoforge": {"neoforge"} | ({"forge"} if gv and version_tuple(gv) < (1, 20, 5) and not gv.startswith("2") else set())}
    return bool(set(formats) & ok.get(loader, set()))


def check_mods(folder: Path, gv=None, loader=None):
    """Find mods that are missing something, too old/new for each other, made for another Minecraft
    or another loader, or installed twice."""
    jars = sorted(f for f in folder.glob("*.jar")) if folder.is_dir() else []
    metas = [jar_meta(j) for j in jars]
    problems = []
    if loader:
        for m in metas:
            if m.get("formats") and not loads_on(m["formats"], loader, gv):
                built = {"fabric": "Fabric", "quilt": "Quilt", "forge": "Forge", "neoforge": "NeoForge"}
                problems.append({"type": "wrong_loader", "file": m["file"], "mod": m["name"], "mod_id": m["main"],
                                 "style": "fabric", "message": f"{m['name']} is made for {built.get(m['formats'][0], m['formats'][0])}, "
                                 f"so it won't load with {built.get(loader, loader)}."})
        metas = [m for m in metas if not m.get("formats") or loads_on(m["formats"], loader, gv)]
    by_main = {}
    for m in metas:
        if m["main"]:
            by_main.setdefault(m["main"], []).append(m)
    for mid, copies in by_main.items():
        if len(copies) > 1:
            problems.append({"type": "duplicate", "file": copies[0]["file"], "mod": copies[0]["name"], "mod_id": mid,
                             "copies": [c["file"] for c in copies], "versions": [c["version"] for c in copies], "style": "fabric",
                             "message": f"{copies[0]['name']} is installed {len(copies)} times ({', '.join(c['file'] for c in copies)})."})
    have = {}
    for m in metas:
        for mid, ver in m["ids"].items():
            have.setdefault(mid, (ver, m))
    for m in metas:
        if not m["main"]:
            continue
        for d in m["deps"]:
            dep = d["on"]
            sat = fabric_satisfies if d["style"] == "fabric" else maven_satisfies
            if dep == "minecraft":
                if gv and d["type"] == "requires" and d["pred"] and not sat(gv, d["pred"]):
                    problems.append({"type": "minecraft", "file": m["file"], "mod": m["name"], "mod_id": m["main"],
                                     "want": d["pred"], "style": d["style"],
                                     "message": f"{m['name']} is made for Minecraft {_mc_from(d['pred'])}, not {gv}."})
                continue
            if dep in LOADER_IDS or dep == m["main"]:
                continue
            got = have.get(dep)
            if d["type"] == "requires":
                if not got:
                    problems.append({"type": "missing", "file": m["file"], "mod": m["name"], "mod_id": m["main"],
                                     "on": dep, "want": d["pred"], "style": d["style"],
                                     "message": f"{m['name']} needs {dep}, which isn't installed."})
                elif not sat(got[0], d["pred"]):
                    problems.append({"type": "needs_version", "file": m["file"], "mod": m["name"], "mod_id": m["main"],
                                     "on": dep, "on_name": got[1]["name"], "on_file": got[1]["file"], "have": got[0],
                                     "want": d["pred"], "style": d["style"],
                                     "message": f"{m['name']} needs {got[1]['name']} {_wanted_text(d['pred'], d['style'])}, but {_show(got[0])} is installed."})
            elif got and d["pred"] and (sat(got[0], d["pred"]) if d["style"] == "fabric" else maven_satisfies(got[0], d["pred"])):
                problems.append({"type": "conflict", "file": m["file"], "mod": m["name"], "mod_id": m["main"],
                                 "on": dep, "on_name": got[1]["name"], "on_file": got[1]["file"], "have": got[0],
                                 "want": d["pred"], "style": d["style"],
                                 "message": f"{m['name']} doesn't work with {got[1]['name']} {_show(got[0])}. It needs {got[1]['name']} {_wanted_text(d['pred'], d['style'], breaks=True)}."})
    return problems


def _ok_for(problem, version):
    """Would this version of the other mod solve the problem?"""
    sat = fabric_satisfies if problem["style"] == "fabric" else maven_satisfies
    if problem["type"] == "needs_version":
        return sat(version, problem["want"])
    if problem["type"] == "conflict":
        return not sat(version, problem["want"])
    return True


CLASH_TRIES = 8  # most versions ModHub downloads to try for one clash


def _problem_keys(problems):
    """Problems by what they are about (not by file name, which changes when a mod is swapped)."""
    return {(x["type"], (x.get("mod_id") or x.get("mod") or "").lower(), (x.get("on") or "").lower()) for x in problems}


def _find_project(folder, fname, mod_id, by_file):
    key = by_file.get(fname)
    if key and key.startswith("modrinth:"):
        return key.split(":", 1)[1], key
    try:  # by the file itself: exact, even for mods ModHub didn't install
        sha = hashlib.sha1((folder / fname).read_bytes()).hexdigest()
        found = http_json("POST", f"{MODRINTH}/version_files", {"hashes": [sha], "algorithm": "sha1"}) or {}
        pid = (found.get(sha) or {}).get("project_id")
        if pid:
            return pid, None
    except Exception:
        pass
    if mod_id:
        try:
            proj = http_json("GET", f"{MODRINTH}/project/{urllib.parse.quote(mod_id)}")
            if proj and proj.get("id"):
                return proj["id"], None
        except Exception:
            pass
    return None, None


def _guess_version(v, gv):
    """The mod's own version from Modrinth's version number ("mc1.21-0.6.3" -> "0.6.3"), to skip hopeless downloads."""
    games = set(v.get("game_versions") or []) | {gv}
    for tok in re.findall(r"\d+(?:\.\d+)+(?:[-+.][A-Za-z0-9.]+)?", v.get("version_number") or ""):
        core = re.match(r"\d+(?:\.\d+)+", tok).group(0)
        if core not in games and not any(core == g or g.startswith(core + ".") for g in games):
            return tok
    return None


def _rule_kept(meta, on, have, gv):
    """Does this build of a mod accept the other mod at the version that's installed?"""
    for d in meta["deps"]:
        sat = fabric_satisfies if d["style"] == "fabric" else maven_satisfies
        if d["on"] == "minecraft":
            if d["type"] == "requires" and d["pred"] and not sat(gv, d["pred"]):
                return False
            continue
        if d["on"] != on:
            continue
        if d["type"] == "requires" and d["pred"] and not sat(have, d["pred"]):
            return False
        if d["type"] == "breaks" and d["pred"] and sat(have, d["pred"]):
            return False
    return True


def _dependents(folder, mod_id):
    """How many other mods in the folder rely on this one (a mod lots of others need is the last one to move back)."""
    n = 0
    for j in folder.glob("*.jar"):
        m = jar_meta(j)
        if m["main"] != mod_id and any(d["on"] == mod_id and d["type"] == "requires" for d in m["deps"]):
            n += 1
    return n


def resolve_clash(job, folder, pr, gv, loader, manifest, by_file, tmpdir, managed):
    """Two mods' versions don't fit together. Try newer versions of either one first; if there aren't any,
    move one of them back to the newest version that fits, preferring the one fewer mods depend on.
    Every swap is tried for real and undone if it causes a new problem."""
    loaders = search_loaders(loader)
    sides = []
    b_pid, b_key = _find_project(folder, pr["on_file"], pr["on"], by_file)
    if b_pid:
        sides.append({"side": "on", "pid": b_pid, "key": b_key, "file": pr["on_file"], "id": pr["on"], "name": pr["on_name"]})
    a_file = pr.get("file") if pr.get("file") and pr.get("file") != pr["on_file"] and (folder / pr["file"]).exists() else None
    if a_file and pr.get("mod_id"):
        a_pid, a_key = _find_project(folder, a_file, pr["mod_id"], by_file)
        if a_pid and a_pid != b_pid:
            sides.append({"side": "by", "pid": a_pid, "key": a_key, "file": a_file, "id": pr["mod_id"], "name": pr["mod"]})
    if not sides:
        return
    job.log(f"Working out versions of {pr['mod']} and {pr['on_name']} that work together...")
    baseline = _problem_keys(check_mods(folder, gv, loader))
    this = (pr["type"], (pr.get("mod_id") or pr.get("mod") or "").lower(), (pr.get("on") or "").lower())
    options = []
    for sd in sides:
        try:
            vs = http_json("GET", f"{MODRINTH}/project/{sd['pid']}/version?" +
                           q({"loaders": json.dumps(loaders), "game_versions": json.dumps([gv])})) or []
        except Exception:
            vs = []
        vs.sort(key=lambda v: v.get("date_published", ""), reverse=True)
        cur = next((v for v in vs if any(f.get("filename") == sd["file"] for f in v.get("files") or [])), None)
        sd["cur_date"] = cur.get("date_published", "") if cur else ""
        sd["cur_ver"] = jar_meta(folder / sd["file"])["version"] or (cur or {}).get("version_number", "")
        sd["deps"] = _dependents(folder, sd["id"])
        for v in vs:
            f = mr_primary_file(v)
            if not f or f["filename"] == sd["file"] or v is cur:
                continue
            if sd["side"] == "on":  # skip versions whose number already shows they won't fit
                g = _guess_version(v, gv)
                if g and not _ok_for(pr, g):
                    continue
            up = v.get("date_published", "") > sd["cur_date"] if sd["cur_date"] else True
            options.append({**sd, "v": v, "f": f, "up": up})
    # newer versions first (newest release first), then moving back: the mod fewer others need, the smallest step back
    newest_first = lambda o: "".join(chr(255 - ord(c)) for c in o["v"].get("date_published", ""))
    ups = sorted([o for o in options if o["up"]], key=lambda o: (o["v"].get("version_type") != "release", newest_first(o)))
    downs = sorted([o for o in options if not o["up"]],
                   key=lambda o: (o["deps"], o["side"] != "by", o["v"].get("version_type") != "release",
                                  newest_first(o)))
    tries = 0
    for o in ups + downs:
        if tries >= CLASH_TRIES:
            break
        tries += 1
        cand = tmpdir / o["f"]["filename"]
        try:
            download(o["f"]["url"], cand, (o["f"].get("hashes") or {}).get("sha1"))
        except Exception:
            continue
        meta = jar_meta(cand)
        if o["side"] == "on":
            cver = meta["ids"].get(pr["on"], o["v"].get("version_number", ""))
            if not _ok_for(pr, cver):
                cand.unlink(missing_ok=True)
                continue
        else:
            cver = meta["version"] or o["v"].get("version_number", "")
            if not _rule_kept(meta, pr["on"], pr["have"], gv):
                cand.unlink(missing_ok=True)
                continue
        # try it for real: swap it in, check everything, undo if it made anything new go wrong
        old = folder / o["file"]
        parked = folder / (o["file"] + ".modhub-trial")
        os.replace(old, parked)
        placed = folder / o["f"]["filename"]
        shutil.move(str(cand), str(placed))
        after = _problem_keys(check_mods(folder, gv, loader))
        if this in after or (after - baseline):
            placed.unlink(missing_ok=True)
            os.replace(parked, old)
            job.log(f"  {o['name']} {_show(cver)} would cause other problems, so not that one")
            continue
        parked.unlink(missing_ok=True)
        if managed and o["key"]:
            manifest[o["key"]] = o["f"]["filename"]
        beta = "" if o["v"].get("version_type") == "release" else f" ({o['v'].get('version_type')})"
        other = next((x for x in sides if x["side"] != o["side"]), None)
        other_name = pr["mod"] if o["side"] == "on" else pr["on_name"]
        with CFG_LOCK:
            pins = CFG.setdefault("pins", {})
            k = f"{o['pid']}|{gv}|{loader}"
            if o["up"]:
                pins[k] = o["v"].get("date_published", "")
            else:  # hold it here until the other mod releases something new
                partner = other["pid"] if other else None
                pdate = other["cur_date"] if other else ""
                pins[k] = {"until": o["v"].get("date_published", ""), "partner": partner, "partner_date": pdate or now_iso(),
                           "why": f"{o['name']} {_show(cver)} is the newest version that works with {other_name}"}
            save_config(CFG)
        if o["up"]:
            fix = f"Updated {o['name']} from {_show(o['cur_ver'])} to {_show(cver)}{beta}, which works with {other_name}."
        else:
            fix = (f"Moved {o['name']} back from {_show(o['cur_ver'])} to {_show(cver)}{beta}, the newest version that works with "
                   f"{other_name}. ModHub keeps it there until {other_name} gets an update.")
        pr.update(status="fixed", fix=fix, changed=o["name"], direction="up" if o["up"] else "down")
        job.log(f"  fixed: {fix}")
        job.changes.append(o["name"])
        return
    job.log(f"  no versions of {pr['mod']} and {pr['on_name']} for {gv} work together")


def fix_problems(job, folder: Path, problems, gv, loader, managed=True):
    """Fix what can be fixed safely: get a version of the other mod that fits, or add what's missing."""
    if not problems:
        return problems
    mpath = folder / MANIFEST_NAME
    try:
        manifest = json.loads(mpath.read_text("utf-8"))
    except Exception:
        manifest = {}
    by_file = {v: k for k, v in manifest.items()}
    loaders = search_loaders(loader)
    tmpdir = Path(tempfile.mkdtemp(prefix="modhub-fix-"))
    try:
        for pr in problems:
            pr.setdefault("status", "open")
            if pr["type"] in ("needs_version", "conflict"):
                try:
                    resolve_clash(job, folder, pr, gv, loader, manifest, by_file, tmpdir, managed)
                except Exception:
                    traceback.print_exc()
            elif pr["type"] == "duplicate":
                keep = next((c for c in pr["copies"] if c in by_file), None)
                if not keep:  # the newest one wins
                    keep = max(zip(pr["copies"], pr["versions"]), key=lambda cv: (version_tuple(cv[1] or "0"),
                               (folder / cv[0]).stat().st_mtime if (folder / cv[0]).exists() else 0))[0]
                for c in pr["copies"]:
                    if c != keep and (folder / c).exists():
                        os.replace(folder / c, folder / (c + ".disabled"))
                pr.update(status="fixed", fix=f"Turned off the extra copy of {pr['mod']}, kept {keep}.")
                job.log(f"  fixed: {pr['fix']}")
                job.changes.append(pr["mod"])
            elif pr["type"] == "wrong_loader":
                old = folder / pr["file"]
                job.log(f"Looking for the {LOADER_NAMES_PY.get(loader, loader)} version of {pr['mod']}...")
                v = None
                try:
                    sha = hashlib.sha1(old.read_bytes()).hexdigest()
                    found = http_json("POST", f"{MODRINTH}/version_files", {"hashes": [sha], "algorithm": "sha1"}) or {}
                    pid = (found.get(sha) or {}).get("project_id")
                    v = pid and mr_latest_for(pid, loaders, gv)
                except Exception:
                    v = None
                f = v and mr_primary_file(v)
                try:
                    if f:
                        download(f["url"], folder / f["filename"], (f.get("hashes") or {}).get("sha1"))
                        key = by_file.get(pr["file"])
                        if managed and key:
                            manifest[key] = f["filename"]
                        if old.exists() and old.name != f["filename"]:
                            old.unlink()
                        pr.update(status="fixed", fix=f"Swapped {pr['mod']} for its {LOADER_NAMES_PY.get(loader, loader)} version.")
                    elif old.exists():
                        os.replace(old, old.with_name(old.name + ".disabled"))
                        pr.update(status="fixed", fix=f"Turned off {pr['mod']}: there's no {LOADER_NAMES_PY.get(loader, loader)} version of it yet.")
                    if pr["status"] == "fixed":
                        job.log(f"  fixed: {pr['fix']}")
                        job.changes.append(pr["mod"])
                except Exception:
                    traceback.print_exc()
            elif pr["type"] == "missing":
                job.log(f"Looking for {pr['on']}, which {pr['mod']} needs...")
                try:
                    proj = http_json("GET", f"{MODRINTH}/project/{urllib.parse.quote(pr['on'])}")
                    v = proj and mr_latest_for(proj["id"], loaders, gv)
                except Exception:
                    proj, v = None, None
                f = v and mr_primary_file(v)
                if f:
                    try:
                        download(f["url"], folder / f["filename"], (f.get("hashes") or {}).get("sha1"))
                        if managed:
                            manifest[f"modrinth:{proj['id']}"] = f["filename"]
                        pr.update(status="fixed", fix=f"Added {proj.get('title') or pr['on']}.", on_name=proj.get("title") or pr["on"])
                        job.log(f"  fixed: {pr['fix']}")
                        job.changes.append(proj.get("title") or pr["on"])
                    except Exception:
                        pass
        if managed:
            mpath.write_text(json.dumps(manifest, indent=2), "utf-8")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    # anything still open? check again, because one fix can solve (or reveal) another
    left = check_mods(folder, gv, loader)
    open_keys = {(x["type"], x["file"], x.get("on")) for x in left}
    for pr in problems:
        if pr["status"] == "open" and (pr["type"], pr["file"], pr.get("on")) not in open_keys:
            pr["status"] = "fixed"
            pr.setdefault("fix", "Sorted out by another fix.")
    known = {(x["type"], x["file"], x.get("on")) for x in problems}
    problems += [dict(x, status="open") for x in left if (x["type"], x["file"], x.get("on")) not in known]
    return problems


def check_and_fix(job, folder: Path, gv, loader, managed=True):
    job.log("Checking that your mods work together...")
    problems = check_mods(folder, gv, loader)
    if problems:
        problems = fix_problems(job, folder, problems, gv, loader, managed)
    still = [x for x in problems if x["status"] == "open"]
    job.log("All your mods work together." if not still else f"{len(still)} problem(s) need you.")
    return problems


# =========================================================================== #
# Crash helper: read crash reports and explain them
# =========================================================================== #
CRASH_MARKERS = ("---- Minecraft Crash Report ----", "Incompatible mods found", "Incompatible mod set",
                 "Mod resolution encountered", "Mod resolution failed", "#@!@# Game crashed!",
                 "Exception in thread \"main\"", "java.lang.OutOfMemoryError", "UnsupportedClassVersionError",
                 "Minecraft has crashed", "Failed to start the minecraft server", "Mixin apply failed",
                 "MixinApplyError", "Mixin transformation of")
CRASH_SCAN_SECONDS = 60
NOT_MODS = {"minecraft", "java", "fabricloader", "fabric-loader", "quilt_loader", "forge", "neoforge", "mixinextras",
            "fabric-api", "none", "unknown"}


def _mods_index(mods_dir: Path):
    idx = {}
    for j in sorted(mods_dir.glob("*.jar")) if mods_dir.is_dir() else []:
        m = jar_meta(j)
        if m["main"]:
            idx[m["main"].lower()] = {"id": m["main"], "name": m["name"], "file": j.name}
            idx.setdefault(m["name"].lower(), idx[m["main"].lower()])
    return idx


def diagnose_crash(text, mods_dir: Path):
    """Turn a crash report or log into a plain-English explanation."""
    idx = _mods_index(mods_dir)
    found_ids = []

    def culprit(x):
        x = (x or "").strip().strip("'\"").lower()
        if x and x not in NOT_MODS and x in idx and idx[x] not in found_ids:
            found_ids.append(idx[x])

    d = {"kind": "unknown", "title": "The game crashed", "explain": "", "fix_check": False}
    low = text.lower()
    if any(k in text for k in ("Incompatible mods found", "Incompatible mod set", "Mod resolution encountered",
                               "Mod resolution failed")) or re.search(r"which is missing|requires .* but only the wrong version", low):
        d.update(kind="clash", title="Some mods don't work together", fix_check=True,
                 explain="The game stopped before it started, because some mods need other mods, or different versions of them. Fix it lets ModHub sort this out for you.")
        for m in re.finditer(r"Mod '([^']+)' \(([^)]+)\)", text):
            culprit(m.group(2)); culprit(m.group(1))
        for m in re.finditer(r"(?:Remove|Replace) mod '([^']+)' \(([^)]+)\)", text):
            culprit(m.group(2))
    elif "outofmemoryerror" in low or "out of memory" in low:
        d.update(kind="memory", title="Minecraft ran out of memory",
                 explain="The game needed more memory (RAM) than it was given. In Prism Launcher: right-click the instance, Edit, Settings, Java, and raise Maximum memory to 4096 MB or more. "
                         "In the Minecraft Launcher: Installations, edit the profile, More options, and change -Xmx2G in JVM arguments to -Xmx4G or more.")
    elif "unsupportedclassversionerror" in low or "compiled by a more recent version of the java runtime" in low:
        d.update(kind="java", title="Minecraft needs a newer Java",
                 explain="A mod (or Minecraft itself) needs a newer version of Java than the one the launcher used. In your launcher's settings, let it pick Java automatically, or choose the newest Java it offers.")
    elif any(k in low for k in ("pixel format not accelerated", "glfw error 65542", "driver does not appear to support opengl",
                                "couldn't set pixel format")):
        d.update(kind="graphics", title="Your graphics driver needs an update",
                 explain="Minecraft couldn't talk to your graphics card. Update your graphics driver from NVIDIA, AMD or Intel's website (or Windows Update), then restart your computer.")
    # mods named in the report (works for most crashes)
    for m in re.finditer(r"Suspected Mods?:\s*(.+)", text):
        for part in re.split(r",\s*", m.group(1)):
            mm = re.match(r"\s*(.+?)\s*\(([^)]+)\)", part)
            if mm:
                culprit(mm.group(2)); culprit(mm.group(1))
    for m in re.finditer(r"(?:from mod|mod) ([a-z0-9_\-]+)[:\]\s]", text):
        if "mixin" in text[max(0, m.start() - 200):m.start()].lower():
            culprit(m.group(1))
    for m in re.finditer(r"Mixin (?:apply|transformation|prepare)[^\n]*?(?:for mod|from mod) ([a-z0-9_\-]+)", text):
        culprit(m.group(1))
    if d["kind"] == "unknown":
        desc = re.search(r"^Description:\s*(.+)$", text, re.M)
        exc = re.search(r"^((?:java|net|com|org)\.[\w.$]+(?:Exception|Error)[^\n]*)", text, re.M)
        if found_ids:
            names = " and ".join(c["name"] for c in found_ids[:2])
            d.update(kind="mod", title=f"{names} crashed the game",
                     explain=f"The crash report points at {names}. Usually this means it doesn't fully support this Minecraft version yet, or it clashes with another mod. Turning it off should get you playing again.")
        else:
            d.update(explain="ModHub couldn't tell exactly why. " + (f"The report says: {desc.group(1).strip()}. " if desc else "")
                     + "Copy the report and paste it to Claude to get help.")
        if exc:
            d["error"] = exc.group(1)[:200]
    d["culprits"] = found_ids[:4]
    d["fix_check"] = d["fix_check"] or d["kind"] in ("clash",)
    return d


# ---- auto-fix for "Incompatible mods found!" and missing-dependency errors ----
# Fabric and Quilt print the fix themselves ("Install X", "Replace Y with...", "Remove mod Z"), and
# NeoForge/Forge list missing or wrong dependencies. ModHub reads those and carries them out.
SKIP_DEPS = {"minecraft", "java", "fabricloader", "fabric-loader", "quilt_loader", "forge", "neoforge", "fml", "javafml"}


def _fabric_pred(spec):
    """Fabric's English ("version 1.2 or later", "any version between 1 and 2 (exclusive)") as a version rule."""
    sp = (spec or "").strip().rstrip(".!")
    v = r"([0-9][\w.+\-]*)"
    for pat, fmt in ((rf"between {v} and {v}", ">={0} <{1}"), (rf"{v} or later", ">={0}"), (rf"{v} or earlier", "<={0}"),
                     (rf"(?:later than|after) {v}", ">{0}"), (rf"(?:earlier than|before) {v}", "<{0}"),
                     (rf"version {v}\b", "{0}")):
        m = re.search(pat, sp)
        if m:
            return fmt.format(*m.groups())
    return "*"


def parse_mod_errors(text, mods_dir: Path):
    """The fixes a mod-loading error asks for, as problems ModHub's fixer understands, plus mods to turn off."""
    idx = _mods_index(mods_dir)
    find = lambda mid, name="": idx.get((mid or "").lower()) or idx.get((name or "").lower())
    out, seen = [], set()

    def add(item):
        key = (item["type"], (item.get("on") or item.get("file") or "").lower())
        if key not in seen:
            seen.add(key)
            out.append(item)

    def missing(dep, by="a mod"):
        if dep.lower() not in SKIP_DEPS and not find(dep):
            add({"type": "missing", "on": dep, "mod": by, "file": "", "want": None, "style": "fabric",
                 "message": f"{by} needs {dep}, which isn't installed."})

    def needs(dep, dep_name, have, pred, style, by="a mod", by_id=None):
        m = find(dep, dep_name)
        if m:
            asker = find(by_id, by) if by_id else find("", by)
            add({"type": "needs_version", "on": m["id"], "on_name": m["name"], "on_file": m["file"], "have": have or "",
                 "want": pred, "style": style, "mod": (asker or {}).get("name", by), "mod_id": (asker or {}).get("id"),
                 "file": (asker or m)["file"], "message": f"{(asker or {}).get('name', by)} needs a different version of {m['name']}."})

    # Fabric / Quilt: the suggested solution
    for m in re.finditer(r"^\s*-\s*Install ([\w.\-]+)(?:,\s*(.+?))?\.?\s*$", text, re.M):
        missing(m.group(1), "Fabric")
    for m in re.finditer(r"^\s*-\s*Replace (?:mod )?'([^']+)' \(([^)]+)\) (\S+) with (.+?)\.?\s*$", text, re.M):
        needs(m.group(2), m.group(1), m.group(3), _fabric_pred(m.group(4)), "fabric", "Fabric")
    for m in re.finditer(r"^\s*-\s*Remove mod '([^']+)' \(([^)]+)\)", text, re.M):
        mm = find(m.group(2), m.group(1))
        if mm:
            add({"type": "remove", "file": mm["file"], "on_name": m.group(1) or mm["name"], "on": mm["id"]})
    # Fabric / Quilt: the details (older loaders print only these)
    for m in re.finditer(r"Mod '([^']+)' \(([^)]+)\) \S+ requires (.+?) of (?:mod )?'?([^'(]+?)'? \(([^)]+)\), which is missing", text):
        missing(m.group(5), m.group(1))
    for m in re.finditer(r"Mod '([^']+)' \(([^)]+)\) (\S+) requires (.+?) of (?:mod )?'([^']+)' \(([^)]+)\), "
                         r"but only the wrong version is present: ([^!\n]+)", text):
        if m.group(6).lower() == "minecraft":  # the mod is made for another Minecraft: get the right build of it
            needs(m.group(2), m.group(1), m.group(3), "*", "fabric", m.group(1))
        elif m.group(6).lower() not in SKIP_DEPS:
            needs(m.group(6), m.group(5), m.group(7).strip(), _fabric_pred(m.group(4)), "fabric", m.group(1), m.group(2))
    for m in re.finditer(r"Mod '([^']+)' \(([^)]+)\) (\S+) is incompatible with (.+?) of (?:mod )?'([^']+)' \(([^)]+)\), "
                         r"but only the incompatible version is present: ([^!\n]+)", text):
        a, b = find(m.group(2), m.group(1)), find(m.group(6), m.group(5))
        if a and b:
            spec = m.group(4)
            add({"type": "conflict", "file": a["file"], "mod": a["name"], "mod_id": a["id"], "on": b["id"], "on_name": b["name"],
                 "on_file": b["file"], "have": m.group(7).strip(), "want": "*" if spec.startswith("any") else _fabric_pred(spec),
                 "style": "fabric", "message": f"{a['name']} doesn't work with {b['name']} {_show(m.group(7).strip())}."})
    # NeoForge / Forge
    for m in re.finditer(r"Mod ID: '([^']+)', Requested by: '([^']+)', Expected range: '([^']+)', Actual version: '([^']+)'", text):
        dep, by, rng, actual = m.groups()
        if dep.lower() in SKIP_DEPS:
            continue
        by_name = (find(by) or {}).get("name", by)
        if "MISSING" in actual.upper():
            missing(dep, by_name)
        else:
            needs(dep, "", actual, rng, "maven", by_name, by)
    return out


ROLLBACK_DAYS = 14


def _rollback_candidates(rec, culprits, folder):
    """Mods the crash points at that ModHub updated in this instance in the last two weeks."""
    if not rec.get("changes_at") or not culprits:
        return []
    try:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(rec["changes_at"].replace("Z", "+00:00"))
    except Exception:
        return []
    if age.days > ROLLBACK_DAYS:
        return []
    try:
        manifest = json.loads((folder / MANIFEST_NAME).read_text("utf-8"))
    except Exception:
        manifest = {}
    by_file = {v: k for k, v in manifest.items()}
    changed = {c.get("key"): c for c in rec.get("last_changes") or [] if c.get("key") and c.get("from")}
    out = []
    for c in culprits:
        key = by_file.get(c["file"])
        if key in changed and key.startswith("modrinth:"):
            out.append((c, key, changed[key]))
    return out


def rollback_bad_updates(job, rec, culprits, folder):
    """A mod crashed the game right after it was updated: put back the version that worked, and hold it there
    until the mod releases something newer than the one that crashed."""
    done = []
    cands = _rollback_candidates(rec, culprits, folder)
    if not cands:
        return done
    mpath = folder / MANIFEST_NAME
    manifest = json.loads(mpath.read_text("utf-8"))
    loaders = search_loaders(rec["loader"])
    gv = rec["version"]
    for c, key, ch in cands:
        pid = key.split(":", 1)[1]
        job.log(f"{c['name']} was updated recently and crashed the game. Putting back the version you had...")
        try:
            vs = http_json("GET", f"{MODRINTH}/project/{pid}/version?" +
                           q({"loaders": json.dumps(loaders), "game_versions": json.dumps([gv])})) or []
        except Exception:
            continue
        vs.sort(key=lambda v: v.get("date_published", ""), reverse=True)
        cur = next((v for v in vs if any(f.get("filename") == c["file"] for f in v.get("files") or [])), None)
        if not cur:
            continue
        stem = lambda v: re.sub(r"\.(jar|zip)$", "", (mr_primary_file(v) or {}).get("filename", ""))
        prev = next((v for v in vs if v is not cur and (v.get("version_number") == ch["from"] or stem(v) == ch["from"])), None) \
            or next((v for v in vs if v.get("date_published", "") < cur.get("date_published", "")), None)
        f = prev and mr_primary_file(prev)
        if not f:
            continue
        try:
            download(f["url"], folder / f["filename"], (f.get("hashes") or {}).get("sha1"))
        except Exception:
            continue
        if f["filename"] != c["file"]:
            (folder / c["file"]).unlink(missing_ok=True)
        manifest[key] = f["filename"]
        mpath.write_text(json.dumps(manifest, indent=2), "utf-8")
        with CFG_LOCK:
            CFG.setdefault("pins", {})[f"{pid}|{gv}|{rec['loader']}"] = {
                "until": prev.get("date_published", ""), "partner": pid, "partner_date": cur.get("date_published", ""),
                "why": f"{c['name']} {cur.get('version_number', '')} crashed the game"}
            save_config(CFG)
        fix = (f"{c['name']} crashed the game after updating to {_show(cur.get('version_number'))}, so ModHub put back "
               f"{_show(prev.get('version_number'))}, the version that worked. It'll update again when {c['name']} releases a fix.")
        job.log(f"  fixed: {fix}")
        job.changes.append(c["name"])
        done.append(fix)
    return done


def autofix_mods_job(job, iid, text):
    """Carry out what the game's error asked for, then check the whole instance."""
    with CFG_LOCK:
        rec = next((dict(r) for r in CFG.get("installs", []) if r["id"] == iid), None)
    if not rec or not rec.get("path"):
        raise UserError("ModHub can't change that instance.")
    folder = Path(rec["path"])
    actions = parse_mod_errors(text, folder)
    done = []
    # a mod that crashed the game right after an update goes back to the version that worked
    d = diagnose_crash(text, folder)
    if d["kind"] != "clash":
        done += rollback_bad_updates(job, rec, d.get("culprits") or [], folder)
    problems = [a for a in actions if a["type"] != "remove"]
    if problems:
        job.log("Doing what the game asked for...")
        problems = fix_problems(job, folder, problems, rec["version"], rec["loader"], managed=True)
    # turning a mod off is the last resort: only if moving versions didn't already sort it out
    sorted_ids = {(x or "").lower() for p in problems if p.get("status") == "fixed" for x in (p.get("mod_id"), p.get("on"))}
    for a in [a for a in actions if a["type"] == "remove"]:
        if (a.get("on") or "").lower() in sorted_ids or not (folder / a["file"]).exists():
            continue
        still_wrong = any(a["on"].lower() in (k[1], k[2]) for k in _problem_keys(check_mods(folder, rec["version"], rec["loader"])))
        if problems and not still_wrong:
            continue  # the version fixes already sorted it out
        try:
            turn_off_mod(iid, a["file"])
            done.append(f"Turned off {a['on_name']}, which doesn't work with your other mods.")
            job.log(f"  turned off {a['on_name']}")
        except UserError:
            pass
    more = check_and_fix(job, folder, rec["version"], rec["loader"], managed=True)
    for p in problems + more:
        if p.get("status") == "fixed" and p.get("fix") and p["fix"] not in done:
            done.append(p["fix"])
    still, seen = [], set()
    for p in more + problems:  # what's left: from the full check, and anything the game asked for that couldn't be done
        if p.get("status") == "open" and p.get("message") and p["message"] not in seen:
            seen.add(p["message"])
            still.append(p)
    return {"fixed": done, "still": still, "install_id": iid, "instance": rec["name"]}


def start_autofix(iid, text):
    """Fix a crashed instance in the background and record how it went on the crash."""
    def set_fix(info):
        with CFG_LOCK:
            for c in CFG.get("crashes", []):
                if c["install_id"] == iid:
                    c["autofix"] = info
            save_config(CFG)

    def runner(job):
        set_fix({"status": "fixing"})
        try:
            res = autofix_mods_job(job, iid, text)
        except Exception as e:
            traceback.print_exc()
            set_fix({"status": "failed", "error": str(e)[:300]})
            raise
        status = "fixed" if res["fixed"] and not res["still"] else "partly" if res["fixed"] else "failed"
        set_fix({"status": status, "fixed": res["fixed"],
                 "still": [{"message": p["message"], "file": p.get("file"), "mod": p.get("mod")} for p in res["still"]]})
        return res
    return start_job(runner)


def minecraft_running():
    """Is the game open? (Then ModHub leaves its files alone.)"""
    try:
        if platform.system() == "Windows":
            out = subprocess.run(["tasklist", "/V", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                                 creationflags=0x08000000, timeout=20).stdout.lower()
            return any(("javaw.exe" in l or "java.exe" in l) and "minecraft" in l for l in out.splitlines())
        out = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True, timeout=20).stdout
        return any("java" in l and ("minecraft" in l.lower() or "net.fabricmc" in l) for l in out.splitlines())
    except Exception:
        return False


def _folder_sig(folder: Path):
    try:
        return hashlib.sha1(json.dumps(sorted((f.name, f.stat().st_size, int(f.stat().st_mtime))
                                              for f in folder.iterdir() if f.suffix.lower() == ".jar")).encode()).hexdigest()
    except OSError:
        return None


PRECHECK_SECONDS = 90
PRECHECK_FIRST = 30


def precheck_watch():
    """When an instance's mods change (even outside ModHub), check and fix them before the game is started."""
    time.sleep(PRECHECK_FIRST)
    while True:
        try:
            with CFG_LOCK:
                recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
                auto = CFG.get("autofix_mods", True)
            busy = any(not j.done for j in list(JOBS.values()))
            if auto and recs and not busy and not minecraft_running():
                for r in recs:
                    folder = Path(r["path"])
                    sig = _folder_sig(folder) if folder.is_dir() else None
                    if not sig or sig == r.get("checked_sig"):
                        continue
                    if r.get("checked_sig") is None:  # first time ModHub sees it: just remember, the install already checked it
                        _set_checked(r["id"], sig)
                        continue
                    job = start_job(lambda job, rid=r["id"]: precheck_instance(job, rid))
                    while not JOBS[job].done:
                        time.sleep(1)
        except Exception:
            traceback.print_exc()
        time.sleep(PRECHECK_SECONDS)


def _set_checked(iid, sig):
    with CFG_LOCK:
        for x in CFG.get("installs", []):
            if x["id"] == iid:
                x["checked_sig"] = sig
        save_config(CFG)


def precheck_instance(job, iid):
    with CFG_LOCK:
        rec = next((dict(r) for r in CFG.get("installs", []) if r["id"] == iid), None)
    if not rec:
        return {}
    folder = Path(rec["path"])
    job.log(f"{rec['name']}'s mods changed. Checking them before you play...")
    probs = check_and_fix(job, folder, rec["version"], rec["loader"], managed=True)
    _set_checked(iid, _folder_sig(folder))
    fixed = [p["fix"] for p in probs if p.get("status") == "fixed" and p.get("fix")]
    still = [{"message": p["message"], "file": p.get("file"), "mod": p.get("mod")} for p in probs if p.get("status") == "open"]
    if fixed or still:
        entry = {"install_id": iid, "instance": rec["name"], "version": rec["version"], "loader": rec["loader"], "file": "",
                 "at": now_iso(), "kind": "precheck", "title": "Some mods wouldn't have worked together", "fix_check": True,
                 "explain": "", "culprits": [],
                 "autofix": {"status": "fixed" if not still else "partly" if fixed else "failed", "fixed": fixed, "still": still}}
        with CFG_LOCK:
            CFG["crashes"] = [c for c in CFG.get("crashes", []) if c["install_id"] != iid] + [entry]
            save_config(CFG)
    return {"fixed": fixed, "still": still}


def _newest_crash_file(game_dir: Path, after: float):
    """The newest crash report, or the game log if the last run ended in an error."""
    cands = []
    cr = game_dir / "crash-reports"
    if cr.is_dir():
        cands += [f for f in cr.glob("crash-*.txt")]
    log = game_dir / "logs" / "latest.log"
    if log.exists():
        cands.append(log)
    for f in sorted(cands, key=lambda f: f.stat().st_mtime, reverse=True):
        if f.stat().st_mtime <= after:
            return None
        try:
            text = f.read_text("utf-8", "replace")
        except OSError:
            continue
        if f.name == "latest.log":
            tail = text[-60000:]
            if not any(m in tail for m in CRASH_MARKERS):
                continue
            text = tail
        return f, text[:200000]
    return None


def _iso_to_ts(iso):
    try:
        return datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except Exception:
        return 0


def scan_crashes():
    with CFG_LOCK:
        recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
    new = []
    for r in recs:
        mods_dir = Path(r["path"])
        game_dir = mods_dir.parent
        seen = max(r.get("crash_seen", 0), _iso_to_ts(r.get("updated") or r.get("installed") or ""))
        got = _newest_crash_file(game_dir, seen)
        if not got:
            continue
        f, text = got
        d = diagnose_crash(text, mods_dir)
        crash = {"install_id": r["id"], "instance": r["name"], "version": r["version"], "loader": r["loader"],
                 "file": str(f), "at": datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                 **d}
        OPENABLE.add(str(f))
        new.append(crash)
        with CFG_LOCK:
            for x in CFG.get("installs", []):
                if x["id"] == r["id"]:
                    x["crash_seen"] = f.stat().st_mtime
            CFG["crashes"] = [c for c in CFG.get("crashes", []) if c["install_id"] != r["id"]] + [crash]
            auto = CFG.get("autofix_mods", True)
            save_config(CFG)
        if auto and (d["kind"] == "clash" or (d["kind"] == "mod" and _rollback_candidates(r, d.get("culprits") or [], mods_dir))):
            # "Incompatible mods found!", or a mod that crashed right after an update: fix it without being asked
            crash["autofix"] = {"status": "fixing"}
            start_autofix(r["id"], text)
    return new


def crash_watch():
    time.sleep(20)
    while True:
        try:
            scan_crashes()
        except Exception:
            traceback.print_exc()
        time.sleep(CRASH_SCAN_SECONDS)


def crash_excerpt(path):
    """The part of a crash report worth sending to someone for help."""
    try:
        text = Path(path).read_text("utf-8", "replace")
    except OSError:
        raise UserError("The crash report is gone.")
    if Path(path).name == "latest.log":
        lines = text.splitlines()
        hit = next((i for i in range(len(lines) - 1, -1, -1) if any(m in lines[i] for m in CRASH_MARKERS)), max(0, len(lines) - 80))
        text = "\n".join(lines[max(0, hit - 30):hit + 90])
    else:
        text = text[:12000]
    return text


# =========================================================================== #
# Performance boost: a trusted set of performance mods
# =========================================================================== #
PERF_MODS = [
    ("sodium", "Much faster graphics. Often doubles your FPS."),
    ("embeddium", "Faster graphics for Forge, based on Sodium."),
    ("lithium", "Faster game logic, so less lag from mobs, redstone and farms."),
    ("ferrite-core", "Uses noticeably less memory (RAM)."),
    ("entityculling", "Skips drawing mobs and block entities you can't see."),
    ("immediatelyfast", "Draws text, maps and the HUD faster."),
    ("modernfix", "Faster loading and lower memory use."),
    ("dynamic-fps", "Lowers FPS when the game is in the background, to save power."),
]
_PERF_CACHE = {}


def perf_list(loader, gv=None):
    loader = loader if loader in LOADERS else "fabric"
    ok_loaders = {"quilt": {"quilt", "fabric"}}.get(loader, {loader})
    with CFG_LOCK:
        have = {str(f["id"]) for f in CFG["favorites"] if f.get("source") == "modrinth"}
    out = []
    for slug, why in PERF_MODS:
        if slug not in _PERF_CACHE:
            try:
                _PERF_CACHE[slug] = http_json("GET", f"{MODRINTH}/project/{slug}")
            except Exception:
                _PERF_CACHE[slug] = None
        pr = _PERF_CACHE[slug]
        if not pr:
            continue
        loaders = set(pr.get("loaders") or [])
        if slug == "embeddium" and loader != "forge":
            continue  # Sodium covers the other loaders
        reason = None
        if not loaders & ok_loaders:
            reason = f"not made for {LOADER_NAMES_PY[loader]}"
        elif gv and gv not in (pr.get("game_versions") or []):
            reason = f"not out for {gv} yet"
        fav = mr_fav(pr)
        out.append({**fav, "why": why, "available": reason is None, "reason": reason,
                    "in_library": pr["id"] in have})
    return out


def perf_add(ids):
    added = []
    with CFG_LOCK:
        have = {str(f["id"]) for f in CFG["favorites"] if f.get("source") == "modrinth"}
        for pr in _PERF_CACHE.values():
            if pr and pr["id"] in ids and pr["id"] not in have:
                fav = mr_fav(pr)
                CFG["favorites"].append({k: fav.get(k) for k in ("source", "id", "slug", "name", "icon", "desc", "url", "kind")})
                added.append(fav["name"])
        save_config(CFG)
    return added


# =========================================================================== #
# Bring my settings along: video settings, keybinds, servers and mod configs
# =========================================================================== #
SETTINGS_FILES = {"options.txt": "video settings and keybinds", "optionsof.txt": "OptiFine settings",
                  "optionsshaders.txt": "shader settings", "servers.dat": "server list"}
SETTINGS_DIRS = ("config",)


def settings_sources(cfg):
    """Instances you've played that have settings worth copying, most recently played first."""
    seen, out = set(), []

    def add(game_dir, name, launcher):
        g = Path(game_dir)
        try:
            key = str(g.resolve()).lower()
        except OSError:
            return
        if key in seen or not (g / "options.txt").exists():
            return
        seen.add(key)
        out.append({"path": str(g), "name": name, "launcher": launcher,
                    "played": (g / "options.txt").stat().st_mtime})
    for f in find_mod_folders(cfg):
        add(Path(f["path"]).parent, f["name"], f["launcher"])
    for r in cfg.get("installs", []):
        if r.get("path"):
            add(Path(r["path"]).parent, r["name"], r.get("launcher_name", ""))
    add(launcher_path(cfg, "official"), "Default (.minecraft)", "Minecraft Launcher")
    out.sort(key=lambda x: x["played"], reverse=True)
    return out[:20]


def copy_settings(src: Path, dst: Path, log=print):
    """Copy settings into a new instance. Never overwrites settings that are already there."""
    if not src.is_dir():
        raise UserError("The instance to copy settings from isn't there any more.")
    try:
        if src.resolve() == dst.resolve():
            return []
    except OSError:
        pass
    dst.mkdir(parents=True, exist_ok=True)
    brought = []
    for name, label in SETTINGS_FILES.items():
        f = src / name
        if f.is_file() and not (dst / name).exists():
            shutil.copy2(f, dst / name)
            brought.append(label)
    for d in SETTINGS_DIRS:
        sd = src / d
        if not sd.is_dir():
            continue
        n = 0
        for f in sd.rglob("*"):
            if not f.is_file() or f.stat().st_size > 20_000_000:
                continue
            target = dst / d / f.relative_to(sd)
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            n += 1
        if n:
            brought.append(f"{n} mod setting {'file' if n == 1 else 'files'}")
    if brought:
        log("Brought along: " + ", ".join(brought))
    return brought


# =========================================================================== #
# Back up and move your library
# =========================================================================== #
BACKUP_MARKER = "modhub-backup.json"


# =========================================================================== #
# 4.0: mod updates in one place
# =========================================================================== #
MOD_UPDATES_SECONDS = 6 * 60 * 60


def _instance_entries(rec):
    """Every Modrinth file ModHub put in this instance: (kind, key, file name, version it installed)."""
    mods_dir = Path(rec["path"])
    out = []
    for kind, folder in (("mod", mods_dir), ("resourcepack", mods_dir.parent / "resourcepacks"), ("shader", mods_dir.parent / "shaderpacks")):
        try:
            manifest = json.loads((folder / MANIFEST_NAME).read_text("utf-8"))
        except Exception:
            continue
        try:
            versions = json.loads((folder / VERSIONS_NAME).read_text("utf-8"))
        except Exception:
            versions = {}
        for key, fname in (manifest or {}).items():
            if isinstance(key, str) and key.startswith("modrinth:") and isinstance(fname, str) and (folder / fname).exists():
                out.append((kind, key, fname, versions.get(key, "")))
    return out


def check_mod_updates(job=None):
    """Look up the newest version of every mod in every instance ModHub installed, without changing anything."""
    from concurrent.futures import ThreadPoolExecutor
    with CFG_LOCK:
        recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
        pins = dict(CFG.get("pins") or {})
        names = {f"{f['source']}:{f['id']}": f for lo in CFG["loadouts"].values() for f in lo["favorites"]}
    wanted, rows = {}, []
    for rec in recs:
        if not Path(rec["path"]).is_dir():
            continue
        off = set(rec.get("disabled") or [])
        for kind, key, fname, ver in _instance_entries(rec):
            if key in off:
                continue
            pid = key.split(":", 1)[1]
            loaders = watch_loaders(kind, rec["loader"])
            lk = (pid, tuple(loaders), rec["version"], json.dumps(pins.get(f"{pid}|{rec['version']}|{rec['loader']}")) if kind == "mod" else "null")
            wanted[lk] = None
            rows.append((rec, kind, key, fname, ver, lk))
    if job:
        job.log(f"Checking {len(wanted)} mods across {len(recs)} instances...")

    def look(lk):
        pid, loaders, gv, since = lk
        try:
            return lk, mr_latest_for(pid, list(loaders), gv, since=json.loads(since))
        except Exception:
            return lk, None
    with ThreadPoolExecutor(max_workers=8) as pool:
        for n, (lk, v) in enumerate(pool.map(look, list(wanted)), 1):
            wanted[lk] = v
            if job:
                job.progress = .05 + .85 * n / max(len(wanted), 1)
    items, unknown = [], []
    for rec, kind, key, fname, ver, lk in rows:
        v = wanted.get(lk)
        f = v and mr_primary_file(v)
        if not f or f["filename"] == fname:
            continue
        fav = names.get(key) or {}
        items.append({"instance": rec["id"], "instance_name": rec["name"], "version": rec["version"], "loader": rec["loader"],
                      "key": key, "kind": kind, "name": fav.get("name") or "", "icon": fav.get("icon") or "", "url": fav.get("url") or "",
                      "from": ver or re.sub(r"\.(jar|zip)$", "", fname), "to": v.get("version_number", ""),
                      "date": (v.get("date_published") or "")[:10], "changelog": (v.get("changelog") or "")[:1500]})
        if not fav.get("name"):
            unknown.append(key.split(":", 1)[1])
    if unknown:  # dependencies we only know by id
        try:
            for pid, pr in mr_projects(sorted(set(unknown))).items():
                fav = mr_fav(pr)
                for it in items:
                    if it["key"] == f"modrinth:{pid}" and not it["name"]:
                        it.update(name=fav["name"], icon=fav["icon"], url=fav["url"])
        except Exception:
            pass
    for it in items:
        it["name"] = it["name"] or it["key"].split(":", 1)[1]
    result = {"at": now_iso(), "items": items, "instances": len(recs)}
    with CFG_LOCK:
        CFG["mod_updates"] = result
        save_config(CFG)
    return result


def mod_updates_job(job):
    return check_mod_updates(job)


def apply_mod_updates_job(job, iids=None):
    with CFG_LOCK:
        waiting = sorted({u["instance"] for u in (CFG.get("mod_updates") or {}).get("items", [])})
        recs = [r for r in CFG.get("installs", []) if r["id"] in (iids or waiting) and not r.get("export")]
    if not recs:
        raise UserError("Everything is already up to date.")
    summary = []
    for n, rec in enumerate(recs, 1):
        job.log(f"--- {rec['name']} ({n} of {len(recs)})")
        try:
            res = install_job(job, install_request(rec), remember=False)
            summary.append({"name": rec["name"], "install_id": rec["id"], "updates": res.get("updates") or [],
                            "problems": res.get("problems") or []})
        except UserError as e:
            summary.append({"name": rec["name"], "error": str(e)})
    return {"summary": summary, "mod_updates": CFG.get("mod_updates")}


def mod_updates_watch():
    time.sleep(120)
    while True:
        try:
            with CFG_LOCK:
                last = (CFG.get("mod_updates") or {}).get("at")
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() if last else 1e9
            if age >= MOD_UPDATES_SECONDS - 60 and not any(not j.done for j in JOBS.values()):
                check_mod_updates()
        except Exception:
            traceback.print_exc()
        time.sleep(30 * 60)


# =========================================================================== #
# 4.0: sharing modpacks (share codes, .modhub files and Modrinth .mrpack files)
# =========================================================================== #
SHARE_PREFIX = "MH1-"
SHARE_KINDS = {"mod": "m", "resourcepack": "r", "shader": "s"}
SHARE_KINDS_BACK = {v: k for k, v in SHARE_KINDS.items()}
SHARE_PENDING = {}
MRPACK_LOADERS = {"fabric": "fabric-loader", "quilt": "quilt-loader", "forge": "forge", "neoforge": "neoforge"}


def _loadout(lid):
    with CFG_LOCK:
        lid = lid if lid in CFG["loadouts"] else CFG["active_loadout"]
        lo = json.loads(json.dumps(CFG["loadouts"][lid]))
    return lid, lo


def _pack_data(lo):
    mr = [f for f in lo["favorites"] if f.get("source") == "modrinth"]
    return {"n": lo["name"], "m": [SHARE_KINDS.get(f.get("kind") or "mod", "m") + str(f["id"]) for f in mr]}


def _pack_items(data):
    items = []
    for x in (data.get("m") or [])[:500] if isinstance(data, dict) else []:
        if isinstance(x, str) and len(x) > 1 and x[0] in SHARE_KINDS_BACK and re.fullmatch(r"[A-Za-z0-9]{2,32}", x[1:]):
            items.append({"id": x[1:], "kind": SHARE_KINDS_BACK[x[0]]})
    return items


def share_code(lid=None):
    import base64, zlib
    _, lo = _loadout(lid)
    mr = [f for f in lo["favorites"] if f.get("source") == "modrinth"]
    if not mr:
        raise UserError(f"\"{lo['name']}\" has no Modrinth mods to share yet. Files you added yourself can't go in a share code.")
    data = json.dumps(_pack_data(lo), separators=(",", ":"))
    code = SHARE_PREFIX + base64.urlsafe_b64encode(zlib.compress(data.encode(), 9)).decode().rstrip("=")
    OWN_CODES.add(code)
    return {"code": code, "name": lo["name"], "count": len(mr), "own": len(lo["favorites"]) - len(mr)}


def decode_share(text):
    import base64, zlib
    lm = re.search(re.escape(LIVE_PREFIX) + r"([A-Za-z0-9]{10})", text or "")
    if lm:
        return live_fetch_pack(lm.group(1))
    m = re.search(re.escape(SHARE_PREFIX) + r"([A-Za-z0-9_-]{8,20000})", text or "")
    if not m:
        raise UserError("That doesn't look like a ModHub share code. They start with MH1-.")
    raw = m.group(1)
    try:
        packed = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
        d = zlib.decompressobj()
        data = json.loads(d.decompress(packed, 200_000).decode())
    except Exception:
        raise UserError("That share code is damaged. Ask for it again, and copy all of it.")
    items = _pack_items(data)
    if not items:
        raise UserError("That share code has no mods in it.")
    return {"name": str(data.get("n") or "Shared modpack")[:40], "items": items, "own_files": []}


def _pack_preview(pack):
    found = mr_projects([i["id"] for i in pack["items"]])
    favs = []
    for it in pack["items"]:
        p = found.get(it["id"]) or next((x for x in found.values() if x.get("slug") == it["id"]), None)
        if p:
            favs.append(mr_fav(p))
    token = uuid.uuid4().hex
    SHARE_PENDING[token] = {"name": pack["name"], "favorites": favs, "own_files": pack.get("own_files", []), "at": time.time(),
                            "live": pack.get("live"), "ids": [i["id"] for i in pack["items"]]}
    for k in [k for k, v in SHARE_PENDING.items() if time.time() - v["at"] > 3600]:
        SHARE_PENDING.pop(k, None)
    return {"token": token, "name": pack["name"], "items": favs, "missing": len(pack["items"]) - len(favs),
            "own": [Path(x).name for x in pack.get("own_files", [])], "live": bool(pack.get("live"))}


def share_preview_code(code):
    return _pack_preview(decode_share(code))


def read_mrpack(path):
    """A Modrinth modpack: find each file on Modrinth by its hash; keep any extra files it carries."""
    with zipfile.ZipFile(path) as z:
        info = z.getinfo("modrinth.index.json")
        if info.file_size > 5_000_000:
            raise UserError("That modpack's list is too big.")
        index = json.loads(z.read(info))
        hashes = []
        for f in (index.get("files") or [])[:1000]:
            h = (f.get("hashes") or {}).get("sha1")
            if isinstance(h, str) and re.fullmatch(r"[0-9a-fA-F]{40}", h) and str(f.get("path", "")).startswith(("mods/", "resourcepacks/", "shaderpacks/")):
                hashes.append(h.lower())
        found = http_json("POST", f"{MODRINTH}/version_files", {"hashes": hashes, "algorithm": "sha1"}) if hashes else {}
        items, seen = [], set()
        for h in hashes:
            pid = ((found or {}).get(h) or {}).get("project_id")
            if pid and pid not in seen:
                seen.add(pid)
                items.append({"id": pid, "kind": "mod"})
        own = []
        tmpdir = Path(tempfile.mkdtemp(prefix="share-", dir=DATA_DIR))
        total = 0
        for zi in z.infolist()[:2000]:
            parts = zi.filename.split("/")
            if len(parts) == 3 and parts[0] in ("overrides", "client-overrides") and parts[1] in ("mods", "resourcepacks", "shaderpacks") \
                    and parts[2].lower().endswith((".jar", ".zip")) and not zi.is_dir():
                total += zi.file_size
                if total > 300_000_000:
                    break
                try:
                    name = safe_filename(parts[2])
                except UserError:
                    continue
                out = tmpdir / name
                with z.open(zi) as src, open(out, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                own.append(str(out))
    missing = len(hashes) - len(seen)
    name = str(index.get("name") or Path(path).stem)[:40]
    return {"name": name, "items": items, "own_files": own, "unmatched": max(0, missing)}


def share_preview_file(path, filename):
    low = filename.lower()
    if low.endswith(".mrpack"):
        try:
            pack = read_mrpack(path)
        except (zipfile.BadZipFile, KeyError):
            raise UserError(f"{filename} isn't a Modrinth modpack.")
        if not pack["items"] and not pack["own_files"]:
            raise UserError(f"ModHub couldn't find any of {filename}'s mods on Modrinth.")
        prev = _pack_preview(pack) if pack["items"] else {"token": uuid.uuid4().hex, "name": pack["name"], "items": [], "missing": 0,
                                                            "own": [Path(x).name for x in pack["own_files"]]}
        if not pack["items"]:
            SHARE_PENDING[prev["token"]] = {"name": pack["name"], "favorites": [], "own_files": pack["own_files"], "at": time.time()}
        prev["missing"] += pack.get("unmatched", 0)
        return prev
    text = Path(path).read_text("utf-8", errors="replace")[:500_000]
    return share_preview_code(text)


def share_import(token, mode="new", name=None):
    pend = SHARE_PENDING.pop(token, None)
    if not pend:
        raise UserError("That share has expired. Open the code or file again.")
    with CFG_LOCK:
        if mode == "new":
            base = (name or pend["name"] or "Shared modpack").strip()[:40] or "Shared modpack"
            taken = {v["name"].lower() for v in CFG["loadouts"].values()}
            nm, n = base, 2
            while nm.lower() in taken:
                nm, n = f"{base} {n}"[:40], n + 1
            lid = uuid.uuid4().hex[:8]
            CFG["loadouts"][lid] = {"name": nm, "favorites": []}
            if pend.get("live"):
                CFG["loadouts"][lid]["live"] = {"id": pend["live"]["id"], "rev": pend["live"]["rev"], "items": pend.get("ids", []),
                                                "checked": now_iso(), "pack_name": pend["name"]}
            CFG["active_loadout"] = lid
            CFG["favorites"] = CFG["loadouts"][lid]["favorites"]
        have = {f"{f['source']}:{f['id']}" for f in CFG["favorites"]}
        added = 0
        for f in pend["favorites"]:
            if f"modrinth:{f['id']}" not in have:
                CFG["favorites"].append(f)
                added += 1
        target = CFG["loadouts"][CFG["active_loadout"]]["name"]
        save_config(CFG)
    own = 0
    for fp in pend.get("own_files", []):
        p = Path(fp)
        if p.is_file():
            try:
                add_local_file(p, p.name)
                own += 1
            except UserError:
                pass
            finally:
                try:
                    p.unlink()
                except OSError:
                    pass
    return {"added": added, "own": own, "loadout": target, "following": bool(pend.get("live")) and mode == "new", **state()}


def _downloads_dir():
    home = Path.home()
    out = next((d for d in (home / "Downloads", home / "Desktop") if d.is_dir()), EXPORT_DIR)
    out.mkdir(parents=True, exist_ok=True)
    return out


def _unique(folder, stem, ext):
    stem = re.sub(r'[\\/:*?"<>|]+', "", stem).strip() or "ModHub"
    out, n = folder / f"{stem}{ext}", 2
    while out.exists():
        out, n = folder / f"{stem} ({n}){ext}", n + 1
    return out


def share_save_file(lid=None):
    c = share_code(lid)
    lid, _ = _loadout(lid)
    with CFG_LOCK:
        hosted = (CFG.get("live_hosted") or {}).get(lid)
    if hosted:
        c["code"] = LIVE_PREFIX + hosted["id"]
    out = _unique(_downloads_dir(), c["name"], ".modhub")
    out.write_text(json.dumps({"format": "modhub-pack", "version": 1, "name": c["name"], "code": c["code"],
                               "made_with": f"ModHub {APP_VERSION}"}, indent=2), "utf-8")
    OPENABLE.add(str(out))
    return {"path": str(out), "file": out.name, "where": out.parent.name, "count": c["count"], "own": c["own"]}


def mrpack_job(job, lid, gv, loader):
    gv = (gv or "").strip()
    if not gv or loader not in MRPACK_LOADERS:
        raise UserError("Pick a Minecraft version and a loader.")
    _, lo = _loadout(lid)
    if not lo["favorites"]:
        raise UserError(f"\"{lo['name']}\" is empty.")
    job.log(f"Working out {lo['name']} for Minecraft {gv} ({loader})...")
    with CFG_LOCK:
        ports = dict(CFG.get("ports") or {})
    items = resolve(job, lo["favorites"], gv, loader, ports)
    ready = [i for i in items if i["status"] == "ready"]
    if not ready:
        raise UserError(f"Nothing in \"{lo['name']}\" is out for {gv} yet.")
    lv = loader_version(loader, gv)
    files, extra = [], []
    for it in ready:
        f = it["file"]
        folder = {"resourcepack": "resourcepacks", "shader": "shaderpacks"}.get(it.get("kind"), "mods")
        if f.get("local"):
            extra.append((Path(f["local"]), f"overrides/{folder}/{f['filename']}"))
        elif f.get("sha1") and f.get("sha512"):
            files.append({"path": f"{folder}/{f['filename']}", "hashes": {"sha1": f["sha1"], "sha512": f["sha512"]},
                          "env": {"client": "required", "server": "required"}, "downloads": [f["url"]], "fileSize": int(f.get("size") or 0)})
        else:
            it["notes"].append("left out: Modrinth didn't give its checksums")
    index = {"formatVersion": 1, "game": "minecraft", "versionId": "1.0", "name": lo["name"],
             "summary": f"Made with ModHub {APP_VERSION}", "files": files,
             "dependencies": {"minecraft": gv, MRPACK_LOADERS[loader]: lv}}
    out = _unique(_downloads_dir(), f"{lo['name']} {gv}", ".mrpack")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("modrinth.index.json", json.dumps(index, indent=2))
        for src, arc in extra:
            if src.is_file():
                z.write(src, arc)
    OPENABLE.add(str(out))
    job.log(f"Saved {out.name}")
    return {"path": str(out), "file": out.name, "where": out.parent.name, "count": len(files) + len(extra),
            "left_out": [{"name": i["name"], "status": i["status"]} for i in items if i["status"] != "ready" and i.get("favorite")]}


# =========================================================================== #
# 4.3 beta: instance tools - why a mod is here, time machine; storage; popular mods
# =========================================================================== #
BETA_BUILD = False  # the beta channel's copy turns this on
FEATURES = ({"why", "tm", "storage", "popular"} if BETA_BUILD else set()) | {"sounds", "packmotion", "covers", "modport", "quickstart", "windowhere"}


def _feature(name):
    if name not in FEATURES:
        raise UserError("That's only in the beta for now.")


def _openable_installs(recs):
    """Instances' folders stay openable after ModHub restarts (Show folder)."""
    for r in recs:
        if r.get("open"):
            OPENABLE.add(str(r["open"]))
    return recs


def _rec(iid):
    with CFG_LOCK:
        rec = next((dict(r) for r in CFG.get("installs", []) if r["id"] == iid), None)
    if not rec or not rec.get("path") or rec.get("export"):
        raise UserError("ModHub can't look inside that instance.")
    if not Path(rec["path"]).is_dir():
        raise UserError("That instance's folder isn't there any more.")
    return rec


# ---------------------------------------------------------------- why is this here
def instance_mods(iid):
    rec = _rec(iid)
    folder = Path(rec["path"])
    try:
        manifest = json.loads((folder / MANIFEST_NAME).read_text("utf-8"))
    except Exception:
        manifest = {}
    by_file = {v: k for k, v in manifest.items()}
    with CFG_LOCK:
        lo = CFG["loadouts"].get(rec.get("loadout") or "") or {}
        favs = {f"{f['source']}:{f['id']}" for f in lo.get("favorites", [])} or \
               {f"{f['source']}:{f['id']}" for x in CFG["loadouts"].values() for f in x["favorites"]}
        names = {f"{f['source']}:{f['id']}": f for x in CFG["loadouts"].values() for f in x["favorites"]}
    mods = []
    for j in sorted(list(folder.glob("*.jar")) + list(folder.glob("*.jar.disabled")), key=lambda p: p.name.lower()):
        on = j.suffix == ".jar"
        meta = jar_meta(j)
        key = by_file.get(j.name) or by_file.get(j.name[:-9] if not on else "")
        fav = names.get(key or "") or {}
        source = "library" if key in favs else "dependency" if key else "hand"
        mods.append({"file": j.name, "on": on, "id": meta["main"] or j.stem, "provides": list(meta["ids"]),
                     "name": fav.get("name") or meta.get("name") or j.stem, "icon": fav.get("icon", ""), "version": meta["version"],
                     "source": source, "size": j.stat().st_size,
                     "needs": sorted({d["on"] for d in meta["deps"] if d["type"] == "requires" and d["on"] not in SKIP_DEPS and d["on"] != "minecraft"})})
    provider = {}
    for m in mods:
        for pid in [m["id"], *m["provides"]]:
            provider.setdefault(pid, m["file"])
    for m in mods:
        m["needs_files"] = [provider[n] for n in m["needs"] if n in provider and provider[n] != m["file"]]
    for m in mods:
        m["needed_by"] = [o["file"] for o in mods if o["on"] and m["file"] in o["needs_files"]]
        m["unneeded"] = m["source"] == "dependency" and m["on"] and not m["needed_by"]
    return {"mods": mods, "instance": rec["name"]}


# ---------------------------------------------------------------- time machine
TM_DIR = DATA_DIR / "timemachine"
TM_KEEP = 30
TM_SECONDS = 45
TM_FIRST = 40
HASH_CACHE = {}
TM_LOCK = threading.Lock()


def _sha1_file(p):
    st = p.stat()
    k = (str(p), st.st_size, int(st.st_mtime))
    if k not in HASH_CACHE:
        h = hashlib.sha1()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        HASH_CACHE[k] = h.hexdigest()
    return HASH_CACHE[k]


def _tm_path(iid):
    return TM_DIR / f"{re.sub(r'[^A-Za-z0-9_-]', '', iid)}.json"


def _tm_load(iid):
    try:
        return json.loads(_tm_path(iid).read_text("utf-8"))
    except Exception:
        return []


def _tm_state(folder):
    files = {}
    for p in folder.iterdir():
        if p.is_file() and (p.name.endswith(".jar") or p.name.endswith(".jar.disabled")):
            files[p.name] = {"sha1": _sha1_file(p), "size": p.stat().st_size}
    return files


def _tm_describe(prev, cur, folder):
    """'Added Create; updated Sodium 0.9.1 → 0.9.3; turned off Old HUD' from two snapshots."""
    def ids(files):
        out = {}
        for name in files:
            blob = TM_DIR / "blobs" / files[name]["sha1"]
            src = folder / name if (folder / name).exists() else blob
            meta = jar_meta(src) if src.exists() else {"main": None, "name": name, "version": ""}
            out[meta["main"] or name] = (name, meta.get("name") or name, meta.get("version") or "")
        return out
    a, b = ids(prev), ids(cur)
    added = [b[k][1] for k in b if k not in a]
    removed = [a[k][1] for k in a if k not in b]
    updated, off, on = [], [], []
    for k in set(a) & set(b):
        (fa, _, va), (fb, nb, vb) = a[k], b[k]
        if fa == fb:
            continue
        if fa.endswith(".disabled") != fb.endswith(".disabled"):
            (off if fb.endswith(".disabled") else on).append(nb)
        elif prev[fa]["sha1"] != cur[fb]["sha1"]:
            updated.append(f"{nb} {_show(va)} → {_show(vb)}" if va and vb and va != vb else nb)
    parts = []
    for word, xs in (("Added", added), ("Updated", updated), ("Removed", removed), ("Turned off", off), ("Turned on", on)):
        if xs:
            parts.append(f"{word} {', '.join(xs[:4])}{f' and {len(xs) - 4} more' if len(xs) > 4 else ''}")
    return "; ".join(parts) or "Small changes"


def tm_snapshot(rec, label=None, force=False):
    """Remember this instance's mods as they are now, if they changed since last time."""
    folder = Path(rec["path"])
    if not folder.is_dir():
        return None
    with TM_LOCK:
        snaps = _tm_load(rec["id"])
        cur = _tm_state(folder)
        if snaps and snaps[-1]["files"] == cur and not force:
            return None
        blobs = TM_DIR / "blobs"
        blobs.mkdir(parents=True, exist_ok=True)
        for name, f in cur.items():
            dst = blobs / f["sha1"]
            if not dst.exists():
                try:
                    os.link(folder / name, dst)  # no extra space on the same drive
                except OSError:
                    shutil.copy2(folder / name, dst)
        try:
            manifest = (folder / MANIFEST_NAME).read_text("utf-8")
        except OSError:
            manifest = None
        what = _tm_describe(snaps[-1]["files"], cur, folder) if snaps else "When ModHub started keeping track"
        snap = {"at": now_iso(), "label": label or what, "detail": what if label else "", "files": cur, "manifest": manifest}
        snaps.append(snap)
        dropped = snaps[:-TM_KEEP]
        snaps = snaps[-TM_KEEP:]
        _tm_path(rec["id"]).write_text(json.dumps(snaps), "utf-8")
        if dropped:
            _tm_prune()
        return snap


def _tm_prune():
    keep = set()
    for f in TM_DIR.glob("*.json"):
        try:
            for s in json.loads(f.read_text("utf-8")):
                keep |= {x["sha1"] for x in s["files"].values()}
        except Exception:
            return  # don't delete anything if a timeline can't be read
    for b in (TM_DIR / "blobs").glob("*"):
        if b.name not in keep:
            b.unlink(missing_ok=True)


def tm_view(iid):
    rec = _rec(iid)
    snaps = _tm_load(iid)
    cur = _tm_state(Path(rec["path"]))
    out = []
    for i, s in enumerate(snaps):
        mods = [n for n in s["files"] if n.endswith(".jar")]
        out.append({"at": s["at"], "label": s["label"], "detail": s.get("detail", ""), "mods": len(mods),
                    "off": len(s["files"]) - len(mods), "current": s["files"] == cur})
    return {"snapshots": list(reversed(out)), "instance": rec["name"], "running": minecraft_running()}


def tm_restore_job(job, iid, at):
    rec = _rec(iid)
    if minecraft_running():
        raise UserError("Close Minecraft first, then go back.")
    folder = Path(rec["path"])
    target = next((s for s in _tm_load(iid) if s["at"] == at), None)
    if not target:
        raise UserError("That point in the timeline isn't there any more.")
    when = datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone().strftime("%d %b, %H:%M")
    tm_snapshot(rec, label=f"Before going back to {when}")
    blobs = TM_DIR / "blobs"
    missing = [n for n, f in target["files"].items() if not (blobs / f["sha1"]).exists()]
    if missing:
        raise UserError(f"Some files from then are gone ({', '.join(missing[:3])}), so ModHub can't go back to it.")
    job.log(f"Taking {rec['name']} back to {when}...")
    for p in list(folder.iterdir()):
        if p.is_file() and (p.name.endswith(".jar") or p.name.endswith(".jar.disabled")):
            f = target["files"].get(p.name)
            if not f or _sha1_file(p) != f["sha1"]:
                p.unlink()
    for name, f in target["files"].items():
        if not (folder / name).exists():
            shutil.copy2(blobs / f["sha1"], folder / name)
    if target.get("manifest") is not None:
        (folder / MANIFEST_NAME).write_text(target["manifest"], "utf-8")
    tm_snapshot(rec, label=f"Went back to {when}")
    with CFG_LOCK:  # the pre-play check shouldn't treat this as a surprise change
        for x in CFG.get("installs", []):
            if x["id"] == iid:
                x["checked_sig"] = _folder_sig(folder)
        save_config(CFG)
    job.log("Done")
    return {"instance": rec["name"], "when": when}


def tm_watch():
    """Keep each instance's timeline up to date: a new point whenever its mods change, by ModHub or by hand."""
    time.sleep(TM_FIRST)
    while True:
        try:
            with CFG_LOCK:
                recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
                on = CFG.get("timemachine", True)
            if on:
                for r in recs:
                    try:
                        tm_snapshot(r)
                    except Exception:
                        traceback.print_exc()
        except Exception:
            traceback.print_exc()
        time.sleep(TM_SECONDS)


# ---------------------------------------------------------------- storage
def _size(p):
    total = 0
    try:
        if p.is_file():
            return p.stat().st_size
        for root, _, files in os.walk(p):
            for f in files:
                try:
                    total += os.lstat(os.path.join(root, f)).st_size
                except OSError:
                    pass
    except OSError:
        pass
    return total


def _old_files(folder, days, patterns=("*",)):
    cut = time.time() - days * 86400
    out = []
    if folder.is_dir():
        for pat in patterns:
            for f in folder.glob(pat):
                try:
                    if f.is_file() and f.stat().st_mtime < cut and f.name != "latest.log":
                        out.append(f)
                except OSError:
                    pass
    return out


def _cleanups():
    with CFG_LOCK:
        recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
    logs, temp = [], []
    for r in recs:
        game = Path(r["path"]).parent
        logs += _old_files(game / "logs", 14, ("*.log.gz", "*.log")) + _old_files(game / "crash-reports", 14, ("*.txt",))
        temp += [f for f in Path(r["path"]).glob("*") if f.is_file() and (f.name.endswith(".modhub-trial") or f.suffix == ".tmp")]
    updates = sorted(UPDATES_DIR.glob("*"), key=lambda f: f.stat().st_mtime)[:-1] if UPDATES_DIR.is_dir() else []
    backups = sorted((DATA_DIR / "backups").glob("modhub-*.py"), key=lambda f: f.stat().st_mtime)[:-2] if (DATA_DIR / "backups").is_dir() else []
    return {
        "logs": ("Old game logs and crash reports", "From more than two weeks ago, in every instance.", logs),
        "temp": ("Leftover temporary files", "Half-finished downloads and test files in mods folders.", temp),
        "updates": ("Old ModHub downloads", "Earlier ModHub updates and backups it doesn't need any more.", updates + backups),
    }


def storage_job(job):
    with CFG_LOCK:
        recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
    out = []
    for i, r in enumerate(recs):
        game = Path(r["path"]).parent
        if not game.is_dir():
            continue
        job.log(f"Measuring {r['name']}...")
        parts = {k: _size(game / k) for k in ("mods", "resourcepacks", "shaderpacks", "saves", "screenshots", "logs", "crash-reports")}
        latest = game / "logs" / "latest.log"
        out.append({"id": r["id"], "name": r["name"], "version": r["version"], "path": str(game), "parts": parts,
                    "total": sum(parts.values()), "played": datetime.fromtimestamp(latest.stat().st_mtime, timezone.utc).isoformat() if latest.exists() else ""})
        OPENABLE.add(str(game))
        job.progress = (i + 1) / (len(recs) + 1)
    own = {"Time machine": _size(TM_DIR), "Built packs": _size(EXPORT_DIR), "Updates and backups": _size(UPDATES_DIR) + _size(DATA_DIR / "backups"),
           "Window and icons": _size(DATA_DIR / "window") + _size(DATA_DIR / "webview") + _size(DATA_DIR / "icons")}
    clean = [{"key": k, "label": a, "desc": b, "count": len(fs), "size": sum(f.stat().st_size for f in fs if f.exists())}
             for k, (a, b, fs) in _cleanups().items()]
    out.sort(key=lambda x: -x["total"])
    return {"instances": out, "modhub": own, "cleanups": clean}


def storage_clean(keys):
    freed, n = 0, 0
    for k, (_, _, files) in _cleanups().items():
        if k not in keys:
            continue
        for f in files:
            try:
                s = f.stat().st_size
                f.unlink()
                freed += s
                n += 1
            except OSError:
                pass
    return {"freed": freed, "files": n}


def tm_clear_old(days=30):
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
    with TM_LOCK:
        for f in TM_DIR.glob("*.json"):
            try:
                snaps = json.loads(f.read_text("utf-8"))
            except Exception:
                continue
            kept = [s for s in snaps if s["at"] >= cut] or snaps[-1:]
            f.write_text(json.dumps(kept), "utf-8")
        _tm_prune()


# ---------------------------------------------------------------- popular with ModHub users
POP_CACHE = {}


def pop_count_library():
    """Count each mod in your library once, anonymously: just +1 on that mod's tally. No names, no IDs of you."""
    with CFG_LOCK:
        if CFG.get("pop_share") is False or not LIVE_URL:
            return
        sent = set(CFG.get("pop_sent") or [])
        todo = [str(f["id"]) for x in CFG["loadouts"].values() for f in x["favorites"]
                if f.get("source") == "modrinth" and re.fullmatch(r"[A-Za-z0-9]{2,32}", str(f["id"])) and str(f["id"]) not in sent]
    done = []
    for pid in list(dict.fromkeys(todo))[:25]:
        try:
            req = urllib.request.Request(f"{LIVE_URL}/hit/{LIVE_NS}/pop-{pid}", headers={"User-Agent": USER_AGENT})
            urllib.request.urlopen(req, timeout=15).read(200)
            done.append(pid)
        except Exception:
            break
    if done:
        with CFG_LOCK:
            CFG["pop_sent"] = sorted(set(CFG.get("pop_sent") or []) | set(done))[-2000:]
            save_config(CFG)


def popular_mods(version, loader):
    key = (version, loader)
    hit = POP_CACHE.get(key)
    if hit and time.time() - hit[0] < 6 * 3600:
        return hit[1]
    from concurrent.futures import ThreadPoolExecutor
    cands = mr_search("", loader, 40, "mod", version, "follows") + mr_search("", loader, 20, "mod", version, "newest")
    with CFG_LOCK:
        mine = [f for f in CFG.get("favorites", []) if f.get("source") == "modrinth"]
    by = {}
    for m in cands + mine:
        by.setdefault(str(m["id"]), m)

    def count(pid):
        try:
            req = urllib.request.Request(f"{LIVE_URL}/get/{LIVE_NS}/pop-{pid}", headers={"User-Agent": USER_AGENT})
            return pid, int(json.loads(urllib.request.urlopen(req, timeout=15).read(200)).get("value") or 0)
        except Exception:
            return pid, 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        counts = dict(pool.map(count, list(by)[:72]))
    ranked = sorted([{**by[p], "players": n} for p, n in counts.items() if n > 0], key=lambda m: -m["players"])[:12]
    POP_CACHE[key] = (time.time(), ranked)
    return ranked


def pop_watch():
    time.sleep(70)
    while True:
        try:
            pop_count_library()
        except Exception:
            traceback.print_exc()
        time.sleep(30 * 60)


# =========================================================================== #
# 4.5: keybinds and mod settings that follow you - copy them between instances, and keep them in sync
# =========================================================================== #
KEYSYNC_SECONDS = 30
KEYSYNC_FIRST = 45
KEYSYNC_LOCK = threading.Lock()


def _key_lines(opts):
    """{"key_key.jump": "key.keyboard.space", ...} from an options.txt. Only keybinds, nothing else."""
    out = {}
    try:
        for line in opts.read_text("utf-8", "replace").splitlines():
            if line.startswith("key_") and ":" in line:
                name, _, val = line.partition(":")
                out[name] = val
    except OSError:
        pass
    return out


CONFIG_MAX = 2_000_000  # bigger files in config/ are caches, not settings


def _config_files(game):
    """{"sodium-options.json": sha1, "iris.properties": sha1, ...} for the mod settings in config/."""
    root = game / "config"
    out = {}
    if root.is_dir():
        for f in root.rglob("*"):
            try:
                if f.is_file() and not f.is_symlink() and f.stat().st_size <= CONFIG_MAX and not f.name.endswith((".tmp", ".lock", ".bak")):
                    out[f.relative_to(root).as_posix()] = _sha1_file(f)
            except OSError:
                pass
    return out


def _copy_configs(src_game, dst_game):
    """Copy mod settings across, file by file. Adds and updates, never deletes."""
    src, dst = src_game / "config", dst_game / "config"
    have = _config_files(dst_game)
    n = 0
    for rel, sha in _config_files(src_game).items():
        if have.get(rel) == sha:
            continue
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, target)
        n += 1
    return n


def _keys_hash(keys):
    return hashlib.sha1(json.dumps(keys, sort_keys=True).encode()).hexdigest()[:16] if keys else ""


def keysync_places():
    """Every game folder ModHub knows: your instances, plus the Minecraft Launcher's own .minecraft."""
    with CFG_LOCK:
        recs = [dict(r) for r in CFG.get("installs", []) if not r.get("export") and r.get("path")]
        cfg = json.loads(json.dumps(CFG))
    places, seen = [], set()
    mc = launcher_path(cfg, "official")
    if mc and Path(mc).is_dir():
        places.append({"id": "official", "name": "Minecraft Launcher", "sub": "The game's own .minecraft folder", "dir": Path(mc)})
        seen.add(str(Path(mc).resolve()))
    for r in recs:
        game = Path(r["path"]).parent
        if not game.is_dir() or str(game.resolve()) in seen:
            continue
        seen.add(str(game.resolve()))
        places.append({"id": r["id"], "name": r["name"], "sub": f"Minecraft {r['version']}, {(LAUNCHERS.get(r.get('launcher')) or {}).get('name', '')}".rstrip(", "), "dir": game})
    return places


def keysync_view():
    with CFG_LOCK:
        ks = dict(CFG.get("keysync") or {})
    out = []
    for pl in keysync_places():
        opts = pl["dir"] / "options.txt"
        keys = _key_lines(opts)
        cfg_dir = pl["dir"] / "config"
        out.append({"id": pl["id"], "name": pl["name"], "sub": pl["sub"], "keys": len(keys), "played": opts.exists(),
                    "configs": sum(1 for f in cfg_dir.rglob("*") if f.is_file()) if cfg_dir.is_dir() else 0,
                    "member": pl["id"] in (ks.get("members") or [])})
    what = ks.get("what") or {"keys": True, "configs": True}
    return {"places": out, "auto": bool(ks.get("auto")), "what": what, "running": minecraft_running(), "last": ks.get("last")}


def _sync_state(pl, what):
    """A fingerprint of what's being synced in one place, to spot changes."""
    parts = []
    if what.get("keys"):
        parts.append(_keys_hash(_key_lines(pl["dir"] / "options.txt")))
    if what.get("configs"):
        parts.append(_keys_hash(_config_files(pl["dir"])))
    return "|".join(parts) if any(parts) else ""


def _write_keys(opts, keys):
    """Put these keybinds into an options.txt, leaving every other setting alone."""
    lines = opts.read_text("utf-8", "replace").splitlines() if opts.exists() else []
    backup = opts.with_name("options.txt.before-modhub")
    if opts.exists() and not backup.exists():
        shutil.copy2(opts, backup)
    done, out = set(), []
    for line in lines:
        if line.startswith("key_") and ":" in line:
            name = line.split(":", 1)[0]
            if name in keys:
                line = f"{name}:{keys[name]}"
                done.add(name)
        out.append(line)
    out += [f"{n}:{v}" for n, v in keys.items() if n not in done]
    opts.parent.mkdir(parents=True, exist_ok=True)
    tmp = opts.with_name("options.txt.modhub-tmp")
    tmp.write_text("\n".join(out) + "\n", "utf-8")
    os.replace(tmp, opts)


def keysync_copy(source, targets, reason="manual", what=None):
    if minecraft_running():
        raise UserError("Close Minecraft first: it rewrites its settings when it quits, which would undo this.")
    with CFG_LOCK:
        what = what or (CFG.get("keysync") or {}).get("what") or {"keys": True, "configs": True}
    if not what.get("keys") and not what.get("configs"):
        raise UserError("Choose keybinds, mod settings, or both.")
    places = {pl["id"]: pl for pl in keysync_places()}
    if source not in places:
        raise UserError("Pick where your keybinds and settings are set up.")
    src = places[source]
    keys = _key_lines(src["dir"] / "options.txt") if what.get("keys") else {}
    has_cfg = what.get("configs") and bool(_config_files(src["dir"]))
    if not keys and not has_cfg:
        raise UserError(f"{src['name']} has nothing to copy yet. Play it once, then try again.")
    copied, files = [], 0
    with KEYSYNC_LOCK:
        for t in targets:
            if t == source or t not in places:
                continue
            if keys:
                _write_keys(places[t]["dir"] / "options.txt", keys)
            if has_cfg:
                files += _copy_configs(src["dir"], places[t]["dir"])
            copied.append(places[t]["name"])
        with CFG_LOCK:
            ks = CFG.setdefault("keysync", {})
            ks["hashes"] = {pid: _sync_state(pl, what) for pid, pl in places.items()}
            ks["last"] = {"from": src["name"], "to": copied, "at": now_iso(), "reason": reason, "keys": bool(keys), "files": files}
            save_config(CFG)
    return {"copied": copied, "from": src["name"], "keys": len(keys), "files": files, **keysync_view()}


def keysync_set(auto, members, what=None):
    places = {pl["id"]: pl for pl in keysync_places()}
    with CFG_LOCK:
        ks = CFG.setdefault("keysync", {})
        ks["auto"] = bool(auto)
        ks["members"] = [m for m in members if m in places]
        if isinstance(what, dict):
            ks["what"] = {"keys": bool(what.get("keys")), "configs": bool(what.get("configs"))}
        w = ks.get("what") or {"keys": True, "configs": True}
        ks["hashes"] = {pid: _sync_state(pl, w) for pid, pl in places.items()}  # start from how things are now
        save_config(CFG)
    return keysync_view()


def keysync_once():
    """If you changed keys or mod settings in one synced place since last time, copy them to the others. Newest change wins."""
    with CFG_LOCK:
        ks = dict(CFG.get("keysync") or {})
    members = ks.get("members") or []
    if not ks.get("auto") or len(members) < 2 or minecraft_running():
        return None
    what = ks.get("what") or {"keys": True, "configs": True}
    places = {pl["id"]: pl for pl in keysync_places() if pl["id"] in members}
    old = ks.get("hashes") or {}
    changed = []
    for pid, pl in places.items():
        h = _sync_state(pl, what)
        if h and h != old.get(pid):
            opts, cfg = pl["dir"] / "options.txt", pl["dir"] / "config"
            stamps = [opts.stat().st_mtime if opts.exists() else 0]
            if cfg.is_dir():
                stamps += [f.stat().st_mtime for f in cfg.rglob("*") if f.is_file()]
            newest = max(stamps)
            changed.append((newest, pid))
    if not changed:
        return None
    if not old:  # first look: remember how things are, change nothing
        with CFG_LOCK:
            CFG.setdefault("keysync", {})["hashes"] = {pid: _sync_state(pl, what) for pid, pl in places.items()}
            save_config(CFG)
        return None
    src = max(changed)[1]
    r = keysync_copy(src, [p for p in places if p != src], reason="auto", what=what)
    print(f"Settings from {r['from']} copied to {', '.join(r['copied'])}")
    return r


def keysync_watch():
    time.sleep(KEYSYNC_FIRST)
    while True:
        try:
            keysync_once()
        except Exception:
            traceback.print_exc()
        time.sleep(KEYSYNC_SECONDS)


# =========================================================================== #
# Removing ModHub from this computer
# =========================================================================== #
def _app_copy_here():
    """The ModHub file this copy was started from: ModHub.exe, ModHub.app, the Linux app or modhub.py."""
    try:
        if FROZEN:
            exe = Path(sys.executable).resolve()
            if platform.system() == "Darwin":
                app = exe.parents[2]
                return app if app.suffix == ".app" else None
            return exe
        f = Path(__file__).resolve()
        return None if DATA_DIR.resolve() in f.parents else f
    except Exception:
        return None


def _looks_like_modhub(p):
    n = p.name.lower()
    return "modhub" in n and (n.endswith((".exe", ".app", ".py")) or "." not in n)


def remember_app_copy():
    """So removing ModHub can also delete the copies you downloaded, not just the installed one."""
    here = _app_copy_here()
    if not here or not _looks_like_modhub(here):
        return
    with CFG_LOCK:
        seen = [x for x in CFG.get("app_copies", []) if isinstance(x, str)]
        if str(here) not in seen:
            CFG["app_copies"] = (seen + [str(here)])[-12:]
            save_config(CFG)


def uninstall_plan():
    """Everything ModHub itself put on this computer. Minecraft instances and mods stay: they belong to your launchers."""
    home = Path.home()
    files, folders = [], [DATA_DIR]
    system = platform.system()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        for d in (home / "Desktop", home / "OneDrive" / "Desktop", appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs"):
            files.append(d / "ModHub.lnk")
        folders.append(local / "Programs" / "ModHub")
    elif system == "Darwin":
        app = home / "Applications" / "ModHub.app"
        if app.exists():
            folders.append(app)
    else:
        apps = home / ".local" / "share" / "applications"
        files += [apps / "modhub.desktop", apps / "modhub-links.desktop", home / "Desktop" / "modhub.desktop"]
        folders.append(home / ".local" / "share" / "ModHub")
    with CFG_LOCK:
        copies = [Path(x) for x in CFG.get("app_copies", []) if isinstance(x, str)]
    here = _app_copy_here()
    if here:
        copies.append(here)
    for c in copies:  # the ModHub files you downloaded or ran
        if c.exists() and _looks_like_modhub(c) and not any(c == d or d in c.parents for d in folders):
            (folders if c.is_dir() else files).append(c)
    files = list(dict.fromkeys(f for f in files if f.exists()))
    folders = list(dict.fromkeys(d for d in folders if d.exists()))
    return files, folders


def uninstall_preview():
    files, folders = uninstall_plan()
    return {"files": [str(f) for f in files], "folders": [str(d) for d in folders], "data": str(DATA_DIR),
            "links": platform.system() in ("Windows", "Linux")}


def uninstall_now():
    """Remove shortcuts and link setup now, then the app and its data folder a moment after ModHub closes."""
    files, folders = uninstall_plan()
    unregister_links()
    later = []  # files in use right now (the running app itself) go once ModHub has closed
    for f in files:
        try:
            f.unlink()
        except OSError:
            later.append(f)
    if platform.system() == "Windows":
        rm = " & ".join([f'del /f /q "{f}"' for f in later] + [f'rmdir /s /q "{d}"' for d in folders]) or "rem"
        cmd = f"ping 127.0.0.1 -n 5 >nul & {rm} & ping 127.0.0.1 -n 5 >nul & {rm}"
        subprocess.Popen(["cmd", "/c", cmd], close_fds=True, creationflags=0x08000000 | 0x00000008, cwd=str(Path.home()))
    else:
        quoted = " ".join("'" + str(t).replace("'", "'\\''") + "'" for t in [*later, *folders])
        subprocess.Popen(["sh", "-c", f"sleep 4; rm -rf {quoted}"], close_fds=True, start_new_session=True, cwd=str(Path.home()))
    threading.Timer(1.5, shutdown).start()
    return {"ok": True}


# =========================================================================== #
# 4.2.1: opening a pack without pasting a code - links, .modhub files, copied codes
# =========================================================================== #
PACK_PAGE = "https://modhub-mc.github.io/pack/"
CODE_RE = re.compile(r"MH1L-[A-Za-z0-9]{10}|MH1-[A-Za-z0-9_-]{8,}")
INCOMING = {"code": None}
CLIP_OFFERED = set()
OWN_CODES = set()


def find_code(text):
    m = CODE_RE.search(urllib.parse.unquote(text or ""))
    return m.group(0) if m else None


def incoming_from_args(args):
    """A modhub:// link or a .modhub file the system opened ModHub with."""
    for a in args:
        if a.lower().startswith("modhub:"):
            c = find_code(a)
            if c:
                return c
        elif a.lower().endswith(".modhub"):
            try:
                c = find_code(Path(a).read_text("utf-8", "replace")[:200_000])
                if c:
                    return c
            except OSError:
                pass
    return None


def launch_command():
    """How the system should start ModHub to open a link or file ("%1" is the link)."""
    if FROZEN:
        return f'"{sys.executable}" "%1"'
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe")
    return f'"{pyw if pyw.exists() else py}" "{Path(__file__).resolve()}" "%1"'


def links_state():
    """None until you're asked, then True or False. Only Windows and Linux need setting up."""
    if platform.system() not in ("Windows", "Linux"):
        return {"ask": False, "on": None}
    with CFG_LOCK:
        v = CFG.get("links")
    return {"ask": v is None, "on": v}


def set_links(on):
    with CFG_LOCK:
        CFG["links"] = bool(on)
        save_config(CFG)
    if on:
        register_links(force=True)
    else:
        unregister_links()
    return state()


def unregister_links():
    try:
        if platform.system() == "Windows":
            import winreg

            def drop(path):
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + path, 0, winreg.KEY_ALL_ACCESS) as k:
                        while True:
                            try:
                                drop(path + "\\" + winreg.EnumKey(k, 0))
                            except OSError:
                                break
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + path)
                except OSError:
                    pass
            drop("modhub")
            drop("ModHub.Pack")
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\.modhub") as k:
                    mine = winreg.QueryValueEx(k, "")[0] == "ModHub.Pack"
                if mine:
                    drop(".modhub")
            except OSError:
                pass
        elif platform.system() == "Linux":
            (Path.home() / ".local" / "share" / "applications" / "modhub-links.desktop").unlink(missing_ok=True)
    except Exception:
        traceback.print_exc()


def register_links(force=False):
    """Let modhub:// links and .modhub files open ModHub. Only for this user; nothing system-wide. Only after you say yes."""
    with CFG_LOCK:
        if not force and CFG.get("links") is not True:
            return
    try:
        if platform.system() == "Windows":
            import winreg
            cmd = launch_command()
            icon = sys.executable if FROZEN else ""

            def put(path, values):
                with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Classes" + "\\" + path) as k:
                    for name, val in values.items():
                        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)

            def current(path):
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes" + "\\" + path) as k:
                        return winreg.QueryValueEx(k, "")[0]
                except OSError:
                    return None
            if current(r"modhub\shell\open\command") != cmd:
                put("modhub", {"": "URL:ModHub pack", "URL Protocol": ""})
                put(r"modhub\shell\open\command", {"": cmd})
                if icon:
                    put(r"modhub\DefaultIcon", {"": f'"{icon}",0'})
            if current(r"ModHub.Pack\shell\open\command") != cmd:
                put(".modhub", {"": "ModHub.Pack"})
                put("ModHub.Pack", {"": "ModHub modpack"})
                put(r"ModHub.Pack\shell\open\command", {"": cmd})
                if icon:
                    put(r"ModHub.Pack\DefaultIcon", {"": f'"{icon}",0'})
                try:
                    import ctypes  # tell Explorer the file icon changed
                    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
                except Exception:
                    pass
        elif platform.system() == "Linux":
            apps = Path.home() / ".local" / "share" / "applications"
            entry = apps / "modhub-links.desktop"
            exe = (Path.home() / ".local/share/ModHub/ModHub") if FROZEN else None
            run = f'"{exe if exe and exe.exists() else sys.executable}"' + ("" if FROZEN else f' "{Path(__file__).resolve()}"')
            text = ("[Desktop Entry]\nType=Application\nName=ModHub\nNoDisplay=true\n"
                    f"Exec={run} %u\nMimeType=x-scheme-handler/modhub;\n")
            if not entry.exists() or entry.read_text("utf-8") != text:
                apps.mkdir(parents=True, exist_ok=True)
                entry.write_text(text, "utf-8")
                if shutil.which("xdg-mime"):
                    subprocess.run(["xdg-mime", "default", "modhub-links.desktop", "x-scheme-handler/modhub"],
                                   capture_output=True, timeout=10)
    except Exception:
        traceback.print_exc()


def read_clipboard():
    """The text on the clipboard, read locally. Only checked for a ModHub pack code; never stored or sent."""
    system = platform.system()
    try:
        if system == "Windows":
            import ctypes
            from ctypes import wintypes
            u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
            u32.GetClipboardData.restype = wintypes.HANDLE
            u32.OpenClipboard.argtypes = [wintypes.HWND]
            k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
            k32.GlobalLock.restype = ctypes.c_void_p
            k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
            if not u32.IsClipboardFormatAvailable(13) or not u32.OpenClipboard(None):
                return ""
            try:
                h = u32.GetClipboardData(13)  # CF_UNICODETEXT
                if not h:
                    return ""
                ptr = k32.GlobalLock(h)
                if not ptr:
                    return ""
                try:
                    return ctypes.wstring_at(ptr)[:200_000]
                finally:
                    k32.GlobalUnlock(h)
            finally:
                u32.CloseClipboard()
        cmds = [["pbpaste"]] if system == "Darwin" else [["wl-paste", "-n"], ["xclip", "-o", "-selection", "clipboard"], ["xsel", "-b", "-o"]]
        for c in cmds:
            if shutil.which(c[0]):
                r = subprocess.run(c, capture_output=True, timeout=2)
                if r.returncode == 0:
                    return r.stdout[:200_000].decode("utf-8", "replace")
    except Exception:
        pass
    return ""


def pending_pack(clip=False):
    """A pack someone opened with a link or file, or (when the window comes to the front) one they copied."""
    c = INCOMING.pop("code", None)
    if c:
        return {"code": c, "from": "link"}
    with CFG_LOCK:
        on = CFG.get("clip_detect", True)
    if not clip or not on:
        return {"code": None}
    c = find_code(read_clipboard())
    if not c:
        return {"code": None}
    h = hashlib.sha256(c.encode()).hexdigest()[:16]
    if h in CLIP_OFFERED or c in OWN_CODES:
        return {"code": None}
    CLIP_OFFERED.add(h)
    return {"code": c, "from": "clipboard"}


# =========================================================================== #
# 4.1: live packs - a shared modpack that friends follow, kept on a small server
# =========================================================================== #
LIVE_PREFIX = "MH1L-"
ENDPOINTS_FILE = "endpoints.json"
LIVE_FOLLOW_SECONDS = 30 * 60
LIVE_PUSH_SECONDS = 60


def fetch_endpoints():
    """Where the live-pack server lives. Kept in the repo so it can be switched on or moved without a new release."""
    try:
        req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/main/{ENDPOINTS_FILE}?t={int(time.time() // 300)}", headers={"User-Agent": USER_AGENT})
        raw = json.loads(urllib.request.urlopen(req, timeout=15).read(5_000))
    except urllib.error.HTTPError as e:
        raw = {} if e.code == 404 else None
    except Exception:
        raw = None
    if not isinstance(raw, dict):
        return
    u = raw.get("packs")
    packs = u.rstrip("/") if isinstance(u, str) and re.fullmatch(r"https://[A-Za-z0-9.-]+(/[A-Za-z0-9._/-]*)?", u) and len(u) < 200 else ""
    with CFG_LOCK:
        if (CFG.get("endpoints") or {}).get("packs", "") != packs:
            CFG["endpoints"] = {"packs": packs}
            save_config(CFG)


def live_url():
    env = os.environ.get("MODHUB_PACKS_URL", "")
    if env:
        return env.rstrip("/")
    with CFG_LOCK:
        return (CFG.get("endpoints") or {}).get("packs", "")


def _live_call(method, path, body=None, key=None):
    base = live_url()
    if not base:
        raise UserError("Live packs aren't switched on yet. Check back soon.")
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    if key:
        hdrs["Authorization"] = "Bearer " + key
    req = urllib.request.Request(base + path, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read(100_000) or b"null")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        try:
            msg = json.loads(e.read(5_000)).get("error") or ""
        except Exception:
            msg = ""
        raise UserError(f"The live pack server said no: {msg or e.code}.")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise UserError(f"Couldn't reach the live pack server. Check your internet. ({e})")


def _pack_hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:20]


def live_fetch_pack(pid):
    r = _live_call("GET", f"/p/{pid}")
    if not r:
        raise UserError("That live pack isn't shared any more. Ask your friend for a new code.")
    items = _pack_items(r.get("pack"))
    if not items:
        raise UserError("That live pack is empty.")
    return {"name": str((r.get("pack") or {}).get("n") or "Shared modpack")[:40], "items": items, "own_files": [],
            "live": {"id": pid, "rev": int(r.get("rev") or 1)}}


def live_start(lid):
    lid, lo = _loadout(lid)
    with CFG_LOCK:
        hosted = (CFG.get("live_hosted") or {}).get(lid)
    if hosted:
        OWN_CODES.add(LIVE_PREFIX + hosted["id"])
        return {"code": LIVE_PREFIX + hosted["id"], "name": lo["name"]}
    data = _pack_data(lo)
    if not data["m"]:
        raise UserError(f"\"{lo['name']}\" has no Modrinth mods to share yet.")
    r = _live_call("POST", "/p", {"pack": data})
    if not r or not r.get("id") or not re.fullmatch(r"[A-Za-z0-9]{10}", r["id"]) or not re.fullmatch(r"[0-9a-f]{64}", r.get("key", "")):
        raise UserError("The live pack server gave a strange answer. Try again later.")
    with CFG_LOCK:
        CFG.setdefault("live_hosted", {})[lid] = {"id": r["id"], "key": r["key"], "rev": int(r.get("rev") or 1),
                                                   "hash": _pack_hash(data), "since": now_iso()}
        save_config(CFG)
    OWN_CODES.add(LIVE_PREFIX + r["id"])
    return {"code": LIVE_PREFIX + r["id"], "name": lo["name"]}


def live_stop(lid):
    with CFG_LOCK:
        hosted = (CFG.get("live_hosted") or {}).pop(lid, None)
        save_config(CFG)
    if hosted:
        try:
            _live_call("DELETE", f"/p/{hosted['id']}", key=hosted["key"])
        except UserError:
            pass
    return state()


def live_push_once():
    """Send changes from the packs you host. Runs every minute; only talks to the server when something changed."""
    with CFG_LOCK:
        hosted = json.loads(json.dumps(CFG.get("live_hosted") or {}))
        loadouts = json.loads(json.dumps(CFG["loadouts"]))
    for lid, h in hosted.items():
        if lid not in loadouts:
            live_stop(lid)
            continue
        data = _pack_data(loadouts[lid])
        hh = _pack_hash(data)
        if hh == h.get("hash") or not data["m"]:
            continue
        try:
            r = _live_call("PUT", f"/p/{h['id']}", {"pack": data}, key=h["key"])
        except UserError:
            continue
        with CFG_LOCK:
            cur = (CFG.get("live_hosted") or {}).get(lid)
            if not cur:
                continue
            if r is None:  # gone from the server (unused for a year): stop hosting it
                CFG["live_hosted"].pop(lid, None)
            else:
                cur.update(hash=hh, rev=int(r.get("rev") or cur.get("rev", 1)), pushed=now_iso())
            save_config(CFG)


def live_check_follow(lid=None):
    """Look for changes to the packs you follow. Small changes apply by themselves; anything that adds or removes mods asks first."""
    with CFG_LOCK:
        follow = {k: json.loads(json.dumps(v["live"])) for k, v in CFG["loadouts"].items()
                  if isinstance(v.get("live"), dict) and not v["live"].get("ended") and (lid is None or k == lid)}
    if not follow or not live_url():
        return
    for k, lv in follow.items():
        try:
            r = _live_call("GET", f"/p/{lv['id']}")
        except UserError:
            continue
        with CFG_LOCK:
            lo = CFG["loadouts"].get(k)
            if not lo or not isinstance(lo.get("live"), dict):
                continue
            live = lo["live"]
            live["checked"] = now_iso()
            if r is None:
                live["ended"] = True
                live.pop("pending", None)
                save_config(CFG)
                continue
            rev = int(r.get("rev") or 0)
            if rev <= live.get("rev", 0) or (live.get("pending") or {}).get("rev") == rev:
                save_config(CFG)
                continue
            new_ids = [i["id"] for i in _pack_items(r.get("pack"))]
            old = set(live.get("items") or [])
            added = [i for i in new_ids if i not in old]
            removed = [i for i in live.get("items") or [] if i not in set(new_ids)]
            save_config(CFG)
        if not added and not removed:
            with CFG_LOCK:
                CFG["loadouts"][k]["live"].update(rev=rev, items=new_ids)
                CFG["loadouts"][k]["live"].pop("pending", None)
                save_config(CFG)
            continue
        found = {}
        if added:
            try:
                found = mr_projects(added)
            except Exception:
                continue
        add_favs = [mr_fav(found[i]) for i in added if i in found]
        with CFG_LOCK:
            lo = CFG["loadouts"].get(k)
            if not lo or not isinstance(lo.get("live"), dict):
                continue
            names = {str(f["id"]): f for f in lo["favorites"] if f.get("source") == "modrinth"}
            rem = [{"id": i, "name": names[i].get("name", i), "icon": names[i].get("icon", "")} for i in removed if i in names]
            lo["live"]["pending"] = {"rev": rev, "items": new_ids, "at": now_iso(), "added": add_favs, "removed": rem,
                                     "name": str((r.get("pack") or {}).get("n") or "")[:40]}
            save_config(CFG)
            print(f"The live pack {lo['name']} changed: {len(add_favs)} added, {len(rem)} removed")


def live_apply_job(job, lid):
    with CFG_LOCK:
        lo = CFG["loadouts"].get(lid)
        p = ((lo or {}).get("live") or {}).get("pending")
        if not p:
            raise UserError("That pack is already up to date.")
        gone = {r["id"] for r in p["removed"]}
        lo["favorites"][:] = [f for f in lo["favorites"] if not (f.get("source") == "modrinth" and str(f["id"]) in gone)]
        have = {str(f["id"]) for f in lo["favorites"] if f.get("source") == "modrinth"}
        added = [f for f in p["added"] if str(f["id"]) not in have]
        lo["favorites"].extend(added)
        lo["live"].update(rev=p["rev"], items=p["items"])
        lo["live"].pop("pending", None)
        recs = [r for r in CFG.get("installs", []) if r.get("loadout") == lid and not r["export"]]
        save_config(CFG)
    job.log(f"{lo['name']}: added {len(added)}, removed {len(gone)}")
    done = []
    for i, rec in enumerate(recs):
        if rec.get("path") and not Path(rec["path"]).parent.exists():
            continue
        job.log(f"--- {rec['name']}")
        try:
            install_job(job, install_request(rec), remember=False)
            done.append(rec["name"])
        except UserError as e:
            job.log(f"{rec['name']}: {e}")
        job.progress = (i + 1) / max(len(recs), 1)
    return {"added": len(added), "removed": len(gone), "instances": done, "loadout": lo["name"]}


def live_view(cfg):
    out = []
    for lid, h in (cfg.get("live_hosted") or {}).items():
        lo = cfg["loadouts"].get(lid)
        if lo:
            out.append({"loadout": lid, "name": lo["name"], "role": "host", "code": LIVE_PREFIX + h["id"],
                        "since": h.get("since", ""), "pushed": h.get("pushed", "")})
    for lid, lo in cfg["loadouts"].items():
        lv = lo.get("live")
        if isinstance(lv, dict):
            out.append({"loadout": lid, "name": lo["name"], "role": "follow", "code": LIVE_PREFIX + lv["id"],
                        "checked": lv.get("checked", ""), "ended": bool(lv.get("ended")),
                        "pending": {**{k: lv["pending"][k] for k in ("added", "removed", "rev", "at")}, "later": bool(lv["pending"].get("later"))} if lv.get("pending") else None})
    return out


def live_watch():
    time.sleep(25)
    fetch_endpoints()
    last_follow = 0
    while True:
        try:
            if time.time() - last_follow > LIVE_FOLLOW_SECONDS:
                fetch_endpoints()
                live_check_follow()
                last_follow = time.time()
            live_push_once()
        except Exception:
            traceback.print_exc()
        time.sleep(LIVE_PUSH_SECONDS)


# =========================================================================== #
# The developer's stats (download totals from GitHub; ModHub doesn't count its users)
# =========================================================================== #
LIVE_URL = "https://abacus.jasoncameron.dev"  # only the beta's opt-in Popular tally uses this
LIVE_NS = "modhub-mc"
LIVE_BUCKET = 300


def dev_stats():
    with CFG_LOCK:
        if not dev_on("stats"):
            raise UserError("That developer option is off.")
    downloads, latest = None, None
    rels = _gh_read(f"repos/{REPO}/releases?per_page=100") or []
    downloads = sum(a.get("download_count", 0) for r in rels for a in r.get("assets", []))
    latest = {"tag": rels[0].get("tag_name"), "downloads": sum(a.get("download_count", 0) for a in rels[0].get("assets", []))} if rels else None
    return {"downloads": downloads, "latest": latest, "releases": len(rels), "at": now_iso()}


# =========================================================================== #
# Developer options (only after the developer code, each one switchable)
# =========================================================================== #
DEV_FEATURES = {"stats": True, "downloads": True, "beta": False, "versions": True,
                "previews": True, "announce": True, "debug": True}
REPO = "stefantay25-ux/modhub"
NOTICE_URL = f"https://raw.githubusercontent.com/{REPO}/main/notice.json"
PIN_FILE = DATA_DIR / "app" / "keep-version"


def dev_features(cfg=None):
    cfg = CFG if cfg is None else cfg
    got = cfg.get("dev_features") if isinstance(cfg.get("dev_features"), dict) else {}
    return {k: bool(got.get(k, v)) for k, v in DEV_FEATURES.items()}


def dev_on(name, cfg=None):
    cfg = CFG if cfg is None else cfg
    return bool(cfg.get("dev_mode")) and dev_features(cfg).get(name, False)


def _need_dev(name):
    with CFG_LOCK:
        if not dev_on(name):
            raise UserError("That developer option is off.")


def _gh(path, method="GET", body=None, token=None):
    hdrs = {"Accept": "application/vnd.github+json"}
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    return http_json(method, f"https://api.github.com/{path}", body, headers=hdrs, retries=1 if method == "GET" else 2)


GH_CACHE = {}
GH_CACHE_SECONDS = 600


def _gh_read(path):
    """GitHub allows 60 unsigned requests an hour, so keep answers for 10 minutes, sign in with the
    developer's token when there is one, and fall back to the last answer if the limit is hit."""
    hit = GH_CACHE.get(path)
    if hit and time.time() - hit[0] < GH_CACHE_SECONDS:
        return hit[1]
    with CFG_LOCK:
        token = CFG.get("dev_github_token")
    try:
        data = _gh(path, token=token)
    except Exception as e:
        if hit:
            return hit[1]
        if "403" in str(e) or "429" in str(e) or "rate limit" in str(e).lower():
            raise UserError("GitHub's hourly limit for checks was reached. It resets within the hour"
                            + ("" if token else ". Adding your GitHub token in Announcements raises the limit a lot") + ".")
        raise UserError("Couldn't reach GitHub right now. Try again in a minute.")
    GH_CACHE[path] = (time.time(), data)
    return data


def _abacus(key):
    try:
        req = urllib.request.Request(f"{LIVE_URL}/get/{LIVE_NS}/{key}", headers={"User-Agent": USER_AGENT})
        return json.loads(urllib.request.urlopen(req, timeout=10).read(500)).get("value", 0)
    except urllib.error.HTTPError as e:
        return 0 if e.code == 404 else None
    except Exception:
        return None


def dev_downloads():
    _need_dev("downloads")
    rels = _gh_read(f"repos/{REPO}/releases?per_page=100") or []
    kinds = {"ModHub.exe": "windows", "ModHub-mac.zip": "mac", "ModHub-mac-intel.zip": "mac", "ModHub-linux.tar.gz": "linux"}
    total = {"windows": 0, "mac": 0, "linux": 0}
    rows = []
    for r in rels:
        row = {"version": r.get("tag_name", "").lstrip("v"), "windows": 0, "mac": 0, "linux": 0}
        for a in r.get("assets") or []:
            k = kinds.get(a.get("name"))
            if k:
                row[k] += a.get("download_count", 0)
                total[k] += a.get("download_count", 0)
        rows.append(row)
    return {"total": total, "all": sum(total.values()), "versions": rows[:12]}


def dev_versions():
    _need_dev("versions")
    commits = _gh_read(f"repos/{REPO}/commits?path=modhub.py&per_page=100") or []
    seen, out = set(), []
    for c in commits:
        m = re.match(r"ModHub (\d+(?:\.\d+)+)\b", (c.get("commit") or {}).get("message", ""))
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            out.append({"version": m.group(1), "sha": c["sha"], "date": ((c.get("commit") or {}).get("author") or {}).get("date", "")[:10]})
    return {"versions": out, "current": APP_VERSION, "pinned": PIN_FILE.exists()}


def dev_install_version_job(job, sha, version):
    _need_dev("versions")
    if not re.fullmatch(r"[0-9a-f]{40}", sha or ""):
        raise UserError("Pick a version from the list.")
    job.log(f"Downloading ModHub {version}...")
    req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/{sha}/modhub.py", headers={"User-Agent": USER_AGENT})
    data = urllib.request.urlopen(req, timeout=30).read(5_000_001)
    if len(data) > 5_000_000:
        raise UserError("That file is too big to be ModHub.")
    UPDATES_DIR.mkdir(parents=True, exist_ok=True)
    tmp = UPDATES_DIR / "picked.tmp"
    tmp.write_bytes(data)
    got = read_update_file(tmp)
    if not got:
        tmp.unlink()
        raise UserError("That version couldn't be read.")
    older = version_tuple(got[0]) < version_tuple(APP_VERSION)
    apply_update(str(tmp), allow_older=True)
    try:  # keep this version: the ModHub app won't swap it for the version it carries
        PIN_FILE.parent.mkdir(parents=True, exist_ok=True)
        if older:
            PIN_FILE.write_text(got[0], "utf-8")
        elif PIN_FILE.exists():
            PIN_FILE.unlink()
    except OSError:
        pass
    for f in UPDATES_DIR.glob("modhub-*.py"):  # drop downloaded updates so they don't replace it straight away
        try:
            f.unlink()
        except OSError:
            pass
    job.log(f"Installed ModHub {got[0]}. Restarting...")
    threading.Timer(1.5, restart_app).start()
    return {"version": got[0], "older": older}


def _redacted_config():
    with CFG_LOCK:
        cfg = json.loads(json.dumps({k: v for k, v in CFG.items() if k != "favorites"}))
    if cfg.get("dev_github_token"):
        cfg["dev_github_token"] = "(hidden)"
    return cfg


def dev_debug(action):
    _need_dev("debug")
    if action == "log":
        return {"text": log_tail(400) or "The log is empty."}
    if action == "config":
        return {"text": json.dumps(_redacted_config(), indent=2)}
    if action == "clear":
        for c in (DISCOVER_CACHE, _PERF_CACHE, _SHADER_LOADER_CACHE):
            c.clear()
        UPDATE_CACHE.update(at=0, found=None)
        VERSIONS_CACHE.update(list=None)
        return {"text": "Cleared ModHub's caches. Fresh data loads the next time it's needed."}
    if action == "replay":
        with CFG_LOCK:
            for k in ("native_prompt_dismissed", "shortcut_done", "seen_newest", "mod_updates"):
                CFG.pop(k, None)
            save_config(CFG)
        return {"text": "First-run screens and prompts will show again."}
    raise UserError("Unknown debug action.")


# ---- announcements: a small file on GitHub that every copy of ModHub reads ----
def fetch_notice():
    try:
        req = urllib.request.Request(NOTICE_URL + f"?t={int(time.time() // 300)}", headers={"User-Agent": USER_AGENT})
        raw = json.loads(urllib.request.urlopen(req, timeout=15).read(20_000))
    except urllib.error.HTTPError as e:
        raw = {} if e.code == 404 else None
    except Exception:
        raw = None
    if raw is None:
        return
    notice = None
    if isinstance(raw, dict) and isinstance(raw.get("text"), str) and raw["text"].strip() and isinstance(raw.get("id"), str):
        link = raw.get("link") if isinstance(raw.get("link"), str) and raw["link"].startswith("https://") else ""
        label = raw.get("label").strip()[:30] if isinstance(raw.get("label"), str) else ""
        notice = {"id": raw["id"][:40], "text": raw["text"].strip()[:280], "link": link[:300], "label": label,
                  "until": raw.get("until") if isinstance(raw.get("until"), str) else ""}
    with CFG_LOCK:
        if CFG.get("notice") != notice:
            CFG["notice"] = notice
            save_config(CFG)


def current_notice(cfg):
    n = cfg.get("notice")
    if not isinstance(n, dict) or n.get("id") in (cfg.get("notices_dismissed") or []):
        return None
    if n.get("until") and n["until"] < now_iso()[:10]:
        return None
    return n


def notice_watch():
    time.sleep(15)
    while True:
        try:
            fetch_notice()
        except Exception:
            traceback.print_exc()
        time.sleep(30 * 60)


def dev_publish_notice(text, link, until, token, label=""):
    _need_dev("announce")
    import base64
    with CFG_LOCK:
        if token:
            CFG["dev_github_token"] = token.strip()
            save_config(CFG)
        token = CFG.get("dev_github_token")
    if not token:
        raise UserError("Add your GitHub access token first.")
    text = (text or "").strip()[:280]
    link = (link or "").strip()
    if link and not link.startswith("https://"):
        raise UserError("Links need to start with https://")
    label = re.sub(r"\s+", " ", (label or "").strip())[:30] if link else ""
    body = {"id": uuid.uuid4().hex[:10], "text": text, "link": link[:300], "label": label, "until": (until or "")[:10]} if text else {"id": "none", "text": ""}
    path = f"repos/{REPO}/contents/notice.json"
    try:
        sha = (_gh(path, token=token) or {}).get("sha")
    except Exception:
        sha = None
    req = {"message": "Announcement" if text else "Remove announcement",
           "content": base64.b64encode(json.dumps(body, indent=2).encode()).decode()}
    if sha:
        req["sha"] = sha
    try:
        _gh(path, "PUT", req, token=token)
    except Exception as e:
        raise UserError(f"GitHub didn't accept it ({e}). Check the token has Contents: Read and write for the modhub repo.")
    with CFG_LOCK:
        CFG["notice"] = {k: body.get(k, "") for k in ("id", "text", "link", "label", "until")} if text else None
        save_config(CFG)
    return {"ok": True, "notice": CFG["notice"]}


def save_library_backup():
    """One file with your loadouts, the files you added yourself and your update setting."""
    with CFG_LOCK:
        loadouts = json.loads(json.dumps(CFG["loadouts"]))
        data = {"format": 1, "app": "ModHub", "app_version": APP_VERSION, "created": now_iso(),
                "loadouts": loadouts, "active_loadout": CFG.get("active_loadout"),
                "settings": {k: CFG.get(k) for k in ("update_auto", "loader") if CFG.get(k) is not None}}
    own = {}
    for lo in loadouts.values():
        for f in lo["favorites"]:
            if f.get("source") == "local" and re.fullmatch(r"[\w-]+", str(f["id"])):
                own[str(f["id"])] = [x["file"] for x in f.get("files", [])]
    home = Path.home()
    out_dir = next((d for d in (home / "Downloads", home / "Desktop") if d.is_dir()), EXPORT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = f"ModHub-backup-{datetime.now():%Y-%m-%d}"
    out = out_dir / f"{base}.zip"
    n = 2
    while out.exists():
        out = out_dir / f"{base}-{n}.zip"
        n += 1
    files = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(BACKUP_MARKER, json.dumps(data, indent=2))
        for iid, names in own.items():
            for name in names:
                f = LOCAL_DIR / iid / name
                if f.is_file():
                    z.write(f, f"files/{iid}/{name}")
                    files += 1
    OPENABLE.add(str(out))
    items = sum(len(lo["favorites"]) for lo in loadouts.values())
    return {"path": str(out), "file": out.name, "where": out_dir.name, "loadouts": len(loadouts), "items": items, "files": files}


def restore_library_backup(path: Path):
    """Add a backup to this ModHub. Nothing is removed: loadouts with the same name are merged."""
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise UserError("That isn't a ModHub backup file.")
    with z:
        if BACKUP_MARKER not in z.namelist():
            raise UserError("That isn't a ModHub backup file.")
        try:
            data = json.loads(zread(z, BACKUP_MARKER).decode("utf-8"))
        except Exception:
            raise UserError("That backup file is damaged.")
        if data.get("app") != "ModHub" or not isinstance(data.get("loadouts"), dict):
            raise UserError("That isn't a ModHub backup file.")
        # your own files first, so the library entries that point at them work straight away
        files = 0
        for name in z.namelist():
            m = re.fullmatch(r"files/([\w-]+)/([^/\\]+)", name)
            if not m or not m.group(2).lower().endswith((".jar", ".zip")):
                continue
            target = LOCAL_DIR / m.group(1) / m.group(2)
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            files += 1
    added_lo, merged_lo, items = [], [], 0
    with CFG_LOCK:
        for lo in data["loadouts"].values():
            name = (lo.get("name") or "Restored").strip()[:40]
            favs = [f for f in lo.get("favorites") or [] if isinstance(f, dict) and f.get("source") in ("modrinth", "local") and f.get("id")]
            mine = next((v for v in CFG["loadouts"].values() if v["name"].lower() == name.lower()), None)
            if mine is None:
                CFG["loadouts"][uuid.uuid4().hex[:8]] = {"name": name, "favorites": favs}
                added_lo.append(name)
                items += len(favs)
            else:
                have = {(f["source"], str(f["id"])) for f in mine["favorites"]}
                new = [f for f in favs if (f["source"], str(f["id"])) not in have]
                mine["favorites"].extend(new)
                items += len(new)
                if new:
                    merged_lo.append(name)
        CFG["favorites"] = CFG["loadouts"][CFG["active_loadout"]]["favorites"]
        save_config(CFG)
    return {"loadouts_added": added_lo, "loadouts_merged": merged_lo, "items": items, "files": files,
            "from": data.get("created", "")[:10]}


# =========================================================================== #
# Launchers
# =========================================================================== #
def official_prepare(ctx):
    mc = launcher_path(ctx["cfg"], "official")
    if not mc.is_dir():
        raise UserError(f"Couldn't find the Minecraft Launcher folder at {mc}. Set it in Settings.")
    gv, loader = ctx["gv"], ctx["loader"]
    versions = mc / "versions"
    if loader in ("fabric", "quilt"):
        lv = loader_version(loader, gv)
        meta = ("https://meta.fabricmc.net/v2" if loader == "fabric" else "https://meta.quiltmc.org/v3")
        prof = http_json("GET", f"{meta}/versions/loader/{urllib.parse.quote(gv)}/{urllib.parse.quote(lv)}/profile/json")
        if not prof:
            raise UserError(f"Couldn't get the {loader} profile for {gv}.")
        vid = prof["id"]
        vdir = versions / vid
        vdir.mkdir(parents=True, exist_ok=True)
        (vdir / f"{vid}.json").write_text(json.dumps(prof, indent=2), "utf-8")
        if not (vdir / f"{vid}.jar").exists():
            (vdir / f"{vid}.jar").write_bytes(b"")
        ctx["log"](f"Installed {loader} loader {lv} for {gv}")
    else:
        cands = [d for d in versions.iterdir() if d.is_dir() and loader in d.name.lower() and gv in d.name
                 and (loader != "forge" or "neoforge" not in d.name.lower())] if versions.is_dir() else []
        if loader == "neoforge" and not cands and versions.is_dir():
            try:
                lv = loader_version("neoforge", gv)
                cands = [d for d in versions.iterdir() if d.is_dir() and d.name.lower() == f"neoforge-{lv}"]
            except UserError:
                pass
        if not cands:
            page = ("https://files.minecraftforge.net/" if loader == "forge" else "https://neoforged.net/")
            raise UserError(f"{loader.title()} for {gv} isn't installed in the Minecraft Launcher yet. "
                            f"Download its installer from {page}, run it once (Install client), then click Install again.")
        vid = max(cands, key=lambda d: d.stat().st_mtime).name
    name = ctx["name"]
    game_dir = mc / "modhub-instances" / safe_name(name)
    game_dir.mkdir(parents=True, exist_ok=True)
    wrote = False
    for pf in ("launcher_profiles.json", "launcher_profiles_microsoft_store.json"):
        p = mc / pf
        if not p.exists():
            continue
        data = json.loads(p.read_text("utf-8"))
        shutil.copy2(p, p.with_suffix(".json.modhub-backup"))
        profiles = data.setdefault("profiles", {})
        pid = next((k for k, v in profiles.items() if v.get("gameDir") == str(game_dir)), uuid.uuid4().hex)
        profiles[pid] = {**profiles.get(pid, {}), "name": ctx.get("title") or name, "type": "custom", "lastVersionId": vid,
                         "gameDir": str(game_dir), "icon": "Bookshelf", "lastUsed": now_iso(),
                         "created": profiles.get(pid, {}).get("created", now_iso())}
        p.write_text(json.dumps(data, indent=2), "utf-8")
        wrote = True
    if not wrote:
        raise UserError("Found the Minecraft folder but no launcher_profiles.json. Open the Minecraft Launcher once, then try again.")
    ctx["open"] = game_dir
    ctx["message"] = (f"Added the profile \"{ctx.get('title') or name}\" to the Minecraft Launcher. "
                      "If the launcher was open, restart it to see it.")
    return game_dir / "mods"


def prism_instances_dir(cfg):
    base = launcher_path(cfg, "prism")
    if not base.is_dir():
        raise UserError(f"Couldn't find Prism Launcher at {base}. Set its folder in Settings.")
    inst = "instances"
    cfgfile = base / "prismlauncher.cfg"
    if cfgfile.exists():
        m = re.search(r"^InstanceDir=(.+)$", cfgfile.read_text("utf-8", "replace"), re.M)
        if m and m.group(1).strip():
            inst = m.group(1).strip()
    p = Path(inst)
    return p if p.is_absolute() else base / p


def prism_component_version(uid, gv):
    idx = http_json("GET", f"https://meta.prismlauncher.org/v1/{uid}/index.json") or {}
    versions = idx.get("versions") or []
    match = []
    for v in versions:
        reqs = v.get("requires") or []
        mc = [r for r in reqs if r.get("uid") == "net.minecraft"]
        if mc and not any(r.get("equals") == gv for r in mc):
            continue
        match.append(v)
    if not match:
        return None
    rec = [v for v in match if v.get("recommended")]
    return (rec or match)[0]["version"]


def prism_prepare(ctx):
    inst_root = prism_instances_dir(ctx["cfg"])
    gv, loader, name = ctx["gv"], ctx["loader"], ctx["name"]
    uid = {"fabric": "net.fabricmc.fabric-loader", "quilt": "org.quiltmc.quilt-loader",
           "forge": "net.minecraftforge", "neoforge": "net.neoforged"}[loader]
    lv = prism_component_version(uid, gv)
    if not lv:
        raise UserError(f"{loader.title()} doesn't support Minecraft {gv} yet (according to Prism).")
    comps = [{"uid": "net.minecraft", "version": gv, "important": True}]
    if loader in ("fabric", "quilt"):
        comps.append({"uid": "net.fabricmc.intermediary", "version": gv, "dependencyOnly": True})
    comps.append({"uid": uid, "version": lv})
    inst = inst_root / safe_name(name)
    inst.mkdir(parents=True, exist_ok=True)
    (inst / "mmc-pack.json").write_text(json.dumps({"formatVersion": 1, "components": comps}, indent=2), "utf-8")
    cfgp = inst / "instance.cfg"
    if not cfgp.exists():
        cfgp.write_text(f"[General]\nConfigVersion=1.2\nInstanceType=OneSix\nname={ctx.get('title') or name}\niconKey=default\n", "utf-8")
    game = inst / ".minecraft"
    if not game.exists() and (inst / "minecraft").exists():
        game = inst / "minecraft"
    ctx["log"](f"Prism instance ready ({loader} {lv})")
    ctx["open"] = inst
    ctx["message"] = f"Created the Prism instance \"{ctx.get('title') or name}\". If Prism was open and you don't see it, restart Prism."
    return game / "mods"


def pack_prepare(ctx):
    ctx["stage"] = Path(tempfile.mkdtemp(prefix="modhub-"))
    ctx["lv"] = loader_version(ctx["loader"], ctx["gv"])
    return ctx["stage"] / "overrides" / "mods"


def modrinth_app_finish(ctx):
    gv, loader, name, stage = ctx["gv"], ctx["loader"], ctx["name"], ctx["stage"]
    key = {"fabric": "fabric-loader", "quilt": "quilt-loader", "forge": "forge", "neoforge": "neoforge"}[loader]
    index = {"formatVersion": 1, "game": "minecraft", "versionId": datetime.now().strftime("%Y.%m.%d"),
             "name": ctx.get("title") or name, "summary": "Made with ModHub", "files": [],
             "dependencies": {"minecraft": gv, key: ctx["lv"]}}
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = EXPORT_DIR / f"{safe_name(name)}.mrpack"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("modrinth.index.json", json.dumps(index, indent=2))
        for f in sorted((stage / "overrides").rglob("*")):
            if f.is_file() and f.name != MANIFEST_NAME:
                z.write(f, "overrides/" + f.relative_to(stage / "overrides").as_posix())
    shutil.rmtree(stage, ignore_errors=True)
    try:
        open_path(out)
        ctx["message"] = (f"Built {out.name} and sent it to the Modrinth App. Confirm the import there. "
                          "If nothing opened: Modrinth App > + (Create instance) > From file, then pick it.")
    except Exception:
        ctx["message"] = f"Built {out.name}. In the Modrinth App: + (Create instance) > From file, then pick it."
    ctx["open"] = out


def curseforge_app_finish(ctx):
    gv, loader, name, stage = ctx["gv"], ctx["loader"], ctx["name"], ctx["stage"]
    manifest = {"minecraft": {"version": gv, "modLoaders": [{"id": f"{loader}-{ctx['lv']}", "primary": True}]},
                "manifestType": "minecraftModpack", "manifestVersion": 1, "name": ctx.get("title") or name,
                "version": "1.0", "author": "ModHub", "files": [], "overrides": "overrides"}
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = EXPORT_DIR / f"{safe_name(name)}-curseforge.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        for f in sorted((stage / "overrides").rglob("*")):
            if f.is_file() and f.name != MANIFEST_NAME:
                z.write(f, "overrides/" + f.relative_to(stage / "overrides").as_posix())
    shutil.rmtree(stage, ignore_errors=True)
    ctx["open"] = out
    ctx["message"] = (f"Built {out.name}. In the CurseForge app: Minecraft > Create Custom Profile > "
                      "Import (top right), then pick this file.")


def folder_prepare(ctx):
    folder = (ctx.get("folder") or "").strip().strip('"')
    if not folder:
        raise UserError("Pick the mods folder to install into.")
    p = Path(os.path.expandvars(os.path.expanduser(folder)))
    if ctx["launcher"] == "lunar" and ctx["loader"] != "fabric":
        raise UserError("Lunar Client only runs Fabric mods. Switch the loader to Fabric.")
    if p.name.lower() != "mods" and not any(p.glob("*.jar")) and not (p / "mods").exists():
        ctx["log"](f"Note: {p} isn't called 'mods'. Installing there anyway.")
    ctx["open"] = p
    ctx["message"] = f"Copied your mods into {p}."
    if ctx["launcher"] == "lunar":
        ctx["message"] += " Lunar only loads Fabric mods it supports, so some may not show up in game."
    return p


LAUNCHERS = {
    "official": {"name": "Minecraft Launcher", "prepare": official_prepare, "finish": None, "path": "official",
                 "desc": "Adds a new profile with its own mods folder. Fabric and Quilt are fully automatic. Forge/NeoForge need the loader installed once."},
    "prism": {"name": "Prism Launcher", "prepare": prism_prepare, "finish": None, "path": "prism",
              "desc": "Creates a ready-to-play instance with the right loader."},
    "modrinth": {"name": "Modrinth App", "prepare": pack_prepare, "finish": modrinth_app_finish, "path": "modrinth_app",
                 "desc": "Builds a modpack file and opens it in the Modrinth App so you can import it."},
    "curseforge": {"name": "CurseForge App", "prepare": pack_prepare, "finish": curseforge_app_finish, "path": "curseforge_app",
                   "desc": "Builds a profile .zip. Import it with Create Custom Profile > Import."},
    "lunar": {"name": "Lunar Client", "prepare": folder_prepare, "finish": None, "path": None, "folder": True,
              "desc": "Copies Fabric mods into the Lunar mods folder you choose."},
    "folder": {"name": "Any launcher or folder", "prepare": folder_prepare, "finish": None, "path": None, "folder": True,
               "desc": "Copies mods into any mods folder. Works with every launcher."},
}


def loadout_favorites(cfg, loadout_id=None):
    lid = loadout_id if loadout_id in cfg["loadouts"] else cfg["active_loadout"]
    return lid, cfg["loadouts"][lid]["name"], cfg["loadouts"][lid]["favorites"]


def install_job(job, req, remember=True):
    gv = (req.get("version") or "").strip()
    loader = req.get("loader")
    launcher = req.get("launcher")
    if not gv:
        raise UserError("Pick a Minecraft version.")
    if loader not in LOADERS:
        raise UserError("Pick a mod loader.")
    if launcher not in LAUNCHERS:
        raise UserError("Pick a launcher.")
    with CFG_LOCK:
        cfg = json.loads(json.dumps({k: v for k, v in CFG.items() if k != "favorites"}))
        if remember:
            if gv == newest_release():  # installing the newest version counts as having seen it
                CFG["seen_newest"] = gv
            CFG["loader"] = loader
            CFG["last"] = {"version": gv, "loader": loader, "launcher": launcher,
                           "settings_from": req.get("settings_from") or "",
                           "folders": {**(CFG.get("last", {}).get("folders") or {}),
                                       **({launcher: req.get("folder")} if req.get("folder") else {})}}
            save_config(CFG)
    lid, lname, favorites = loadout_favorites(cfg, req.get("loadout"))
    if not favorites:
        raise UserError(f"The loadout \"{lname}\" is empty. Add some mods in Library first.")
    name = (req.get("name") or "").strip() or (f"ModHub {gv}" if lname == "My mods" else f"{lname} {gv}")
    L = LAUNCHERS[launcher]
    title = (req.get("title") or "").strip()[:40] or name  # what the launcher shows; name keeps the folder
    ctx = {"cfg": cfg, "gv": gv, "loader": loader, "launcher": launcher, "name": name, "title": title,
           "folder": req.get("folder"), "log": job.log}

    job.log(f"Installing {lname} for Minecraft {gv} ({loader}) -> {L['name']}")
    u0 = len(job.updates)  # this install's own changes (Update all runs several in one job)
    items = resolve(job, favorites, gv, loader, cfg.get("ports") or {})
    for it in items:
        if it["key"] in (req.get("skip") or []):
            it.update(status="off", notes=it["notes"] + ["turned off for this instance"])
    ready = [i for i in items if i["status"] == "ready"]
    if not ready:
        raise UserError(f"Nothing in \"{lname}\" has a {gv} {loader} version yet. Nothing was installed.")
    job.progress = 0.48
    mods_dir = L["prepare"](ctx)
    brought = []
    src = (req.get("settings_from") or "").strip()
    if src and launcher != "lunar":
        try:
            brought = copy_settings(Path(src), mods_dir.parent, job.log)
        except UserError as e:
            job.log(f"Couldn't bring settings along: {e}")
    job.log(f"Downloading {len(ready)} items...")
    install_mods(job, mods_dir, items, managed=not L["finish"])
    job.progress = 0.93
    problems = check_and_fix(job, mods_dir, gv, loader, managed=not L["finish"])
    if L["finish"]:
        job.progress = 0.95
        L["finish"](ctx)
    if ctx.get("open"):
        OPENABLE.add(str(ctx["open"]))
    added = sum(1 for i in items if i["status"] == "ready")
    job.log(f"Done! {added} installed.")
    install_id = record_install(req, ctx, lid, lname, mods_dir, export=bool(L["finish"]), items=items, updates=job.updates[u0:])
    return {"items": items, "message": ctx.get("message", ""), "open": str(ctx.get("open") or ""),
            "changes": job.changes, "install_id": install_id, "problems": problems, "export": bool(L["finish"]),
            "brought": brought, "updates": job.updates[u0:]}


# =========================================================================== #
# Instances ModHub installed, keeping them updated, and watching for mods that catch up
# =========================================================================== #
def record_install(req, ctx, lid, lname, mods_dir, export, items, updates=None):
    launcher = ctx["launcher"]
    folder = (req.get("folder") or "").strip()
    iid = f"{launcher}:{folder.lower() if LAUNCHERS[launcher].get('folder') else ctx['name'].lower()}"
    now = now_iso()
    rec = {"id": iid, "name": ctx.get("title") or ctx["name"], "launcher": launcher, "launcher_name": LAUNCHERS[launcher]["name"],
           "version": ctx["gv"], "loader": ctx["loader"], "loadout": lid, "loadout_name": lname,
           "folder": folder, "path": "" if export else str(mods_dir), "open": str(ctx.get("open") or ""),
           "export": export, "updated": now,
           "counts": {k: sum(1 for i in items if i["status"] == "ready" and i.get("kind", "mod") == k)
                      for k in ("mod", "resourcepack", "shader")}}
    with CFG_LOCK:
        installs = CFG.setdefault("installs", [])
        old = next((r for r in installs if r["id"] == iid), None)
        rec["installed"] = old.get("installed", now) if old else now
        if rec["name"] != ctx["name"]:
            rec["key_name"] = ctx["name"]  # the original name: it picks the folder, so it never changes
        rec["disabled"] = (old or {}).get("disabled", [])
        if not export:  # ModHub just checked this folder itself
            rec["checked_sig"] = _folder_sig(Path(mods_dir))
        if updates:  # remember the latest round of changes for "What changed"
            rec["last_changes"] = [dict(u, changelog=(u.get("changelog") or "")[:1500]) for u in updates][:40]
            rec["changes_at"] = now
        elif old:
            rec["last_changes"] = old.get("last_changes", [])
            rec["changes_at"] = old.get("changes_at")
        installs[:] = [r for r in installs if r["id"] != iid] + [rec]
        mu = CFG.get("mod_updates")
        if isinstance(mu, dict):
            mu["items"] = [u for u in mu.get("items", []) if u.get("instance") != iid]
        # watch what isn't out yet; stop watching what is
        watch = CFG.setdefault("watch", {})
        for it in items:
            if not it.get("favorite") or it["source"] != "modrinth":
                continue
            wk = f"{it['key']}|{ctx['gv']}|{ctx['loader']}"
            if it["status"] == "not_ready":
                watch[wk] = {**watch.get(wk, {}), "key": it["key"], "id": it["id"], "kind": it.get("kind", "mod"), "name": it["name"],
                             "icon": it.get("icon", ""), "url": it.get("url", ""), "version": ctx["gv"],
                             "loader": ctx["loader"], "since": watch.get(wk, {}).get("since", now)}
            else:
                watch.pop(wk, None)
                CFG["caught_up"] = [c for c in CFG.get("caught_up", [])
                                    if not (c["key"] == it["key"] and c["version"] == ctx["gv"])]
        save_config(CFG)
    return iid


def rename_instance(iid, name):
    """Give an instance a new name in ModHub and in its launcher. Its folder stays where it is."""
    name = " ".join(str(name or "").split())[:40]
    if not name:
        raise UserError("Give the instance a name.")
    if any(c in name for c in '\n\r\0'):
        raise UserError("That name has characters ModHub can't use.")
    with CFG_LOCK:
        rec = next((r for r in CFG.get("installs", []) if r["id"] == iid), None)
        if not rec:
            raise UserError("That instance isn't in the list any more.")
        if any(r["id"] != iid and r["name"].lower() == name.lower() for r in CFG["installs"]):
            raise UserError(f"You already have an instance called {name}.")
        old = rec["name"]
        launcher, path, opened = rec.get("launcher"), rec.get("path") or "", rec.get("open") or ""
        cfg = json.loads(json.dumps({k: v for k, v in CFG.items() if k != "favorites"}))
    note = ""
    if launcher == "official" and path:
        game = str(Path(path).parent)
        mc = launcher_path(cfg, "official")
        hit = False
        for pf in ("launcher_profiles.json", "launcher_profiles_microsoft_store.json"):
            p = mc / pf
            if not p.is_file():
                continue
            try:
                data = json.loads(p.read_text("utf-8"))
            except (OSError, ValueError):
                continue
            for prof in (data.get("profiles") or {}).values():
                if isinstance(prof, dict) and prof.get("gameDir") == game:
                    prof["name"] = name
                    hit = True
            if hit:
                shutil.copy2(p, p.with_suffix(".json.modhub-backup"))
                tmp = p.with_suffix(".json.modhub-tmp")
                tmp.write_text(json.dumps(data, indent=2), "utf-8")
                os.replace(tmp, p)
        note = (" If the Minecraft Launcher is open, restart it to see the new name." if hit
                else " Couldn't find its profile in the Minecraft Launcher, so only ModHub shows the new name.")
    elif launcher == "prism" and opened:
        cfgp = Path(opened) / "instance.cfg"
        if cfgp.is_file():
            text = cfgp.read_text("utf-8", "replace")
            line = "name=" + name
            text = re.sub(r"^name=.*$", lambda m: line, text, count=1, flags=re.M) if re.search(r"^name=", text, re.M) \
                else re.sub(r"^\[General\]\s*$", lambda m: "[General]\n" + line, text, count=1, flags=re.M)
            tmp = cfgp.with_name("instance.cfg.modhub-tmp")
            tmp.write_text(text, "utf-8")
            os.replace(tmp, cfgp)
            note = " If Prism is open, restart it to see the new name."
        else:
            note = " Couldn't find it in Prism, so only ModHub shows the new name."
    elif rec.get("export"):
        note = " The next pack you build for it uses the new name."
    with CFG_LOCK:
        rec = next((r for r in CFG.get("installs", []) if r["id"] == iid), None)
        if rec:
            rec.setdefault("key_name", old if not rec.get("key_name") else rec["key_name"])
            rec["name"] = name
            if rec["key_name"] == name:
                rec.pop("key_name")
            for c in CFG.get("crashes", []) or []:
                if isinstance(c, dict) and c.get("install_id") == iid:
                    c["instance"] = name
            save_config(CFG)
    return {"message": f"Renamed {old} to {name}." + note, **state()}


def install_request(rec):
    return {"version": rec["version"], "loader": rec["loader"], "launcher": rec["launcher"],
            "name": rec.get("key_name") or rec["name"], "title": rec["name"], "folder": rec.get("folder"), "loadout": rec.get("loadout"),
            "skip": rec.get("disabled") or []}


def update_instance_job(job, iid):
    with CFG_LOCK:
        rec = next((r for r in CFG.get("installs", []) if r["id"] == iid), None)
    if not rec:
        raise UserError("ModHub doesn't know that instance any more.")
    if not rec["export"] and rec.get("path") and not Path(rec["path"]).parent.exists():
        raise UserError(f"{rec['name']}'s folder is gone. Remove it from the list, or install it again.")
    res = install_job(job, install_request(rec), remember=False)
    return {**res, "instance": rec["name"]}


def check_instance_job(job, iid):
    with CFG_LOCK:
        rec = next((r for r in CFG.get("installs", []) if r["id"] == iid), None)
    if not rec or rec["export"] or not rec.get("path"):
        raise UserError("ModHub can only check instances it installed into a folder.")
    folder = Path(rec["path"])
    if not folder.is_dir():
        raise UserError(f"{rec['name']}'s mods folder is gone.")
    problems = check_and_fix(job, folder, rec["version"], rec["loader"], managed=True)
    _set_checked(iid, _folder_sig(folder))
    return {"problems": problems, "install_id": iid, "instance": rec["name"]}


def turn_off_mod(iid, file):
    """Turn a mod off in one instance (renamed to .disabled, which the game skips) and stop re-adding it."""
    with CFG_LOCK:
        rec = next((r for r in CFG.get("installs", []) if r["id"] == iid), None)
    if not rec or not rec.get("path"):
        raise UserError("ModHub can't change that instance.")
    folder = Path(rec["path"]).resolve()
    target = (folder / Path(file).name).resolve()
    if target.parent != folder or not target.exists() or target.suffix.lower() != ".jar":
        raise UserError("That mod isn't in this instance any more.")
    try:
        manifest = json.loads((folder / MANIFEST_NAME).read_text("utf-8"))
    except Exception:
        manifest = {}
    key = next((k for k, v in manifest.items() if v == target.name), None)
    os.replace(target, target.with_name(target.name + ".disabled"))
    with CFG_LOCK:
        for r in CFG.get("installs", []):
            if r["id"] == iid and key and key not in r.setdefault("disabled", []):
                r["disabled"].append(key)
        save_config(CFG)
    return {"ok": True, "file": target.name}


def update_all_job(job):
    with CFG_LOCK:
        recs = [r for r in CFG.get("installs", []) if not r["export"]]
    if not recs:
        raise UserError("There's nothing to update yet. Instances appear here after you install.")
    summary = []
    for n, rec in enumerate(recs, 1):
        job.log(f"--- {rec['name']} ({n} of {len(recs)})")
        before = len(job.changes)
        try:
            res = install_job(job, install_request(rec), remember=False)
            summary.append({"name": rec["name"], "changes": job.changes[before:], "install_id": rec["id"],
                            "problems": res.get("problems") or [], "updates": res.get("updates") or []})
        except UserError as e:
            summary.append({"name": rec["name"], "error": str(e)})
        job.progress = n / len(recs)
    return {"summary": summary}


WATCH_SECONDS = 60 * 60


def watch_loaders(kind, loader):
    return {"resourcepack": ["minecraft"], "shader": ["iris", "optifine", "canvas"]}.get(kind) or search_loaders(loader)


def check_watched():
    """See whether any mod that wasn't out yet has caught up."""
    with CFG_LOCK:
        watching = dict(CFG.get("watch") or {})
    found = []
    for wk, w in watching.items():
        try:
            v = mr_latest_for(w["id"], watch_loaders(w["kind"], w["loader"]), w["version"])
        except Exception:
            continue
        if v:
            found.append((wk, {**w, "at": now_iso(), "release": v.get("version_number", "")}))
    if found:
        with CFG_LOCK:
            for wk, c in found:
                CFG["watch"].pop(wk, None)
                CFG["caught_up"] = [x for x in CFG.get("caught_up", [])
                                    if not (x["key"] == c["key"] and x["version"] == c["version"])] + [c]
            save_config(CFG)
        for _, c in found:
            print(f"{c['name']} is now out for Minecraft {c['version']}")
            if c.get("auto"):
                watch_auto_add(c)
    return [c for _, c in found]


def watch_add(mod, version, loader, auto=False):
    """Tap the bell: keep an eye on a mod that isn't out for this version yet."""
    pid = str(mod.get("id") or "")
    version = str(version or "").strip()
    if not re.fullmatch(r"[\w.-]{1,64}", pid) or not re.fullmatch(r"[\w.+-]{1,40}", version):
        raise UserError("Pick a Minecraft version first.")
    loader = loader if loader in LOADERS else "fabric"
    kind = mod.get("kind") if mod.get("kind") in ("resourcepack", "shader") else "mod"
    key = f"modrinth:{pid}"
    wk = f"{key}|{version}|{loader}"
    with CFG_LOCK:
        w = CFG.setdefault("watch", {})
        w[wk] = {**w.get(wk, {}), "key": key, "id": pid, "kind": kind, "name": str(mod.get("name") or pid)[:80],
                 "icon": str(mod.get("icon") or "")[:400], "url": str(mod.get("url") or "")[:400], "slug": str(mod.get("slug") or "")[:80],
                 "desc": str(mod.get("desc") or "")[:300], "version": version, "loader": loader,
                 "since": w.get(wk, {}).get("since") or now_iso(), "manual": True, "auto": bool(auto)}
        save_config(CFG)
    return state()


def watch_auto_add(c):
    """It's out and you asked ModHub to add it: put it in your library, then into your instances for that version."""
    fav = {"source": "modrinth", "id": c["id"], "slug": c.get("slug", ""), "name": c["name"], "icon": c.get("icon", ""),
           "desc": c.get("desc", ""), "url": c.get("url", ""), "kind": c.get("kind", "mod")}
    with CFG_LOCK:
        if not any(f.get("source") == "modrinth" and str(f["id"]) == str(c["id"]) for f in CFG["favorites"]):
            CFG["favorites"].append(fav)
        for x in CFG.get("caught_up", []):
            if x["key"] == c["key"] and x["version"] == c["version"]:
                x["auto_added"] = True
        has = any(r["version"] == c["version"] and not r["export"] for r in CFG.get("installs", []))
        save_config(CFG)
    if has:
        start_job(apply_caught_up_job, c["key"], c["version"])


def watch_loop():
    time.sleep(90)
    while True:
        try:
            check_watched()
        except Exception:
            traceback.print_exc()
        time.sleep(WATCH_SECONDS)


def apply_caught_up_job(job, key, version):
    """Add a mod that just came out to every instance of that version whose loadout has it."""
    with CFG_LOCK:
        c = next((x for x in CFG.get("caught_up", []) if x["key"] == key and x["version"] == version), None)
        recs = [r for r in CFG.get("installs", [])
                if r["version"] == version and not r["export"]
                and (c is None or r["loader"] == c.get("loader", r["loader"]))
                and any(f"{f['source']}:{f['id']}" == key for f in CFG["loadouts"].get(r.get("loadout"), {}).get("favorites", []))]
    if not recs:
        raise UserError("None of your instances for that version use this mod. Install for it from the Install page.")
    done = []
    for rec in recs:
        job.log(f"--- {rec['name']}")
        install_job(job, install_request(rec), remember=False)
        done.append(rec["name"])
    with CFG_LOCK:
        CFG["caught_up"] = [x for x in CFG.get("caught_up", []) if not (x["key"] == key and x["version"] == version)]
        save_config(CFG)
    return {"instances": done, "changes": job.changes}


def loadouts_view(cfg):
    return [{"id": k, "name": v["name"], "count": len(v["favorites"]), "cv": _cover_version(v),
             "mat": (v.get("cover") or {}).get("mat"), "custom": bool((v.get("cover") or {}).get("custom")),
             "cover": {kk: vv for kk, vv in (v.get("cover") or {}).items() if kk in ("mat", "hex", "pattern", "emblem", "letter")}}
            for k, v in cfg["loadouts"].items()]


def import_job(job, folder):
    p = Path(os.path.expandvars(os.path.expanduser((folder or "").strip().strip('"'))))
    if not p.is_dir():
        raise UserError(f"Folder not found: {p}")
    jars = sorted(x for x in p.iterdir() if x.suffix.lower() == ".jar")
    packs_dir = p.parent / "resourcepacks" if p.name.lower() == "mods" else p / "resourcepacks"
    packs = sorted(x for x in packs_dir.iterdir() if x.suffix.lower() == ".zip") if packs_dir.is_dir() else []
    shaders_dir = p.parent / "shaderpacks" if p.name.lower() == "mods" else p / "shaderpacks"
    shaders = sorted(x for x in shaders_dir.iterdir() if x.suffix.lower() == ".zip") if shaders_dir.is_dir() else []
    if p.name.lower() == "resourcepacks":
        packs, jars, shaders = sorted(x for x in p.iterdir() if x.suffix.lower() == ".zip"), [], []
    if p.name.lower() == "shaderpacks":
        shaders, jars, packs = sorted(x for x in p.iterdir() if x.suffix.lower() == ".zip"), [], []
    if not jars and not packs and not shaders:
        raise UserError("No mods (.jar), resource packs or shaders (.zip) in that folder.")
    job.log(f"Reading {len(jars)} mods, {len(packs)} resource packs and {len(shaders)} shaders...")
    files = jars + packs + shaders
    hashes = {sha1_of(f): f for f in files}
    job.progress = 0.4
    cur = {}
    for c in chunks(list(hashes), 100):
        cur.update(http_json("POST", f"{MODRINTH}/version_files", {"hashes": c, "algorithm": "sha1"}) or {})
    projects = mr_projects(sorted({v["project_id"] for v in cur.values()})) if cur else {}
    found = [mr_fav(pr) for pr in projects.values()]
    unknown = [f for h, f in hashes.items() if h not in cur]
    job.progress = 0.8
    loader = guess_loader(jars)
    with CFG_LOCK:
        have = {(f["source"], str(f["id"])) for f in CFG["favorites"]}
        new = [f for f in found if (f["source"], str(f["id"])) not in have]
        for f in new:
            CFG["favorites"].append({k: f.get(k) for k in ("source", "id", "slug", "name", "icon", "desc", "url", "kind")})
        if loader:
            CFG["loader"] = loader
            CFG.setdefault("last", {})["loader"] = loader
        save_config(CFG)
    job.log(f"Added {len(new)} to your library.")
    return {"added": [f["name"] for f in new], "already": len(found) - len(new), "loader": loader,
            "unknown": [{"name": f.name, "path": str(f), "guess": guess_file_version(f)} for f in unknown],
            "folder_version": guess_folder_version(p)}


# =========================================================================== #
# Your own files (for example mods and resource packs downloaded from CurseForge)
# =========================================================================== #
MC_VERSION_RE = re.compile(r"(?<![\d.])(1\.\d{1,2}(?:\.\d{1,2})?|2\d\.\d{1,2}(?:\.\d{1,2})?)(?![\d])")


def _known_versions():
    return [v["v"] for v in (VERSIONS_CACHE.get("list") or [])]


def _pick_version(cands):
    known = _known_versions()
    cands = [c for c in cands if c]
    for c in cands:
        if not known or c in known:
            return c
    return cands[0] if cands else None


def read_file_info(path: Path, display_name=None):
    """Name, kind, in-game id, icon and Minecraft version, read from inside a .jar or .zip."""
    shown = Path(display_name or path.name)
    info = {"name": shown.stem, "kind": "mod" if path.suffix.lower() == ".jar" else "resourcepack",
            "mod_ids": [], "icon": "", "version": None}
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            icon_path, cands = None, []
            if path.suffix.lower() == ".zip" and any(re.search(r"(^|/)shaders/[^/]+\.(fsh|vsh|glsl|csh|gsh|properties)$", n) for n in names):
                info["kind"] = "shader"
            elif "pack.mcmeta" in names and path.suffix.lower() == ".zip":
                info["kind"] = "resourcepack"
                icon_path = "pack.png" if "pack.png" in names else None
                try:
                    desc = json.loads(zread(z, "pack.mcmeta").decode("utf-8", "replace")).get("pack", {}).get("description")
                    if isinstance(desc, str) and desc.strip() and len(desc) < 80:
                        info["desc"] = re.sub(r"§.", "", desc)
                except Exception:
                    pass
            if "fabric.mod.json" in names or "quilt.mod.json" in names:
                meta_name = "quilt.mod.json" if "quilt.mod.json" in names else "fabric.mod.json"
                try:
                    meta = json.loads(zread(z, meta_name).decode("utf-8", "replace"), strict=False)
                    if meta_name == "quilt.mod.json":
                        ql = meta.get("quilt_loader", {})
                        info["mod_ids"] = [ql.get("id")]
                        md = ql.get("metadata", {})
                        info["name"] = md.get("name") or info["name"]
                        icon = md.get("icon")
                        deps = ql.get("depends", [])
                        for d in deps if isinstance(deps, list) else []:
                            if isinstance(d, dict) and d.get("id") == "minecraft":
                                cands += MC_VERSION_RE.findall(json.dumps(d.get("versions", "")))
                    else:
                        info["mod_ids"] = [meta.get("id")]
                        info["name"] = meta.get("name") or info["name"]
                        icon = meta.get("icon")
                        cands += MC_VERSION_RE.findall(json.dumps((meta.get("depends") or {}).get("minecraft", "")))
                    if isinstance(icon, dict) and icon:
                        icon = icon[sorted(icon, key=lambda k: int(k) if str(k).isdigit() else 0)[-1]]
                    icon_path = icon if isinstance(icon, str) else icon_path
                except Exception:
                    pass
            for toml in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml"):
                if toml in names:
                    text = zread(z, toml).decode("utf-8", "replace")
                    info["mod_ids"] = re.findall(r'^\s*modId\s*=\s*"([^"]+)"', text, re.M)[:1] or info["mod_ids"]
                    m = re.search(r'^\s*displayName\s*=\s*"([^"]+)"', text, re.M)
                    if m:
                        info["name"] = m.group(1)
                    m = re.search(r'^\s*logoFile\s*=\s*"([^"]+)"', text, re.M)
                    if m:
                        icon_path = m.group(1)
                    m = re.search(r'modId\s*=\s*"minecraft"[^\[]*?versionRange\s*=\s*"([^"]+)"', text, re.S)
                    if m:
                        cands += MC_VERSION_RE.findall(m.group(1))
                    break
            if icon_path and icon_path.lstrip("/") in names:
                data = zread(z, icon_path.lstrip("/"))
                if len(data) < 150_000 and data[:8] == b"\x89PNG\r\n\x1a\n":
                    import base64
                    info["icon"] = "data:image/png;base64," + base64.b64encode(data).decode()
            # the file name usually says the version too, e.g. jei-1.21.1-forge-19.jar
            info["version"] = _pick_version(MC_VERSION_RE.findall(shown.name) + cands)
    except (zipfile.BadZipFile, OSError):
        raise UserError(f"{shown.name} isn't a valid mod, resource pack or shader file.")
    info["mod_ids"] = [m for m in info["mod_ids"] if m]
    return info


def guess_file_version(path: Path):
    try:
        return read_file_info(path).get("version")
    except UserError:
        return None


def guess_folder_version(folder: Path):
    """The Minecraft version of the instance a mods folder belongs to, when the launcher says so."""
    inst = folder.parent
    for up in (inst, inst.parent):
        pack = up / "mmc-pack.json"  # Prism
        if pack.exists():
            try:
                for c in json.loads(pack.read_text("utf-8")).get("components", []):
                    if c.get("uid") == "net.minecraft":
                        return c.get("version")
            except Exception:
                pass
        prof = up / "profile.json"  # Modrinth App
        if prof.exists():
            try:
                d = json.loads(prof.read_text("utf-8"))
                return d.get("game_version") or (d.get("metadata") or {}).get("game_version")
            except Exception:
                pass
    m = MC_VERSION_RE.findall(str(folder))
    return m[-1] if m else None


def local_file_for(fav, gv):
    files = fav.get("files") or []
    exact = [f for f in files if f.get("version") == gv]
    if exact:
        return exact[-1]
    anyv = [f for f in files if f.get("version") == "any"]
    return anyv[-1] if anyv else None


def add_local_file(src: Path, filename: str, version=None, item_id=None, explicit_version=False):
    """Keep a copy of a file you added and put it in your library."""
    info = read_file_info(src, filename)
    if info["kind"] in ("resourcepack", "shader") and not explicit_version:
        version = "any"  # packs and shaders usually work across versions; you can still pin one
    version = version or info["version"] or ("any" if info["kind"] in ("resourcepack", "shader") else None)
    with CFG_LOCK:
        favs = CFG["favorites"]
        item = next((f for f in favs if f.get("source") == "local" and f["id"] == item_id), None) if item_id else None
        if not item and info["mod_ids"]:
            item = next((f for f in favs if f.get("source") == "local" and
                         set(f.get("mod_ids") or []) & set(info["mod_ids"])), None)
        if not item:
            item = next((f for f in favs if f.get("source") == "local" and f.get("from_curseforge")
                         and f["name"].strip().lower() == info["name"].strip().lower()), None)
        if not item:
            item = {"source": "local", "id": uuid.uuid4().hex[:12], "name": info["name"], "icon": info["icon"],
                    "desc": info.get("desc", ""), "url": "", "kind": info["kind"], "files": [],
                    "mod_ids": info["mod_ids"]}
            favs.append(item)
        item.setdefault("files", [])
        if info["icon"] and not item.get("icon", "").startswith(("data:", "https:")):
            item["icon"] = info["icon"]
        item["mod_ids"] = item.get("mod_ids") or info["mod_ids"]
        folder = LOCAL_DIR / item["id"]
        folder.mkdir(parents=True, exist_ok=True)
        safe = safe_name(Path(filename).name)
        if not safe.lower().endswith((".jar", ".zip")):
            safe += src.suffix
        shutil.copy2(src, folder / safe)
        item["files"] = [f for f in item["files"] if f["file"] != safe]
        item["files"].append({"file": safe, "version": version or "unknown", "added": now_iso()})
        save_config(CFG)
        return {"item": item, "file": safe, "version": version, "guessed": bool(info["version"])}


def set_local_version(item_id, file, version):
    with CFG_LOCK:
        item = next((f for f in CFG["favorites"] if f.get("source") == "local" and f["id"] == item_id), None)
        if not item:
            raise UserError("That item isn't in your library any more.")
        for f in item.get("files", []):
            if f["file"] == file:
                f["version"] = (version or "").strip() or "unknown"
        save_config(CFG)
        return item


def remove_local_file(item_id, file):
    with CFG_LOCK:
        item = next((f for f in CFG["favorites"] if f.get("source") == "local" and f["id"] == item_id), None)
        if not item:
            raise UserError("That item isn't in your library any more.")
        item["files"] = [f for f in item.get("files", []) if f["file"] != file]
        try:
            (LOCAL_DIR / item_id / file).unlink()
        except OSError:
            pass
        save_config(CFG)
        return item


# =========================================================================== #
# Making things easy: find existing mods folders, native folder pickers
# =========================================================================== #
def guess_loader(jars):
    from collections import Counter
    votes = Counter()
    for j in jars:
        try:
            with zipfile.ZipFile(j) as z:
                names = set(z.namelist())
        except Exception:
            continue
        if "quilt.mod.json" in names:
            votes["quilt"] += 1
        elif "fabric.mod.json" in names:
            votes["fabric"] += 1
        elif "META-INF/neoforge.mods.toml" in names:
            votes["neoforge"] += 1
        elif "META-INF/mods.toml" in names:
            votes["forge"] += 1
    if not votes:
        return None
    if votes["quilt"] and votes["quilt"] + votes["fabric"] >= max(votes.values()):
        return "quilt"
    return votes.most_common(1)[0][0]


def _jar_count(p: Path):
    try:
        return sum(1 for x in p.iterdir() if x.suffix.lower() == ".jar")
    except OSError:
        return 0


def find_mod_folders(cfg):
    """Mods folders your launchers already have, so you can import with one click."""
    found = []

    def add(name, launcher, path):
        path = Path(path)
        n = _jar_count(path) if path.is_dir() else 0
        if n:
            found.append({"name": name, "launcher": launcher, "path": str(path), "count": n,
                          "modified": path.stat().st_mtime})

    mc = launcher_path(cfg, "official")
    add("Default (.minecraft)", "Minecraft Launcher", mc / "mods")
    for d in sorted((mc / "modhub-instances").glob("*")) if (mc / "modhub-instances").is_dir() else []:
        add(d.name, "Minecraft Launcher", d / "mods")
    try:
        prism = prism_instances_dir(cfg)
    except UserError:
        prism = None
    if prism and prism.is_dir():
        for inst in sorted(prism.iterdir()):
            name = inst.name
            cfgf = inst / "instance.cfg"
            if cfgf.exists():
                m = re.search(r"^name=(.+)$", cfgf.read_text("utf-8", "replace"), re.M)
                name = m.group(1).strip() if m else name
            for sub in (".minecraft", "minecraft"):
                if (inst / sub / "mods").is_dir():
                    add(name, "Prism Launcher", inst / sub / "mods")
                    break
    mra = launcher_path(cfg, "modrinth_app") / "profiles"
    if mra.is_dir():
        for prof in sorted(mra.iterdir()):
            add(prof.name, "Modrinth App", prof / "mods")
    cfa = launcher_path(cfg, "curseforge_app") / "Instances"
    if cfa.is_dir():
        for inst in sorted(cfa.iterdir()):
            add(inst.name, "CurseForge App", inst / "mods")
    lunar = Path.home() / ".lunarclient" / "profiles"
    if lunar.is_dir():
        for d1 in (x for x in lunar.iterdir() if x.is_dir()):
            for d2 in [d1, *(x for x in d1.iterdir() if x.is_dir())]:
                if (d2 / "mods").is_dir():
                    add(" ".join(d2.relative_to(lunar).parts), "Lunar Client", d2 / "mods")
    found.sort(key=lambda f: f["modified"], reverse=True)
    return found[:30]


def pick_path(kind="folder", title="Choose a folder", start=""):
    """Show the computer's own folder/file picker. Returns the chosen path, or None if cancelled."""
    system = platform.system()
    start = start if start and Path(start).exists() else ""
    if system == "Windows":
        if kind == "folder":
            ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; "
                  "$f = New-Object System.Windows.Forms.FolderBrowserDialog; $f.Description = $env:MH_TITLE; "
                  "$f.ShowNewFolderButton = $true; if ($env:MH_START) { $f.SelectedPath = $env:MH_START }; "
                  "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true}; "
                  "if ($f.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($f.SelectedPath) }")
        else:
            ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; "
                  "$f = New-Object System.Windows.Forms.OpenFileDialog; $f.Title = $env:MH_TITLE; "
                  "$f.Filter = $env:MH_FILTER; if ($env:MH_START) { $f.InitialDirectory = $env:MH_START }; "
                  "$o = New-Object System.Windows.Forms.Form -Property @{TopMost=$true}; "
                  "if ($f.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($f.FileName) }")
        r = subprocess.run(["powershell", "-STA", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           env={**os.environ, "MH_TITLE": title, "MH_START": start,
                                "MH_FILTER": "ModHub (modhub*.py)|modhub*.py" if kind == "py" else "Mod files (*.jar)|*.jar"},
                           capture_output=True,
                           creationflags=0x08000000, timeout=1800)
        out = r.stdout.decode("utf-8", "replace").strip()
        return out or None
    if system == "Darwin":
        what = "folder" if kind == "folder" else ('file of type {"py", "public.python-script"}' if kind == "py"
                                                      else 'file of type {"jar", "public.data"}')
        loc = f' default location (POSIX file "{start}")' if start else ""
        safe_title = title.replace('"', "'")
        r = subprocess.run(["osascript", "-e", f'POSIX path of (choose {what} with prompt "{safe_title}"{loc})'],
                           capture_output=True, text=True, timeout=1800)
        return r.stdout.strip() or None
    if shutil.which("zenity"):
        args = ["zenity", "--file-selection", f"--title={title}"]
        args += ["--directory"] if kind == "folder" else (["--file-filter=ModHub | modhub*.py"] if kind == "py"
                                                          else ["--file-filter=Mod files | *.jar"])
        if start:
            args.append(f"--filename={start.rstrip('/')}/")
        r = subprocess.run(args, capture_output=True, text=True, timeout=1800)
        return r.stdout.strip() or None
    if shutil.which("kdialog"):
        args = ["kdialog", "--title", title]
        args += ["--getexistingdirectory", start or str(Path.home())] if kind == "folder" \
            else ["--getopenfilename", start or str(Path.home()), "*.py" if kind == "py" else "*.jar"]
        r = subprocess.run(args, capture_output=True, text=True, timeout=1800)
        return r.stdout.strip() or None
    raise UserError("Couldn't open a folder picker on this computer. Paste the path into the box instead.")


PICK_LOCK = threading.Lock()


# =========================================================================== #
# Porting a mod with Claude Code
# =========================================================================== #
def find_port(ports, key, gv, loader):
    for p in ports.values():
        if p.get("key") == key and p.get("version") == gv and p.get("jar") and Path(p["jar"]).exists() \
                and (p.get("loader") == loader or (loader == "quilt" and p.get("loader") == "fabric")):
            return p
    return None


def normalize_repo(url):
    """Turn a project's source link into something `git clone` accepts."""
    if not url:
        return None
    u = urllib.parse.urlparse(url.strip())
    if u.scheme not in ("https", "http") or not u.netloc:
        return None
    parts = [p for p in u.path.split("/") if p]
    host = u.netloc.lower()
    if host in ("github.com", "www.github.com", "codeberg.org", "gitea.com") and len(parts) >= 2:
        name = re.sub(r"\.git$", "", parts[1])
        return "https://" + host.replace("www.", "") + "/" + parts[0] + "/" + name
    if "gitlab" in host:
        path = u.path.split("/-/")[0].rstrip("/")
        return f"https://{host}{path}"
    if host.endswith("sourcehut.org") or host.startswith("git."):
        return url.split("/tree/")[0]
    return None


def fresh_path():
    """The PATH as it is *now*. A program started before you changed PATH keeps the old one,
    so on Windows we re-read it from the registry, and everywhere we add the usual install folders."""
    parts = os.environ.get("PATH", "").split(os.pathsep)
    home = Path.home()
    if platform.system() == "Windows":
        try:
            import winreg
            for root, sub in ((winreg.HKEY_CURRENT_USER, "Environment"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
                try:
                    with winreg.OpenKey(root, sub) as k:
                        val, _ = winreg.QueryValueEx(k, "Path")
                        parts += os.path.expandvars(val).split(";")
                except OSError:
                    pass
        except ImportError:
            pass
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        parts += [str(home / ".local" / "bin"), str(appdata / "npm"), str(local / "Microsoft" / "WinGet" / "Links"),
                  r"C:\Program Files\Git\cmd", str(local / "Programs" / "Git" / "cmd")]
    else:
        parts += [str(home / ".local" / "bin"), str(home / ".claude" / "local"), str(home / ".npm-global" / "bin"),
                  "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"]
    seen, out = set(), []
    for x in parts:
        x = x.strip().strip('"')
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return os.pathsep.join(out)


def find_tool(name):
    return shutil.which(name, path=fresh_path())


def tool_status():
    return {"git": bool(find_tool("git")), "claude": bool(find_tool("claude")), "java": bool(find_tool("java"))}


def port_info(key, gv, loader):
    source, pid = key.split(":", 1)
    info = {"key": key, "version": gv, "loader": loader, "tools": tool_status()}
    if source != "modrinth":
        raise UserError("Porting works for mods from Modrinth. For your own files, look for a newer file instead.")
    p = http_json("GET", f"{MODRINTH}/project/{pid}")
    if not p:
        raise UserError("Couldn't find that mod on Modrinth.")
    lic = p.get("license") or {}
    gvs = [g for g in p.get("game_versions") or [] if re.match(r"^\d+(\.\d+)+$", g)]
    info.update(name=p.get("title"), slug=p.get("slug"), url=mr_fav(p)["url"], icon=p.get("icon_url") or "",
                source_url=p.get("source_url") or "", license=lic.get("name") or lic.get("id") or "Unknown",
                license_id=(lic.get("id") or "").lower(), latest=gvs[-1] if gvs else "")
    info["repo"] = normalize_repo(info["source_url"])
    info["all_rights_reserved"] = "all-rights-reserved" in info["license_id"] or info["license_id"] == "arr"
    return info


def port_task_text(info):
    loader, gv = info["loader"], info["version"]
    docs = {"fabric": "https://fabricmc.net/develop/", "quilt": "https://quiltmc.org/en/usage/latest-versions/",
            "forge": "https://files.minecraftforge.net/", "neoforge": "https://projects.neoforged.net/neoforged/neoforge"}[loader]
    return f"""# Port task from ModHub

Port **{info['name']}** to Minecraft **{gv}** using the **{loader}** loader, so the person who started this
can use it in their own modpack.

- Mod page: {info['url']}
- Source code: {info['repo']}
- License: {info['license']}
- Newest Minecraft version it officially supports: {info.get('latest') or 'unknown'}

## Steps
1. Get to know the repo: the Gradle build files, `gradle.properties`, and the mod metadata
   (`fabric.mod.json`, `quilt.mod.json`, `META-INF/mods.toml` or `META-INF/neoforge.mods.toml`).
   Run `git branch -a`. If a branch is closer to {gv} or {loader} than the default one, start from it
   (the clone is shallow, so run `git fetch --unshallow` first if you need history or other branches).
2. Look up the right versions for Minecraft {gv}: the {loader} loader, mappings and API ({docs}).
   Update the build files and the Minecraft version range in the mod metadata.
3. Build with the Gradle wrapper (`./gradlew build`, or `gradlew.bat build` on Windows). Fix compile errors
   one at a time with the smallest change that works, in the existing code style. When an API changed,
   port to the new API rather than deleting the feature.
4. If a feature really can't be ported, disable just that part and write it down in `PORT_NOTES.md`.
5. When the build succeeds, copy the finished mod jar (not the `-sources` or `-dev` jar) into a folder
   named `{PORT_OUTPUT}` at the root of this repo. ModHub watches that folder and picks it up automatically.
6. Finish `PORT_NOTES.md`: what you changed, what you couldn't test, and anything you disabled.

## Rules
- This is for personal use only. Don't push, publish or upload anything. Don't change the license, credits or mod id.
- Only change files inside this folder.
- If the port turns out to be huge (for example, the mod depends on systems the game rewrote), stop,
  explain why in `PORT_NOTES.md`, and say so instead of forcing it.
- If a tool is missing (for example, the JDK version the build needs), say exactly what to install and where to get it.
"""


def launch_claude(folder: Path):
    """Open a terminal window running Claude Code in `folder`. Returns the command, for showing if it fails."""
    import shlex
    system = platform.system()
    claude = find_tool("claude") or "claude"
    env = {**os.environ, "PATH": fresh_path()}
    shown = f'cd "{folder}" && "{claude}" "{CLAUDE_PROMPT}"'
    try:
        if system == "Windows":
            CREATE_NEW_CONSOLE = 0x00000010
            if claude.lower().endswith((".cmd", ".bat")):
                cmd = ["cmd", "/c", claude, CLAUDE_PROMPT]
            else:
                cmd = [claude, CLAUDE_PROMPT]
            subprocess.Popen(cmd, cwd=str(folder), env=env, creationflags=CREATE_NEW_CONSOLE)
            return {"launched": True, "command": shown}
        inner = (f"export PATH={shlex.quote(env['PATH'])}; cd {shlex.quote(str(folder))} && "
                 f"{shlex.quote(claude)} {shlex.quote(CLAUDE_PROMPT)}")
        if system == "Darwin":
            esc = inner.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{esc}"',
                              "-e", 'tell application "Terminal" to activate'])
            return {"launched": True, "command": shown}
        for term, args in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
                           ("xfce4-terminal", ["-x"]), ("kitty", []), ("alacritty", ["-e"]), ("xterm", ["-e"])):
            if shutil.which(term):
                subprocess.Popen([term, *args, "bash", "-lc", inner + "; exec bash"])
                return {"launched": True, "command": shown}
    except Exception:
        traceback.print_exc()
    return {"launched": False, "command": shown}


def port_start_job(job, key, gv, loader):
    tools = tool_status()
    if not tools["git"]:
        raise UserError("Porting needs Git. Install it from https://git-scm.com/downloads, then try again.")
    if not tools["claude"]:
        raise UserError("Porting needs Claude Code. Install it from https://claude.com/claude-code, then try again.")
    info = port_info(key, gv, loader)
    if not info["repo"]:
        raise UserError(f"{info['name']} doesn't link to public source code, so there's nothing to port from.")
    pid = f"{safe_name(info['slug'] or key.replace(':', '-'))}-{gv}-{loader}".replace(" ", "-")
    folder = PORTS_DIR / pid
    PORTS_DIR.mkdir(parents=True, exist_ok=True)
    job.progress = 0.2
    if not (folder / ".git").exists():
        job.log(f"Downloading the source of {info['name']} from {info['repo']}...")
        r = subprocess.run([find_tool("git") or "git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                            "clone", "--depth", "1", "--", info["repo"], str(folder)],
                           capture_output=True, text=True, timeout=600,
                           creationflags=0x08000000 if platform.system() == "Windows" else 0)
        if r.returncode != 0:
            raise UserError(f"Couldn't download the source code: {(r.stderr or r.stdout).strip()[-300:]}")
    else:
        job.log("Source already downloaded, reusing it.")
    (folder / PORT_TASK_FILE).write_text(port_task_text(info), "utf-8")
    job.progress = 0.8
    with CFG_LOCK:
        CFG.setdefault("ports", {})[pid] = {
            "id": pid, "key": key, "name": info["name"], "icon": info.get("icon", ""), "url": info["url"],
            "version": gv, "loader": loader, "dir": str(folder), "repo": info["repo"],
            "license": info["license"], "created": now_iso(), "jar": None}
        save_config(CFG)
    launch = launch_claude(folder)
    job.log("Opened Claude Code in a new terminal window." if launch["launched"]
            else "Couldn't open a terminal automatically. Run the command shown in ModHub.")
    OPENABLE.add(str(folder))
    return {"id": pid, **launch}


def ports_view():
    """List ports, picking up any jar Claude has finished since we last looked."""
    with CFG_LOCK:
        changed = False
        out = []
        for p in (CFG.get("ports") or {}).values():
            folder = Path(p["dir"])
            if folder.exists():
                OPENABLE.add(str(folder))
            jars = sorted((folder / PORT_OUTPUT).glob("*.jar"), key=lambda j: j.stat().st_mtime) if folder.exists() else []
            jars = [j for j in jars if not re.search(r"-(sources|dev|javadoc)\.jar$", j.name)]
            jar = str(jars[-1]) if jars else (p.get("jar") if p.get("jar") and Path(p["jar"]).exists() else None)
            if jar != p.get("jar"):
                p["jar"] = jar
                changed = True
            notes = folder / "PORT_NOTES.md"
            status = "built" if jar else ("missing" if not folder.exists() else "working")
            if p.get("engine") == "builtin" and status == "working":
                status = "working" if p["id"] in PORT_RUNS else {"working": "stopped", "done": "stopped"}.get(p.get("state"), p.get("state") or "stopped")
            out.append({**p, "status": status, "notes": notes.read_text("utf-8", "replace")[:4000] if notes.exists() else ""})
        if changed:
            save_config(CFG)
    out.sort(key=lambda p: p.get("created", ""), reverse=True)
    return {"ports": out, "tools": tool_status(), "command_prompt": CLAUDE_PROMPT,
            "ai": port_settings() if "modport" in FEATURES else None}


# =========================================================================== #
# Port with ModHub (beta): ModHub ports the mod itself, using the person's own
# free Gemini key. No Claude Code, Git or Java to install.
# =========================================================================== #
GEMINI_API = os.environ.get("MODHUB_GEMINI_API", "https://generativelanguage.googleapis.com").rstrip("/")
PORT_TURNS = 150
PORT_RUNS = {}  # port id -> {"thread", "stop", "tools"}
PORT_GAP = 4.5  # seconds between requests, to stay inside the free per-minute limit
_GEMINI_LAST = [0.0]
_GEMINI_LOCK = threading.Lock()
JAVA_DIR = DATA_DIR / "java"
PORT_FETCH_HOSTS = ("meta.fabricmc.net", "maven.fabricmc.net", "fabricmc.net", "docs.fabricmc.net", "maven.neoforged.net",
                    "projects.neoforged.net", "docs.neoforged.net", "files.minecraftforge.net", "maven.minecraftforge.net",
                    "meta.quiltmc.org", "maven.quiltmc.org", "quiltmc.org", "api.modrinth.com", "maven.parchmentmc.org",
                    "parchmentmc.org", "piston-meta.mojang.com", "launchermeta.mojang.com", "raw.githubusercontent.com",
                    "github.com", "api.github.com", "docs.gradle.org", "services.gradle.org", "maven.terraformersmc.com",
                    "maven.shedaniel.me", "maven.architectury.dev", "linkie.shedaniel.dev")


class GeminiLimit(UserError):
    """Today's free Gemini requests are used up."""


def port_settings():
    with CFG_LOCK:
        g = dict(CFG.get("gemini") or {})
        engine = CFG.get("port_engine") or "modhub"
    key = g.get("key", "")
    return {"engine": engine if engine in ("modhub", "claude_code") else "modhub",
            "has_key": bool(key), "key_end": key[-4:] if key else "", "model": _model_label(g.get("model", ""))}


def _model_label(mid):
    m = re.match(r"gemini-([\d.]+)-(flash(?:-lite)?)", mid or "")
    return f"Gemini {m.group(1)} {m.group(2).replace('-lite', ' Lite').title()}" if m else ("Gemini" if not mid else mid)


def _gemini_req(method, path, key, body=None, timeout=300):
    req = urllib.request.Request(f"{GEMINI_API}{path}", data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"x-goog-api-key": key, "content-type": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _gemini_error(e):
    """(status, message, details) from a Gemini HTTP error."""
    try:
        err = json.loads(e.read()[:20000].decode("utf-8", "replace")).get("error") or {}
    except Exception:
        err = {}
    return err.get("status", ""), err.get("message", "") or str(e), err.get("details") or []


def _key_problem(code, status, msg):
    low = msg.lower()
    if "location is not supported" in low or "not available in your country" in low:
        return "Gemini's free tier isn't available where you are, so this key can't be used. If you have Claude Code, you can port with that instead."
    if code in (400, 401, 403) and ("api key" in low or "api_key" in low or status in ("PERMISSION_DENIED", "UNAUTHENTICATED")):
        return "Gemini didn't accept that key. Check you copied all of it, or make a new one in Google AI Studio."
    return ""


def _rank_models(models):
    """Free-tier friendly models, best first: the newest Flash, then the newest Flash-Lite as a fallback."""
    out = []
    for m in models:
        mid = (m.get("name") or "").split("/")[-1]
        if "generateContent" not in (m.get("supportedGenerationMethods") or []):
            continue
        v = re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash(-lite)?(-preview(?:-[\w-]+)?|-\d{3}|-latest)?", mid)
        if not v:
            continue
        out.append(((1 if v.group(2) else 0), -float(v.group(1)), 1 if v.group(3) and "preview" in v.group(3) else 0,
                    1 if v.group(3) else 0, mid))
    out.sort()
    return [o[-1] for o in out][:6] or ["gemini-flash-latest", "gemini-2.5-flash", "gemini-flash-lite-latest"]


def set_port_settings(body):
    _feature("modport")
    if body.get("engine") in ("modhub", "claude_code"):
        with CFG_LOCK:
            CFG["port_engine"] = body["engine"]
            save_config(CFG)
    if "key" in body:
        k = str(body.get("key") or "").strip()
        if not k:
            with CFG_LOCK:
                (CFG.get("gemini") or {}).pop("key", None)
                save_config(CFG)
        else:
            if k.startswith("sk-ant-"):
                raise UserError("That's a Claude key. ModHub's porting uses a free Gemini key from Google AI Studio.")
            if not re.fullmatch(r"[A-Za-z0-9_\-.]{30,200}", k):
                raise UserError("That doesn't look like a Gemini API key. Copy the whole key from Google AI Studio.")
            try:
                models = _gemini_req("GET", "/v1beta/models?pageSize=200", k, timeout=20).get("models") or []
            except urllib.error.HTTPError as e:
                status, msg, _ = _gemini_error(e)
                raise UserError(_key_problem(e.code, status, msg) or f"Gemini answered with an error ({e.code}). {msg[:200]}")
            except Exception:
                models = []  # offline: keep it and find out later
            with CFG_LOCK:
                g = CFG.setdefault("gemini", {})
                g["key"] = k
                g["models"] = _rank_models(models) if models else g.get("models") or _rank_models([])
                g["model"] = g["models"][0]
                g.pop("spent", None)
                save_config(CFG)
    return port_settings()


def _reset_time():
    """When today's free requests come back (midnight Pacific), in this computer's time."""
    try:
        from zoneinfo import ZoneInfo
        pt = datetime.now(ZoneInfo("America/Los_Angeles"))
        nxt = (pt + timedelta(days=1)).replace(hour=0, minute=0, second=5, microsecond=0)
        local = nxt.astimezone()
        return f"{local.hour % 12 or 12}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"
    except Exception:
        return "midnight Pacific time"


def _gemini_call(body, say=lambda m: None, stop=None):
    """One request to Gemini with the person's key. Waits through per-minute limits and moves to
    another free model when one runs out for the day."""
    with CFG_LOCK:
        g = CFG.get("gemini") or {}
        key = g.get("key", "")
        models = list(g.get("models") or _rank_models([]))
        spent = dict(g.get("spent") or {})
    if not key:
        raise UserError("Add your free Gemini key to port mods.")
    today = _pt_today()
    models = [m for m in models if spent.get(m) != today] or []
    if not models:
        raise GeminiLimit(f"Today's free Gemini requests are used up. They come back at {_reset_time()}; choose Continue then.")
    data_waits = 0
    while models:
        mid = models[0]
        with _GEMINI_LOCK:
            gap = PORT_GAP - (time.time() - _GEMINI_LAST[0])
            if gap > 0:
                time.sleep(gap)
            _GEMINI_LAST[0] = time.time()
        try:
            resp = _gemini_req("POST", f"/v1beta/models/{mid}:generateContent", key, body)
            with CFG_LOCK:
                CFG.setdefault("gemini", {})["model"] = mid
            return resp, mid
        except urllib.error.HTTPError as e:
            status, msg, details = _gemini_error(e)
            problem = _key_problem(e.code, status, msg)
            if problem:
                raise UserError(problem)
            text = json.dumps(details) + " " + msg
            if e.code == 404 or (e.code == 429 and ("limit: 0" in text or "PerDay" in text)):
                if e.code == 429 and "PerDay" in text:  # this model is done for today; the next one has its own allowance
                    with CFG_LOCK:
                        CFG.setdefault("gemini", {}).setdefault("spent", {})[mid] = today
                        save_config(CFG)
                models.pop(0)
                if models:
                    say(f"Switching to {_model_label(models[0])}")
                continue
            if e.code in (429, 500, 502, 503, 504) and data_waits < 12:
                data_waits += 1
                m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', text)
                wait = min(90.0, float(m.group(1)) + 1) if m else min(60, 10 * data_waits)
                say("Waiting a moment for Gemini" if e.code != 429 else "Pacing itself to stay free")
                end = time.time() + wait
                while time.time() < end:
                    if stop is not None and stop.is_set():
                        raise UserError("Stopped")
                    time.sleep(0.5)
                continue
            raise UserError(f"Gemini answered with an error ({e.code}). {msg[:200]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if data_waits < 5:
                data_waits += 1
                time.sleep(5 * data_waits)
                continue
            raise UserError(f"Couldn't reach Gemini: {e}")
    raise GeminiLimit(f"Today's free Gemini requests are used up. They come back at {_reset_time()}; choose Continue then.")


def _gemini_schema(s):
    """JSON schema (as the tool specs use) to Gemini's schema format."""
    out = {}
    t = s.get("type")
    if t:
        out["type"] = t.upper()
    if s.get("description"):
        out["description"] = s["description"]
    if "enum" in s:
        if t == "string":
            out["enum"] = s["enum"]
        else:
            out["description"] = (out.get("description", "") + f" One of: {', '.join(map(str, s['enum']))}.").strip()
    if s.get("properties"):
        out["properties"] = {k: _gemini_schema(v) for k, v in s["properties"].items()}
    if s.get("required"):
        out["required"] = s["required"]
    return out


def _safe_extract_zip(blob, dest, strip_top=True):
    import io
    import zipfile
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    total = 0
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        top = names[0].split("/")[0] + "/" if strip_top and names and all(n.startswith(names[0].split("/")[0] + "/") for n in names) else ""
        for info in z.infolist():
            name = info.filename[len(top):] if top else info.filename
            if not name or name.endswith("/"):
                continue
            target = (root / name).resolve()
            if root not in target.parents:
                continue
            total += info.file_size
            if total > 1_500_000_000:
                raise UserError("That download is too big.")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            mode = (info.external_attr >> 16) & 0o777
            if mode & 0o100:
                os.chmod(target, 0o755)


def _download(url, limit=400_000_000, what="file"):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = r.read(limit + 1)
    if len(out) > limit:
        raise UserError(f"The {what} is too big to download.")
    return out


def fetch_source(repo, folder, branch=None):
    """Download a repo's code as a zip, so Git isn't needed. Returns the branch used."""
    u = urllib.parse.urlparse(repo)
    host, parts = u.netloc.lower(), [p for p in u.path.split("/") if p]
    if host == "github.com":
        owner, name = parts[0], parts[1]
        if not branch:
            try:
                branch = http_json("GET", f"https://api.github.com/repos/{owner}/{name}").get("default_branch") or "HEAD"
            except Exception:
                branch = "HEAD"
        url = f"https://codeload.github.com/{owner}/{name}/zip/{urllib.parse.quote(branch, safe='')}"
    elif "gitlab" in host:
        branch = branch or "HEAD"
        url = f"{repo}/-/archive/{urllib.parse.quote(branch, safe='')}/{parts[-1]}-{branch}.zip"
    elif host in ("codeberg.org", "gitea.com"):
        if not branch:
            try:
                branch = http_json("GET", f"https://{host}/api/v1/repos/{parts[0]}/{parts[1]}").get("default_branch") or "main"
            except Exception:
                branch = "main"
        url = f"https://{host}/{parts[0]}/{parts[1]}/archive/{urllib.parse.quote(branch, safe='')}.zip"
    else:
        raise UserError("ModHub can download source code from GitHub, GitLab and Codeberg.")
    blob = _download(url, 300_000_000, "source code")
    keep = {}
    for k in (PORT_OUTPUT, ".modhub-port"):  # keep finished jars and the conversation when switching branches
        if (folder / k).exists():
            keep[k] = folder / k
    if folder.exists():
        for child in folder.iterdir():
            if child.name in keep:
                continue
            shutil.rmtree(child, ignore_errors=True) if child.is_dir() else child.unlink(missing_ok=True)
    _safe_extract_zip(blob, folder)
    return branch


def _java_os_arch():
    sysname = platform.system()
    os_name = {"Windows": "windows", "Darwin": "mac"}.get(sysname, "linux")
    m = platform.machine().lower()
    arch = "aarch64" if m in ("arm64", "aarch64") else "x64"
    return os_name, arch


def ensure_java(major, job_log=lambda m: None):
    """A private copy of Java just for building ports (Eclipse Temurin from Adoptium)."""
    major = int(major)
    if major not in (17, 21, 25):
        raise UserError("ModHub can set up Java 17, 21 or 25.")
    home = JAVA_DIR / str(major)
    exe = "java.exe" if os.name == "nt" else "java"
    for cand in (home, home / "Contents" / "Home"):
        if (cand / "bin" / exe).exists():
            return cand
    os_name, arch = _java_os_arch()
    job_log(f"Downloading Java {major} (one time only, about 200 MB)...")
    url = f"https://api.adoptium.net/v3/binary/latest/{major}/ga/{os_name}/{arch}/jdk/hotspot/normal/eclipse"
    blob = _download(url, 450_000_000, "Java download")
    tmp = JAVA_DIR / f"{major}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    if blob[:2] == b"PK":
        _safe_extract_zip(blob, tmp)
    else:
        import io
        import tarfile
        tmp.mkdir(parents=True, exist_ok=True)
        root = tmp.resolve()
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
            members = tf.getmembers()
            top = members[0].name.split("/")[0] + "/" if members else ""
            for m in members:
                name = m.name[len(top):] if m.name.startswith(top) else m.name
                if not name:
                    continue
                target = (root / name).resolve()
                if root not in target.parents:
                    continue
                if m.issym():
                    link = (target.parent / m.linkname).resolve()
                    if root in link.parents or link == root:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        try:
                            os.symlink(m.linkname, target)
                        except OSError:
                            pass
                    continue
                if m.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                elif m.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with tf.extractfile(m) as src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
                    os.chmod(target, 0o755 if m.mode & 0o100 else 0o644)
    shutil.rmtree(home, ignore_errors=True)
    os.replace(tmp, home)
    for cand in (home, home / "Contents" / "Home"):
        if (cand / "bin" / exe).exists():
            job_log(f"Java {major} is ready.")
            return cand
    raise UserError(f"Java {major} downloaded, but it doesn't look complete. Try again.")


def _port_rec(pid):
    with CFG_LOCK:
        return (CFG.get("ports") or {}).get(pid)


def _port_update(pid, **kw):
    with CFG_LOCK:
        p = (CFG.get("ports") or {}).get(pid)
        if not p:
            return
        if "log" in kw:
            p.setdefault("log", []).append({"t": now_iso(), "m": kw.pop("log")[:300]})
            p["log"] = p["log"][-60:]
        p.update(kw)
        save_config(CFG)


class PortTools:
    """What the porting AI may do. Everything stays inside the port's folder."""
    SKIP = {".git", ".gradle", "build", "out", ".idea", "run", "node_modules", ".modhub-port"}

    def __init__(self, pid, folder, info, java_home):
        self.pid, self.folder, self.info, self.java = pid, folder.resolve(), info, java_home
        self.proc = None

    def _path(self, rel):
        p = (self.folder / str(rel or ".").lstrip("/\\")).resolve()
        if p != self.folder and self.folder not in p.parents:
            raise ValueError("That path is outside the mod's folder.")
        return p

    def list_files(self, path=".", depth=3):
        root = self._path(path)
        out = []
        def walk(d, lvl):
            for c in sorted(d.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
                if c.name in self.SKIP:
                    continue
                rel = c.relative_to(self.folder).as_posix()
                out.append(rel + ("/" if c.is_dir() else ""))
                if len(out) > 700:
                    return
                if c.is_dir() and lvl < depth:
                    walk(c, lvl + 1)
        walk(root, 1)
        return "\n".join(out[:700]) + ("\n(more files not shown)" if len(out) > 700 else "")

    def read_file(self, path, start_line=1, end_line=None):
        p = self._path(path)
        lines = p.read_text("utf-8", "replace").splitlines()
        a = max(1, int(start_line or 1))
        b = min(len(lines), int(end_line or (a + 599)))
        body = "\n".join(f"{i}: {lines[i - 1]}" for i in range(a, b + 1))
        more = f"\n(file has {len(lines)} lines; showed {a}-{b})" if b < len(lines) or a > 1 else ""
        return body[:60000] + more

    def search(self, pattern, path=".", glob="*"):
        import fnmatch
        try:
            rx = re.compile(pattern)
        except re.error:
            rx = re.compile(re.escape(pattern))
        hits = []
        for dp, dns, fns in os.walk(self._path(path)):
            dns[:] = [d for d in dns if d not in self.SKIP]
            for fn in fns:
                if not fnmatch.fnmatch(fn, glob or "*"):
                    continue
                fp = Path(dp) / fn
                if fp.stat().st_size > 1_000_000 or fp.suffix.lower() in (".jar", ".png", ".class", ".zip", ".ogg", ".nbt"):
                    continue
                try:
                    for i, line in enumerate(fp.read_text("utf-8", "replace").splitlines(), 1):
                        if rx.search(line):
                            hits.append(f"{fp.relative_to(self.folder).as_posix()}:{i}: {line.strip()[:200]}")
                            if len(hits) >= 200:
                                return "\n".join(hits) + "\n(stopped at 200 matches)"
                except OSError:
                    pass
        return "\n".join(hits) or "No matches."

    def write_file(self, path, content):
        p = self._path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, "utf-8")
        return f"Wrote {path} ({len(content.splitlines())} lines)."

    def edit_file(self, path, old, new):
        p = self._path(path)
        text = p.read_text("utf-8", "replace")
        n = text.count(old)
        if n != 1:
            return f"Not changed: the text to replace appears {n} times in {path}. Give a longer, unique piece."
        p.write_text(text.replace(old, new, 1), "utf-8")
        return f"Edited {path}."

    def use_java(self, version):
        self.java = ensure_java(version, lambda m: _port_update(self.pid, log=m, step=m))
        return f"Builds now use Java {version}."

    def run_build(self, task="build"):
        if task not in ("build", "clean build", "assemble", "clean assemble", "dependencies", "tasks"):
            return "Use one of: build, clean build, assemble, clean assemble, dependencies, tasks."
        win = os.name == "nt"
        wrapper = self.folder / ("gradlew.bat" if win else "gradlew")
        if not wrapper.exists():
            return "This repo has no Gradle wrapper (gradlew), so ModHub can't build it."
        if not win:
            os.chmod(wrapper, 0o755)
        if not self.java:
            self.java = ensure_java(21, lambda m: _port_update(self.pid, log=m, step=m))
        env = {**os.environ, "JAVA_HOME": str(self.java), "PATH": str(Path(self.java) / "bin") + os.pathsep + os.environ.get("PATH", ""),
               "GRADLE_OPTS": "-Dorg.gradle.daemon=false"}
        cmd = (["cmd", "/c", str(wrapper)] if win else [str(wrapper)]) + task.split() + ["--console=plain", "--no-daemon", "--stacktrace"]
        _port_update(self.pid, step=f"Building ({task})")
        try:
            self.proc = subprocess.Popen(cmd, cwd=str(self.folder), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace",
                                         creationflags=0x08000000 if win else 0, start_new_session=not win)
            out, _ = self.proc.communicate(timeout=1800)
            code = self.proc.returncode
        except subprocess.TimeoutExpired:
            self.kill()
            return "The build took longer than 30 minutes and was stopped."
        finally:
            self.proc = None
        lines = out.splitlines()
        important = [l for l in lines if re.search(r"(error:|warning: \[removal\]|FAILURE|What went wrong|BUILD |Could not|cannot find symbol|> Task .*FAILED)", l)]
        tail = "\n".join(lines[-150:])
        summary = "\n".join(important[:80])
        jars = [j.relative_to(self.folder).as_posix() for j in self.folder.glob("**/build/libs/*.jar")
                if not re.search(r"-(sources|dev|javadoc|shadow-dev)\.jar$", j.name)]
        return (f"Exit code {code} ({'success' if code == 0 else 'failed'}).\n"
                + (f"Jars in build/libs: {', '.join(jars[:10])}\n" if jars else "")
                + (f"\nKey lines:\n{summary[:6000]}\n" if summary else "")
                + f"\nLast lines of output:\n{tail[-9000:]}")

    def fetch_url(self, url):
        u = urllib.parse.urlparse(url)
        if u.scheme != "https" or (u.hostname or "").lower() not in PORT_FETCH_HOSTS:
            return "ModHub only reads pages from known modding sites (Fabric, NeoForge, Forge, Quilt, Mojang, Modrinth, GitHub, Gradle)."
        raw = _download(url, 3_000_000, "page").decode("utf-8", "replace")
        if "<html" in raw[:500].lower():
            raw = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", raw)
            raw = re.sub(r"<[^>]+>", " ", raw)
            raw = re.sub(r"[ \t]+", " ", raw)
            raw = re.sub(r"\n\s*\n+", "\n", raw)
        return raw[:30000]

    def list_branches(self):
        u = urllib.parse.urlparse(self.info["repo"])
        parts = [p for p in u.path.split("/") if p]
        if u.netloc.lower() != "github.com":
            return "Branch list only works for GitHub repos."
        names = [b["name"] for b in http_json("GET", f"https://api.github.com/repos/{parts[0]}/{parts[1]}/branches?per_page=100") or []]
        return "\n".join(names) or "No branches found."

    def use_branch(self, name):
        if not re.fullmatch(r"[A-Za-z0-9._/\-]{1,100}", name or ""):
            return "That isn't a branch name."
        b = fetch_source(self.info["repo"], self.folder, name)
        return f"Replaced the files with branch {b}. Your earlier edits are gone, so start again from this branch."

    def kill(self):
        p = self.proc
        if not p:
            return
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=0x08000000)
            else:
                os.killpg(p.pid, 9)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


PORT_TOOL_SPECS = [
    {"name": "list_files", "description": "List files and folders in the mod's source (build output and .git are skipped).",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "depth": {"type": "integer", "description": "1 to 6"}}}},
    {"name": "read_file", "description": "Read a text file with line numbers. Up to 600 lines at a time.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "start_line": {"type": "integer"}, "end_line": {"type": "integer"}}, "required": ["path"]}},
    {"name": "search", "description": "Search file contents with a regular expression. Optional path and filename glob like *.java.",
     "input_schema": {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}, "glob": {"type": "string"}}, "required": ["pattern"]}},
    {"name": "write_file", "description": "Create or overwrite a file with new content.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Replace one exact, unique piece of text in a file.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}}, "required": ["path", "old", "new"]}},
    {"name": "run_build", "description": "Run the Gradle wrapper. task is one of: build, clean build, assemble, clean assemble, dependencies, tasks. Returns the key error lines and the end of the output.",
     "input_schema": {"type": "object", "properties": {"task": {"type": "string"}}}},
    {"name": "use_java", "description": "Switch the Java version used for builds: 17, 21 or 25. ModHub downloads it if needed. Builds start on Java 21.",
     "input_schema": {"type": "object", "properties": {"version": {"type": "integer"}}, "required": ["version"]}},
    {"name": "fetch_url", "description": "Read a page or file from a known modding site (Fabric/Quilt/NeoForge/Forge meta and maven, Mojang version manifests, Modrinth API, GitHub, Gradle docs) to look up versions.",
     "input_schema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}},
    {"name": "list_branches", "description": "List the repo's branches (GitHub only).", "input_schema": {"type": "object", "properties": {}}},
    {"name": "use_branch", "description": "Replace the files with another branch of the repo. Earlier edits are lost.",
     "input_schema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "finish", "description": "Call when the build succeeded. jar is the path of the finished mod jar (not -sources or -dev). notes: what you changed, what you couldn't test, anything you disabled.",
     "input_schema": {"type": "object", "properties": {"jar": {"type": "string"}, "notes": {"type": "string"}}, "required": ["jar", "notes"]}},
    {"name": "give_up", "description": "Call when the port isn't possible or would need a rewrite. Explain why in plain words.",
     "input_schema": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]}},
]




def _pt_today():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone(timedelta(hours=-8))).strftime("%Y-%m-%d")


def _port_system(info):
    return (port_task_text(info).split("## Steps")[0] + f"""
You're running inside ModHub, a desktop mod manager, with no terminal. You work only through the tools you have:
read, search and edit files in the mod's folder, run the Gradle build, switch Java versions, and read pages from
known modding sites to look up versions. There is no git; the folder holds the default branch's files
(use list_branches and use_branch if another branch is a better starting point, before you edit anything).

How to work:
1. Look at the build files (build.gradle(.kts), settings.gradle, gradle.properties, gradle/wrapper/gradle-wrapper.properties)
   and the mod metadata (fabric.mod.json, quilt.mod.json, META-INF/mods.toml or META-INF/neoforge.mods.toml).
2. Look up the right versions for Minecraft {info['version']} with fetch_url (for Fabric: https://meta.fabricmc.net/v2/versions/loader/{info['version']}
   and https://meta.fabricmc.net/v2/versions/yarn/{info['version']}; Fabric API on https://api.modrinth.com/v2/project/fabric-api/version).
   Never guess a version number: check it. Update the build files, the Gradle wrapper version if the loom/plugin needs it,
   and the version range in the metadata.
3. Build. Read the error lines carefully and fix them one at a time with the smallest change that works, keeping the code style.
   Before editing a file, read the lines you're changing, and copy the old text exactly in edit_file.
   When an API changed, port to the new API instead of deleting the feature. Use use_java if the build asks for another Java version.
4. If one feature truly can't be ported, disable just that part and say so in your notes.
5. When the build succeeds, call finish with the jar path and short notes. If the port needs a rewrite, call give_up.

Always act through a tool call; don't stop to ask questions, nobody can answer them.
Rules: personal use only. Don't change the license, credits or mod id. Keep your messages short; the person sees
each step as a one-line status. Read only what you need.""")


def _say(tool, args):
    """What a tool call looks like as a one-line status for people."""
    return {"list_files": lambda: f"Looking around {args.get('path') if args.get('path') not in (None, '', '.', './') else 'the project'}",
            "read_file": lambda: f"Reading {args.get('path', '')}",
            "search": lambda: f"Searching for {str(args.get('pattern', ''))[:50]}",
            "write_file": lambda: f"Writing {args.get('path', '')}",
            "edit_file": lambda: f"Editing {args.get('path', '')}",
            "run_build": lambda: "Building the mod",
            "use_java": lambda: f"Switching to Java {int(args.get('version') or 21)}",
            "fetch_url": lambda: f"Looking up {urllib.parse.urlparse(str(args.get('url', ''))).netloc}",
            "list_branches": lambda: "Checking the repo's branches",
            "use_branch": lambda: f"Switching to branch {args.get('name', '')}",
            "finish": lambda: "Finishing up", "give_up": lambda: "Stopping"}.get(tool, lambda: str(tool))()


def _trim_history(contents):
    """Keep each request small enough for the free limits: old tool output is shortened once it gets long."""
    if sum(len(json.dumps(c)) for c in contents) < 280_000:
        return
    for c in contents[1:-6]:
        for p in c.get("parts") or []:
            r = (p.get("functionResponse") or {}).get("response") or {}
            for k in ("result", "error"):
                if isinstance(r.get(k), str) and len(r[k]) > 600:
                    r[k] = r[k][:300] + "\n[older output shortened]"
            if isinstance((p.get("functionCall") or {}).get("args", {}).get("content"), str) and len(p["functionCall"]["args"]["content"]) > 600:
                p["functionCall"]["args"]["content"] = p["functionCall"]["args"]["content"][:200] + "\n[written in full earlier]"


def _answer_dangling(contents, why):
    """Gemini needs an answer for every tool call. A port stopped mid-step left some without one."""
    if contents and contents[-1].get("role") == "model":
        calls = [p["functionCall"] for p in contents[-1].get("parts") or [] if "functionCall" in p]
        if calls:
            contents.append({"role": "user", "parts": [{"functionResponse": {**({"id": c["id"]} if c.get("id") else {}),
                             "name": c.get("name", ""), "response": {"error": why}}} for c in calls]})
        else:
            contents.append({"role": "user", "parts": [{"text": "Keep going."}]})


def run_port_agent(pid):
    rec = _port_rec(pid)
    folder = Path(rec["dir"])
    info = {k: rec.get(k) for k in ("name", "url", "repo", "license", "version", "loader", "key")}
    info["latest"] = rec.get("latest", "")
    chat_file = folder / ".modhub-port" / "chat.json"
    chat_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        saved = json.loads(chat_file.read_text("utf-8"))
    except (OSError, ValueError):
        saved = {}
    contents = saved.get("contents") or [{"role": "user", "parts": [{"text": f"Port {info['name']} to Minecraft {info['version']} ({info['loader']}). Start by looking at the build files."}]}]
    _answer_dangling(contents, "Not run: the port was paused here. Carry on.")
    steps = int(rec.get("turns") or 0)
    java_v = rec.get("java")
    tools = PortTools(pid, folder, info, ensure_java(java_v) if java_v and (JAVA_DIR / str(java_v)).exists() else None)
    run = PORT_RUNS[pid]
    run["tools"] = tools
    _port_update(pid, state="working", error="", step="Starting")
    body_base = {"systemInstruction": {"parts": [{"text": _port_system(info)}]},
                 "tools": [{"functionDeclarations": [{"name": t["name"], "description": t["description"],
                                                      **({"parameters": _gemini_schema(t["input_schema"])} if t["input_schema"].get("properties") else {})}
                                                     for t in PORT_TOOL_SPECS]}],
                 "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}},
                 "generationConfig": {"maxOutputTokens": 16000, "temperature": 1.0}}
    say = lambda m: _port_update(pid, step=m)
    save = lambda: chat_file.write_text(json.dumps({"contents": contents, "engine": "gemini"}), "utf-8")
    nudges = 0
    try:
        for _ in range(PORT_TURNS):
            if run["stop"].is_set():
                _port_update(pid, state="stopped", step="Stopped", log="You stopped the port.")
                return
            _trim_history(contents)
            resp, model = _gemini_call({**body_base, "contents": contents}, say, run["stop"])
            cand = (resp.get("candidates") or [{}])[0]
            parts = [p for p in ((cand.get("content") or {}).get("parts") or []) if p]
            steps += 1
            _port_update(pid, turns=steps, model=_model_label(model))
            if not parts:
                nudges += 1
                if nudges > 4:
                    raise UserError(f"Gemini stopped answering ({cand.get('finishReason') or (resp.get('promptFeedback') or {}).get('blockReason') or 'no reply'}). Try again later.")
                contents.append({"role": "user", "parts": [{"text": "Your last reply came through empty. Carry on with a tool call."}]})
                continue
            contents.append({"role": "model", "parts": parts})
            text = " ".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought")).strip()
            if text:
                _port_update(pid, log=text.splitlines()[0][:300])
            calls = [p["functionCall"] for p in parts if "functionCall" in p]
            save()
            if not calls:
                nudges += 1
                if nudges > 6:
                    raise UserError("Gemini kept talking instead of working. Try again.")
                contents.append({"role": "user", "parts": [{"text": "Nobody can answer questions here. Keep going with the tools: call finish when the build works, or give_up if it can't be done."}]})
                continue
            nudges = 0
            results = []
            for c in calls:
                name, args = c.get("name"), dict(c.get("args") or {})
                ans = lambda out, err=False: results.append({"functionResponse": {**({"id": c["id"]} if c.get("id") else {}), "name": name,
                                                                                  "response": {"error" if err else "result": str(out)[:60000]}}})
                if run["stop"].is_set():
                    break
                say_ = _say(name, args)
                _port_update(pid, step=say_, log=say_)
                if name == "finish":
                    jar = tools._path(args.get("jar", ""))
                    if not jar.is_file() or jar.suffix != ".jar":
                        ans("That jar doesn't exist. Check the path from the build output.", True)
                        continue
                    out = folder / PORT_OUTPUT
                    out.mkdir(exist_ok=True)
                    for old in out.glob("*.jar"):
                        old.unlink()
                    shutil.copy2(jar, out / jar.name)
                    (folder / "PORT_NOTES.md").write_text(str(args.get("notes", "")), "utf-8")
                    _port_update(pid, state="done", step="Ready. Added on your next install", jar=str(out / jar.name), log=f"Built {jar.name}.")
                    ans("Done.")
                    contents.append({"role": "user", "parts": results})
                    save()
                    return
                if name == "give_up":
                    (folder / "PORT_NOTES.md").write_text(str(args.get("reason", "")), "utf-8")
                    _port_update(pid, state="failed", step="This one can't be ported", error=str(args.get("reason", ""))[:1500],
                                 log="Gave up: " + str(args.get("reason", ""))[:200])
                    return
                try:
                    for k in ("depth", "start_line", "end_line", "version"):
                        if isinstance(args.get(k), float):
                            args[k] = int(args[k])
                    fn = getattr(tools, name, None) if name in {t["name"] for t in PORT_TOOL_SPECS} else None
                    out = fn(**args) if fn else f"Unknown tool {name}."
                    if name == "use_java":
                        _port_update(pid, java=int(args.get("version")))
                    ans(out)
                except UserError as e:
                    ans(e, True)
                except Exception as e:
                    ans(f"{type(e).__name__}: {e}", True)
            if run["stop"].is_set():
                save()
                _port_update(pid, state="stopped", step="Stopped", log="You stopped the port.")
                return
            contents.append({"role": "user", "parts": results})
            save()
        _port_update(pid, state="paused", step="Paused after many steps", log="Took a lot of steps. Continue to keep going.")
    except GeminiLimit as e:
        _port_update(pid, state="paused", step=str(e), error="", log="Paused until the free limit resets.")
    except UserError as e:
        if run["stop"].is_set():
            _port_update(pid, state="stopped", step="Stopped", log="You stopped the port.")
        else:
            _port_update(pid, state="paused" if "busy" in str(e) or "reach" in str(e) else "failed", step=str(e), error=str(e), log=str(e))
    except Exception as e:
        traceback.print_exc()
        _port_update(pid, state="failed", step="Something went wrong", error=str(e), log=f"Error: {e}")
    finally:
        try:
            save()
        except Exception:
            pass
        PORT_RUNS.pop(pid, None)


def _start_port_thread(pid):
    if pid in PORT_RUNS:
        raise UserError("That port is already running.")
    PORT_RUNS[pid] = {"stop": threading.Event()}
    t = threading.Thread(target=run_port_agent, args=(pid,), daemon=True, name=f"port-{pid}")
    PORT_RUNS[pid]["thread"] = t
    t.start()


def port_builtin_start_job(job, key, gv, loader):
    _feature("modport")
    if not port_settings()["has_key"]:
        raise UserError("Add your free Gemini key first.")
    info = port_info(key, gv, loader)
    if not info["repo"]:
        raise UserError(f"{info['name']} doesn't link to public source code, so there's nothing to port from.")
    pid = f"{safe_name(info['slug'] or key.replace(':', '-'))}-{gv}-{loader}".replace(" ", "-")
    if pid in PORT_RUNS:
        raise UserError("That port is already running.")
    folder = PORTS_DIR / pid
    PORTS_DIR.mkdir(parents=True, exist_ok=True)
    job.progress = 0.2
    job.log(f"Downloading the source of {info['name']}...")
    branch = fetch_source(info["repo"], folder)
    shutil.rmtree(folder / ".modhub-port", ignore_errors=True)
    (folder / PORT_TASK_FILE).write_text(port_task_text(info), "utf-8")
    with CFG_LOCK:
        CFG.setdefault("ports", {})[pid] = {
            "id": pid, "key": key, "name": info["name"], "icon": info.get("icon", ""), "url": info["url"],
            "version": gv, "loader": loader, "dir": str(folder), "repo": info["repo"], "branch": branch,
            "license": info["license"], "latest": info.get("latest", ""), "created": now_iso(), "jar": None,
            "engine": "builtin", "state": "working", "step": "Starting", "log": [], "turns": 0}
        save_config(CFG)
    OPENABLE.add(str(folder))
    _start_port_thread(pid)
    return {"id": pid, "builtin": True}


def port_stop(pid):
    run = PORT_RUNS.get(pid)
    if run:
        run["stop"].set()
        t = run.get("tools")
        if t:
            t.kill()
    return ports_view()


def port_continue(pid):
    _feature("modport")
    rec = _port_rec(pid)
    if not rec or rec.get("engine") != "builtin":
        raise UserError("That port can't be continued here.")
    if not Path(rec["dir"]).exists():
        raise UserError("That port's folder is gone.")
    _start_port_thread(pid)
    return ports_view()


def port_add_jar(body):
    """Use a jar you built some other way (for example with Claude in a chat) as a port."""
    key, gv, loader, path = body.get("key"), (body.get("version") or "").strip(), body.get("loader"), body.get("path") or ""
    src = Path(os.path.expandvars(os.path.expanduser(path.strip().strip('"'))))
    if not key or not gv or loader not in LOADERS:
        raise UserError("Missing mod, version or loader.")
    if not src.is_file() or src.suffix.lower() != ".jar":
        raise UserError(f"That isn't a .jar file: {src}")
    pid = f"{key.replace(':', '-')}-{gv}-{loader}-manual"
    folder = PORTS_DIR / pid / PORT_OUTPUT
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.jar"):
        old.unlink()
    shutil.copy2(src, folder / src.name)
    with CFG_LOCK:
        CFG.setdefault("ports", {})[pid] = {
            "id": pid, "key": key, "name": body.get("name") or key, "icon": body.get("icon", ""),
            "url": body.get("url", ""), "version": gv, "loader": loader, "dir": str(folder.parent),
            "repo": "", "license": "", "created": now_iso(), "jar": str(folder / src.name)}
        save_config(CFG)
    return ports_view()


def port_remove(pid):
    run = PORT_RUNS.get(pid)
    if run:
        run["stop"].set()
        if run.get("tools"):
            run["tools"].kill()
        run["thread"].join(timeout=10)
    with CFG_LOCK:
        p = (CFG.get("ports") or {}).pop(pid, None)
        save_config(CFG)
    if p:
        folder = Path(p["dir"]).resolve()
        if PORTS_DIR.resolve() in folder.parents:
            shutil.rmtree(folder, ignore_errors=True)
    return ports_view()


# =========================================================================== #
# Updating ModHub itself
# =========================================================================== #
_VERSION_RE = re.compile(r'^APP_VERSION\s*=\s*"([0-9][0-9.]*(?:-beta\.[0-9]+)?)"', re.M)  # betas: 4.9.7-beta.1
UPDATE_CACHE = {"at": 0, "found": None}


def version_tuple(v):
    """4.2.1 < 4.3-beta.1 < 4.3-beta.2 < 4.3 < 4.3.1"""
    v = v or "0"
    m = re.match(r"\s*(\d+(?:\.\d+)*)(?:[-. ]?(beta|b)[-. ]?(\d+)?)?", v, re.I)
    if not m:
        return tuple(int(x) for x in re.findall(r"\d+", v)) or (0,)
    core = [int(x) for x in m.group(1).split(".")][:4]
    core += [0] * (4 - len(core))
    stage = (0, int(m.group(3) or 0)) if m.group(2) else (1, 0)
    return (*core, *stage)


_CHECKED_FILES = {}  # (path, size, mtime) -> True, for files already compiled once in this run


def _ok_marker(path: Path):
    return path.with_name(path.name + ".ok")


def read_update_file(path: Path):
    """Return (version, text) if this file is a valid ModHub, else None."""
    try:
        if not path.is_file() or path.stat().st_size > 5_000_000:
            return None
        st = path.stat()
        text = path.read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    m = _VERSION_RE.search(text)
    if not m or "ModHub" not in text[:400] or "def main():" not in text:
        return None
    sig = f"{st.st_size}:{st.st_mtime_ns}"
    key = (str(path), sig)
    try:  # a downloaded update was compiled once when it arrived: no need to do it again at every start
        trusted = key in _CHECKED_FILES or (path.parent == UPDATES_DIR and _ok_marker(path).read_text("utf-8") == sig)
    except OSError:
        trusted = False
    if not trusted:
        try:
            compile(text, str(path), "exec")
        except SyntaxError:
            return None
        _CHECKED_FILES[key] = True
    return m.group(1), text


def _precompile_for_app(staged: Path, text):
    """Compile a downloaded update now, while ModHub is idle, for the file it will replace.
    Then the first start on the new version doesn't spend time compiling it."""
    try:
        import marshal
        code = compile(text, str(Path(__file__).resolve()), "exec", dont_inherit=True)
        tag = sys.implementation.cache_tag or "py"
        staged.with_name(staged.name + f".{tag}.code").write_bytes(marshal.dumps(code))
        st = staged.stat()
        _ok_marker(staged).write_text(f"{st.st_size}:{st.st_mtime_ns}", "utf-8")
    except Exception:
        traceback.print_exc()


def _install_precompiled(staged: Path, target: Path):
    """Put the compiled copy made by _precompile_for_app where Python looks for it."""
    try:
        import importlib.util
        from importlib._bootstrap_external import _code_to_timestamp_pyc
        import marshal
        tag = sys.implementation.cache_tag or "py"
        blob = staged.with_name(staged.name + f".{tag}.code")
        if not blob.exists():
            return
        code = marshal.loads(blob.read_bytes())
        st = target.stat()
        pyc = Path(importlib.util.cache_from_source(str(target)))
        pyc.parent.mkdir(parents=True, exist_ok=True)
        tmp = pyc.with_name(pyc.name + ".tmp")
        tmp.write_bytes(_code_to_timestamp_pyc(code, st.st_mtime, st.st_size))
        os.replace(tmp, pyc)
    except Exception:
        traceback.print_exc()


def update_search_dirs():
    """Updates ModHub downloaded from GitHub itself. (It no longer picks up modhub.py files lying in Downloads:
    a website could drop one there. Install from a file is still there when you mean it.)"""
    return [UPDATES_DIR] if UPDATES_DIR.is_dir() else []


THEME_MODES = ("dark", "light", "system")
THEME_ACCENTS = ("crimson", "emerald", "ocean", "violet", "amber", "rose", "sunset", "aurora", "nether", "ender", "cherry", "mint", "lime", "rainbow", "diamond", "owl", "mono", "ghost", "gold", "redstone", "custom")
SECRETS = ("rainbow", "retro", "diamond", "nightowl", "void", "ghost", "golden", "redstone")
DEV_SALT = "06fbacc3e74c6ab2b71ad339b4f2bf6b"  # only a one-way fingerprint of the code lives here, never the code itself
DEV_HASH = "785800f460486ebdec61b52f897a6994a058e8b9e59406edd7b007c0427bb2a6"
THEME_CHOICES = {"bg": ("gradient", "vivid", "glow", "plain", "aurora", "stars", "embers", "pulse"), "font": ("normal", "mono", "pixel"), "dir": ("top", "corner", "side", "bottom"),
                 "radius": ("sharp", "rounded", "round"), "side": ("glass", "solid"),
                 "size": ("90", "100", "110", "120"), "motion": ("fluid", "full", "less", "off")}
THEME_DEFAULTS = {"mode": "dark", "accent": "crimson", "custom": "#d7263d", "bg": "gradient", "dir": "top", "strength": 55,
                  "radius": "rounded", "side": "glass", "size": "100", "motion": "fluid", "font": "normal"}


def theme_of(cfg):
    t = cfg.get("theme") if isinstance(cfg.get("theme"), dict) else {}
    out = dict(THEME_DEFAULTS)
    if t.get("mode") in THEME_MODES:
        out["mode"] = t["mode"]
    if t.get("accent") in THEME_ACCENTS:
        out["accent"] = t["accent"]
    if isinstance(t.get("custom"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", t["custom"]):
        out["custom"] = t["custom"].lower()
    for k, allowed in THEME_CHOICES.items():
        if str(t.get(k)) in allowed:
            out[k] = str(t[k])
    try:
        out["strength"] = max(10, min(100, int(t.get("strength", out["strength"]))))
    except (TypeError, ValueError):
        pass
    return out


def theme_vars(t):
    """The CSS variables for a theme, so the page opens in the right look with no flash."""
    css = [f"--bgk:{t['strength'] / 100:.2f}", f"--ui-zoom:{int(t['size']) / 100:.2f}"]
    if t["accent"] == "custom":
        h = t["custom"].lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        mix = lambda c, w, k: round(c + (w - c) * k)
        css += [f"--acc:{r} {g} {b}", f"--acc2:{mix(r, 255, .18)} {mix(g, 255, .18)} {mix(b, 255, .18)}",
                f"--acc3:{mix(r, 0, .28)} {mix(g, 0, .28)} {mix(b, 0, .28)}"]
    return ";".join(css)


def page_html():
    with CFG_LOCK:
        t = theme_of(CFG)
    attrs = (f'data-pref="{t["mode"]}" data-accent="{t["accent"]}" data-bg="{t["bg"]}" data-dir="{t["dir"]}" '
             f'data-radius="{t["radius"]}" data-side="{t["side"]}" data-motion="{t["motion"]}" data-font="{t["font"]}" style="{theme_vars(t)}"')
    return PAGE.replace("__TOKEN__", TOKEN).replace('<html lang="en">', f'<html lang="en" {attrs}>', 1)


def changes_in_text(text):
    """Read APP_CHANGES out of another copy of ModHub without running it."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "APP_CHANGES" for t in node.targets):
            try:
                raw = ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                return []
            out = []
            for e in raw if isinstance(raw, list) else []:
                if isinstance(e, dict) and isinstance(e.get("version"), str) and isinstance(e.get("notes"), list):
                    out.append({"version": e["version"][:20], "notes": [str(n)[:400] for n in e["notes"][:20]]})
            return out[:50]
    return []


def changes_since(changes, version):
    return [c for c in changes if c["version"][:1].isdigit() and version_tuple(c["version"]) > version_tuple(version)]


def find_update(force=False):
    """Look for a newer modhub.py you downloaded, e.g. 'modhub (3).py' in Downloads."""
    if not force and time.time() - UPDATE_CACHE["at"] < 20:
        return UPDATE_CACHE["found"]
    lb = leave_beta_update()
    if lb:  # beta switched off: the public version replaces this one
        found = {"version": lb[0], "path": str(lb[1]), "where": "online", "changes": [], "leave_beta": True}
        UPDATE_CACHE.update(at=time.time(), found=found)
        return found
    f = five_ready()
    if f:
        found = {"version": f["version"], "path": "five", "where": "online", "changes": [{"version": f["version"], "notes": f.get("notes") or []}]}
        UPDATE_CACHE.update(at=time.time(), found=found)
        return found
    me = Path(__file__).resolve()
    best = None
    for d in update_search_dirs():
        try:
            cands = [f for f in d.iterdir() if f.suffix.lower() == ".py" and f.name.lower().startswith("modhub")]
        except OSError:
            continue
        for f in cands:
            if f.resolve() == me:
                continue
            got = read_update_file(f)
            if got and version_tuple(got[0]) > version_tuple(APP_VERSION):
                if not best or version_tuple(got[0]) > version_tuple(best["version"]) or \
                        (got[0] == best["version"] and f.stat().st_mtime > Path(best["path"]).stat().st_mtime):
                    best = {"version": got[0], "path": str(f), "where": "online" if d == UPDATES_DIR else d.name}
    if best:
        try:
            best["changes"] = changes_since(changes_in_text(Path(best["path"]).read_text("utf-8")), APP_VERSION)
        except OSError:
            best["changes"] = []
    UPDATE_CACHE.update(at=time.time(), found=best)
    return best


# ---- automatic updates from an online copy (for example a GitHub repo) ----
UPDATE_CHECK_SECONDS = 10 * 60   # a check only reads the first few KB, so it can look often
UPDATE_NUDGE_SECONDS = 2 * 60   # and when you come back to the window, if it's been a couple of minutes
UPDATE_FIRST_SECONDS = 3        # first look soon after starting, once the window is up
UPDATE_WAKE = threading.Event()
UPDATE_LAST = {"t": 0.0}


# Where ModHub gets its updates. Everyone pulls from the official repo unless they chose another.
DEFAULT_UPDATE_SOURCE = os.environ.get("MODHUB_UPDATE_SOURCE", "stefantay25-ux/modhub")


def current_update_source(cfg=None):
    # Always the official repo. (An old setting, or a tampered backup, can't point updates somewhere else.)
    return DEFAULT_UPDATE_SOURCE.strip()


def update_source_url(src):
    """'name/repo', a github.com link, or a direct https link -> the URL of modhub.py."""
    src = (src or "").strip().strip('"')
    if not src:
        return None
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)", src)
    if m:
        return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/main/modhub.py"
    m = re.match(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+)(?:/(?:blob|tree)/([\w.-]+))?", src)
    if m:
        repo = re.sub(r"\.git$", "", m.group(2))
        return f"https://raw.githubusercontent.com/{m.group(1)}/{repo}/{m.group(3) or 'main'}/modhub.py"
    if src.startswith("https://") or re.match(r"http://(127\.0\.0\.1|localhost)[:/]", src):
        return src
    raise UserError("Use your GitHub repo's name, like yourname/modhub, or a link that starts with https://")


UPDATE_FETCHING = threading.Lock()


LEAVE_BETA_FILE = UPDATES_DIR / "leave-beta.py"


def leaving_beta():
    """A beta copy whose beta channel was switched off: it should go back to the public version."""
    return BETA_BUILD and not dev_on("beta") and not PIN_FILE.exists()


def leave_beta_update():
    """The public version downloaded to replace this beta, if there is one."""
    if not leaving_beta():
        return None
    got = read_update_file(LEAVE_BETA_FILE)
    if got and got[0] != APP_VERSION:
        return got[0], LEAVE_BETA_FILE
    return None


def check_online_update(quick=False, full=False):
    """Download a newer ModHub from your update source, if there is one. It's installed on the next start.
    quick: answer as soon as the version is known, and download a newer one in the background."""
    UPDATE_LAST["t"] = time.time()
    started = time.time()
    with CFG_LOCK:
        url = update_source_url(current_update_source())
        if url and dev_on("beta"):  # developer's beta channel: test versions from the beta branch first
            url = url.replace("/main/modhub.py", "/beta/modhub.py")
    if not url:
        return None
    result = {"at": now_iso()}
    bust = url + ("&" if "?" in url else "?") + f"t={int(time.time())}"
    try:
        # Read just the top of the file first: the version number is near the start, so most checks are a few KB.
        try:
            if full:
                raise ValueError("already know it's newer")  # straight to the download
            req = urllib.request.Request(bust, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache", "Range": "bytes=0-16383"})
            with urllib.request.urlopen(req, timeout=15) as r:
                head = r.read(65536).decode("utf-8", "replace")
            hm = _VERSION_RE.search(head)
            leaving = leaving_beta()
            have_leave = leave_beta_update()
            if leaving and hm and have_leave and have_leave[0] == hm.group(1):  # already downloaded it
                result.update(status="downloaded", version=hm.group(1))
                with CFG_LOCK:
                    CFG["update_last_check"] = result
                    save_config(CFG)
                return result
            if hm and "ModHub" in head[:400] and not (leaving and hm.group(1) != APP_VERSION) \
                    and version_tuple(hm.group(1)) <= version_tuple(APP_VERSION):
                result.update(status="up_to_date", version=hm.group(1))
                with CFG_LOCK:
                    CFG["update_last_check"] = result
                    save_config(CFG)
                return result
            have = staged_update()
            if hm and have and have[0] == hm.group(1):  # already downloaded this one
                result.update(status="downloaded", version=hm.group(1))
                with CFG_LOCK:
                    CFG["update_last_check"] = result
                    save_config(CFG)
                return result
            if quick and hm and "ModHub" in head[:400]:
                if not UPDATE_FETCHING.locked():
                    threading.Thread(target=check_online_update, kwargs={"full": True}, daemon=True).start()
                result.update(status="downloading", version=hm.group(1))
                with CFG_LOCK:
                    CFG["update_last_check"] = result
                return result
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 401):
                raise
        except (ValueError, TypeError):
            pass
        if not UPDATE_FETCHING.acquire(blocking=False):
            return result  # another check is already downloading it
        try:
            req = urllib.request.Request(bust, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read(5_000_001)
        finally:
            UPDATE_FETCHING.release()
        if len(data) > 5_000_000:
            raise UserError("the file there is too big to be ModHub")
        UPDATES_DIR.mkdir(parents=True, exist_ok=True)
        tmp = UPDATES_DIR / "incoming.tmp"
        tmp.write_bytes(data)
        got = read_update_file(tmp)
        if not got:
            tmp.unlink()
            raise UserError("the file there isn't a working copy of ModHub")
        if leaving_beta() and got[0] != APP_VERSION:
            os.replace(tmp, LEAVE_BETA_FILE)  # the public version, to switch back to on the next start
            for old in UPDATES_DIR.glob("modhub-*.py"):  # betas downloaded earlier aren't wanted any more
                old.unlink(missing_ok=True)
            result.update(status="downloaded", version=got[0])
            print(f"Downloaded ModHub {got[0]} to leave the beta")
        elif version_tuple(got[0]) > version_tuple(APP_VERSION):
            dest = UPDATES_DIR / f"modhub-{got[0]}.py"
            os.replace(tmp, dest)
            _precompile_for_app(dest, got[1])
            result.update(status="downloaded", version=got[0])
            print(f"Downloaded ModHub {got[0]}")
        else:
            tmp.unlink()
            result.update(status="up_to_date", version=got[0])
    except urllib.error.HTTPError as e:
        result.update(status="error", message="couldn't find modhub.py there" if e.code == 404 else f"error {e.code}")
    except (urllib.error.URLError, TimeoutError, OSError):
        result.update(status="error", message="couldn't connect. Check your internet")
    except UserError as e:
        result.update(status="error", message=str(e))
    with CFG_LOCK:
        CFG["update_last_check"] = result
        save_config(CFG)
    UPDATE_CACHE.update(at=0)
    print(f"Update check: {result.get('status')} {result.get('version', '')} in {time.time() - started:.2f}s")
    return result


def update_watch():
    UI_SEEN.wait(15)  # don't compete with opening the window
    time.sleep(UPDATE_FIRST_SECONDS)
    while True:
        try:
            if (check_online_update() or {}).get("status") == "up_to_date":
                fetch_five()
        except Exception:
            traceback.print_exc()
        UPDATE_WAKE.wait(UPDATE_CHECK_SECONDS)
        UPDATE_WAKE.clear()


def staged_update():
    best = None
    for f in UPDATES_DIR.glob("modhub-*.py") if UPDATES_DIR.is_dir() else []:
        got = read_update_file(f)
        if got and version_tuple(got[0]) > version_tuple(APP_VERSION) and \
                (not best or version_tuple(got[0]) > version_tuple(best[0])):
            best = (got[0], f)
    return best


def apply_staged_update_on_start():
    """With automatic updates on, a downloaded update is installed as ModHub starts."""
    if "--window" in sys.argv or "--no-auto-update" in sys.argv:
        return False
    with CFG_LOCK:
        auto = CFG.get("update_auto", True)
    lb = leave_beta_update()
    st = lb or staged_update()
    if not auto or not st:
        return False
    try:
        new_version = apply_update(str(st[1]), allow_older=bool(lb))
    except Exception:
        traceback.print_exc()
        return False
    with CFG_LOCK:
        CFG["just_updated"] = {"from": APP_VERSION, "to": new_version}
        save_config(CFG)
    # Carry on as the new version right here. Starting a second process (and, in ModHub.exe, unpacking
    # it all again) made every first start after an update noticeably slower.
    try:
        import importlib.machinery
        import importlib.util
        target = str(Path(__file__).resolve())
        sys.dont_write_bytecode = False
        loader = importlib.machinery.SourceFileLoader("__main__", target)
        spec = importlib.util.spec_from_file_location("__main__", target, loader=loader)
        module = importlib.util.module_from_spec(spec)
        sys.argv = [target, *[a for a in sys.argv[1:] if a != "--after-restart"]]
        sys.modules["__main__"] = module
        loader.exec_module(module)
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        args = [runner_python(), *fast_args(*[a for a in sys.argv[1:] if a != "--after-restart"], "--child")]
        subprocess.Popen(args, close_fds=True, **detached_kwargs())
    return True


def apply_update(path_str, allow_older=False):
    src = Path(os.path.expandvars(os.path.expanduser((path_str or "").strip().strip('"'))))
    got = read_update_file(src)
    if not got:
        raise UserError("That file isn't a working copy of ModHub. Download modhub.py again and try once more.")
    new_version, text = got
    if version_tuple(new_version) < version_tuple(APP_VERSION) and not allow_older:
        raise UserError(f"That file is an older version ({new_version}). You're on {APP_VERSION}.")
    me = Path(__file__).resolve()
    backups = DATA_DIR / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    shutil.copy2(me, backups / f"modhub-{APP_VERSION}.py")
    tmp = me.with_name(me.name + ".new")
    tmp.write_text(text, "utf-8")
    os.replace(tmp, me)
    if src.parent == UPDATES_DIR:
        _install_precompiled(src, me)
    for extra in src.parent.glob(src.name + ".*"):  # its .ok marker and compiled copy
        if src.parent == UPDATES_DIR:
            extra.unlink(missing_ok=True)
    # tidy the download away so Downloads doesn't fill up with copies
    if src.resolve() != me:
        try:
            shutil.move(str(src), str(backups / f"downloaded-modhub-{new_version}.py"))
        except OSError:
            pass
    UPDATE_CACHE.update(at=0, found=None)
    if version_tuple(new_version) > version_tuple(APP_VERSION):
        with CFG_LOCK:
            CFG["just_updated"] = {"from": APP_VERSION, "to": new_version}
            save_config(CFG)
    print(f"Updated ModHub {APP_VERSION} -> {new_version}")
    return new_version


def undo_update():
    backups = sorted((DATA_DIR / "backups").glob("modhub-*.py"), key=lambda f: f.stat().st_mtime)
    if not backups:
        raise UserError("There's no earlier version to go back to.")
    got = read_update_file(backups[-1])
    if not got:
        raise UserError("The backup is damaged, so ModHub can't go back to it.")
    me = Path(__file__).resolve()
    tmp = me.with_name(me.name + ".new")
    tmp.write_text(got[1], "utf-8")
    os.replace(tmp, me)
    backups[-1].unlink()
    return got[0]


# =========================================================================== #
# Web server
# =========================================================================== #
def _session_key():
    """The window's key. It stays the same between runs, so a window Edge restores, or one left open across an
    update, still works. It lives in ModHub's private folder, which only your account can read."""
    f = DATA_DIR / "session-key"
    try:
        k = f.read_text("utf-8").strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{32}", k):
            return k
    except OSError:
        pass
    k = secrets.token_urlsafe(24)
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        f.write_text(k, "utf-8")
        private(f)
    except OSError:
        pass
    return k


TOKEN = _session_key()
VERSIONS_CACHE = {"list": None, "fetching": False, "tried": False}
VERSIONS_READY = threading.Event()
VERSIONS_FILE = DATA_DIR / "versions-cache.json"
try:  # last time's list, so the window never waits for Modrinth when it opens
    _vl = json.loads(VERSIONS_FILE.read_text("utf-8"))
    if isinstance(_vl, list) and _vl and all(isinstance(x, dict) and "v" in x for x in _vl):
        VERSIONS_CACHE["list"] = _vl
except (OSError, ValueError):
    pass


def prefetch_versions():
    """Fetch the Minecraft version list in the background so the window never waits on it for long."""
    if VERSIONS_CACHE["fetching"]:
        return
    VERSIONS_CACHE["fetching"] = True
    VERSIONS_READY.clear()  # so anyone waiting gets this fetch's result, not the last one

    def work():
        try:
            tags = http_json("GET", f"{MODRINTH}/tag/game_version", retries=2) or []
            if tags:
                VERSIONS_CACHE["list"] = [{"v": t["version"], "type": t.get("version_type", "release")} for t in tags]
                VERSIONS_CACHE["at"] = time.time()
                try:
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    tmp = VERSIONS_FILE.with_suffix(".tmp")
                    tmp.write_text(json.dumps(VERSIONS_CACHE["list"]), "utf-8")
                    os.replace(tmp, VERSIONS_FILE)
                except OSError:
                    pass
        except Exception:
            pass  # keep the old list; try again later
        finally:
            VERSIONS_CACHE["fetching"] = False
            VERSIONS_CACHE["tried"] = True
            VERSIONS_READY.set()
        notice_new_version()
    threading.Thread(target=work, daemon=True).start()


# ---- noticing new Minecraft versions ----
VERSION_REFRESH_SECONDS = 30 * 60
READY_RECHECK_SECONDS = 6 * 60 * 60
VERSIONS_MIN_REFRESH = 60
NEWEST_CHECK = {"running": False}


def newest_release():
    for v in VERSIONS_CACHE.get("list") or []:
        if v["type"] == "release":
            return v["v"]
    return None


def notice_new_version():
    """Remember the newest release; when a newer one shows up, check how many of your mods are ready for it."""
    newest = newest_release()
    if not newest:
        return
    with CFG_LOCK:
        seen = CFG.get("seen_newest")
        if not seen:  # first run: nothing is "new" yet
            CFG["seen_newest"] = newest
            save_config(CFG)
            return
        is_new = version_tuple(newest) > version_tuple(seen)
        chk = CFG.get("newest_check") or {}
        stale = chk.get("version") != newest or time.time() - chk.get("at", 0) > READY_RECHECK_SECONDS
        favs = list(CFG["favorites"])
        loader = (CFG.get("last") or {}).get("loader") or CFG.get("loader") or "fabric"
        ports = dict(CFG.get("ports") or {})
    if is_new and stale and favs and not NEWEST_CHECK["running"]:
        threading.Thread(target=check_newest, args=(newest, favs, loader, ports), daemon=True).start()


def check_newest(gv, favs, loader, ports):
    NEWEST_CHECK["running"] = True
    try:
        items = resolve(Job(), favs, gv, loader, ports)
        mine = [i for i in items if i["favorite"]]
        ready = [i for i in mine if i["status"] == "ready"]
        with CFG_LOCK:
            CFG["newest_check"] = {"version": gv, "at": time.time(), "ready": len(ready), "total": len(mine),
                                   "not_ready": [i["name"] for i in mine if i["status"] != "ready"][:12]}
            save_config(CFG)
    except Exception:
        traceback.print_exc()
    finally:
        NEWEST_CHECK["running"] = False


def version_watch():
    """Look for new Minecraft versions every so often while ModHub is open."""
    while True:
        time.sleep(VERSION_REFRESH_SECONDS)
        prefetch_versions()


def versions_view(refresh=False):
    if refresh and time.time() - VERSIONS_CACHE.get("at", 0) > VERSIONS_MIN_REFRESH:
        prefetch_versions()
        VERSIONS_READY.wait(4)
    with CFG_LOCK:
        seen = CFG.get("seen_newest")
        chk = CFG.get("newest_check")
    newest = newest_release()
    new = newest if newest and seen and version_tuple(newest) > version_tuple(seen) else None
    return {"versions": VERSIONS_CACHE.get("list") or [], "newest": newest, "new_version": new,
            "newest_check": chk if chk and chk.get("version") == new else None, "checking": NEWEST_CHECK["running"]}


def state():
    with CFG_LOCK:
        cfg = json.loads(json.dumps(CFG))
    if VERSIONS_CACHE["list"] is None and not VERSIONS_CACHE["tried"]:
        # very first start with no saved list: give Modrinth a moment, then open anyway (the window fetches it later)
        prefetch_versions()
        VERSIONS_READY.wait(1.5)
    defaults = {k: str(v) for k, v in default_paths().items()}
    launchers = []
    for lid, L in LAUNCHERS.items():
        found = None
        if L["path"]:
            found = launcher_path(cfg, L["path"]).exists()
        elif lid == "lunar":
            found = (Path.home() / ".lunarclient").exists()
        launchers.append({"id": lid, "name": L["name"], "desc": L["desc"], "found": found,
                          "folder": bool(L.get("folder"))})
    return {"favorites": cfg["favorites"], "loader": cfg.get("loader", "fabric"), "paths": cfg.get("paths", {}), "default_paths": defaults,
            "last": cfg.get("last", {}), "versions": VERSIONS_CACHE["list"] or [], "launchers": launchers,
            "data_dir": str(DATA_DIR), "in_window": APP["proc"] is not None or APP["webview"] is not None,
            "shortcut_done": bool(cfg.get("shortcut_done")), "platform": platform.system(),
            "native": APP["webview"] is not None, "webview_installed": has_webview(),
            "native_broken": native_broken_now(cfg), "version": APP_VERSION, "update": find_update(), "changelog": APP_CHANGES,
            "has_backup": any((DATA_DIR / "backups").glob("modhub-*.py")) if (DATA_DIR / "backups").is_dir() else False,
            "loadouts": loadouts_view(CFG), "active_loadout": cfg.get("active_loadout"),
            "installs": _openable_installs(cfg.get("installs", [])), "caught_up": cfg.get("caught_up", []),
            "watching": len(cfg.get("watch") or {}), "crashes": cfg.get("crashes", []),
            "watch_list": sorted([{**w, "wk": k} for k, w in (cfg.get("watch") or {}).items()], key=lambda w: w.get("since", ""), reverse=True),
            "live_packs": live_view(cfg), "live_enabled": bool(live_url()), "clip_detect": cfg.get("clip_detect", True), "pop_share": cfg.get("pop_share", True), "features": sorted(FEATURES), "links": links_state(),
            "update_source": current_update_source(cfg), "update_auto": cfg.get("update_auto", True),
            "update_last_check": cfg.get("update_last_check"), "just_updated": cfg.get("just_updated"),
            "mod_updates": cfg.get("mod_updates"), "dev_mode": bool(cfg.get("dev_mode")), "dev_features": dev_features(cfg) if cfg.get("dev_mode") else {}, "notice": current_notice(cfg), "dev_has_token": bool(cfg.get("dev_github_token")), "pinned": PIN_FILE.exists(), "theme": theme_of(cfg), "secrets": [x for x in cfg.get("secrets", []) if x in SECRETS], "frozen": FROZEN, "os": platform.system(), "app_switch": app_switch_state(),
            "native_prompt_dismissed": bool(cfg.get("native_prompt_dismissed")), **{k: v for k, v in versions_view().items() if k != "versions"}}


def api(path, body):
    if path == "/api/state":
        if not UI_SEEN.is_set():
            UI_SEEN.set()
            log_startup("page loaded")
        return state()
    if path == "/api/search":
        qtext = (body.get("q") or "").strip()
        kind = body.get("kind") if body.get("kind") in ("resourcepack", "shader") else "mod"
        try:
            return {"results": mr_search(qtext, body.get("loader") or None, kind=kind), "errors": []}
        except Exception as e:
            return {"results": [], "errors": [f"Modrinth search didn't work: {e}"]}
    if path == "/api/discover":
        kind = body.get("kind") if body.get("kind") in ("resourcepack", "shader") else "mod"
        loader = body.get("loader") if body.get("loader") in LOADERS else "fabric"
        try:
            return discover_feed(kind, (body.get("version") or "").strip(), loader)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise UserError(f"Couldn't reach Modrinth. Check your internet. ({e})")
    if path == "/api/project":
        loader = body.get("loader") if body.get("loader") in LOADERS else "fabric"
        pid = str(body.get("id") or "").strip()
        if not re.fullmatch(r"[\w.-]{1,64}", pid):
            raise UserError("Bad project.")
        try:
            return project_page(pid, (body.get("version") or "").strip(), loader)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise UserError(f"Couldn't reach Modrinth. Check your internet. ({e})")
    if path == "/api/favorites/add":
        m = body.get("mod") or {}
        if m.get("source") != "modrinth" or not m.get("id"):
            raise UserError("Bad mod.")
        with CFG_LOCK:
            if not any(f["source"] == m["source"] and str(f["id"]) == str(m["id"]) for f in CFG["favorites"]):
                entry = {k: m.get(k) for k in ("source", "id", "slug", "name", "icon", "desc", "url", "kind")}
                entry["kind"] = entry.get("kind") or "mod"
                CFG["favorites"].append(entry)
                save_config(CFG)
        return {"favorites": CFG["favorites"]}
    if path == "/api/favorites/remove":
        with CFG_LOCK:
            gone = [f for f in CFG["favorites"] if f["source"] == body.get("source") and str(f["id"]) == str(body.get("id"))]
            CFG["favorites"][:] = [f for f in CFG["favorites"] if f not in gone]
            still_used = {str(f["id"]) for lo in CFG["loadouts"].values() for f in lo["favorites"] if f.get("source") == "local"}
            save_config(CFG)
        for f in gone:
            if f["source"] == "local" and re.fullmatch(r"[\w-]+", str(f["id"])) and str(f["id"]) not in still_used:
                shutil.rmtree(LOCAL_DIR / str(f["id"]), ignore_errors=True)
        return {"favorites": CFG["favorites"]}
    if path == "/api/loadouts/cover":
        _feature("covers")
        return set_loadout_cover(str(body.get("id")), str(body.get("action")), body.get("mat"), body.get("data"), body.get("opts"))
    if path == "/api/loadouts/switch":
        with CFG_LOCK:
            if body.get("id") not in CFG["loadouts"]:
                raise UserError("That loadout doesn't exist.")
            CFG["active_loadout"] = body["id"]
            CFG["favorites"] = CFG["loadouts"][body["id"]]["favorites"]
            save_config(CFG)
        return state()
    if path == "/api/loadouts/create":
        name = (body.get("name") or "").strip()[:40]
        if not name:
            raise UserError("Give the loadout a name.")
        with CFG_LOCK:
            if any(v["name"].lower() == name.lower() for v in CFG["loadouts"].values()):
                raise UserError(f"You already have a loadout called {name}.")
            lid = uuid.uuid4().hex[:8]
            favs = json.loads(json.dumps(CFG["favorites"])) if body.get("copy") else []
            CFG["loadouts"][lid] = {"name": name, "favorites": favs}
            if "covers" in FEATURES and isinstance(body.get("cover"), dict):
                cv = _clean_cover(body["cover"])
                if cv:
                    CFG["loadouts"][lid]["cover"] = cv
            CFG["active_loadout"] = lid
            CFG["favorites"] = CFG["loadouts"][lid]["favorites"]
            save_config(CFG)
        if "covers" in FEATURES and body.get("image"):
            try:
                set_loadout_cover(lid, "image", data=body["image"])
            except UserError as e:
                print("New loadout's picture wasn't kept:", e)
        return state()
    if path == "/api/loadouts/rename":
        name = (body.get("name") or "").strip()[:40]
        with CFG_LOCK:
            if body.get("id") not in CFG["loadouts"] or not name:
                raise UserError("Give the loadout a name.")
            if any(k != body["id"] and v["name"].lower() == name.lower() for k, v in CFG["loadouts"].items()):
                raise UserError(f"You already have a loadout called {name}.")
            CFG["loadouts"][body["id"]]["name"] = name
            for r in CFG.get("installs", []):
                if r.get("loadout") == body["id"]:
                    r["loadout_name"] = name
            save_config(CFG)
        return state()
    if path == "/api/loadouts/delete":
        with CFG_LOCK:
            lid = body.get("id")
            if lid not in CFG["loadouts"]:
                raise UserError("That loadout doesn't exist.")
            if len(CFG["loadouts"]) == 1:
                raise UserError("You need at least one loadout.")
            gone = CFG["loadouts"].pop(lid)
            try:
                (COVERS_DIR / f"{lid}.png").unlink()
            except OSError:
                pass
            if CFG["active_loadout"] == lid:
                CFG["active_loadout"] = next(iter(CFG["loadouts"]))
                CFG["favorites"] = CFG["loadouts"][CFG["active_loadout"]]["favorites"]
            still_used = {str(f["id"]) for lo in CFG["loadouts"].values() for f in lo["favorites"] if f.get("source") == "local"}
            save_config(CFG)
        for f in gone["favorites"]:
            if f.get("source") == "local" and str(f["id"]) not in still_used and re.fullmatch(r"[\w-]+", str(f["id"])):
                shutil.rmtree(LOCAL_DIR / str(f["id"]), ignore_errors=True)
        return state()
    if path == "/api/instances/update":
        return {"job": start_job(update_instance_job, body.get("id"))}
    if path == "/api/instances/check":
        return {"job": start_job(check_instance_job, body.get("id"))}
    if path == "/api/problems/turn_off":
        return turn_off_mod(body.get("id"), body.get("file") or "")
    if path == "/api/instances/update_all":
        return {"job": start_job(update_all_job)}
    if path == "/api/instances/rename":
        return rename_instance(body.get("id"), body.get("name"))
    if path == "/api/instances/remove":
        with CFG_LOCK:
            CFG["installs"] = [r for r in CFG.get("installs", []) if r["id"] != body.get("id")]
            save_config(CFG)
        return state()
    if path == "/api/watch/check":
        return {"found": check_watched(), **{k: v for k, v in state().items() if k in ("caught_up", "watching")}}
    if path == "/api/backup/save":
        return save_library_backup()
    if path == "/api/perf":
        return {"mods": perf_list(body.get("loader"), (body.get("version") or "").strip() or None)}
    if path == "/api/perf/add":
        added = perf_add(set(body.get("ids") or []))
        return {"added": added, "favorites": CFG["favorites"]}
    if path == "/api/settings_sources":
        with CFG_LOCK:
            cfg = json.loads(json.dumps({k: v for k, v in CFG.items() if k != "favorites"}))
        return {"sources": settings_sources(cfg)}
    if path == "/api/crashes/scan":
        scan_crashes()
        return {"crashes": CFG.get("crashes", [])}
    if path == "/api/crashes/fix":
        c = next((c for c in CFG.get("crashes", []) if c["install_id"] == body.get("id")), None)
        if not c:
            raise UserError("That crash isn't here any more.")
        try:
            text = Path(c["file"]).read_text("utf-8", "replace")[-200000:]
        except OSError:
            text = ""
        return {"job": start_autofix(c["install_id"], text)}
    if path == "/api/crashes/dismiss":
        with CFG_LOCK:
            CFG["crashes"] = [c for c in CFG.get("crashes", []) if c["install_id"] != body.get("id")]
            save_config(CFG)
        return {"crashes": CFG.get("crashes", [])}
    if path == "/api/crashes/excerpt":
        c = next((c for c in CFG.get("crashes", []) if c["install_id"] == body.get("id")), None)
        if not c:
            raise UserError("That crash isn't here any more.")
        return {"text": f"My modded Minecraft ({c['version']}, {LOADER_NAMES_PY.get(c['loader'], c['loader'])}) crashed. "
                        f"Can you tell me why and how to fix it? Here's the crash report:\n\n" + crash_excerpt(c["file"])}
    if path == "/api/watch/add":
        return watch_add(body.get("mod") or {}, body.get("version"), body.get("loader"), body.get("auto"))
    if path == "/api/watch/remove":
        with CFG_LOCK:
            (CFG.get("watch") or {}).pop(str(body.get("wk") or ""), None)
            save_config(CFG)
        return state()
    if path == "/api/watch/auto":
        with CFG_LOCK:
            w = (CFG.get("watch") or {}).get(str(body.get("wk") or ""))
            if w:
                w["auto"] = bool(body.get("on"))
                save_config(CFG)
        return state()
    if path == "/api/caught_up/apply":
        return {"job": start_job(apply_caught_up_job, body.get("key"), body.get("version"))}
    if path == "/api/caught_up/dismiss":
        with CFG_LOCK:
            CFG["caught_up"] = [x for x in CFG.get("caught_up", [])
                                if not (x["key"] == body.get("key") and x["version"] == body.get("version"))]
            save_config(CFG)
        return state()
    if path == "/api/local/version":
        set_local_version(body.get("id"), body.get("file"), body.get("version"))
        return {"favorites": CFG["favorites"]}
    if path == "/api/local/remove_file":
        remove_local_file(body.get("id"), body.get("file"))
        return {"favorites": CFG["favorites"]}
    if path == "/api/local/add_paths":
        added = []
        for path_str in body.get("paths") or []:
            src = Path(path_str)
            if src.is_file() and src.suffix.lower() in (".jar", ".zip"):  # mods, resource packs, shaders
                added.append(add_local_file(src, src.name, body.get("version") or None)["item"]["name"])
        return {"added": added, "favorites": CFG["favorites"]}
    if path == "/api/app_switch":
        if body.get("start"):
            threading.Thread(target=switch_to_app, kwargs={"manual": True}, daemon=True).start()
            time.sleep(0.2)
        return app_switch_state()
    if path == "/api/mods/updates":
        return {"job": start_job(mod_updates_job)}
    if path == "/api/mods/updates/apply":
        ids = body.get("instances")
        return {"job": start_job(apply_mod_updates_job, ids if isinstance(ids, list) else None)}
    if path == "/api/share/code":
        return share_code(body.get("loadout"))
    if path == "/api/share/file":
        return share_save_file(body.get("loadout"))
    if path == "/api/share/mrpack":
        return {"job": start_job(mrpack_job, body.get("loadout"), body.get("version"), body.get("loader"))}
    if path == "/api/share/preview":
        return share_preview_code(str(body.get("code") or "")[:600_000])
    if path == "/api/share/import":
        return share_import(str(body.get("token") or ""), "add" if body.get("mode") == "add" else "new", body.get("name"))
    if path == "/api/instance/mods":
        _feature("why")
        return instance_mods(str(body.get("id") or ""))
    if path == "/api/instance/mod_off":
        _feature("why")
        rec = _rec(str(body.get("id") or ""))
        turn_off_mod(rec["id"], str(body.get("file") or ""))
        return instance_mods(rec["id"])
    if path == "/api/tm":
        _feature("tm")
        return tm_view(str(body.get("id") or ""))
    if path == "/api/tm/restore":
        _feature("tm")
        return {"job": start_job(tm_restore_job, str(body.get("id") or ""), str(body.get("at") or ""))}
    if path == "/api/storage":
        _feature("storage")
        return {"job": start_job(storage_job)}
    if path == "/api/storage/clean":
        _feature("storage")
        keys = [k for k in body.get("keys") or [] if k in ("logs", "temp", "updates", "tm")]
        if "tm" in keys:
            tm_clear_old()
        return storage_clean(keys)
    if path == "/api/popular":
        _feature("popular")
        if not LIVE_URL:
            return {"mods": []}
        return {"mods": popular_mods(str(body.get("version") or ""), body.get("loader") if body.get("loader") in LOADERS else "fabric")}
    if path == "/api/popular/share":
        _feature("popular")
        with CFG_LOCK:
            CFG["pop_share"] = bool(body.get("on"))
            save_config(CFG)
        return state()
    if path == "/api/keysync":
        return keysync_view()
    if path == "/api/keysync/copy":
        w = body.get("what") if isinstance(body.get("what"), dict) else None
        return keysync_copy(str(body.get("source") or ""), [str(x) for x in body.get("targets") or []], what=w and {"keys": bool(w.get("keys")), "configs": bool(w.get("configs"))})
    if path == "/api/keysync/set":
        return keysync_set(body.get("auto"), [str(x) for x in body.get("members") or []], body.get("what"))
    if path == "/api/links":
        return set_links(bool(body.get("on")))
    if path == "/api/uninstall/preview":
        return uninstall_preview()
    if path == "/api/uninstall":
        if body.get("confirm") != "remove":
            raise UserError("Confirm first.")
        return uninstall_now()
    if path == "/api/share/pending":
        return pending_pack(bool(body.get("clipboard")))
    if path == "/api/share/incoming":
        c = find_code(str(body.get("code") or ""))
        if c:
            INCOMING["code"] = c
        return {"ok": bool(c)}
    if path == "/api/share/clip_setting":
        with CFG_LOCK:
            CFG["clip_detect"] = bool(body.get("on"))
            save_config(CFG)
        return state()
    if path == "/api/share/live/start":
        return {**live_start(body.get("loadout")), **state()}
    if path == "/api/share/live/stop":
        return live_stop(str(body.get("loadout") or ""))
    if path == "/api/share/live/check":
        lid = str(body.get("loadout") or "") or None
        live_check_follow(lid)
        return state()
    if path == "/api/share/live/apply":
        return {"job": start_job(live_apply_job, str(body.get("loadout") or ""))}
    if path == "/api/share/live/later":
        with CFG_LOCK:
            lv = (CFG["loadouts"].get(str(body.get("loadout") or "")) or {}).get("live")
            if isinstance(lv, dict) and lv.get("pending"):
                lv["pending"]["later"] = True
                save_config(CFG)
        return state()
    if path == "/api/share/live/unfollow":
        with CFG_LOCK:
            lo = CFG["loadouts"].get(str(body.get("loadout") or ""))
            if lo:
                lo.pop("live", None)
                save_config(CFG)
        return state()
    if path == "/api/dev/stats":
        return dev_stats()
    if path == "/api/dev/leave":
        with CFG_LOCK:
            CFG["dev_mode"] = False
            CFG["dev_features"] = {**dev_features(), "beta": False}
            save_config(CFG)
        UPDATE_WAKE.set()
        return {"dev_mode": False}
    if path == "/api/dev/features":
        with CFG_LOCK:
            if not CFG.get("dev_mode"):
                raise UserError("Developer mode is off.")
            f = dev_features()
            for k, v in (body.get("set") or {}).items():
                if k in DEV_FEATURES:
                    f[k] = bool(v)
            CFG["dev_features"] = f
            save_config(CFG)
        if "beta" in (body.get("set") or {}):
            UPDATE_WAKE.set()  # look at the right channel straight away
        return {"dev_features": f}
    if path == "/api/dev/downloads":
        return dev_downloads()
    if path == "/api/dev/versions":
        return dev_versions()
    if path == "/api/dev/versions/install":
        _need_dev("versions")
        return {"job": start_job(dev_install_version_job, str(body.get("sha") or ""), str(body.get("version") or ""))}
    if path == "/api/dev/versions/unpin":
        _need_dev("versions")
        if PIN_FILE.exists():
            PIN_FILE.unlink()
        return {"pinned": False}
    if path == "/api/dev/debug":
        return dev_debug(body.get("action"))
    if path == "/api/dev/notice":
        return dev_publish_notice(body.get("text"), body.get("link"), body.get("until"), body.get("token"), body.get("label"))
    if path == "/api/notice/dismiss":
        with CFG_LOCK:
            n = CFG.get("notice") or {}
            if n.get("id"):
                CFG["notices_dismissed"] = (CFG.get("notices_dismissed") or [])[-20:] + [n["id"]]
                save_config(CFG)
        return {"notice": None}
    if path == "/api/secret/dev":
        code = body.get("code")
        time.sleep(0.6)  # keeps guessing slow
        if not isinstance(code, str) or len(code) > 200 or not secrets.compare_digest(
                hashlib.pbkdf2_hmac("sha256", code.strip().lower().encode(), bytes.fromhex(DEV_SALT), 300000).hex(), DEV_HASH):
            return {"ok": False}
        with CFG_LOCK:
            CFG["secrets"] = list(SECRETS)
            CFG["dev_mode"] = True
            save_config(CFG)
        return {"ok": True, "secrets": list(SECRETS), "dev_mode": True}
    if path == "/api/secret":
        name = body.get("name")
        if name not in SECRETS:
            raise UserError("That's not a secret.")
        with CFG_LOCK:
            found = [x for x in CFG.get("secrets", []) if x in SECRETS]
            new = name not in found
            if new:
                CFG["secrets"] = found + [name]
                save_config(CFG)
        return {"secrets": CFG["secrets"] if new else found, "new": new}
    if path == "/api/theme":
        with CFG_LOCK:
            if body.get("reset"):
                CFG["theme"] = {"mode": theme_of(CFG)["mode"]}
            else:
                CFG["theme"] = {**theme_of(CFG), **{k: v for k, v in body.items() if k in THEME_DEFAULTS}}
            t = theme_of(CFG)
            CFG["theme"] = t
            save_config(CFG)
        return {"theme": t}
    if path == "/api/settings":
        with CFG_LOCK:
            if body.get("loader") in LOADERS:
                CFG["loader"] = body["loader"]
            if isinstance(body.get("paths"), dict):
                CFG["paths"] = {k: v.strip() for k, v in body["paths"].items() if isinstance(v, str) and v.strip()}
            save_config(CFG)
        return state()
    if path == "/api/check":
        return {"job": start_job(check_job, (body.get("version") or "").strip(), body.get("loader") or "fabric")}
    if path == "/api/install":
        return {"job": start_job(install_job, body)}
    if path == "/api/import":
        return {"job": start_job(import_job, body.get("folder"))}
    if path == "/api/job":
        job = JOBS.get(body.get("id"))
        if not job:
            raise UserError("Unknown job")
        return job.view(int(body.get("since") or 0))
    if path == "/api/open":
        p = body.get("path") or ""
        if p not in OPENABLE:
            raise UserError("Not allowed")
        target = Path(p)
        open_path(target if target.is_dir() else target.parent)
        return {"ok": True}
    if path == "/api/port/info":
        return port_info(body.get("key") or "", (body.get("version") or "").strip(), body.get("loader") or "fabric")
    if path == "/api/port/start":
        return {"job": start_job(port_start_job, body.get("key") or "", (body.get("version") or "").strip(),
                                 body.get("loader") or "fabric")}
    if path == "/api/ports":
        return ports_view()
    if path == "/api/port/start_builtin":
        _feature("modport")
        return {"job": start_job(port_builtin_start_job, body.get("key") or "", (body.get("version") or "").strip(),
                                 body.get("loader") or "fabric")}
    if path == "/api/port/stop":
        return port_stop(body.get("id"))
    if path == "/api/port/continue":
        return port_continue(body.get("id"))
    if path == "/api/port/settings":
        _feature("modport")
        return set_port_settings(body) if body else port_settings()
    if path == "/api/port/relaunch":
        with CFG_LOCK:
            p = (CFG.get("ports") or {}).get(body.get("id"))
        if not p or not Path(p["dir"]).exists():
            raise UserError("That port's folder is gone.")
        return launch_claude(Path(p["dir"]))
    if path == "/api/port/add_jar":
        return port_add_jar(body)
    if path == "/api/port/remove":
        return port_remove(body.get("id"))
    if path == "/api/mod_folders":
        with CFG_LOCK:
            cfg = json.loads(json.dumps(CFG))
        return {"folders": find_mod_folders(cfg)}
    if path == "/api/pick":
        if not PICK_LOCK.acquire(blocking=False):
            raise UserError("A folder picker is already open. Look for it behind this window.")
        try:
            return {"path": pick_path(body.get("kind", "folder"), body.get("title") or "Choose a folder",
                                      body.get("start") or "")}
        finally:
            PICK_LOCK.release()
    if path == "/api/versions":
        return versions_view(refresh=bool(body.get("refresh")))
    if path == "/api/versions/seen":
        with CFG_LOCK:
            newest = newest_release()
            if newest:
                CFG["seen_newest"] = newest
            CFG.pop("newest_check", None)
            save_config(CFG)
        return versions_view()
    if path == "/api/focus":
        return {"focused": focus_native_window()}
    if path == "/api/window/setup":
        return {"job": start_job(install_webview_job)}
    if path == "/api/update/auto":
        with CFG_LOCK:
            CFG["update_auto"] = bool(body.get("on"))
            save_config(CFG)
        return state()
    if path == "/api/update/dismiss_note":
        with CFG_LOCK:
            CFG.pop("just_updated", None)
            save_config(CFG)
        return {"ok": True}
    if path == "/api/update/nudge":
        due = time.time() - UPDATE_LAST["t"] > UPDATE_NUDGE_SECONDS
        if due and current_update_source():
            UPDATE_WAKE.set()
        return {"nudged": due}
    if path == "/api/update/status":
        return {"update": find_update(), "update_last_check": CFG.get("update_last_check")}
    if path == "/api/update/check":
        if current_update_source():
            if (check_online_update(quick=bool(body.get("quick"))) or {}).get("status") == "up_to_date":
                t = threading.Thread(target=fetch_five, args=(True,), daemon=True)
                t.start()
                t.join(4 if body.get("quick") else 300)  # a slow download carries on while the page shows it
                if FIVE_NOW["version"]:
                    with CFG_LOCK:
                        CFG["update_last_check"] = {"at": now_iso(), "status": "downloading", "version": FIVE_NOW["version"]}
        return {"update": find_update(force=True), "version": APP_VERSION, "update_last_check": CFG.get("update_last_check")}
    if path == "/api/update/status":  # no network: what the last check found
        return {"update": find_update(force=True), "version": APP_VERSION, "update_last_check": CFG.get("update_last_check")}
    if path == "/api/update/apply" and body.get("path") == "five":
        if any(not j.done for j in list(JOBS.values())):
            raise UserError("Wait until ModHub has finished what it's doing, then try again.")
        v = start_five([a for a in sys.argv[1:] if a == "--no-browser"])
        threading.Timer(0.6, shutdown).start()
        return {"version": v}
    if path == "/api/update/apply":
        lb = leave_beta_update()
        new_version = apply_update(body.get("path") or "", allow_older=bool(lb and str(lb[1]) == body.get("path")))
        restart_app()
        return {"version": new_version}
    if path == "/api/update/undo":
        v = undo_update()
        restart_app()
        return {"version": v}
    if path == "/api/window/shown":
        if not WINDOW["shown"].is_set():
            log_startup("window shown")
        WINDOW["shown"].set()
        return {"ok": True}
    if path == "/api/window/retry":
        with CFG_LOCK:
            CFG.pop("native_broken", None)
            save_config(CFG)
        restart_app()
        return {"ok": True}
    if path == "/api/log":
        return {"log": log_tail(60)}
    if path == "/api/window/restart":
        restart_app()
        return {"ok": True}
    if path == "/api/window/dismiss":
        with CFG_LOCK:
            CFG["native_prompt_dismissed"] = True
            save_config(CFG)
        return {"ok": True}
    if path == "/api/ping":
        return {"ok": True, "app": "modhub", "version": APP_VERSION, "busy": any(not j.done for j in list(JOBS.values()))}
    if path == "/api/shortcut":
        made = create_shortcuts()
        with CFG_LOCK:
            CFG["shortcut_done"] = True
            save_config(CFG)
        return {"made": made}
    if path == "/api/dismiss_shortcut":
        with CFG_LOCK:
            CFG["shortcut_done"] = True
            save_config(CFG)
        return {"ok": True}
    if path == "/api/quit":
        threading.Timer(0.3, shutdown).start()
        return {"ok": True}
    raise UserError("Not found")


# What ModHub's page may load: its own code, pictures from the web, nothing else.
PAGE_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; media-src 'none'; "
            "object-src 'none'; frame-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class Handler(BaseHTTPRequestHandler):
    server_version = "ModHub"

    def log_message(self, *a):
        pass

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _origin_ok(self):
        """Requests must come from ModHub's own page, never from another website open in your browser."""
        origin = self.headers.get("Origin")
        if not origin:
            return True  # not sent by a web page (or same-origin GET)
        port = self.server.server_address[1]
        return origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def _token_ok(self, given):
        return isinstance(given, str) and secrets.compare_digest(given.encode(), TOKEN.encode())

    def _send(self, code, payload, ctype="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if ctype.startswith("text/html"):
            self.send_header("Content-Security-Policy", PAGE_CSP)
        self.end_headers()
        self.wfile.write(data)

    def _upload(self):
        """A file dragged into ModHub (or picked with Choose files)."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 300_000_000:
                raise UserError("That file is empty or too big.")
            name = safe_filename(urllib.parse.unquote(self.headers.get("X-Filename") or "file.jar"))
            if not name.lower().endswith((".jar", ".zip", ".mrpack", ".modhub")):
                raise UserError(f"{name} isn't a mod (.jar), resource pack (.zip) or modpack (.mrpack).")
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            LOCAL_DIR.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=LOCAL_DIR, suffix=Path(name).suffix)
            try:
                with os.fdopen(fd, "wb") as out:
                    left = n
                    while left:
                        chunk = self.rfile.read(min(left, 1 << 20))
                        if not chunk:
                            break
                        out.write(chunk)
                        left -= len(chunk)
                restore = urllib.parse.urlparse(self.path).path == "/api/backup/restore"
                if not restore and name.lower().endswith(".zip"):
                    try:
                        with zipfile.ZipFile(tmp) as zz:
                            restore = BACKUP_MARKER in zz.namelist()
                    except zipfile.BadZipFile:
                        pass
                if restore:
                    result = restore_library_backup(Path(tmp))
                    return self._send(200, {"restored": result, **state()})
                if name.lower().endswith((".mrpack", ".modhub")):
                    return self._send(200, {"share": share_preview_file(Path(tmp), name)})
                want = (qs.get("version") or [None])[0]
                res = add_local_file(Path(tmp), name, want, (qs.get("item") or [None])[0], explicit_version=bool(want))
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            self._send(200, {**res, "favorites": CFG["favorites"]})
        except UserError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self._send(500, {"error": f"Something went wrong: {e}"})

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        u = urllib.parse.urlparse(self.path)
        if u.path == "/icon.png":
            try:
                return self._send(200, (write_icons() / "modhub-192.png").read_bytes(), "image/png")
            except OSError:
                return self._send(200, icon_png(192), "image/png")
        if u.path == "/cover-preview.png":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            if "mat" in q:
                try:
                    q["mat"] = int(q["mat"])
                except ValueError:
                    q.pop("mat")
            opts = _clean_cover(q)
            lid = q.get("id", "") if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", q.get("id", "")) else "preview"
            with CFG_LOCK:
                lo = CFG.get("loadouts", {}).get(lid) or {}
                saved = dict(lo.get("cover") or {})
            saved.pop("custom", None)
            if "hex" in opts:
                saved.pop("mat", None)
            if "mat" in opts:
                saved.pop("hex", None)
            return self._send(200, cover_from_settings(lid, {**saved, **opts}, lo.get("name", "")), "image/png")
        m = re.fullmatch(r"/cover/([A-Za-z0-9_-]{1,64})\.png", u.path)
        if m:
            return self._send(200, loadout_cover(m.group(1)), "image/png")
        if u.path == "/":
            if not self._token_ok(urllib.parse.parse_qs(u.query).get("t", [""])[0]):
                # A ModHub window with an old key (say, one Edge restored). The browser marks navigations it starts
                # itself with Sec-Fetch-Site: none, and websites can't fake that, so only those get the current key.
                if self.headers.get("Sec-Fetch-Site") == "none" and self.headers.get("Sec-Fetch-Mode") == "navigate":
                    self.send_response(302)
                    self.send_header("Location", f"/?t={TOKEN}")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                return self._send(403, b"This ModHub window is out of date. Close it and open ModHub again.", "text/plain")
            return self._send(200, page_html().encode(), "text/html; charset=utf-8")
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok() or not self._origin_ok() or not self._token_ok(self.headers.get("X-Token")):
            return self._send(403, {"error": "forbidden"})
        if urllib.parse.urlparse(self.path).path in ("/api/local/upload", "/api/backup/restore"):
            return self._upload()
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > 2_000_000:
                return self._send(413, {"error": "Request too big."})
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if not isinstance(body, dict):
                raise UserError("Bad request.")
            self._send(200, api(urllib.parse.urlparse(self.path).path, body))
        except UserError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self._send(500, {"error": f"Something went wrong: {e}"})


# =========================================================================== #
# Running as an app: own window, no console, one instance, shortcuts
# =========================================================================== #
APP = {"proc": None, "server": None, "webview": None}
UI_SEEN = threading.Event()  # the page has loaded and asked for its first state


def startup_age():
    """Seconds since ModHub was started, unpacking of ModHub.exe included, for the start-up times in the log."""
    try:
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and "--window" not in sys.argv and is_onefile():
            return time.time() - os.stat(meipass).st_ctime
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = wintypes.HANDLE
            k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            t = [wintypes.FILETIME() for _ in range(4)]
            if k.GetProcessTimes(k.GetCurrentProcess(), *[ctypes.byref(x) for x in t]):
                return time.time() - (((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime) / 1e7 - 11644473600)
        elif sys.platform.startswith("linux"):
            start = int(open("/proc/self/stat").read().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
            return float(open("/proc/uptime").read().split()[0]) - start
    except Exception:
        pass
    return None


def log_startup(what):
    age = startup_age()
    if age is not None and 0 <= age < 600:
        print(f"Start-up: {what} after {age:.2f}s")
RUNNING_FILE = DATA_DIR / "running.json"
PREFERRED_PORT = 47811


def setup_logging():
    """With pythonw there's no console, so send output to a log file instead."""
    if sys.stdout is None or sys.stderr is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        log = open(DATA_DIR / "modhub.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


FAST_START = DATA_DIR / "fast-start.py"
FAST_START_CODE = '''"""Starts ModHub from Python's saved compiled copy of it, instead of reading the whole file again.

ModHub writes this file itself. Run as: python fast-start.py path/to/modhub.py [options]
"""
import importlib.machinery
import importlib.util
import os
import sys

sys.dont_write_bytecode = False  # keep the compiled copy (frozen apps turn this off)
target = os.path.abspath(sys.argv[1])
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(target))
loader = importlib.machinery.SourceFileLoader("__main__", target)
spec = importlib.util.spec_from_file_location("__main__", target, loader=loader)
module = importlib.util.module_from_spec(spec)
sys.modules["__main__"] = module
loader.exec_module(module)
'''


def fast_args(*rest):
    """The arguments that start this modhub.py again, through the fast starter when it's ready."""
    script = str(Path(__file__).resolve())
    try:
        if not FAST_START.exists() or FAST_START.read_text("utf-8") != FAST_START_CODE:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            tmp = FAST_START.with_suffix(".tmp")
            tmp.write_text(FAST_START_CODE, "utf-8")
            os.replace(tmp, FAST_START)
        return [str(FAST_START), script, *rest]
    except OSError:
        return [script, *rest]


def child_env():
    """In ModHub.exe, the window can share this copy's unpacked files instead of unpacking its own.
    (Closing ModHub always closes its window first, so those files are never pulled out from under it.)"""
    env = dict(os.environ)
    if FROZEN:
        env.pop("PYINSTALLER_RESET_ENVIRONMENT", None)
    return env


def relaunch_without_console():
    """On Windows, double-clicking modhub.py opens a console. Restart under pythonw so only the app window shows."""
    if platform.system() != "Windows" or "--console" in sys.argv or "--child" in sys.argv:
        return
    exe = Path(sys.executable)
    if exe.name.lower() != "python.exe":
        return
    pyw = exe.with_name("pythonw.exe")
    if not pyw.exists():
        return
    try:
        subprocess.Popen([str(pyw), *fast_args(*sys.argv[1:], "--child")],
                         creationflags=0x00000008 | 0x00000200, close_fds=True)  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        sys.exit(0)
    except OSError:
        pass


def find_app_browser():
    """A Chromium-based browser that can open a page as its own app window."""
    system = platform.system()
    cands = []
    if system == "Windows":
        roots = [os.environ.get(k) for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                    r"BraveSoftware\Brave-Browser\Application\brave.exe"):
            cands += [Path(r) / rel for r in roots if r]
    elif system == "Darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            for app, binary in (("Google Chrome", "Google Chrome"), ("Microsoft Edge", "Microsoft Edge"),
                                ("Brave Browser", "Brave Browser"), ("Chromium", "Chromium")):
                cands.append(base / f"{app}.app" / "Contents" / "MacOS" / binary)
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                     "microsoft-edge", "microsoft-edge-stable", "brave-browser"):
            w = shutil.which(name)
            if w:
                cands.append(Path(w))
    return next((c for c in cands if c.exists()), None)


def open_window(url):
    """Open ModHub in its own app window. Falls back to a normal browser tab."""
    exe = find_app_browser()
    if not exe or "--tab" in sys.argv:
        webbrowser.open(url)
        return None
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    args = [str(exe), f"--app={url}", f"--user-data-dir={DATA_DIR / 'window'}", "--window-size=1280,880",
            "--no-first-run", "--no-default-browser-check", "--disable-features=Translate,MediaRouter",
            "--disable-sync"]
    try:
        return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError:
        webbrowser.open(url)
        return None


# ---- Windows taskbar identity ----
# The app window is an Edge/Chrome window, so by default Windows pins it as "Microsoft Edge" with Edge's
# icon and a relaunch command pointing at an old address. We give the window ModHub's own identity
# (System.AppUserModel properties): its own taskbar group, name and icon, and a relaunch command that
# starts ModHub itself. Pinning it then pins ModHub.
APP_USER_MODEL_ID = "ModHub.MinecraftMods"


def relaunch_command():
    if FROZEN:
        return f'"{sys.executable}"'
    script = Path(__file__).resolve()
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    return f'"{pyw if pyw.exists() else exe}" "{script}"'


def _set_window_identity(hwnd, aumid, relaunch, icon, name):
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("b", ctypes.c_ubyte * 16)]

    def guid(text):
        g = GUID()
        ctypes.memmove(ctypes.byref(g), uuid.UUID(text).bytes_le, 16)
        return g

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

    class PROPVARIANT(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                    ("r3", ctypes.c_ushort), ("pwszVal", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

    iid = guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")  # IPropertyStore
    store = ctypes.c_void_p()
    hr = ctypes.windll.shell32.SHGetPropertyStoreForWindow(wintypes.HWND(hwnd), ctypes.byref(iid), ctypes.byref(store))
    if hr != 0 or not store.value:
        return False
    vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
                                   ctypes.POINTER(PROPVARIANT))(vtbl[6])
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    fmtid = "9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"  # PKEY_AppUserModel_*
    try:
        # relaunch command, relaunch icon, relaunch display name, then the ID itself
        for pid, value in ((2, relaunch), (3, icon), (4, name), (5, aumid)):
            key = PROPERTYKEY(guid(fmtid), pid)
            pv = PROPVARIANT()
            pv.vt = 31  # VT_LPWSTR
            pv.pwszVal = value
            set_value(store, ctypes.byref(key), ctypes.byref(pv))
        commit(store)
    finally:
        release(store)
    return True


def _find_app_windows(title="ModHub", own_process=False):
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []
    me = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) == len(title):
            buf = ctypes.create_unicode_buffer(len(title) + 1)
            user32.GetWindowTextW(hwnd, buf, len(title) + 1)
            if buf.value != title:
                return True
            if own_process:
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == (me if own_process is True else own_process):
                    found.append(hwnd)
            else:
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls, 64)
                if cls.value.startswith("Chrome_WidgetWin"):
                    found.append(hwnd)
        return True

    user32.EnumWindows(callback, 0)
    return found


def _set_window_icon(hwnd, ico_path):
    """Give a window ModHub's icon (title bar + taskbar)."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.LoadImageW.restype = ctypes.c_void_p
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
    IMAGE_ICON, LR_LOADFROMFILE, WM_SETICON = 1, 0x10, 0x80
    big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
    small = user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
    if big:
        user32.SendMessageW(hwnd, WM_SETICON, 1, big)
    if small:
        user32.SendMessageW(hwnd, WM_SETICON, 0, small)


def brand_app_window(seconds=20, own_process=False):
    """Watch for the ModHub window to appear and give it ModHub's taskbar identity."""
    if platform.system() != "Windows":
        return
    try:
        import ctypes
        ctypes.windll.ole32.CoInitialize(None)
        icon = str(write_icons() / "modhub.ico")
        relaunch = relaunch_command()
        done = set()
        end = time.time() + seconds
        while time.time() < end:
            for hwnd in _find_app_windows(own_process=own_process):
                if hwnd in done:
                    continue
                if own_process:
                    _set_window_icon(hwnd, icon)
                if _set_window_identity(hwnd, APP_USER_MODEL_ID, relaunch, f"{icon},0", "ModHub"):
                    done.add(hwnd)
            time.sleep(0.15 if not done else 1.0)
    except Exception:
        traceback.print_exc()


def watch_window(proc):
    """Quit when the app window is closed."""
    started = time.time()
    proc.wait()
    if time.time() - started < 5:
        # it handed off to an already-open window or failed to start; keep serving
        APP["proc"] = None
        return
    print("Window closed, stopping ModHub.")
    shutdown()


def shutdown():
    for proc in (APP["proc"], (globals().get("WINDOW") or {}).get("child")):
        try:
            if proc and proc.poll() is None:
                proc.terminate()
        except Exception:
            pass
    try:
        RUNNING_FILE.unlink()
    except OSError:
        pass
    os._exit(0)


START_LOCK = DATA_DIR / "running.lock"


def take_start_lock():
    """Only one ModHub runs at a time. The system lets go of this lock by itself when the process ends."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        f = open(START_LOCK, "a+b")
    except OSError:
        return "none"  # can't make the lock file: start anyway, as before
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except (OSError, ImportError):
        f.close()
        return None


def lock_is_free():
    f = take_start_lock()
    if f and f != "none":
        f.close()
    return bool(f)


def wait_for_start_lock():
    """Double-clicking the icon starts ModHub twice. The second copy waits here instead of opening a window.
    Returns True if another copy is (or is becoming) the running one."""
    if "--port" in sys.argv:
        return False
    restarting = "--after-restart" in sys.argv
    end = time.time() + (20 if restarting else 40)
    while True:
        lock = take_start_lock()
        if lock:
            APP["lock"] = lock  # keep it open for as long as ModHub runs
            return False
        if not restarting and running_instance():
            return True
        if time.time() > end:
            print("Another ModHub seems stuck starting. Starting anyway.")
            return False
        time.sleep(0.25)


def running_instance():
    """If ModHub is already running, return its address so we can just show its window."""
    try:
        info = json.loads(RUNNING_FILE.read_text("utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/ping", data=b"{}", method="POST",
                                     headers={"X-Token": info["token"], "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=2) as r:
            if json.loads(r.read()).get("app") == "modhub":
                return f"http://127.0.0.1:{info['port']}/?t={info['token']}"
    except Exception:
        pass
    return None


# ---- icon (drawn in code so ModHub stays a single file) ----
def _png(w, h, rows):
    import struct
    import zlib

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


_ICON_CACHE = {}


# ---- pack covers: a little block texture made from each loadout's id ----
COVER_MATERIALS = [  # base, dark, light, ore
    ((86, 125, 70), (60, 92, 50), (118, 160, 92), (196, 176, 96)),     # moss
    ((176, 104, 74), (132, 74, 52), (212, 140, 102), (92, 168, 142)),   # copper
    ((122, 92, 172), (92, 66, 136), (164, 132, 212), (232, 196, 248)),  # amethyst
    ((80, 150, 150), (56, 112, 116), (116, 190, 182), (220, 240, 228)), # prismarine
    ((92, 96, 108), (64, 68, 78), (124, 128, 140), (232, 92, 72)),      # deepslate and redstone
    ((198, 178, 128), (164, 142, 96), (226, 208, 160), (110, 86, 60)),  # birch
    ((56, 84, 160), (40, 60, 122), (88, 118, 196), (236, 204, 92)),     # lapis
    ((148, 64, 60), (110, 44, 44), (184, 92, 80), (244, 196, 120)),     # nether
    ((214, 182, 72), (176, 144, 48), (240, 214, 110), (255, 248, 196)), # gold
    ((70, 118, 108), (50, 88, 82), (98, 150, 136), (180, 220, 120)),    # warped
]
_COVERS = {}


COVER_PATTERNS = ("ore", "bricks", "planks", "checks", "stripes", "smooth")
_EMBLEMS = {  # 8x8 pixel emblems
    "sword": ["......##", ".....###", "....###.", ".#.###..", "..###...", "..##....", ".#..#...", "#......."],
    "pickaxe": [".#####..", "##...##.", ".....##.", "....##.#", "...##...", "..##....", ".##.....", "##......"],
    "heart": ["........", ".##..##.", "########", "########", ".######.", "..####..", "...##...", "........"],
    "star": ["...##...", "...##...", "########", ".######.", "..####..", ".##..##.", ".#....#.", "........"],
    "gem": ["........", "..####..", ".######.", "########", ".######.", "..####..", "...##...", "........"],
    "flame": ["...#....", "...##...", "..###.#.", ".#####..", ".######.", "########", ".######.", "..####.."],
    "leaf": [".....###", "...#####", "..######", ".######.", ".#####..", ".####...", ".#......", "#......."],
    "shield": ["########", "########", "########", "########", ".######.", ".######.", "..####..", "...##..."],
    "house": ["...##...", "..####..", ".######.", "########", ".##..##.", ".##..##.", ".##..##.", ".######."],
    "potion": ["...##...", "...##...", "..####..", ".######.", "########", "########", "########", ".######."],
}
COVER_EMBLEMS = ("none", *_EMBLEMS, "letter")
_FONT = {  # 5x7 letters and digits for the "first letter" emblem
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01111 10000 10000 10011 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "11111 00100 00100 00100 00100 00100 11111", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
}


def _palette_from_hex(hx):
    r, g, b = (int(hx[i:i + 2], 16) for i in (1, 3, 5))
    base = (r, g, b)
    dark = tuple(int(v * .72) for v in base)
    light = tuple(min(255, int(v * 1.22 + 14)) for v in base)
    ore = (min(255, 255 - r // 2 + 30), min(255, 255 - g // 2 + 30), min(255, 255 - b // 2 + 30))
    return base, dark, light, ore


def cover_png(seed, scale=4, material=None, hexcol=None, pattern=None, emblem=None, letter=None):
    """A 16x16 block texture, the same for the same settings every time."""
    import struct
    import zlib
    key = (seed, scale, material, hexcol, pattern, emblem, letter)
    if key in _COVERS:
        return _COVERS[key]
    h = hashlib.sha256(str(seed).encode()).digest()
    rnd = int.from_bytes(h, "big")

    def nxt(n):
        nonlocal rnd
        rnd = (rnd * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return (rnd >> 33) % n
    if isinstance(hexcol, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", hexcol):
        base, dark, light, ore = _palette_from_hex(hexcol)
    else:
        mat = material if isinstance(material, int) and 0 <= material < len(COVER_MATERIALS) else h[0] % len(COVER_MATERIALS)
        base, dark, light, ore = COVER_MATERIALS[mat]
    pattern = pattern if pattern in COVER_PATTERNS else "ore"
    size = 16

    def shade(c, j=6):
        d = nxt(2 * j + 1) - j
        return tuple(max(0, min(255, v + d)) for v in c)
    px = [[base] * size for _ in range(size)]
    seams = [nxt(16) for _ in range(4)]
    for y in range(size):
        for x in range(size):
            r = nxt(10)
            c = dark if r < 3 else light if r > 7 else base
            if pattern == "bricks":
                off = 4 if (y // 4) % 2 else 0
                c = dark if y % 4 == 3 or (x + off) % 8 == 7 else (light if r > 8 else base)
            elif pattern == "planks":
                c = dark if y % 4 == 3 or x == seams[y // 4] else (light if (x * 7 + y // 4 * 3) % 11 == 0 or r > 8 else base)
            elif pattern == "checks":
                c = base if ((x // 4) + (y // 4)) % 2 else light
                c = dark if r == 0 else c
            elif pattern == "stripes":
                c = light if ((x + y) // 3) % 2 else base
                c = dark if r == 0 else c
            elif pattern == "smooth":
                t = y / 15
                c = tuple(int(light[i] * (1 - t) + dark[i] * t) for i in range(3))
            px[y][x] = shade(c, 3 if pattern == "smooth" else 6)
    if pattern == "ore":
        for _ in range(2 + h[1] % 3):
            cx, cy = nxt(size - 3) + 1, nxt(size - 3) + 1
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)):
                if nxt(3):
                    px[(cy + dy) % size][(cx + dx) % size] = ore
    mark = None
    if emblem in _EMBLEMS:
        mark = [(x + 4, y + 4) for y, row in enumerate(_EMBLEMS[emblem]) for x, ch in enumerate(row) if ch == "#"]
    elif emblem == "letter" and isinstance(letter, str) and letter.upper() in _FONT:
        rows = _FONT[letter.upper()].split()
        mark = [(x + 5, y + 4) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "1"]
    if mark:
        on = set(mark)
        edge = tuple(int(v * .3) for v in dark)
        for x, y in mark:  # a dark outline so the emblem reads on any colour
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q not in on and 0 <= q[0] < size and 0 <= q[1] < size:
                        px[q[1]][q[0]] = edge
        for x, y in mark:
            px[y][x] = (246, 242, 232) if (x + y) % 5 else (226, 220, 206)
    w = size * scale
    rows = b"".join(b"\x00" + b"".join(bytes(px[y // scale][x // scale]) for x in range(w)) for y in range(w))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    out = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, w, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))
    if len(_COVERS) > 400:
        _COVERS.clear()
    _COVERS[key] = out
    return out


def cover_from_settings(lid, cv, name=""):
    letter = (cv.get("letter") or next((ch for ch in name.upper() if ch.isalnum() and ch in _FONT), "")) or None
    return cover_png(cv.get("seed") or lid, 4, cv.get("mat"), cv.get("hex"), cv.get("pattern"), cv.get("emblem"), letter)


COVERS_DIR = DATA_DIR / "covers"


def loadout_cover(lid):
    """The picture for a loadout: your own picture, or its block texture (maybe reshuffled or recoloured)."""
    with CFG_LOCK:
        lo = CFG.get("loadouts", {}).get(lid)
        cv = dict((lo or {}).get("cover") or {})
        name = (lo or {}).get("name", "")
    if cv.get("custom"):
        f = COVERS_DIR / f"{lid}.png"
        try:
            return f.read_bytes()
        except OSError:
            pass
    return cover_from_settings(lid, cv, name)


def _cover_version(lo):
    cv = lo.get("cover") or {}
    return hashlib.sha1(json.dumps(cv, sort_keys=True).encode()).hexdigest()[:8] if cv else "0"


def _clean_cover(opts):
    """Only settings ModHub understands, so a picture can never be made from anything odd."""
    out = {}
    if isinstance(opts.get("mat"), int) and 0 <= opts["mat"] < len(COVER_MATERIALS):
        out["mat"] = opts["mat"]
    if isinstance(opts.get("hex"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", opts["hex"]):
        out["hex"] = opts["hex"].lower()
    if opts.get("pattern") in COVER_PATTERNS:
        out["pattern"] = opts["pattern"]
    if opts.get("emblem") in COVER_EMBLEMS:
        out["emblem"] = opts["emblem"]
    if isinstance(opts.get("letter"), str) and len(opts["letter"]) == 1 and opts["letter"].upper() in _FONT:
        out["letter"] = opts["letter"].upper()
    if isinstance(opts.get("seed"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", opts["seed"]):
        out["seed"] = opts["seed"]
    return out


def set_loadout_cover(lid, action, mat=None, data=None, opts=None):
    import base64
    with CFG_LOCK:
        lo = CFG["loadouts"].get(lid)
        if not lo:
            raise UserError("That loadout doesn't exist.")
        cv = dict(lo.get("cover") or {})
    cv.pop("custom", None)
    cv.pop("v", None)
    if action == "shuffle":
        cv["seed"] = secrets.token_hex(4)
    elif action == "material":
        if not isinstance(mat, int) or not 0 <= mat < len(COVER_MATERIALS):
            raise UserError("Pick one of the colours.")
        cv["mat"] = mat
        cv.pop("hex", None)
    elif action == "set":
        new = _clean_cover(opts or {})
        if "hex" in new:
            cv.pop("mat", None)
        if "mat" in new:
            cv.pop("hex", None)
        cv.update(new)
    elif action == "image":
        try:
            raw = base64.b64decode(str(data or ""), validate=True)
        except Exception:
            raise UserError("Couldn't read that picture.")
        if len(raw) > 400_000 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
            raise UserError("That picture is too big or isn't a PNG.")
        w, h = int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")
        if not (8 <= w <= 512 and 8 <= h <= 512):
            raise UserError("Use a picture between 8 and 512 pixels across.")
        COVERS_DIR.mkdir(parents=True, exist_ok=True)
        tmp = COVERS_DIR / f"{lid}.png.tmp"
        tmp.write_bytes(raw)
        os.replace(tmp, COVERS_DIR / f"{lid}.png")
        cv = {"custom": True, "v": secrets.token_hex(3)}
    elif action == "reset":
        cv = {}
        try:
            (COVERS_DIR / f"{lid}.png").unlink()
        except OSError:
            pass
    else:
        raise UserError("Unknown picture change.")
    cv = {k: v for k, v in cv.items() if v is not None}
    with CFG_LOCK:
        if lid in CFG["loadouts"]:
            if cv:
                CFG["loadouts"][lid]["cover"] = cv
            else:
                CFG["loadouts"][lid].pop("cover", None)
            save_config(CFG)
    return state()


def icon_png(n):
    """ModHub's mark as a PNG."""
    if n in _ICON_CACHE:
        return _ICON_CACHE[n]
    _ICON_CACHE[n] = _png(n, n, icon_rgba(n))
    return _ICON_CACHE[n]


def icon_rgba(n):
    """ModHub's mark: a 2x2 block of rounded squares (crimson, slate, slate, light grey) on a black tile."""
    bg, slate, amber, green = (16, 16, 19), (58, 58, 66), (215, 38, 61), (232, 230, 227)  # crimson + light grey on black
    R = n * 0.2  # tile corner radius
    pad, gap = n * 0.2, n * 0.06
    cell = (n - 2 * pad - gap) / 2
    r = cell * 0.2
    colors = [[amber, slate], [slate, green]]

    def inside(x, y, x0, y0, size, rad):
        if not (x0 <= x < x0 + size and y0 <= y < y0 + size):
            return False
        cx = min(max(x, x0 + rad), x0 + size - rad)
        cy = min(max(y, y0 + rad), y0 + size - rad)
        return (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad

    rows = []
    for py in range(n):
        row = bytearray()
        for px in range(n):
            x, y = px + 0.5, py + 0.5
            if not inside(x, y, 0, 0, n, R):
                row += b"\x00\x00\x00\x00"
                continue
            c = bg
            for i in range(2):
                for j in range(2):
                    if inside(x, y, pad + j * (cell + gap), pad + i * (cell + gap), cell, r):
                        c = colors[i][j]
            row += bytes(c) + b"\xff"
        rows.append(bytes(row))
    return rows


def classic_ico(sizes=(16, 24, 32, 48, 64)):
    """A .ico made of plain bitmaps. Windows' window code (System.Drawing) rejects PNG-based icons."""
    import struct
    blobs = []
    for n in sizes:
        rows = icon_rgba(n)
        pixels = b"".join(bytes(b for px in range(n) for b in (r[px * 4 + 2], r[px * 4 + 1], r[px * 4], r[px * 4 + 3]))
                          for r in reversed(rows))  # bottom-up BGRA
        stride = ((n + 31) // 32) * 4
        mask = bytearray()
        for r in reversed(rows):
            line = bytearray(stride)
            for px in range(n):
                if r[px * 4 + 3] == 0:
                    line[px // 8] |= 0x80 >> (px % 8)
            mask += line
        head = struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0)
        blobs.append((n, head + pixels + bytes(mask)))
    out = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries, data = b"", b""
    for n, blob in blobs:
        entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(blob), offset + len(data))
        data += blob
    return out + entries + data


ICON_STAMP = "1"  # change this when the mark changes, so saved icons are drawn again
_ICON_NAMES = ("modhub.png", "modhub.ico", "modhub-window.ico", "modhub.icns", "modhub-192.png")


def write_icons():
    """ModHub's icons as files. Drawing them takes a moment, so it happens once and they're kept."""
    d = DATA_DIR / "icons"
    try:
        if (d / "stamp").read_text("utf-8") == ICON_STAMP and all((d / n).is_file() for n in _ICON_NAMES):
            return d
    except OSError:
        pass
    return _draw_icons(d)


def _put(path: Path, data: bytes):
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _draw_icons(d):
    import struct
    d.mkdir(parents=True, exist_ok=True)
    png256 = icon_png(256)
    _put(d / "modhub.png", png256)
    _put(d / "modhub-192.png", icon_png(192))
    # .ico holding PNG images (Windows Vista and later)
    imgs = [(s, icon_png(s)) for s in (16, 32, 48, 256)]
    head = struct.pack("<HHH", 0, 1, len(imgs))
    offset = 6 + 16 * len(imgs)
    entries, blobs = b"", b""
    for s, data in imgs:
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset + len(blobs))
        blobs += data
    _put(d / "modhub.ico", head + entries + blobs)
    _put(d / "modhub-window.ico", classic_ico())
    # .icns for macOS (PNG-based entries)
    parts = b"".join(t + struct.pack(">I", len(data) + 8) + data
                     for t, data in ((b"ic07", icon_png(128)), (b"ic08", png256), (b"ic09", icon_png(512))))
    _put(d / "modhub.icns", b"icns" + struct.pack(">I", len(parts) + 8) + parts)
    _put(d / "stamp", ICON_STAMP.encode())
    return d


def windows_shortcuts(env):
    """ModHub.lnk on the desktop and in the Start menu, from MH_TARGET / MH_ARGS / MH_DIR / MH_ICON in env."""
    ps = ("$ws = New-Object -ComObject WScript.Shell; "
          "foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) { "
          "$s = $ws.CreateShortcut((Join-Path $d 'ModHub.lnk')); $s.TargetPath = $env:MH_TARGET; "
          "$s.Arguments = $env:MH_ARGS; $s.WorkingDirectory = $env:MH_DIR; $s.IconLocation = $env:MH_ICON; "
          "$s.Description = 'Install your Minecraft mods into any version'; $s.Save() }")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env=env, capture_output=True, text=True, creationflags=0x08000000)
    if r.returncode != 0:
        raise UserError(f"Couldn't create the shortcuts: {(r.stderr or r.stdout).strip()[:300]}")


# ---- the Python version turns itself into the ModHub app (ModHub.exe) ----
# The .exe brings its own Python and window engine, so its window opens on any Windows PC.
APP_SWITCH = {"status": None, "message": ""}  # None, downloading, ready (waiting for installs), switching, error


# ---- ModHub 5: a new app, rebuilt from the ground up. This version fetches it, tries it, and hands over ----
# Nothing of 4.9 is deleted, so ModHub 5 can go back to it. If the new app doesn't run here, 4.9 carries on.
FIVE_LOCK = threading.Lock()
FIVE_NOW = {"version": None, "whole": False}  # the one being downloaded
FIVE_TEST = os.environ.get("MODHUB_FIVE_TEST", "") if os.environ.get("MODHUB_FIVE_TEST", "").startswith("http://127.0.0.1:") else ""


def five_asset():
    system, machine = platform.system(), platform.machine().lower()
    if system == "Windows":
        return "ModHub.exe"
    if system == "Darwin":
        try:  # an Intel app on an Apple chip is told it's on Intel, so ask the system itself
            arm = subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True, timeout=10).stdout.strip() == "1"
        except (OSError, subprocess.SubprocessError):
            arm = machine == "arm64"
        return "ModHub-mac.zip" if arm else "ModHub-mac-intel.zip"
    return "ModHub-linux.tar.gz" if system == "Linux" and machine in ("x86_64", "amd64") else None


def five_home():
    if platform.system() == "Windows":
        return Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "Programs" / "ModHub" / "5"
    if platform.system() == "Darwin":
        return DATA_DIR / "app" / "5"
    return Path.home() / ".local" / "share" / "ModHub" / "5"


def five_env():
    """The new app must not pick up this app's own copies of system files."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI", "PYINSTALLER", "PYTHON"))}
    for k in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "DYLD_FRAMEWORK_PATH"):
        env.pop(k, None)
        if os.environ.get(k + "_ORIG"):
            env[k] = os.environ[k + "_ORIG"]
        env.pop(k + "_ORIG", None)
    return env


def five_popen(args, **kw):
    if platform.system() == "Windows" and FROZEN:
        try:
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        except Exception:
            pass
    return subprocess.Popen([str(a) for a in args], env=five_env(), cwd=str(Path.home()), close_fds=True, **{**detached_kwargs(), **kw})


def five_ready():
    """The new app, if it has been fetched and tried."""
    with CFG_LOCK:
        f = dict(CFG.get("five") or {})
    return f if f.get("version") and f.get("path") and Path(f["path"]).is_file() else None


def fetch_five(asked=False):
    """Get the newest ModHub 5, make sure it's the file GitHub published and that it runs here."""
    if PIN_FILE.exists() or BETA_BUILD or not FIVE_LOCK.acquire(timeout=600):
        return None
    try:
        have = five_ready()
        if have and have.get("ok"):
            return have  # it keeps itself up to date from there
        want = five_asset()
        if not want:
            return None
        src = current_update_source()
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", src) and not FIVE_TEST:
            return None
        rel = http_json("GET", FIVE_TEST or f"https://api.github.com/repos/{src}/releases/latest", retries=1)
        ver = str((rel or {}).get("tag_name") or "").lstrip("v")
        if version_tuple(ver) < version_tuple("5.0"):
            return None
        if have and have["version"] == ver:
            return have
        with CFG_LOCK:
            bad = dict(CFG.get("five_failed") or {})
        if not asked and bad.get("version") == ver and 0 <= time.time() - bad.get("at", 0) < 86400:
            return None  # it didn't run here: tried again tomorrow, or when you press Check for updates
        a = next((x for x in rel.get("assets") or [] if x.get("name") == want), None)
        ok_from = FIVE_TEST.rsplit("/", 1)[0] + "/" if FIVE_TEST else f"https://github.com/{src}/releases/download/"
        if not a or not str(a.get("browser_download_url")).startswith(ok_from) or not re.fullmatch(r"sha256:[0-9a-f]{64}", str(a.get("digest"))):
            return None
        FIVE_NOW["version"] = ver
        with CFG_LOCK:
            CFG["update_last_check"] = {"at": now_iso(), "status": "downloading", "version": ver}
        blob = _download(a["browser_download_url"], 200_000_000, "update")
        FIVE_NOW["whole"] = True
        if "sha256:" + hashlib.sha256(blob).hexdigest() != a["digest"]:
            raise UserError("the download doesn't match what GitHub published")
        home = five_home()
        new = home.with_name("5.new")
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        name = "ModHub.exe" if want.endswith(".exe") else "ModHub"
        if want.endswith(".zip"):
            _safe_extract_zip(blob, new, strip_top=False)
            name = "ModHub.app/Contents/MacOS/ModHub"
        elif want.endswith(".gz"):
            import io
            import tarfile
            with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
                (new / name).write_bytes(t.extractfile("ModHub").read())
        else:
            (new / name).write_bytes(blob)
        if os.name != "nt":
            (new / name).chmod(0o755)
        t = subprocess.run([str(new / name), "--self-test"], env=five_env(), cwd=str(Path.home()), capture_output=True, timeout=90,
                           **({"creationflags": 0x08000000} if os.name == "nt" else {}))
        if t.returncode != 0 or f"ModHub {ver}".encode() not in t.stdout:
            raise UserError("ModHub 5 doesn't run on this computer yet, so you're staying on 4.9")
        old = home.with_name("5.old")
        shutil.rmtree(old, ignore_errors=True)
        if home.exists():
            os.replace(home, old)
        for i in range(20):  # antivirus may still be looking at it
            try:
                os.replace(new, home)
                break
            except OSError:
                if i == 19:
                    raise
                time.sleep(0.5)
        shutil.rmtree(old, ignore_errors=True)
        notes = [m.group(1).strip()[:400] for m in re.finditer(r"^\s*[-*]\s+(.+)$", str(rel.get("body") or "").split("## Safety scan")[0], re.M)][:20]
        with CFG_LOCK:
            CFG.pop("five_failed", None)
            CFG["five"] = {"version": ver, "path": str(home / name), "notes": notes}
            CFG["update_last_check"] = {"at": now_iso(), "status": "downloaded", "version": ver}
            save_config(CFG)
        print(f"ModHub {ver} is ready")
    except Exception as e:
        traceback.print_exc()
        shutil.rmtree(five_home().with_name("5.new"), ignore_errors=True)
        msg = str(e) if isinstance(e, UserError) else "couldn't download it. ModHub tries again later"
        with CFG_LOCK:
            CFG["update_last_check"] = {"at": now_iso(), "status": "error", "message": msg}
            if FIVE_NOW["whole"]:  # it arrived whole, and still didn't work
                CFG["five_failed"] = {"version": FIVE_NOW["version"], "at": time.time()}
            save_config(CFG)
        return None
    finally:
        FIVE_NOW.update(version=None, whole=False)
        FIVE_LOCK.release()
        UPDATE_CACHE.update(at=0)
    return five_ready()


def five_into_applications(f):
    """Mac: the new app takes the old one's place in Applications. The old one is kept, to go back to."""
    exe = Path(f["path"])
    if platform.system() != "Darwin" or five_home() not in exe.parents:
        return f
    apps = [Path("/Applications"), Path.home() / "Applications"]
    here = _app_copy_here() if FROZEN else None
    target = here if here and here.parent in apps else next((d / "ModHub.app" for d in apps if (d / "ModHub.app").exists()), apps[1] / "ModHub.app")
    keep = DATA_DIR / "app" / "ModHub 4.9.app"
    moved = False
    try:
        if target.exists() and target != here:
            try:
                import plistlib
                has = str(plistlib.loads((target / "Contents" / "Info.plist").read_bytes()).get("CFBundleShortVersionString") or "")
            except (OSError, ValueError):
                has = ""
            if version_tuple(has) >= version_tuple("5.0"):  # you've put ModHub 5 there yourself: that's the one to use
                f["path"] = str(target / "Contents" / "MacOS" / "ModHub")
                return f
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(keep, ignore_errors=True)
            os.rename(target, keep)  # the whole app at once, or not at all
            moved = True
        try:
            os.rename(exe.parents[2], target)
        except OSError:
            if moved:
                os.rename(keep, target)
            raise
        if moved:
            f["old"] = [str(keep / "Contents" / "MacOS" / "ModHub")]
        f["path"] = str(target / "Contents" / "MacOS" / "ModHub")
    except OSError:
        traceback.print_exc()  # Applications can't be changed: it runs from its own folder instead
    return f


def start_five(args=()):
    """Hand over to ModHub 5. It waits for this copy to close, and takes your library as it is."""
    f = five_ready()
    if not f:
        raise UserError("ModHub 5 isn't ready yet. Try again in a few minutes.")
    me = [str(sys.executable)] if FROZEN else [str(sys.executable), str(Path(__file__).resolve())]
    first = not f.get("ok")
    f["old"] = me
    f["tries"] = f.get("tries", 0) + 1  # ModHub 5 sets this back once its window is up
    if first:
        f = five_into_applications(f)
    with CFG_LOCK:
        CFG["five"] = f
        CFG.pop("stay_on_4", None)
        if first:
            CFG["just_updated"] = {"from": APP_VERSION, "to": f["version"]}
        save_config(CFG)
    five_popen([f["path"], *[a for a in args if a != "--after-restart" and not a.isdigit()], "--after-restart"])
    print(f"Handing over to ModHub {f['version']}")
    return f["version"]


def open_five_instead():
    """Once ModHub 5 is here, opening any older copy opens it."""
    if "--window" in sys.argv or "--port" in sys.argv or "--no-auto-update" in sys.argv or PIN_FILE.exists():
        return False
    f = five_ready()
    with CFG_LOCK:
        stay, auto = CFG.get("stay_on_4"), CFG.get("update_auto", True)
    # two starts in a row where its window never came up: 4.9 opens instead, and offers it again from the update button
    if not f or stay or f.get("tries", 0) >= 2 or not (f.get("ok") or auto):
        return False
    if "--after-restart" not in sys.argv and (running_instance() or not lock_is_free()):
        return False  # a ModHub is open or starting: that one is shown, whatever version it is
    try:
        start_five(sys.argv[1:])
        return True
    except Exception:
        traceback.print_exc()
        return False


# ---- quick start (Windows app): keep ModHub.exe unpacked, so it doesn't unpack itself at every launch ----
# ModHub.exe is a single file. Each time it opens, Windows has to unpack about 40 MB into a temp folder
# (and antivirus checks every file) before ModHub can even start: that was most of the wait.
# ModHub fetches the same app, already unpacked, once, and points its shortcuts at that copy.
QUICK_STAMP = "1"  # change when the unpacked app needs replacing (a newer Python or window engine)
QUICK = {"status": None}


def is_onefile():
    """Is this the single-file ModHub.exe, which unpacks itself into a temp folder each time?"""
    meipass = getattr(sys, "_MEIPASS", None)
    if not FROZEN or not meipass:
        return False
    try:
        return Path(meipass).resolve() != (Path(sys.executable).resolve().parent / "_internal").resolve()
    except OSError:
        return True


def quick_dir():
    return Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "Programs" / "ModHub" / "quick"


def quick_exe():
    """The unpacked ModHub.exe, if it's set up and complete."""
    d = quick_dir()
    try:
        if (d / "stamp").read_text("utf-8") == QUICK_STAMP and (d / "ModHub.exe").is_file() and (d / "_internal").is_dir():
            return d / "ModHub.exe"
    except OSError:
        pass
    return None


def quick_app_url():
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)", current_update_source())
    return f"https://github.com/{m.group(1)}/{m.group(2)}/releases/latest/download/ModHub-windows-app.zip" if m else None


def point_shortcuts_at(exe: Path):
    """Point ModHub's own shortcuts (desktop, Start menu, taskbar pin) at exe. Only ones that already exist."""
    ps = ("$ws = New-Object -ComObject WScript.Shell; "
          "$dirs = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'), "
          "(Join-Path $env:APPDATA 'Microsoft\\Internet Explorer\\Quick Launch\\User Pinned\\TaskBar')); "
          "foreach ($d in $dirs) { $p = Join-Path $d 'ModHub.lnk'; if (Test-Path $p) { "
          "$s = $ws.CreateShortcut($p); if ($s.TargetPath -like '*ModHub*.exe' -or $s.TargetPath -like '*python*') { "
          "$s.TargetPath = $env:MH_TARGET; $s.Arguments = ''; $s.WorkingDirectory = $env:MH_DIR; $s.IconLocation = $env:MH_TARGET; $s.Save() } } }")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env={**os.environ, "MH_TARGET": str(exe), "MH_DIR": str(exe.parent)},
                       capture_output=True, text=True, creationflags=0x08000000)
    if r.returncode != 0:
        print("Couldn't update the shortcuts:", (r.stderr or r.stdout).strip()[:300])
        return False
    return True


def quick_start_setup():
    """In the background, once the window is up: fetch the unpacked app and point the shortcuts at it."""
    if "quickstart" not in FEATURES or platform.system() != "Windows" or not FROZEN or not quick_exe():
        return
    UI_SEEN.wait(60)
    time.sleep(20)  # let the window settle first; this is never in a hurry
    exe = quick_exe()
    with CFG_LOCK:
        done = CFG.get("quick_shortcuts") == str(exe) if exe else False
    if exe and done:
        return
    if not exe:
        if not is_onefile():
            return  # already running unpacked (some other way): nothing to do
        url = quick_app_url()
        if not url:
            return
        while any(not j.done for j in list(JOBS.values())):  # never slow an install down
            time.sleep(10)
        QUICK["status"] = "downloading"
        d = quick_dir()
        new = d.with_name("quick.new")
        try:
            blob = _download(url, 250_000_000, "app")
            shutil.rmtree(new, ignore_errors=True)
            _safe_extract_zip(blob, new, strip_top=False)
            if not (new / "ModHub.exe").is_file() or not (new / "_internal").is_dir():
                raise UserError("the download wasn't a complete ModHub app")
            (new / "stamp").write_text(QUICK_STAMP, "utf-8")
            if d.exists():
                old = d.with_name("quick.old")
                shutil.rmtree(old, ignore_errors=True)
                os.replace(d, old)
                shutil.rmtree(old, ignore_errors=True)
            os.replace(new, d)
            print("Quick start is set up: ModHub won't need unpacking at launch any more.")
        except Exception as e:
            shutil.rmtree(new, ignore_errors=True)
            QUICK["status"] = "error"
            print(f"Quick start isn't set up yet ({e}). ModHub tries again next time.")
            return
        exe = quick_exe()
        if not exe:
            return
    if point_shortcuts_at(exe):
        with CFG_LOCK:
            CFG["quick_shortcuts"] = str(exe)
            sw = CFG.get("app_switch") or {}
            if sw.get("ok"):  # modhub.py hands over to the app: hand over to the quick copy
                CFG["app_switch"] = {**sw, "path": str(exe)}
            save_config(CFG)
    QUICK["status"] = "ready"


def hand_over_to_quick():
    """Started as the single-file ModHub.exe but the unpacked copy is ready: open that instead.
    (This launch already paid for unpacking; it's the shortcuts that make the next ones quick.)"""
    if "quickstart" not in FEATURES or platform.system() != "Windows" or not is_onefile() or "--window" in sys.argv:
        return False
    exe = quick_exe()
    if not exe or "--port" in sys.argv or "--after-restart" in sys.argv:
        return False
    try:
        subprocess.Popen([str(exe), *sys.argv[1:]], close_fds=True, **detached_kwargs())
        return True
    except OSError:
        return False


def app_exe_url():
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)", current_update_source())
    return f"https://github.com/{m.group(1)}/{m.group(2)}/releases/latest/download/ModHub.exe" if m else None


def app_switch_cfg():
    with CFG_LOCK:
        return dict(CFG.get("app_switch") or {})


def can_switch_to_app():
    return (platform.system() == "Windows" and not FROZEN and bool(app_exe_url())
            and "--no-app" not in sys.argv and "--no-browser" not in sys.argv)


def app_switch_state():
    info = app_switch_cfg()
    return {"available": False, "status": APP_SWITCH["status"], "message": APP_SWITCH["message"],
            "gave_up": info.get("attempts", 0) >= 3 and not info.get("ok")}


def switch_to_app(manual=False):
    """Download ModHub.exe, point the shortcuts at it, then reopen ModHub as the app."""
    info = app_switch_cfg()
    if APP_SWITCH["status"] in ("downloading", "ready", "switching") or (info.get("attempts", 0) >= 3 and not manual):
        return
    APP_SWITCH.update(status="downloading", message="")
    with CFG_LOCK:
        CFG["app_switch"] = {**info, "attempts": 0 if manual else info.get("attempts", 0) + 1}
        save_config(CFG)
    try:
        folder = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "Programs" / "ModHub"
        folder.mkdir(parents=True, exist_ok=True)
        exe, tmp = folder / "ModHub.exe", folder / "ModHub.exe.download"
        req = urllib.request.Request(app_exe_url(), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as out:
            shutil.copyfileobj(r, out, 1 << 16)
        with open(tmp, "rb") as f:
            head = f.read(2)
        if head != b"MZ" or tmp.stat().st_size < 3_000_000:
            tmp.unlink()
            raise UserError("the download wasn't a working ModHub.exe")
        os.replace(tmp, exe)
        try:
            windows_shortcuts({**os.environ, "MH_TARGET": str(exe), "MH_ARGS": "", "MH_DIR": str(folder), "MH_ICON": str(exe)})
        except Exception:
            traceback.print_exc()  # the app still works; the old shortcut just keeps opening it via modhub.py
        with CFG_LOCK:
            CFG["app_switch"] = {**CFG.get("app_switch", {}), "path": str(exe)}
            save_config(CFG)
    except (urllib.error.URLError, TimeoutError, OSError, UserError) as e:
        traceback.print_exc()
        msg = str(e) if isinstance(e, UserError) else "couldn't download it. Check your internet"
        APP_SWITCH.update(status="error", message=msg)
        return
    APP_SWITCH.update(status="ready")
    while any(not j.done for j in list(JOBS.values())):  # never interrupt an install
        time.sleep(2)
    APP_SWITCH.update(status="switching")
    time.sleep(3)  # the page shows "Switching to the ModHub app"
    print("Reopening as the ModHub app")
    subprocess.Popen([str(exe), "--after-restart", str(os.getpid())], close_fds=True, **detached_kwargs())
    threading.Timer(0.4, shutdown).start()


def open_app_instead():
    """Once the app is set up, starting modhub.py just opens the app."""
    if not can_switch_to_app() or "--after-restart" in sys.argv:
        return False
    info = app_switch_cfg()
    exe = Path(info.get("path") or "")
    if not info.get("ok") or not exe.is_file() or five_home() in exe.parents:
        return False
    try:
        passed = [a for a in sys.argv[1:] if a.lower().startswith("modhub:") or a.lower().endswith(".modhub")]
        subprocess.Popen([str(exe), *passed], close_fds=True, **detached_kwargs())
        return True
    except OSError:
        return False


def create_shortcuts():
    """Add ModHub to the desktop / Start menu / Applications so it opens like any app."""
    script = Path(__file__).resolve()
    icons = write_icons()
    system = platform.system()
    if system == "Windows":
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe")
        if FROZEN:  # ModHub.exe: the shortcut opens the .exe itself
            env = {**os.environ, "MH_TARGET": str(exe), "MH_ARGS": "", "MH_DIR": str(exe.parent), "MH_ICON": str(exe)}
        else:
            env = {**os.environ, "MH_TARGET": str(pyw if pyw.exists() else exe), "MH_ARGS": f'"{script}"',
                   "MH_DIR": str(script.parent), "MH_ICON": str(icons / "modhub.ico")}
        windows_shortcuts(env)
        return ["your desktop", "the Start menu"]
    if system == "Darwin" and FROZEN:
        # ModHub.app itself: copy it into Applications so it opens from Launchpad and Spotlight
        bundle = Path(sys.executable).resolve().parents[2]
        if bundle.suffix != ".app":
            raise UserError("Drag ModHub into your Applications folder to open it from Launchpad.")
        if bundle.parent in (Path("/Applications"), Path.home() / "Applications"):
            return ["Applications (it's already there)"]
        dest = Path.home() / "Applications" / "ModHub.app"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(bundle, dest, symlinks=True)
        return ["Applications (open it from Launchpad or Spotlight)"]
    if system == "Darwin":
        import shlex
        app = Path.home() / "Applications" / "ModHub.app"
        (app / "Contents" / "MacOS").mkdir(parents=True, exist_ok=True)
        (app / "Contents" / "Resources").mkdir(parents=True, exist_ok=True)
        shutil.copy2(icons / "modhub.icns", app / "Contents" / "Resources" / "ModHub.icns")
        launcher = app / "Contents" / "MacOS" / "ModHub"
        launcher.write_text(f"#!/bin/bash\nexec {shlex.quote(sys.executable)} {shlex.quote(str(script))} \"$@\"\n", "utf-8")
        launcher.chmod(0o755)
        (app / "Contents" / "Info.plist").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>ModHub</string>
<key>CFBundleDisplayName</key><string>ModHub</string>
<key>CFBundleIdentifier</key><string>local.modhub.launcher</string>
<key>CFBundleExecutable</key><string>ModHub</string>
<key>CFBundleIconFile</key><string>ModHub</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>{APP_VERSION}</string>
<key>LSUIElement</key><true/>
</dict></plist>
""", "utf-8")
        os.utime(app, None)
        return ["Applications (open it from Launchpad or Spotlight)"]
    # Linux
    apps = Path.home() / ".local" / "share" / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    if FROZEN:  # the ModHub app for Linux: keep a copy where it won't be tidied away, and point the shortcuts at it
        home_bin = Path.home() / ".local" / "share" / "ModHub" / "ModHub"
        here = Path(sys.executable).resolve()
        if here != home_bin:
            home_bin.parent.mkdir(parents=True, exist_ok=True)
            tmp = home_bin.with_suffix(".new")
            shutil.copy2(here, tmp)
            tmp.chmod(0o755)
            os.replace(tmp, home_bin)
        run = f"\"{home_bin}\""
    else:
        run = f"\"{sys.executable}\" \"{script}\""
    entry = (f"[Desktop Entry]\nType=Application\nName=ModHub\nComment=Install your Minecraft mods into any version\n"
             f"Exec={run}\nIcon={icons / 'modhub.png'}\nTerminal=false\n"
             "Categories=Game;\n")
    made = []
    (apps / "modhub.desktop").write_text(entry, "utf-8")
    (apps / "modhub.desktop").chmod(0o755)
    made.append("your app menu")
    desktop = Path.home() / "Desktop"
    if desktop.is_dir():
        (desktop / "modhub.desktop").write_text(entry, "utf-8")
        (desktop / "modhub.desktop").chmod(0o755)
        made.append("your desktop")
    return made


# ---- ModHub's own window (pywebview) ----
_HAS_WEBVIEW = []


def has_webview():
    """Is pywebview there? Only looks; loading it is the window's job, so the main process stays quick."""
    if not _HAS_WEBVIEW:
        try:
            import importlib.util
            found = importlib.util.find_spec("webview") is not None
        except Exception:
            found = False
        if not found:  # some packagers hide modules from a plain look: load it to be sure
            try:
                import webview  # noqa: F401
                found = True
            except Exception:
                found = False
        _HAS_WEBVIEW.append(found)
    return _HAS_WEBVIEW[0]


def console_python():
    """python.exe rather than pythonw.exe, so pip's output can be read."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and exe.with_name("python.exe").exists():
        return str(exe.with_name("python.exe"))
    return str(exe)


def install_webview_job(job):
    if FROZEN:
        raise UserError("The ModHub app already includes everything it can. Download it again if it doesn't open.")
    py = console_python()
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    cmd = [py, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "pywebview"]
    if not in_venv:
        cmd.insert(4, "--user")
    job.log("Installing pywebview (ModHub's own window)...")
    job.progress = 0.1
    flags = 0x08000000 if platform.system() == "Windows" else 0
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                creationflags=flags, errors="replace")
    except OSError as e:
        raise UserError(f"Couldn't run pip: {e}")
    tail = []
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            tail = (tail + [line])[-12:]
            if line.startswith(("Collecting", "Downloading", "Installing", "Successfully")):
                job.log(line[:160])
                job.progress = min(job.progress + 0.08, 0.85)
    code = proc.wait()
    if code != 0:
        text = "\n".join(tail)
        if "No module named pip" in text:
            raise UserError("Your Python doesn't have pip. Reinstall Python from python.org with pip ticked, then try again.")
        low = text.lower()
        pyver = f"{sys.version_info.major}.{sys.version_info.minor}"
        if any(k in low for k in ("retrying", "newconnectionerror", "failed to establish", "temporary failure",
                                  "connection", "timed out", "proxy")):
            raise UserError("Couldn't download the add-on. Check your internet connection and try again.")
        if "no matching distribution" in low or "requires-python" in low or "failed building wheel" in low \
                or "pythonnet" in low:
            raise UserError(f"The add-on doesn't support your Python version ({pyver}) yet. ModHub keeps using an "
                            "Edge or Chrome window for now. Installing Python 3.12 from python.org would also fix it.")
        raise UserError("Setup didn't finish, so ModHub keeps using an Edge or Chrome window.\n\nDetails:\n" + text[-600:])
    check = subprocess.run([py, "-c", "import webview"], capture_output=True, text=True, creationflags=flags)
    if check.returncode != 0:
        raise UserError("pywebview installed, but it won't load on this computer, so ModHub will keep using "
                        "an Edge/Chrome window. Details: " + (check.stderr or "")[-400:])
    _HAS_WEBVIEW.clear()
    try:
        import importlib
        importlib.invalidate_caches()
    except Exception:
        pass
    job.log("Done. Restart ModHub to switch to its own window.")
    return {"ok": True}


def runner_python():
    """pythonw on Windows (no console window), otherwise the current interpreter. In ModHub.exe, the .exe itself."""
    if FROZEN:
        return sys.executable
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    return str(pyw if platform.system() == "Windows" and pyw.exists() else exe)


def detached_kwargs():
    if platform.system() == "Windows":
        return {"creationflags": 0x00000008 | 0x00000200}  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    return {"start_new_session": True}


def restart_app():
    """Start a fresh ModHub (it waits for this one to close), then quit this one."""
    args = [runner_python(), *fast_args("--after-restart", str(os.getpid()), "--child")]
    subprocess.Popen(args, close_fds=True, **detached_kwargs())
    threading.Timer(0.4, shutdown).start()


def wait_for_previous():
    if "--after-restart" not in sys.argv:
        return
    end = time.time() + 15
    while RUNNING_FILE.exists() and time.time() < end:
        time.sleep(0.2)
    time.sleep(0.3)


def log_tail(n=40):
    try:
        lines = (DATA_DIR / "modhub.log").read_text("utf-8", "replace").splitlines()
        return "\n".join(lines[-n:])
    except OSError:
        return ""


# ---- the own window runs as a separate helper process, so if it can't start ModHub falls back ----
WINDOW = {"child": None, "shown": threading.Event(), "error": None}
NATIVE_TIMEOUT = float(os.environ.get("MODHUB_NATIVE_TIMEOUT", "25"))


def native_broken_now(cfg=None):
    """A failed window only counts for the same version of ModHub, run the same way: every update tries again."""
    with CFG_LOCK:
        nb = (cfg if cfg is not None else CFG).get("native_broken")
    if not isinstance(nb, dict) or nb.get("version") != APP_VERSION or bool(nb.get("frozen")) != FROZEN:
        return None
    return nb


def native_allowed():
    return has_webview() and not native_broken_now()


def mark_native_broken(reason):
    print(f"ModHub's own window didn't open: {reason}")
    WINDOW["error"] = reason
    with CFG_LOCK:
        CFG["native_broken"] = {"reason": reason, "when": now_iso(), "version": APP_VERSION, "frozen": FROZEN}
        save_config(CFG)


def start_window_helper(url):
    """Launch the window helper and watch it. Returns True if the window appeared."""
    WINDOW["shown"].clear()
    args = [runner_python(), *fast_args("--window", url, "--child")]
    try:
        child = subprocess.Popen(args, close_fds=True, stdin=subprocess.DEVNULL, env=child_env())
    except OSError as e:
        mark_native_broken(f"couldn't start it ({e})")
        return False
    WINDOW["child"] = child
    end = time.time() + NATIVE_TIMEOUT
    while time.time() < end:
        if WINDOW["shown"].wait(0.3):
            return True
        code = child.poll()
        if code is not None:
            print(f"Window helper exited with code {code}")
            mark_native_broken("it closed as soon as it started")
            return False
    mark_native_broken(f"it didn't appear within {NATIVE_TIMEOUT} seconds")
    try:
        child.kill()
    except Exception:
        pass
    return False


def watch_window_helper():
    child = WINDOW["child"]
    child.wait()
    print("Window closed, stopping ModHub.")
    shutdown()


def open_edge_fallback(url):
    proc = open_window(url)
    threading.Thread(target=brand_app_window, daemon=True).start()
    if proc:
        APP["proc"] = proc
        threading.Thread(target=watch_window, args=(proc,), daemon=True).start()
    return proc



def window_here_ok():
    """Open the window inside this process (Windows only). Skipped if it ever crashed before showing,
    for this version: then the separate window process is used, which ModHub can recover from."""
    if "windowhere" not in FEATURES or platform.system() != "Windows" or any(a in sys.argv for a in ("--no-browser", "--tab", "--edge")):
        return False
    if os.environ.get("MODHUB_WINDOW_HELPER") == "1" or not native_allowed():
        return False
    with CFG_LOCK:
        return CFG.get("window_here_trying") != APP_VERSION


def run_window_here(url):
    """Show ModHub's window on this (main) thread until it's closed. False if it couldn't open."""
    with CFG_LOCK:
        CFG["window_here_trying"] = APP_VERSION  # cleared once the window shows; a crash before that leaves it set
        save_config(CFG)
    try:
        import webview
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass
        APP["webview"] = True
        WINDOW["here"] = True
        # Hidden until the page has drawn, so it never flashes up empty.
        win = webview.create_window("ModHub", url, width=1280, height=880, min_size=(900, 620),
                                    background_color="#131316", text_select=True, hidden=True)
        WINDOW["win"] = win
        shown = threading.Lock()

        def show(*_):
            if not shown.acquire(blocking=False):
                return
            try:
                win.show()
                import ctypes
                for hwnd in _find_app_windows(own_process=True):  # opened by your click, so it may come to the front
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
            except Exception:
                traceback.print_exc()
            log_startup("window shown")
            WINDOW["shown"].set()
            with CFG_LOCK:
                CFG.pop("window_here_trying", None)
                save_config(CFG)
            threading.Thread(target=brand_app_window, kwargs={"seconds": 6, "own_process": True}, daemon=True).start()
        try:
            win.events.loaded += show
        except Exception:
            pass
        threading.Timer(4, show).start()  # show it anyway if the page is slow
        d = DATA_DIR / "icons"
        icon = d / "modhub-window.ico"
        try:
            ready = (d / "stamp").read_text("utf-8") == ICON_STAMP and icon.is_file()
        except OSError:
            ready = False
        opts = {"private_mode": False, "storage_path": str(DATA_DIR / "webview")}
        if ready:
            opts["icon"] = str(icon)
        try:
            webview.start(**opts)
        except TypeError:  # older pywebview
            webview.start()
        if not WINDOW["shown"].is_set():
            raise RuntimeError("it closed before it appeared")
        return True
    except Exception as e:
        traceback.print_exc()
        APP["webview"] = None
        WINDOW["here"] = False
        mark_native_broken(f"it couldn't open ({e})")
        with CFG_LOCK:
            CFG.pop("window_here_trying", None)
            save_config(CFG)
        return False


def focus_native_window():
    if WINDOW.get("here") and WINDOW["shown"].is_set():
        try:
            import ctypes
            for hwnd in _find_app_windows(own_process=True):
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        return True
    child = WINDOW.get("child")
    if not child or child.poll() is not None or not WINDOW["shown"].is_set():
        return False
    if platform.system() == "Windows":
        try:
            import ctypes
            for hwnd in _find_app_windows(own_process=child.pid):
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
    return True


def run_window_helper(url):
    """Runs in the helper process: show ModHub in its own window until it's closed."""
    import webview
    token = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("t", [""])[0]
    base = url.split("/?")[0]
    if platform.system() == "Windows":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass
    if platform.system() == "Darwin" and FROZEN:
        # ModHub.app runs in the background; only its window gets a Dock icon and menu bar.
        try:
            from AppKit import NSApplication
            NSApplication.sharedApplication().setActivationPolicy_(0)
        except Exception:
            traceback.print_exc()

    def on_shown(*_):
        try:
            req = urllib.request.Request(f"{base}/api/window/shown", data=b"{}", method="POST",
                                         headers={"X-Token": token, "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            traceback.print_exc()
        threading.Thread(target=brand_app_window, kwargs={"seconds": 6, "own_process": True}, daemon=True).start()

    win = webview.create_window("ModHub", url, width=1280, height=880, min_size=(900, 620),
                                background_color="#131316", text_select=True)
    try:
        win.events.shown += on_shown
    except Exception:
        threading.Timer(3, on_shown).start()
    # Use the saved icon if it's there. Drawing it here would hold the window back; ModHub draws it in the background.
    d = DATA_DIR / "icons"
    icon = d / ("modhub-window.ico" if platform.system() == "Windows" else "modhub.png")
    try:
        ready = (d / "stamp").read_text("utf-8") == ICON_STAMP and icon.is_file()
    except OSError:
        ready = False
    try:
        if ready:
            webview.start(private_mode=False, storage_path=str(DATA_DIR / "webview"), icon=str(icon))
        else:
            webview.start(private_mode=False, storage_path=str(DATA_DIR / "webview"))
    except TypeError:  # older pywebview
        webview.start()


def main():
    setup_logging()
    if "--window" in sys.argv:
        try:
            import faulthandler  # a crash inside the window engine still leaves a note in the log
            faulthandler.enable(file=sys.stderr)
        except Exception:
            pass
        print(f"Window helper starting (Python {sys.version.split()[0]}, {'app' if FROZEN else 'script'})")
        try:
            run_window_helper(sys.argv[sys.argv.index("--window") + 1])
        except Exception:
            traceback.print_exc()
            sys.exit(3)
        return
    relaunch_without_console()
    wait_for_previous()
    if open_five_instead():
        return  # ModHub 5 is starting
    if open_app_instead():
        return  # ModHub.exe is set up on this PC, so open that
    if apply_staged_update_on_start():
        return  # the updated ModHub is starting
    if hand_over_to_quick():
        return  # the unpacked ModHub.exe is starting

    other_starting = wait_for_start_lock()
    incoming = incoming_from_args(sys.argv[1:])
    existing = running_instance()
    if existing and "--port" not in sys.argv:
        print("ModHub is already running. Bringing its window to the front.")
        info = json.loads(RUNNING_FILE.read_text("utf-8"))
        if incoming:
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/share/incoming", data=json.dumps({"code": incoming}).encode(),
                                             method="POST", headers={"X-Token": info["token"], "Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=3).read()
            except Exception:
                pass
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/focus", data=b"{}", method="POST",
                                         headers={"X-Token": info["token"], "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3) as r:
                if json.loads(r.read()).get("focused"):
                    return
        except Exception:
            pass
        try:
            fresh = time.time() - RUNNING_FILE.stat().st_mtime < 60
        except OSError:
            fresh = False
        if other_starting and fresh:
            return  # it only just started and is opening its own window, so don't open a second one
        open_window(existing)
        brand_app_window(seconds=8)
        return

    INCOMING["code"] = incoming
    # Listen and open the window first; everything else can start while it appears.
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else PREFERRED_PORT
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    APP["server"] = srv
    port = srv.server_address[1]
    url = f"http://127.0.0.1:{port}/?t={TOKEN}"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RUNNING_FILE.write_text(json.dumps({"port": port, "token": TOKEN, "pid": os.getpid()}), "utf-8")
    private(RUNNING_FILE)
    print(f"ModHub {APP_VERSION} is running at {url}")
    log_startup("listening")

    here = window_here_ok()  # Windows: the window runs in this process, so there's no second start-up to wait for

    def open_ui():
        if "--no-browser" in sys.argv or here:
            return
        wants_native = "--tab" not in sys.argv and "--edge" not in sys.argv and native_allowed()
        if wants_native and start_window_helper(url):
            APP["webview"] = True
            threading.Thread(target=watch_window_helper, daemon=True).start()
            return
        if not open_edge_fallback(url):
            print("No Edge/Chrome found, so ModHub opened in your browser instead. Use Stop ModHub in the app to quit.")

    threading.Thread(target=open_ui, daemon=True).start()
    threading.Thread(target=lambda: (UI_SEEN.wait(8), time.sleep(1), write_icons()), daemon=True).start()  # first time only
    prefetch_versions()
    remember_app_copy()
    threading.Thread(target=register_links, daemon=True).start()
    threading.Thread(target=quick_start_setup, daemon=True).start()
    threading.Thread(target=version_watch, daemon=True).start()
    threading.Thread(target=update_watch, daemon=True).start()
    threading.Thread(target=watch_loop, daemon=True).start()
    threading.Thread(target=crash_watch, daemon=True).start()
    threading.Thread(target=precheck_watch, daemon=True).start()
    threading.Thread(target=mod_updates_watch, daemon=True).start()
    threading.Thread(target=notice_watch, daemon=True).start()
    threading.Thread(target=live_watch, daemon=True).start()
    threading.Thread(target=keysync_watch, daemon=True).start()
    if "tm" in FEATURES:
        threading.Thread(target=tm_watch, daemon=True).start()
    if "popular" in FEATURES:
        threading.Thread(target=pop_watch, daemon=True).start()
    if FROZEN and platform.system() == "Windows":  # the app started fine: modhub.py can hand over to it from now on
        with CFG_LOCK:
            sw = CFG.get("app_switch") or {}
            if not sw.get("ok") or os.path.normcase(sw.get("path", "")) != os.path.normcase(sys.executable):
                CFG["app_switch"] = {"path": sys.executable, "ok": True}
                save_config(CFG)
    if here:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        if run_window_here(url):
            print("Window closed, stopping ModHub.")
            shutdown()
        if not open_edge_fallback(url):
            print("No Edge/Chrome found, so ModHub opened in your browser instead. Use Stop ModHub in the app to quit.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
        return
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            RUNNING_FILE.unlink()
        except OSError:
            pass


PAGE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ModHub</title>
<link rel="icon" href="/icon.png">
<script>(function(){var d=document.documentElement,m=d.dataset.pref||"dark";if(m==="system")m=matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";d.dataset.mode=m;})()</script>
<style>
:root{
  --deep:#0b0b0d; --stone:#131316; --stone-2:#1c1c21; --stone-3:#27272d; --stone-4:#2c2c33; --edge:#37373f; --edge-2:#4b4b55;
  --line:#24242a; --slot:#25252b; --slot-ghost:#1d1d22; --well:#19191e; --tile:#e8e6e3;
  --text:#f3f1ef; --muted:#a9a6ad; --faint:#7a7780;
  --acc:215 38 61; --acc2:236 58 80; --acc3:168 26 45;
  --accent:rgb(var(--acc)); --accent-2:rgb(var(--acc2)); --accent-3:rgb(var(--acc3)); --accent-ink:#ffffff;
  --accent-tint:color-mix(in srgb,var(--accent) 16%,var(--stone)); --accent-edge:color-mix(in srgb,var(--accent) 38%,var(--stone));
  --link:color-mix(in srgb,var(--accent-2) 65%,#fff);
  --amber:#f0a43a; --attn:#7cb8ff; --ready:#45b97c; --missing:#ff5a5f;
  --mr:#1bd96a; --cf:#f16436;
  --hi:255 255 255; --shk:1; --knob:#cfccd2; --deep-rgb:11 11 13; --glass:19 19 22; --toast:243 241 239; --toast-ink:#0b0b0d;
  color-scheme:dark;
  --display: "Segoe UI Variable Display", ui-rounded, "SF Pro Rounded", "Nunito", system-ui, sans-serif;
  --body: "Segoe UI Variable Text", "Segoe UI Variable", system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
}
:root[data-mode="light"]{
  --deep:#ecebef; --stone:#f7f7f9; --stone-2:#ffffff; --stone-3:#e9e8ed; --stone-4:#e0dfe5; --edge:#d3d2d9; --edge-2:#b9b8c1;
  --line:#e4e3e8; --slot:#dcdbe1; --slot-ghost:#e7e6eb; --well:#e4e3e8; --tile:#1c1b20;
  --text:#17161a; --muted:#57545d; --faint:#7c7984;
  --link:color-mix(in srgb,var(--accent) 80%,#000);
  --amber:#a8650a; --attn:#2563c9; --ready:#1d7f4d; --missing:#d0343a;
  --hi:0 0 0; --shk:.32; --knob:#ffffff; --deep-rgb:236 235 239; --glass:252 252 253; --toast:23 22 26; --toast-ink:#ffffff;
  color-scheme:light;
}
:root[data-accent="emerald"]{--acc:14 158 90; --acc2:22 190 108; --acc3:10 110 64}
:root[data-accent="ocean"]{--acc:37 99 235; --acc2:66 133 247; --acc3:26 70 170}
:root[data-accent="violet"]{--acc:124 58 237; --acc2:147 97 250; --acc3:90 38 180}
:root[data-accent="amber"]{--acc:202 112 8; --acc2:232 142 22; --acc3:150 82 6}
:root[data-accent="rose"]{--acc:214 41 118; --acc2:236 72 153; --acc3:160 28 88}
:root[data-accent="sunset"]{--acc:244 98 32; --acc2:251 146 60; --acc3:219 39 119}
:root[data-accent="aurora"]{--acc:20 184 166; --acc2:94 234 212; --acc3:124 58 237}
:root[data-accent="nether"]{--acc:226 66 22; --acc2:255 122 48; --acc3:140 16 24}
:root[data-accent="ender"]{--acc:168 85 247; --acc2:196 140 255; --acc3:64 30 140}
:root[data-accent="cherry"]{--acc:226 84 146; --acc2:244 140 184; --acc3:176 42 104}
:root[data-accent="mint"]{--acc:14 166 116; --acc2:52 211 153; --acc3:6 116 84}
:root[data-accent="lime"]{--acc:74 196 64; --acc2:126 230 104; --acc3:34 128 36}
:root[data-accent="rainbow"]{--acc:124 58 237; --acc2:147 97 250; --acc3:90 38 180}
:root[data-accent="diamond"]{--acc:34 211 238; --acc2:125 236 250; --acc3:14 116 144}
:root[data-accent="owl"]{--acc:245 176 50; --acc2:255 210 110; --acc3:30 48 120}
:root[data-accent="mono"]{--acc:214 214 222; --acc2:255 255 255; --acc3:90 90 100; --accent-ink:#0b0b0d}
:root[data-accent="ghost"]{--acc:128 140 168; --acc2:176 186 206; --acc3:96 104 140}
:root[data-accent="gold"]{--acc:234 170 8; --acc2:252 211 77; --acc3:146 88 6; --accent-ink:#1a1204}
:root[data-accent="redstone"]{--acc:228 24 36; --acc2:255 84 74; --acc3:110 0 8}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{background:var(--stone);color:var(--text);font:15px/1.5 var(--body);-webkit-font-smoothing:antialiased}
a{color:var(--link);text-decoration:none} a:hover{text-decoration:underline}
button,input,select{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--accent-2);outline-offset:2px}
.hidden{display:none !important}

/* ---------- shell ---------- */
.app{display:grid;grid-template-columns:232px 1fr;min-height:100vh;background:linear-gradient(to right,var(--deep) 232px,transparent 232px)}
.side{background:var(--deep);padding:22px 14px;display:flex;flex-direction:column;gap:4px;position:sticky;top:0;height:100vh}
.brand{display:flex;align-items:center;gap:11px;padding:4px 10px 22px;font:800 20px/1 var(--display);letter-spacing:.2px}
.mark{width:26px;height:26px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:2px}
.mark i{border-radius:2px;background:var(--stone-3)} .mark i:nth-child(1){background:var(--accent)} .mark i:nth-child(4){background:var(--tile)}
.nav{display:flex;align-items:center;gap:10px;width:100%;padding:10px 12px;border:0;border-radius:8px;background:none;color:var(--muted);font-weight:600;cursor:pointer;text-align:left}
.nav:hover{color:var(--text);background:rgb(var(--hi) / .03)}
.nav.on{color:var(--text);background:var(--stone-2);box-shadow:inset 3px 0 0 var(--accent)}
.nav svg{width:18px;height:18px;flex:none;opacity:.85}
.nav .n{margin-left:auto;font-size:11.5px;color:var(--muted);font-weight:700;background:var(--stone-3);border-radius:10px;padding:1px 8px;min-width:22px;text-align:center}
.nav .n:empty{display:none}
.nav .dot-new{margin-left:auto;width:8px;height:8px;border-radius:50%;background:var(--accent-2);box-shadow:0 0 0 3px rgb(var(--acc) / .25)}
.nav.on .n{color:var(--muted)}
.side .foot{margin-top:auto;padding:10px 12px;font-size:12.5px;color:var(--faint)}
/* your packs, under the main pages */
.side-packs{margin-top:16px;padding-top:12px;border-top:1px solid var(--stone);min-height:0;display:flex;flex-direction:column;flex:0 1 auto}
.sp-head{display:flex;align-items:center;justify-content:space-between;padding:0 8px 6px 12px;font-size:12px;font-weight:700;color:var(--faint)}
.sp-head button{width:24px;height:24px;border-radius:7px;border:0;background:none;color:var(--muted);display:grid;place-items:center;cursor:pointer}
.sp-head button:hover{background:var(--stone-3);color:var(--text)}
.sp-list{overflow:auto;min-height:0;display:flex;flex-direction:column;gap:2px;max-height:34vh;scrollbar-width:thin}
.sp{display:flex;align-items:center;gap:10px;width:100%;padding:6px 8px;border:0;border-radius:10px;background:none;color:var(--muted);text-align:left;cursor:pointer;font-weight:600;font-size:13.5px;transition:background .15s,color .15s}
.sp:hover{background:var(--stone-2);color:var(--text)}
.sp.on{color:var(--text)}
:root:not(.fx-packs) .sp.on{background:var(--stone-2);box-shadow:inset 0 0 0 1px var(--edge)}
:root:not(.fx-packs) #spPill{display:none}
/* beta: the sliding highlight (and its red line) sits under the buttons, so hovering must never paint over it */
:root.fx-packs .sp:hover{background:rgb(var(--hi) / .045)}
:root.fx-packs .sp.on,:root.fx-packs .sp.on:hover{background:transparent;box-shadow:none}
:root.fx-packs .sp-list{overflow-x:hidden;padding:2px 0 6px}
.sp-list{position:relative}
.sp{position:relative;z-index:1}
#spPill{position:absolute;left:0;right:0;top:0;border-radius:10px;background:var(--stone-2);box-shadow:inset 0 0 0 1px var(--edge),0 6px 16px -10px rgb(0 0 0 / .6);
  z-index:0;pointer-events:none;transition:transform .32s cubic-bezier(.3,1.2,.4,1),height .25s ease,opacity .2s}
#spPill::before{content:"";position:absolute;left:0;top:8px;bottom:8px;width:3px;border-radius:0 3px 3px 0;background:var(--accent)}
.sp.hop img{animation:spHop .55s cubic-bezier(.3,1.6,.5,1)}
@keyframes spHop{35%{transform:translateY(-4px) rotate(-9deg) scale(1.14)}}
#inv{transition:opacity .1s ease,transform .1s ease}
#inv.swap-out{opacity:.4;transform:translateY(4px)}
#inv.swap-in > *{animation:slotIn .36s cubic-bezier(.2,.9,.3,1) both;animation-delay:calc(var(--i,0) * 16ms)}
@keyframes slotIn{from{opacity:0;transform:translateY(12px) scale(.96)}}
.lochip{transition:background .25s,border-color .25s,color .25s,box-shadow .25s,transform .35s cubic-bezier(.34,1.45,.55,1)}
.sp img{width:26px;height:26px;border-radius:7px;flex:none;image-rendering:pixelated;box-shadow:inset 0 0 0 1px rgb(0 0 0 / .2);transition:transform .3s cubic-bezier(.3,1.5,.5,1)}
.sp:hover img{transform:rotate(-6deg) scale(1.08)}
.sp:active{transform:scale(.97)}
.sp{transition:background .15s,color .15s,transform .12s}
.sp .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sp .ct{font-size:11.5px;color:var(--faint);font-weight:650}
.vol{display:flex;align-items:center;gap:10px;min-width:220px}
.sound-row{display:flex;align-items:center;gap:18px;margin:14px 0 2px;padding:10px 0;border-top:1px solid var(--stone)}
.sound-row .opt-l{font-weight:650;color:var(--text);min-width:110px}
.sound-row .vol{flex:0 1 320px}
.vol input[type=range]{flex:1;accent-color:var(--accent);height:4px;cursor:pointer}
.vol span{font-size:12.5px;color:var(--muted);width:38px;text-align:right;font-variant-numeric:tabular-nums}
.cvedit{margin-top:18px}
#cvPrev.own,.sp img.own,.lochip .cv.own{image-rendering:auto}
.cvrow{display:flex;gap:16px;align-items:center}
#cvPrev{width:76px;height:76px;border-radius:16px;image-rendering:pixelated;box-shadow:inset 0 0 0 1px rgb(0 0 0 / .25),0 10px 24px -14px rgb(0 0 0 / .8);flex:none;object-fit:cover}
#cvPrev.pop{animation:cvPop .45s cubic-bezier(.3,1.5,.5,1)}
@keyframes cvPop{40%{transform:scale(1.08) rotate(-4deg)}}
.cvtools{display:grid;gap:10px;min-width:0;flex:1}
.cvrow{align-items:flex-start}
.cvline{display:grid;grid-template-columns:62px 1fr;align-items:center;gap:10px}
.cvl{font-size:12.5px;color:var(--muted);font-weight:600}
.cvsw .sw.any{position:relative;overflow:hidden;background:conic-gradient(from 0deg,#e33,#ec3,#3c5,#3ce,#36e,#c3e,#e33);display:inline-block}
.cvsw .sw.any.on{background:var(--c)}
.cvedit{position:relative}
.cpop{position:absolute;z-index:5;left:92px;top:52px;width:236px;padding:12px;border-radius:14px;background:var(--stone-2);border:1px solid var(--edge);
  box-shadow:0 22px 50px -18px rgb(0 0 0 / calc(.9 * var(--shk)));display:grid;gap:10px;animation:cpIn .18s ease-out}
@keyframes cpIn{from{opacity:0;transform:translateY(-4px) scale(.98)}}
.cp-sv{--h:140;position:relative;height:130px;border-radius:10px;cursor:crosshair;touch-action:none;
  background:linear-gradient(to top,#000,transparent),linear-gradient(to right,#fff,hsl(var(--h) 100% 50%))}
.cp-knob{position:absolute;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px rgb(0 0 0 / .45),0 2px 6px rgb(0 0 0 / .4);pointer-events:none}
.cp-hue{-webkit-appearance:none;appearance:none;width:100%;height:12px;border-radius:99px;outline-offset:3px;cursor:pointer;
  background:linear-gradient(to right,#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00)}
.cp-hue::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;border-radius:50%;background:#fff;border:0;box-shadow:0 0 0 1px rgb(0 0 0 / .45),0 2px 6px rgb(0 0 0 / .4)}
.cp-hue::-moz-range-thumb{width:16px;height:16px;border-radius:50%;background:#fff;border:0}
.cp-row{display:flex;align-items:center;gap:8px}
.cp-prev{width:30px;height:30px;border-radius:8px;flex:none;box-shadow:inset 0 0 0 1px rgb(0 0 0 / .3)}
.cp-row input{flex:1;min-width:0;height:32px;font-family:ui-monospace,Consolas,monospace;font-size:13px;text-transform:uppercase;padding:0 9px}
.cvsw .sw.any{border:0;padding:0}
.cvpat{display:flex;flex-wrap:wrap;gap:4px}
.cvpat button{border:1px solid var(--stone-3);background:none;color:var(--muted);border-radius:8px;padding:4px 9px;font-size:12.5px;font-weight:600;cursor:pointer}
.cvpat button:hover{color:var(--text)}
.cvpat button.on{background:var(--stone-2);color:var(--text);border-color:var(--accent)}
.cvem{display:grid;grid-template-columns:repeat(6,34px);gap:5px}
.cvem button{width:34px;height:34px;padding:0;border:0;border-radius:8px;background:none;cursor:pointer;box-shadow:inset 0 0 0 1px rgb(0 0 0 / .2);transition:transform .2s cubic-bezier(.3,1.5,.5,1)}
.cvem button:hover{transform:scale(1.08)}
.cvem button.on{outline:2px solid var(--accent);outline-offset:2px}
.cvem img{width:100%;height:100%;border-radius:8px;image-rendering:pixelated;display:block}
.cvsw{display:flex;gap:6px;flex-wrap:wrap}
.cvsw .sw{width:22px;height:22px;border-radius:7px;border:0;background:var(--c);cursor:pointer;box-shadow:inset 0 0 0 1px rgb(0 0 0 / .25);transition:transform .2s cubic-bezier(.3,1.5,.5,1)}
.cvsw .sw:hover{transform:scale(1.12)}
.cvsw .sw.on{box-shadow:0 0 0 2px var(--panel),0 0 0 4px var(--text)}
.cvbtns{display:flex;gap:6px;flex-wrap:wrap}
.lochip .cv{width:20px;height:20px;border-radius:6px;image-rendering:pixelated;margin-left:-6px;flex:none}
/* one setup suggestion at a time, so the Library isn't a wall of banners */
#nativeBanner:not(.hidden) ~ #shortcutBanner,#nativeBanner:not(.hidden) ~ #linksBanner,#shortcutBanner:not(.hidden) ~ #linksBanner{display:none}
.side .foot button{background:none;border:0;color:var(--muted);cursor:pointer;padding:0;font-size:12.5px;text-decoration:underline;text-underline-offset:3px}

main{padding:40px 48px 80px;max-width:1080px;width:100%}
.page-h > .actions{flex:none;flex-wrap:nowrap}
.page-h{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;margin-bottom:26px}
h1{font:800 34px/1.08 var(--display);margin:0 0 8px;letter-spacing:-.5px}
.lede{color:var(--muted);margin:0;max-width:62ch}
h3{font:700 18px/1.3 var(--display);margin:0}

/* ---------- controls ---------- */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:38px;padding:0 16px;border-radius:8px;border:1px solid var(--edge);background:var(--stone-2);font-weight:650;cursor:pointer;white-space:nowrap}
.btn:hover{background:var(--stone-3)}
.btn.go{background:var(--accent);border-color:var(--accent);color:var(--accent-ink);box-shadow:inset 0 -3px 0 rgb(0 0 0 / calc(.25 * var(--shk)))}
.btn.go:hover{background:var(--accent-2);border-color:var(--accent-2)}
.btn.sm{height:32px;padding:0 12px;font-size:13.5px}
.btn.quiet{background:none;border-color:transparent;color:var(--muted)} .btn.quiet:hover{color:var(--text);background:var(--stone-2)}
.btn:disabled{opacity:.45;cursor:not-allowed}
input[type=text],input[type=password],input:not([type]),select{height:40px;width:100%;padding:0 12px;border-radius:8px;border:1px solid var(--edge);background:var(--deep);outline:none}
input:focus,select:focus{border-color:var(--accent)}
input::placeholder{color:var(--faint)}
.port-step{margin:16px 0 10px}
.ai-intro{margin:0 0 18px}
.ai-head{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.ai-head .grow{flex:1;min-width:240px}
.ai-intro h3{margin:0 0 3px}
.ai-key-side:has(.ckey-in){flex-basis:100%}
.ai-intro #aiKey:not(.ai-key-side){margin-top:16px}
.ai-intro .help{margin:0}
.ckey-in{display:flex;gap:8px}
.ckey-in input{flex:1;font-family:ui-monospace,Consolas,monospace;font-size:13px}
.ckey-on{display:inline-flex;align-items:center;gap:4px;padding:4px 4px 4px 14px;border:1px solid var(--edge);border-radius:99px;background:rgb(var(--hi) / .03);font-size:13.5px;max-width:100%}
.ck-dot{width:8px;height:8px;flex:none;border-radius:50%;background:var(--ready);box-shadow:0 0 0 3px color-mix(in srgb,var(--ready) 20%,transparent);margin-right:6px}
.ck-txt{white-space:nowrap;margin-right:6px;color:var(--muted)}
.ck-txt code{font:600 12.5px ui-monospace,Consolas,monospace;color:var(--text);background:var(--deep);padding:3px 8px;border-radius:7px;margin-left:4px}
.ckey-on .btn.sm{height:30px;padding:0 12px;border-radius:99px}
details.howto{margin:12px 0 0;border:1px solid var(--edge);border-radius:12px;padding:0 14px;background:rgb(var(--hi) / .02)}
details.howto summary{cursor:pointer;padding:11px 0;font-weight:650;font-size:14px;color:var(--text)}
details.howto ol{margin:0 0 6px;padding-left:20px;display:grid;gap:9px;font-size:14px;color:var(--muted);line-height:1.5}
details.howto ol b{color:var(--text)}
details.howto ol a{color:var(--accent-2)}
details.howto code{font-size:12.5px;background:var(--deep);padding:1px 6px;border-radius:5px}
details.howto .help{margin:6px 0 12px}
.port.porting{box-shadow:inset 0 0 0 1px rgb(var(--acc) / .35)}
.pnow{display:flex;align-items:center;gap:10px;margin-top:12px;font-weight:600;font-size:14px;line-height:1.45}
.plog{list-style:none;margin:10px 0 0;padding:10px 12px;background:var(--deep);border-radius:10px;display:grid;gap:4px;max-height:180px;overflow:auto}
.plog li{font-size:13px;color:var(--faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.plog li.now{color:var(--muted)}
.pmeta{font-size:12.5px;color:var(--faint);margin-top:8px;min-height:2px}
.eng-sw{font-size:12.5px;color:var(--faint);margin:14px 0 0}
.eng-sw .linkish{color:var(--faint);text-decoration-color:transparent}
.eng-sw .linkish:hover{color:var(--muted);text-decoration-color:currentColor}
.foot .eng-sw{margin:0;align-self:center}
.linkish{background:none;border:0;padding:0;font:inherit;color:var(--muted);text-decoration:underline;text-underline-offset:2px;text-decoration-color:rgb(var(--hi) / .25);cursor:pointer}
.linkish:hover{color:var(--text);text-decoration-color:currentColor}
.cc-back{margin:8px 0 0}
.ai-intro.ai-quiet{background:none;border:0;box-shadow:none;padding:0;margin:-20px 0 24px}
#toolsWarn:not(:empty) + .ai-intro.ai-quiet{margin-top:-4px}
.ai-intro.ai-quiet .eng-sw{margin:0}
.field-label{display:block;font-weight:650;font-size:13.5px;margin-bottom:7px}
.help{color:var(--faint);font-size:13px;margin-top:7px}
.seg{display:inline-flex;background:var(--deep);border:1px solid var(--edge);border-radius:9px;padding:3px;gap:2px}
.seg button{border:0;background:none;color:var(--muted);height:32px;padding:0 13px;border-radius:6px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:7px}
.seg button.on{background:var(--stone-3);color:var(--text)}
.seg button:disabled{opacity:.45;cursor:not-allowed}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}
.dot.mr{background:var(--mr)} .dot.cf{background:var(--cf)}
.src{font-size:12px;font-weight:650;display:inline-flex;align-items:center;gap:5px;color:var(--muted)}

/* ---------- library ---------- */
.searchbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.searchbar .q{flex:1 1 320px;position:relative}
.searchbar .q input{height:46px;padding-left:42px;font-size:15.5px}
.searchbar .q svg{position:absolute;left:14px;top:14px;width:18px;height:18px;color:var(--faint)}
.searchbar select{width:150px;height:46px}
.results{margin-top:14px;background:var(--stone-2);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.results-h{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;color:var(--muted);font-size:13.5px;border-bottom:1px solid var(--stone-3)}
.res{display:flex;align-items:center;gap:14px;padding:12px 16px;border-bottom:1px solid var(--stone-3)}
.res:last-child{border-bottom:0}
.ico{width:44px;height:44px;border-radius:8px;flex:none;background:var(--deep);display:grid;place-items:center;overflow:hidden;font:800 18px var(--display);color:var(--faint)}
.ico img{width:100%;height:100%;object-fit:cover}
.res .body{flex:1;min-width:0}
.res .t{font-weight:700;display:flex;align-items:center;gap:10px}
.res .d{color:var(--muted);font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.res .m{color:var(--faint);font-size:12.5px}
.added{color:var(--ready);font-weight:650;font-size:13.5px;padding:0 6px;display:inline-flex;align-items:center;gap:6px}

.inv-h{display:flex;align-items:center;justify-content:space-between;gap:16px;margin:40px 0 16px}
.inv-h .filter{width:220px;height:34px}
.inv{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:18px 14px;background:var(--deep);padding:22px;border-radius:14px;border:1px solid var(--line)}
.cell{display:flex;flex-direction:column;align-items:center;gap:8px;min-width:0}
.slot{position:relative;width:100%;aspect-ratio:1;border-radius:6px;background:var(--slot);transition:transform .12s ease, box-shadow .12s ease;
  box-shadow:inset 3px 3px 0 rgb(0 0 0 / calc(.6 * var(--shk))),inset -3px -3px 0 rgb(var(--hi) / .06);display:grid;place-items:center}
.slot img{width:58%;height:58%;object-fit:contain;border-radius:6px;image-rendering:auto}
.slot .letter{font:800 30px var(--display);color:var(--faint)}
.slot .srcmark{position:absolute;right:8px;bottom:8px}
.slot .rm{position:absolute;top:5px;right:5px;width:24px;height:24px;border-radius:6px;border:0;background:rgb(var(--glass) / .85);color:var(--text);cursor:pointer;display:grid;place-items:center;opacity:0}
.cell:hover .rm,.rm:focus-visible{opacity:1}
.rm:hover{background:var(--accent)}
.cell .cap{font-size:13px;text-align:center;line-height:1.3;max-width:100%;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;color:var(--text)}
.cell.ghost .slot{background:var(--slot-ghost)}
.cell:not(.ghost):hover .slot{transform:translateY(-2px);box-shadow:inset 3px 3px 0 rgb(0 0 0 / calc(.6 * var(--shk))),inset -3px -3px 0 rgb(var(--hi) / .06),0 0 0 2px var(--accent)}
.inv-empty{grid-column:1/-1;text-align:center;color:var(--muted);padding:6px 0 2px}

/* ---------- install ---------- */
.step{display:grid;grid-template-columns:40px 1fr;gap:18px;padding:26px 0;border-top:1px solid var(--stone-3)}
.step:first-of-type{border-top:0;padding-top:4px}
.num{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;font:800 15px var(--display);background:var(--stone-3);color:var(--muted)}
.step.done .num{background:var(--accent);color:var(--accent-ink)}
.step h3{margin:4px 0 14px}
.row{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-end}
.row > div{min-width:0}
.check{display:inline-flex;gap:8px;align-items:center;color:var(--muted);font-size:13.5px;cursor:pointer;margin-top:9px}
.check input{width:auto;height:auto;accent-color:var(--accent)}
.launchers{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.lopt{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border-radius:10px;background:var(--stone-2);border:1px solid transparent;cursor:pointer;text-align:left;width:100%;color:inherit}
.lopt:hover{border-color:var(--edge)}
.lopt.on{border-color:var(--accent);background:var(--accent-tint)}
.radio{width:18px;height:18px;border-radius:50%;border:2px solid var(--edge);flex:none;margin-top:2px;display:grid;place-items:center}
.lopt.on .radio{border-color:var(--accent)} .lopt.on .radio::after{content:"";width:8px;height:8px;border-radius:50%;background:var(--accent)}
.lopt .t{font-weight:700;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
.lopt .d{color:var(--muted);font-size:13.5px;margin-top:2px}
.tag-found{font-size:12px;color:var(--ready);font-weight:650}
.actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap}

.progress{margin-top:22px}
.bar{height:8px;border-radius:5px;background:var(--deep);overflow:hidden}
.bar div{height:100%;width:0;background:var(--accent);transition:width .35s ease}
.now{color:var(--muted);font-size:13.5px;margin-top:8px}
details.log{margin-top:8px}
details.log summary{cursor:pointer;color:var(--faint);font-size:13px}
details.log pre{margin:8px 0 0;background:var(--deep);border-radius:8px;padding:12px 14px;font:12.5px/1.55 ui-monospace,Consolas,monospace;color:var(--muted);max-height:220px;overflow:auto;white-space:pre-wrap}

.banner{display:flex;gap:14px;align-items:center;padding:16px 18px;border-radius:12px;margin-top:22px;background:var(--stone-2);border:1px solid var(--line);border-left:4px solid var(--ready)}
.banner .grow{min-width:0}
.banner.err{border-left-color:var(--missing)}
.banner.warn{border-left-color:var(--amber)}
.banner .grow{flex:1}
.banner b{display:block;margin-bottom:2px}
.banner p{margin:0;color:var(--muted)}
.group{margin-top:26px}
.group-h{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.group-h .count{color:var(--faint);font-weight:600}
.group-h .lede{font-size:13.5px}
.list{background:var(--stone-2);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.li{display:flex;align-items:center;gap:14px;padding:11px 16px;border-bottom:1px solid var(--stone-3)}
.li:last-child{border-bottom:0}
.li .ico{width:34px;height:34px;border-radius:6px;font-size:14px}
.li .body{flex:1;min-width:0}
.li .t{font-weight:650}
.li .s{color:var(--faint);font-size:13px}
.li .v{color:var(--muted);font-size:13px;white-space:nowrap}
.state{font-size:12.5px;font-weight:700;white-space:nowrap}
.state.ready{color:var(--ready)} .state.missing{color:var(--amber)} .state.attn{color:var(--attn)} .state.skip{color:var(--faint)}
.chips{display:flex;flex-wrap:wrap;gap:8px;padding:14px 16px}
.chip{display:inline-flex;align-items:center;gap:7px;padding:5px 11px 5px 6px;border-radius:7px;background:var(--stone-3);font-size:13.5px}
.chip .ico{width:22px;height:22px;border-radius:4px;font-size:11px}
.chip.port{background:var(--accent-tint);box-shadow:inset 0 0 0 1px var(--accent-edge)}

.block{padding:0 0 30px}
.block + .block{padding-top:4px}
.loader-line{color:var(--muted)}
.loader-line b{color:var(--text)}
.linkbtn{background:none;border:0;padding:0;color:var(--link);cursor:pointer;font-weight:600}
.linkbtn:hover{text-decoration:underline}
.btn.big{height:50px;padding:0 30px;font-size:16.5px;border-radius:10px}
details.more{margin-top:18px}
details.more > summary{cursor:pointer;color:var(--muted);font-weight:600;width:max-content}
details.more > summary:hover{color:var(--text)}
.more-body{display:grid;gap:18px;margin-top:14px;padding:18px;background:var(--stone-2);border-radius:12px}
.picker{display:flex;gap:8px}
.picker input{flex:1}
.folders{display:grid;gap:8px}
.folder{display:flex;align-items:center;gap:14px;padding:12px 14px;background:var(--stone-2);border-radius:10px}
.folder .body{flex:1;min-width:0}
.folder .t{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.folder .s{color:var(--faint);font-size:13px}
.fico{width:36px;height:36px;border-radius:8px;background:var(--deep);display:grid;place-items:center;flex:none;color:var(--accent-2)}
.starter{background:var(--deep);border-radius:12px;padding:22px}
.starter h3{margin-bottom:4px}
.starter .lede{font-size:14px;margin-bottom:16px}

.kindseg{margin-bottom:14px}
.lobar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 18px}
.lochip{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 6px 0 14px;border-radius:18px;border:1px solid var(--edge);background:var(--stone-2);color:var(--muted);font-weight:650;cursor:pointer;transition:border-color .2s,background .2s,color .2s,transform .15s}
.lochip:hover{color:var(--text);border-color:var(--edge-2)}
.lochip .c{font-size:11.5px;font-weight:700;background:var(--stone-3);border-radius:10px;padding:1px 8px;color:var(--muted)}
.lochip .ed{width:24px;height:24px;border-radius:50%;display:grid;place-items:center;border:0;background:none;color:inherit;cursor:pointer;opacity:.7}
.lochip .ed:hover{background:rgb(var(--hi) / .08);opacity:1}
.lochip.on{color:var(--text);border-color:var(--accent);background:var(--accent-tint);box-shadow:0 6px 20px -12px rgb(var(--acc2) / .8)}
.lochip.on .c{background:var(--accent);color:#fff}
.lochip.add{padding:0 14px;border-style:dashed;background:none}
.lochip:not(.on):not(.add) .ed{display:none}
.lochip:not(.on):not(.add){padding-right:14px}
.inst{background:var(--stone-2);border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:12px}
.inst-top{display:flex;gap:14px;align-items:flex-start}
.inst-ico{width:44px;height:44px;border-radius:10px;background:var(--deep);display:grid;place-items:center;flex:none;font:800 13px var(--display);color:var(--accent-2);border:1px solid var(--stone-4)}
.inst .body{flex:1;min-width:0}
.inst .t{font-weight:700;font-size:16px;display:flex;align-items:center;gap:6px;min-height:30px}
.inst .t .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.inst .t .ren{flex:none;width:26px;height:26px;border-radius:7px;border:0;background:none;color:var(--muted);display:grid;place-items:center;cursor:pointer;opacity:.55;transition:opacity .15s,background .15s,color .15s}
.inst:hover .t .ren,.inst .t .ren:focus-visible{opacity:1}
.inst .t .ren:hover{background:var(--stone-3);color:var(--text)}
.inst .t input{font:inherit;font-weight:700;font-size:16px;padding:3px 9px;height:30px;max-width:340px;flex:1}
.inst .t .hint{font-size:12px;font-weight:500;color:var(--muted);white-space:nowrap}
.inst .s{color:var(--muted);font-size:13.5px}
.inst .meta{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.tag{font-size:12px;font-weight:650;color:var(--muted);background:var(--stone-3);border-radius:6px;padding:2px 8px}
.tag.lo{color:var(--text);background:var(--accent-tint);box-shadow:inset 0 0 0 1px var(--accent-edge)}
.inst .actions{margin-top:14px}
.inst .res-line{margin-top:10px;font-size:13.5px;color:var(--muted)}
.inst .res-line b{color:var(--ready)}
.inst.busy{border-color:var(--accent-edge)}
.prob{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border-radius:12px;background:var(--stone-2);border:1px solid var(--line);margin-top:10px}
.prob .ic{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;flex:none;font-weight:800;font-size:14px}
.prob.open .ic{background:rgba(240,164,58,.15);color:var(--amber)}
.prob.fixed .ic{background:rgba(69,185,124,.15);color:var(--ready)}
.prob.off .ic{background:var(--stone-3);color:var(--faint)}
.prob .grow{flex:1;min-width:0}
.prob b{display:block;font-weight:650}
.prob p{margin:3px 0 0;color:var(--muted);font-size:13.5px}
.prob .actions{margin-top:10px}
.prob.fixed b{color:var(--muted);font-weight:600;text-decoration:line-through;text-decoration-color:rgba(255,255,255,.25)}
.crashn{display:flex;align-items:center;gap:14px;padding:14px 16px;margin:0 0 12px;border-radius:14px;background:linear-gradient(90deg,rgba(255,90,95,.13),var(--stone-2) 60%);border:1px solid var(--accent-edge)}
.crashn .boom{width:40px;height:40px;border-radius:10px;display:grid;place-items:center;background:rgba(255,90,95,.15);color:var(--missing);flex:none;font:800 20px var(--display)}
.crashn .grow{flex:1;min-width:0}
.crashn b{display:block}
.crashn p{margin:2px 0 0;color:var(--muted);font-size:13.5px}
.errline{font:12px/1.5 ui-monospace,Consolas,monospace;color:var(--faint);background:var(--deep);border-radius:8px;padding:8px 10px;margin-top:12px;overflow-wrap:anywhere}
.boost{display:flex;align-items:center;gap:14px;padding:14px 16px;margin:0 0 18px;border-radius:14px;background:linear-gradient(90deg,rgba(242,184,75,.10),var(--stone-2) 55%);border:1px solid color-mix(in srgb,var(--amber) 30%,var(--stone))}
.boost .bolt{width:40px;height:40px;border-radius:10px;display:grid;place-items:center;background:rgba(242,184,75,.14);color:#f2b84b;flex:none}
.boost .grow{flex:1;min-width:0}
.boost b{display:block}
.boost p{margin:2px 0 0;color:var(--muted);font-size:13.5px}
.pmod{display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:10px;background:var(--stone-2);border:1px solid var(--line);margin-top:8px;cursor:pointer}
.pmod input{width:18px;height:18px;accent-color:var(--accent);flex:none}
.pmod .grow{flex:1;min-width:0}
.pmod b{display:block;font-weight:650}
.pmod p{margin:1px 0 0;color:var(--muted);font-size:13px}
.pmod.na{opacity:.5;cursor:default}
.pmod .tag{flex:none}
.carry{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:14px;padding:12px 14px;border-radius:12px;background:var(--stone-2);border:1px solid var(--line)}
.carry select{width:auto;min-width:260px;height:36px}
/* dropdowns: the closed box, then ModHub's own list */
select{cursor:pointer;-webkit-appearance:none;appearance:none;padding-right:34px;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23a8a3a0' stroke-width='2.6'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:right 12px center;transition:border-color .15s,box-shadow .15s}
select:hover:not(:disabled){border-color:var(--stone-3)}
select.pick-open{border-color:var(--accent);box-shadow:0 0 0 4px rgb(var(--acc) / .16)}
select:disabled{opacity:.55;cursor:default}
.pick-pop{position:fixed;z-index:200;overflow:auto;overscroll-behavior:contain;padding:6px;border-radius:14px;background:var(--stone-2);border:1px solid var(--edge);
  box-shadow:0 24px 60px -20px rgb(0 0 0 / calc(.95 * var(--shk))),0 0 0 1px rgb(var(--hi) / .03);animation:pkIn .16s ease-out;transform-origin:top;scrollbar-width:thin}
.pick-pop.up{transform-origin:bottom}
@keyframes pkIn{from{opacity:0;transform:translateY(-4px) scale(.985)}}
.pk-search{position:sticky;top:-6px;margin:-6px -6px 6px;padding:8px;background:var(--stone-2);border-bottom:1px solid var(--edge);z-index:1}
.pk-search input{height:34px;font-size:13.5px}
.pk-grp{font-size:11.5px;font-weight:700;color:var(--faint);padding:10px 10px 4px;letter-spacing:.01em}
.pk-grp:first-child,.pk-search + .pk-grp{padding-top:4px}
.pk-opt{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:9px;cursor:pointer;font-size:14px;color:var(--text);white-space:nowrap}
.pk-opt .pk-t{flex:1;overflow:hidden;text-overflow:ellipsis}
.pk-opt.act{background:var(--stone-3)}
.pk-opt.sel{font-weight:650}
.pk-opt .pk-ck{color:var(--accent);flex:none}
.pk-opt.off{opacity:.45;cursor:default}
.chg{padding:14px 0;border-top:1px solid var(--stone-3)}
.chg:first-of-type{border-top:0}
.chg-h{display:flex;align-items:center;gap:12px}
.chg-h .grow{flex:1;min-width:0}
.chg-h b{display:block}
.chg-h .vv{color:var(--muted);font-size:13px}
.chg-h .vv span{color:var(--ready);font-weight:650}
.cl{margin:10px 0 0 46px;color:var(--muted);font-size:13.5px;line-height:1.55;max-height:9.5em;overflow:hidden;position:relative}
.cl.open{max-height:none}
.cl:not(.open)::after{content:"";position:absolute;left:0;right:0;bottom:0;height:2.5em;background:linear-gradient(transparent,var(--stone))}
.cl ul{margin:4px 0;padding-left:18px}
.cl b{color:var(--text)}
.cl code{background:var(--deep);padding:0 5px;border-radius:4px;font-size:12.5px}
.cl-more{margin:4px 0 0 46px}
.catch{display:flex;align-items:center;gap:14px;padding:14px 16px;margin:0 0 12px;border-radius:14px;background:linear-gradient(90deg,rgba(69,185,124,.12),var(--stone-2) 60%);border:1px solid color-mix(in srgb,var(--ready) 30%,var(--stone))}
.catch .grow{flex:1;min-width:0}
.catch b{display:block}
.catch p{margin:2px 0 0;color:var(--muted);font-size:13.5px}
.newver{display:flex;align-items:center;gap:16px;padding:16px 18px;margin:0 0 24px;border-radius:14px;
  background:linear-gradient(90deg,var(--accent-tint),var(--stone-2) 70%);border:1px solid var(--accent-edge)}
.newver .big{font:800 26px/1 var(--display);color:var(--accent-2);min-width:64px;text-align:center}
.newver .grow{flex:1;min-width:0}
.newver b{display:block;font-size:16px}
.newver p{margin:2px 0 0;color:var(--muted)}
.kindseg button{height:36px;padding:0 16px;font-size:14.5px}
.dot.own{background:var(--text)}
.slot .badge{position:absolute;left:6px;top:6px;font:800 10.5px var(--body);background:var(--amber);color:#1a1205;border-radius:5px;padding:1px 5px}
.cell.own .slot{cursor:pointer}
.drop{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;border:2px dashed var(--edge);border-radius:14px;padding:30px 20px;text-align:center;color:var(--muted);cursor:pointer;margin-top:16px;transition:border-color .12s, background .12s}
.drop:hover,.drop.over{border-color:var(--accent);background:var(--accent-tint);color:var(--text)}
.drop b{color:var(--text);font-size:16px}
.howto{margin:14px 0 0;padding-left:20px;color:var(--muted);font-size:14px;display:grid;gap:4px}
.frow{display:flex;align-items:center;gap:12px;padding:10px 12px;background:var(--stone-2);border:1px solid var(--line);border-radius:10px;margin-top:8px}
.frow .body{flex:1;min-width:0}
.frow .t{font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.frow .s{color:var(--faint);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.frow select{width:170px;height:34px}
.frow select.unset{border-color:var(--amber)}
.dropcover{position:fixed;inset:0;z-index:50;background:rgb(var(--glass) / .82);display:grid;place-items:center;pointer-events:none}
.dropcover div{border:3px dashed var(--accent);border-radius:18px;padding:40px 60px;font:800 24px var(--display);color:var(--text);background:var(--accent-tint)}

/* ---------- ports ---------- */
.port{background:var(--stone-2);border-radius:12px;padding:18px;margin-bottom:12px}
.port-top{display:flex;gap:14px;align-items:center}
.port-top .body{flex:1;min-width:0}
.port-top .t{font-weight:700;font-size:16px}
.port-top .s{color:var(--muted);font-size:13.5px}
.port .actions{margin-top:14px}
.status{display:inline-flex;align-items:center;gap:8px;font-weight:650;font-size:13.5px}
.status.working{color:var(--amber)} .status.built{color:var(--ready)} .status.missing{color:var(--missing)}
.pulse{width:9px;height:9px;border-radius:50%;background:currentColor;animation:p 1.6s ease-in-out infinite}
@keyframes p{50%{opacity:.25}}
details.notes{margin-top:12px}
details.notes summary{cursor:pointer;color:var(--muted);font-size:13.5px}
details.notes pre{white-space:pre-wrap;font:13px/1.55 var(--body);background:var(--deep);padding:12px 14px;border-radius:8px;color:var(--muted);max-height:300px;overflow:auto}
.empty{background:var(--stone-2);border-radius:12px;padding:34px;text-align:center;color:var(--muted)}
.empty h3{color:var(--text);margin-bottom:6px}

/* ---------- settings ---------- */
.settings{display:grid;gap:30px;max-width:640px}
.settings section{display:grid;gap:14px}
.ok{color:var(--ready);font-weight:650}

/* ---------- modal / toast ---------- */
.scrim{position:fixed;inset:0;background:rgb(0 0 0 / calc(.75 * var(--shk)));display:grid;place-items:center;z-index:30;padding:20px}
.modal{background:var(--stone);border:1px solid var(--edge);border-radius:14px;width:min(600px,100%);max-height:92vh;overflow:auto;padding:26px 28px}
.modal h2{font:800 22px/1.2 var(--display);margin:0 0 6px}
.facts{display:grid;grid-template-columns:auto 1fr;gap:8px 18px;margin:18px 0;font-size:14px}
.facts dt{color:var(--faint)} .facts dd{margin:0;min-width:0;overflow-wrap:anywhere}
.reqs{display:grid;gap:8px;margin:16px 0;padding:14px 16px;background:var(--deep);border-radius:10px;font-size:14px}
details.ccguide{margin:0 0 14px;border:1px solid var(--edge);border-radius:12px;padding:0 16px;background:rgb(var(--hi) / .02)}
.cc-card{margin:0 0 18px;padding:6px 8px}
.cc-card details.ccguide{margin:0;border:0;background:none}
.cc-card .eng-sw{margin:4px 0 0}
details.ccguide summary{cursor:pointer;padding:12px 0;font-weight:650;font-size:14.5px;color:var(--text)}
.cc-tabs{display:flex;gap:4px;margin:2px 0 12px}
.cc-tabs button{border:1px solid var(--edge);background:none;color:var(--muted);border-radius:8px;padding:5px 12px;font-size:13px;font-weight:650;cursor:pointer}
.cc-tabs button.on{background:var(--stone-2);color:var(--text);border-color:var(--accent)}
.cc-steps{margin:0;padding-left:22px;display:grid;gap:12px;font-size:14px;color:var(--muted);line-height:1.5}
.cc-steps b{color:var(--text)}
.cc-steps p{margin:2px 0 0}
.cc-steps li.done b{color:var(--muted)}
.cc-steps li::marker{color:var(--faint);font-weight:700}
.cc-ok{font-size:11.5px;font-weight:700;color:var(--ready);margin-left:6px}
.cc-steps a{color:var(--accent-2)}
.cc-steps code,.ccguide .help code{font-size:12.5px;background:var(--deep);padding:1px 6px;border-radius:5px}
.cc-steps .cmd{margin-top:6px}
.cc-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:14px 0 14px;padding-top:12px;border-top:1px solid var(--edge)}
.cc-foot .help{margin:0}
.req{display:flex;gap:10px;align-items:center}
.req .y{color:var(--ready);font-weight:800;width:16px} .req .x{color:var(--missing);font-weight:800;width:16px}
.cmd{display:flex;gap:8px;margin-top:10px}
.cmd code{flex:1;background:var(--deep);border-radius:8px;padding:10px 12px;font:12.5px ui-monospace,Consolas,monospace;overflow-x:auto;white-space:nowrap}
.modal .foot{display:flex;justify-content:flex-end;gap:10px;margin-top:22px}
.toast{position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:rgb(var(--toast));color:var(--toast-ink);padding:11px 18px 11px 14px;border-radius:10px;font-weight:650;z-index:40;box-shadow:0 10px 30px rgb(0 0 0 / calc(.5 * var(--shk)));display:flex;align-items:center;gap:10px;animation:toastIn .18s ease-out}
.toast::before{content:"";width:18px;height:18px;border-radius:50%;background:var(--accent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 18'%3E%3Cpath d='M5 9.5l2.6 2.6L13 6.6' fill='none' stroke='white' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/18px no-repeat;flex:none}
@keyframes toastIn{from{opacity:0;transform:translate(-50%,8px)}}
section.enter{animation:pageIn .16s ease-out}
@keyframes pageIn{from{opacity:0;transform:translateY(4px)}}
.version{font-size:12px;color:var(--faint);margin-top:8px}
.side .foot .upd{text-decoration:none;font-size:13px;color:var(--text);display:flex;width:100%;align-items:center;gap:8px;margin:0 0 12px;padding:10px 12px;border-radius:9px;border:1px solid var(--accent-edge);background:var(--accent-tint);color:var(--text);font-weight:650;font-size:13px;cursor:pointer;text-align:left}
.side .foot .upd:hover{border-color:var(--accent)}
.side .foot .upd b{color:var(--accent-2)}
.kbd{display:inline-block;font:600 11px ui-monospace,Consolas,monospace;color:var(--faint);border:1px solid var(--edge);border-radius:5px;padding:1px 6px;position:absolute;right:14px;top:13px}
.searchbar .q input:focus + .kbd{display:none}
code.inline{background:var(--deep);padding:1px 6px;border-radius:5px;font-size:13px}
.spin{width:16px;height:16px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:s .7s linear infinite;display:inline-block;vertical-align:-3px}
@keyframes s{to{transform:rotate(360deg)}}

@media (max-width:820px){
  .app{grid-template-columns:1fr;background:var(--stone)}
  .side{position:static;height:auto;flex-direction:row;flex-wrap:wrap;padding:12px}
  .brand{padding:6px 10px;width:100%}
  .nav{width:auto}
  .side .foot{display:none}
  main{padding:24px 18px 60px}
  .launchers{grid-template-columns:1fr}
  .page-h{flex-direction:column;align-items:flex-start}
}

/* ================= premium layer ================= */
::selection{background:rgb(var(--acc) / .45);color:#fff}
*{scrollbar-width:thin;scrollbar-color:var(--stone-4) transparent}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-thumb{background:var(--stone-4);border-radius:10px;border:2px solid var(--stone)}
::-webkit-scrollbar-thumb:hover{background:var(--edge)}
body{background-attachment:fixed}
.side{border-right:1px solid var(--stone)}
h1{background:linear-gradient(180deg,var(--text) 30%,color-mix(in srgb,var(--text) 72%,var(--stone)));-webkit-background-clip:text;background-clip:text;color:transparent}
.page-h{animation:rise .5s cubic-bezier(.2,.9,.3,1) both}

/* brand mark drops in */
.mark i{animation:markIn .55s cubic-bezier(.2,1.5,.4,1) both;transition:transform .35s cubic-bezier(.3,1.4,.5,1)}
.mark i:nth-child(2){animation-delay:.07s}.mark i:nth-child(3){animation-delay:.14s}.mark i:nth-child(4){animation-delay:.21s}
@keyframes markIn{from{transform:translateY(-10px) scale(.5);opacity:0}}

/* sliding selection: sidebar + segmented controls */
#navPill{position:absolute;border-radius:8px;background:var(--stone-2);box-shadow:inset 3px 0 0 var(--accent),0 6px 18px -10px rgb(0 0 0 / calc(.8 * var(--shk)));
  transition:top .38s cubic-bezier(.3,1.25,.5,1),height .38s cubic-bezier(.3,1.25,.5,1);pointer-events:none}
.nav{position:relative;z-index:1}
.nav.on{background:transparent;box-shadow:none}
.nav svg{transition:transform .25s cubic-bezier(.3,1.4,.5,1)}
.nav:hover svg{transform:scale(1.12)}
.seg{position:relative}
.seg .segpill{position:absolute;top:3px;bottom:3px;border-radius:6px;background:var(--stone-3);box-shadow:0 2px 8px -2px rgb(0 0 0 / calc(.6 * var(--shk)));
  transition:left .32s cubic-bezier(.3,1.25,.5,1),width .32s cubic-bezier(.3,1.25,.5,1),opacity .2s;pointer-events:none}
.seg button{position:relative;z-index:1;transition:color .2s}
.seg.pilled button.on{background:transparent}

/* buttons */
.btn{transition:transform .14s ease,background .18s,border-color .18s,box-shadow .25s,color .18s}
.btn:active:not(:disabled){transform:scale(.965)}
.btn.go{background:linear-gradient(180deg,var(--accent),var(--accent-3));border-color:var(--accent);position:relative;overflow:hidden;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.2),inset 0 -3px 0 rgb(0 0 0 / calc(.22 * var(--shk))),0 8px 22px -10px rgb(var(--acc) / .7)}
.btn.go:hover:not(:disabled){background:linear-gradient(180deg,var(--accent-2),var(--accent));border-color:var(--accent-2);transform:translateY(-1px);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.25),inset 0 -3px 0 rgb(0 0 0 / calc(.2 * var(--shk))),0 14px 30px -10px rgb(var(--acc2) / .85)}
.btn.go::after{content:"";position:absolute;inset:0;background:linear-gradient(105deg,transparent 35%,rgba(255,255,255,.32) 50%,transparent 65%);
  transform:translateX(-130%);transition:transform .7s ease;pointer-events:none}
.btn.go:hover::after{transform:translateX(130%)}
.btn:not(.go):hover:not(:disabled){border-color:var(--edge-2)}

/* cards light up where the mouse is */
.lopt,.res,.folder,.frow,.port,.li,.newver,.banner{position:relative;isolation:isolate}
.lopt::before,.res::before,.folder::before,.frow::before,.port::before,.li::before,.newver::before{content:"";position:absolute;inset:0;border-radius:inherit;
  background:radial-gradient(280px circle at var(--mx,50%) var(--my,50%),rgb(var(--acc2) / .12),transparent 62%);opacity:0;transition:opacity .3s;pointer-events:none;z-index:-1}
.lopt:hover::before,.res:hover::before,.folder:hover::before,.frow:hover::before,.port:hover::before,.li:hover::before,.newver:hover::before{opacity:1}
.lopt{transition:border-color .2s,background .25s,transform .2s}
.lopt:hover{transform:translateY(-1px)}
.lopt.on .radio::after{animation:pop .3s cubic-bezier(.3,1.6,.5,1)}
@keyframes pop{from{transform:scale(0)}}

/* things ease in, one after another */
.rise{animation:rise .5s cubic-bezier(.2,.9,.3,1) both;animation-delay:calc(var(--i,0) * 32ms)}
@keyframes rise{from{opacity:0;transform:translateY(12px) scale(.98)}}

/* mod slots tilt in 3D */
.inv{perspective:900px}
.slot{transform-style:preserve-3d;will-change:transform}
.slot img,.slot .letter{transition:transform .25s cubic-bezier(.3,1.3,.5,1)}
.cell:not(.ghost):hover .slot img,.cell:not(.ghost):hover .slot .letter{transform:translateZ(22px) scale(1.07)}
.cell .cap{transition:color .2s}
.cell:not(.ghost):hover .cap{color:var(--text)}
.cell.leaving{animation:leave .28s ease forwards}
@keyframes leave{to{opacity:0;transform:scale(.7)}}

/* windows and pop-ups */
.scrim{backdrop-filter:blur(8px) saturate(120%);-webkit-backdrop-filter:blur(8px);animation:fadeIn .2s ease}
.modal{animation:modalIn .34s cubic-bezier(.2,1.25,.4,1);box-shadow:0 40px 90px -24px rgb(0 0 0 / calc(.85 * var(--shk))),0 0 0 1px rgb(var(--hi) / .04)}
@keyframes modalIn{from{opacity:0;transform:translateY(16px) scale(.95)}}
@keyframes fadeIn{from{opacity:0}}
.toast{background:rgb(var(--toast) / .9);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);animation:toastIn .4s cubic-bezier(.2,1.35,.4,1)}
@keyframes toastIn{from{opacity:0;transform:translate(-50%,18px) scale(.94)}}
.dropcover{animation:fadeIn .15s ease}
.dropcover div{animation:modalIn .3s cubic-bezier(.2,1.25,.4,1)}
.drop.over{transform:scale(1.015)}

/* progress */
.bar{height:10px;border-radius:6px;background:var(--well);box-shadow:inset 0 1px 3px rgb(0 0 0 / calc(.6 * var(--shk)))}
.bar div{background:linear-gradient(90deg,var(--accent-3),var(--accent-2));position:relative;overflow:hidden;border-radius:6px;box-shadow:0 0 18px rgb(var(--acc2) / .45);transition:width .45s cubic-bezier(.3,1,.5,1)}
.bar div::after{content:"";position:absolute;inset:0;background-image:repeating-linear-gradient(-45deg,rgba(255,255,255,.16) 0 8px,transparent 8px 16px);background-size:22.6px 22.6px;animation:stripes .7s linear infinite}
@keyframes stripes{to{background-position:22.6px 0}}
.now{transition:opacity .18s}
.now.swap{opacity:.35}

/* search placeholders */
.skel{display:flex;gap:14px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--stone-3)}
.skel i{display:block;border-radius:8px;background:linear-gradient(90deg,var(--line) 0%,var(--stone-4) 50%,var(--line) 100%);background-size:200% 100%;animation:shimmer 1.15s linear infinite}
.skel i:first-child{width:44px;height:44px;flex:none}
.skel span{flex:1;display:grid;gap:8px}
@keyframes shimmer{from{background-position:200% 0}to{background-position:-200% 0}}

/* new-version banner */
.newver{overflow:hidden;animation:rise .55s cubic-bezier(.2,.9,.3,1) both}
.newver::after{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 30%,rgb(var(--hi) / .06) 45%,transparent 60%);animation:sheen 4s ease-in-out infinite;pointer-events:none}
@keyframes sheen{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
.newver .big{text-shadow:0 0 26px rgb(var(--acc2) / .55)}
.nav .dot-new{animation:ping 1.8s ease-out infinite}
@keyframes ping{0%{box-shadow:0 0 0 0 rgb(var(--acc2) / .55)}80%,100%{box-shadow:0 0 0 7px rgb(var(--acc2) / 0)}}

/* inputs */
input,select{transition:border-color .18s,box-shadow .2s}
input:focus,select:focus{box-shadow:0 0 0 3px rgb(var(--acc) / .2)}
.searchbar .q input:focus{box-shadow:0 0 0 3px rgb(var(--acc) / .2),0 10px 30px -14px rgb(var(--acc2) / .5)}
.searchbar .q svg{transition:color .2s}
.searchbar .q:focus-within svg{color:var(--accent-2)}

#burst{position:fixed;inset:0;pointer-events:none;z-index:60}


/* ---------- premium pass 2 ---------- */
.n,.count,.now,.tag,.version,.inst-ico,#ringPct,.pal .hint,.big{font-variant-numeric:tabular-nums}
h1{font-variation-settings:"wght" 760;letter-spacing:-.7px}

/* sidebar search pill */
.kpill{white-space:nowrap;display:flex;align-items:center;gap:9px;margin:-8px 0 14px;padding:0 10px 0 12px;height:36px;border-radius:9px;border:1px solid var(--line);background:var(--stone);color:var(--faint);cursor:pointer;font-size:13.5px;text-align:left;width:100%;transition:border-color .2s,color .2s,background .2s}
.kpill:hover{border-color:var(--edge);color:var(--muted);background:var(--stone)}
.kpill svg{width:15px;height:15px;flex:none}
.kpill kbd,.pal kbd{margin-left:auto;white-space:nowrap;font:600 11px/1 var(--body);padding:4px 6px;border-radius:5px;background:var(--stone-3);color:var(--muted);box-shadow:inset 0 -1px 0 rgb(0 0 0 / calc(.4 * var(--shk)))}

/* command palette */
.pal-scrim{position:fixed;inset:0;z-index:70;background:rgb(0 0 0 / calc(.55 * var(--shk)));backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);display:flex;justify-content:center;align-items:flex-start;padding-top:13vh;animation:fadeIn .15s ease}
.pal{width:min(620px,92vw);background:rgb(var(--glass) / .92);backdrop-filter:blur(18px) saturate(140%);-webkit-backdrop-filter:blur(18px) saturate(140%);border:1px solid rgb(var(--hi) / .08);border-radius:14px;overflow:hidden;
  box-shadow:0 50px 100px -30px rgb(0 0 0 / calc(.9 * var(--shk))),0 0 0 1px rgb(0 0 0 / calc(.5 * var(--shk))),inset 0 1px 0 rgb(var(--hi) / .05);animation:palIn .22s cubic-bezier(.2,1.2,.4,1)}
@keyframes palIn{from{opacity:0;transform:translateY(-8px) scale(.97)}}
.pal-q{display:flex;align-items:center;gap:12px;padding:0 16px;border-bottom:1px solid rgb(var(--hi) / .06)}
.pal-q svg{width:18px;height:18px;color:var(--accent-2);flex:none}
.pal-q input{height:56px;border:0;background:none;font-size:17px;padding:0}
.pal-q input:focus{box-shadow:none}
.pal-list{max-height:min(420px,56vh);overflow:auto;padding:6px}
.pal-g{padding:10px 12px 4px;font-size:12px;color:var(--faint);font-weight:650}
.pi{display:flex;align-items:center;gap:12px;padding:9px 12px;border-radius:9px;cursor:pointer;color:var(--muted)}
.pi .pico{width:28px;height:28px;border-radius:7px;background:var(--stone-3);display:grid;place-items:center;flex:none;overflow:hidden;color:var(--text)}
.pi .pico img{width:100%;height:100%;object-fit:cover}
.pi .pico svg{width:15px;height:15px}
.pi .pt{color:var(--text);font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pi .ps{font-size:12.5px;color:var(--faint);margin-left:auto;white-space:nowrap;padding-left:12px}
.pi mark{background:none;color:var(--accent-2)}
.pi.sel{background:linear-gradient(90deg,rgb(var(--acc) / .2),rgb(var(--acc) / .06));color:var(--text);box-shadow:inset 2px 0 0 var(--accent-2)}
.pi.sel .pico{background:var(--accent);color:#fff}
.pal-foot{display:flex;gap:16px;padding:9px 16px;border-top:1px solid rgb(var(--hi) / .06);font-size:12px;color:var(--faint)}
.pal-foot kbd{margin:0 4px 0 0}
.pal-none{padding:22px 16px;color:var(--faint);text-align:center}

/* switches instead of checkboxes */
.check input[type=checkbox],.dev-tile input[type=checkbox]{appearance:none;-webkit-appearance:none;width:36px;height:21px;border-radius:21px;background:var(--stone-3);border:1px solid var(--edge);position:relative;cursor:pointer;flex:none;margin:0;
  transition:background .22s,border-color .22s,box-shadow .22s}
.check input[type=checkbox]::after,.dev-tile input[type=checkbox]::after{content:"";position:absolute;top:2px;left:2px;width:15px;height:15px;border-radius:50%;background:var(--knob);box-shadow:0 1px 3px rgb(0 0 0 / calc(.5 * var(--shk)));transition:transform .25s cubic-bezier(.3,1.5,.5,1),background .2s}
.check input[type=checkbox]:checked,.dev-tile input[type=checkbox]:checked{background:var(--accent);border-color:var(--accent-2);box-shadow:0 0 14px -2px rgb(var(--acc2) / .6)}
.check input[type=checkbox]:checked::after,.dev-tile input[type=checkbox]:checked::after{transform:translateX(15px);background:#fff}
.check:hover input[type=checkbox]:not(:checked){border-color:var(--edge-2)}
.check{gap:10px}

/* dropdowns with a chevron */
select{appearance:none;-webkit-appearance:none;padding-right:34px;cursor:pointer;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23a9a6ad' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:right 12px center}
select:hover{border-color:var(--edge-2)}
select option{background:var(--stone-2)}

/* button ripple */
.btn{position:relative;overflow:hidden;transition:background .18s,border-color .18s,transform .15s,box-shadow .2s}
.btn:active:not(:disabled){transform:translateY(0) scale(.97)}
.ripple{position:absolute;border-radius:50%;background:rgba(255,255,255,.32);transform:scale(0);animation:ripple .6s cubic-bezier(.2,.8,.3,1) forwards;pointer-events:none}
@keyframes ripple{to{transform:scale(1);opacity:0}}

/* frosted page bar on scroll */
.topbar{position:fixed;top:0;left:232px;right:0;z-index:30;height:56px;display:flex;align-items:center;gap:14px;padding:0 48px;
  background:rgb(var(--glass) / .72);backdrop-filter:blur(16px) saturate(150%);-webkit-backdrop-filter:blur(16px) saturate(150%);border-bottom:1px solid rgb(var(--hi) / .06);
  box-shadow:none;transform:translateY(-102%);visibility:hidden;transition:transform .32s cubic-bezier(.2,.9,.3,1),visibility 0s .32s,box-shadow .3s}
.topbar.show{transform:none;visibility:visible;transition:transform .32s cubic-bezier(.2,.9,.3,1),box-shadow .3s;box-shadow:0 12px 30px -18px rgb(0 0 0 / calc(.8 * var(--shk)))}
.topbar .tt{font:800 17px/1 var(--display);letter-spacing:-.2px;opacity:0;transform:translateY(8px) scale(1.25);transform-origin:left center;transition:opacity .3s .05s,transform .4s .05s cubic-bezier(.2,.9,.3,1)}
.topbar.show .tt{opacity:1;transform:none}
.topbar .top-up{margin-left:auto}

/* live install view */
.live{display:flex;gap:20px;align-items:flex-start;padding:18px 20px;border-radius:14px;background:var(--stone-2);border:1px solid var(--line)}
.ring{position:relative;width:74px;height:74px;flex:none}
.ring svg{width:100%;height:100%;transform:rotate(-90deg)}
.ring circle{fill:none;stroke-width:6}
.ring .trk{stroke:var(--deep)}
.ring .arc{stroke:url(#ringGrad);stroke-linecap:round;stroke-dasharray:175.93;stroke-dashoffset:175.93;transition:stroke-dashoffset .5s cubic-bezier(.3,1,.5,1);filter:drop-shadow(0 0 6px rgb(var(--acc2) / .55))}
.ring #ringPct{position:absolute;inset:0;display:grid;place-items:center;font:800 17px var(--display)}
.ring.done .arc{stroke:var(--ready);filter:drop-shadow(0 0 6px rgba(69,185,124,.6))}
.live .grow{flex:1;min-width:0}
.live b{font:700 17px/1.3 var(--display)}
.live .now{margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.livelist{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px;max-height:132px;overflow:hidden;-webkit-mask-image:linear-gradient(to bottom,#000 75%,transparent)}
.livelist:empty{display:none}
.livelist span{font-size:12.5px;padding:4px 10px;border-radius:7px;background:var(--slot);color:var(--text);display:inline-flex;align-items:center;gap:6px;animation:chipIn .4s cubic-bezier(.2,1.4,.4,1)}
.livelist span::before{content:"";width:6px;height:6px;border-radius:2px;background:var(--ready)}
@keyframes chipIn{from{opacity:0;transform:translateY(6px) scale(.8)}}
.progress .bar{display:none}

/* hover labels on slots */
#tip{position:fixed;z-index:80;pointer-events:none;max-width:260px;padding:8px 11px;border-radius:9px;background:rgb(var(--glass) / .94);border:1px solid rgb(var(--hi) / .08);
  box-shadow:0 18px 40px -12px rgb(0 0 0 / calc(.9 * var(--shk)));font-size:12.5px;line-height:1.4;color:var(--muted);opacity:0;transform:translateY(4px);transition:opacity .14s,transform .18s}
#tip.on{opacity:1;transform:none}
#tip b{display:block;color:var(--text);font-size:13.5px;margin-bottom:1px}
#tip em{display:block;font-style:normal;color:var(--accent-2);margin-top:4px;font-size:12px}

/* empty states */
.empty .art{display:block;width:84px;height:84px;margin:0 auto 14px;image-rendering:pixelated;filter:drop-shadow(0 10px 18px rgb(0 0 0 / calc(.6 * var(--shk))))}
.empty .art .bob{animation:bob 3.2s ease-in-out infinite}
@keyframes bob{50%{transform:translateY(-3px)}}

/* start-up splash */
.cell.flash .slot{animation:flash 1.4s ease}
@keyframes flash{0%,60%{box-shadow:inset 3px 3px 0 rgb(0 0 0 / calc(.6 * var(--shk))),0 0 0 3px var(--accent-2),0 0 26px rgb(var(--acc2) / .6)}}
/* ModHub changelog */
.wn-fab{position:fixed;right:22px;bottom:22px;z-index:25;display:flex;align-items:center;gap:8px;height:40px;padding:0 15px 0 12px;border-radius:20px;cursor:pointer;
  border:1px solid rgb(var(--hi) / .08);background:rgb(var(--glass) / .82);backdrop-filter:blur(12px) saturate(140%);-webkit-backdrop-filter:blur(12px) saturate(140%);
  color:var(--muted);font-weight:650;font-size:13.5px;box-shadow:0 14px 34px -14px rgb(0 0 0 / calc(.9 * var(--shk)));transition:color .2s,border-color .2s,transform .2s,box-shadow .25s}
.wn-fab svg{width:17px;height:17px;color:var(--accent-2);transition:transform .4s cubic-bezier(.3,1.6,.5,1)}
.wn-fab:hover{color:var(--text);border-color:rgb(var(--acc2) / .45);transform:translateY(-2px);box-shadow:0 18px 40px -14px rgb(0 0 0 / calc(.9 * var(--shk))),0 0 22px -6px rgb(var(--acc2) / .5)}
.wn-fab:hover svg{transform:rotate(18deg) scale(1.12)}
.wn-dot{position:absolute;top:-2px;right:-2px;width:11px;height:11px;border-radius:50%;background:var(--accent-2);border:2px solid var(--stone);animation:ping 1.8s ease-out infinite}
.wn-pick{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 2px}
.wn-pick button{height:30px;padding:0 12px;border-radius:15px;border:1px solid var(--edge);background:none;color:var(--muted);font-weight:600;font-size:13px;cursor:pointer}
.wn-pick button.on{background:var(--accent-tint);border-color:var(--accent);color:var(--text)}
.wn{max-height:min(460px,58vh);overflow:auto;margin:14px -6px 0;padding:0 6px}
.wn-v{position:relative;padding:0 0 18px 26px}
.wn-v::before{content:"";position:absolute;left:6px;top:10px;bottom:-4px;width:2px;background:var(--stone-3)}
.wn-v:last-child::before{display:none}
.wn-v::after{content:"";position:absolute;left:1px;top:4px;width:12px;height:12px;border-radius:3px;background:var(--stone-3);box-shadow:0 0 0 3px var(--stone-2)}
.wn-v.fresh::after{background:var(--accent);box-shadow:0 0 0 3px var(--stone-2),0 0 14px rgb(var(--acc2) / .7)}
.wn-v h4{margin:0 0 6px;font:800 16px/1.2 var(--display);display:flex;align-items:center;gap:10px}
.wn-v h4 .now-tag{font:650 11.5px/1 var(--body);padding:4px 8px;border-radius:6px;background:var(--accent-tint);color:var(--accent-2)}
.wn-v ul{margin:0;padding-left:18px;color:var(--muted);font-size:14px;line-height:1.55}
.wn-v li{margin:3px 0}
.wn-v li::marker{color:var(--faint)}
.wn-v.fresh li{color:var(--text)}
#splash{position:fixed;inset:0;z-index:90;background:var(--deep);display:grid;place-items:center;pointer-events:none;transition:opacity .24s ease}
#splash.out{opacity:0}
#splash .in{display:flex;align-items:center;gap:14px;font:800 26px/1 var(--display)}
#splash .mark{width:36px;height:36px;gap:3px}
#splash .mark i{animation:tileIn .5s cubic-bezier(.2,1.5,.4,1) both}
#splash .mark i:nth-child(2){animation-delay:.08s} #splash .mark i:nth-child(3){animation-delay:.16s} #splash .mark i:nth-child(4){animation-delay:.24s}
#splash .word{animation:rise .5s .3s cubic-bezier(.2,.9,.3,1) both}
@keyframes tileIn{from{opacity:0;transform:scale(.2) rotate(-20deg)}}
.brand .mark i{transition:transform .3s cubic-bezier(.3,1.6,.5,1)}
.brand:hover .mark i:nth-child(1){transform:translate(-1.5px,-1.5px)} .brand:hover .mark i:nth-child(2){transform:translate(1.5px,-1.5px)}
.brand:hover .mark i:nth-child(3){transform:translate(-1.5px,1.5px)} .brand:hover .mark i:nth-child(4){transform:translate(1.5px,1.5px)}



/* ---------- discover ---------- */
.disc-bar{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-bottom:8px}
.disc-for{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:14px;flex-wrap:wrap}
.disc-for select{width:auto;height:36px;padding-left:10px}
.disc-sec{margin-top:34px}
.disc-sec > h3{display:flex;align-items:baseline;gap:10px;margin-bottom:14px}
.disc-sec > h3 small{font:500 13.5px var(--body);color:var(--faint)}
.dgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.dcard{display:flex;flex-direction:column;gap:10px;padding:16px;border-radius:14px;background:var(--stone-2);border:1px solid var(--line);cursor:pointer;text-align:left;color:inherit;min-width:0;
  transition:transform .25s cubic-bezier(.2,.8,.2,1),border-color .2s,box-shadow .25s}
.dcard:hover{transform:translateY(-3px);border-color:var(--edge);box-shadow:0 18px 40px -22px rgb(0 0 0 / calc(.9 * var(--shk)))}
.dcard .top{display:flex;gap:12px;align-items:center;min-width:0}
.dcard .ico{width:46px;height:46px}
.dcard .nm{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dcard .by{font-size:12.5px;color:var(--faint)}
.dcard .ds{font-size:13.5px;color:var(--muted);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.9em}
.dcard .why{display:flex;gap:8px;align-items:flex-start;font-size:13px;line-height:1.45;color:var(--muted);min-height:2.9em}
.dcard .why svg{flex:none;margin-top:2px;color:rgb(var(--acc2))}
.dcard .why span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.dcard .ft{display:flex;align-items:center;justify-content:space-between;margin-top:auto;font-size:12.5px;color:var(--faint)}
.dcard.pick{background:linear-gradient(160deg,var(--accent-tint),var(--stone-2) 70%);border-color:var(--accent-edge)}
.dskel{height:168px;border-radius:14px;background:linear-gradient(90deg,var(--stone-2) 0%,var(--stone-3) 50%,var(--stone-2) 100%);background-size:200% 100%;animation:shimmer 1.15s linear infinite}
/* mod page */
.modpage{width:min(880px,100%);max-height:min(88vh,980px);overflow:auto;padding:0}
.mp-head{display:flex;gap:18px;align-items:center;padding:28px 30px 20px}
.mp-head .ico{width:72px;height:72px;border-radius:14px;font-size:28px}
.mp-head h2{margin:0;font:800 26px/1.15 var(--display)}
.mp-head .sub{color:var(--muted);margin-top:4px}
.mp-head .grow{flex:1;min-width:0}
.mp-acts{display:flex;gap:8px;flex-wrap:wrap}
.mp-status{margin:0 30px;display:flex;align-items:center;gap:12px;padding:12px 16px;border-radius:12px;background:var(--stone-3);font-size:14px}
.mp-status b{font-weight:700}
.mp-status.ok{background:color-mix(in srgb,var(--ready) 14%,var(--stone-2));color:var(--text)}
.mp-status.no{background:color-mix(in srgb,var(--amber) 14%,var(--stone-2))}
.mp-status .dot{width:9px;height:9px}
.mp-gal{display:flex;gap:10px;overflow-x:auto;padding:20px 30px 4px;scroll-snap-type:x mandatory}
.mp-gal img{height:190px;border-radius:10px;flex:none;scroll-snap-align:start;object-fit:cover;background:var(--stone-3);cursor:zoom-in}
.mp-grid{display:grid;grid-template-columns:minmax(0,1fr) 250px;gap:28px;padding:20px 30px 30px}
.mp-body{color:var(--muted);font-size:14.5px;line-height:1.65;min-width:0;overflow-wrap:anywhere}
.mp-body h1,.mp-body h2,.mp-body h3{color:var(--text);font:700 17px/1.3 var(--display);margin:18px 0 6px;background:none;-webkit-text-fill-color:currentColor}
.mp-body p{margin:0 0 10px}
.mp-facts{display:grid;gap:14px;align-content:start;font-size:13.5px}
.mp-facts dt{color:var(--faint);font-size:12.5px;margin-bottom:3px}
.mp-facts dd{margin:0;color:var(--text)}
.mp-chip{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:7px;background:var(--stone-3);margin:0 4px 4px 0;font-size:12.5px;color:var(--text);border:0;cursor:pointer}
.mp-chip.static{cursor:default}
.mp-chip .ico{width:18px;height:18px;border-radius:4px;font-size:10px}
.mp-zoom{position:fixed;inset:0;z-index:75;background:rgb(0 0 0 / .85);display:grid;place-items:center;cursor:zoom-out;animation:fadeIn .15s}
.mp-zoom img{max-width:92vw;max-height:88vh;border-radius:10px}
@media (max-width:760px){.mp-grid{grid-template-columns:1fr}}
/* ---------- 3.0: themes and a calmer layout ---------- */
.theming,.theming *{transition:background-color .35s ease,color .35s ease,border-color .35s ease,fill .35s ease !important}
.set-row{display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.set-l{width:64px;color:var(--muted);font-weight:600;font-size:14px}
.swatches{display:flex;gap:14px;flex-wrap:wrap}
.sw{display:flex;flex-direction:column;align-items:center;gap:6px;background:none;border:0;padding:0;color:var(--faint);font-size:12.5px;font-weight:600;cursor:pointer}
.sw i{width:34px;height:34px;border-radius:10px;background:var(--sw);box-shadow:0 0 0 2px var(--stone),0 0 0 2px transparent;transition:box-shadow .25s,transform .25s cubic-bezier(.3,1.5,.5,1)}
.sw:hover i{transform:translateY(-2px)}
.sw.on i{box-shadow:0 0 0 2px var(--stone),0 0 0 4px var(--sw)}
.sw.on{color:var(--text)}
.settings{gap:0}
.settings > section,.settings > details{padding:26px 0;border-top:1px solid var(--line)}
.settings > section:first-child{border-top:0;padding-top:0}
details.adv{display:grid;gap:14px}
details.adv > summary{font:700 18px/1.3 var(--display);cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px}
details.adv > summary::-webkit-details-marker{display:none}
details.adv > summary::after{content:"";width:8px;height:8px;border-right:2px solid var(--faint);border-bottom:2px solid var(--faint);transform:rotate(-45deg);transition:transform .2s}
details.adv[open] > summary::after{transform:rotate(45deg)}
details.adv[open]{display:grid}
details.adv[open] > *:not(summary){margin-top:14px}
.inv-tools{display:flex;gap:10px;align-items:center}
.boostbtn svg{color:var(--amber)}
.side .foot{display:grid;gap:10px}
:root[data-mode="light"] .mark i{background:#c9c8d1} :root[data-mode="light"] .mark i:nth-child(1){background:var(--accent)} :root[data-mode="light"] .mark i:nth-child(4){background:var(--tile)}
:root[data-mode="light"] .slot{box-shadow:inset 3px 3px 0 rgb(0 0 0 / .14),inset -3px -3px 0 rgb(255 255 255 / .7)}
:root[data-mode="light"] .modal,:root[data-mode="light"] .pal{box-shadow:0 30px 80px -24px rgb(20 20 30 / .35),0 0 0 1px rgb(0 0 0 / .06)}
:root[data-mode="light"] .btn.go,:root[data-mode="light"] .nav.on{box-shadow:none}


/* tidier pages */
#tab-install > .block:not(:has(#installBtn)){padding:18px 20px 20px;margin-bottom:12px;border:1px solid var(--line);border-radius:18px;background:color-mix(in srgb,var(--stone-2) 80%,transparent)}
#tab-install > .block:not(:has(#installBtn)) + .block{padding-top:18px}
#tab-install > .block:has(#installBtn){padding-top:10px}
:root[data-radius="sharp"] #tab-install > .block{border-radius:3px}
:root[data-radius="round"] #tab-install > .block{border-radius:22px}
.page-h{margin-bottom:22px}
.inv-h{margin:34px 0 14px}

/* pictures */
.dcard.has-shot{padding-top:0;overflow:hidden}
.dcard .shot{margin:0 -16px 2px;aspect-ratio:16/7;overflow:hidden;background:var(--stone-3);position:relative}
.dcard .shot.empty{background:linear-gradient(135deg,var(--accent-tint),color-mix(in srgb,var(--stone-3) 70%,transparent))}
.dcard .shot .mid{position:absolute;inset:0;display:grid;place-items:center}
.dcard .shot .mid .ico{width:64px;height:64px;border-radius:14px;font-size:26px;box-shadow:0 12px 28px -12px rgb(0 0 0 / calc(.8 * var(--shk)))}
.dcard .shot.empty{background:radial-gradient(120% 140% at 50% 0%,var(--accent-tint),transparent 70%),repeating-linear-gradient(45deg,rgb(var(--hi) / .025) 0 10px,transparent 10px 20px),var(--stone-3)}
.dcard.has-shot .shot.empty ~ .top .ico{visibility:hidden;width:0;margin-right:-12px}
.dcard .shot > img{position:absolute;inset:0;z-index:1;width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s cubic-bezier(.2,.8,.2,1)}
.dcard:hover .shot > img{transform:scale(1.05)}
.dcard.has-shot .top{position:relative;align-items:flex-end}
.dcard.has-shot .top .ico{margin-top:-30px}
.dcard.has-shot .top .ico{box-shadow:0 0 0 3px var(--stone-2),0 8px 18px -8px rgb(0 0 0 / calc(.8 * var(--shk)))}
.mp-banner{height:240px;overflow:hidden;cursor:zoom-in;position:relative;background:var(--stone-3)}
.mp-banner img{width:100%;height:100%;object-fit:cover;display:block}
.mp-banner::after{content:"";position:absolute;inset:0;background:linear-gradient(to bottom,transparent 45%,var(--stone) 100%)}
.mp-head.on-banner{margin-top:-46px;position:relative;z-index:1;align-items:flex-end}
.mp-head.on-banner .ico{box-shadow:0 0 0 4px var(--stone),0 14px 30px -12px rgb(0 0 0 / calc(.9 * var(--shk)))}
.mp-gal img{height:170px;width:auto;aspect-ratio:16/9;image-rendering:auto}
.mp-zoom{display:flex;flex-direction:column;gap:12px;align-items:center;justify-content:center}
.mp-zoom img{max-width:94vw;max-height:84vh;image-rendering:auto}
.mp-zoom span{color:#f3f1ef;font-size:14px}
.ico img{image-rendering:auto}

/* theme tiles */
.theme-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}
.ttile{position:relative;height:118px;border-radius:16px;border:1px solid var(--line);background:var(--tbg);overflow:hidden;cursor:pointer;padding:14px;text-align:left;
  display:flex;flex-direction:column;justify-content:flex-end;gap:2px;transition:transform .25s cubic-bezier(.2,.8,.2,1),box-shadow .25s,border-color .2s}
.ttile:hover{transform:translateY(-3px);box-shadow:0 16px 34px -18px rgb(0 0 0 / calc(.9 * var(--shk)))}
.ttile.dk{color:#f3f1ef;border-color:#26262c} .ttile.lt{color:#17161a;border-color:#dedde3}
.ttile b{font:700 15.5px/1.2 var(--display)}
.ttile small{font-size:12px;opacity:.7}
.tbars{position:absolute;top:14px;left:14px;right:14px;display:flex;gap:7px}
.tbars i{width:30px;height:7px;border-radius:4px;background:var(--tc)}
.tbars s{flex:1;height:7px;border-radius:4px;background:currentColor;opacity:.14}
.ttile.on{box-shadow:0 0 0 2px var(--stone-2),0 0 0 4px var(--tc)}
.ttile.on::after{content:"";position:absolute;top:10px;right:10px;width:20px;height:20px;border-radius:50%;background:var(--tc);
  -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Ccircle cx='10' cy='10' r='10'/%3E%3C/svg%3E");
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='white' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5.5 10.5l3 3 6-6.5'/%3E%3C/svg%3E")}
.ttile.on .tbars{right:40px}
.ttile input[type=color]{position:absolute;opacity:0;width:1px;height:1px;bottom:0;left:0;pointer-events:none}
.ap-more{border-top:1px solid var(--line);padding-top:14px}
.ap-more > summary{cursor:pointer;list-style:none;display:flex;align-items:baseline;gap:10px;font-weight:650;color:var(--text)}
.ap-more > summary::-webkit-details-marker{display:none}
.ap-more > summary::before{content:"";width:7px;height:7px;border-right:2px solid var(--faint);border-bottom:2px solid var(--faint);transform:rotate(-45deg);transition:transform .2s;align-self:center}
.ap-more[open] > summary::before{transform:rotate(45deg)}
.ap-more > summary span{font-weight:400;font-size:13px;color:var(--faint)}
.ap-more .ap-opts{margin-top:16px}
:root[data-radius="sharp"] .ttile{border-radius:3px}
:root[data-radius="round"] .ttile{border-radius:22px}

/* tidy More options */
.ap-more .ap-opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;margin-top:16px}
.ap-group{display:grid;gap:14px;align-content:start;padding:16px 18px 18px;border-radius:14px;background:color-mix(in srgb,var(--deep) 55%,transparent);border:1px solid var(--line)}
.ap-group h4{margin:0 0 2px;font:700 13px/1 var(--body);color:var(--faint);letter-spacing:.2px}
.ap-group .opt{display:grid;grid-template-columns:96px 1fr;align-items:center;gap:12px}
.ap-group .opt-l{width:auto;font-size:13px}
.ap-group .seg{justify-self:start}
.ap-group .opt .seg button{height:28px;padding:0 10px;font-size:13px}
.ap-group .range{max-width:none}
.ap-group .opt.reset{grid-template-columns:1fr;justify-items:end;margin-top:2px}
.swatches.mini{gap:8px}
.swatches.mini .sw i{width:24px;height:24px;border-radius:50%}
.swatches.mini .sw.on i{box-shadow:0 0 0 2px var(--stone-2),0 0 0 4px var(--sw)}
:root[data-radius="sharp"] .ap-group{border-radius:3px}
:root[data-radius="round"] .ap-group{border-radius:20px}

.switch-cover{position:fixed;inset:0;z-index:95;display:grid;place-items:center;text-align:center;background:var(--stone);animation:fadeIn .3s ease}
.switch-cover .mark{width:40px;height:40px;gap:3px;margin:0 auto 22px}
.switch-cover .lede{margin:0 auto}
/* how to use */
.help-btn{display:flex;align-items:center;gap:8px;width:100%;padding:8px 12px;border:0;border-radius:8px;background:none;color:var(--muted);font-weight:600;font-size:13.5px;cursor:pointer;text-align:left}
.help-btn svg{width:17px;height:17px;flex:none}
.help-btn:hover{color:var(--text);background:rgb(var(--hi) / .04)}
.howto{width:min(560px,100%)}
.steps-list{list-style:none;counter-reset:st;margin:18px 0 0;padding:0;display:grid;gap:10px}
.steps-list li{counter-increment:st;display:grid;grid-template-columns:30px 1fr auto;grid-template-rows:auto auto;column-gap:12px;align-items:center;padding:12px 14px;border-radius:12px;background:var(--stone-2);border:1px solid var(--line)}
.steps-list li::before{content:counter(st);grid-row:1 / 3;width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font:800 13px var(--display);background:var(--accent-tint);color:var(--accent-2)}
.steps-list b{font-size:14.5px}
.steps-list span{grid-column:2;color:var(--muted);font-size:13px;line-height:1.45}
.steps-list .btn{grid-column:3;grid-row:1 / 3}
.howto kbd{font:600 11px/1 var(--body);padding:3px 6px;border-radius:5px;background:var(--stone-3);color:var(--muted)}

/* auto-fixed crashes */
.prob.done b{text-decoration:none;color:var(--text);font-weight:600}
.crashn.fixing{background:linear-gradient(90deg,rgb(var(--acc) / .12),var(--stone-2) 60%);border-color:var(--accent-edge)}
.crashn.fixing .boom{background:var(--accent-tint);color:var(--accent-2)}
.crashn.ok{background:linear-gradient(90deg,color-mix(in srgb,var(--ready) 14%,transparent),var(--stone-2) 60%);border-color:color-mix(in srgb,var(--ready) 32%,var(--stone))}
.crashn.ok .boom{background:color-mix(in srgb,var(--ready) 18%,transparent);color:var(--ready)}
/* ---------- 3.1: backgrounds, customisation, cards ---------- */
:root{zoom:var(--ui-zoom,1);--gdir:180deg;--gpos:50% -12%}
:root[data-dir="corner"]{--gdir:150deg;--gpos:0% 0%}
:root[data-dir="side"]{--gdir:90deg;--gpos:-8% 45%}
:root[data-dir="bottom"]{--gdir:0deg;--gpos:50% 112%}
body,.ap-prev{background-color:var(--stone)}
:root[data-bg="gradient"] :is(body,.ap-prev){background-image:linear-gradient(var(--gdir),rgb(var(--acc) / calc(.46 * var(--bgk,.55))) 0%,rgb(var(--acc) / calc(.14 * var(--bgk,.55))) 38%,transparent 72%)}
:root[data-bg="vivid"] :is(body,.ap-prev){background-image:linear-gradient(var(--gdir),rgb(var(--acc) / calc(.9 * var(--bgk,.55))) 0%,rgb(var(--acc3) / calc(.5 * var(--bgk,.55))) 48%,rgb(var(--acc3) / calc(.16 * var(--bgk,.55))) 100%)}
:root[data-mode="light"][data-bg="vivid"] :is(body,.ap-prev){background-image:linear-gradient(var(--gdir),rgb(var(--acc2) / calc(.75 * var(--bgk,.55))) 0%,rgb(var(--acc2) / calc(.28 * var(--bgk,.55))) 50%,rgb(var(--acc2) / calc(.08 * var(--bgk,.55))) 100%)}
:root[data-bg="glow"] :is(body,.ap-prev){background-image:radial-gradient(1100px 720px at var(--gpos),rgb(var(--acc) / calc(.42 * var(--bgk,.55))),transparent 64%)}
/* 3.7.1: moving backgrounds */
:root[data-bg="aurora"] :is(body,.ap-prev){background-image:radial-gradient(60% 50% at 18% 0%,rgb(var(--acc) / calc(.55 * var(--bgk,.55))),transparent 70%),radial-gradient(55% 45% at 85% 10%,rgb(var(--acc3) / calc(.5 * var(--bgk,.55))),transparent 70%),radial-gradient(70% 50% at 50% 100%,rgb(var(--acc2) / calc(.22 * var(--bgk,.55))),transparent 70%)}
:root[data-bg="aurora"] body::before{content:"";position:fixed;inset:-25%;z-index:-1;pointer-events:none;
  background:radial-gradient(28% 22% at 30% 28%,rgb(var(--acc2) / calc(.5 * var(--bgk,.55))),transparent 70%),radial-gradient(26% 20% at 70% 22%,rgb(var(--acc3) / calc(.45 * var(--bgk,.55))),transparent 70%),radial-gradient(30% 24% at 50% 40%,rgb(var(--acc) / calc(.35 * var(--bgk,.55))),transparent 70%);
  filter:blur(30px);animation:aurora 26s ease-in-out infinite alternate}
@keyframes aurora{0%{transform:translate(-6%,-3%) rotate(-4deg) scale(1)}50%{transform:translate(5%,4%) rotate(5deg) scale(1.12)}100%{transform:translate(-2%,6%) rotate(-2deg) scale(.95)}}
:root[data-bg="stars"] :is(body,.ap-prev){background-image:radial-gradient(1000px 640px at var(--gpos),rgb(var(--acc) / calc(.42 * var(--bgk,.55))),transparent 66%),radial-gradient(900px 600px at 100% 100%,rgb(var(--acc3) / calc(.4 * var(--bgk,.55))),transparent 66%)}
:root[data-bg="stars"] body::before,:root[data-bg="stars"] body::after{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;
  background-image:radial-gradient(2.4px 2.4px at 12% 18%,rgb(var(--hi)),rgb(var(--hi) / 0)),radial-gradient(1.6px 1.6px at 38% 62%,rgb(var(--hi) / .85),rgb(var(--hi) / 0)),radial-gradient(2.8px 2.8px at 66% 30%,rgb(var(--hi)),rgb(var(--hi) / 0)),radial-gradient(1.6px 1.6px at 84% 74%,rgb(var(--hi) / .8),rgb(var(--hi) / 0)),radial-gradient(2.4px 2.4px at 52% 8%,rgb(var(--acc2)),rgb(var(--acc2) / 0)),radial-gradient(1.8px 1.8px at 24% 88%,rgb(var(--hi) / .85),rgb(var(--hi) / 0)),radial-gradient(2px 2px at 92% 40%,rgb(var(--acc2) / .9),rgb(var(--acc2) / 0)),radial-gradient(1.4px 1.4px at 5% 50%,rgb(var(--hi) / .8),rgb(var(--hi) / 0));
  filter:drop-shadow(0 0 3px rgb(var(--hi) / .6));
  background-size:300px 260px;animation:twinkle 5s ease-in-out infinite alternate}
:root[data-bg="stars"] body::after{background-size:520px 460px;background-position:130px 90px;animation-duration:7s;animation-delay:-3s}
@keyframes twinkle{0%{opacity:.35}100%{opacity:1}}
:root[data-bg="embers"] :is(body,.ap-prev){background-image:linear-gradient(var(--gdir),rgb(var(--acc) / calc(.7 * var(--bgk,.55))) 0%,rgb(var(--acc3) / calc(.35 * var(--bgk,.55))) 40%,transparent 80%)}
:root[data-bg="embers"] body::before,:root[data-bg="embers"] body::after{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;
  background-image:radial-gradient(3.5px 3.5px at 10% 20%,rgb(var(--acc2)),rgb(var(--acc2) / 0)),radial-gradient(2.5px 2.5px at 40% 70%,rgb(var(--acc2) / .95),rgb(var(--acc2) / 0)),radial-gradient(4px 4px at 70% 40%,rgb(var(--acc2)),rgb(var(--acc) / 0)),radial-gradient(2.5px 2.5px at 85% 85%,rgb(var(--acc2) / .9),rgb(var(--acc2) / 0)),radial-gradient(3px 3px at 25% 55%,rgb(var(--hi) / .7),rgb(var(--hi) / 0)),radial-gradient(3px 3px at 58% 12%,rgb(var(--acc2) / .9),rgb(var(--acc2) / 0));
  filter:drop-shadow(0 0 4px rgb(var(--acc2) / .9));
  background-size:260px 320px;animation:emberRise 14s linear infinite;-webkit-mask-image:linear-gradient(to top,#000,transparent 85%);mask-image:linear-gradient(to top,#000,transparent 85%)}
:root[data-bg="embers"] body::after{background-size:380px 460px;animation-duration:22s;background-position:90px 0}
:root[data-bg="embers"][data-dir="top"] body::before,:root[data-bg="embers"][data-dir="top"] body::after{-webkit-mask-image:linear-gradient(to top,#000 30%,transparent);mask-image:linear-gradient(to top,#000 30%,transparent)}
@keyframes emberRise{to{background-position-y:-920px}}
/* redstone: a glow that pulses like a signal, with dust rising */
:root[data-bg="pulse"] :is(body,.ap-prev){background-image:radial-gradient(1200px 700px at var(--gpos),rgb(var(--acc) / calc(.5 * var(--bgk,.55))),transparent 65%),linear-gradient(var(--gdir),rgb(var(--acc3) / calc(.6 * var(--bgk,.55))),transparent 70%)}
:root[data-bg="pulse"] body::before{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;background:radial-gradient(1000px 620px at var(--gpos),rgb(var(--acc2) / calc(.55 * var(--bgk,.55))),transparent 62%);animation:signal 2.2s ease-in-out infinite alternate}
@keyframes signal{0%{opacity:.15}100%{opacity:1}}
:root[data-bg="pulse"] body::after{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;
  background-image:radial-gradient(3px 3px at 15% 30%,rgb(var(--acc2)),rgb(var(--acc2) / 0)),radial-gradient(2.5px 2.5px at 45% 75%,rgb(var(--acc2) / .9),rgb(var(--acc2) / 0)),radial-gradient(3.5px 3.5px at 75% 45%,rgb(var(--acc2)),rgb(var(--acc2) / 0)),radial-gradient(2.5px 2.5px at 90% 85%,rgb(var(--acc2) / .8),rgb(var(--acc2) / 0));
  background-size:300px 360px;filter:drop-shadow(0 0 5px rgb(var(--acc) / .9));animation:emberRise 16s linear infinite;-webkit-mask-image:linear-gradient(to top,#000,transparent 85%);mask-image:linear-gradient(to top,#000,transparent 85%)}
/* the blocky font */
@font-face{font-family:"ModHub Blocks";src:url(data:font/ttf;base64,AAEAAAAKAIAAAwAgT1MvMgiE7LEAAAEoAAAAYGNtYXDRF1AgAAADMAAAAOJnbHlmqtw/iAAABOwAADYIaGVhZGFvQtQAAACsAAAANmhoZWEF3gHIAAAA5AAAACRobXR419IUHgAAAYgAAAGmbG9jYSjlG6YAAAQUAAAA1m1heHAAgABWAAABCAAAACBuYW1lsykkGwAAOvQAAABycG9zdGOq7dkAADtoAAAENgABAAAAAQAAnfXgaV8PPPUAAwPoAAAAAAAAAAAAAAAAAAAAAAAy/zgCJgK8AAAAAwACAAAAAAAAAAEAAAOE/tQAAAJYADIAMgImAAEAAAAAAAAAAAAAAAAAAABpAAEAAABqAFQAFQAAAAAAAgAAAAAAAAAAAAAAAAAAAAAAAwIOAZAABQAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACAAAABAADAAAAAAAAAAAAAPz8/PwAAACAnEwOE/tQAAAOEASwAAAAAAAAAAAH0ArwAAAAgAAAB9AAAAZAAAAJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAZAAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADIB9AAyAlgAMgJYADIB9AAyAlgAMgJYADIAyAAyAfQAMgH0ADIBkAAyAlgAMgJYADICWAAyAlgAMgJYADIB9AAyAlgAMgH0ADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAZAAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADICWAAyAMgAMgJYADIAyAAyASwAMgDIADIBLAAyAMgAMgGQADIB9AAyAlgAMgH0ADICWAAyAlgAMgJYADIBkAAyAZAAMgGQADIBkAAyAfQAMgH0ADIB9AAyAfQAMgJYADICWAAyAlgAMgJYADICWAAyAlgAMgJYADIBLAAyAMgAMgJYADIAyAAyAMgAMgGQADIBkAAyAfQAMgJYADICWAAyAfQAMgJYADIAMgAAAAAAAgAAAAMAAAAUAAMAAQAAABQABADOAAAAHgAQAAMADgAvADkAQABaAGAAegB+IBQgGSAdICIgJiYFJxP//wAAACAAMAA6AEEAWwBhAHsgEyAYIBwgIiAmJgUnE///AAAABgAA/8EAAP+7AADgUQAA4EbgReBA2mPZVgABAB4AAAA6AAAARAAAAEwAAABQAAAAAAAAAAAAAAAAAAEAQABHAFgAXwBWAFcARgBOAE8AWgBJAEMASABCAEwARABFAFQASgBVAEEAWQBQAE0AUQBbAEsAXQBSAF4AUwBcAGEAYAAAAAAAAAAAAGcA1gEiAYkB6QI3ApwC/wM+A4QD1wQWBH4E4QU/BZQF9gZcBq0G7QdHB5cH/whOCIwI3QkqCYUJuQoVCmIKogsGC1kLgQvDDAoMOwyRDNkNIA17DdYOBw5NDowO1A8ND1UPjQ/pEC8QmRDUESIRcxHDEh8SeRK4ExkTcxObE9IT3RP0FAYUIxQ1FFEUaxSgFM0U6xUZFUQVcBWcFdwWHBZSFogWtBbgFzQXihf3GGgYxBjmGQcZGBlLGacZuRnLGecaAxodGjsaUBqSGuEbBAAAABIAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AEMARwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVlmRkZP5wZAEsZP4MZAEsZP4MZGRkZGT+DGQBLGT+DGQBLGT+DGQBLGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAAFAAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AQwBHAEsATwAAEzUzFTE1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTE1MxUyZGRkZP5wZAEsZP4MZAEsZP4MZGRkZP5wZAEsZP4MZAEsZP4MZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAADQAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMAABM1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFQc1MxUHNTMVBzUzFSE1MxUFNTMVMTUzFTE1MxWWZGRk/nBkASxk/gxkZGRkZGRkASxk/nBkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAASADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAEcAABM1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMTUzFTJkZGRk/nBkASxk/gxkASxk/gxkASxk/gxkASxk/gxkASxk/gxkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAABIAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AEMARwAAEzUzFTE1MxUxNTMVMTUzFTE1MxUFNTMVBzUzFQc1MxUxNTMVMTUzFTE1MxUFNTMVBzUzFQc1MxUxNTMVMTUzFTE1MxUxNTMVMmRkZGRk/gxkZGRkZGRkZP5wZGRkZGRkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAAA4AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAABM1MxUxNTMVMTUzFTE1MxUxNTMVBTUzFQc1MxUHNTMVMTUzFTE1MxUxNTMVBTUzFQc1MxUHNTMVMmRkZGRk/gxkZGRkZGRkZP5wZGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAABIAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AEMARwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVBzUzFTM1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxUxNTMVlmRkZP5wZAEsZP4MZGRkZGRkZP4MZAEsZP4MZAEsZP5wZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAARADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAAATNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFTJkASxk/gxkASxk/gxkASxk/gxkZGRkZP4MZAEsZP4MZAEsZP4MZAEsZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAALADIAAAFeArwAAwAHAAsADwATABcAGwAfACMAJwArAAATNTMVMTUzFTE1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUxNTMVMTUzFTJkZGTIZGRkZGRkZGRkyGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAMADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AABM1MxUxNTMVMTUzFQc1MxUHNTMVBzUzFQU1MxUzNTMVBTUzFTM1MxUFNTMVMTUzFfpkZGTIZGRkZGT+cGTIZP5wZMhk/tRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAA4AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAABM1MxUhNTMVBTUzFTM1MxUFNTMVMzUzFQU1MxUxNTMVBzUzFTM1MxUFNTMVMzUzFQU1MxUhNTMVMmQBLGT+DGTIZP5wZGRk/tRkZMhkZGT+1GTIZP5wZAEsZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAALADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAAATNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUHNTMVMTUzFTE1MxUxNTMVMTUzFTJkZGRkZGRkZGRkZGRkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAASADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAEcAABM1MxUhNTMVBTUzFTE1MxUzNTMVMTUzFQU1MxUzNTMVMzUzFQU1MxUzNTMVMzUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFTJkASxk/gxkZGRkZP4MZGRkZGT+DGRkZGRk/gxkASxk/gxkASxk/gxkASxkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAEQAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AQwAAEzUzFSE1MxUFNTMVMTUzFTM1MxUFNTMVMzUzFTM1MxUFNTMVMzUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUyZAEsZP4MZGTIZP4MZGRkZGT+DGTIZGT+DGQBLGT+DGQBLGT+DGQBLGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAEAAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AABM1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxWWZGRk/nBkASxk/gxkASxk/gxkASxk/gxkASxk/gxkASxk/nBkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAPADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAABM1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMTUzFQU1MxUHNTMVBzUzFTJkZGRk/nBkASxk/gxkASxk/gxkZGRk/nBkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkABEAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AEMAABM1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUzNTMVMzUzFQU1MxUzNTMVBTUzFTE1MxUzNTMVlmRkZP5wZAEsZP4MZAEsZP4MZAEsZP4MZGRkZGT+DGTIZP7UZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAASADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAEcAABM1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMTUzFQU1MxUzNTMVBTUzFTM1MxUFNTMVITUzFTJkZGRk/nBkASxk/gxkASxk/gxkZGRk/nBkZGT+1GTIZP5wZAEsZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAPADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAABM1MxUxNTMVMTUzFTE1MxUFNTMVBzUzFRU1MxUxNTMVMTUzFRU1MxUHNTMVBTUzFTE1MxUxNTMVMTUzFZZkZGRk/gxkZGRkZGRkZGT+DGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAALADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAAATNTMVMTUzFTE1MxUxNTMVMTUzFQU1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFTJkZGRkZP7UZGRkZGRkZGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAAA8AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwAAEzUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMmQBLGT+DGQBLGT+DGQBLGT+DGQBLGT+DGQBLGT+DGQBLGT+cGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAA0AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzAAATNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTM1MxUHNTMVMmQBLGT+DGQBLGT+DGQBLGT+DGQBLGT+DGQBLGT+cGRkZMhkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAASADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAEcAABM1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUzNTMVMzUzFQU1MxUzNTMVMzUzFQU1MxUxNTMVMzUzFTE1MxUFNTMVITUzFTJkASxk/gxkASxk/gxkASxk/gxkZGRkZP4MZGRkZGT+DGRkZGRk/gxkASxkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQADQAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMAABM1MxUhNTMVBTUzFSE1MxUFNTMVMzUzFQc1MxUHNTMVMzUzFQU1MxUhNTMVBTUzFSE1MxUyZAEsZP4MZAEsZP5wZGRkyGTIZGRk/nBkASxk/gxkASxkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAKADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwAAEzUzFSE1MxUFNTMVITUzFQU1MxUzNTMVBzUzFQc1MxUHNTMVBzUzFTJkASxk/gxkASxk/nBkZGTIZGRkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQADwAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AAATNTMVMTUzFTE1MxUxNTMVMTUzFQc1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFTE1MxUxNTMVMTUzFTE1MxUyZGRkZGRkZMhkyGTIZMhkZGRkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQADgAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwAAEzUzFTE1MxUxNTMVFTUzFQU1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTE1MxWWZGRkZP5wZGRkZP4MZAEsZP5wZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAABAAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AAATNTMVBzUzFQc1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxUxNTMVMmRkZGRkZGRk/nBkASxk/gxkASxk/gxkASxk/gxkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAACQAyAAABwgH0AAMABwALAA8AEwAXABsAHwAjAAATNTMVMTUzFTE1MxUFNTMVBzUzFQc1MxUVNTMVMTUzFTE1MxWWZGRk/nBkZGRkZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAQADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwAAATUzFQc1MxUFNTMVMTUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMTUzFQHCZGRk/nBkZGRk/gxkASxk/gxkASxk/gxkASxk/nBkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAADgAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxUxNTMVMTUzFQU1MxUVNTMVMTUzFTE1MxWWZGRk/nBkASxk/gxkZGRkZP4MZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAAAsAMgAAAcICvAADAAcACwAPABMAFwAbAB8AIwAnACsAABM1MxUxNTMVBTUzFQc1MxUxNTMVMTUzFTE1MxUFNTMVBzUzFQc1MxUHNTMV+mRk/tRkyGRkZGT+1GRkZGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAEgAy/zgCJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AQwBHAAATNTMVMTUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMTUzFQc1MxUFNTMVMTUzFTE1MxWWZGRkZP4MZAEsZP4MZAEsZP4MZAEsZP5wZGRkZGRk/nBkZGQBkGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAOADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3AAATNTMVBzUzFQc1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFTJkZGRkZGRkZP5wZAEsZP4MZAEsZP4MZAEsZP4MZAEsZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAABgAyAAAAlgK8AAMABwALAA8AEwAXAAATNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUyZGRkZGRkZGRkZGQCWGRkyGRkZGRkZGRkZGRkZGRkAAALADL/OAHCArwAAwAHAAsADwATABcAGwAfACMAJwArAAABNTMVBzUzFTE1MxUHNTMVBzUzFQc1MxUHNTMVBTUzFTM1MxUFNTMVMTUzFQFeZMhkZGRkZGRkZGRk/nBkyGT+1GRkAlhkZMhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAMADIAAAHCArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AABM1MxUHNTMVBzUzFTM1MxUFNTMVMzUzFQU1MxUxNTMVBzUzFTM1MxUFNTMVMzUzFTJkZGRkZMhk/nBkZGT+1GRkyGRkZP7UZMhkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQACAAyAAABXgK8AAMABwALAA8AEwAXABsAHwAAEzUzFTE1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFRU1MxUyZGRkZGRkZGRkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAPADIAAAImAfQAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAABM1MxUxNTMVMzUzFQU1MxUzNTMVMzUzFQU1MxUzNTMVMzUzFQU1MxUzNTMVMzUzFQU1MxUzNTMVMzUzFTJkZGRk/nBkZGRkZP4MZGRkZGT+DGRkZGRk/gxkZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAADAAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvAAATNTMVMTUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUyZGRkZP5wZAEsZP4MZAEsZP4MZAEsZP4MZAEsZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAADAAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvAAATNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxWWZGRk/nBkASxk/gxkASxk/gxkASxk/nBkZGQBkGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAABAAMv84AiYB9AADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AAATNTMVMTUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVMTUzFQU1MxUHNTMVMmRkZGT+cGQBLGT+DGQBLGT+DGQBLGT+DGRkZGT+cGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAEAAy/zgCJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AABM1MxUxNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxUxNTMVBzUzFQc1MxWWZGRkZP4MZAEsZP4MZAEsZP4MZAEsZP5wZGRkZGRkZGQBkGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAIADIAAAHCAfQAAwAHAAsADwATABcAGwAfAAATNTMVMzUzFTE1MxUFNTMVMTUzFQc1MxUHNTMVBzUzFTJkZGRk/nBkZMhkZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGQAAA0AMgAAAiYB9AADAAcACwAPABMAFwAbAB8AIwAnACsALwAzAAATNTMVMTUzFTE1MxUxNTMVBTUzFRU1MxUxNTMVMTUzFRU1MxUFNTMVMTUzFTE1MxUxNTMVlmRkZGT+DGRkZGRk/gxkZGRkAZBkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQACwAyAAABwgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAAEzUzFQc1MxUHNTMVMTUzFTE1MxUxNTMVBTUzFQc1MxUHNTMVFTUzFTE1MxWWZGRkyGRkZGT+1GRkZGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQADAAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvAAATNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTE1MxUyZAEsZP4MZAEsZP4MZAEsZP4MZAEsZP5wZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAACQAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjAAATNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMzUzFQc1MxUyZAEsZP4MZAEsZP4MZAEsZP5wZGRkyGQBkGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQADAAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvAAATNTMVITUzFQU1MxUhNTMVBTUzFTM1MxUzNTMVBTUzFTM1MxUzNTMVBTUzFTM1MxUyZAEsZP4MZAEsZP4MZGRkZGT+DGRkZGRk/nBkZGQBkGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQACQAyAAACJgH0AAMABwALAA8AEwAXABsAHwAjAAATNTMVITUzFQU1MxUzNTMVBzUzFQc1MxUzNTMVBTUzFSE1MxUyZAEsZP5wZGRkyGTIZGRk/nBkASxkAZBkZGRkZGRkZGRkZGRkZGRkZGRkZGRkABAAMv84AiYB9AADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AAATNTMVITUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTE1MxUHNTMVBTUzFTE1MxUxNTMVMmQBLGT+DGQBLGT+DGQBLGT+DGQBLGT+cGRkZGRkZP5wZGRkAZBkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAANADIAAAImAfQAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwAAEzUzFTE1MxUxNTMVMTUzFTE1MxUHNTMVBzUzFQc1MxUHNTMVMTUzFTE1MxUxNTMVMTUzFTJkZGRkZMhkyGTIZMhkZGRkZAGQZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkABMAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AEMARwBLAAATNTMVMTUzFTE1MxUFNTMVITUzFQU1MxUzNTMVMTUzFQU1MxUzNTMVMzUzFQU1MxUxNTMVMzUzFQU1MxUhNTMVBTUzFTE1MxUxNTMVlmRkZP5wZAEsZP4MZMhkZP4MZGRkZGT+DGRkyGT+DGQBLGT+cGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQACgAyAAABXgK8AAMABwALAA8AEwAXABsAHwAjACcAABM1MxUHNTMVMTUzFQc1MxUHNTMVBzUzFQc1MxUHNTMVMTUzFTE1MxWWZMhkZGRkZGRkZGRkyGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAAA4AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAABM1MxUxNTMVMTUzFQU1MxUhNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUxNTMVMTUzFTE1MxUxNTMVlmRkZP5wZAEsZGRkyGTIZMhkyGRkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAA8AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwAAEzUzFTE1MxUxNTMVMTUzFRU1MxUHNTMVBTUzFTE1MxUxNTMVFTUzFQc1MxUFNTMVMTUzFTE1MxUxNTMVMmRkZGRkZGT+cGRkZGRkZP4MZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAA4AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAAAE1MxUHNTMVMTUzFQU1MxUzNTMVBTUzFTM1MxUFNTMVMTUzFTE1MxUxNTMVMTUzFQc1MxUHNTMVAV5kyGRk/tRkZGT+cGTIZP5wZGRkZGTIZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAARADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAAATNTMVMTUzFTE1MxUxNTMVMTUzFQU1MxUHNTMVMTUzFTE1MxUxNTMVFTUzFQc1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTJkZGRkZP4MZGRkZGRkZGRk/gxkASxk/nBkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAEAAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AABM1MxUxNTMVMTUzFQU1MxUHNTMVBzUzFTE1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxWWZGRk/nBkZGRkZGRkZP5wZAEsZP4MZAEsZP5wZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAACwAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAAEzUzFTE1MxUxNTMVMTUzFTE1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUyZGRkZGRkZMhkyGRkZGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQAEQAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AQwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFQU1MxUhNTMVBTUzFSE1MxUFNTMVMTUzFTE1MxWWZGRk/nBkASxk/gxkASxk/nBkZGT+cGQBLGT+DGQBLGT+cGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAQADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVITUzFQU1MxUxNTMVMTUzFTE1MxUHNTMVBzUzFQU1MxUxNTMVMTUzFZZkZGT+cGQBLGT+DGQBLGT+cGRkZGRkZGRk/nBkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAGADIAAACWArwAAwAHAAsADwATABcAABM1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFTJkZGRkZGRkZGRkZAJYZGRkZGRkZGRkZGRkZGTIZGQAAAkAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUHNTMVBzUzFQc1MxUHNTMVlmRkZP5wZAEsZGRkyGTIZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZMhkZAAAAQAyAAAAlgBkAAMAADM1MxUyZGRkAAMAMv+cAPoAyAADAAcACwAANzUzFQc1MxUHNTMVlmRkZMhkZGRkZGRkZGRkAAACADIAAACWAlgAAwAHAAATNTMVAzUzFTJkZGQB9GRk/gxkZAAEADL/nAD6AlgAAwAHAAsADwAAEzUzFQM1MxUHNTMVBzUzFZZkZGRkZMhkAfRkZP5wZGRkZGRkZGQAAgAyAfQAlgK8AAMABwAAEzUzFQc1MxUyZGRkAlhkZGRkZAAABAAyAfQBXgK8AAMABwALAA8AABM1MxUzNTMVBTUzFTM1MxUyZGRk/tRkZGQCWGRkZGRkZGRkZAAEADIBLAHCAZAAAwAHAAsADwAAEzUzFTE1MxUxNTMVMTUzFTJkZGRkASxkZGRkZGRkZAAACQAyAGQCJgJYAAMABwALAA8AEwAXABsAHwAjAAATNTMVBzUzFQU1MxUxNTMVMTUzFTE1MxUxNTMVBTUzFQc1MxX6ZGRk/tRkZGRkZP7UZGRkAfRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAgAMgDIAcIB9AADAAcACwAPABMAFwAbAB8AABM1MxUxNTMVMTUzFTE1MxUFNTMVMTUzFTE1MxUxNTMVMmRkZGT+cGRkZGQBkGRkZGRkZGRkyGRkZGRkZGRkAAUAMv+cAiYAAAADAAcACwAPABMAABc1MxUxNTMVMTUzFTE1MxUxNTMVMmRkZGRkZGRkZGRkZGRkZGQAAAcAMgAAAiYCvAADAAcACwAPABMAFwAbAAABNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUHNTMVAcJkyGRkZMhkyGRkZMhkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZAAABwAyAAACJgK8AAMABwALAA8AEwAXABsAABM1MxUVNTMVBzUzFRU1MxUVNTMVBzUzFRU1MxUyZGRkZGRkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZAAHADIAAAFeArwAAwAHAAsADwATABcAGwAAEzUzFQc1MxUHNTMVBzUzFQc1MxUVNTMVFTUzFfpkyGTIZGRkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGQABwAyAAABXgK8AAMABwALAA8AEwAXABsAABM1MxUVNTMVFTUzFQc1MxUHNTMVBzUzFQc1MxUyZGRkZGRkZMhkyGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkAAsAMgAAAV4CvAADAAcACwAPABMAFwAbAB8AIwAnACsAABM1MxUxNTMVMTUzFQU1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFTE1MxUxNTMVMmRkZP7UZGRkZGRkZGRkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAACwAyAAABXgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAAEzUzFTE1MxUxNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUFNTMVMTUzFTE1MxUyZGRkZGRkZGRkZGRkZP7UZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAJADIAAAHCArwAAwAHAAsADwATABcAGwAfACMAABM1MxUxNTMVBTUzFQc1MxUHNTMVFTUzFQc1MxUVNTMVMTUzFfpkZP7UZGRkyGRkZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAJADIAAAHCArwAAwAHAAsADwATABcAGwAfACMAABM1MxUxNTMVFTUzFQc1MxUVNTMVBzUzFQc1MxUFNTMVMTUzFTJkZGRkZGTIZGRk/tRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAAHADIAAAHCArwAAwAHAAsADwATABcAGwAAATUzFQc1MxUHNTMVBzUzFRU1MxUVNTMVFTUzFQFeZMhkyGTIZGRkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGQABwAyAAABwgK8AAMABwALAA8AEwAXABsAABM1MxUVNTMVFTUzFRU1MxUHNTMVBzUzFQc1MxUyZGRkZMhkyGTIZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGQAAA8AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwAAEzUzFTE1MxUzNTMVBTUzFTE1MxUzNTMVBzUzFQc1MxUHNTMVBzUzFTM1MxUxNTMVBTUzFTM1MxUxNTMVMmRkyGT+DGRkZGRkZMhkyGRkZGRkZP4MZMhkZAJYZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAA8AMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwAAEzUzFTE1MxUFNTMVMzUzFQU1MxUzNTMVBzUzFQc1MxUzNTMVMzUzFQU1MxUzNTMVBTUzFTE1MxUzNTMVlmRk/tRkyGT+cGRkZMhkyGRkZGRk/gxkyGT+1GRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAUADIAAAImArwAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAEcASwBPAAATNTMVMzUzFQU1MxUzNTMVBTUzFTE1MxUxNTMVMTUzFTE1MxUFNTMVMzUzFQU1MxUxNTMVMTUzFTE1MxUxNTMVBTUzFTM1MxUFNTMVMzUzFZZkZGT+1GRkZP5wZGRkZGT+cGRkZP5wZGRkZGT+cGRkZP7UZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkABUAMgAAAiYCvAADAAcACwAPABMAFwAbAB8AIwAnACsALwAzADcAOwA/AEMARwBLAE8AUwAAEzUzFTE1MxUxNTMVBTUzFSE1MxUFNTMVMzUzFTE1MxUxNTMVBTUzFTM1MxUzNTMVBTUzFTM1MxUxNTMVMTUzFQU1MxUVNTMVMTUzFTE1MxUxNTMVlmRkZP5wZAEsZP4MZGRkZGT+DGRkZGRk/gxkZGRkZP4MZGRkZGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAARADIAZAImAlgAAwAHAAsADwATABcAGwAfACMAJwArAC8AMwA3ADsAPwBDAAATNTMVMzUzFTM1MxUFNTMVMTUzFTE1MxUFNTMVMTUzFTE1MxUxNTMVMTUzFQU1MxUxNTMVMTUzFQU1MxUzNTMVMzUzFTJkZGRkZP5wZGRk/nBkZGRkZP5wZGRk/nBkZGRkZAH0ZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQABQAyAZACJgK8AAMABwALAA8AEwAAEzUzFQc1MxUzNTMVBTUzFSE1MxX6ZMhkZGT+cGQBLGQCWGRkZGRkZGRkZGRkZAAFADIBLAImAfQAAwAHAAsADwATAAATNTMVMzUzFQU1MxUzNTMVMTUzFZZkyGT+DGRkZGQBkGRkZGRkZGRkZGRkAAACADIB9AD6ArwAAwAHAAATNTMVFTUzFTJkZAJYZGRkZGQACAAy/5wAlgK8AAMABwALAA8AEwAXABsAHwAAEzUzFQc1MxUHNTMVBzUzFQc1MxUHNTMVBzUzFQc1MxUyZGRkZGRkZGRkZGRkZGRkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAAEQAyAAACJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwA7AD8AQwAAEzUzFQc1MxUxNTMVMTUzFTE1MxUFNTMVMzUzFQc1MxUxNTMVMTUzFQc1MxUzNTMVBTUzFTE1MxUxNTMVMTUzFQc1MxX6ZMhkZGRk/gxkZGTIZGRkyGRkZP4MZGRkZMhkAlhkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkAAIAMgH0AJYCvAADAAcAABM1MxUHNTMVMmRkZAJYZGRkZGQAAAIAMgH0AJYCvAADAAcAABM1MxUHNTMVMmRkZAJYZGRkZGQAAAQAMgH0AV4CvAADAAcACwAPAAATNTMVMzUzFQU1MxUzNTMVMmRkZP7UZGRkAlhkZGRkZGRkZGQABAAyAfQBXgK8AAMABwALAA8AABM1MxUzNTMVBTUzFTM1MxUyZGRk/tRkZGQCWGRkZGRkZGRkZAAEADIBLAHCAZAAAwAHAAsADwAAEzUzFTE1MxUxNTMVMTUzFTJkZGRkASxkZGRkZGRkZAAABQAyASwCJgGQAAMABwALAA8AEwAAEzUzFTE1MxUxNTMVMTUzFTE1MxUyZGRkZGQBLGRkZGRkZGRkZGQAAwAyAAACJgBkAAMABwALAAAzNTMVMzUzFTM1MxUyZGRkZGRkZGRkZGQADAAyAGQBwgH0AAMABwALAA8AEwAXABsAHwAjACcAKwAvAAATNTMVMTUzFQU1MxUxNTMVMTUzFTE1MxUFNTMVMTUzFTE1MxUxNTMVBTUzFTE1MxWWZGT+1GRkZGT+cGRkZGT+1GRkAZBkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGQADgAyAGQCJgK8AAMABwALAA8AEwAXABsAHwAjACcAKwAvADMANwAAEzUzFQc1MxUFNTMVMTUzFTE1MxUxNTMVMTUzFQU1MxUxNTMVMTUzFQU1MxUzNTMVBTUzFSE1MxX6ZGRk/tRkZGRkZP5wZGRk/tRkZGT+cGQBLGQCWGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZGRkZAAFADIAyAImAlgAAwAHAAsADwATAAABNTMVBzUzFQU1MxUzNTMVBzUzFQHCZMhk/nBkZGTIZAH0ZGRkZGRkZGRkZGRkZAAAAAAEADYAAQAAAAAAAQANAAAAAQAAAAAAAgAHAA0AAwABBAkAAQAaABQAAwABBAkAAgAOAC5Nb2RIdWIgQmxvY2tzUmVndWxhcgBNAG8AZABIAHUAYgAgAEIAbABvAGMAawBzAFIAZQBnAHUAbABhAHIAAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAGoAAAADAQIBAwEEAQUBBgEHAQgBCQEKAQsBDAENAQ4BDwEQAREBEgETARQBFQEWARcBGAEZARoBGwEcAR0BHgEfASABIQEiASMBJAElASYBJwEoASkBKgErASwBLQEuAS8BMAExATIBMwE0ATUBNgE3ATgBOQE6ATsBPAE9AT4BPwFAAUEBQgFDAUQBRQFGAUcBSAFJAUoBSwFMAU0BTgFPAVABUQFSAVMBVAFVAVYBVwFYAVkBWgFbAVwBXQFeAV8BYAFhAWIBYwFkAWUBZgFnAWgBaQd1bmkwMDQxB3VuaTAwNDIHdW5pMDA0Mwd1bmkwMDQ0B3VuaTAwNDUHdW5pMDA0Ngd1bmkwMDQ3B3VuaTAwNDgHdW5pMDA0OQd1bmkwMDRBB3VuaTAwNEIHdW5pMDA0Qwd1bmkwMDREB3VuaTAwNEUHdW5pMDA0Rgd1bmkwMDUwB3VuaTAwNTEHdW5pMDA1Mgd1bmkwMDUzB3VuaTAwNTQHdW5pMDA1NQd1bmkwMDU2B3VuaTAwNTcHdW5pMDA1OAd1bmkwMDU5B3VuaTAwNUEHdW5pMDA2MQd1bmkwMDYyB3VuaTAwNjMHdW5pMDA2NAd1bmkwMDY1B3VuaTAwNjYHdW5pMDA2Nwd1bmkwMDY4B3VuaTAwNjkHdW5pMDA2QQd1bmkwMDZCB3VuaTAwNkMHdW5pMDA2RAd1bmkwMDZFB3VuaTAwNkYHdW5pMDA3MAd1bmkwMDcxB3VuaTAwNzIHdW5pMDA3Mwd1bmkwMDc0B3VuaTAwNzUHdW5pMDA3Ngd1bmkwMDc3B3VuaTAwNzgHdW5pMDA3OQd1bmkwMDdBB3VuaTAwMzAHdW5pMDAzMQd1bmkwMDMyB3VuaTAwMzMHdW5pMDAzNAd1bmkwMDM1B3VuaTAwMzYHdW5pMDAzNwd1bmkwMDM4B3VuaTAwMzkHdW5pMDAyMQd1bmkwMDNGB3VuaTAwMkUHdW5pMDAyQwd1bmkwMDNBB3VuaTAwM0IHdW5pMDAyNwd1bmkwMDIyB3VuaTAwMkQHdW5pMDAyQgd1bmkwMDNEB3VuaTAwNUYHdW5pMDAyRgd1bmkwMDVDB3VuaTAwMjgHdW5pMDAyOQd1bmkwMDVCB3VuaTAwNUQHdW5pMDA3Qgd1bmkwMDdEB3VuaTAwM0MHdW5pMDAzRQd1bmkwMDI1B3VuaTAwMjYHdW5pMDAyMwd1bmkwMDQwB3VuaTAwMkEHdW5pMDA1RQd1bmkwMDdFB3VuaTAwNjAHdW5pMDA3Qwd1bmkwMDI0B3VuaTIwMTkHdW5pMjAxOAd1bmkyMDFDB3VuaTIwMUQHdW5pMjAxMwd1bmkyMDE0B3VuaTIwMjYHdW5pMjAyMgd1bmkyNjA1B3VuaTI3MTMAAA==) format("truetype");font-display:block}
:root[data-font="pixel"]{--display:"ModHub Blocks",ui-monospace,monospace}
:root[data-font="pixel"] :is(h1,h2,h3,.brand,.nav,.btn,.ttile b,.page-h,.sec-h,.res .t,.dcard b,.inst b,.modal h2,.modal h3,.kbd,.seg button,.pill,.toast){font-family:"ModHub Blocks",ui-monospace,monospace;font-weight:400;font-synthesis:none;letter-spacing:.02em}
:root[data-font="pixel"] :is(h1,h2,.brand,.page-h){text-shadow:.09em .09em 0 rgb(var(--acc3) / .75)}
:root[data-font="pixel"] .btn.go{text-shadow:.08em .08em 0 rgb(0 0 0 / .35)}
:root[data-font="mono"]{--display:ui-monospace,"Cascadia Mono","SF Mono",Consolas,monospace;--body:ui-monospace,"Cascadia Mono","SF Mono",Consolas,monospace}
:root[data-font="mono"] body::after{content:"";position:fixed;inset:0;z-index:2147483000;pointer-events:none;background:repeating-linear-gradient(rgb(0 0 0 / .07) 0 1px,transparent 1px 3px)}
/* easter-egg effects */
.fx{position:fixed;inset:0;pointer-events:none;z-index:2147483100;overflow:hidden}
.fx i{position:absolute;top:-30px;width:var(--w,10px);height:var(--w,10px);border-radius:2px;background:var(--c);animation:fall var(--t,2.6s) cubic-bezier(.3,.1,.6,1) forwards;animation-delay:var(--d,0s)}
@keyframes fall{to{transform:translate(var(--x,0),110vh) rotate(var(--r,540deg))}}
.fx.rain i{width:2px;height:16px;border-radius:0;background:rgb(130 170 255 / .55);animation:drop .7s linear infinite;animation-delay:var(--d)}
.fx.snow i{width:5px;height:5px;border-radius:1px;background:rgb(255 255 255 / .85);animation:drop var(--t,7s) linear infinite;animation-delay:var(--d)}
@keyframes drop{from{transform:translateY(-20px)}to{transform:translate(var(--x,0),105vh)}}
.brand.twirl .mark{animation:bspin .9s cubic-bezier(.3,1.4,.5,1)}
@keyframes bspin{to{transform:rotate(1turn) scale(1)}}
.ttile.secret small::before{content:"\2605 ";}
.ttile[data-preset="redstone"] b{font-family:"ModHub Blocks",monospace;font-weight:400;font-synthesis:none;letter-spacing:.03em}
.secret-count{margin:12px 2px 0;font-size:13px;color:var(--muted)}
.app{min-height:calc(100vh / var(--ui-zoom,1))}
.side{height:calc(100vh / var(--ui-zoom,1))}
.modal{max-height:calc(92vh / var(--ui-zoom,1))}
.modpage{max-height:min(calc(88vh / var(--ui-zoom,1)),980px)}
:root[data-side="glass"] .app{background:none}
:root[data-side="glass"] .side{background:rgb(var(--deep-rgb) / .5);backdrop-filter:blur(20px) saturate(150%);-webkit-backdrop-filter:blur(20px) saturate(150%);border-right:1px solid rgb(var(--hi) / .06)}
:root:not([data-bg="plain"]) :is(.results,.inst,.lopt,.dcard,.card,.empty,.starter,.banner,.mp-status){background-color:color-mix(in srgb,var(--stone-2) 80%,transparent)}
:root:not([data-bg="plain"]) .inv{background-color:color-mix(in srgb,var(--deep) 72%,transparent)}
:root:not([data-bg="plain"]) :is(input[type=text],input:not([type]),select,.seg){background-color:color-mix(in srgb,var(--deep) 78%,transparent)}
/* corners */
:root[data-radius="sharp"] :is(.btn,input,select,.seg,.seg button,.segpill,.res,.results,.inv,.lopt,.banner,.modal,.dcard,.inst,.empty,.card,.pal,.kpill,.lochip,.chip,.nav,#navPill,.starter,.toast,.wn-fab,.mp-status,.mp-gal img,.mp-banner,.dcard .shot,.slot,.ico,.live){border-radius:3px !important}
:root[data-radius="round"] :is(.btn,input,select,.seg,.seg button,.segpill,.kpill,.lochip,.chip,.wn-fab,.mp-status){border-radius:999px !important}
:root[data-radius="round"] :is(.res,.results,.inv,.lopt,.banner,.dcard,.inst,.empty,.card,.starter,.live){border-radius:22px !important}
:root[data-radius="round"] :is(.modal,.pal){border-radius:26px !important}
:root[data-radius="round"] :is(.nav,#navPill){border-radius:14px !important}
/* animations */
:root[data-motion="off"] *,:root[data-motion="off"] *::before,:root[data-motion="off"] *::after{animation:none !important;transition:none !important}
:root[data-motion="less"] :is(.rise,.dot-new,.wn-dot,.ping){animation:none !important}
:root[data-motion="less"] :is(.btn.go::after,.newver::after){display:none}
/* settings cards */
.settings{max-width:880px;gap:16px}
.settings > .card{padding:22px 24px;border:1px solid var(--line);border-radius:18px;background:var(--stone-2);display:grid;gap:16px;border-top:1px solid var(--line)}
.settings > section.card:first-child{padding-top:22px;border-top:1px solid var(--line)}
.card-h{display:flex;gap:14px;align-items:flex-start}
.card-h h3{margin:0 0 3px}
.card-h p{margin:0;color:var(--muted);font-size:13.5px;line-height:1.5}
.card-ico{width:38px;height:38px;border-radius:11px;flex:none;display:grid;place-items:center;background:var(--accent-tint);color:var(--accent-2)}
.card-ico svg{width:19px;height:19px}
details.card > summary.card-h{font:inherit;cursor:pointer;list-style:none}
details.card > summary.card-h::after{margin:12px 4px 0 auto}
details.card:not([open]){gap:0}
.ap-wrap{display:flex;gap:26px;flex-wrap:wrap;align-items:flex-start}
.ap-opts{flex:1 1 420px;display:grid;gap:14px;min-width:0}
.opt{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.opt-l{width:96px;flex:none;color:var(--muted);font-weight:600;font-size:13.5px}
.opt .seg button{height:30px;padding:0 11px;font-size:13.5px}
.range{display:flex;align-items:center;gap:12px;flex:1;max-width:330px}
.range input{flex:1;accent-color:var(--accent);height:auto;padding:0;border:0;background:none}
.range span{width:42px;color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}
.ap-side{flex:0 0 220px;display:grid;gap:10px;justify-items:center}
.ap-prev{width:220px;height:146px;border-radius:14px;border:1px solid var(--line);overflow:hidden;display:flex;box-shadow:0 18px 40px -24px rgb(0 0 0 / calc(.9 * var(--shk)))}
.pv-side{width:54px;padding:12px 8px;display:grid;gap:6px;align-content:start;background:rgb(var(--deep-rgb) / .55)}
:root[data-side="solid"] .pv-side{background:var(--deep)}
.pv-side i{height:7px;border-radius:3px;background:var(--stone-3)} .pv-side i.on{background:var(--accent)}
.pv-main{flex:1;padding:14px 12px;display:grid;gap:7px;align-content:start}
.pv-main b{height:11px;width:60%;border-radius:3px;background:var(--text);opacity:.85}
.pv-main s{height:6px;width:85%;border-radius:3px;background:var(--muted);opacity:.5}
.pv-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:4px}
.pv-cards u{height:34px;border-radius:6px;background:color-mix(in srgb,var(--stone-2) 80%,transparent);border:1px solid var(--line)}
.pv-main em{height:14px;width:46%;border-radius:4px;background:var(--accent);margin-top:4px}
.sw.custom i{background:conic-gradient(#ff4d4d,#ffb84d,#f7ff4d,#4dff88,#4dd2ff,#7a4dff,#ff4dd2,#ff4d4d)}
.sw.custom.on i{background:var(--sw)}
.sw input[type=color]{position:absolute;opacity:0;width:0;height:0;pointer-events:none}
.sw{position:relative}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none !important;transition:none !important}}

/* ================= 3.8: cleaner, fresher ================= */
main{padding:44px 56px 90px;max-width:1120px}
.page-h{margin-bottom:30px;align-items:flex-end}
h1{font-size:36px;letter-spacing:-.8px;margin-bottom:6px}
.lede{font-size:15px;color:var(--muted);max-width:56ch}
.side{padding:24px 14px 18px;gap:2px;border-right:1px solid rgb(var(--hi) / .05)}
.brand{padding:4px 10px 26px}
.nav{padding:9px 12px;font-size:14.5px;border-radius:10px}
#navPill{border-radius:10px;box-shadow:inset 0 0 0 1px rgb(var(--hi) / .06),0 8px 20px -12px rgb(0 0 0 / calc(.8 * var(--shk)))}
#navPill::before{content:"";position:absolute;left:0;top:9px;bottom:9px;width:3px;border-radius:0 3px 3px 0;background:var(--accent)}
.side .foot{gap:2px;padding:10px 0 0;border-top:1px solid rgb(var(--hi) / .05)}
.side .foot .help-btn{text-decoration:none;font-size:13.5px;color:var(--muted);padding:8px 12px;border-radius:8px;position:relative}
.side .foot .help-btn:hover{color:var(--text);background:rgb(var(--hi) / .04)}
.side .foot .help-btn svg{width:16px;height:16px;flex:none}
.wn-side .wn-dot{position:static;margin-left:auto;width:8px;height:8px;border:0}
.version{padding:6px 12px 0;margin:0}
:is(.results,.inst,.lopt,.dcard,.card,.empty,.starter,.mp-status,.scanbox){border-radius:16px;border-color:rgb(var(--hi) / .07)}
.card{padding:22px 24px}
.btn{border-radius:10px}
.banner{border-radius:14px}
.res{padding:14px 18px}
.empty{padding:44px 24px}
.group-h{margin-top:34px}
/* ================= 3.8: Fluid motion ================= */
:root[data-motion="fluid"] section.enter{animation:fluidIn .6s cubic-bezier(.2,.9,.2,1) both}
@keyframes fluidIn{from{opacity:0;transform:translateY(22px) scale(.985);filter:blur(6px)}}
:root[data-motion="fluid"] #navPill{transition:top .55s cubic-bezier(.34,1.45,.5,1),height .55s cubic-bezier(.34,1.45,.5,1)}
:root[data-motion="fluid"] .seg .segpill{transition:left .5s cubic-bezier(.34,1.45,.5,1),width .5s cubic-bezier(.34,1.45,.5,1),opacity .2s}
:root[data-motion="fluid"] main h1{transform-origin:left bottom;will-change:transform,opacity}
:root[data-motion="fluid"] .fl-pre{opacity:0;transform:translateY(26px) scale(.97)}
:root[data-motion="fluid"] .fl-in{opacity:1;transform:none;transition:opacity .7s cubic-bezier(.2,.9,.2,1),transform .8s cubic-bezier(.2,.9,.2,1);transition-delay:var(--fd,0ms)}
:root[data-motion="fluid"] .btn{transition:transform .35s cubic-bezier(.34,1.56,.64,1),background .2s,border-color .2s,box-shadow .25s}
:root[data-motion="fluid"] .btn:active{transform:scale(.95)}
:root[data-motion="fluid"] .app{transition:transform .55s cubic-bezier(.2,.9,.2,1),border-radius .55s,filter .55s;transform-origin:50% 0}
:root[data-motion="fluid"].sheet-open .app{transform:scale(.955) translateY(14px);border-radius:18px;overflow:hidden;filter:brightness(.8)}
:root[data-motion="fluid"] .scrim{background:rgb(0 0 0 / calc(.45 * var(--shk)));animation:fadeIn .35s ease}
:root[data-motion="fluid"] .scrim .modal{animation:sheetUp .55s cubic-bezier(.2,.95,.25,1.04) both;border-radius:20px}
@keyframes sheetUp{from{opacity:0;transform:translateY(70px) scale(.94)}}
:root[data-motion="fluid"] .ttile{transition:transform .45s cubic-bezier(.34,1.56,.64,1),box-shadow .3s}
:root[data-motion="fluid"] .ttile:active{transform:scale(.95)}

/* ================= 4.0: Home, mod updates, sharing ================= */
.home-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
.home-upd,.home-picks,.home-wide{grid-column:1 / -1}
@media (max-width:980px){.home-grid{grid-template-columns:minmax(0,1fr)}}
.home-grid .card{margin:0}
.hc-h{display:flex;align-items:center;gap:12px;margin-bottom:14px}
.hc-h h3{margin:0;font:750 17px/1.2 var(--display)}
.hc-h small{color:var(--muted);font-size:13px}
.hc-h .grow{flex:1;min-width:0}
.hc-h .n{font:800 13px/1 var(--body);color:var(--accent-ink);background:var(--accent);border-radius:10px;padding:4px 9px}
.hrow{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid rgb(var(--hi) / .06)}
.hrow:first-of-type{border-top:0}
.hrow .ico{width:34px;height:34px;border-radius:9px;flex:none}
.hrow .body{flex:1;min-width:0}
.hrow .t{font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hrow .s{color:var(--muted);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hrow .ver{font-size:12.5px;color:var(--muted);white-space:nowrap}
.hrow .ver b{color:var(--ready);font-weight:700}
.h-empty{color:var(--muted);font-size:14px;margin:4px 0 0}
.h-more{margin-top:12px;display:flex;gap:8px;flex-wrap:wrap}
.hpicks{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
.hpick{display:flex;align-items:center;gap:10px;padding:10px;border-radius:12px;background:rgb(var(--hi) / .03);border:1px solid rgb(var(--hi) / .05);cursor:pointer;text-align:left;color:inherit;font:inherit}
.hpick:hover{border-color:var(--accent-edge)}
.hpick .ico{width:38px;height:38px;border-radius:10px;flex:none}
.hpick .body{flex:1;min-width:0}
.hpick .t{font-weight:650;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hpick .s{color:var(--muted);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.live-ask{margin-bottom:18px}
/* updates window */
.um-inst{margin-top:18px}
.um-inst h4{display:flex;align-items:center;gap:10px;margin:0 0 6px;font:700 15px/1.2 var(--display)}
.um-inst h4 small{color:var(--muted);font:500 12.5px var(--body)}
.um-inst h4 .btn{margin-left:auto}
.um-mod{border-top:1px solid rgb(var(--hi) / .06);padding:10px 0}
.um-mod summary{display:flex;align-items:center;gap:10px;cursor:pointer;list-style:none}
.um-mod summary::-webkit-details-marker{display:none}
.um-mod .ico{width:30px;height:30px;border-radius:8px;flex:none}
.um-mod .t{flex:1;min-width:0;font-weight:650}
.um-mod .ver{font-size:12.5px;color:var(--muted)}
.um-mod .ver b{color:var(--ready)}
.um-log{margin:8px 0 2px 40px;font-size:13px;color:var(--muted);max-height:180px;overflow:auto;white-space:pre-wrap}
/* sharing */
.share-tabs{margin:6px 0 18px}
.share-h{margin:20px 0 4px;font:700 15px/1.2 var(--display)}
.share-code{display:flex;gap:10px;align-items:stretch}
.share-code textarea,#shareIn{flex:1;width:100%;font:12.5px/1.45 ui-monospace,Consolas,monospace;border-radius:10px;border:1px solid var(--edge);background:var(--deep);color:var(--text);padding:10px;resize:vertical;word-break:break-all}
.share-row{display:flex;gap:16px;align-items:center;justify-content:space-between;padding:12px 0;border-top:1px solid rgb(var(--hi) / .06)}
.share-row b{font-weight:650}
.share-row .help{margin:2px 0 0}
.share-mr{display:flex;gap:8px;margin-top:8px}
.share-mr select{min-width:0}
.sp-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px;margin:12px 0;max-height:240px;overflow:auto}
.sp-list .hrow{border:0;padding:6px 0}
.sp-mode{display:grid;gap:8px;margin:10px 0}
/* developer */
.dev-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:4px 0 14px}
.dev-stats > div{background:rgb(var(--hi) / .03);border:1px solid rgb(var(--hi) / .06);border-radius:12px;padding:14px}
.dev-n{display:block;font:800 26px/1.1 var(--display);font-variant-numeric:tabular-nums}
.dev-l{color:var(--muted);font-size:12.5px}
.dev-spark{display:flex;align-items:flex-end;gap:4px;height:54px;margin-bottom:8px}
.dev-spark i{flex:1;background:var(--accent);border-radius:3px 3px 0 0;min-height:2px;opacity:.8}
.dev-spark i.gap{background:rgb(var(--hi) / .1)}

/* ================= developer options ================= */
.dev-switches{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:6px 14px;margin:4px 0 6px;padding:12px 14px;border-radius:12px;background:rgb(var(--hi) / .03);border:1px solid rgb(var(--hi) / .06)}
.dev-switches label{display:flex;align-items:center;gap:8px;font-size:13.5px;cursor:pointer}
.dev-sec{margin-top:18px;padding-top:16px;border-top:1px solid rgb(var(--hi) / .06)}
.dev-sec h4{margin:0 0 4px;font:700 15px/1.2 var(--display);display:flex;align-items:center;gap:10px}
.dev-sec h4 .seg{margin-left:auto}
.dev-sec .help{margin:2px 0 10px}
.dev-table{width:100%;border-collapse:collapse;font-size:13.5px;font-variant-numeric:tabular-nums}
.dev-table th,.dev-table td{text-align:right;padding:6px 8px;border-bottom:1px solid rgb(var(--hi) / .06)}
.dev-table th:first-child,.dev-table td:first-child{text-align:left}
.dev-table th{color:var(--muted);font-weight:600}
.dev-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.dev-row select,.dev-row input{min-width:0}
.dev-out{white-space:pre-wrap;background:var(--deep);padding:12px 14px;border-radius:10px;font:12px/1.5 ui-monospace,Consolas,monospace;color:var(--muted);max-height:320px;overflow:auto;margin-top:10px}
.dev-form{display:grid;gap:8px}
.dev-form textarea{width:100%;border-radius:10px;border:1px solid var(--edge);background:var(--deep);color:var(--text);padding:10px;font:inherit;resize:vertical}
.dev-spark{height:64px}
.dev-labels{display:flex;justify-content:space-between;font-size:11.5px;color:var(--faint);margin-top:4px}
.notice{display:flex;align-items:center;gap:14px;padding:14px 18px;margin:0 0 22px;border-radius:14px;background:var(--accent-tint);border:1px solid var(--accent-edge)}
.notice .ni{width:30px;height:30px;border-radius:9px;display:grid;place-items:center;background:var(--accent);color:var(--accent-ink);flex:none}
.notice .grow{flex:1;min-width:0;font-size:14.5px}
.notice.preview{outline:2px dashed var(--accent-edge);outline-offset:3px}

/* ================= developer card, polished ================= */
#devCard .card-h h3{display:flex;align-items:center;gap:8px}
.dev-badge{font:700 11px/1 var(--body);padding:4px 8px;border-radius:6px;background:var(--accent-tint);color:var(--accent-2);border:1px solid var(--accent-edge)}
.dev-switches{display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:10px;margin:6px 0 4px;padding:0;background:none;border:0}
.dev-tile{position:relative;display:flex;align-items:center;gap:11px;padding:12px 12px 12px 12px;border-radius:13px;cursor:pointer;
  background:rgb(var(--hi) / .03);border:1px solid rgb(var(--hi) / .07);transition:border-color .2s,background .2s,transform .25s cubic-bezier(.2,.9,.3,1.2)}
.dev-tile:hover,.dev-tile:focus-within{border-color:var(--accent-edge);transform:translateY(-2px)}
.dev-tile.on{background:color-mix(in srgb,var(--accent) 9%,transparent);border-color:var(--accent-edge)}
.dev-tile .di{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;flex:none;background:rgb(var(--hi) / .06);color:var(--muted);transition:background .2s,color .2s}
.dev-tile.on .di{background:var(--accent);color:var(--accent-ink)}
.dev-tile .di svg{width:18px;height:18px}
.dev-tile .dn{flex:1;min-width:0;font-weight:650;font-size:13.5px;line-height:1.25}
.dev-tile .dn small{display:block;font-weight:500;font-size:12px;color:var(--muted)}
.dev-tile input{flex:none}
.dev-tile::after{content:attr(data-tip);position:absolute;left:50%;bottom:calc(100% + 10px);width:max-content;max-width:250px;transform:translate(-50%,4px);
  padding:9px 12px;border-radius:10px;background:rgb(var(--toast));color:var(--toast-ink);font:500 12.5px/1.45 var(--body);text-align:left;
  box-shadow:0 14px 30px -12px rgb(0 0 0 / .6);opacity:0;pointer-events:none;transition:opacity .18s,transform .18s;z-index:20}
.dev-tile::before{content:"";position:absolute;left:50%;bottom:calc(100% + 4px);width:10px;height:10px;transform:translate(-50%,4px) rotate(45deg);
  background:rgb(var(--toast));opacity:0;transition:opacity .18s,transform .18s;z-index:20;pointer-events:none}
.dev-tile:hover::after,.dev-tile:focus-within::after{opacity:1;transform:translate(-50%,0)}
.dev-tile:hover::before,.dev-tile:focus-within::before{opacity:1;transform:translate(-50%,0) rotate(45deg)}
#devCard{overflow:visible}
.dev-sec{margin-top:14px;padding:16px 18px;border-radius:14px;border:1px solid rgb(var(--hi) / .07);background:rgb(var(--hi) / .02)}
.dev-sec h4{margin:0 0 6px;gap:10px}
.dev-sec h4 .si{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;background:var(--accent-tint);color:var(--accent-2);flex:none}
.dev-sec h4 .si svg{width:15px;height:15px}
.dev-stats > div{background:rgb(var(--hi) / .03)}
.dev-empty{margin-top:14px;color:var(--muted);font-size:14px;text-align:center;padding:18px;border:1px dashed rgb(var(--hi) / .12);border-radius:14px}

/* 4.1: watching and live packs */
.mp-status .grow{flex:1}
.mp-status{align-items:center}
.btn.bell svg,.bell-on svg{flex:none}
.btn.bell{display:inline-flex;gap:7px;align-items:center}
.mp-status.watching{border-color:rgb(var(--acc) / .45);background:rgb(var(--acc) / .08)}
.bell-on{display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:rgb(var(--acc));color:#fff;flex:none;animation:ring 1.2s ease 1}
@keyframes ring{10%,30%{transform:rotate(-14deg)}20%,40%{transform:rotate(14deg)}50%{transform:none}}
.w-on{color:rgb(var(--acc2))}
.w-auto{display:flex;margin-top:8px;font-size:13.5px}
.icon-x{font-size:18px;line-height:1;padding:4px 10px}
.live-ico{font-weight:800;color:#fff}
.live-ico.host{background:rgb(var(--acc))}.live-ico.follow{background:var(--ready)}
.live-box{margin:14px 0 4px}
.live-on,.live-off{display:flex;gap:14px;align-items:flex-start;padding:14px 16px;border-radius:var(--r,12px);border:1px solid var(--line);background:var(--stone-2)}
.live-on{border-color:rgb(var(--acc) / .5)}
.live-on .share-code{margin-top:8px}.live-on .share-code input{flex:1;font:600 14px ui-monospace,monospace;letter-spacing:.5px}
.live-dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--ready);margin-right:7px;vertical-align:middle;animation:livepulse 1.8s infinite}
@keyframes livepulse{0%{box-shadow:0 0 0 0 rgba(69,185,124,.6)}80%,100%{box-shadow:0 0 0 7px rgba(69,185,124,0)}}
.live-note{display:flex;gap:6px;align-items:baseline;margin:10px 0;font-size:14px}
@media (prefers-reduced-motion:reduce){.bell-on,.live-dot{animation:none}}

/* 4.2.1: share links, copied-pack offer */
.share-link input{flex:1;font:600 13.5px ui-monospace,monospace;min-width:0;text-overflow:ellipsis}
.share-raw{margin-top:8px}.share-raw summary{cursor:pointer;color:var(--muted);font-size:13.5px}.share-raw .share-code{margin-top:8px}
.get-tip{margin-top:0}
.clip-set{margin-top:16px;font-size:13.5px}
.clip-offer{position:fixed;right:22px;bottom:22px;z-index:60;display:flex;align-items:center;gap:12px;width:min(460px,calc(100vw - 44px));padding:14px 16px;border-radius:16px;background:var(--stone-2);border:1px solid rgb(var(--acc) / .45);box-shadow:0 18px 50px rgba(0,0,0,.45);animation:coIn .45s cubic-bezier(.2,.9,.2,1)}
.clip-offer .grow p{margin:2px 0 0;color:var(--muted);font-size:13.5px}
.co-ico{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;background:rgb(var(--acc));color:#fff;flex:none}
.clip-offer.bye{opacity:0;transform:translateY(12px);transition:opacity .2s,transform .2s}
@keyframes coIn{from{opacity:0;transform:translateY(24px) scale(.97)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.clip-offer{animation:none}}

/* 4.3 beta */
.beta-tag{display:inline-block;padding:1px 7px;border-radius:99px;background:rgb(var(--acc) / .16);color:rgb(var(--acc2));font-size:11px;font-weight:700;letter-spacing:.2px;vertical-align:middle}
.beta-tag.big{font-size:12.5px;padding:3px 10px}
.tools-modal{width:min(820px,100%);max-height:min(88vh,900px);display:flex;flex-direction:column}
.tools-h{display:flex;align-items:flex-start;gap:12px}.tools-h>.grow{flex:1;min-width:0}.tools-h h2{margin-bottom:2px}.tools-h .help{margin:0}
.tools-tabs{margin:14px 0 12px;align-self:flex-start}
.tools-body{flex:1;min-height:320px;overflow:auto;padding-right:4px}
.tools-wait{padding:30px 0}
.tools-empty{padding:40px 20px;text-align:center;color:var(--muted)}.tools-empty b{color:var(--text);font-size:17px}
.tools-note{padding:10px 14px;border-radius:10px;margin-bottom:10px;font-size:14px}.tools-note.warn{background:rgba(255,178,62,.12);color:var(--amber)}
.foot .grow{flex:1;text-align:left;margin:0}
.tools-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;position:sticky;top:0;background:var(--stone);padding:2px 0 10px;z-index:2}
.tools-q{width:200px}
.why-list{display:flex;flex-direction:column;gap:6px}
.wm{border:1px solid var(--edge);border-radius:12px;overflow:hidden;background:var(--deep)}
.wm-h{display:flex;align-items:center;gap:12px;width:100%;padding:10px 12px;border:0;background:none;color:var(--text);text-align:left;cursor:pointer}
.wm-h:hover{background:var(--stone-3)}
.wm-h img,.wm-ph{width:34px;height:34px;border-radius:8px;flex:none;object-fit:cover}
.wm-ph{display:grid;place-items:center;background:var(--stone-3);font-weight:700;color:var(--muted)}
.wm-h b{display:block;font-weight:600}.wm-h small{color:var(--faint);font-size:12.5px}
.wm .tag.lib,.hpick .tag.lib{background:rgb(var(--acc) / .14);color:rgb(var(--acc2))}.wm .tag.warn{background:rgba(255,178,62,.14);color:var(--amber)}
.wm.open{border-color:rgb(var(--acc) / .45)}
.wm-b{padding:4px 14px 14px 58px}.wm-b p{margin:0 0 10px}
.wm-cols{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:10px}.wm-cols h5{margin:0 0 6px;font-size:12.5px;color:var(--muted)}
.chip{display:inline-block;margin:0 6px 6px 0;padding:4px 10px;border-radius:99px;border:1px solid var(--edge);background:var(--stone-2);color:var(--text);font-size:13px;cursor:pointer}.chip:hover{border-color:rgb(var(--acc))}
.tm{list-style:none;margin:0;padding:0 0 0 6px;position:relative}
.tm::before{content:"";position:absolute;left:12px;top:14px;bottom:14px;width:2px;background:var(--edge)}
.tm li{position:relative;display:flex;gap:14px;align-items:flex-start;padding:12px 8px 12px 30px;border-radius:12px}
.tm li:hover{background:var(--stone-3)}
.tm-dot{position:absolute;left:1px;top:18px;width:14px;height:14px;border-radius:50%;background:var(--stone-2);border:2px solid var(--faint)}
.tm li.now .tm-dot{background:rgb(var(--acc));border-color:rgb(var(--acc));box-shadow:0 0 0 4px rgb(var(--acc) / .2)}
.tm li>.grow{flex:1;min-width:0}.tools-bar .grow,.st-top .grow,.st-clean .grow,.wm-h .grow{flex:1}
.tm-when{font-size:13.5px;color:var(--muted)}.tm-now{color:rgb(var(--acc2))}
.tm-what{font-weight:600;margin:2px 0}
.st-total{margin:0 0 8px;font-size:15px}.st-total b{font-size:20px}
.st-legend{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:12px;font-size:12.5px;color:var(--muted)}.st-legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.st-row{padding:10px 0;border-top:1px solid var(--edge)}
.st-top{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.st-bar{display:flex;height:12px;width:var(--w);border-radius:99px;overflow:hidden;background:var(--stone-3);gap:2px;transition:width .6s cubic-bezier(.2,.9,.2,1)}
.st-bar i{display:block;min-width:3px}
.sp0{background:#45b97c}.sp1{background:rgb(var(--acc))}.sp2{background:#7f8cff}.sp3{background:#ffb23e}.sp4{background:#4cc3d9}.sp5{background:#8e8b93}.sp6{background:#ff5a5f}
.st-own{display:flex;flex-wrap:wrap;gap:8px 18px;margin:14px 0 6px;font-size:13.5px;color:var(--muted)}.st-own h4{width:100%;margin:0;color:var(--text)}
.st-h{margin:18px 0 6px}
.st-clean{display:flex;align-items:center;gap:12px;padding:8px 0}.st-clean small{display:block;color:var(--muted);font-size:12.5px}
.pop-share{font-size:13px;margin:0}
@media (prefers-reduced-motion:reduce){.st-bar{transition:none}}

/* 4.3.3 tidy-up */
@media (min-width:1180px){
  .settings{max-width:none;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-flow:row dense;align-items:start}
  #appearanceCard,#storageCard,#devCard,#uninstCard{grid-column:1 / -1}
}
.card.home-mini{padding:14px 18px}
.mini-row{display:flex;align-items:center;gap:14px}
.mini-row p{margin:0;color:var(--muted);font-size:14px}.mini-row p b{color:var(--text);font-weight:600}
.mini-ico{display:grid;place-items:center;width:34px;height:34px;border-radius:10px;background:var(--stone-3);color:rgb(var(--acc2));flex:none}

/* secret theme hints */
.ttile.mystery{grid-column:span 2;background:transparent;border:1.5px dashed rgb(var(--hi) / .22);color:var(--muted);text-align:left;box-shadow:none}
.ttile.mystery:hover{border-color:rgb(var(--acc) / .6);color:var(--text)}
.ttile.mystery b{color:var(--text)}
.ttile.mystery small{display:block;line-height:1.4;white-space:normal;overflow:visible;text-overflow:clip;opacity:.85}
.ttile.mystery .myq{position:absolute;top:10px;right:12px;font:800 22px/1 'Bricolage Grotesque',Inter,sans-serif;color:rgb(var(--acc2));opacity:.8}
.ttile.mystery small.hint-in{animation:hintIn .45s ease}
@keyframes hintIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.ttile.mystery small.hint-in{animation:none}}

/* library hover card and tiles, refreshed */
#tip.lib{max-width:300px;padding:12px 14px;border-radius:14px;box-shadow:0 18px 40px rgb(0 0 0 / .45)}
#tip.menu{pointer-events:auto}
#tip.menu::after{content:"";position:absolute;left:0;right:0;height:12px;top:100%}
#tip.menu.below::after{top:auto;bottom:100%}
.tip-h{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.tip-h img,.tip-l{width:32px;height:32px;border-radius:8px;object-fit:cover;flex:none;background:rgb(var(--hi) / .06)}
.tip-l{display:grid;place-items:center;font:800 15px var(--display);color:var(--faint)}
.tip-h b{margin:0 !important;font-size:14px !important}.tip-h small{display:block;color:var(--faint);font-size:11.5px}
.tip-d{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.tip-acts{display:flex;gap:6px;margin-top:10px;padding-top:10px;border-top:1px solid rgb(var(--hi) / .07)}
.tip-acts button,.tip-acts a{display:inline-flex;align-items:center;gap:5px;padding:6px 11px;border-radius:8px;border:1px solid rgb(var(--hi) / .1);background:rgb(var(--hi) / .05);color:var(--text);font:600 12.5px var(--body);cursor:pointer;text-decoration:none;transition:background .15s,border-color .15s}
.tip-acts button:hover,.tip-acts a:hover{background:rgb(var(--hi) / .1);border-color:var(--accent)}
.inv{gap:20px 16px;padding:24px}
.slot{border-radius:12px;background:linear-gradient(180deg, rgb(var(--hi) / .035), transparent 60%), var(--slot);
  box-shadow:inset 0 0 0 1px rgb(var(--hi) / .05),inset 0 -2px 0 rgb(0 0 0 / calc(.35 * var(--shk)));transition:transform .2s cubic-bezier(.2,.9,.2,1), box-shadow .2s}
.cell:not(.ghost):hover .slot{transform:translateY(-3px);box-shadow:inset 0 0 0 1px rgb(var(--hi) / .08),0 0 0 2px var(--accent),0 10px 26px -8px var(--accent)}
.slot img{border-radius:10px;filter:drop-shadow(0 4px 8px rgb(0 0 0 / .35))}
.slot .rm{top:6px;right:6px;border-radius:8px}
.slot .srcmark{right:9px;bottom:9px}
.cell .cap{font-size:12.5px;color:var(--muted)}.cell:not(.ghost):hover .cap{color:var(--text)}
:root[data-mode="light"] .slot{box-shadow:inset 0 0 0 1px rgb(0 0 0 / .06),inset 0 -2px 0 rgb(0 0 0 / .06)}

/* mod descriptions */
.mp-body ul,.mp-body ol{margin:0 0 10px;padding-left:22px}.mp-body li{margin:3px 0}
.mp-body a{color:var(--link)}
.mp-body i{color:var(--text);font-style:italic}.mp-body b{color:var(--text)}
.md-img{display:block;max-width:100%;max-height:380px;height:auto;border-radius:10px;margin:6px 0 12px;background:rgb(var(--hi) / .04)}
.md-pics{display:flex;flex-wrap:wrap;gap:8px}.md-pics .md-img{margin:6px 0}
.md-q{border-left:3px solid var(--accent);padding:2px 0 2px 12px;margin:0 0 10px;color:var(--muted)}
.md-code{white-space:pre-wrap;background:rgb(var(--hi) / .05);border-radius:8px;padding:10px 12px;font:12.5px/1.5 ui-monospace,monospace;margin:0 0 10px;overflow:auto}

/* sharp icons */
img.px{image-rendering:pixelated;image-rendering:crisp-edges}
@supports (image-rendering:pixelated){img.px{image-rendering:pixelated}}
/* the tile tilts as one flat piece: a picture floating in 3D can flicker out for a frame as it settles back */
.slot{will-change:auto;transform-style:flat}
.slot img,.slot .letter{filter:none;transform:none}
.cell:not(.ghost):hover .slot img,.cell:not(.ghost):hover .slot .letter{transform:scale(1.07)}

.uninst{margin-top:6px}.uninst summary{cursor:pointer;color:var(--muted);font-size:13.5px}.uninst summary:hover{color:var(--text)}
.uninst-card .btn.danger{background:var(--missing);color:#fff;border-color:transparent}.uninst-card .btn.danger:hover{filter:brightness(1.1)}
.uninst-card{border-color:rgba(255,90,95,.25)}.uninst-card .card-ico{color:var(--missing)}
.uninst-list ul{margin:4px 0 8px;padding-left:20px;font-size:12.5px}.uninst-list code{word-break:break-all}

/* sync settings */
.sync-modal{width:min(780px,100%)}
.sync-what{display:flex;gap:22px;margin:14px 0 6px}
.sync-cols{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:10px 0 14px}
.sync-cols h4{margin:0 0 8px;font-size:13px;color:var(--muted)}
.sync-row{display:flex;align-items:center;gap:10px;padding:9px 11px;border-radius:10px;border:1px solid var(--edge);margin-bottom:6px;cursor:pointer;background:var(--deep)}
.sync-row:hover{border-color:rgb(var(--acc) / .5)}.sync-row.on{border-color:rgb(var(--acc))}
.sync-row b{display:block;font-weight:600;color:var(--text)}.sync-row small{display:block;color:var(--faint);font-size:12.5px}
.sync-row .grow{flex:1;min-width:0}
.sync-auto{margin-top:16px;padding-top:14px;border-top:1px solid var(--edge)}
.sync-auto label{display:flex;gap:10px;align-items:flex-start}.sync-auto small{display:block;color:var(--muted);font-size:13px;margin-top:2px}
@media (max-width:700px){.sync-cols{grid-template-columns:1fr}}

/* ===================== 4.6 refresh: rounder, softer, neater ===================== */
:root{--ease-spring:cubic-bezier(.34,1.45,.55,1);--ease-out:cubic-bezier(.2,.9,.25,1);
  --lift:0 1px 0 rgb(var(--hi) / .05) inset,0 10px 30px -18px rgb(0 0 0 / calc(.9 * var(--shk)));
  --lift-hi:0 1px 0 rgb(var(--hi) / .07) inset,0 22px 44px -22px rgb(0 0 0 / calc(1 * var(--shk))),0 0 0 1px rgb(var(--acc) / .14)}
/* shapes: default corners get rounder; the Sharp and Round choices in Settings still win */
.btn{border-radius:12px}
.btn.sm{border-radius:10px}
.btn.big{border-radius:15px}
input[type=text],input[type=password],input:not([type]),select{border-radius:12px;height:42px}
.seg{border-radius:13px;padding:4px}
.seg button,.segpill{border-radius:9px}
.results,.inv,.live,.dcard,.empty{border-radius:18px}
.banner{border-radius:16px;border-left-width:1px;padding-left:22px;overflow:hidden}
.banner::after{content:"";position:absolute;left:0;top:12px;bottom:12px;width:4px;border-radius:0 4px 4px 0;background:var(--ready)}
.banner.err::after{background:var(--missing)} .banner.warn::after{background:var(--amber)} .banner.acc::after{background:var(--accent)}
.banner,.banner.err,.banner.warn{border-left-color:var(--line)}
.lopt{border-radius:15px}
.inst{border-radius:20px;padding:20px 22px}
.inst-ico{border-radius:13px}
.card,.settings > .card,#tab-install > .block{border-radius:20px}
.modal{border-radius:24px;padding:28px 30px}
.toast{border-radius:999px;padding:11px 20px 11px 12px}
.tag{border-radius:999px;padding:2px 10px}
.slot{border-radius:14px}
.slot img{border-radius:9px}
.nav{border-radius:12px}
#navPill{border-radius:12px}
.nav .n{border-radius:999px}
.lochip{border-radius:999px}
.card-ico{border-radius:13px}
::-webkit-scrollbar-thumb{border-radius:999px}

/* depth: a faint top highlight and a soft shadow instead of flat boxes */
.card,.inst,.results,.live,.dcard,.lopt,.banner,#tab-install > .block{box-shadow:var(--lift)}
.inst,.dcard,.card.home-mini{transition:transform .35s var(--ease-spring),box-shadow .35s var(--ease-out),border-color .25s}
.inst:hover,.dcard:hover{transform:translateY(-2px);box-shadow:var(--lift-hi)}
.btn:not(.quiet){box-shadow:0 1px 0 rgb(var(--hi) / .05) inset}
.btn.go{box-shadow:0 1px 0 rgb(255 255 255 / .22) inset,0 8px 22px -10px rgb(var(--acc) / .9)}
.btn.go:hover:not(:disabled){box-shadow:0 1px 0 rgb(255 255 255 / .25) inset,0 12px 28px -10px rgb(var(--acc) / 1)}
input:focus,select:focus{box-shadow:0 0 0 4px rgb(var(--acc) / .18)}

/* cursor glow: a soft light follows the pointer over cards */
.glow{position:relative;isolation:isolate}
.glow::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;opacity:0;transition:opacity .35s;
  background:radial-gradient(320px circle at var(--mx,50%) var(--my,50%),rgb(var(--acc2) / .10),transparent 65%);z-index:-1}
.glow:hover::after{opacity:1}

/* sidebar: icons nudge on hover and bounce when you pick a page */
.nav svg{transition:transform .35s var(--ease-spring),opacity .2s}
.nav:hover svg{transform:translateX(2px) scale(1.08);opacity:1}
.nav.on svg{animation:navHop .5s var(--ease-spring);opacity:1;color:var(--accent-2)}
@keyframes navHop{30%{transform:translateY(-3px) scale(1.15)}}
.nav .n{transition:transform .3s var(--ease-spring)}
.nav .n.bump{animation:bump .5s var(--ease-spring)}
@keyframes bump{40%{transform:scale(1.35)}}

/* pages: a smoother entrance, then the page's parts arrive one after another */
section.enter{animation:pageIn2 .45s var(--ease-out)}
@keyframes pageIn2{from{opacity:0;transform:translateY(10px);filter:blur(4px)}}
section.enter > :is(.card,.block,.inst,.banner,.results,.live,.settings,.home-grid,.inv,#instList){animation:partIn .55s var(--ease-out) both}
section.enter > :nth-child(2){animation-delay:.04s} section.enter > :nth-child(3){animation-delay:.08s}
section.enter > :nth-child(4){animation-delay:.12s} section.enter > :nth-child(5){animation-delay:.16s}
section.enter > :nth-child(n+6){animation-delay:.2s}
@keyframes partIn{from{opacity:0;transform:translateY(14px) scale(.985)}}

/* choices and switches feel springy */
.lopt{transition:border-color .2s,background .25s,transform .35s var(--ease-spring),box-shadow .3s}
.lopt.on{box-shadow:0 0 0 3px rgb(var(--acc) / .16),var(--lift)}
.lochip{transition:border-color .2s,background .2s,color .2s,transform .35s var(--ease-spring)}
.lochip:hover{transform:translateY(-1px)}
.lochip:active{transform:scale(.96)}
.slot{transition:transform .35s var(--ease-spring),box-shadow .3s}
.tag{transition:transform .3s var(--ease-spring)}
.inst:hover .inst-ico{transform:rotate(-6deg) scale(1.06)}
.inst-ico{transition:transform .45s var(--ease-spring)}

/* modals drop in from slightly above with a soft spring; toasts slide up */
.modal{animation:modalIn2 .45s var(--ease-spring)}
@keyframes modalIn2{from{opacity:0;transform:translateY(-14px) scale(.96)}}
.toast{animation:toastIn2 .5s var(--ease-spring)}
@keyframes toastIn2{from{opacity:0;transform:translate(-50%,24px) scale(.9)}}

/* success: a little check pop when something finishes */
.done-pop{animation:donePop .6s var(--ease-spring)}
@keyframes donePop{30%{transform:scale(1.06)}}

:root[data-motion="less"] :is(section.enter,section.enter > *,.nav.on svg,.modal,.toast){animation-duration:.01s !important}
:root[data-motion="less"] .glow::after{display:none}

/* 4.9.1 settings tidy-up: smaller, calmer, everything lines up */
.theme-grid{grid-template-columns:repeat(auto-fill,minmax(156px,1fr));gap:14px}
.ttile{height:88px;padding:13px 15px;border-radius:14px;gap:2px;justify-content:flex-end}
.ttile b{font-size:14.5px;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ttile small{display:block;font-size:11.5px;line-height:1.3;opacity:.68;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tbars{top:13px;left:15px;right:15px;gap:6px}
.tbars i{width:22px;height:6px}.tbars s{height:6px}
.ttile.on{box-shadow:0 0 0 2px var(--stone-2),0 0 0 4px var(--tc)}
.ttile.on::after{top:10px;right:10px;width:18px;height:18px;background-size:18px}
.ttile.on .tbars{right:36px}
.ttile:hover{transform:translateY(-2px)}
.ttile.mystery{grid-column:span 2;height:88px;padding:13px 15px}
.ttile.mystery small{display:block;font-size:12px;white-space:normal;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.ttile.mystery .myq{top:10px;right:13px;font-size:20px}
:root[data-radius="sharp"] .ttile{border-radius:3px}
:root[data-radius="round"] .ttile{border-radius:20px}
.secret-count{margin:-4px 2px 0;font-size:12.5px}
.sound-row{margin:4px 0 0;padding:16px 0 2px;border-top:1px solid var(--line)}
.ap-more{padding-top:16px}
#appearanceCard{gap:18px}
.settings{gap:18px}
.settings > .card{padding:24px 26px;gap:18px}
.card-h .card-ico{width:34px;height:34px;border-radius:10px}
.card-h h3{font-size:16.5px}
.settings .actions{gap:8px;margin-top:0}
.settings .actions .btn,.settings > .card > div > .btn,#windowActions .btn{height:36px;padding:0 14px;font-size:13.5px}
.settings .help{font-size:12.5px}
@media (min-width:1180px){
  .settings{align-items:stretch}
  #storageCard{grid-column:auto}
  .settings > .card{align-content:start}
}
/* remove ModHub: one calm row, red only where it matters */
.uninst-card{grid-template-columns:1fr auto;align-items:center;column-gap:18px}
.uninst-card #uninstBody{display:contents}
.uninst-card .help.uninst-why{grid-column:1 / -1;margin:0}
.uninst-card .btn.danger{background:transparent;color:var(--missing);border:1px solid color-mix(in srgb,var(--missing) 45%,transparent);height:36px;padding:0 14px;font-size:13.5px}
.uninst-card .btn.danger:hover{background:var(--missing);color:#fff;filter:none}
.uninst-card .uninst-list{grid-column:1 / -1}
.uninst-card .btn.danger[data-sure]{background:var(--missing);color:#fff;border-color:transparent}
/* developer: compact switches, sections side by side */
.dev-switches{grid-template-columns:repeat(auto-fill,minmax(196px,1fr));gap:10px;margin:0}
.dev-tile{padding:10px 12px;gap:11px;border-radius:12px}
.dev-tile:hover,.dev-tile:focus-within{transform:none}
.dev-tile .di{width:30px;height:30px;border-radius:9px}
.dev-tile .di svg{width:15px;height:15px}
.dev-tile .dn{font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dev-tile .dn small{display:none}
.dev-tile::after,.dev-tile::before{display:none}
.dev-tile input{position:absolute;opacity:0;pointer-events:none}
#devBody{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}
#devBody:empty{display:none}
.dev-sec{margin:0;padding:16px 18px;border-radius:14px}
.dev-sec h4{font-size:14px;margin:0 0 4px}
.dev-sec h4 .si{width:22px;height:22px;border-radius:7px}
.dev-sec h4 .si svg{width:13px;height:13px}
.dev-sec .help{margin:0 0 10px}
.dev-sec .btn{height:32px;padding:0 12px;font-size:13px}
#dev-announce,#dev-downloads,#dev-debug{grid-column:1 / -1}
.dev-row{gap:6px}
.dev-row select{width:auto;flex:1 1 180px;height:34px}
#devPvVer{flex:0 0 96px}
.dev-row input{height:34px}
.dev-stats{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:2px 0 8px}
.dev-stats > div{padding:10px 12px;border-radius:10px}
.dev-n{font-size:21px}
.dev-table{font-size:12.5px}
.dev-table th,.dev-table td{padding:5px 8px}
.dev-form textarea{min-height:0}
.dev-form input{height:34px}
.dev-empty{grid-column:1 / -1}
.dev-foot{display:flex;justify-content:flex-end;margin-top:-4px}
#devBody{grid-auto-flow:row dense}
.dev-foot .linkish{font-size:12.5px;color:var(--faint);text-decoration-color:transparent}
.dev-foot .linkish:hover{color:var(--text);text-decoration-color:currentColor}
.dev-sec input[type=date]{height:34px;border-radius:8px;border:1px solid var(--edge);background:var(--deep);color:var(--text);padding:0 8px;color-scheme:dark;font:inherit;font-size:13px}
:root[data-mode="light"] .dev-sec input[type=date]{color-scheme:light}
.settings > details.adv{grid-column:1 / -1}

/* ModHub's own confirm box */
.ask-scrim{position:fixed;inset:0;z-index:90;display:grid;place-items:center;padding:20px;background:rgb(0 0 0 / calc(.55 * var(--shk)));
  backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);animation:fadeIn .16s ease}
.ask-scrim.out{opacity:0;transition:opacity .15s}
.ask{width:min(400px,100%);background:var(--stone);border:1px solid var(--edge);border-radius:18px;padding:22px 22px 18px;
  box-shadow:0 30px 70px -20px rgb(0 0 0 / .7);animation:askIn .22s cubic-bezier(.2,.9,.25,1.15)}
.ask h3{margin:0 0 6px;font:700 17px/1.3 var(--display)}
.ask p{margin:0;color:var(--muted);font-size:14px;line-height:1.5}
.ask p.solo{color:var(--text);font-size:15px}
.ask-foot{display:flex;justify-content:flex-end;gap:8px;margin-top:20px}
.ask .btn.danger{background:var(--missing);color:#fff;border-color:transparent}
.ask .btn.danger:hover{filter:brightness(1.1)}
@keyframes askIn{from{opacity:0;transform:translateY(8px) scale(.97)}to{opacity:1;transform:none}}
:root[data-motion="off"] .ask,:root[data-motion="off"] .ask-scrim{animation:none}

/* new loadout: how it starts */
.lo-start{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:16px}
.lo-opt{display:flex;gap:10px;align-items:flex-start;padding:12px 14px;border:1px solid var(--edge);border-radius:12px;cursor:pointer;transition:border-color .15s,background .15s}
.lo-opt:hover{border-color:rgb(var(--hi) / .2)}
.lo-opt:has(input:checked){border-color:var(--accent-edge);background:color-mix(in srgb,var(--accent) 8%,transparent)}
.lo-opt input{margin-top:3px;accent-color:var(--accent)}
.lo-opt b{display:block;font-size:14px}
.lo-opt small{display:block;color:var(--muted);font-size:12.5px;margin-top:1px}
@media (max-width:560px){.lo-start{grid-template-columns:1fr}}
</style>
</head>
<body>
<div id="splash" aria-hidden="true"><div class="in"><div class="mark"><i></i><i></i><i></i><i></i></div><span class="word">ModHub</span></div></div>
<div class="app">
  <aside class="side">
    <div class="brand"><div class="mark"><i></i><i></i><i></i><i></i></div>ModHub</div>
    <button class="kpill" id="palBtn" title="Search everything (Ctrl+K)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>Search<kbd>Ctrl K</kbd></button>
    <button class="nav on" data-tab="home">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20h5v-6h4v6h5V9.5"/></svg>
      Home<span class="n" id="navHome"></span></button>
    <button class="nav" data-tab="library">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>
      Library<span class="n" id="navLib"></span></button>
    <button class="nav" data-tab="discover">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/></svg>
      Discover</button>
    <button class="nav" data-tab="install">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v12m0 0l-5-5m5 5l5-5M4 19h16"/></svg>
      Install</button>
    <button class="nav" data-tab="instances">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/></svg>
      Instances<span class="n" id="navInst"></span></button>
    <button class="nav" data-tab="ports">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a4 4 0 0 0 5 5L21 13l-8 8-3-3 1.4-1.4a4 4 0 0 0-5-5L5 13 3 11l8-8 2 2z"/></svg>
      Ports<span class="n" id="navPorts"></span></button>
    <button class="nav" data-tab="settings">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>
      Settings</button>
    <div class="side-packs" id="sidePacks" aria-label="Your packs">
      <div class="sp-head"><span>Your packs</span><button id="spNew" title="New loadout" aria-label="New loadout"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6"><path d="M12 5v14M5 12h14"/></svg></button></div>
      <div class="sp-list" id="spList"></div>
    </div>
    <div class="foot">
      <button class="upd hidden" id="updPill"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 19V5m0 0l-6 6m6-6l6 6"/></svg><span>Update to <b id="updVer"></b></span></button>
      <button class="help-btn" id="helpBtn"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.2-2.4 3.6M12 17h.01"/></svg>How to use</button>
      <button class="help-btn wn-side" id="wnFab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 4.6L18.5 9l-4.6 1.9L12 15.5l-1.9-4.6L5.5 9l4.6-1.4z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/></svg>What's new<i class="wn-dot hidden" id="wnDot"></i></button>
      <div class="version" id="verLabel"></div>
    </div>
  </aside>

  <div class="topbar" id="topbar"><span class="tt" id="topTitle"></span><button class="btn sm quiet top-up" id="topUp" title="Back to the top">Back to top</button></div>
  <main>
    <div class="newver hidden" id="newVer" role="status">
      <div class="big" id="newVerNum"></div>
      <div class="grow"><b id="newVerTitle"></b><p id="newVerText"></p></div>
      <button class="btn go" id="newVerGo"></button>
      <button class="btn quiet" id="newVerLater">Not now</button>
    </div>
    <div id="noticeBox"></div>
    <div id="crashBox"></div>
    <div id="catchUp"></div>
    <!-- LIBRARY -->
    <!-- HOME -->
    <section id="tab-home">
      <div class="page-h">
        <div>
          <h1 id="homeHello">Welcome back</h1>
          <p class="lede">Here's what's going on with your mods.</p>
        </div>
        <div class="actions"><button class="btn" id="homeShare">Share a modpack</button></div>
      </div>
      <div class="home-grid">
        <section class="card home-upd" id="homeUpd"></section>
        <section class="card" id="homeInst"></section>
        <section class="card" id="homeFix"></section>
        <section class="card" id="homeWatch"></section>
        <section class="card" id="homeLive"></section>
        <section class="card home-picks" id="homePicks"></section>
        <section class="card home-picks hidden" id="homePop"></section>
      </div>
    </section>

    <section id="tab-library" class="hidden">
      <div class="page-h">
        <div>
          <h1>Library</h1>
          <p class="lede">The mods, packs and shaders you always play with.</p>
        </div>
        <div class="actions"><button class="btn quiet" id="libShare">Share</button><button class="btn" onclick="openImport()">Import from a launcher</button></div>
      </div>

      <div class="banner warn acc hidden" id="nativeBanner" style="margin:0 0 24px">
        <div class="grow"><b>Run ModHub as its own app</b><p id="nativeText">Right now ModHub borrows a window from Edge or Chrome. A one-time setup gives it its own window, so no browser is involved.</p></div>
        <button class="btn sm go" data-native-setup>Set up</button>
        <button class="btn sm quiet" id="nativeLater">Not now</button>
      </div>
      <div class="banner warn acc hidden" id="shortcutBanner" style="margin:0 0 24px">
        <div class="grow"><b>Open ModHub like any other app</b><p id="shortcutText"></p></div>
        <button class="btn sm go" data-shortcut>Add shortcut</button>
        <button class="btn sm quiet" id="shortcutLater">Not now</button>
      </div>

      <div class="banner warn acc hidden" id="linksBanner" style="margin:0 0 24px">
        <div class="grow"><b>Open pack links with ModHub?</b><p>So shared pack links and .modhub files open straight in ModHub. This sets ModHub as their app, just for your account. You can change it in Settings.</p></div>
        <button class="btn sm go" id="linksYes">Yes</button>
        <button class="btn sm quiet" id="linksNo">No thanks</button>
      </div>

      <div id="starter" class="hidden" style="margin-bottom:26px"></div>
      <div id="importNote" style="margin-bottom:10px"></div>

      <div class="lobar" id="loBar" aria-label="Loadouts"></div>
      <div class="seg kindseg" id="kindSeg" role="tablist">
        <button class="on" data-kind="mod" role="tab">Mods</button><button data-kind="resourcepack" role="tab">Resource packs</button><button data-kind="shader" role="tab">Shaders</button>
      </div>
      <div class="searchbar">
        <div class="q">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
          <input id="q" placeholder="Search Modrinth for mods" autocomplete="off" aria-label="Search"><span class="kbd" title="Press / to search">/</span>
        </div>
        <select id="searchLoader" aria-label="Loader">
          <option value="">Any loader</option><option value="fabric">Fabric</option><option value="quilt">Quilt</option><option value="forge">Forge</option><option value="neoforge">NeoForge</option>
        </select>
      </div>
      <p class="help hidden" id="shaderHelp">Shaders need Iris to run (Oculus on Forge). ModHub adds it for you when you install. In game, turn shaders on under Options, Video Settings, Shader Packs.</p>
      <p class="help">Found it on CurseForge? <a href="#" onclick="openFiles();return false">Add from CurseForge</a>, or drag the file into this window.</p>
      <div id="results"></div>

      <div class="inv-h">
        <h3 id="invTitle">Your mods</h3>
        <div class="inv-tools">
          <button class="btn sm boostbtn" id="boostBtn" title="Add a trusted set of mods that make Minecraft run faster and smoother"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M13 2 4 14h7l-1 8 9-12h-7z"/></svg><span id="boostCard">Performance boost</span></button>
          <input class="filter" id="libFilter" placeholder="Filter your mods" aria-label="Filter your mods">
        </div>
      </div>
      <div class="inv" id="inv"></div>
    </section>

    <!-- DISCOVER -->
    <section id="tab-discover" class="hidden">
      <div class="page-h">
        <div>
          <h1>Discover</h1>
          <p class="lede">What's popular for your version, plus picks that suit your mods.</p>
        </div>
      </div>
      <div class="disc-bar">
        <div class="seg" id="discKind" role="tablist">
          <button class="on" data-dkind="mod" role="tab">Mods</button><button data-dkind="resourcepack" role="tab">Resource packs</button><button data-dkind="shader" role="tab">Shaders</button>
        </div>
        <div class="disc-for">For Minecraft <select id="discVer" aria-label="Minecraft version"></select>
          <span id="discLoaderWrap">with <select id="discLoader" aria-label="Loader"><option value="fabric">Fabric</option><option value="quilt">Quilt</option><option value="forge">Forge</option><option value="neoforge">NeoForge</option></select></span></div>
      </div>
      <div id="discOut"></div>
    </section>

    <!-- INSTALL -->
    <section id="tab-install" class="hidden">
      <div class="page-h"><div>
        <h1>Install</h1>
        <p class="lede">Pick a version and a launcher. ModHub does the rest.</p>
      </div></div>

      <div class="block">
        <label class="field-label" for="verSel">Minecraft version</label>
        <div class="row" style="align-items:center">
          <select id="verSel" style="width:220px"></select>
          <input id="verOther" class="hidden" placeholder="Type a version, like 26.4" style="width:240px">
          <span class="loader-line">for <b id="loaderName">Fabric</b> mods <button class="linkbtn" id="changeLoader">Change</button></span>
        </div>
      </div>
      <div class="block">
        <label class="field-label" for="loSel">Loadout</label>
        <div class="row" style="align-items:center">
          <select id="loSel" style="width:260px"></select>
          <span class="help" style="margin:0" id="loHelp"></span>
        </div>
      </div>

      <div class="block">
        <span class="field-label">Where should your mods go?</span>
        <div class="launchers" id="launchers"></div>
        <button class="linkbtn hidden" id="moreLaunchers" style="margin-top:12px">Show other launchers</button>
        <div id="folderRow" class="hidden" style="margin-top:16px">
          <label class="field-label" for="folder">Mods folder</label>
          <div class="picker"><input id="folder" placeholder="Choose the mods folder"><button class="btn" data-browse="#folder" data-title="Choose the mods folder to install into">Browse</button></div>
          <p class="help" id="folderHelp"></p>
        </div>
      </div>

      <div class="block" id="carryBlock">
        <span class="field-label">Your settings</span>
        <div class="carry">
          <label class="check" style="margin:0"><input type="checkbox" id="carryOn"> Bring my settings along from</label>
          <select id="carryFrom" aria-label="Instance to copy settings from"></select>
        </div>
        <p class="help">Video settings, keybinds, your server list and mod configs. Anything the new instance already has stays as it is.</p>
      </div>

      <div class="block">
        <button class="btn go big" id="installBtn">Install mods</button>
        <details class="more" id="more">
          <summary>More options</summary>
          <div class="more-body">
            <div>
              <span class="field-label">Mod loader</span>
              <div class="seg" id="loaderSeg" role="radiogroup">
                <button data-loader="fabric">Fabric</button><button data-loader="quilt">Quilt</button><button data-loader="forge">Forge</button><button data-loader="neoforge">NeoForge</button>
              </div>
              <p class="help" id="loaderHelp">Most mods use Fabric. If your mods came from a Forge or NeoForge modpack, pick that instead.</p>
            </div>
            <div style="max-width:360px">
              <label class="field-label" for="iname">Name in your launcher</label>
              <input id="iname">
            </div>
            <label class="check"><input type="checkbox" id="snap"> Include snapshot versions in the list</label>
            <div><button class="btn" id="checkBtn">Check what's available without installing</button></div>
          </div>
        </details>

        <div class="progress hidden" id="progress">
          <div class="live">
            <div class="ring" id="ring"><svg viewBox="0 0 64 64"><defs><linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--accent-2)"/><stop offset="1" style="stop-color:var(--accent-3)"/></linearGradient></defs><circle class="trk" cx="32" cy="32" r="28"/><circle class="arc" id="ringArc" cx="32" cy="32" r="28"/></svg><span id="ringPct">0%</span></div>
            <div class="grow"><b id="liveTitle">Installing</b><div class="now" id="now"></div><div class="livelist" id="liveList"></div></div>
          </div>
          <div class="bar"><div id="barFill"></div></div>
          <details class="log"><summary>Show details</summary><pre id="log"></pre></details>
        </div>
        <div id="outcome"></div>
      </div>
    </section>

    <!-- INSTANCES -->
    <section id="tab-instances" class="hidden">
      <div class="page-h">
        <div>
          <h1>Instances</h1>
          <p class="lede">Everything ModHub has installed, ready to update.</p>
        </div>
        <div class="actions"><button class="btn quiet" id="syncOpen">Sync settings</button><button class="btn go" id="updAll">Update all</button></div>
      </div>
      <div id="instAllOut"></div>
      <div id="instList"></div>
    </section>

    <!-- PORTS -->
    <section id="tab-ports" class="hidden">
      <div class="page-h"><div>
        <h1>Ports</h1>
        <p class="lede" id="portsLede">Mods Claude is updating for you. Finished ones are added the next time you install.</p>
      </div></div>
      <div id="toolsWarn"></div>
      <div id="ports"></div>
    </section>

    <!-- SETTINGS -->
    <section id="tab-settings" class="hidden">
      <div class="page-h"><div>
        <h1>Settings</h1>
        <p class="lede">Make ModHub look and work the way you like.</p>
      </div></div>
      <div class="settings">
        <section class="card" id="appearanceCard">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="13.5" cy="6.5" r="1.5"/><circle cx="17.5" cy="10.5" r="1.5"/><circle cx="8.5" cy="7.5" r="1.5"/><circle cx="6.5" cy="12.5" r="1.5"/><path d="M12 2a10 10 0 1 0 0 20c1 0 1.7-.8 1.7-1.7 0-.4-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1 0-.9.8-1.7 1.7-1.7H16a6 6 0 0 0 6-6C22 6 17.5 2 12 2z"/></svg></span><div><h3>Appearance</h3><p>Pick a theme. Open More options to fine-tune it.</p></div></div>
          <div class="theme-grid" id="themeGrid" role="radiogroup" aria-label="Themes"></div>
          <p class="secret-count hidden" id="secretCount"></p>
          <div class="sound-row hidden" id="soundOpt"><span class="opt-l">Sound effects</span><div class="vol"><input type="range" id="sfxVol" min="0" max="100" step="5" aria-label="Sound effects volume"><span id="sfxVolV"></span></div></div>
          <details class="ap-more" id="apMore">
            <summary>More options <span>Light or dark, colour, background, corners, size and animations</span></summary>
            <div class="ap-opts">
              <div class="ap-group">
                <h4>Colours</h4>
                <div class="opt"><span class="opt-l">Mode</span><div class="seg" id="themeMode" role="radiogroup" aria-label="Light or dark mode"><button data-mode="dark" role="radio">Dark</button><button data-mode="light" role="radio">Light</button><button data-mode="system" role="radio" title="Match Windows">Auto</button></div></div>
                <div class="opt"><span class="opt-l">Colour</span><div class="swatches mini" id="accentPick" role="radiogroup" aria-label="Colour"></div></div>
                <div class="opt"><span class="opt-l">Background</span><div class="seg optseg" data-opt="bg" role="radiogroup" aria-label="Background"><button data-v="gradient" role="radio">Gradient</button><button data-v="vivid" role="radio">Vivid</button><button data-v="glow" role="radio">Glow</button><button data-v="plain" role="radio">Plain</button></div></div>
                <div class="opt" data-needs-bg><span class="opt-l">Starts from</span><div class="seg optseg" data-opt="dir" role="radiogroup" aria-label="Where the gradient starts"><button data-v="top" role="radio">Top</button><button data-v="corner" role="radio">Corner</button><button data-v="side" role="radio">Side</button><button data-v="bottom" role="radio">Bottom</button></div></div>
                <div class="opt" data-needs-bg><span class="opt-l">Strength</span><div class="range"><input type="range" id="bgStrength" min="10" max="100" step="1" aria-label="Background strength"><span id="bgStrengthVal"></span></div></div>
              </div>
              <div class="ap-group">
                <h4>Layout</h4>
                <div class="opt"><span class="opt-l">Corners</span><div class="seg optseg" data-opt="radius" role="radiogroup" aria-label="Corners"><button data-v="sharp" role="radio">Sharp</button><button data-v="rounded" role="radio">Rounded</button><button data-v="round" role="radio">Round</button></div></div>
                <div class="opt"><span class="opt-l">Sidebar</span><div class="seg optseg" data-opt="side" role="radiogroup" aria-label="Sidebar"><button data-v="glass" role="radio">See-through</button><button data-v="solid" role="radio">Solid</button></div></div>
                <div class="opt"><span class="opt-l">Size</span><div class="seg optseg" data-opt="size" role="radiogroup" aria-label="Size"><button data-v="90" role="radio" title="Small">S</button><button data-v="100" role="radio" title="Normal">M</button><button data-v="110" role="radio" title="Large">L</button><button data-v="120" role="radio" title="Larger">XL</button></div></div>
                <div class="opt"><span class="opt-l">Animations</span><div class="seg optseg" data-opt="motion" role="radiogroup" aria-label="Animations"><button data-v="fluid" role="radio" title="Smooth, modern animations">Fluid</button><button data-v="full" role="radio" title="The original animations">Classic</button><button data-v="less" role="radio">Fewer</button><button data-v="off" role="radio">Off</button></div></div>
                <div class="opt reset"><button class="btn quiet sm" id="themeReset">Reset to default</button></div>
              </div>
            </div>
          </details>
        </section>
        <section class="card">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/></svg></span><div><h3>Updates</h3><p id="updText"></p></div></div>
          <button class="linkbtn hidden" id="updPeek"></button>
          <p class="help" id="updSourceStatus" style="margin:0"></p>
          <label class="check" style="margin:0"><input type="checkbox" id="updAuto" checked> Install updates by itself when ModHub starts</label>
          <div class="actions">
            <button class="btn go hidden" id="updApply">Update now</button>
            <button class="btn" id="updCheck">Check for updates</button>
            <button class="btn quiet" id="updNotes">What's new</button>
            <button class="btn quiet" id="updFile">Install from a file</button>
            <button class="btn quiet hidden" id="updUndo">Go back to the previous version</button>
          </div>
        </section>
        <section class="card hidden" id="storageCard">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg></span><div><h3>Storage <span class="beta-tag">Beta</span></h3><p>See what takes up space, and clear out what you don't need.</p></div></div>
          <div id="storageBody"><button class="btn" id="storageGo">See what's using space</button></div>
        </section>
        <section class="card hidden" id="devCard">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 9l-4 3 4 3M16 9l4 3-4 3M13.5 6l-3 12"/></svg></span><div><h3>Developer <span class="dev-badge">Only you</span></h3><p>Switch on the tools you want. Point at one to see what it does.</p></div></div>
          <div class="dev-switches" id="devSwitches"></div>
          <div id="devBody"></div>
          <div class="dev-foot"><button class="linkish" id="devLeave">Leave developer mode</button></div>
        </section>
        <section class="card">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h16v16H4z"/><path d="M4 9h16M9 4v16"/></svg></span><div><h3>Your library</h3><p>Save all your loadouts and the files you added yourself in one backup file. Restore it on another PC or after a reinstall, or drag a backup onto ModHub.</p></div></div>
          <div class="actions">
            <button class="btn" id="bkSave">Save a backup</button>
            <label class="btn" style="cursor:pointer">Restore from a backup<input type="file" id="bkFile" accept=".zip" hidden></label>
          </div>
          <div id="bkOut"></div>
        </section>
        <section class="card" id="appCard">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="14" rx="2"/><path d="M8 21h8"/></svg></span><div><h3>App</h3><p id="windowMode"></p></div></div>
          <div id="windowActions"></div>
          <p class="help" style="margin:0" id="shortcutHelp"></p>
          <div><button class="btn" data-shortcut>Add shortcut</button></div>
          <label class="check hidden" id="linksSet"><input type="checkbox" id="linksSetBox"> Open shared pack links and .modhub files with ModHub</label>
        </section>
        <details class="card adv">
          <summary class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg></span><div><h3>Launcher folders</h3><p>ModHub finds these on its own. Change them only if you moved a launcher.</p></div></summary>
          <div><label class="field-label">Minecraft Launcher (.minecraft)</label><input data-path="official"></div>
          <div><label class="field-label">Prism Launcher data folder</label><input data-path="prism"></div>
          <div><label class="field-label">Modrinth App data folder</label><input data-path="modrinth_app"></div>
          <div class="actions"><button class="btn go" id="saveSettings">Save folders</button></div>
        </details>
        <section class="card about">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg></span><div><h3>About</h3><p>ModHub <span id="aboutVer"></span>. Your library and settings are saved on this computer in <code class="inline" id="dataDir"></code>.</p></div></div>
          <p class="help" style="margin:0" id="quitHelp"></p>
          <div class="actions"><button class="btn quiet" id="aboutNotes">What's new</button><button class="btn quiet" id="quitBtn">Stop ModHub</button></div>
        </section>
        <section class="card uninst-card" id="uninstCard">
          <div class="card-h"><span class="card-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v5M14 11v5"/></svg></span><div><h3>Remove ModHub</h3><p>Uninstall ModHub and everything it added. Your Minecraft instances and mods stay.</p></div></div>
          <div id="uninstBody"><button class="btn danger" id="uninstGo">Remove ModHub</button></div>
        </section>
      </div>
    </section>
  </main>
</div>

<!-- import modal -->
<div class="scrim hidden" id="importModal" role="dialog" aria-modal="true" aria-labelledby="impTitle">
  <div class="modal">
    <h2 id="impTitle">Import mods you already have</h2>
    <p class="lede">Pick a mods folder. ModHub adds those mods to your library and leaves the files as they are.</p>
    <div id="impFolders" style="margin-top:18px"></div>
    <div class="actions" style="margin-top:14px"><button class="btn" id="impBrowse">Choose a folder</button></div>
    <details class="more" style="margin-top:14px"><summary>Type a path instead</summary>
      <div class="picker" style="margin-top:10px"><input id="importPath" placeholder="Full path to a mods folder"><button class="btn" id="importGo">Import</button></div>
    </details>
    <div id="importOut"></div>
    <div class="foot"><button class="btn quiet" data-close>Close</button></div>
  </div>
</div>

<!-- loadout modal -->
<div class="scrim hidden" id="loModal" role="dialog" aria-modal="true" aria-labelledby="loTitle">
  <div class="modal" id="loBody"></div>
</div>

<!-- crash modal -->
<div class="scrim hidden" id="crashModal" role="dialog" aria-modal="true" aria-labelledby="crashTitle">
  <div class="modal" id="crashBody"></div>
</div>

<!-- performance boost modal -->
<div class="scrim hidden" id="boostModal" role="dialog" aria-modal="true" aria-labelledby="boostTitle">
  <div class="modal" id="boostBody"></div>
</div>

<!-- what changed -->
<div class="scrim hidden" id="chgModal" role="dialog" aria-modal="true" aria-labelledby="chgTitle">
  <div class="modal" id="chgBody" style="width:min(680px,100%)"></div>
</div>

<!-- how to use -->
<div class="scrim hidden" id="helpModal" role="dialog" aria-modal="true" aria-labelledby="helpTitle">
  <div class="modal howto">
    <h2 id="helpTitle">How to use ModHub</h2>
    <p class="lede">Four steps, and the last one happens by itself.</p>
    <ol class="steps-list">
      <li><b>Add your mods</b><span>Import the mods folder you already play with, or search Modrinth on the Library page.</span><button class="btn sm" data-help-go="library">Open Library</button></li>
      <li><b>Find more</b><span>Discover shows what's popular for your Minecraft version, and picks that go with your mods.</span><button class="btn sm" data-help-go="discover">Open Discover</button></li>
      <li><b>Install</b><span>Pick a Minecraft version and your launcher, then click Install. ModHub sets everything up.</span><button class="btn sm" data-help-go="install">Open Install</button></li>
      <li><b>Stay up to date</b><span>ModHub tells you when a missing mod comes out. Update brings an instance up to date in one click.</span><button class="btn sm" data-help-go="instances">Open Instances</button></li>
    </ol>
    <p class="help" style="margin:16px 0 0">Tip: press <kbd>Ctrl</kbd> <kbd>K</kbd> to jump to anything.</p>
    <div class="foot"><button class="btn go" data-close>Got it</button></div>
  </div>
</div>

<!-- mod page -->
<div class="scrim hidden" id="modModal" role="dialog" aria-modal="true" aria-labelledby="mpTitle">
  <div class="modal modpage" id="mpBody"></div>
</div>

<!-- ModHub's own changelog -->
<div class="scrim hidden" id="wnModal" role="dialog" aria-modal="true" aria-labelledby="wnTitle">
  <div class="modal" id="wnBody" style="width:min(600px,100%)"></div>
</div>

<!-- problems popup -->
<div class="scrim hidden" id="probModal" role="dialog" aria-modal="true" aria-labelledby="probTitle">
  <div class="modal" id="probBody"></div>
</div>

<!-- add files modal -->
<div class="scrim hidden" id="updModal" role="dialog" aria-modal="true" aria-labelledby="updMTitle">
  <div class="modal" id="updMBody" style="width:min(680px,100%)"></div>
</div>
<div class="scrim hidden" id="toolsModal" role="dialog" aria-modal="true" aria-labelledby="toolsTitle">
  <div class="modal tools-modal">
    <div class="tools-h"><div class="grow"><h2 id="toolsTitle">Tools</h2><p class="help" id="toolsSub"></p></div><span class="beta-tag big">Beta</span></div>
    <div class="seg tools-tabs" role="tablist">
      <button class="on" data-ttab="mods" role="tab">Why is this here?</button><button data-ttab="tm" role="tab">Time machine</button>
    </div>
    <div class="tools-body" id="toolsBody"></div>
    <div class="foot"><span class="grow help" id="toolsFoot"></span><button class="btn quiet" data-close>Close</button></div>
  </div>
</div>
<div class="scrim hidden" id="syncModal" role="dialog" aria-modal="true" aria-labelledby="syncTitle">
  <div class="modal sync-modal">
    <h2 id="syncTitle">Sync settings</h2>
    <p class="help">Set up your keys and mod settings once, then use them everywhere.</p>
    <div id="syncBody"><p class="help"><span class="spin"></span> Looking at your instances...</p></div>
    <div class="foot"><span class="grow help" id="syncFoot"></span><button class="btn quiet" data-close>Close</button></div>
  </div>
</div>
<div class="scrim hidden" id="shareModal" role="dialog" aria-modal="true" aria-labelledby="shareTitle">
  <div class="modal" style="width:min(620px,100%)">
    <h2 id="shareTitle">Share a modpack</h2>
    <div class="seg share-tabs" role="tablist"><button class="on" data-stab="give" role="tab">Share yours</button><button data-stab="get" role="tab">Open a shared one</button></div>
    <div id="shareGive">
      <label class="lbl" for="shareLo">Loadout</label>
      <select id="shareLo"></select>
      <h4 class="share-h">Share link</h4>
      <p class="help">Send this link to a friend. Clicking it opens the pack straight in ModHub, or shows them where to get ModHub.</p>
      <div class="share-code share-link"><input id="shareLink" readonly aria-label="Share link"><button class="btn go" id="shareLinkCopy">Copy link</button></div>
      <details class="share-raw"><summary>Show the code instead</summary>
        <div class="share-code"><textarea id="shareCode" readonly rows="3" aria-label="Share code"></textarea><button class="btn" id="shareCopy">Copy</button></div>
      </details>
      <p class="help" id="shareNote"></p>
      <div class="live-box" id="liveBox"></div>
      <h4 class="share-h">Files</h4>
      <div class="share-row"><div><b>ModHub file</b><p class="help">The same as the code, as a file you can send.</p></div><button class="btn" id="shareFile">Save .modhub file</button></div>
      <div class="share-row"><div><b>Modrinth modpack</b><p class="help">Opens in Prism, the Modrinth App and other launchers. Pick the version it's for.</p>
        <div class="share-mr"><select id="shareVer" aria-label="Minecraft version"></select><select id="shareLoader" aria-label="Loader"><option value="fabric">Fabric</option><option value="quilt">Quilt</option><option value="neoforge">NeoForge</option><option value="forge">Forge</option></select></div></div>
        <button class="btn" id="shareMr">Save .mrpack</button></div>
      <p class="help" id="shareSaved"></p>
    </div>
    <div id="shareGet" class="hidden">
      <p class="help get-tip">Easiest way: click the link your friend sent. ModHub opens the pack by itself.</p>
      <label class="lbl" for="shareIn">Or paste a link or code</label>
      <textarea id="shareIn" rows="3" placeholder="https://modhub-mc.github.io/pack#MH1-... or MH1-..." spellcheck="false"></textarea>
      <div class="actions" style="margin-top:10px"><button class="btn go" id="shareOpen">Open</button><button class="btn" id="sharePick">Choose a file (.modhub or .mrpack)</button><input type="file" id="shareFileIn" accept=".modhub,.mrpack" hidden></div>
      <div id="sharePrev"></div>
      <label class="check clip-set"><input type="checkbox" id="clipSet"> When I copy a pack link and come back to ModHub, offer to open it</label>
    </div>
    <div class="foot"><button class="btn quiet" data-close>Close</button></div>
  </div>
</div>
<div class="scrim hidden" id="filesModal" role="dialog" aria-modal="true" aria-labelledby="filesTitle">
  <div class="modal">
    <h2 id="filesTitle">Add files from CurseForge</h2>
    <p class="lede" id="filesLede">Got a mod (.jar), resource pack or shader (.zip) from curseforge.com? Add the file here. ModHub keeps a copy and installs it whenever you install the Minecraft version it's made for.</p>
    <ol class="howto" id="filesHow">
      <li>On <a href="https://www.curseforge.com/minecraft" target="_blank" rel="noopener">curseforge.com</a>, open the mod, resource pack or shader.</li>
      <li>Open its <b>Files</b> tab, pick the file for your Minecraft version, and download it.</li>
      <li>Drop the file below, or drag it anywhere onto ModHub.</li>
    </ol>
    <label class="drop" id="drop"><input type="file" id="fileInput" multiple accept=".jar,.zip" hidden>
      <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 15V3m0 0l-4 4m4-4l4 4M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>
      <b>Drop files here</b><span>or click to choose them</span></label>
    <div id="filesOut"></div>
    <div class="foot"><button class="btn go" data-close>Done</button></div>
  </div>
</div>

<!-- your own item modal -->
<div class="scrim hidden" id="itemModal" role="dialog" aria-modal="true" aria-labelledby="itemTitle">
  <div class="modal" id="itemBody"></div>
</div>

<div class="dropcover hidden" id="dropCover"><div>Drop to add to ModHub</div></div>

<!-- port modal -->
<div class="scrim hidden" id="portModal" role="dialog" aria-modal="true" aria-labelledby="portTitle">
  <div class="modal" id="portBody"></div>
</div>

<div class="toast hidden" id="toast" role="status"></div>

<script>
const T = "__TOKEN__";
let S = null, launcher = null, loader = "fabric", lastResults = [], lastRun = null, portsData = null;
let libKind = "mod";
const KIND = {mod: {one: "mod", many: "mods", title: "Your mods"}, resourcepack: {one: "resource pack", many: "resource packs", title: "Your resource packs"},
              shader: {one: "shader", many: "shaders", title: "Your shaders"}};
const KIND_LABEL = {mod: "Mod", resourcepack: "Resource pack", shader: "Shader"};
const LOADER_NAMES = {fabric: "Fabric", quilt: "Quilt", forge: "Forge", neoforge: "NeoForge"};

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = n => n >= 1e6 ? (n/1e6).toFixed(1).replace(/\.0$/, "") + "M" : n >= 1e3 ? Math.round(n/1e3) + "K" : String(n || 0);
const safeUrl = u => /^https:\/\//.test(u || "") || /^data:image\/png;base64,[A-Za-z0-9+\/=]+$/.test(u || "") ? u : "";
const ico = (m, cls = "ico") => `<div class="${cls}">${safeUrl(m.icon) ? `<img src="${esc(m.icon)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : esc((m.name || "?").trim()[0] || "?")}</div>`;
const link = (m, inner) => safeUrl(m.url) ? `<a href="${esc(m.url)}" target="_blank" rel="noopener" style="color:inherit">${inner}</a>` : inner;
const srcLabel = s => s === "modrinth" ? `<span class="src"><span class="dot mr"></span>Modrinth</span>` : `<span class="src"><span class="dot own"></span>Your file</span>`;

async function api(path, body = {}) {
  const r = await fetch(path, {method: "POST", headers: {"X-Token": T, "Content-Type": "application/json"}, body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({error: r.statusText}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
let toastTimer;
function toast(msg) {
  const t = $("#toast"); t.textContent = msg;
  if (typeof SFX !== "undefined") { if (/^(Added|Installed|Updated|Renamed|Switched|Saved|Synced|Copied)/.test(msg)) SFX.play(/^(Installed|Updated)/.test(msg) ? "done" : "add"); }
  t.classList.add("hidden"); void t.offsetWidth; t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), 3400);
}

/* ---------- navigation ---------- */
let portsPoll;
function go(tab) {
  $$(".nav").forEach(b => b.classList.toggle("on", b.dataset.tab === tab));
  ["home", "library", "discover", "install", "instances", "ports", "settings"].forEach(t => {
    const el = $("#tab-" + t), show = t === tab;
    const wasHidden = el.classList.contains("hidden");
    el.classList.toggle("hidden", !show);
    if (show && wasHidden) { el.classList.remove("enter"); void el.offsetWidth; el.classList.add("enter"); }
  });
  if (typeof settle === "function") settle();
  clearInterval(portsPoll);
  if (tab === "ports") { loadPorts(); portsPoll = setInterval(loadPorts, 4000); }
  if (tab === "install" && S) { updateSteps(); loadCarry(); }
  if (tab === "instances" && S) renderInstances();
  if (tab === "discover" && S && (!discData || discStale)) loadDiscover();
  if (tab === "home" && S) renderHome();
  window.scrollTo(0, 0);
}
$$(".nav").forEach(b => b.onclick = () => go(b.dataset.tab));
document.addEventListener("click", e => { const g = e.target.closest("[data-go]"); if (g) { e.preventDefault(); go(g.dataset.go); } });

/* ---------- library ---------- */
const isFav = m => S.favorites.some(f => f.source === m.source && String(f.id) === String(m.id));

function renderInventory() {
  const all = S.favorites;
  if (all.length) $("#starter").classList.add("hidden");
  if (typeof renderAppBits === "function" && $("#shortcutText").textContent) renderAppBits();
  $("#navLib").textContent = all.length || "";
  const lo = (S.loadouts || []).find(l => l.id === S.active_loadout);
  if (lo && lo.count !== all.length) { lo.count = all.length; if (typeof renderLoadouts === "function") renderLoadouts(); }
  const favs = all.filter(m => (m.kind || "mod") === libKind);
  const K = KIND[libKind];
  $("#invTitle").textContent = favs.length ? `${K.title} (${favs.length})` : K.title;
  $("#libFilter").classList.toggle("hidden", favs.length < 8);
  $("#libFilter").placeholder = `Filter your ${K.many}`;
  const f = $("#libFilter").value.trim().toLowerCase();
  const shown = [...favs].filter(m => !f || m.name.toLowerCase().includes(f)).sort((a, b) => a.name.localeCompare(b.name));
  let h = shown.map(m => {
    const own = m.source === "local";
    const needs = own && !(m.files || []).length;
    return `
    <div class="cell ${own ? "own" : ""}" data-k="${esc(m.source)}:${esc(m.id)}" data-tip="${esc(m.name)}" data-tip-d="${esc(m.desc || "")}" data-tip-h="${own ? "Click to see its files" : m.source === "modrinth" ? "Click to see its page" : ""}" aria-label="${esc(m.name)}" ${own ? `data-own="${esc(m.id)}"` : m.source === "modrinth" ? `data-mp="${esc(m.id)}"` : ""}>
      <div class="slot">
        ${safeUrl(m.icon) ? `<img src="${esc(m.icon)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : `<span class="letter">${esc((m.name || "?")[0])}</span>`}
        ${needs ? `<span class="badge" title="Add its file">File?</span>` : ""}
        <span class="dot ${own ? "own" : "mr"} srcmark" title="${own ? "Your file" : "Modrinth"}"></span>
        <button class="rm" aria-label="Remove ${esc(m.name)}" data-rm="${esc(m.source)}|${esc(m.id)}">
          <svg width="12" height="12" viewBox="0 0 12 12" stroke="currentColor" stroke-width="2"><path d="M2 2l8 8M10 2l-8 8"/></svg></button>
      </div>
      <div class="cap">${own ? esc(m.name) : link(m, esc(m.name))}</div>
    </div>`; }).join("");
  if (!favs.length) {
    h = `<div class="inv-empty">${libKind === "mod"
          ? "Your slots are empty. Import the mods you already play with, or search for new ones above."
          : `No ${KIND[libKind].many} yet. Search Modrinth above, or add one you downloaded from CurseForge.`}</div>` +
        Array.from({length: 7}, () => `<div class="cell ghost"><div class="slot"></div></div>`).join("");
  } else if (!shown.length) {
    h = `<div class="inv-empty">Nothing matches "${esc(f)}".</div>`;
  }
  $("#inv").innerHTML = h;
  $$("[data-rm]").forEach(b => b.onclick = async e => {
    e.stopPropagation();
    const [source, id] = b.dataset.rm.split("|");
    const item = S.favorites.find(x => x.source === source && String(x.id) === id) || {};
    if (source === "local" && (item.files || []).length && !(await askConfirm(`The files you added for it are removed too.`, {title: `Remove ${item.name}?`, ok: "Remove", danger: true}))) return;
    const cell = b.closest(".cell");
    if (cell && !REDUCED) { cell.classList.add("leaving"); await new Promise(r => setTimeout(r, 260)); }
    S.favorites = (await api("/api/favorites/remove", {source, id})).favorites;
    renderInventory(); renderResults(); renderStarter(); toast(`Removed ${item.name}`);
  });
  $$("[data-own]").forEach(c => c.onclick = () => openItem(c.dataset.own));
  $$("#inv [data-mp]").forEach(c => c.onclick = e => { if (e.target.closest(".rm")) return; const m = S.favorites.find(f => f.source === "modrinth" && String(f.id) === c.dataset.mp); if (m) openModPage(m); });
  if (typeof stagger === "function") stagger($("#inv"), ".cell", true);
}
function setKind(k) {
  libKind = k;
  $$("#kindSeg button").forEach(b => { b.classList.toggle("on", b.dataset.kind === k); b.setAttribute("aria-selected", b.dataset.kind === k); });
  $("#q").placeholder = `Search Modrinth for ${KIND[k].many}`;
  $("#shaderHelp").classList.toggle("hidden", k !== "shader");
  $("#boostBtn").classList.toggle("hidden", k !== "mod");
  $("#searchLoader").classList.toggle("hidden", k !== "mod");
  lastResults = []; $("#results").innerHTML = "";
  if ($("#q").value.trim()) search();
  renderInventory();
}
$$("#kindSeg button").forEach(b => b.onclick = () => setKind(b.dataset.kind));
$("#libFilter").oninput = renderInventory;

function renderResults() {
  const box = $("#results");
  if (!lastResults.length) return;
  box.innerHTML = `<div class="results">
    <div class="results-h"><span>${lastResults.length} results for "${esc($("#q").value.trim())}"</span><button class="btn quiet sm" id="clearRes">Clear</button></div>
    ${lastResults.map((m, i) => `
      <div class="res">${ico(m)}
        <div class="body">
          <div class="t"><button class="linkbtn mp-open" data-mpi="${i}">${esc(m.name)}</button> ${srcLabel(m.source)}</div>
          <div class="d">${esc(m.desc)}</div>
          <div class="m">${m.author ? "by " + esc(m.author) + ", " : ""}${fmt(m.downloads)} downloads</div>
        </div>
        ${isFav(m) ? `<span class="added"><svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M2 7.5l3 3 7-7"/></svg>In library</span>`
                   : `<button class="btn sm go" data-add="${i}">Add</button>`}
      </div>`).join("")}
  </div>`;
  if (typeof stagger === "function") stagger($("#results"), ".res");
  $$("#results [data-mpi]").forEach(b => b.onclick = () => openModPage(lastResults[+b.dataset.mpi]));
  $("#clearRes").onclick = () => { lastResults = []; $("#results").innerHTML = ""; $("#q").value = ""; $("#q").focus(); };
  $$("[data-add]").forEach(b => b.onclick = async () => {
    b.disabled = true;
    const m = lastResults[+b.dataset.add];
    S.favorites = (await api("/api/favorites/add", {mod: {...m, kind: m.kind || libKind}})).favorites;
    renderInventory(); renderResults();
  });
}

let searchTimer, searchSeq = 0;
async function search() {
  const qtext = $("#q").value.trim();
  if (!qtext) { lastResults = []; $("#results").innerHTML = ""; return; }
  const seq = ++searchSeq;
  $("#results").innerHTML = `<div class="results"><div class="results-h"><span><span class="spin"></span>&nbsp; Searching Modrinth</span></div>` +
    Array.from({length: 3}, () => `<div class="skel"><i></i><span><i style="height:12px;width:40%"></i><i style="height:10px;width:75%"></i></span></div>`).join("") + `</div>`;
  try {
    const r = await api("/api/search", {q: qtext, loader: libKind === "mod" ? $("#searchLoader").value : "", kind: libKind});
    if (seq !== searchSeq) return;
    lastResults = r.results;
    if (!lastResults.length) $("#results").innerHTML = `<div class="results"><div class="results-h">Nothing found for "${esc(qtext)}". Try a shorter name.</div></div>`;
    else renderResults();
    if (r.errors.length) $("#results").insertAdjacentHTML("afterbegin", `<div class="banner warn"><div class="grow"><b>Some results are missing</b><p>${r.errors.map(esc).join("<br>")}</p></div></div>`);
  } catch (e) {
    $("#results").innerHTML = `<div class="banner err"><div class="grow"><b>Search didn't work</b><p>${esc(e.message)}</p></div></div>`;
  }
}
$("#q").addEventListener("input", () => { clearTimeout(searchTimer); if ($("#q").value.trim().startsWith("/")) return; searchTimer = setTimeout(search, 350); });
$("#q").addEventListener("keydown", e => { if (e.key === "Enter") { clearTimeout(searchTimer); if (runCommand($("#q").value)) { $("#q").value = ""; return; } search(); } });
$("#searchLoader").onchange = search;

/* ---------- modals ---------- */
function openModal(id) { $(id).classList.remove("hidden"); }
// ModHub's own "are you sure?" box, instead of the browser's plain one. Resolves true or false.
function askConfirm(msg, {ok = "OK", cancel = "Cancel", danger = false, title = ""} = {}) {
  return new Promise(resolve => {
    const prevFocus = document.activeElement;
    const el = document.createElement("div");
    el.className = "ask-scrim";
    el.innerHTML = `<div class="ask" role="alertdialog" aria-modal="true" aria-labelledby="askT">
      ${title ? `<h3 id="askT">${esc(title)}</h3><p>${esc(msg)}</p>` : `<p id="askT" class="solo">${esc(msg)}</p>`}
      <div class="ask-foot"><button class="btn quiet" data-a="no">${esc(cancel)}</button><button class="btn ${danger ? "danger" : "go"}" data-a="yes">${esc(ok)}</button></div></div>`;
    document.body.appendChild(el);
    const done = v => {
      document.removeEventListener("keydown", key, true);
      el.classList.add("out"); setTimeout(() => el.remove(), 160);
      if (prevFocus && prevFocus.focus) prevFocus.focus();
      resolve(v);
    };
    const key = e => {
      if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); done(false); }
      else if (e.key === "Enter" && document.activeElement && document.activeElement.dataset.a !== "no") { e.preventDefault(); e.stopPropagation(); done(true); }
    };
    document.addEventListener("keydown", key, true);
    el.addEventListener("click", e => { const a = e.target.closest("[data-a]"); if (a) done(a.dataset.a === "yes"); else if (e.target === el) done(false); });
    setTimeout(() => el.querySelector('[data-a="yes"]').focus(), 20);
  });
}
function closeModals() { $$(".scrim").forEach(m => m.classList.add("hidden")); }
document.addEventListener("click", e => { if (e.target.matches("[data-close]") || e.target.classList.contains("scrim")) closeModals(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") { const z = $(".mp-zoom"); if (z) { z.remove(); return; } closeModals(); } });

const FOLDER_ICON = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>`;
let modFolders = null;
async function loadModFolders() {
  try { modFolders = (await api("/api/mod_folders")).folders; } catch (e) { modFolders = []; }
  return modFolders;
}
function folderList(folders, btnLabel = "Import") {
  if (!folders.length) return "";
  return `<div class="folders">${folders.map((f, i) => `
    <div class="folder"><div class="fico">${FOLDER_ICON}</div>
      <div class="body"><div class="t">${esc(f.name)}</div><div class="s">${esc(f.launcher)}, ${f.count} ${f.count === 1 ? "mod" : "mods"}</div></div>
      <button class="btn sm go" data-impf="${i}">${btnLabel}</button></div>`).join("")}</div>`;
}
async function renderStarter() {
  // first run: offer the folders we found right on the Library page
  const box = $("#starter");
  if (S.favorites.length) { box.classList.add("hidden"); return; }
  const folders = modFolders || await loadModFolders();
  box.classList.remove("hidden");
  box.innerHTML = `<div class="starter">
    <h3>Start with the mods you already have</h3>
    <p class="lede">${folders.length ? "ModHub found these mods folders on your computer. Import one to fill your library." : "Choose the mods folder of a launcher you play with, and ModHub adds those mods to your library."}</p>
    ${folderList(folders.slice(0, 5))}
    <div class="actions" style="margin-top:12px"><button class="btn" id="starterBrowse">${folders.length ? "Choose a different folder" : "Choose a folder"}</button></div>
  </div>`;
  box.querySelectorAll("[data-impf]").forEach(b => b.onclick = () => doImport(folders[+b.dataset.impf].path, box));
  $("#starterBrowse").onclick = async () => { const path = await browse("folder", "Choose a mods folder to import"); if (path) doImport(path, box); };
}
async function openImport() {
  $("#importOut").innerHTML = ""; openModal("#importModal");
  $("#impFolders").innerHTML = `<p class="now"><span class="spin"></span>&nbsp; Looking for mods folders</p>`;
  const folders = await loadModFolders();
  $("#impFolders").innerHTML = folders.length ? `<p class="help" style="margin:0 0 10px">Found on your computer:</p>` + folderList(folders) : "";
  $$("#impFolders [data-impf]").forEach(b => b.onclick = () => doImport(folders[+b.dataset.impf].path, $("#importOut")));
}
$("#impBrowse").onclick = async () => { const path = await browse("folder", "Choose a mods folder to import"); if (path) doImport(path, $("#importOut")); };
$("#importGo").onclick = () => doImport($("#importPath").value, $("#importOut"));

async function doImport(folder, outEl) {
  if (outEl && outEl.id === "starter") outEl = $("#importNote");  // the welcome panel goes away once mods are added
  outEl.insertAdjacentHTML("beforeend", "");
  const status = document.createElement("div");
  status.innerHTML = `<p class="now"><span class="spin"></span>&nbsp; Reading your mods</p>`;
  outEl.querySelectorAll(".banner, .now").forEach(n => n.remove());
  outEl.appendChild(status);
  $$("[data-impf]").forEach(b => b.disabled = true);
  try {
    const {job} = await api("/api/import", {folder});
    const res = await follow(job);
    let h = `<div class="banner"><div class="grow"><b>Added ${res.added.length} to your library</b><p>${res.already ? res.already + " were already in it. " : ""}${res.loader ? "These are " + LOADER_NAMES[res.loader] + " mods, so ModHub will install " + LOADER_NAMES[res.loader] + " versions. Resource packs and shaders in that instance were added too." : ""}</p></div></div>`;
    if (res.unknown.length) h += `<div class="banner warn"><div class="grow"><b>${res.unknown.length} ${res.unknown.length === 1 ? "file isn't" : "files aren't"} on Modrinth</b>
      <p>Probably from CurseForge: ${res.unknown.map(u => esc(u.name)).join(", ")}. Keep them as your own files so ModHub can install them too.</p>
      <div class="row" style="margin-top:10px;align-items:center"><span class="help" style="margin:0">They're for</span>
        <select class="keepVer" style="width:190px;height:34px">${versionOptions(res.folder_version || "unknown")}</select>
        <button class="btn sm go keepBtn">Keep them</button></div></div></div>`;
    status.innerHTML = h;
    const kb = status.querySelector(".keepBtn");
    if (kb) kb.onclick = async () => {
      const ver = status.querySelector(".keepVer").value;
      kb.disabled = true;
      try {
        const r = await api("/api/local/add_paths", {paths: res.unknown.map(u => u.path), version: ver === "unknown" ? null : ver});
        S.favorites = r.favorites; renderInventory();
        kb.closest(".banner").outerHTML = `<div class="banner"><div class="grow"><b>Kept ${r.added.length} as your own files</b><p>Click one in your library to see or change its Minecraft version.</p></div></div>`;
      } catch (e) { toast(e.message); kb.disabled = false; }
    };
    S = await api("/api/state");
    if (res.loader) setLoader(res.loader);
    renderInventory(); renderResults(); renderStarter();
    toast(`Added ${res.added.length} to your library`);
  } catch (e) {
    status.innerHTML = `<div class="banner err"><div class="grow"><b>Import didn't work</b><p>${esc(e.message)}</p></div></div>`;
  }
  $$("[data-impf]").forEach(b => b.disabled = false);
}

/* native folder / file picker */
async function browse(kind, title, start = "") {
  try { return (await api("/api/pick", {kind, title, start})).path; }
  catch (e) { toast(e.message); return null; }
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-browse]"); if (!b) return;
  const input = $(b.dataset.browse);
  b.disabled = true;
  const path = await browse(b.dataset.kind || "folder", b.dataset.title || "Choose a folder", input.value);
  b.disabled = false;
  if (path) { input.value = path; input.dispatchEvent(new Event("input")); }
});

/* ---------- your own files ---------- */
let filesTarget = null;
function versionOptions(current) {
  const rel = (S.versions || []).filter(v => v.type === "release").map(v => v.v).slice(0, 50);
  const list = [...rel];
  if (current && !["any", "unknown"].includes(current) && !list.includes(current)) list.unshift(current);
  return `${current === "unknown" || !current ? `<option value="unknown" selected>Choose version</option>` : ""}
    <option value="any" ${current === "any" ? "selected" : ""}>Any version</option>` +
    list.map(v => `<option value="${esc(v)}" ${v === current ? "selected" : ""}>Minecraft ${esc(v)}</option>`).join("");
}
function openFiles(target = null) {
  filesTarget = target;
  $("#filesOut").innerHTML = "";
  if (target) {
    $("#filesTitle").textContent = target.version ? `Add ${target.name} for ${target.version}` : `Add a file for ${target.name}`;
    $("#filesLede").innerHTML = `Download the ${target.version ? "Minecraft " + esc(target.version) + " " : ""}file for ${esc(target.name)}${safeUrl(target.url) ? ` from <a href="${esc(target.url)}" target="_blank" rel="noopener">its page</a>` : " from curseforge.com"}, then drop it here.`;
    $("#filesHow").classList.add("hidden");
  } else {
    $("#filesTitle").textContent = "Add files from CurseForge";
    $("#filesLede").textContent = "Got a mod (.jar), resource pack or shader (.zip) from curseforge.com? Add the file here. ModHub keeps a copy and installs it whenever you install the Minecraft version it's made for.";
    $("#filesHow").classList.remove("hidden");
  }
  openModal("#filesModal");
}
async function uploadFiles(files) {
  const target = filesTarget;
  for (const file of files) {
    const row = document.createElement("div");
    row.className = "frow";
    row.innerHTML = `<span class="spin"></span><div class="body"><div class="t">${esc(file.name)}</div><div class="s">Adding</div></div>`;
    $("#filesOut").appendChild(row);
    try {
      const qs = target ? `?item=${encodeURIComponent(target.id)}` + (target.version ? `&version=${encodeURIComponent(target.version)}` : "") : "";
      const r = await fetch("/api/local/upload" + qs, {method: "POST", headers: {"X-Token": T, "X-Filename": encodeURIComponent(file.name)}, body: file});
      const j = await r.json().catch(() => ({error: r.statusText}));
      if (!r.ok) throw new Error(j.error || r.statusText);
      if (j.restored) {
        const {restored, ...st} = j; S = st; renderAll();
        row.innerHTML = `<div class="body"><div class="t">${esc(file.name)}</div><div class="s" style="color:var(--ready)">Restored your library from this backup. Nothing was removed.</div></div>`;
        showRestored(restored);
        continue;
      }
      if (j.share) {
        row.innerHTML = `<div class="body"><div class="t">${esc(file.name)}</div><div class="s">A shared modpack. Opening it...</div></div>`;
        closeModals(); openShare("get"); showSharePreview(j.share);
        continue;
      }
      S.favorites = j.favorites;
      const it = j.item, v = j.version || "unknown";
      row.innerHTML = `${ico(it)}<div class="body"><div class="t">${esc(it.name)}</div><div class="s">${KIND_LABEL[it.kind] || "Mod"}, ${esc(j.file)}</div></div>
        <select class="${v === "unknown" ? "unset" : ""}" aria-label="Minecraft version for ${esc(it.name)}">${versionOptions(v)}</select>`;
      row.querySelector("select").onchange = async ev => {
        ev.target.classList.toggle("unset", ev.target.value === "unknown");
        S.favorites = (await api("/api/local/version", {id: it.id, file: j.file, version: ev.target.value})).favorites;
        toast(`${it.name} set to ${ev.target.value === "any" ? "any version" : "Minecraft " + ev.target.value}`);
      };
      if (v === "unknown") row.insertAdjacentHTML("afterend", `<p class="help" style="color:var(--amber);margin:4px 2px 0">ModHub couldn't tell which Minecraft version this is for. Pick it from the list.</p>`);
    } catch (e) {
      row.innerHTML = `<div class="body"><div class="t">${esc(file.name)}</div><div class="s" style="color:var(--missing)">${esc(e.message)}</div></div>`;
    }
  }
  renderInventory(); renderStarter();
  if (lastRun && target) toast("Added. Choose Install again to use it");
}
$("#fileInput").onchange = e => { uploadFiles([...e.target.files]); e.target.value = ""; };
const dropEl = $("#drop");
["dragenter", "dragover"].forEach(ev => dropEl.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); dropEl.classList.add("over"); }));
["dragleave", "drop"].forEach(ev => dropEl.addEventListener(ev, e => { e.preventDefault(); dropEl.classList.remove("over"); }));
dropEl.addEventListener("drop", e => { e.stopPropagation(); uploadFiles([...e.dataTransfer.files]); });
// drop anywhere in ModHub
let dragDepth = 0;
const hasFiles = e => [...(e.dataTransfer?.types || [])].includes("Files");
document.addEventListener("dragenter", e => { if (!hasFiles(e)) return; e.preventDefault(); dragDepth++; if ($("#filesModal").classList.contains("hidden")) $("#dropCover").classList.remove("hidden"); });
document.addEventListener("dragover", e => { if (hasFiles(e)) e.preventDefault(); });
document.addEventListener("dragleave", () => { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) $("#dropCover").classList.add("hidden"); });
document.addEventListener("drop", e => {
  if (!hasFiles(e)) return;
  e.preventDefault(); dragDepth = 0; $("#dropCover").classList.add("hidden");
  if ($("#filesModal").classList.contains("hidden")) openFiles();
  uploadFiles([...e.dataTransfer.files]);
});

function openItem(id) {
  const it = S.favorites.find(f => f.source === "local" && f.id === id);
  if (!it) return;
  const files = it.files || [];
  $("#itemBody").innerHTML = `
    <div class="row" style="align-items:center;gap:14px">${ico(it)}<div><h2 id="itemTitle" style="margin:0">${esc(it.name)}</h2>
      <p class="help" style="margin:2px 0 0">${KIND_LABEL[it.kind] || "Mod"} you added yourself${safeUrl(it.url) ? `. <a href="${esc(it.url)}" target="_blank" rel="noopener">Open its page</a>` : ""}</p></div></div>
    <p class="lede" style="margin-top:16px">${files.length ? "ModHub installs the file that matches the Minecraft version you pick. Add one file per version you play." : "This came from CurseForge, so ModHub needs its file. Download it from CurseForge and add it here."}</p>
    <div id="itemFiles">${files.map(f => `
      <div class="frow"><div class="body"><div class="t">${esc(f.file)}</div><div class="s">Added ${esc((f.added || "").slice(0, 10))}</div></div>
        <select data-ver="${esc(f.file)}" class="${f.version === "unknown" ? "unset" : ""}">${versionOptions(f.version)}</select>
        <button class="btn sm quiet" data-rmf="${esc(f.file)}">Remove</button></div>`).join("")}</div>
    <div class="foot"><button class="btn" id="itemAdd">Add a file</button><button class="btn go" data-close>Done</button></div>`;
  openModal("#itemModal");
  $$("#itemFiles [data-ver]").forEach(sel => sel.onchange = async () => {
    sel.classList.toggle("unset", sel.value === "unknown");
    S.favorites = (await api("/api/local/version", {id, file: sel.dataset.ver, version: sel.value})).favorites;
    toast("Saved");
  });
  $$("#itemFiles [data-rmf]").forEach(b => b.onclick = async () => {
    S.favorites = (await api("/api/local/remove_file", {id, file: b.dataset.rmf})).favorites;
    renderInventory(); openItem(id);
  });
  $("#itemAdd").onclick = () => { closeModals(); openFiles({id, name: it.name, url: it.url, version: null}); };
}

/* ---------- jobs ---------- */
async function follow(id, onUpdate) {
  let since = 0;
  for (;;) {
    const v = await api("/api/job", {id, since});
    since = v.next;
    if (onUpdate) onUpdate(v);
    if (v.done) { if (v.error) throw new Error(v.error); return v.result; }
    await new Promise(r => setTimeout(r, 400));
  }
}

/* ---------- install ---------- */
let showAllLaunchers = false;
function getVersion() { return $("#verSel").value === "__other" || !$("#verSel").options.length ? $("#verOther").value.trim() : $("#verSel").value; }
function renderVersions(selected) {
  const snaps = $("#snap").checked;
  const list = (S.versions || []).filter(v => snaps || v.type === "release").slice(0, 60).map(v => v.v);
  const want = selected || getVersion() || (S.last || {}).version || list[0] || "";
  const sel = $("#verSel");
  if (!list.length) { sel.classList.add("hidden"); $("#verOther").classList.remove("hidden"); $("#verOther").value = want; return; }
  sel.classList.remove("hidden");
  const opts = list.map((v, i) => `<option value="${esc(v)}">${esc(v)}${v === S.new_version ? " (new!)" : i === 0 && !snaps ? " (newest)" : ""}</option>`);
  sel.innerHTML = opts.join("") + `<option value="__other">Other version...</option>`;
  if (want && list.includes(want)) { sel.value = want; $("#verOther").classList.add("hidden"); }
  else if (want) { sel.value = "__other"; $("#verOther").classList.remove("hidden"); $("#verOther").value = want; }
}
$("#verSel").onchange = () => {
  const other = $("#verSel").value === "__other";
  $("#verOther").classList.toggle("hidden", !other);
  if (other) $("#verOther").focus();
  updateSteps();
};
$("#verOther").addEventListener("input", updateSteps);
$("#snap").onchange = () => renderVersions();

function setLoader(l) {
  loader = l;
  $$("#loaderSeg button").forEach(b => { b.classList.toggle("on", b.dataset.loader === l); b.setAttribute("aria-checked", b.dataset.loader === l); });
  $("#loaderName").textContent = LOADER_NAMES[l];
  if (typeof settle === "function") settle();
}
$$("#loaderSeg button").forEach(b => b.onclick = () => { setLoader(b.dataset.loader); updateSteps(); });
$("#changeLoader").onclick = () => { $("#more").open = true; $("#loaderSeg button.on").focus(); };

function renderLaunchers() {
  const found = S.launchers.filter(l => l.found);
  let shown = S.launchers;
  if (!showAllLaunchers && found.length) {
    shown = S.launchers.filter(l => l.found || l.id === "folder" || l.id === launcher);
  }
  $("#moreLaunchers").classList.toggle("hidden", shown.length === S.launchers.length);
  $("#launchers").innerHTML = shown.map(l => `
    <button class="lopt ${l.id === launcher ? "on" : ""}" data-l="${l.id}" role="radio" aria-checked="${l.id === launcher}">
      <span class="radio"></span>
      <span><span class="t">${esc(l.name)}${l.found ? `<span class="tag-found">On this computer</span>` : ""}</span>
      <span class="d" style="display:block">${esc(l.desc)}</span></span>
    </button>`).join("");
  $$(".lopt").forEach(c => c.onclick = () => { launcher = c.dataset.l; renderLaunchers(); updateSteps(); });
}
$("#moreLaunchers").onclick = () => { showAllLaunchers = true; renderLaunchers(); };

let inameOwn = false;
$("#iname").addEventListener("input", () => { inameOwn = $("#iname").value.trim() !== "" && $("#iname").value.trim() !== $("#iname").placeholder; });
function updateSteps() {
  const gv = getVersion();
  const l = S.launchers.find(x => x.id === launcher);
  const lo = (S.loadouts || []).find(l => l.id === S.active_loadout);
  const autoName = ((lo && lo.name !== "My mods" ? lo.name : "ModHub") + " " + (gv || "")).trim();
  $("#iname").placeholder = autoName;
  if (!inameOwn) $("#iname").value = autoName;  // named after the loadout, unless you typed your own
  const what = S.favorites.length ? `Install ${countText(S.favorites).replace("resource pack", "pack")}` : "Install mods";
  $("#installBtn").textContent = l ? `${what} to ${l.id === "folder" ? "a folder" : l.name}` : what;
  $("#folderRow").classList.toggle("hidden", !(l && l.folder));
  if (carryLoaded) $("#carryBlock").classList.toggle("hidden", launcher === "lunar" || !$("#carryFrom").options.length);
  if (l && l.folder) {
    const saved = (S.last.folders || {})[launcher];
    if (saved && !$("#folder").value) $("#folder").value = saved;
    $("#folderHelp").textContent = launcher === "lunar"
      ? "Choose Lunar's Fabric mods folder. In Lunar it's under Settings, then Mods. Lunar runs Fabric mods only."
      : "Choose the mods folder of the instance you want to fill. Click Browse to pick it.";
  }
}
$("#folder").addEventListener("input", updateSteps);

function resultRow(i, gv, extra = "") {
  const stateTxt = {ready: ["ready", i.ported ? "Your port" : "Ready"], not_ready: ["missing", "Not out yet"], manual: ["attn", "Download by hand"],
                    needs_file: ["attn", `Needs a file for ${gv}`], failed: ["missing", "Download failed"], duplicate: ["skip", "Skipped"]}[i.status] || ["skip", i.status];
  const sub = [i.dep_of.length ? "Needed by " + i.dep_of.join(", ") : "", i.notes.join(". ")].filter(Boolean).join(". ");
  return `<div class="li">${ico(i)}
    <div class="body"><div class="t">${link(i, esc(i.name))}</div>${sub ? `<div class="s">${esc(sub)}</div>` : ""}</div>
    ${i.version && i.status !== "not_ready" ? `<span class="v">${esc(i.version)}</span>` : ""}
    <span class="state ${stateTxt[0]}">${stateTxt[1]}</span>${extra}</div>`;
}
function countText(items) {
  const n = k => items.filter(i => (i.kind || "mod") === k).length;
  const m = n("mod"), r = n("resourcepack"), sh = n("shader");
  const parts = [];
  if (m || (!r && !sh)) parts.push(`${m} ${m === 1 ? "mod" : "mods"}`);
  if (r) parts.push(`${r} resource ${r === 1 ? "pack" : "packs"}`);
  if (sh) parts.push(`${sh} ${sh === 1 ? "shader" : "shaders"}`);
  return parts.length > 2 ? parts.slice(0, -1).join(", ") + " and " + parts[parts.length - 1] : parts.join(" and ");
}
function renderOutcome(res, gv, kind, l) {
  const by = s => res.items.filter(i => i.status === s);
  const ready = by("ready"), missing = by("not_ready"), attn = [...by("needs_file"), ...by("failed")], skipped = by("duplicate");
  let h = "";
  if (kind === "install") {
    h += `<div class="banner"><div class="grow"><b>Installed ${countText(ready)} for Minecraft ${esc(gv)}</b><p>${esc(res.message)}${res.brought && res.brought.length ? ` Brought along: ${esc(res.brought.join(", "))}.` : ""}</p></div>
      ${res.open ? `<button class="btn sm" id="openBtn">Show in folder</button>` : ""}</div>`;
  } else {
    h += `<div class="banner ${ready.length ? "" : "warn"}"><div class="grow"><b>${ready.length} of ${res.items.length} ready for Minecraft ${esc(gv)}</b><p>Nothing was installed. Pick a launcher and choose Install when you're happy.</p></div></div>`;
  }
  if (kind === "install" && ready.some(i => i.kind === "shader")) {
    h += `<p class="help" style="margin-top:12px">To use your shaders: start the game, then Options, Video Settings, Shader Packs.</p>`;
  }
  if (missing.length) {
    h += `<div class="group"><div class="group-h"><h3>Not out for ${esc(gv)} yet</h3><span class="count">${missing.length}</span></div>
      <p class="lede" style="font-size:14px;margin:-4px 0 12px">${kind === "install" ? "ModHub keeps an eye on these and tells you when they come out, so you can add them with one click." : "Choose Install again later to pick up updates."} Or have ${feat("modport") ? "ModHub" : "Claude"} port a mod for you now.</p>
      <div class="list">${missing.map(i => resultRow(i, gv, i.kind === "mod" && i.source === "modrinth" ? ` <button class="btn sm" data-port="${esc(i.key)}">${feat("modport") ? "Port with ModHub" : "Port with Claude"}</button>` : "")).join("")}</div></div>`;
  }
  if (attn.length) {
    h += `<div class="group"><div class="group-h"><h3>Needs you</h3><span class="count">${attn.length}</span></div>
      <div class="list">${attn.map(i => resultRow(i, gv, i.status === "needs_file" ? `${safeUrl(i.url) ? ` <a class="btn sm quiet" href="${esc(i.url)}" target="_blank" rel="noopener">Open page</a>` : ""} <button class="btn sm go" data-addfile="${esc(i.id)}">Add file</button>` : "")).join("")}</div></div>`;
  }
  if (ready.length) {
    h += `<div class="group"><div class="group-h"><h3>${kind === "install" ? "Installed" : "Ready"}</h3><span class="count">${ready.length}</span></div>
      <div class="list"><div class="chips">${ready.map(i => `<span class="chip ${i.ported ? "port" : ""}" title="${esc(i.version)}${i.dep_of.length ? " (needed by " + esc(i.dep_of.join(", ")) + ")" : ""}">${ico(i)}${esc(i.name)}</span>`).join("")}</div></div></div>`;
  }
  if (skipped.length) {
    h += `<p class="help" style="margin-top:14px">Skipped ${skipped.map(i => esc(i.name)).join(", ")}: the same mod was already in the list.</p>`;
  }
  $("#outcome").innerHTML = h;
  stagger($("#outcome"), ".banner, .group, .help");
  if (res.open) $("#openBtn").onclick = () => api("/api/open", {path: res.open}).catch(e => toast(e.message));
  $$("[data-addfile]").forEach(b => b.onclick = () => {
    const it = res.items.find(i => String(i.id) === b.dataset.addfile);
    openFiles({id: it.id, name: it.name, url: it.url, version: gv});
  });
  $$("[data-port]").forEach(b => b.onclick = () => {
    const it = res.items.find(i => i.key === b.dataset.port);
    openPort(it, gv, loader);
  });
}

async function runJob(kind) {
  const gv = getVersion();
  const l = S.launchers.find(x => x.id === launcher);
  if (!gv) { $("#outcome").innerHTML = `<div class="banner err"><div class="grow"><b>Choose a Minecraft version first</b><p>Pick one from the list at the top.</p></div></div>`; return; }
  if (kind === "install" && !l) { $("#outcome").innerHTML = `<div class="banner err"><div class="grow"><b>Choose where your mods should go</b><p>Pick a launcher above.</p></div></div>`; return; }
  if (kind === "install" && l.folder && !$("#folder").value.trim()) { $("#outcome").innerHTML = `<div class="banner err"><div class="grow"><b>Choose the mods folder</b><p>Click Browse next to Mods folder.</p></div></div>`; return; }
  const body = {version: gv, loader, launcher, name: $("#iname").value.trim() || $("#iname").placeholder, folder: $("#folder").value.trim(),
                settings_from: $("#carryOn").checked && !$("#carryBlock").classList.contains("hidden") && launcher !== "lunar" ? $("#carryFrom").value : ""};
  $("#checkBtn").disabled = $("#installBtn").disabled = true;
  $("#progress").classList.remove("hidden"); $("#log").textContent = ""; $("#barFill").style.width = "0"; $("#outcome").innerHTML = "";
  $("#now").textContent = kind === "install" ? "Starting" : "Checking your mods";
  liveReset(kind === "install" ? `Installing for Minecraft ${gv}` : `Checking Minecraft ${gv}`);
  try {
    const {job} = await api(kind === "install" ? "/api/install" : "/api/check", body);
    const res = await follow(job, v => {
      if (v.lines.length) {
        $("#log").textContent += v.lines.join("\n") + "\n";
        const now = $("#now"); now.classList.add("swap");
        setTimeout(() => { now.textContent = v.lines[v.lines.length - 1].trim(); now.classList.remove("swap"); }, 90);
        liveLines(v.lines);
      }
      $("#barFill").style.width = (v.progress * 100) + "%";
      liveProgress(v.progress);
    });
    await liveDone();
    $("#progress").classList.add("hidden");
    lastRun = {res, gv, kind};
    if (kind === "install") { refreshVersions(); api("/api/state").then(r => { S = r; renderInstances(); renderCatchUp(); renderLoadouts(); }).catch(() => {}); }
    renderOutcome(res, gv, kind, l);
    if (kind === "install") {
      const shown = showProblems(res.problems, {instanceId: res.install_id, export: res.export, name: body.name});
      if (!shown || !res.problems.some(p => p.status === "open")) burst($("#installBtn"));
    }
  } catch (e) {
    $("#progress").classList.add("hidden");
    $("#outcome").innerHTML = `<div class="banner err"><div class="grow"><b>${kind === "install" ? "Install didn't finish" : "Check didn't finish"}</b><p>${esc(e.message)}</p></div></div>`;
  }
  $("#checkBtn").disabled = $("#installBtn").disabled = false;
}
$("#checkBtn").onclick = () => runJob("check");
$("#installBtn").onclick = () => runJob("install");

/* ---------- how to get Claude Code (and Git and Java) ---------- */
const CC_STEPS = {
  Windows: {name: "Windows", steps: [
    ["Check your Claude plan", `Claude Code comes with a paid Claude plan (Pro, Max or higher) or a Claude Console account. The free plan doesn't include it.`],
    ["Open PowerShell", `Press the Start button, type <b>PowerShell</b> and open it.`],
    ["Install Claude Code", `Paste this and press Enter. It shows no progress while it downloads, so give it a minute.`, "irm https://claude.ai/install.ps1 | iex"],
    ["Check it worked", `Close PowerShell, open a new one, and run this. It should print a version number.`, "claude --version"],
    ["Sign in", `Run <code>claude</code> once and follow the sign-in page that opens in your browser. Then close it.`],
    ["Install Git", `Download <a href="https://git-scm.com/downloads/win" target="_blank" rel="noopener">Git for Windows</a> and install it with the default options. ModHub uses it to download the mod's code.`],
    ["Install Java", `Get Java 21 from <a href="https://adoptium.net/" target="_blank" rel="noopener">Adoptium</a> and install it. Claude will say if a mod needs a different version.`]],
    alt: `Rather not use a terminal? Claude Code also has a <a href="https://claude.ai/claude-code/desktop-download?platform=win" target="_blank" rel="noopener">desktop app</a>, but ModHub needs the command version above.`},
  Darwin: {name: "Mac", steps: [
    ["Check your Claude plan", `Claude Code comes with a paid Claude plan (Pro, Max or higher) or a Claude Console account. The free plan doesn't include it.`],
    ["Open Terminal", `Press Command and Space, type <b>Terminal</b> and open it.`],
    ["Install Claude Code", `Paste this and press Enter. It shows no progress while it downloads, so give it a minute.`, "curl -fsSL https://claude.ai/install.sh | bash"],
    ["Check it worked", `Open a new Terminal window and run this. It should print a version number.`, "claude --version"],
    ["Sign in", `Run <code>claude</code> once and follow the sign-in page that opens in your browser. Then close it.`],
    ["Install Git", `Run this. If your Mac offers to install the developer tools, choose Install.`, "git --version"],
    ["Install Java", `Get Java 21 from <a href="https://adoptium.net/" target="_blank" rel="noopener">Adoptium</a> and install it. Claude will say if a mod needs a different version.`]],
    alt: `Use Homebrew? <code>brew install --cask claude-code</code> works too.`},
  Linux: {name: "Linux", steps: [
    ["Check your Claude plan", `Claude Code comes with a paid Claude plan (Pro, Max or higher) or a Claude Console account. The free plan doesn't include it.`],
    ["Open a terminal", `Open your terminal app.`],
    ["Install Claude Code", `Paste this and press Enter. It shows no progress while it downloads, so give it a minute.`, "curl -fsSL https://claude.ai/install.sh | bash"],
    ["Check it worked", `Open a new terminal and run this. It should print a version number.`, "claude --version"],
    ["Sign in", `Run <code>claude</code> once and follow the sign-in page that opens in your browser. Then close it.`],
    ["Install Git and Java", `On Ubuntu or Debian, run this. On other systems, use your package manager.`, "sudo apt install git openjdk-21-jdk"]],
    alt: ""},
};
function ccGuide(t, open) {
  const mine = CC_STEPS[S.platform] ? S.platform : "Windows";
  const tab = os => `<ol class="cc-steps">${CC_STEPS[os].steps.map(([h, p, cmd]) => {
      const done = (h === "Install Claude Code" || h === "Check it worked") ? t.claude : h.startsWith("Install Git") ? t.git : h === "Install Java" ? t.java : false;
      return `<li class="${done ? "done" : ""}"><b>${h}</b>${done ? ' <span class="cc-ok">Done</span>' : ""}<p>${p}</p>${cmd ? `<div class="cmd"><code>${esc(cmd)}</code><button class="btn sm" data-copy="${esc(cmd)}">Copy</button></div>` : ""}</li>`;
    }).join("")}</ol>${CC_STEPS[os].alt ? `<p class="help">${CC_STEPS[os].alt}</p>` : ""}`;
  return `<details class="ccguide" ${open ? "open" : ""}><summary>How do I get Claude Code?</summary>
    <div class="cc-tabs" role="tablist">${Object.entries(CC_STEPS).map(([k, v]) => `<button role="tab" data-cctab="${k}" class="${k === mine ? "on" : ""}">${v.name}</button>`).join("")}</div>
    ${Object.keys(CC_STEPS).map(k => `<div class="cc-pane ${k === mine ? "" : "hidden"}" data-ccpane="${k}">${tab(k)}</div>`).join("")}
    <div class="cc-foot"><span class="help">Done? Check again, no restart needed.</span><button class="btn sm" data-cccheck>Check again</button></div>
  </details>`;
}
function wireCcGuide(root, onCheck) {
  root.querySelectorAll("[data-cctab]").forEach(b => b.onclick = () => {
    root.querySelectorAll("[data-cctab]").forEach(x => x.classList.toggle("on", x === b));
    root.querySelectorAll("[data-ccpane]").forEach(x => x.classList.toggle("hidden", x.dataset.ccpane !== b.dataset.cctab));
  });
  root.querySelectorAll(".ccguide [data-copy]").forEach(b => b.onclick = () => navigator.clipboard.writeText(b.dataset.copy).then(() => { b.textContent = "Copied"; setTimeout(() => b.textContent = "Copy", 1500); }));
  const c = root.querySelector("[data-cccheck]"); if (c) c.onclick = onCheck;
}


/* ---------- Port with ModHub (beta): a free Gemini key, or Claude Code if you have it ---------- */
const GEMINI_GUIDE = `<details class="howto"><summary>How do I get a free Gemini key?</summary>
  <ol>
    <li><b>Open Google AI Studio.</b> Go to <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">aistudio.google.com/apikey</a> and sign in with any Google account. It's free, and there's no card to add.</li>
    <li><b>Make a key.</b> Choose <b>Create API key</b>. If it asks for a project, pick the one it suggests or make a new one.</li>
    <li><b>Copy the key</b> and paste it in here, then choose Save. ModHub checks it works and keeps it on this computer only.</li>
  </ol>
  <p class="help">The free tier has a daily limit. If a big port uses it up, ModHub pauses and you can continue once it resets. To do the port, the mod's public source code is sent to Gemini, and Google may use free-tier requests to improve its products.</p>
</details>`;
function aiKeyBox(st, onSaved) {
  const box = document.createElement("div");
  box.className = "ckey";
  const draw = () => {
    box.innerHTML = st.has_key
      ? `<div class="ckey-on" title="Your key stays on this computer"><span class="ck-dot"></span><span class="ck-txt">Gemini key <code>••••${esc(st.key_end)}</code></span><button class="btn sm quiet" data-ck="change">Change</button><button class="btn sm quiet" data-ck="remove">Remove</button></div>`
      : `<div class="ckey-in"><input type="password" id="ckIn" placeholder="Paste your free Gemini key" autocomplete="off" spellcheck="false"><button class="btn go" data-ck="save">Save</button></div>${GEMINI_GUIDE}`;
    const q = s => box.querySelector(s);
    if (q('[data-ck="change"]')) q('[data-ck="change"]').onclick = () => { st = {...st, has_key: false}; draw(); setTimeout(() => q("#ckIn") && q("#ckIn").focus(), 30); };
    if (q('[data-ck="remove"]')) q('[data-ck="remove"]').onclick = async () => { st = await api("/api/port/settings", {key: ""}); draw(); onSaved && onSaved(st); };
    if (q('[data-ck="save"]')) {
      const save = async () => {
        const v = q("#ckIn").value.trim(); if (!v) { q("#ckIn").focus(); return; }
        const b = q('[data-ck="save"]'); b.disabled = true; b.innerHTML = '<span class="spin"></span>';
        try { st = await api("/api/port/settings", {key: v}); toast("Saved your Gemini key"); draw(); onSaved && onSaved(st); }
        catch (e) { toast(e.message); b.disabled = false; b.textContent = "Save"; }
      };
      q('[data-ck="save"]').onclick = save;
      q("#ckIn").onkeydown = e => { if (e.key === "Enter") save(); };
    }
  };
  draw();
  return box;
}
async function setEngine(engine) {
  const st = await api("/api/port/settings", {engine});
  if (portsData) portsData.ai = st;
  return st;
}
// a quiet, one-line way to switch engines; the default stays front and centre
const engineSwitch = (st, id) => st.engine === "claude_code"
  ? `<p class="eng-sw" id="${id}">Porting with Claude Code. <button class="linkish" data-engine="modhub">Switch back to ModHub's free porting</button></p>`
  : `<p class="eng-sw" id="${id}"><button class="linkish" data-engine="claude_code">Port with Claude Code instead</button></p>`;

async function openPortModhub(item, gv, ldr) {
  const body = $("#portBody");
  body.innerHTML = `<h2>Port ${esc(item.name)} to ${esc(gv)}</h2><p class="now"><span class="spin"></span>&nbsp; Looking up its source code</p>`;
  openModal("#portModal");
  let info, st;
  try { [info, st] = await Promise.all([api("/api/port/info", {key: item.key, version: gv, loader: ldr}), api("/api/port/settings", {})]); }
  catch (e) { body.innerHTML = `<h2>Port ${esc(item.name)}</h2><div class="banner err"><div class="grow"><b>Couldn't look this mod up</b><p>${esc(e.message)}</p></div></div><div class="foot"><button class="btn" data-close>Close</button></div>`; return; }
  body.innerHTML = `
    <h2>Port ${esc(info.name)} to ${esc(gv)}</h2>
    <p class="lede">ModHub updates the mod's code for Minecraft ${esc(gv)} (${LOADER_NAMES[ldr]}) and builds it, right here. Nothing else to install: ModHub downloads the code, and Java if the build needs it.</p>
    <dl class="facts">
      <dt>Source code</dt><dd>${info.repo ? `<a href="${esc(info.repo)}" target="_blank" rel="noopener">${esc(info.repo.replace("https://", ""))}</a>` : `<span style="color:var(--missing)">Not public, so it can't be ported</span>`}</dd>
      <dt>License</dt><dd>${esc(info.license)}</dd>
      <dt>Supports up to</dt><dd>Minecraft ${esc(info.latest || "unknown")}</dd>
    </dl>
    ${info.all_rights_reserved ? `<div class="banner warn" style="margin:0 0 14px"><div class="grow"><b>All rights reserved</b><p>The author keeps every right to this mod. Use your port only on your own computer, and never share it.</p></div></div>` : ""}
    <div class="port-step"><span class="field-label">Your free Gemini key</span><div id="portKey"></div></div>
    <details class="howto"><summary>How does porting work?</summary>
      <ol>
        <li><b>ModHub downloads the mod's source code</b> from ${info.repo ? esc(new URL(info.repo).hostname) : "its public repo"} into its own folder.</li>
        <li><b>Gemini reads the build files</b>, looks up the right versions for Minecraft ${esc(gv)}, and updates them.</li>
        <li><b>ModHub builds the mod</b>, and Gemini fixes whatever breaks, one error at a time. You can watch each step on the Ports page.</li>
        <li><b>When it builds, the new jar is added</b> the next time you install, with notes on what changed.</li>
      </ol>
      <p class="help">Small updates usually take a few minutes. Mods built on parts of the game that changed a lot take longer, and some can't be ported; ModHub stops and says why. Ports are for your own use only.</p>
      <p class="help">Have a paid Claude plan? You can also <button class="linkish" id="useCC">port with Claude Code</button>, with a guide to setting it up.</p>
    </details>
    <div id="portOut"></div>
    <details class="notes" style="margin-top:14px"><summary>Already have an updated jar? Add it instead</summary>
      <div class="picker" style="margin-top:10px"><input id="jarPath" placeholder="Choose the .jar file"><button class="btn" data-browse="#jarPath" data-kind="file" data-title="Choose the updated mod jar">Browse</button><button class="btn go" id="addJar">Add</button></div>
    </details>
    <div class="foot">
      <button class="btn quiet" data-close>Cancel</button>
      <button class="btn go" id="portGo" ${info.repo && st.has_key ? "" : "disabled"}>Start porting</button>
    </div>`;
  $("#portKey").appendChild(aiKeyBox(st, ns => { st = ns; $("#portGo").disabled = !(info.repo && st.has_key); }));
  $("#useCC").onclick = async () => { await setEngine("claude_code"); openPort(item, gv, ldr); };
  $("#addJar").onclick = async () => {
    try {
      await api("/api/port/add_jar", {key: item.key, version: gv, loader: ldr, path: $("#jarPath").value, name: info.name, icon: info.icon, url: info.url});
      closeModals(); toast(`Added your jar for ${info.name}. Choose Install to use it.`); refreshPortCount();
    } catch (e) { $("#portOut").innerHTML = `<div class="banner err"><div class="grow"><p>${esc(e.message)}</p></div></div>`; }
  };
  $("#portGo").onclick = async () => {
    const b = $("#portGo"); b.disabled = true; b.innerHTML = `<span class="spin"></span> Downloading the source`;
    try {
      const {job} = await api("/api/port/start_builtin", {key: item.key, version: gv, loader: ldr});
      await follow(job);
      closeModals(); toast(`ModHub is porting ${info.name}. Follow along here.`); go("ports");
    } catch (e) {
      $("#portOut").innerHTML = `<div class="banner err"><div class="grow"><b>Couldn't start the port</b><p>${esc(e.message)}</p></div></div>`;
      b.disabled = false; b.textContent = "Start porting";
    }
  };
}

function builtinPortCard(p, st, openNotes) {
  const log = (p.log || []).slice(-7).reverse();
  const working = p.status === "working";
  return `<div class="port ${working ? "porting" : ""}">
    <div class="port-top">${ico(p)}
      <div class="body"><div class="t">${link(p, esc(p.name))}</div><div class="s">For Minecraft ${esc(p.version)} with ${LOADER_NAMES[p.loader] || esc(p.loader)}</div></div>
      <span class="status ${st[0]}">${st[1]}</span>
    </div>
    ${working || p.status === "paused" ? `<div class="pnow">${working ? '<span class="spin"></span>' : ""}<span>${esc(p.step || "")}</span></div>` : ""}
    ${p.status === "failed" && p.error ? `<div class="banner err" style="margin:12px 0 0"><div class="grow"><p>${esc(p.error)}</p></div></div>` : ""}
    ${log.length && p.status !== "built" ? `<ul class="plog">${log.map((l, i) => `<li class="${i ? "" : "now"}">${esc(l.m)}</li>`).join("")}</ul>` : ""}
    <div class="pmeta">${p.turns ? `${p.turns} steps${p.model ? ` with ${esc(p.model)}` : ""}` : ""}</div>
    ${p.notes && p.status === "built" ? `<details class="notes" data-id="${esc(p.id)}" ${openNotes.has(p.id) ? "open" : ""}><summary>What changed</summary><pre>${esc(p.notes.replace(/^#+\s*/gm, ""))}</pre></details>` : ""}
    <div class="actions">
      ${working ? `<button class="btn sm" data-pstop="${esc(p.id)}">Stop</button>` : ""}
      ${["paused", "stopped", "failed"].includes(p.status) ? `<button class="btn sm go" data-pgo="${esc(p.id)}">${p.status === "failed" ? "Try again" : "Continue"}</button>` : ""}
      ${p.status !== "missing" ? `<button class="btn sm quiet" data-openp="${esc(p.dir)}">Show folder</button>` : ""}
      <button class="btn sm quiet" data-rmport="${esc(p.id)}">Delete port</button>
    </div></div>`;
}

/* ---------- porting ---------- */
async function openPort(item, gv, ldr) {
  let eng = null;
  if (feat("modport")) {
    try { eng = await api("/api/port/settings", {}); } catch (e) {}
    if (!eng || eng.engine !== "claude_code") return openPortModhub(item, gv, ldr);
  }
  const body = $("#portBody");
  body.innerHTML = `<h2>Port ${esc(item.name)} to ${esc(gv)}</h2><p class="now"><span class="spin"></span>&nbsp; Looking up its source code</p>`;
  openModal("#portModal");
  let info;
  try { info = await api("/api/port/info", {key: item.key, version: gv, loader: ldr}); }
  catch (e) { body.innerHTML = `<h2>Port ${esc(item.name)}</h2><div class="banner err"><div class="grow"><b>Couldn't look this mod up</b><p>${esc(e.message)}</p></div></div><div class="foot"><button class="btn" data-close>Close</button></div>`; return; }
  const t = info.tools;
  const canStart = info.repo && t.git && t.claude;
  const req = (ok, label, fix) => `<div class="req"><span class="${ok ? "y" : "x"}">${ok ? "✓" : "✕"}</span><span>${label}${ok ? "" : ` &nbsp;<a href="${fix}" target="_blank" rel="noopener">Get it</a>`}</span></div>`;
  body.innerHTML = `
    <h2>Port ${esc(info.name)} to ${esc(gv)}</h2>
    <p class="lede">Claude downloads the mod's source code, updates it for Minecraft ${esc(gv)} (${LOADER_NAMES[ldr]}), and builds it. You'll follow along in a terminal window and approve its steps.</p>
    ${eng ? `<p class="eng-sw cc-back">Porting with Claude Code. <button class="linkish" id="useMH">Use ModHub's free porting instead</button></p>` : ""}
    <dl class="facts">
      <dt>Source code</dt><dd>${info.repo ? `<a href="${esc(info.repo)}" target="_blank" rel="noopener">${esc(info.repo.replace("https://", ""))}</a>` : `<span style="color:var(--missing)">Not public, so it can't be ported</span>`}</dd>
      <dt>License</dt><dd>${esc(info.license)}</dd>
      <dt>Supports up to</dt><dd>Minecraft ${esc(info.latest || "unknown")}</dd>
    </dl>
    ${info.all_rights_reserved ? `<div class="banner warn" style="margin:0 0 14px"><div class="grow"><b>All rights reserved</b><p>The author keeps every right to this mod. Use your port only on your own computer, and never share it.</p></div></div>` : ""}
    <div class="reqs">
      ${req(t.claude, "Claude Code", "https://claude.com/claude-code")}
      ${req(t.git, "Git", "https://git-scm.com/downloads")}
      ${req(t.java, "Java (Claude will tell you if the build needs a newer version)", "https://adoptium.net/")}
    </div>
    ${!t.claude || !t.git ? ccGuide(t, true) : ""}
    <p class="help">Small updates usually take a few minutes. Mods built on parts of the game that changed a lot can take much longer, and some can't be ported. Ports are for your own use only.</p>
    <div id="portOut"></div>
    <details class="notes" style="margin-top:14px"><summary>Already have an updated jar? Add it instead</summary>
      <div class="picker" style="margin-top:10px"><input id="jarPath" placeholder="Choose the .jar file"><button class="btn" data-browse="#jarPath" data-kind="file" data-title="Choose the updated mod jar">Browse</button><button class="btn go" id="addJar">Add</button></div>
    </details>
    <div class="foot">
      <button class="btn quiet" data-close>Cancel</button>
      <button class="btn go" id="portGo" ${canStart ? "" : "disabled"}>Start port</button>
    </div>`;
  wireCcGuide(body, () => openPort(item, gv, ldr));
  if ($("#useMH")) $("#useMH").onclick = async () => { await setEngine("modhub"); openPortModhub(item, gv, ldr); };
  $("#addJar").onclick = async () => {
    try {
      await api("/api/port/add_jar", {key: item.key, version: gv, loader: ldr, path: $("#jarPath").value, name: info.name, icon: info.icon, url: info.url});
      closeModals(); toast(`Added your jar for ${info.name}. Choose Install to use it.`); refreshPortCount();
    } catch (e) { $("#portOut").innerHTML = `<div class="banner err"><div class="grow"><p>${esc(e.message)}</p></div></div>`; }
  };
  $("#portGo").onclick = async () => {
    const b = $("#portGo"); b.disabled = true; b.innerHTML = `<span class="spin"></span> Downloading source`;
    try {
      const {job} = await api("/api/port/start", {key: item.key, version: gv, loader: ldr});
      const r = await follow(job);
      if (r.launched) { closeModals(); toast("Claude Code is open in a new terminal window"); go("ports"); }
      else {
        $("#portOut").innerHTML = `<div class="banner warn"><div class="grow"><b>Open a terminal and run this</b><p>ModHub couldn't open a terminal window on its own.</p>
          <div class="cmd"><code>${esc(r.command)}</code><button class="btn sm" id="copyCmd">Copy</button></div></div></div>`;
        $("#copyCmd").onclick = () => navigator.clipboard.writeText(r.command).then(() => toast("Copied"));
        b.textContent = "Started"; refreshPortCount();
      }
    } catch (e) {
      $("#portOut").innerHTML = `<div class="banner err"><div class="grow"><b>Couldn't start the port</b><p>${esc(e.message)}</p></div></div>`;
      b.disabled = false; b.textContent = "Start port";
    }
  };
}

async function refreshPortCount() {
  try { portsData = await api("/api/ports"); } catch (e) { return; }
  const active = portsData.ports.length;
  $("#navPorts").textContent = active || "";
}
async function loadPorts() {
  await refreshPortCount();
  if (!portsData) return;
  const t = portsData.tools;
  const ai = portsData.ai, modhubEng = ai && ai.engine !== "claude_code";
  if (ai) $("#portsLede").textContent = (modhubEng ? "Mods ModHub is updating for you." : "Mods Claude is updating for you.") + " Finished ones are added the next time you install.";
  const ccMode = ai && !modhubEng;
  const missing = modhubEng ? [] : [!t.claude && `<a href="https://claude.com/claude-code" target="_blank" rel="noopener">Claude Code</a>`, !t.git && `<a href="https://git-scm.com/downloads" target="_blank" rel="noopener">Git</a>`].filter(Boolean);
  const keepOpen = $("#toolsWarn .ccguide") ? $("#toolsWarn .ccguide").open : true;
  const sig = missing.length + ":" + t.claude + t.git + t.java + ":" + ccMode;
  if ($("#toolsWarn").dataset.sig !== sig) {  // don't redraw (and close the guide) on every refresh
    $("#toolsWarn").dataset.sig = sig;
    $("#toolsWarn").innerHTML = missing.length ? `<div class="banner warn" style="margin:0 0 12px"><div class="grow"><b>Porting needs ${missing.length > 1 ? "two programs" : "one program"}</b><p>Install ${missing.join(" and ")}. The guide below walks you through it.</p></div></div>
      <div class="card cc-card">${ccGuide(t, keepOpen)}</div>` : "";
    wireCcGuide($("#toolsWarn"), () => { $("#toolsWarn").dataset.sig = ""; loadPorts(); });
  }
  if (ai) {  // beta: Port with ModHub, set up right here
    if (!$("#aiIntro")) $("#toolsWarn").insertAdjacentHTML("afterend", `<section class="card ai-intro" id="aiIntro"></section>`);
    const intro = $("#aiIntro"), k = ai.engine + ":" + ai.has_key + ":" + ai.key_end;
    if (intro.dataset.k !== k) {
      intro.dataset.k = k;
      intro.innerHTML = ai.engine === "claude_code" ? engineSwitch(ai, "aiSw") : `<div class="ai-head"><div class="card-ico"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/></svg></div>
        <div class="grow"><h3>Port with ModHub</h3>
        <p class="help">${ai.has_key ? "Choose <b>Port with ModHub</b> on the Install page next to any mod that isn't out for your version yet." : "Free, with nothing else to install. Add a free Gemini key once to get started."}</p></div>
        ${ai.has_key ? `<div id="aiKey" class="ai-key-side"></div>` : ""}</div>
        ${ai.has_key ? "" : `<div id="aiKey"></div>`}${engineSwitch(ai, "aiSw")}`;
      intro.classList.toggle("ai-quiet", ai.engine === "claude_code");
      intro.classList.toggle("card", ai.engine !== "claude_code");
      if ($("#aiKey")) $("#aiKey").appendChild(aiKeyBox(ai, ns => { portsData.ai = ns; intro.dataset.k = ""; loadPorts(); }));
      intro.querySelectorAll("[data-engine]").forEach(b => b.onclick = async () => { await setEngine(b.dataset.engine); intro.dataset.k = ""; $("#toolsWarn").dataset.sig = ""; loadPorts(); });
    }
  } else if ($("#aiIntro")) $("#aiIntro").remove();
  if (!portsData.ports.length) {
    $("#ports").innerHTML = `<div class="empty">${emptyArt("anvil")}<h3>No ports yet</h3><p>When a mod isn't out for your version, choose <b>${ai ? "Port with ModHub" : "Port with Claude"}</b> in the Install results.</p></div>`;
    return;
  }
  const openNotes = new Set($$("details.notes[open]").map(d => d.dataset.id));
  $("#ports").innerHTML = portsData.ports.map(p => {
    const st = {working: ["working", `<span class="pulse"></span>${p.engine === "builtin" ? "ModHub" : "Claude"} is working on it`], built: ["built", "Ready. Added on your next install"], missing: ["missing", "Folder was deleted"],
      paused: ["working", "Paused"], stopped: ["missing", "Stopped"], failed: ["missing", "Couldn't port this one"]}[p.status] || ["working", esc(p.status)];
    if (p.engine === "builtin") return builtinPortCard(p, st, openNotes);
    return `<div class="port">
      <div class="port-top">${ico(p)}
        <div class="body"><div class="t">${link(p, esc(p.name))}</div><div class="s">For Minecraft ${esc(p.version)} with ${LOADER_NAMES[p.loader] || esc(p.loader)}</div></div>
        <span class="status ${st[0]}">${st[1]}</span>
      </div>
      ${p.notes ? `<details class="notes" data-id="${esc(p.id)}" ${openNotes.has(p.id) ? "open" : ""}><summary>Claude's notes</summary><pre>${esc(p.notes.replace(/^#+\s*/gm, ""))}</pre></details>` : ""}
      <div class="actions">
        ${p.repo && p.status !== "missing" ? `<button class="btn sm" data-relaunch="${esc(p.id)}">${p.status === "built" ? "Keep working with Claude" : "Reopen Claude"}</button>` : ""}
        ${p.status !== "missing" ? `<button class="btn sm quiet" data-openp="${esc(p.dir)}">Show folder</button>` : ""}
        <button class="btn sm quiet" data-rmport="${esc(p.id)}">Delete port</button>
      </div></div>`;
  }).join("");
  $$("[data-pstop]").forEach(b => b.onclick = async () => { b.disabled = true; portsData = await api("/api/port/stop", {id: b.dataset.pstop}); setTimeout(loadPorts, 600); });
  $$("[data-pgo]").forEach(b => b.onclick = async () => { b.disabled = true; try { portsData = await api("/api/port/continue", {id: b.dataset.pgo}); loadPorts(); } catch (e) { toast(e.message); b.disabled = false; } });
  $$("[data-relaunch]").forEach(b => b.onclick = async () => {
    try { const r = await api("/api/port/relaunch", {id: b.dataset.relaunch}); toast(r.launched ? "Opened Claude Code" : "Run: " + r.command); } catch (e) { toast(e.message); }
  });
  $$("[data-openp]").forEach(b => b.onclick = () => api("/api/open", {path: b.dataset.openp}).catch(e => toast(e.message)));
  $$("[data-rmport]").forEach(b => b.onclick = async () => {
    if (!(await askConfirm("Its folder and the jar it built are deleted too.", {title: "Delete this port?", ok: "Delete", danger: true}))) return;
    portsData = await api("/api/port/remove", {id: b.dataset.rmport}); loadPorts();
  });
}

/* ---------- own window (pywebview) ---------- */
let nativeState = "idle"; // idle | working | ready | failed
let appSwitchPoll = null;
function watchAppSwitch() {
  const sw = S.app_switch;
  if (!sw || !sw.available || sw.status === "error" || sw.gave_up || appSwitchPoll) return;
  appSwitchPoll = setInterval(async () => {
    try { S.app_switch = await api("/api/app_switch"); } catch (e) { return; }
    const st = S.app_switch.status;
    if (st === "switching") {
      clearInterval(appSwitchPoll);
      const cover = document.createElement("div"); cover.className = "switch-cover";
      cover.innerHTML = `<div><div class="mark"><i></i><i></i><i></i><i></i></div><h1>Switching to the ModHub app</h1><p class="lede">ModHub is reopening as its own app, with its own window. You can close this one.</p></div>`;
      document.body.appendChild(cover);
      setTimeout(() => window.close(), 2500);
      return;
    }
    if (st === "error") { clearInterval(appSwitchPoll); appSwitchPoll = null; }
    renderWindowBits();
  }, 2000);
}
function renderWindowBits() {
  // Only shown when something needs you: a window that didn't open, or the switch to the app.
  const sw = S.app_switch;
  if (S.frozen && !S.native && !S.webview_installed) {  // the Linux app opens in a Chrome or browser window; there's nothing to set up
    $("#nativeBanner").classList.add("hidden"); $("#appCard").classList.add("hidden"); return;
  }
  $("#appCard").classList.toggle("hidden", !!S.native);
  if (sw && sw.available && !S.native) {
    $("#nativeBanner").classList.add("hidden");
    const failed = sw.status === "error" || sw.gave_up;
    $("#windowMode").innerHTML = failed
      ? `Couldn't set up the ModHub app${sw.message ? `: ${esc(sw.message)}` : ""}. ModHub keeps using an Edge or Chrome window for now.`
      : sw.status === "ready"
        ? "The ModHub app is ready. ModHub reopens as the app as soon as your install finishes."
        : `<span class="spin"></span>&nbsp; ModHub is setting itself up as an app, with its own window. It reopens by itself in a moment.`;
    $("#windowActions").innerHTML = failed ? `<button class="btn" id="appSwitchRetry">Try again</button>` : "";
    if (failed) $("#appSwitchRetry").onclick = async e => {
      e.target.disabled = true; e.target.textContent = "Setting up...";
      try { S.app_switch = await api("/api/app_switch", {start: true}); } catch (err) { toast(err.message); }
      appSwitchPoll = null; renderWindowBits(); watchAppSwitch();
    };
    watchAppSwitch();
    return;
  }
  if (S.native_broken && !S.native) {
    $("#nativeBanner").classList.toggle("hidden", !!S.native_prompt_dismissed);
    $("#nativeBanner b").textContent = "ModHub's own window didn't open";
    $("#nativeText").textContent = `So ModHub is using an Edge or Chrome window instead (${S.native_broken.reason}). Everything else works as normal.`;
    $$("[data-native-setup]").forEach(b => { b.textContent = "Try again"; b.dataset.mode = "retry"; b.disabled = false; });
    $("#windowMode").textContent = `ModHub's own window didn't open last time (${S.native_broken.reason}), so it's using an Edge or Chrome window.`;
    $("#windowActions").innerHTML = `<div class="actions"><button class="btn" data-native-setup data-mode="retry">Try again</button><button class="btn quiet" id="showLog">Show details</button></div><pre class="hidden" id="logBox" style="white-space:pre-wrap;background:var(--deep);padding:12px 14px;border-radius:8px;font:12px/1.5 ui-monospace,Consolas,monospace;color:var(--muted);max-height:260px;overflow:auto;margin-top:10px"></pre>`;
    $("#showLog").onclick = async () => { const r = await api("/api/log"); $("#logBox").textContent = r.log || "No details were saved."; $("#logBox").classList.toggle("hidden"); };
    if (!$("#nativeBanner").classList.contains("hidden")) $("#shortcutBanner").classList.add("hidden");
    return;
  }
  const canAsk = !S.native && !S.native_prompt_dismissed && S.favorites.length;
  const ready = S.webview_installed || nativeState === "ready";
  $("#nativeBanner").classList.toggle("hidden", !(canAsk || nativeState !== "idle") || S.native);
  if (!$("#nativeBanner").classList.contains("hidden")) $("#shortcutBanner").classList.add("hidden");
  if (ready && !S.native) {
    $("#nativeText").textContent = "Setup is done. Restart ModHub to open it in its own window.";
    $$("[data-native-setup]").forEach(b => { b.textContent = "Restart ModHub"; b.dataset.mode = "restart"; b.disabled = false; });
  }
  $("#windowMode").textContent = S.native
    ? "ModHub is running in its own window. No browser is involved."
    : ready ? "Setup is done. Restart ModHub to switch to its own window."
            : "ModHub is borrowing a window from Edge or Chrome. Set up its own window to stop using the browser.";
  $("#windowActions").innerHTML = S.native ? "" :
    `<button class="btn" data-native-setup ${ready ? 'data-mode="restart"' : ""}>${ready ? "Restart ModHub" : "Set up its own window"}</button><div id="nativeOut"></div>`;
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-native-setup]"); if (!b) return;
  if (b.dataset.mode === "retry") {
    $$("[data-native-setup]").forEach(x => { x.disabled = true; x.textContent = "Restarting..."; });
    await api("/api/window/retry").catch(() => {});
    document.body.innerHTML = `<main style="padding:60px"><h1>Restarting ModHub</h1><p class="lede">It will reopen in a moment. You can close this window.</p></main>`;
    setTimeout(() => window.close(), 1500);
    return;
  }
  if (b.dataset.mode === "restart") {
    $$("[data-native-setup]").forEach(x => { x.disabled = true; x.textContent = "Restarting..."; });
    await api("/api/window/restart").catch(() => {});
    document.body.innerHTML = `<main style="padding:60px"><h1>Restarting ModHub</h1><p class="lede">It will open in its own window in a moment. You can close this one.</p></main>`;
    setTimeout(() => window.close(), 1500);
    return;
  }
  nativeState = "working";
  $$("[data-native-setup]").forEach(x => { x.disabled = true; x.innerHTML = `<span class="spin"></span> Setting up`; });
  const out = $("#nativeOut");
  try {
    const {job} = await api("/api/window/setup");
    await follow(job, v => { if (v.lines.length) toast(v.lines[v.lines.length - 1]); });
    nativeState = "ready";
    S.webview_installed = true;
    renderWindowBits();
    toast("Setup done. Restart ModHub to switch");
  } catch (err) {
    nativeState = "failed";
    $$("[data-native-setup]").forEach(x => { x.disabled = false; x.textContent = "Try again"; });
    $("#nativeText").textContent = "Setup didn't work, so ModHub keeps using an Edge or Chrome window. Everything else works as normal.";
    if (out) out.innerHTML = `<div class="banner err"><div class="grow"><b>Setup didn't finish</b><p style="white-space:pre-wrap">${esc(err.message)}</p></div></div>`;
    else toast("Setup didn't finish. See Settings for details");
  }
});
$("#nativeLater").onclick = () => { S.native_prompt_dismissed = true; renderWindowBits(); renderAppBits(); api("/api/window/dismiss").catch(() => {}); };

/* ---------- updates ---------- */
function renderUpdateBits() {
  const u = S.update;
  $("#verLabel").textContent = "ModHub " + S.version;
  $("#updPill").classList.toggle("hidden", !u);
  $("#updApply").classList.toggle("hidden", !u);
  $("#updUndo").classList.toggle("hidden", !S.has_backup);
  const setNav = $(".nav[data-tab=settings]");
  let dot = setNav.querySelector(".dot-new");
  if (u && !dot) setNav.insertAdjacentHTML("beforeend", `<span class="dot-new" title="Update ready"></span>`);
  if (!u && dot) dot.remove();
  if (u) {
    $("#updVer").textContent = u.version;
    $("#updText").textContent = `ModHub ${u.version} is ready to install. It was found in your ${u.where} folder. You're on ${S.version}.`;
    $("#updApply").textContent = `Update to ${u.version}`;
  } else {
    $("#updText").textContent = `You're on ModHub ${S.version}. New versions come straight from GitHub, with nothing to download.`;
  }
  const peek = $("#updPeek");
  peek.classList.toggle("hidden", !(u && u.changes && u.changes.length));
  if (u) peek.textContent = `See what's new in ${u.version}`;
  if (u && u.where === "online") $("#updText").textContent = `ModHub ${u.version} has been downloaded. ${S.update_auto ? "It installs by itself next time you open ModHub, or" : "You can"} update now.`;
  $("#updAuto").checked = S.update_auto !== false;
  const lc = S.update_last_check;
  $("#updSourceStatus").innerHTML = !lc ? "ModHub checks for updates every 10 minutes."
    : lc.status === "error" ? `<span style="color:var(--missing)">Last check didn't work: ${esc(lc.message)}.</span>`
    : lc.status === "downloaded" ? `<span class="ok">Downloaded ModHub ${esc(lc.version)}.</span>`
    : lc.status === "downloading" ? `Downloading ModHub ${esc(lc.version)}...`
    : `<span class="ok">Up to date.</span> Checked ${esc(timeAgo(lc.at))}. ModHub checks every 10 minutes.`;
}
function timeAgo(iso) {
  const d = (Date.now() - Date.parse(iso)) / 1000;
  if (!(d >= 0)) return "just now";
  if (d < 90) return "just now";
  if (d < 3600) return Math.round(d / 60) + " minutes ago";
  if (d < 86400) return Math.round(d / 3600) + " hours ago";
  return Math.round(d / 86400) + " days ago";
}
$("#updAuto").onchange = async e => { Object.assign(S, await api("/api/update/auto", {on: e.target.checked})); renderUpdateBits(); };
async function applyUpdate(path, version) {
  if (!(await askConfirm("ModHub closes and reopens by itself. Your library and settings stay as they are.", {title: `Update to ${version}?`, ok: "Update"}))) return;
  try {
    const r = await api("/api/update/apply", {path});
    document.body.innerHTML = `<main style="padding:60px"><h1>Updating to ${esc(r.version)}</h1><p class="lede">ModHub will reopen in a moment. You can close this window.</p></main>`;
    setTimeout(() => window.close(), 1500);
  } catch (e) { toast(e.message); }
}
$("#updPill").onclick = () => S.update && applyUpdate(S.update.path, S.update.version);
$("#updApply").onclick = () => S.update && applyUpdate(S.update.path, S.update.version);
$("#updCheck").onclick = async () => {
  const b = $("#updCheck"); b.disabled = true; b.textContent = "Checking...";
  try {
    let r = await api("/api/update/check", {quick: true});
    const lc = r.update_last_check || {};
    if (!r.update && lc.status === "downloading") {  // found one: it downloads while you watch
      b.textContent = `Downloading ${lc.version}...`;
      for (let i = 0; i < 120; i++) {
        await new Promise(res => setTimeout(res, 500));
        r = await api("/api/update/status");
        if (r.update || !r.update_last_check || r.update_last_check.status !== "downloading") break;
      }
    }
    S.update = r.update; if (r.update_last_check) S.update_last_check = r.update_last_check; renderUpdateBits();
    toast(r.update ? `ModHub ${r.update.version} is ready to install` : r.update_last_check && r.update_last_check.status === "error" ? `Couldn't check for updates: ${r.update_last_check.message || "something went wrong"}` : "You're on the newest version");
  } catch (e) { toast(e.message); }
  b.disabled = false; b.textContent = "Check for updates";
};
$("#updFile").onclick = async () => {
  const path = await browse("py", "Choose the new modhub.py");
  if (path) applyUpdate(path, "the version in that file");
};
$("#updUndo").onclick = async () => {
  if (!(await askConfirm("ModHub closes and reopens by itself on the version you had before.", {title: "Go back to the previous version?", ok: "Go back"}))) return;
  try {
    const r = await api("/api/update/undo");
    document.body.innerHTML = `<main style="padding:60px"><h1>Going back to ${esc(r.version)}</h1><p class="lede">ModHub will reopen in a moment. You can close this window.</p></main>`;
    setTimeout(() => window.close(), 1500);
  } catch (e) { toast(e.message); }
};

/* ---------- motion & polish ---------- */
const motionQuery = matchMedia("(prefers-reduced-motion: reduce)");
let REDUCED = motionQuery.matches || document.documentElement.dataset.motion === "off";
let LESS = REDUCED || document.documentElement.dataset.motion === "less";
const uiZoom = () => parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
const seenKeys = new WeakMap();
function stagger(container, sel, onlyNew = false) {
  if (!container || LESS) return;
  let seen = seenKeys.get(container);
  if (!seen) { seen = new Set(); seenKeys.set(container, seen); }
  let i = 0;
  container.querySelectorAll(sel).forEach(el => {
    const k = el.dataset.k;
    if (onlyNew && k && seen.has(k)) return;
    if (k) seen.add(k);
    el.style.setProperty("--i", Math.min(i++, 18));
    el.classList.add("rise");
  });
}
const navPill = document.createElement("div");
navPill.id = "navPill";
$(".side").appendChild(navPill);
function moveNavPill() {
  const on = $(".nav.on");
  if (!on) return;
  Object.assign(navPill.style, {top: on.offsetTop + "px", height: on.offsetHeight + "px", left: on.offsetLeft + "px", width: on.offsetWidth + "px"});
}
function moveSegPills() {
  $$(".seg").forEach(seg => {
    if (!seg.offsetParent) return;  // hidden right now
    let pill = seg.querySelector(".segpill");
    if (!pill) { pill = document.createElement("span"); pill.className = "segpill"; seg.prepend(pill); seg.classList.add("pilled"); }
    const on = seg.querySelector("button.on");
    pill.style.opacity = on ? 1 : 0;
    if (on) Object.assign(pill.style, {left: on.offsetLeft + "px", width: on.offsetWidth + "px"});
  });
}
const settle = () => requestAnimationFrame(() => { moveNavPill(); moveSegPills(); });
window.addEventListener("resize", settle);
document.addEventListener("click", e => { if (e.target.closest(".seg button, .nav")) settle(); });

// cards light up under the mouse; mod slots tilt
let tilted = null;
document.addEventListener("pointermove", e => {
  const card = e.target.closest(".lopt,.res,.folder,.frow,.port,.li,.newver");
  if (card && !LESS) {
    const r = card.getBoundingClientRect(), z = uiZoom();
    card.style.setProperty("--mx", (e.clientX - r.left) / z + "px");
    card.style.setProperty("--my", (e.clientY - r.top) / z + "px");
  }
  if (LESS) { if (tilted) { tilted.style.transform = ""; tilted = null; } return; }
  const slot = e.target.closest(".cell:not(.ghost) .slot");
  if (tilted && tilted !== slot) { tilted.style.transform = ""; tilted = null; }
  if (slot) {
    const r = slot.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    slot.style.transform = `translateY(-3px) rotateX(${(-y * 16).toFixed(1)}deg) rotateY(${(x * 16).toFixed(1)}deg)`;
    tilted = slot;
  }
}, {passive: true});
document.addEventListener("pointerleave", () => { if (tilted) { tilted.style.transform = ""; tilted = null; } });

// a burst of little blocks when an install finishes
function burst(fromEl) {
  if (LESS || !fromEl) return;
  const c = document.createElement("canvas");
  c.id = "burst"; c.width = innerWidth * devicePixelRatio; c.height = innerHeight * devicePixelRatio;
  document.body.appendChild(c);
  const ctx = c.getContext("2d"); ctx.scale(devicePixelRatio, devicePixelRatio);
  const r = fromEl.getBoundingClientRect(), ox = r.left + r.width / 2, oy = r.top + r.height / 2;
  const cv = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const colors = [cv("--accent"), cv("--accent-2"), cv("--text"), "#45b97c", "#7a7780"];
  const parts = Array.from({length: 70}, () => {
    const a = -Math.PI / 2 + (Math.random() - .5) * 2.4, v = 5 + Math.random() * 8;
    return {x: ox, y: oy, vx: Math.cos(a) * v, vy: Math.sin(a) * v, s: 4 + Math.random() * 6, r: Math.random() * 6, vr: (Math.random() - .5) * .4, c: colors[Math.random() * colors.length | 0]};
  });
  const start = performance.now();
  (function frame(t) {
    const k = (t - start) / 1400;
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    parts.forEach(p => {
      p.vy += .32; p.vx *= .985; p.x += p.vx; p.y += p.vy; p.r += p.vr;
      ctx.save(); ctx.globalAlpha = Math.max(0, 1 - k * k); ctx.translate(p.x, p.y); ctx.rotate(p.r);
      ctx.fillStyle = p.c; ctx.fillRect(-p.s / 2, -p.s / 2, p.s, p.s); ctx.restore();
    });
    if (k < 1) requestAnimationFrame(frame); else c.remove();
  })(start);
}

/* ---------- loadouts ---------- */
let loKey = "";
const coverSrc = l => `/cover/${encodeURIComponent(l.id)}.png?v=${encodeURIComponent(l.cv || "0")}`;
function renderLoadouts() {
  const los = S.loadouts || [];
  const steady = feat("packmotion");
  const key = los.map(l => [l.id, l.name, l.cv].join("\u0001")).join("\u0002");
  if (steady && key === loKey && $("#loBar [data-lo]")) {
    // nothing about the loadouts changed: update in place, so a click that lands right now still counts
    los.forEach(l => {
      const c = $(`#loBar [data-lo="${CSS.escape(l.id)}"]`); if (!c) return;
      c.classList.toggle("on", l.id === S.active_loadout);
      c.title = l.id === S.active_loadout ? "Your current loadout" : "Switch to " + l.name;
      c.querySelector(".c").textContent = l.count;
    });
  } else {
  loKey = key;
  $("#loBar").innerHTML = los.map(l => `
    <span class="lochip ${l.id === S.active_loadout ? "on" : ""}" data-lo="${esc(l.id)}" role="button" tabindex="0" title="${l.id === S.active_loadout ? "Your current loadout" : "Switch to " + esc(l.name)}">
      <img class="cv ${l.custom ? "own" : ""}" src="${coverSrc(l)}" alt="">${esc(l.name)} <span class="c">${l.count}</span>
      <button class="ed" data-loedit="${esc(l.id)}" aria-label="Rename or delete ${esc(l.name)}"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M4 20h4L19 9l-4-4L4 16v4z"/></svg></button>
    </span>`).join("") + `<span class="lochip add" id="loNew" role="button" tabindex="0">+ New loadout</span>`;
  $$("#loBar [data-lo]").forEach(c => c.onclick = e => { if (!e.target.closest("[data-loedit]")) switchLoadout(c.dataset.lo); });
  $$("#loBar [data-loedit]").forEach(b => b.onclick = e => { e.stopPropagation(); openLoadout(b.dataset.loedit); });
  $("#loNew").onclick = () => openLoadout(null);
  }
  renderSidePacks();
  const sel = $("#loSel");
  if (sel) {
    sel.innerHTML = los.map(l => `<option value="${esc(l.id)}" ${l.id === S.active_loadout ? "selected" : ""}>${esc(l.name)} (${l.count})</option>`).join("");
    $("#loHelp").textContent = los.length > 1 ? "Switch to install a different set." : "Make more loadouts in Library, like PvP or Building.";
  }
}
let spKey = "";
function renderSidePacks() {
  const los = S.loadouts || [], list = $("#spList");
  const key = los.map(l => [l.id, l.name, l.cv].join("\u0001")).join("\u0002");
  if (key !== spKey || !$("#spPill")) {  // only rebuild when the packs themselves change, so the highlight can glide
    spKey = key;
    list.innerHTML = `<div id="spPill"></div>` + los.map(l => `<button class="sp" data-sp="${esc(l.id)}">
      <img class="${l.custom ? "own" : ""}" src="${coverSrc(l)}" alt=""><span class="nm">${esc(l.name)}</span><span class="ct"></span></button>`).join("");
    $$("[data-sp]").forEach(b => {
      // beta: pick on press, like a native sidebar, so a quick click is never lost
      b.onpointerdown = e => { if (feat("packmotion") && e.button === 0 && e.pointerType === "mouse") { b.dataset.pressed = "1"; pickPack(b.dataset.sp); } };
      b.onclick = () => { if (b.dataset.pressed) { delete b.dataset.pressed; return; } pickPack(b.dataset.sp); };
    });
    placePill(false);
  }
  los.forEach(l => {
    const b = list.querySelector(`[data-sp="${CSS.escape(l.id)}"]`); if (!b) return;
    b.classList.toggle("on", l.id === S.active_loadout);
    b.title = l.id === S.active_loadout ? "Your current loadout" : "Switch to " + l.name;
    b.querySelector(".ct").textContent = l.count;
  });
  placePill(true);
}
function placePill(animate) {
  const pill = $("#spPill"), on = $(".sp.on");
  if (!pill) return;
  if (!on) { pill.style.opacity = 0; return; }
  if (!animate) pill.style.transition = "none";
  pill.style.opacity = 1;
  pill.style.height = on.offsetHeight + "px";
  pill.style.transform = `translateY(${on.offsetTop}px)`;
  if (!animate) { void pill.offsetWidth; pill.style.transition = ""; }
}
const feat = n => !!(S && (S.features || []).includes(n));
async function pickPack(id) {
  if (!feat("packmotion")) { await switchLoadout(id); go("library"); return; }  // public version: as before
  if (id === S.active_loadout) { if ($("#tab-library").classList.contains("hidden")) go("library"); return; }
  switchLoadout(id, {go: true});
}
$("#spNew").onclick = () => { go("library"); openLoadout(null); };
let switching = null, queued = null;
async function switchLoadout(id, opts = {}) {
  if (!feat("packmotion")) {  // public version: as before
    if (id === S.active_loadout) return;
    S = await api("/api/loadouts/switch", {id});
    inameOwn = false;
    lastResults = []; $("#results").innerHTML = "";
    renderAll(); renderVersions(getVersion()); updateSteps();
    const lo = S.loadouts.find(l => l.id === id);
    toast(`Switched to ${lo ? lo.name : "loadout"}`);
    return;
  }
  if (switching) {  // a click while another switch finishes: remember it instead of ignoring it
    queued = {id, opts};
    $$(".sp").forEach(b => b.classList.toggle("on", b.dataset.sp === id)); placePill(true);
    $$("#loBar [data-lo]").forEach(c => c.classList.toggle("on", c.dataset.lo === id));
    return;
  }
  if (id === S.active_loadout) return;
  const me = {};
  switching = me;
  // show the choice straight away: the highlight glides, the cover hops, the chip lights up
  $$(".sp").forEach(b => b.classList.toggle("on", b.dataset.sp === id));
  placePill(true);
  const sp = $(`.sp[data-sp="${CSS.escape(id)}"]`);
  if (sp) { sp.classList.remove("hop"); void sp.offsetWidth; sp.classList.add("hop"); }
  $$("#loBar [data-lo]").forEach(c => c.classList.toggle("on", c.dataset.lo === id));
  const onLib = !$("#tab-library").classList.contains("hidden");
  if (opts.go && !onLib) go("library");
  else {
    $("#inv").classList.add("swap-out");
    if (window.scrollY > 240) window.scrollTo({top: 0, behavior: "smooth"});
  }
  const t0 = performance.now();
  try {
    const st = await api("/api/loadouts/switch", {id});
    const wait = 90 - (performance.now() - t0);  // let the old slots fade a touch
    if (wait > 0) await new Promise(r => setTimeout(r, wait));
    S = st;
    inameOwn = false;
    lastResults = []; $("#results").innerHTML = "";
    if (queued && queued.id !== id) { S = st; switching = null; const q = queued; queued = null; renderSidePacks(); return switchLoadout(q.id, q.opts); }
    queued = null;
    // what you're looking at first, the other pages a moment later
    renderLoadouts(); renderInventory();
    setTimeout(() => { if (switching) return; renderHome(); renderDev(); renderCrashes(); renderCatchUp(); renderInstances(); renderNewVersion();
      renderUpdateBits(); renderAppBits(); renderSettings(); renderLaunchers(); renderVersions(getVersion()); updateSteps(); }, 320);
    const inv = $("#inv");
    [...inv.children].forEach((c, i) => c.style.setProperty("--i", Math.min(i, 16)));
    inv.classList.remove("swap-out", "swap-in"); void inv.offsetWidth; inv.classList.add("swap-in");
    setTimeout(() => inv.classList.remove("swap-in"), 900);
  } catch (e) {
    $("#inv").classList.remove("swap-out");
    queued = null;
    renderLoadouts();
    toast(e.message);
  } finally {
    if (switching === me) switching = null;
  }
}
$("#loSel").onchange = e => switchLoadout(e.target.value);
function coverEditorHtml(custom, src) {
  return `<div class="cvedit">
      <span class="field-label">Picture</span>
      <div class="cvrow"><img id="cvPrev" class="${custom ? "own" : ""}" src="${src}" alt="">
        <div class="cvtools">
          <div class="cvline"><span class="cvl">Colour</span><div class="cvsw">${COVER_SWATCH.map((c, i) => `<button class="sw" data-mat="${i}" style="--c:${c}" title="${COVER_NAMES[i]}" aria-label="${COVER_NAMES[i]}"></button>`).join("")}<button class="sw any" id="cvAny" title="Any colour" aria-label="Pick any colour" aria-expanded="false"></button></div></div>
          <div class="cpop hidden" id="cvPop" role="dialog" aria-label="Pick a colour">
            <div class="cp-sv" id="cpSv"><span class="cp-knob" id="cpKnob"></span></div>
            <input type="range" class="cp-hue" id="cpHue" min="0" max="359" aria-label="Hue">
            <div class="cp-row"><span class="cp-prev" id="cpPrev"></span><input id="cpHex" maxlength="7" spellcheck="false" aria-label="Colour code"><button class="btn sm go" id="cpDone">Done</button></div>
          </div>
          <div class="cvline"><span class="cvl">Pattern</span><div class="cvpat">${COVER_PATTERNS.map(([k, n]) => `<button data-pat="${k}">${n}</button>`).join("")}</div></div>
          <div class="cvline"><span class="cvl">Emblem</span><div class="cvem" id="cvEm"></div></div>
          <div class="cvbtns"><button class="btn sm" id="cvShuffle">Shuffle</button><button class="btn sm" id="cvUpload">Use my own picture</button><button class="btn quiet sm" id="cvReset">Reset</button></div>
        </div></div>
      <input type="file" id="cvFile" accept="image/png,image/jpeg,image/webp,image/gif" class="hidden">
    </div>`;
}
const randSeed = () => Array.from(crypto.getRandomValues(new Uint8Array(4)), b => b.toString(16).padStart(2, "0")).join("");
function openLoadout(id) {
  const lo = id && S.loadouts.find(l => l.id === id);
  const draft = lo ? null : {seed: randSeed(), cover: {}, image: null};  // a new loadout's picture, saved with it
  if (draft) draft.cover.seed = draft.seed;
  const current = S.loadouts.find(l => l.id === S.active_loadout) || {};
  $("#loBody").innerHTML = `
    <h2 id="loTitle">${lo ? "Edit loadout" : "New loadout"}</h2>
    <p class="lede">${lo ? `${lo.count} ${lo.count === 1 ? "item" : "items"} in it.` : "A separate set of mods, resource packs and shaders, like Survival, PvP or Building."}</p>
    <div style="margin-top:16px"><label class="field-label" for="loName">Name</label><input id="loName" ${lo ? `value="${esc(lo.name)}"` : `placeholder="Survival"`} maxlength="40"></div>
    ${lo ? "" : `<div class="lo-start" role="radiogroup" aria-label="What's in it to begin with">
      <label class="lo-opt"><input type="radio" name="loStart" value="empty" checked><span><b>Start empty</b><small>Add mods to it after</small></span></label>
      <label class="lo-opt"><input type="radio" name="loStart" value="copy"><span><b>Copy ${esc(current.name || "this loadout")}</b><small>${current.count || 0} ${current.count === 1 ? "item" : "items"} to start with</small></span></label>
    </div>`}
    ${feat("covers") ? coverEditorHtml(lo && lo.custom, lo ? coverSrc(lo) : "") : ""}
    <div class="foot" style="justify-content:space-between">
      ${lo ? `<button class="btn quiet" id="loDel" ${S.loadouts.length < 2 ? "disabled title='You need at least one loadout'" : ""}>Delete loadout</button>` : "<span></span>"}
      <span class="actions"><button class="btn quiet" data-close>Cancel</button><button class="btn go" id="loSave">${lo ? "Save" : "Create loadout"}</button></span>
    </div>`;
  openModal("#loModal");
  setTimeout(() => { $("#loName").focus(); $("#loName").select(); }, 30);
  const save = async () => {
    const name = $("#loName").value.trim();
    try {
      if (lo) S = await api("/api/loadouts/rename", {id, name});
      else S = await api("/api/loadouts/create", {name, copy: ($("input[name=loStart]:checked") || {}).value === "copy",
                                                  cover: draft && !draft.image ? draft.cover : null, image: draft && draft.image || null});
      closeModals(); renderAll(); updateSteps();
      toast(lo ? "Saved" : `Created ${name}`);
    } catch (e) { toast(e.message); }
  };
  $("#loSave").onclick = save;
  $("#loName").onkeydown = e => { if (e.key === "Enter") save(); };
  if (feat("covers")) wireCoverEditor(lo ? lo.id : null, draft);
  const del = $("#loDel");
  if (del) del.onclick = async () => {
    if (!(await askConfirm("Your instances stay where they are.", {title: `Delete ${lo.name}?`, ok: "Delete", danger: true}))) return;
    try { S = await api("/api/loadouts/delete", {id}); closeModals(); renderAll(); updateSteps(); toast(`Deleted ${lo.name}`); }
    catch (e) { toast(e.message); }
  };
}

/* ---------- pack pictures (beta) ---------- */
const COVER_SWATCH = ["#567d46", "#b0684a", "#7a5cac", "#509696", "#5c606c", "#c6b280", "#3854a0", "#94403c", "#d6b648", "#46766c"];
const COVER_NAMES = ["Moss", "Copper", "Amethyst", "Prismarine", "Deepslate", "Birch", "Lapis", "Nether", "Gold", "Warped"];
const COVER_PATTERNS = [["ore", "Ore"], ["bricks", "Bricks"], ["planks", "Planks"], ["checks", "Checks"], ["stripes", "Stripes"], ["smooth", "Smooth"]];
const COVER_EMBLEMS = [["none", "None"], ["sword", "Sword"], ["pickaxe", "Pickaxe"], ["heart", "Heart"], ["star", "Star"], ["gem", "Gem"],
  ["flame", "Flame"], ["leaf", "Leaf"], ["shield", "Shield"], ["house", "House"], ["potion", "Potion"], ["letter", "First letter"]];
function wireCoverEditor(id, draft) {
  // draft: a loadout that doesn't exist yet. Its picture is kept here and saved when it's created.
  const letterOf = () => { const n = ($("#loName") ? $("#loName").value : "").toUpperCase().match(/[A-Z0-9]/); return n ? n[0] : ""; };
  const draftUrl = extra => "/cover-preview.png?" + new URLSearchParams(Object.entries({id: "preview", ...draft.cover, ...extra, letter: letterOf()})
    .filter(([, v]) => v !== undefined && v !== "")).toString();
  const model = () => draft ? {cover: draft.cover, custom: !!draft.image, cv: draft.image || Object.keys(draft.cover).length > 1 ? "1" : "0"}
                            : S.loadouts.find(l => l.id === id);
  const show = () => {
    const lo = model(), cv = lo.cover || {};
    const prev = $("#cvPrev");
    prev.src = draft ? (draft.image ? "data:image/png;base64," + draft.image : draftUrl({})) : coverSrc(lo);
    prev.classList.toggle("own", !!lo.custom);
    $$(".cvsw .sw[data-mat]").forEach(b => b.classList.toggle("on", !lo.custom && !cv.hex && cv.mat === +b.dataset.mat));
    $(".cvsw .any").classList.toggle("on", !lo.custom && !!cv.hex);
    if (cv.hex) $(".cvsw .any").style.setProperty("--c", cv.hex);
    $$(".cvpat [data-pat]").forEach(b => b.classList.toggle("on", !lo.custom && (cv.pattern || "ore") === b.dataset.pat));
    $("#cvEm").innerHTML = COVER_EMBLEMS.map(([k, n]) => `<button data-em="${k}" class="${!lo.custom && (cv.emblem || "none") === k ? "on" : ""}" title="${n}" aria-label="${n}">
      <img src="${draft ? draftUrl({emblem: k}) : `/cover-preview.png?id=${encodeURIComponent(id)}&emblem=${k}&v=${encodeURIComponent(lo.cv)}`}" alt=""></button>`).join("");
    $$("#cvEm [data-em]").forEach(b => b.onclick = () => apply({action: "set", opts: {emblem: b.dataset.em}}));
    $("#cvReset").disabled = lo.cv === "0";
  };
  const apply = async (body, btn) => {
    if (draft) {  // nothing saved yet: just change the draft and redraw
      if (body.action === "shuffle") { draft.cover.seed = randSeed(); draft.image = null; }
      else if (body.action === "reset") { draft.cover = {seed: draft.seed}; draft.image = null; }
      else if (body.action === "image") draft.image = body.data;
      else if (body.action === "set") {
        const o = body.opts || {};
        if ("hex" in o) delete draft.cover.mat;
        if ("mat" in o) delete draft.cover.hex;
        Object.assign(draft.cover, o); draft.image = null;
      }
      show();
      const prev = $("#cvPrev"); prev.classList.remove("pop"); void prev.offsetWidth; prev.classList.add("pop");
      return;
    }
    if (btn) btn.disabled = true;
    try {
      S = await api("/api/loadouts/cover", {id, ...body});
      renderLoadouts();
      show();
      const prev = $("#cvPrev"); prev.classList.remove("pop"); void prev.offsetWidth; prev.classList.add("pop");
    } catch (e) { toast(e.message); }
    if (btn) btn.disabled = false;
  };
  show();
  $$(".cvsw .sw[data-mat]").forEach(b => b.onclick = () => apply({action: "set", opts: {mat: +b.dataset.mat}}));
  wireColourPicker(hex => apply({action: "set", opts: {hex}}), () => (model().cover || {}).hex);
  if (draft && $("#loName")) $("#loName").addEventListener("input", () => { if ((draft.cover.emblem || "") === "letter") show(); });
  $$(".cvpat [data-pat]").forEach(b => b.onclick = () => apply({action: "set", opts: {pattern: b.dataset.pat}}));
  $("#cvShuffle").onclick = e => apply({action: "shuffle"}, e.currentTarget);
  $("#cvReset").onclick = e => apply({action: "reset"}, e.currentTarget);
  $("#cvUpload").onclick = () => $("#cvFile").click();
  $("#cvFile").onchange = async () => {
    const f = $("#cvFile").files[0]; if (!f) return;
    if (f.size > 15e6) return toast("That picture is too big.");
    try {
      // square it, shrink it to 128 px and keep it as a PNG
      const bmp = await createImageBitmap(f);
      const side = Math.min(bmp.width, bmp.height), c = document.createElement("canvas");
      c.width = c.height = 128;
      const g = c.getContext("2d"); g.imageSmoothingQuality = "high";
      g.drawImage(bmp, (bmp.width - side) / 2, (bmp.height - side) / 2, side, side, 0, 0, 128, 128);
      const data = c.toDataURL("image/png").split(",")[1];
      await apply({action: "image", data}, $("#cvUpload"));
    } catch (e) { toast("Couldn't read that picture."); }
    $("#cvFile").value = "";
  };
}

/* a small colour picker that matches ModHub, instead of the browser's own */
const hsv2hex = (h, s, v) => {
  const f = n => { const k = (n + h / 60) % 6; return v - v * s * Math.max(0, Math.min(k, 4 - k, 1)); };
  return "#" + [f(5), f(3), f(1)].map(x => Math.round(x * 255).toString(16).padStart(2, "0")).join("");
};
const hex2hsv = hex => {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let h = 0;
  if (d) h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [(h * 60 + 360) % 360, mx ? d / mx : 0, mx];
};
function wireColourPicker(onPick, current) {
  const pop = $("#cvPop"), sv = $("#cpSv"), knob = $("#cpKnob"), hue = $("#cpHue"), hexIn = $("#cpHex"), any = $("#cvAny");
  let h = 140, sa = .6, va = .75, t = 0;
  const hex = () => hsv2hex(h, sa, va);
  const draw = (fromText) => {
    sv.style.setProperty("--h", h);
    knob.style.left = sa * 100 + "%"; knob.style.top = (1 - va) * 100 + "%";
    hue.value = Math.round(h);
    $("#cpPrev").style.background = hex();
    if (!fromText) hexIn.value = hex();
    any.style.setProperty("--c", hex()); any.classList.add("on");
  };
  const send = () => { clearTimeout(t); t = setTimeout(() => onPick(hex()), 140); };
  const open = () => {
    const cur = current();
    if (cur && /^#[0-9a-f]{6}$/i.test(cur)) [h, sa, va] = hex2hsv(cur);
    pop.classList.remove("hidden"); any.setAttribute("aria-expanded", "true"); draw(); setTimeout(() => hexIn.focus(), 30);
  };
  const close = () => { pop.classList.add("hidden"); any.setAttribute("aria-expanded", "false"); };
  any.onclick = e => { e.stopPropagation(); pop.classList.contains("hidden") ? open() : close(); };
  const pick = e => {
    const r = sv.getBoundingClientRect();
    sa = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
    va = 1 - Math.max(0, Math.min(1, (e.clientY - r.top) / r.height));
    draw(); send();
  };
  sv.onpointerdown = e => { sv.setPointerCapture(e.pointerId); pick(e); sv.onpointermove = pick; };
  sv.onpointerup = sv.onpointercancel = () => { sv.onpointermove = null; };
  hue.oninput = () => { h = +hue.value; draw(); send(); };
  hexIn.oninput = () => {
    let v = hexIn.value.trim(); if (v && v[0] !== "#") v = "#" + v;
    if (/^#[0-9a-f]{6}$/i.test(v)) { [h, sa, va] = hex2hsv(v); draw(true); send(); }
  };
  $("#cpDone").onclick = close;
  pop.onkeydown = e => { if (e.key === "Escape") { e.stopPropagation(); close(); any.focus(); } if (e.key === "Enter") close(); };
  pop.onclick = e => e.stopPropagation();
  $("#loBody").addEventListener("click", () => { if (!pop.classList.contains("hidden")) close(); });
}

/* ---------- instances ---------- */
function renameInstance(id) {
  const r = (S.installs || []).find(x => x.id === id);
  const row = $(`.inst[data-inst="${CSS.escape(id)}"] .t`);
  if (!r || !row || row.querySelector("input")) return;
  const keep = row.innerHTML;
  row.innerHTML = `<input maxlength="40" aria-label="New name for ${esc(r.name)}" value="${esc(r.name)}"><span class="hint">Enter to save, Esc to cancel</span>`;
  const inp = row.querySelector("input");
  inp.focus(); inp.select();
  let done = false;
  const back = () => { if (!done) { done = true; row.innerHTML = keep; renderInstances(); } };
  const save = async () => {
    const name = inp.value.trim();
    if (!name || name === r.name) return back();
    done = true; inp.disabled = true;
    try { const res = await api("/api/instances/rename", {id, name}); S = res; renderInstances(); renderCatchUp(); toast(res.message); }
    catch (e) { done = false; inp.disabled = false; inp.focus(); toast(e.message); }
  };
  inp.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); save(); } else if (e.key === "Escape") { e.preventDefault(); back(); } };
  inp.onblur = () => setTimeout(() => { if (!done && document.activeElement !== inp) save(); }, 120);
}
function renderInstances() {
  const list = [...(S.installs || [])].sort((a, b) => (b.updated || "").localeCompare(a.updated || ""));
  $("#navInst").textContent = list.length || "";
  $("#updAll").classList.toggle("hidden", !list.some(r => !r.export));
  if (!list.length) {
    $("#instList").innerHTML = `<div class="empty">${emptyArt("chest")}<h3>Nothing installed yet</h3><p>Instances you install from the Install page show up here, so you can update them later with one click.</p></div>`;
    return;
  }
  $("#instList").innerHTML = list.map(r => {
    const c = r.counts || {};
    const what = [c.mod && `${c.mod} ${c.mod === 1 ? "mod" : "mods"}`, c.resourcepack && `${c.resourcepack} ${c.resourcepack === 1 ? "pack" : "packs"}`, c.shader && `${c.shader} ${c.shader === 1 ? "shader" : "shaders"}`].filter(Boolean).join(", ");
    return `<div class="inst" data-inst="${esc(r.id)}">
      <div class="inst-top"><div class="inst-ico">${esc(r.version)}</div>
        <div class="body"><div class="t"><span class="nm" title="${esc(r.name)}">${esc(r.name)}</span><button class="ren" data-iren="${esc(r.id)}" title="Rename" aria-label="Rename ${esc(r.name)}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M4 20h4L19 9l-4-4L4 16v4z"/></svg></button></div>
          <div class="s">Minecraft ${esc(r.version)} with ${LOADER_NAMES[r.loader] || esc(r.loader)}, ${r.export ? "built for" : "in"} ${r.launcher === "folder" ? "a folder" : esc(r.launcher_name)}</div>
          <div class="meta">${(S.crashes || []).some(c => c.install_id === r.id) ? `<span class="tag" style="color:var(--missing);background:rgba(255,90,95,.12)">Crashed</span>` : ""}<span class="tag lo">${esc(r.loadout_name || "My mods")}</span>${what ? `<span class="tag">${esc(what)}</span>` : ""}<span class="tag">Updated ${esc(timeAgo(r.updated))}</span></div>
        </div></div>
      <div class="actions">
        ${r.export ? `<button class="btn" data-iup="${esc(r.id)}">Build a fresh pack</button>` : `<button class="btn go" data-iup="${esc(r.id)}">Update</button>`}
        ${r.export ? "" : `<button class="btn" data-icheck="${esc(r.id)}">Check for problems</button>`}
        ${(r.last_changes || []).length ? `<button class="btn quiet" data-ichg="${esc(r.id)}">What changed</button>` : ""}
        ${r.export || !["why", "tm"].some(f => (S.features || []).includes(f)) ? "" : `<button class="btn quiet" data-itools="${esc(r.id)}">Tools <span class="beta-tag">Beta</span></button>`}
        ${r.open ? `<button class="btn quiet" data-iopen="${esc(r.open)}">Show folder</button>` : ""}
        <button class="btn quiet" data-irm="${esc(r.id)}">Remove from list</button>
      </div>
      <div class="res-line" data-iout></div>
    </div>`;
  }).join("");
  stagger($("#instList"), ".inst");
  $$("[data-iup]").forEach(b => b.onclick = () => updateInstance(b.dataset.iup, b));
  $$("[data-icheck]").forEach(b => b.onclick = () => checkInstance(b.dataset.icheck, b));
  $$("[data-ichg]").forEach(b => b.onclick = () => { const r = (S.installs || []).find(x => x.id === b.dataset.ichg); if (r) showChanges(r.last_changes, `What changed in ${r.name}` + (r.changes_at ? ` (${timeAgo(r.changes_at)})` : "")); });
  $$("[data-iopen]").forEach(b => b.onclick = () => api("/api/open", {path: b.dataset.iopen}).catch(e => toast(e.message)));
  $$("[data-itools]").forEach(b => b.onclick = () => openTools(b.dataset.itools));
  $$("[data-iren]").forEach(b => b.onclick = () => renameInstance(b.dataset.iren));
  $$("[data-irm]").forEach(b => b.onclick = async () => {
    if (!(await askConfirm("Its files stay where they are.", {title: "Remove this from the list?", ok: "Remove"}))) return;
    S = await api("/api/instances/remove", {id: b.dataset.irm}); renderInstances();
  });
}
function changesText(ch) {
  const uniq = [...new Set(ch || [])];
  return uniq.length ? `<b>Updated ${uniq.length}:</b> ${uniq.slice(0, 8).map(esc).join(", ")}${uniq.length > 8 ? " and more" : ""}` : "Everything was already up to date.";
}
async function updateInstance(id, btn) {
  const card = btn.closest(".inst"), out = card.querySelector("[data-iout]");
  const label = btn.textContent;
  card.classList.add("busy"); btn.disabled = true; btn.innerHTML = `<span class="spin"></span> Updating`;
  try {
    const {job} = await api("/api/instances/update", {id});
    const res = await follow(job, v => { if (v.lines.length) out.textContent = v.lines[v.lines.length - 1].trim(); });
    out.innerHTML = changesText(res.changes);
    S = await api("/api/state"); renderInstances();
    const again = $(`.inst[data-inst="${CSS.escape(id)}"] [data-iout]`);
    if (again) {
      again.innerHTML = changesText(res.changes) + ((res.updates || []).length ? ` <button class="linkbtn" data-seechg>See what changed</button>` : "");
      const sc = again.querySelector("[data-seechg]"); if (sc) sc.onclick = () => showChanges(res.updates, `What changed in ${res.instance}`);
    }
    const rec = (S.installs || []).find(r => r.id === id) || {};
    showProblems(res.problems, {instanceId: id, export: rec.export, name: rec.name});
    if (res.changes.length) burst($(`.inst[data-inst="${CSS.escape(id)}"] [data-iup]`));
  } catch (e) {
    out.innerHTML = `<span style="color:var(--missing)">${esc(e.message)}</span>`;
    btn.disabled = false; btn.textContent = label;
  }
  card.classList.remove("busy");
}
$("#updAll").onclick = async () => {
  const b = $("#updAll"); b.disabled = true; b.innerHTML = `<span class="spin"></span> Updating`;
  $("#instAllOut").innerHTML = `<div class="progress"><div class="bar"><div id="allFill"></div></div><div class="now" id="allNow"></div></div>`;
  try {
    const {job} = await api("/api/instances/update_all");
    const res = await follow(job, v => { $("#allFill").style.width = (v.progress * 100) + "%"; if (v.lines.length) $("#allNow").textContent = v.lines[v.lines.length - 1].trim(); });
    const total = res.summary.reduce((n, x) => n + (x.changes || []).length, 0);
    $("#instAllOut").innerHTML = `<div class="banner" style="margin:0 0 18px"><div class="grow"><b>${total ? `Updated ${total} ${total === 1 ? "item" : "items"}` : "Everything was already up to date"}</b>
      <p>${res.summary.map(x => `${esc(x.name)}: ${x.error ? `<span style="color:var(--missing)">${esc(x.error)}</span>` : (x.changes.length ? esc([...new Set(x.changes)].join(", ")) : "up to date")}`).join("<br>")}</p></div></div>`;
    S = await api("/api/state"); renderInstances();
    const allUpdates = res.summary.flatMap(x => x.updates || []);
    if (allUpdates.length) {
      $("#instAllOut .banner").insertAdjacentHTML("beforeend", `<button class="btn sm" id="allChg">See what changed</button>`);
      $("#allChg").onclick = () => showChanges(allUpdates, "What changed");
    }
    const withProblems = res.summary.find(x => (x.problems || []).length);
    if (withProblems) showProblems(withProblems.problems, {instanceId: withProblems.install_id, name: withProblems.name});
    else if (total) burst(b);
  } catch (e) { $("#instAllOut").innerHTML = `<div class="banner err" style="margin:0 0 18px"><div class="grow"><b>Update didn't finish</b><p>${esc(e.message)}</p></div></div>`; }
  b.disabled = false; b.textContent = "Update all";
};





/* small pixel-art icons stay sharp when they're shown bigger than they really are */
function crispIcon(img) {
  if (!img || img.tagName !== "IMG" || !img.naturalWidth) return;
  const shown = Math.max(img.clientWidth, img.clientHeight) * (devicePixelRatio || 1);
  img.classList.toggle("px", img.naturalWidth <= 128 && shown > img.naturalWidth * 1.15);
}
document.addEventListener("load", e => crispIcon(e.target), true);


/* ---------- 4.5: sync keybinds and mod settings ---------- */
const SYNC = {data: null, src: null, to: new Set()};
$("#syncOpen").onclick = async () => {
  openModal("#syncModal"); $("#syncBody").innerHTML = `<p class="help"><span class="spin"></span> Looking at your instances...</p>`;
  try { SYNC.data = await api("/api/keysync"); SYNC.src = null; SYNC.to = new Set(); drawSync(); } catch (e) { $("#syncBody").innerHTML = `<p class="help" style="color:var(--missing)">${esc(e.message)}</p>`; }
};
function drawSync() {
  const d = SYNC.data, places = d.places || [], w = d.what || {keys: true, configs: true};
  if (places.length < 2) { $("#syncBody").innerHTML = `<div class="tools-empty"><b>You need two places to sync</b><p>Install your mods into at least two instances, or one instance plus the Minecraft Launcher, then come back.</p></div>`; return; }
  const ready = places.filter(p => p.keys || p.configs);
  if (!SYNC.src) SYNC.src = (ready.slice().sort((a, b) => (b.keys + b.configs) - (a.keys + a.configs))[0] || places[0]).id;
  if (!SYNC.to.size) places.forEach(p => { if (p.id !== SYNC.src) SYNC.to.add(p.id); });
  SYNC.to.delete(SYNC.src);
  const cnt = p => [p.keys ? `${p.keys} keys` : "", p.configs ? `${p.configs} mod settings files` : ""].filter(Boolean).join(", ") || "Not played yet";
  const members = new Set(places.filter(p => p.member).map(p => p.id));
  $("#syncBody").innerHTML = `
    ${d.running ? `<div class="tools-note warn">Minecraft is open. Close it before syncing, or it puts the old settings back when it quits.</div>` : ""}
    <div class="sync-what"><label class="check"><input type="checkbox" id="swKeys" ${w.keys ? "checked" : ""}> Keybinds</label><label class="check"><input type="checkbox" id="swCfg" ${w.configs ? "checked" : ""}> Mod settings</label></div>
    <div class="sync-cols">
      <div><h4>Copy from</h4>${places.map(p => `<label class="sync-row ${SYNC.src === p.id ? "on" : ""}"><input type="radio" name="syncSrc" value="${esc(p.id)}" ${SYNC.src === p.id ? "checked" : ""} ${p.keys || p.configs ? "" : "disabled"}><span class="grow"><b>${esc(p.name)}</b><small>${esc(p.sub)}. ${esc(cnt(p))}</small></span></label>`).join("")}</div>
      <div><h4>Copy to</h4>${places.filter(p => p.id !== SYNC.src).map(p => `<label class="sync-row"><input type="checkbox" data-to="${esc(p.id)}" ${SYNC.to.has(p.id) ? "checked" : ""}><span class="grow"><b>${esc(p.name)}</b><small>${esc(p.sub)}</small></span></label>`).join("")}</div>
    </div>
    <div class="actions"><button class="btn go" id="syncGo">Copy now</button></div>
    <div class="sync-auto"><label class="check"><input type="checkbox" id="syncAuto" ${d.auto ? "checked" : ""}> <span><b>Keep them in sync</b><small>When you change a key or mod setting in ${d.auto && members.size ? "any of these" : "the instances above"}, ModHub copies it to the others after you quit the game.</small></span></label></div>`;
  $("#syncFoot").textContent = d.last ? `Last synced ${timeAgo(d.last.at)}: ${d.last.from} to ${d.last.to.length ? d.last.to.join(", ") : "nowhere"}.` : "ModHub keeps a copy of each original settings file.";
  const what = () => ({keys: $("#swKeys").checked, configs: $("#swCfg").checked});
  $$("[name=syncSrc]").forEach(r => r.onchange = () => { SYNC.src = r.value; SYNC.to = new Set(); drawSync(); });
  $$("[data-to]").forEach(c => c.onchange = () => { c.checked ? SYNC.to.add(c.dataset.to) : SYNC.to.delete(c.dataset.to); });
  const saveSet = async () => { try { SYNC.data = await api("/api/keysync/set", {auto: $("#syncAuto").checked, members: [SYNC.src, ...SYNC.to], what: what()}); } catch (e) { toast(e.message); } };
  $("#swKeys").onchange = $("#swCfg").onchange = saveSet;
  $("#syncAuto").onchange = async () => { await saveSet(); drawSync(); toast($("#syncAuto") && SYNC.data.auto ? "Keybinds and mod settings will stay in sync" : "Syncing turned off"); };
  $("#syncGo").onclick = async () => {
    const b = $("#syncGo"), to = [...SYNC.to];
    if (!to.length) return toast("Tick at least one place to copy to");
    b.disabled = true; b.innerHTML = `<span class="spin"></span> Copying`;
    try {
      const r = await api("/api/keysync/copy", {source: SYNC.src, targets: to, what: what()});
      SYNC.data = r; if (SYNC.data.auto) await saveSet(); drawSync();
      toast(`Copied ${[r.keys ? "keybinds" : "", r.files ? plural(r.files, "settings file", "settings files") : ""].filter(Boolean).join(" and ") || "settings"} to ${r.copied.join(", ")}`);
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = "Copy now"; }
  };
}
/* ---------- links: only with permission; removing ModHub ---------- */
function renderLinks() {
  const l = S.links || {};
  $("#linksBanner").classList.toggle("hidden", !l.ask);
  $("#linksSet").classList.toggle("hidden", l.on === null || l.on === undefined);
  $("#linksSetBox").checked = !!l.on;
}
const setLinks = async on => { try { S = await api("/api/links", {on}); renderLinks(); toast(on ? "Pack links now open in ModHub" : "Pack links won't open ModHub"); } catch (e) { toast(e.message); } };
$("#linksYes").onclick = () => setLinks(true);
$("#linksNo").onclick = () => setLinks(false);
$("#linksSetBox").onchange = e => setLinks(e.target.checked);
$("#uninstGo").onclick = async () => {
  const b = $("#uninstGo");
  if (!b.dataset.sure) {
    try {
      const p = await api("/api/uninstall/preview");
      const list = [...p.files, ...p.folders].map(x => `<li><code>${esc(x)}</code></li>`).join("");
      $("#uninstBody").insertAdjacentHTML("beforeend", `<div class="uninst-list"><p class="help">This removes:</p><ul>${list}${p.links ? "<li>The link setup for modhub:// and .modhub</li>" : ""}</ul><p class="help">Then ModHub closes, and the last files go a few seconds later. There's nothing else to delete.</p></div>`);
    } catch (e) { return toast(e.message); }
    b.dataset.sure = "1"; b.textContent = "Yes, remove ModHub"; return;
  }
  b.disabled = true; b.innerHTML = `<span class="spin"></span> Removing`;
  try { await api("/api/uninstall", {confirm: "remove"}); api = () => new Promise(() => {}); const top = setTimeout(() => {}, 0); for (let i = 0; i <= top; i++) { clearInterval(i); clearTimeout(i); } document.body.innerHTML = `<div style="display:grid;place-items:center;height:100vh;font:600 18px var(--body);color:var(--text)">ModHub has been removed. You can close this window.</div>`; }
  catch (e) { toast(e.message); b.disabled = false; b.textContent = "Yes, remove ModHub"; }
};
/* ---------- 4.3 beta: instance tools (why is this here, time machine), storage, popular ---------- */
const TOOLS = {id: null, tab: "mods", mods: null, modQ: "", open: null};
function openTools(id, tab) {
  const r = (S.installs || []).find(x => x.id === id); if (!r) return;
  const feats = S.features || [];
  Object.assign(TOOLS, {id, mods: null, open: null, modQ: ""});
  $("#toolsTitle").textContent = r.name; $("#toolsSub").textContent = `Minecraft ${r.version} with ${LOADER_NAMES[r.loader] || r.loader}`;
  $$("[data-ttab]").forEach(b => b.classList.toggle("hidden", !feats.includes({mods: "why", tm: "tm"}[b.dataset.ttab])));
  const first = $$("[data-ttab]:not(.hidden)")[0];
  if (!first) return;
  $(".tools-tabs").classList.toggle("hidden", $$("[data-ttab]:not(.hidden)").length < 2);
  openModal("#toolsModal"); toolsTab(tab || first.dataset.ttab);
}
function toolsTab(t) {
  TOOLS.tab = t; $("#toolsFoot").textContent = "";
  $$("[data-ttab]").forEach(b => { b.classList.toggle("on", b.dataset.ttab === t); b.setAttribute("aria-selected", b.dataset.ttab === t); });
  ({mods: loadMods, tm: loadTm})[t]();
}
$$("[data-ttab]").forEach(b => b.onclick = () => toolsTab(b.dataset.ttab));
const toolsLoading = msg => { $("#toolsBody").innerHTML = `<p class="help tools-wait"><span class="spin"></span> ${msg}</p>`; };
const toolsErr = e => { $("#toolsBody").innerHTML = `<p class="help" style="color:var(--missing)">${esc(e.message)}</p>`; };

/* why is this here */
async function loadMods() {
  toolsLoading("Looking at the mods...");
  try { TOOLS.mods = (await api("/api/instance/mods", {id: TOOLS.id})).mods; drawMods(); } catch (e) { toolsErr(e); }
}
function modWhy(m) {
  const by = f => TOOLS.mods.find(x => x.file === f);
  if (m.source === "library") return `You added <b>${esc(m.name)}</b> to your library.`;
  if (m.source === "hand") return `This file was put in the mods folder by hand (or by another app), not by ModHub.`;
  const chain = [], seen = new Set([m.file]);
  let cur = m;
  while (cur && cur.needed_by.length && chain.length < 5) {
    const next = cur.needed_by.map(by).find(x => x && !seen.has(x.file));
    if (!next) break;
    chain.push(next); seen.add(next.file); cur = next;
    if (next.source !== "dependency") break;
  }
  if (!chain.length) return `ModHub added <b>${esc(m.name)}</b> because another mod needed it, but <b>nothing needs it any more</b>.`;
  const root = chain[chain.length - 1], B = x => `<b>${esc(x.name)}</b>`;
  let t = `ModHub added ${B(m)} because ${B(chain[0])} needs it`;
  for (let i = 1; i < chain.length; i++) t += `. ${B(chain[i - 1])} is there for ${B(chain[i])}`;
  return t + (root.source === "library" ? (chain.length === 1 ? `, and you added ${B(root)} to your library.` : `, which you added to your library.`) : ".");
}
function drawMods() {
  const q = TOOLS.modQ.toLowerCase(), list = TOOLS.mods.filter(m => !q || (m.name + " " + m.id).toLowerCase().includes(q));
  const tag = m => !m.on ? `<span class="tag">Off</span>` : m.unneeded ? `<span class="tag warn">Not needed</span>` :
    m.source === "library" ? `<span class="tag lib">Your library</span>` : m.source === "hand" ? `<span class="tag">Added by hand</span>` : `<span class="tag">Needed by ${m.needed_by.length}</span>`;
  const n = f => (TOOLS.mods.find(x => x.file === f) || {}).name || f;
  const unneeded = TOOLS.mods.filter(m => m.unneeded).length;
  $("#toolsBody").innerHTML = `<div class="tools-bar"><input class="tools-q" id="modQ" placeholder="Search ${TOOLS.mods.length} mods" value="${esc(TOOLS.modQ)}" aria-label="Search mods"><span class="grow"></span>${unneeded ? `<span class="help">${plural(unneeded, "mod isn't", "mods aren't")} needed any more</span>` : ""}</div>
    <div class="why-list">${list.map(m => `<div class="wm ${TOOLS.open === m.file ? "open" : ""}" data-why="${esc(m.file)}">
      <button class="wm-h">${m.icon ? `<img src="${esc(m.icon)}" alt="">` : `<span class="wm-ph">${esc((m.name || "?").charAt(0))}</span>`}<span class="grow"><b>${esc(m.name)}</b><small>${esc(m.version || m.file)}</small></span>${tag(m)}</button>
      ${TOOLS.open === m.file ? `<div class="wm-b"><p>${modWhy(m)}</p>
        <div class="wm-cols"><div><h5>It needs</h5>${m.needs_files.length ? m.needs_files.map(f => `<button class="chip" data-jump="${esc(f)}">${esc(n(f))}</button>`).join("") : `<span class="help">Nothing else</span>`}</div>
        <div><h5>Needed by</h5>${m.needed_by.length ? m.needed_by.map(f => `<button class="chip" data-jump="${esc(f)}">${esc(n(f))}</button>`).join("") : `<span class="help">No other mods</span>`}</div></div>
        ${m.unneeded ? `<button class="btn sm" data-modoff="${esc(m.file)}">Turn it off</button>` : ""}</div>` : ""}
    </div>`).join("")}</div>`;
  $("#toolsFoot").textContent = "Tap a mod to see why it's in this instance.";
  const qi = $("#modQ"); qi.oninput = () => { TOOLS.modQ = qi.value; const pos = qi.selectionStart; drawMods(); const x = $("#modQ"); x.focus(); x.setSelectionRange(pos, pos); };
  $$(".wm-h").forEach(b => b.onclick = () => { const f = b.parentElement.dataset.why; TOOLS.open = TOOLS.open === f ? null : f; drawMods(); });
  $$("[data-jump]").forEach(b => b.onclick = () => { TOOLS.open = b.dataset.jump; TOOLS.modQ = ""; drawMods(); const el = $(`[data-why="${CSS.escape(b.dataset.jump)}"]`); if (el) el.scrollIntoView({block: "nearest", behavior: "smooth"}); });
  $$("[data-modoff]").forEach(b => b.onclick = async () => { try { TOOLS.mods = (await api("/api/instance/mod_off", {id: TOOLS.id, file: b.dataset.modoff})).mods; TOOLS.open = null; drawMods(); toast("Turned it off. You can turn it back on by renaming the file"); } catch (e) { toast(e.message); } });
}

/* time machine */
async function loadTm() {
  toolsLoading("Opening the timeline...");
  try { drawTm(await api("/api/tm", {id: TOOLS.id})); } catch (e) { toolsErr(e); }
}
function drawTm(d) {
  const list = d.snapshots || [];
  const fmt = at => new Date(at).toLocaleString([], {weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
  $("#toolsBody").innerHTML = (d.running ? `<div class="tools-note warn">Minecraft is open. Close it before going back.</div>` : "") +
    (list.length ? `<ol class="tm">${list.map((s, i) => `<li class="${s.current ? "now" : ""}"><span class="tm-dot" aria-hidden="true"></span>
      <div class="grow"><div class="tm-when">${s.current ? `<b class="tm-now">Now</b> ` : ""}${esc(fmt(s.at))} <span class="help">${esc(timeAgo(s.at))}</span></div>
      <div class="tm-what">${esc(s.label)}</div>${s.detail ? `<div class="help">${esc(s.detail)}</div>` : ""}<div class="help">${plural(s.mods, "mod", "mods")}${s.off ? `, ${s.off} off` : ""}</div></div>
      ${s.current ? "" : `<button class="btn sm" data-tmgo="${esc(s.at)}">Go back to this</button>`}</li>`).join("")}</ol>`
      : `<div class="tools-empty"><b>The timeline starts now</b><p>ModHub remembers this instance's mods every time they change, whether ModHub changed them or you did. Come back after your next update.</p></div>`);
  $("#toolsFoot").textContent = "Keeps the last 30 changes. Worlds and settings aren't touched, only mods.";
  $$("[data-tmgo]").forEach(b => b.onclick = async () => {
    if (!confirmInline(b, "Sure? Click again")) return;
    b.disabled = true; b.innerHTML = `<span class="spin"></span> Going back`;
    try { const r = await follow((await api("/api/tm/restore", {id: TOOLS.id, at: b.dataset.tmgo})).job); toast(`${r.instance} is back to ${r.when}`); loadTm(); S = await api("/api/state"); renderInstances(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = "Go back to this"; }
  });
}

/* storage */
function fmtBytes(n) { if (!n) return "0 MB"; const u = ["B", "KB", "MB", "GB", "TB"]; let i = Math.min(4, Math.floor(Math.log(n) / Math.log(1024))); return (n / Math.pow(1024, i)).toFixed(i >= 3 ? 1 : 0) + " " + u[i]; }
const PART_NAMES = {saves: "Worlds", mods: "Mods", resourcepacks: "Resource packs", shaderpacks: "Shaders", screenshots: "Screenshots", logs: "Logs", "crash-reports": "Crash reports"};
async function loadStorage() {
  const box = $("#storageBody");
  box.innerHTML = `<p class="help"><span class="spin"></span> Measuring your instances...</p>`;
  try { drawStorage(await follow((await api("/api/storage")).job)); } catch (e) { box.innerHTML = `<p class="help" style="color:var(--missing)">${esc(e.message)}</p><button class="btn" id="storageGo">Try again</button>`; $("#storageGo").onclick = loadStorage; }
}
function drawStorage(d) {
  const max = Math.max(1, ...d.instances.map(i => i.total)), total = d.instances.reduce((a, i) => a + i.total, 0) + Object.values(d.modhub).reduce((a, b) => a + b, 0);
  const keys = Object.keys(PART_NAMES);
  $("#storageBody").innerHTML = `<p class="st-total"><b>${fmtBytes(total)}</b> in your instances and ModHub</p>
    <div class="st-legend">${keys.map((k, i) => `<span><i class="sp${i}"></i>${PART_NAMES[k]}</span>`).join("")}</div>
    ${d.instances.map(r => `<div class="st-row"><div class="st-top"><b>${esc(r.name)}</b><span class="help">${r.played ? `Played ${esc(timeAgo(r.played))}` : "Not played yet"}</span><span class="grow"></span><b>${fmtBytes(r.total)}</b><button class="btn quiet sm" data-stopen="${esc(r.path)}">Show folder</button></div>
      <div class="st-bar" style="--w:${Math.max(2, r.total / max * 100)}%">${keys.map((k, i) => r.parts[k] ? `<i class="sp${i}" style="flex:${r.parts[k]}" title="${PART_NAMES[k]}: ${fmtBytes(r.parts[k])}"></i>` : "").join("")}</div></div>`).join("")}
    <div class="st-own"><h4>ModHub's own files</h4>${Object.entries(d.modhub).map(([k, v]) => `<span>${esc(k)} <b>${fmtBytes(v)}</b></span>`).join("")}</div>
    <h4 class="st-h">Safe to clear</h4>
    ${d.cleanups.map(c => `<label class="check st-clean"><input type="checkbox" data-sc="${c.key}" ${c.count ? "checked" : "disabled"}><span class="grow"><b>${esc(c.label)}</b><small>${esc(c.desc)}</small></span><b>${c.count ? fmtBytes(c.size) : "Nothing"}</b></label>`).join("")}
    <label class="check st-clean"><input type="checkbox" data-sc="tm"><span class="grow"><b>Old time machine points</b><small>Points more than 30 days old. Each instance keeps at least its latest one.</small></span><b>${fmtBytes(d.modhub["Time machine"] || 0)} in all</b></label>
    <div class="actions"><button class="btn go" id="storageClean">Clear selected</button><button class="btn quiet" id="storageGo">Measure again</button></div>`;
  $$("[data-stopen]").forEach(b => b.onclick = () => api("/api/open", {path: b.dataset.stopen}).catch(e => toast(e.message)));
  $("#storageGo").onclick = loadStorage;
  $("#storageClean").onclick = async () => {
    const keys = $$("[data-sc]:checked").map(x => x.dataset.sc); if (!keys.length) return toast("Pick something to clear");
    try { const r = await api("/api/storage/clean", {keys}); toast(r.files ? `Cleared ${plural(r.files, "file", "files")}, ${fmtBytes(r.freed)}` : "Cleared"); loadStorage(); } catch (e) { toast(e.message); }
  };
}
$("#storageGo").onclick = loadStorage;

/* popular with ModHub users */
let popData = null, popFor = "";
async function renderHomePop() {
  const box = $("#homePop"); if (!box) return;
  const v = (S.last || {}).version || ((S.versions || []).find(x => x.type === "release") || {}).v || "", ld = (S.last || {}).loader || S.loader || "fabric";
  const head = `<div class="hc-h"><div class="grow"><h3>Popular with ModHub players <span class="beta-tag">Beta</span></h3><small>${v ? `The mods ModHub players use most, for Minecraft ${esc(v)}` : ""}</small></div>
    <label class="check pop-share" title="Adds 1 to each of your mods' anonymous tally, once. Nothing about you is sent."><input type="checkbox" id="popShare" ${S.pop_share !== false ? "checked" : ""}> Count my mods</label></div>`;
  const key = v + "|" + ld;
  const paint = () => {
    box.innerHTML = head + (popData.length ? `<div class="hpicks">${popData.slice(0, 8).map((m, i) => `<button class="hpick" data-pp="${i}">${ico(m)}<div class="body"><div class="t">${esc(m.name)}${isFav(m) ? ` <span class="tag lib">Yours</span>` : ""}</div><div class="s">${m.players} ${m.players === 1 ? "player" : "players"}</div></div></button>`).join("")}</div>`
      : `<p class="h-empty">Not enough ModHub players have counted their mods yet. Check back soon.</p>`);
    $$("#homePop [data-pp]").forEach(b => b.onclick = () => openModPage(popData[+b.dataset.pp]));
    $("#popShare").onchange = async e => { try { S = await api("/api/popular/share", {on: e.target.checked}); toast(e.target.checked ? "Thanks. Your mods count towards Popular" : "Your mods won't be counted"); } catch (err) { toast(err.message); } };
  };
  if (popData && popFor === key) return paint();
  box.innerHTML = head + `<div class="hpicks">${Array.from({length: 4}, () => `<div class="dskel" style="height:60px"></div>`).join("")}</div>`;
  try { popData = (await api("/api/popular", {version: v, loader: ld})).mods || []; popFor = key; } catch (e) { popData = []; }
  paint();
}
/* ---------- 4.2.1: open a pack from a link, a .modhub file, or a copied link ---------- */
$("#shareLinkCopy").onclick = () => { if ($("#shareLink").value) copyText($("#shareLink").value, "Link copied. Send it to a friend"); };
$("#clipSet").onchange = async e => { try { S = await api("/api/share/clip_setting", {on: e.target.checked}); } catch (err) { toast(err.message); } };
function openPackCode(code) {
  closeOffer();
  openShare("get"); $("#shareIn").value = code; $("#shareOpen").click();
}
function closeOffer() { const o = $("#clipOffer"); if (o) { o.classList.add("bye"); setTimeout(() => o.remove(), 250); } }
function offerPack(code) {
  closeOffer();
  const el = document.createElement("div");
  el.id = "clipOffer"; el.className = "clip-offer"; el.setAttribute("role", "dialog"); el.setAttribute("aria-label", "Open the modpack you copied");
  el.innerHTML = `<div class="co-ico" aria-hidden="true">${BOX_ICON}</div><div class="grow"><b>Open the modpack you copied?</b><p>${code.startsWith("MH1L-") ? "A live pack" : "A shared pack"} is on your clipboard.</p></div>
    <button class="btn go sm" id="coOpen">Open it</button><button class="btn quiet sm" id="coNo" aria-label="No thanks">No thanks</button>`;
  document.body.appendChild(el);
  $("#coOpen").onclick = () => openPackCode(code);
  $("#coNo").onclick = closeOffer;
}
const BOX_ICON = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/></svg>`;
let pendBusy = false;
async function checkPending(clipboard) {
  if (pendBusy) return; pendBusy = true;
  try {
    const r = await api("/api/share/pending", {clipboard});
    if (r.code) {
      if (r.from === "link") openPackCode(r.code);
      else if (!$("#shareModal") || $("#shareModal").classList.contains("hidden")) offerPack(r.code);
    }
  } catch (e) {} finally { pendBusy = false; }
}
window.addEventListener("focus", () => checkPending(!!S.clip_detect));
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkPending(!!S.clip_detect); });
setInterval(() => checkPending(false), 3000);
setTimeout(() => checkPending(false), 1200);
/* ---------- 4.1: watching for mods, live packs ---------- */
function renderHomeWatch() {
  const box = $("#homeWatch"); if (!box) return;
  const list = S.watch_list || [];
  box.classList.toggle("home-mini", !list.length);
  if (!list.length) {
    box.innerHTML = `<div class="mini-row"><span class="mini-ico" aria-hidden="true">${BELL}</span><p><b>Waiting for a mod?</b> If one isn't out for your version yet, open its page and choose <b>Tell me when it's out</b>.</p></div>`;
    return;
  }
  box.innerHTML = `<div class="hc-h"><div class="grow"><h3>Watching</h3><small>Mods you're waiting for. Checked every hour</small></div><button class="btn quiet sm" id="watchNow">Check now</button></div>`
    + (list.length ? list.slice(0, 6).map((w, i) => `<div class="hrow">${ico(w)}<div class="body"><div class="t">${esc(w.name)}</div><div class="s">For ${esc(w.version)}${w.auto ? ", adds itself when it's out" : ""}. Since ${esc(timeAgo(w.since))}</div></div>
        <button class="btn quiet sm icon-x" data-unwatch="${i}" aria-label="Stop watching ${esc(w.name)}" title="Stop watching">&times;</button></div>`).join("")
        + (list.length > 6 ? `<p class="h-empty">And ${list.length - 6} more.</p>` : "")
      : `<p class="h-empty">When a mod isn't out for your version yet, open its page and tap <b>Tell me when it's out</b>. Mods in your library are watched for you.</p>`);
  $$("#homeWatch [data-unwatch]").forEach(b => b.onclick = async () => { try { S = await api("/api/watch/remove", {wk: list[+b.dataset.unwatch].wk}); renderHomeWatch(); } catch (e) { toast(e.message); } });
  const now = $("#watchNow");
  if (now) now.onclick = async () => {
    now.disabled = true; now.innerHTML = `<span class="spin"></span>`;
    try { const r = await api("/api/watch/check"); S = await api("/api/state"); renderCatchUp(); renderHomeWatch();
      toast(r.found.length ? `${r.found.map(x => x.name).join(", ")} ${r.found.length === 1 ? "is" : "are"} out now` : "Nothing new yet"); }
    catch (e) { toast(e.message); now.disabled = false; now.textContent = "Check now"; }
  };
}
function renderHomeLive() {
  const box = $("#homeLive"); if (!box) return;
  const list = S.live_packs || [];
  const off = !S.live_enabled && !list.length;
  box.classList.toggle("hidden", off); $("#homeWatch").classList.toggle("home-wide", off);
  if (off) return;
  const head = `<div class="hc-h"><div class="grow"><h3>Live packs</h3><small>${list.length ? "Shared modpacks that stay in sync" : ""}</small></div><button class="btn quiet sm" id="liveShare">Share one</button></div>`;
  if (!list.length) { box.innerHTML = head + `<p class="h-empty">Share a modpack as a <b>live pack</b> and your friends get your changes as you make them. Paste a friend's live code to follow theirs.</p>`; }
  else box.innerHTML = head + list.map((l, i) => `<div class="hrow"><div class="ico live-ico ${l.role}">${l.role === "host" ? "&#8593;" : "&#8595;"}</div>
      <div class="body"><div class="t">${esc(l.name)}</div><div class="s">${l.role === "host" ? "You share this. Friends who have the link get your changes" : l.ended ? "Your friend stopped sharing it" : l.pending ? `Changed: ${livePendingText(l.pending)}` : `Following. Checked ${esc(timeAgo(l.checked))}`}</div></div>
      ${l.role === "host" ? `<button class="btn quiet sm" data-lcopy="${i}">Copy link</button><button class="btn quiet sm" data-lstop="${i}">Stop</button>`
        : l.pending ? `<button class="btn go sm" data-lapply="${i}">Update</button>` : `<button class="btn quiet sm" data-lunf="${i}">${l.ended ? "Remove" : "Unfollow"}</button>`}</div>`).join("");
  $("#liveShare").onclick = () => openShare("give");
  $$("#homeLive [data-lcopy]").forEach(b => b.onclick = () => copyText(packLink(list[+b.dataset.lcopy].code), "Live link copied"));
  $$("#homeLive [data-lstop]").forEach(b => b.onclick = async () => {
    const l = list[+b.dataset.lstop];
    if (!confirmInline(b, "Stop sharing?")) return;
    try { S = await api("/api/share/live/stop", {loadout: l.loadout}); renderHomeLive(); toast(`${l.name} isn't live any more. Friends keep what they have.`); } catch (e) { toast(e.message); }
  });
  $$("#homeLive [data-lunf]").forEach(b => b.onclick = async () => { try { S = await api("/api/share/live/unfollow", {loadout: list[+b.dataset.lunf].loadout}); renderHomeLive(); renderCatchUp(); } catch (e) { toast(e.message); } });
  $$("#homeLive [data-lapply]").forEach(b => b.onclick = () => applyLive(list[+b.dataset.lapply].loadout, b));
}
function confirmInline(b, q) {
  if (b.dataset.sure) return true;
  b.dataset.sure = "1"; const t = b.textContent; b.textContent = q;
  setTimeout(() => { if (b.isConnected) { delete b.dataset.sure; b.textContent = t; } }, 3500);
  return false;
}
async function copyText(t, msg) { try { await navigator.clipboard.writeText(t); } catch (e) { const a = document.createElement("textarea"); a.value = t; document.body.appendChild(a); a.select(); document.execCommand("copy"); a.remove(); } toast(msg); }
function livePendingText(p) {
  const a = p.added || [], r = p.removed || [];
  const parts = [];
  if (a.length) parts.push(`added ${a.slice(0, 3).map(x => x.name).join(", ")}${a.length > 3 ? ` and ${a.length - 3} more` : ""}`);
  if (r.length) parts.push(`removed ${r.slice(0, 3).map(x => x.name).join(", ")}${r.length > 3 ? ` and ${r.length - 3} more` : ""}`);
  return parts.join("; ") || "small changes";
}
async function applyLive(lid, b) {
  if (b) { b.disabled = true; b.innerHTML = `<span class="spin"></span> Updating`; }
  try {
    const res = await follow((await api("/api/share/live/apply", {loadout: lid})).job);
    S = await api("/api/state"); renderAll();
    toast(`${res.loadout} is up to date` + (res.instances.length ? `, and so ${res.instances.length === 1 ? "is" : "are"} ${res.instances.join(", ")}` : ""));
    burst($("#catchUp") || document.body);
  } catch (e) { toast(e.message); if (b) { b.disabled = false; b.textContent = "Try again"; } }
}
function liveCards() {
  return (S.live_packs || []).filter(l => l.role === "follow" && l.pending && !l.pending.later).map(l => `<div class="catch rise live-catch" data-lid="${esc(l.loadout)}"><div class="ico live-ico follow">&#8595;</div>
    <div class="grow"><b>${esc(l.name)} was updated by your friend</b><p>${esc(livePendingText(l.pending).replace(/^./, c => c.toUpperCase()))}.</p></div>
    <button class="btn go sm" data-lgo>Update pack</button><button class="btn quiet sm" data-llater>Not now</button></div>`).join("");
}
/* ---------- mods that caught up ---------- */
function renderCatchUp() {
  const list = S.caught_up || [];
  const navI = $(".nav[data-tab=instances]");
  let dot = navI.querySelector(".dot-new");
  if (list.length && !dot) { navI.insertAdjacentHTML("beforeend", `<span class="dot-new" title="A mod you were waiting for is out"></span>`); $("#navInst").style.display = "none"; }
  if (!list.length && dot) { dot.remove(); $("#navInst").style.display = ""; }
  $("#catchUp").innerHTML = liveCards() + list.map(c => {
    const has = (S.installs || []).some(r => r.version === c.version && !r.export);
    if (c.auto_added) return `<div class="catch rise" data-ck="${esc(c.key)}|${esc(c.version)}">${ico(c)}
      <div class="grow"><b>${esc(c.name)} is out for Minecraft ${esc(c.version)}</b><p>ModHub added it to your library${has ? " and your " + esc(c.version) + " instances" : ""}, like you asked.</p></div>
      <button class="btn quiet sm" data-cdismiss>OK</button></div>`;
    return `<div class="catch rise" data-ck="${esc(c.key)}|${esc(c.version)}">${ico(c)}
      <div class="grow"><b>${esc(c.name)} is now out for Minecraft ${esc(c.version)}</b><p>You were waiting for it${c.release ? `. Version ${esc(c.release)}` : ""}.</p></div>
      <button class="btn go sm" data-capply>${has ? `Add it to my ${esc(c.version)} instances` : `Install for ${esc(c.version)}`}</button>
      <button class="btn quiet sm" data-cdismiss>Dismiss</button></div>`;
  }).join("");
  $$("#catchUp .live-catch").forEach(el => {
    const lid = el.dataset.lid;
    el.querySelector("[data-lgo]").onclick = ev => applyLive(lid, ev.currentTarget);
    el.querySelector("[data-llater]").onclick = async () => { try { S = await api("/api/share/live/later", {loadout: lid}); renderCatchUp(); renderHomeLive(); } catch (e) { toast(e.message); } };
  });
  $$("#catchUp .catch:not(.live-catch)").forEach(el => {
    const [key, version] = el.dataset.ck.split("|");
    el.querySelector("[data-cdismiss]").onclick = async () => { S = await api("/api/caught_up/dismiss", {key, version}); renderCatchUp(); };
    if (!el.querySelector("[data-capply]")) return;
    el.querySelector("[data-capply]").onclick = async ev => {
      const b = ev.currentTarget;
      if (!(S.installs || []).some(r => r.version === version && !r.export)) { go("install"); renderVersions(version); updateSteps(); return; }
      b.disabled = true; b.innerHTML = `<span class="spin"></span> Adding`;
      try {
        const {job} = await api("/api/caught_up/apply", {key, version});
        const res = await follow(job);
        S = await api("/api/state"); renderCatchUp(); renderInstances();
        toast(`Added to ${res.instances.join(", ")}`); burst($("#catchUp") || document.body);
      } catch (e) { toast(e.message); b.disabled = false; b.textContent = "Try again"; }
    };
  });
}
setInterval(async () => { try { const r = await api("/api/state");
  const was = JSON.stringify([S.caught_up, S.live_packs, S.watch_list]);
  if (JSON.stringify([r.caught_up, r.live_packs, r.watch_list]) !== was) {
    const newLive = (r.live_packs || []).filter(l => l.pending && !l.pending.later && !(S.live_packs || []).some(o => o.loadout === l.loadout && o.pending && o.pending.rev === l.pending.rev));
    Object.assign(S, {caught_up: r.caught_up, installs: r.installs, live_packs: r.live_packs, watch_list: r.watch_list, favorites: r.favorites});
    renderCatchUp(); renderHome();
    newLive.forEach(l => toast(`${l.name} has changes from your friend`));
  } } catch (e) {} }, 5 * 60 * 1000);

/* ---------- problems popup ---------- */
const PROB_ICON = {open: "!", fixed: "✓", off: "–"};
function showProblems(problems, ctx = {}) {
  if (!problems || !problems.length) return false;
  const open = problems.filter(p => p.status === "open"), fixed = problems.filter(p => p.status === "fixed");
  const canTurnOff = ctx.instanceId && !ctx.export;
  const row = (p, i) => {
    const btns = [];
    if (p.status === "open" && canTurnOff) {
      btns.push(`<button class="btn sm" data-off="${i}" data-file="${esc(p.file)}">Turn off ${esc(p.mod)}</button>`);
      if (p.type === "conflict" && p.on_file) btns.push(`<button class="btn sm" data-off="${i}" data-file="${esc(p.on_file)}">Turn off ${esc(p.on_name)}</button>`);
    }
    if (p.status === "open" && p.type === "missing") btns.push(`<a class="btn sm quiet" href="https://modrinth.com/mods?q=${encodeURIComponent(p.on)}" target="_blank" rel="noopener">Look for ${esc(p.on)}</a>`);
    const tip = p.status === "fixed" ? esc(p.fix || "Fixed.")
      : p.type === "conflict" ? "These two can't run together right now. Turn one off, or wait for an update."
      : p.type === "minecraft" ? "Turn it off for now, or wait for an update for this version."
      : p.type === "missing" ? "ModHub couldn't find it on Modrinth. Add it yourself, or turn this mod off."
      : "Turn it off for now, or wait for an update.";
    return `<div class="prob ${p.status}" data-prow="${i}"><div class="ic">${PROB_ICON[p.status] || "!"}</div>
      <div class="grow"><b>${esc(p.message)}</b><p>${tip}</p>${btns.length ? `<div class="actions">${btns.join("")}</div>` : ""}</div></div>`;
  };
  $("#probBody").innerHTML = `
    <h2 id="probTitle">${open.length ? (open.length === 1 ? "One thing needs you" : `${open.length} things need you`) : `ModHub fixed ${fixed.length === 1 ? "a problem" : fixed.length + " problems"}`}</h2>
    <p class="lede">${open.length
      ? `Some mods in ${esc(ctx.name || "this instance")} don't work together, so the game would show an error. ${fixed.length ? `ModHub already fixed ${fixed.length}.` : ""}`
      : `Some mods in ${esc(ctx.name || "this instance")} didn't work together. ModHub sorted it out, so the game should start normally.`}</p>
    ${open.map(p => row(p, problems.indexOf(p))).join("")}
    ${fixed.map(p => row(p, problems.indexOf(p))).join("")}
    ${open.length && ctx.export ? `<p class="help" style="margin-top:12px">This was built as a modpack file, so remove one of the mods from your loadout and build it again.</p>` : ""}
    <div class="foot"><button class="btn go" data-close>${open.length ? "Done" : "Great"}</button></div>`;
  openModal("#probModal");
  $$("#probBody [data-off]").forEach(b => b.onclick = async () => {
    const rowEl = b.closest(".prob");
    b.disabled = true;
    try {
      await api("/api/problems/turn_off", {id: ctx.instanceId, file: b.dataset.file});
      rowEl.className = "prob off";
      rowEl.querySelector(".ic").textContent = "–";
      rowEl.querySelector(".actions").innerHTML = `<span class="help" style="margin:0">Turned off ${esc(b.textContent.replace("Turn off ", ""))} in this instance. ModHub won't add it back here.</span>`;
      toast("Turned off");
    } catch (e) { toast(e.message); b.disabled = false; }
  });
  return true;
}
async function checkInstance(id, btn) {
  const label = btn.textContent; btn.disabled = true; btn.innerHTML = `<span class="spin"></span> Checking`;
  try {
    const {job} = await api("/api/instances/check", {id});
    const res = await follow(job);
    if (!showProblems(res.problems, {instanceId: id, name: res.instance})) toast(`No problems in ${res.instance}`);
  } catch (e) { toast(e.message); }
  btn.disabled = false; btn.textContent = label;
}

/* ---------- crash helper ---------- */
let crashPoll = null;
function crashLine(c) {
  const fx = c.autofix || {};
  if (fx.status === "fixing") return {cls: "fixing", icon: `<span class="spin"></span>`, title: `Fixing ${c.instance}`,
    text: "Minecraft said some mods don't work together. ModHub is sorting it out by itself.", show: ""};
  if (c.kind === "precheck" && fx.status === "fixed") return {cls: "ok", icon: "✓", title: `Fixed ${c.instance} before you play`,
    text: `${c.instance}'s mods changed, so ModHub checked them. ${fx.fixed.length === 1 ? fx.fixed[0] : `It made ${fx.fixed.length} fixes so they work together.`}`, show: "See what changed"};
  if (c.kind === "precheck") return {cls: "", icon: "!", title: `${c.instance} has mods that won't work together`,
    text: fx.fixed && fx.fixed.length ? `ModHub fixed ${fx.fixed.length}, but ${fx.still.length} ${fx.still.length === 1 ? "problem needs" : "problems need"} you before you play.` : "ModHub couldn't fix this by itself. Have a look before you play.", show: "See what's left"};
  if (fx.status === "fixed") return {cls: "ok", icon: "✓", title: `Fixed ${c.instance}`,
    text: `${fx.fixed.length === 1 ? fx.fixed[0] : `ModHub made ${fx.fixed.length} fixes so your mods work together.`} Start Minecraft again.`, show: "See what changed"};
  if (fx.status === "partly") return {cls: "", icon: "!", title: `Fixed part of ${c.instance}`,
    text: `ModHub fixed ${fx.fixed.length}, but ${fx.still.length} ${fx.still.length === 1 ? "problem needs" : "problems need"} you.`, show: "See what's left"};
  return {cls: "", icon: "!", title: `${c.instance} crashed ${timeAgo(c.at)}`, text: `${c.title}.`, show: "See what happened"};
}
function renderCrashes() {
  const list = S.crashes || [];
  $("#crashBox").innerHTML = list.map(c => { const l = crashLine(c); return `
    <div class="crashn rise ${l.cls}" data-crash="${esc(c.install_id)}"><div class="boom">${l.icon}</div>
      <div class="grow"><b>${esc(l.title)}</b><p>${esc(l.text)}</p></div>
      ${l.show ? `<button class="btn ${l.cls === "ok" ? "" : "go"} sm" data-cshow>${l.show}</button>` : ""}
      ${l.cls === "fixing" ? "" : `<button class="btn quiet sm" data-cdis>Dismiss</button>`}</div>`; }).join("");
  clearTimeout(crashPoll);
  if (list.some(c => (c.autofix || {}).status === "fixing")) crashPoll = setTimeout(refreshCrashes, 2500);
  $$("#crashBox .crashn").forEach(el => {
    const id = el.dataset.crash;
    const sh = el.querySelector("[data-cshow]"), di = el.querySelector("[data-cdis]");
    if (sh) sh.onclick = () => openCrash(id);
    if (di) di.onclick = async () => { S.crashes = (await api("/api/crashes/dismiss", {id})).crashes; renderCrashes(); renderInstances(); };
  });
  const navI = $(".nav[data-tab=instances]");
  if (list.length && !navI.querySelector(".dot-new")) navI.insertAdjacentHTML("beforeend", `<span class="dot-new" title="An instance crashed"></span>`);
}
function openCrash(id) {
  const c = (S.crashes || []).find(x => x.install_id === id);
  if (!c) return;
  const fx = c.autofix || {};
  const culprits = fx.status ? [] : (c.culprits || []);
  const fixedRows = (fx.fixed || []).map(t => `<div class="prob fixed done"><div class="ic">✓</div><div class="grow"><b>${esc(t)}</b></div></div>`).join("");
  const stillRows = (fx.still || []).map(p => `<div class="prob open"><div class="ic">!</div><div class="grow"><b>${esc(p.message)}</b>
      ${p.file ? `<div class="actions"><button class="btn sm" data-coff="${esc(p.file)}">Turn off ${esc(p.mod || "this mod")}</button></div>` : ""}</div></div>`).join("");
  $("#crashBody").innerHTML = `
    <h2 id="crashTitle">${esc(fx.status === "fixed" ? `ModHub fixed ${c.instance}` : c.title)}</h2>
    <p class="lede">${esc(c.instance)}, Minecraft ${esc(c.version)} with ${LOADER_NAMES[c.loader] || esc(c.loader)}. ${esc(c.kind === "precheck"
      ? (fx.status === "fixed" ? "Its mods changed, so ModHub checked them before you play. Here's what it did." : "Its mods changed, so ModHub checked them. ModHub fixed what it could. The rest needs you.")
      : fx.status === "fixed" ? "Minecraft said some mods didn't work together. Here's what ModHub did. Start the game again." : fx.status === "partly" ? "ModHub fixed what it could. The rest needs you." : c.explain)}</p>
    ${fixedRows}${stillRows}
    ${culprits.map(m => `<div class="prob open"><div class="ic">!</div><div class="grow"><b>${esc(m.name)}</b><p>Named in the crash report.</p>
        <div class="actions"><button class="btn sm" data-coff="${esc(m.file)}">Turn off ${esc(m.name)}</button></div></div></div>`).join("")}
    ${c.error ? `<div class="errline">${esc(c.error)}</div>` : ""}
    <div class="foot" style="justify-content:space-between;flex-wrap:wrap">
      <span class="actions">${c.file ? `<button class="btn quiet" id="crashCopy">Copy for Claude</button><button class="btn quiet" id="crashOpen">Open crash report</button>` : ""}</span>
      <span class="actions">${c.fix_check && fx.status !== "fixed" ? `<button class="btn go" id="crashFix">${fx.status ? "Try again" : "Fix it"}</button>` : ""}<button class="btn ${c.fix_check && fx.status !== "fixed" ? "" : "go"}" data-close>Done</button></span>
    </div>`;
  openModal("#crashModal");
  $$("#crashBody [data-coff]").forEach(b => b.onclick = async () => {
    b.disabled = true;
    try {
      await api("/api/problems/turn_off", {id, file: b.dataset.coff});
      b.closest(".prob").className = "prob off"; b.closest(".prob").querySelector(".ic").textContent = "–";
      b.parentElement.innerHTML = `<span class="help" style="margin:0">Turned off in this instance. Start the game again.</span>`;
      toast("Turned off");
    } catch (e) { toast(e.message); b.disabled = false; }
  });
  if ($("#crashCopy")) $("#crashCopy").onclick = async () => {
    try { const r = await api("/api/crashes/excerpt", {id}); await navigator.clipboard.writeText(r.text); toast("Copied. Paste it into a chat with Claude"); }
    catch (e) { toast(e.message); }
  };
  if ($("#crashOpen")) $("#crashOpen").onclick = () => api("/api/open", {path: c.file}).catch(e => toast(e.message));
  const fix = $("#crashFix");
  if (fix) fix.onclick = async () => {
    fix.disabled = true; fix.innerHTML = `<span class="spin"></span> Fixing`;
    try {
      const {job} = await api("/api/crashes/fix", {id});
      await follow(job, () => {});
    } catch (e) { toast(e.message); }
    await refreshCrashes(true);
    openCrash(id);
  };
}
async function refreshCrashes(force = false) {
  try {
    const r = await api("/api/crashes/scan");
    if (force || JSON.stringify(r.crashes) !== JSON.stringify(S.crashes)) {
      const was = (S.crashes || []).filter(c => (c.autofix || {}).status === "fixing").map(c => c.install_id);
      S.crashes = r.crashes; renderCrashes(); renderInstances();
      r.crashes.filter(c => was.includes(c.install_id) && (c.autofix || {}).status === "fixed").forEach(c => { toast(`Fixed ${c.instance}. Start Minecraft again`); burst($(`#crashBox [data-crash="${CSS.escape(c.install_id)}"]`)); });
    }
  } catch (e) {}
}
setInterval(refreshCrashes, 60 * 1000);
window.addEventListener("focus", refreshCrashes);

/* ---------- performance boost ---------- */
$("#boostBtn").onclick = async () => {
  $("#boostBody").innerHTML = `<h2 id="boostTitle">Performance boost</h2><p class="now"><span class="spin"></span>&nbsp; Checking which ones work with ${LOADER_NAMES[loader]}</p>`;
  openModal("#boostModal");
  let mods;
  try { mods = (await api("/api/perf", {loader, version: getVersion()})).mods; }
  catch (e) { $("#boostBody").innerHTML = `<h2>Performance boost</h2><div class="banner err"><div class="grow"><b>Couldn't load the list</b><p>${esc(e.message)}</p></div></div><div class="foot"><button class="btn" data-close>Close</button></div>`; return; }
  $("#boostBody").innerHTML = `
    <h2 id="boostTitle">Performance boost</h2>
    <p class="lede">Popular, trusted mods that make Minecraft faster. They're picked to work together, for ${LOADER_NAMES[loader]}${getVersion() ? " and Minecraft " + esc(getVersion()) : ""}.</p>
    ${mods.map((m, i) => `<label class="pmod ${m.available ? "" : "na"}">
        <input type="checkbox" data-pm="${esc(m.id)}" ${m.in_library ? "checked disabled" : m.available ? "checked" : "disabled"}>
        ${ico(m)}<div class="grow"><b>${esc(m.name)}</b><p>${esc(m.why)}</p></div>
        ${m.in_library ? `<span class="tag">In library</span>` : !m.available ? `<span class="tag">${esc(m.reason)}</span>` : ""}</label>`).join("")}
    <div class="foot"><button class="btn quiet" data-close>Cancel</button><button class="btn go" id="boostAdd"></button></div>`;
  const upd = () => { const n = $$("#boostBody [data-pm]:checked:not(:disabled)").length; $("#boostAdd").textContent = n ? `Add ${n} ${n === 1 ? "mod" : "mods"}` : "Nothing to add"; $("#boostAdd").disabled = !n; };
  $$("#boostBody [data-pm]").forEach(c => c.onchange = upd); upd();
  $("#boostAdd").onclick = async () => {
    const ids = $$("#boostBody [data-pm]:checked:not(:disabled)").map(c => c.dataset.pm);
    const r = await api("/api/perf/add", {ids});
    S.favorites = r.favorites; closeModals(); renderInventory();
    toast(`Added ${r.added.length} performance ${r.added.length === 1 ? "mod" : "mods"}`);
  };
};

/* ---------- bring my settings along ---------- */
let carryLoaded = false;
async function loadCarry() {
  const sel = $("#carryFrom");
  try {
    const {sources} = await api("/api/settings_sources");
    const want = (S.last || {}).settings_from;
    const groups = [];
    sources.forEach(x => { let g = groups.find(g => g.name === x.launcher); if (!g) groups.push(g = {name: x.launcher, items: []}); g.items.push(x); });
    sel.innerHTML = groups.map(g => `<optgroup label="${esc(g.name)}">${g.items.map(x =>
      `<option value="${esc(x.path)}" data-name="${esc(x.name)}" ${x.path === want ? "selected" : ""}>${esc(x.name)} (${esc(x.launcher)})</option>`).join("")}</optgroup>`).join("");
    $("#carryBlock").classList.toggle("hidden", !sources.length);
    if (!carryLoaded) $("#carryOn").checked = !!sources.length && (want !== "" || !(S.installs || []).length);
    carryLoaded = true;
  } catch (e) { $("#carryBlock").classList.add("hidden"); }
}
$("#carryOn").onchange = () => { $("#carryFrom").disabled = !$("#carryOn").checked; };

/* ---------- dropdowns: ModHub's own list instead of the browser's ---------- */
const Pick = (() => {
  let pop = null, cur = null, active = -1, typed = "", typedT = 0;
  const close = (focus = true) => {
    if (!pop) return;
    const sel = cur; pop.remove(); pop = null; cur = null;
    sel.classList.remove("pick-open"); sel.setAttribute("aria-expanded", "false");
    if (focus) sel.focus({preventScroll: true});
  };
  const items = () => pop ? [...pop.querySelectorAll(".pk-opt:not(.hidden)")] : [];
  const mark = i => {
    const list = items(); if (!list.length) return;
    active = (i + list.length) % list.length;
    list.forEach((el, k) => el.classList.toggle("act", k === active));
    list[active].scrollIntoView({block: "nearest"});
  };
  const choose = el => {
    const sel = cur, v = el.dataset.v;
    close();
    if (sel.value !== v) { sel.value = v; sel.dispatchEvent(new Event("input", {bubbles: true})); sel.dispatchEvent(new Event("change", {bubbles: true})); }
  };
  function place(sel) {
    const r = sel.getBoundingClientRect(), h = Math.min(pop.scrollHeight, 340);
    const below = innerHeight - r.bottom - 12, up = below < Math.min(h, 220) && r.top > below;
    pop.style.minWidth = Math.max(r.width, 200) + "px";
    pop.style.left = Math.min(r.left, innerWidth - pop.offsetWidth - 10) + "px";
    pop.style.top = up ? "" : r.bottom + 6 + "px";
    pop.style.bottom = up ? innerHeight - r.top + 6 + "px" : "";
    pop.style.maxHeight = Math.max(160, (up ? r.top : below) - 16) + "px";
    pop.classList.toggle("up", up);
  }
  function open(sel) {
    if (sel.disabled || !sel.options.length) return;
    close(false);
    cur = sel;
    pop = document.createElement("div");
    pop.className = "pick-pop"; pop.setAttribute("role", "listbox");
    // Scrolling stays inside the list: at its ends, the page mustn't scroll (which would also close the list)
    pop.addEventListener("wheel", e => {
      const atTop = pop.scrollTop <= 0, atEnd = pop.scrollTop + pop.clientHeight >= pop.scrollHeight - 1;
      if ((e.deltaY < 0 && atTop) || (e.deltaY > 0 && atEnd)) e.preventDefault();
    }, {passive: false});
    const many = sel.options.length > 8;
    const row = o => `<div class="pk-opt ${o.selected ? "sel" : ""} ${o.disabled ? "off" : ""}" role="option" aria-selected="${o.selected}" data-v="${esc(o.value)}" data-t="${esc((o.dataset.name || o.text).toLowerCase())}">
      <span class="pk-t">${esc(o.dataset.name || o.text)}</span>${o.selected ? '<svg class="pk-ck" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M5 12.5l4.5 4.5L19 7"/></svg>' : ""}</div>`;
    let html = many ? `<div class="pk-search"><input placeholder="Search" aria-label="Search the list" spellcheck="false"></div>` : "";
    [...sel.children].forEach(ch => {
      if (ch.tagName === "OPTGROUP") html += `<div class="pk-grp" data-g>${esc(ch.label)}</div>` + [...ch.children].map(row).join("");
      else if (ch.tagName === "OPTION") html += row(ch);
    });
    pop.innerHTML = html;
    document.body.appendChild(pop);
    place(sel);
    sel.classList.add("pick-open"); sel.setAttribute("aria-expanded", "true");
    const list = items(); active = Math.max(0, list.findIndex(el => el.classList.contains("sel"))); mark(active);
    pop.addEventListener("mousedown", e => e.preventDefault());
    pop.addEventListener("click", e => { const el = e.target.closest(".pk-opt"); if (el && !el.classList.contains("off")) choose(el); });
    pop.addEventListener("mousemove", e => { const el = e.target.closest(".pk-opt"); if (el) { const k = items().indexOf(el); if (k !== active) mark(k); } });
    const q = pop.querySelector(".pk-search input");
    if (q) {
      setTimeout(() => q.focus(), 0);
      q.addEventListener("mousedown", e => e.stopPropagation(), true);
      q.oninput = () => {
        const t = q.value.trim().toLowerCase();
        pop.querySelectorAll(".pk-opt").forEach(el => el.classList.toggle("hidden", !!t && !el.dataset.t.includes(t)));
        pop.querySelectorAll(".pk-grp").forEach(g => { let n = g.nextElementSibling, any = false;
          while (n && !n.classList.contains("pk-grp")) { if (n.classList.contains("pk-opt") && !n.classList.contains("hidden")) any = true; n = n.nextElementSibling; }
          g.classList.toggle("hidden", !any); });
        mark(0);
      };
      q.onkeydown = keys;
    }
  }
  function keys(e) {
    if (!pop) return;
    if (e.key === "ArrowDown") { e.preventDefault(); mark(active + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); mark(active - 1); }
    else if (e.key === "Home") { e.preventDefault(); mark(0); }
    else if (e.key === "End") { e.preventDefault(); mark(-1); }
    else if (e.key === "Enter") { e.preventDefault(); const el = items()[active]; if (el) choose(el); }
    else if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key.length === 1 && !pop.querySelector(".pk-search") && !e.ctrlKey && !e.metaKey) {
      typed += e.key.toLowerCase(); clearTimeout(typedT); typedT = setTimeout(() => typed = "", 700);
      const k = items().findIndex(el => el.dataset.t.startsWith(typed)); if (k >= 0) mark(k);
    }
  }
  const ok = el => el && el.tagName === "SELECT" && !el.multiple && !(el.size > 1);
  document.addEventListener("mousedown", e => {
    const sel = e.target.closest && e.target.closest("select");
    if (ok(sel) && e.button === 0) { e.preventDefault(); sel.focus({preventScroll: true}); if (cur === sel) close(); else open(sel); return; }
    if (pop && !pop.contains(e.target)) close(false);
  }, true);
  document.addEventListener("keydown", e => {
    if (pop) { if (!e.target.closest || !e.target.closest(".pk-search")) keys(e); return; }
    const sel = e.target;
    if (ok(sel) && (e.key === " " || e.key === "Enter" || (e.altKey && e.key === "ArrowDown") || e.key === "F4")) { e.preventDefault(); open(sel); }
  }, true);
  addEventListener("resize", () => close(false));
  document.addEventListener("scroll", e => { if (pop && e.target !== pop && !pop.contains(e.target)) close(false); }, true);
  return {open, close};
})();

/* ---------- what changed ---------- */
// a small, safe Markdown reader for mod descriptions and changelogs (no raw HTML ever reaches the page)
const BADGE_RE = /shields\.io|badge|devins-badges|cf\.way2muchnoise|\.svg(?:[?#]|$)/i;
function mdRich(text, opt = {}) {
  const imgs = [];
  const keepImg = (url, alt) => {
    url = (url || "").trim().replace(/^<|>$/g, "");
    if (!opt.images || !/^https:\/\//i.test(url) || BADGE_RE.test(url)) return "";
    imgs.push({url, alt: alt || ""}); return `\u0000${imgs.length - 1}\u0000`;
  };
  let s = String(text || "").replace(/\r/g, "").replace(/<!--[\s\S]*?-->/g, "");
  s = s.replace(/!\[([^\]]*)\]\(\s*(<[^>]+>|[^)\s]+)(?:\s+"[^"]*")?\s*\)/g, (_, alt, url) => keepImg(url, alt));
  s = s.replace(/<img\b[^>]*?\bsrc\s*=\s*["']([^"']+)["'][^>]*>/gi, (_, url) => keepImg(url, ""));
  s = s.replace(/<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi, (_, href, inner) => `[${inner.replace(/<[^>]+>/g, "")}](${href})`);
  s = s.replace(/<br\s*\/?>/gi, "\n").replace(/<\/?(?:p|div|center|h[1-6]|li|ul|ol|details|summary|table|tr|blockquote)\b[^>]*>/gi, "\n").replace(/<\/?[a-z][^>]*>/gi, "");
  s = s.replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
  const inline = l => {
    l = l.replace(/\[([^\]]*)\]\(\s*([^)\s]+)(?:\s+&quot;[^)]*?&quot;)?\s*\)/g, (_, label, href) => {
      const url = href.replace(/&amp;/g, "&"), text = label.trim();
      if (!text) return "";
      if (/\u0000\d+\u0000/.test(text) && !text.replace(/\u0000\d+\u0000/g, "").trim()) return text;  // a picture that links somewhere: keep the picture
      return /^https?:\/\//i.test(url) ? `<a href="${esc(url)}" target="_blank" rel="noopener">${text}</a>` : text;
    });
    l = l.replace(/\*\*(?!\s)([^*]+?)\*\*/g, "<b>$1</b>").replace(/__(?!\s)([^_]+?)__/g, "<b>$1</b>");
    l = l.replace(/(^|[\s(\[>])\*(?![\s*])([^*]+?)\*(?=[\s).,!?:;\]<]|$)/g, "$1<i>$2</i>").replace(/(^|[\s(\[>])_(?![\s_])([^_]+?)_(?=[\s).,!?:;\]<]|$)/g, "$1<i>$2</i>");
    l = l.replace(/~~([^~]+)~~/g, "<s>$1</s>").replace(/`([^`]+)`/g, "<code>$1</code>");
    return l;
  };
  const lines = esc(s).split("\n");
  let html = "", list = null, code = null;
  const close = () => { if (list) { html += `</${list}>`; list = null; } };
  for (const raw of lines) {
    if (/^\s*```/.test(raw)) { if (code === null) { close(); code = []; } else { html += `<pre class="md-code">${code.join("\n")}</pre>`; code = null; } continue; }
    if (code !== null) { code.push(raw); continue; }
    let l = raw.trim();
    if (!l || /^(-{3,}|\*{3,}|_{3,})$/.test(l) || /^\|?[\s:|-]+\|?$/.test(l) && l.includes("-")) { close(); continue; }
    if (l.startsWith("|")) l = l.replace(/^\||\|$/g, "").split("|").map(c => c.trim()).filter(Boolean).join("&nbsp;&nbsp;·&nbsp;&nbsp;");
    l = inline(l);
    if (!l.replace(/\u0000\d+\u0000/g, "x").replace(/<[^>]+>/g, "").trim()) { close(); continue; }  // only empty badges were here
    const li = l.match(/^[-*+]\s+(.*)/), ol = l.match(/^\d+[.)]\s+(.*)/);
    if (li || ol) { const kind = li ? "ul" : "ol"; if (list !== kind) { close(); html += `<${kind}>`; list = kind; } html += `<li>${(li || ol)[1]}</li>`; continue; }
    close();
    const h = l.match(/^#{1,6}\s+(.*)/), q = l.match(/^&gt;\s?(.*)/);
    if (h) html += opt.headings ? `<h3>${h[1].replace(/\s+#+$/, "")}</h3>` : `<div><b>${h[1]}</b></div>`;
    else if (q) html += `<div class="md-q">${q[1]}</div>`;
    else html += /^\u0000\d+\u0000(\s*\u0000\d+\u0000)*$/.test(l) ? `<div class="md-pics">${l}</div>` : (opt.headings ? `<p>${l}</p>` : `<div>${l}</div>`);
  }
  close();
  if (code) html += `<pre class="md-code">${code.join("\n")}</pre>`;
  return html.replace(/\u0000(\d+)\u0000/g, (_, n) => { const im = imgs[+n]; return im ? `<img class="md-img" src="${esc(im.url)}" alt="${esc(im.alt)}" loading="lazy" referrerpolicy="no-referrer">` : ""; });
}
function mdLite(text) { return mdRich(text) || "<div>No notes for this update.</div>"; }
function showChanges(updates, title) {
  if (!updates || !updates.length) return false;
  const seen = new Map();
  updates.forEach(u => { if (!seen.has(u.key)) seen.set(u.key, u); });
  const list = [...seen.values()];
  $("#chgBody").innerHTML = `
    <h2 id="chgTitle">${esc(title || "What changed")}</h2>
    <p class="lede">${list.length} ${list.length === 1 ? "item was" : "items were"} updated. Here's what their authors say is new.</p>
    <div style="margin-top:8px">${list.map((u, i) => `
      <div class="chg"><div class="chg-h">${ico(u)}<div class="grow"><b>${safeUrl(u.url) ? `<a href="${esc(u.url)}" target="_blank" rel="noopener" style="color:inherit">${esc(u.name)}</a>` : esc(u.name)}</b>
        <div class="vv">${u.from ? esc(u.from) + " to " : ""}<span>${esc(u.to)}</span></div></div></div>
        <div class="cl" id="cl${i}">${mdLite(u.changelog)}</div>
        <button class="linkbtn cl-more hidden" data-more="${i}">Show more</button></div>`).join("")}</div>
    <div class="foot"><button class="btn go" data-close>Done</button></div>`;
  openModal("#chgModal");
  requestAnimationFrame(() => list.forEach((u, i) => {
    const el = $("#cl" + i);
    if (el.scrollHeight > el.clientHeight + 4) $(`[data-more="${i}"]`).classList.remove("hidden"); else el.classList.add("open");
  }));
  $$("#chgBody [data-more]").forEach(b => b.onclick = () => { $("#cl" + b.dataset.more).classList.toggle("open"); b.textContent = b.textContent === "Show more" ? "Show less" : "Show more"; });
  return true;
}

/* ---------- how to use ---------- */
$("#helpBtn").onclick = () => openModal("#helpModal");
$$("[data-help-go]").forEach(b => b.onclick = () => { closeModals(); go(b.dataset.helpGo); });

/* ---------- ModHub's own changelog ---------- */
function showWhatsNew(entries, title, lede, fresh = [], action = null) {
  if (!entries || !entries.length) return false;
  $("#wnBody").innerHTML = `
    <h2 id="wnTitle">${esc(title)}</h2>
    ${lede ? `<p class="lede">${esc(lede)}</p>` : ""}
    <div class="wn">${entries.map(e => `<div class="wn-v ${fresh.includes(e.version) ? "fresh" : ""}">
      <h4>ModHub ${esc(e.version)}${e.version === S.version ? `<span class="now-tag">You have this</span>` : ""}</h4>
      <ul>${e.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></div>`).join("")}</div>
    <div class="foot">${action ? `<button class="btn" data-close>Not now</button><button class="btn go" id="wnGo">${esc(action.label)}</button>` : `<button class="btn go" data-close>Got it</button>`}</div>`;
  openModal("#wnModal");
  stagger($("#wnBody"), ".wn-v");
  if (action) $("#wnGo").onclick = () => { closeModals(); action.run(); };
  return true;
}
const RECENT = 4;
function showHistory(all = false) {
  const log = S.changelog || [];
  const list = all ? log : log.slice(0, RECENT);
  showWhatsNew(list, "What's new in ModHub", `You're on ModHub ${S.version}. Here's what ${all ? "every update" : `the last ${list.length} updates`} brought.`, log.length ? [log[0].version] : []);
  if (log.length > RECENT) {
    $("#wnBody .wn").insertAdjacentHTML("beforebegin", `<div class="wn-pick"><button class="${all ? "" : "on"}" data-wnall="0">Recent updates</button><button class="${all ? "on" : ""}" data-wnall="1">All updates</button></div>`);
    $$("[data-wnall]").forEach(b => b.onclick = () => showHistory(b.dataset.wnall === "1"));
  }
  markNotesSeen();
}
const SEEN_KEY = "modhub.notesSeen";
function markNotesSeen() { try { localStorage.setItem(SEEN_KEY, S.version); } catch (e) {} $("#wnDot").classList.add("hidden"); }
function renderNotesDot() {
  let seen = null; try { seen = localStorage.getItem(SEEN_KEY); } catch (e) { return; }
  $("#wnDot").classList.toggle("hidden", seen === S.version || !(S.changelog || []).length);
}
$("#wnFab").onclick = () => showHistory();
function showJustUpdated(ju) {
  const vt = v => (v.match(/\d+/g) || [0]).map(Number);
  const newer = (a, b) => { const x = vt(a), y = vt(b); for (let i = 0; i < Math.max(x.length, y.length); i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); } return false; };
  const list = (S.changelog || []).filter(e => newer(e.version, ju.from) && !newer(e.version, ju.to));
  markNotesSeen();
  showWhatsNew(list, `ModHub updated to ${ju.to}`, `Here's what's new since ${ju.from}.`, list.map(e => e.version));  // small fixes update silently
}
$("#updNotes").onclick = () => showHistory();
$("#aboutNotes").onclick = () => showHistory();
$("#updPeek").onclick = () => {
  const u = S.update; if (!u) return;
  showWhatsNew(u.changes, `What's coming in ModHub ${u.version}`, `You're on ${S.version}. Updating keeps your library and settings.`, (u.changes || []).map(e => e.version),
    {label: `Update to ${u.version}`, run: () => applyUpdate(u.path, u.version)});
};

/* ---------- library backups ---------- */
$("#bkSave").onclick = async () => {
  const b = $("#bkSave"); b.disabled = true;
  try {
    const r = await api("/api/backup/save");
    $("#bkOut").innerHTML = `<div class="banner" style="margin-top:12px"><div class="grow"><b>Saved ${esc(r.file)}</b><p>In your ${esc(r.where)} folder: ${r.loadouts} ${r.loadouts === 1 ? "loadout" : "loadouts"}, ${r.items} items and ${r.files} of your own files. Copy it to your other PC, then Restore it there.</p></div><button class="btn sm" id="bkShow">Show in folder</button></div>`;
    $("#bkShow").onclick = () => api("/api/open", {path: r.path}).catch(e => toast(e.message));
    toast("Backup saved");
  } catch (e) { toast(e.message); }
  b.disabled = false;
};
function showRestored(r) {
  const parts = [];
  if (r.loadouts_added.length) parts.push(`added ${r.loadouts_added.map(esc).join(", ")}`);
  if (r.loadouts_merged.length) parts.push(`added new items to ${r.loadouts_merged.map(esc).join(", ")}`);
  const text = parts.length
    ? `ModHub ${parts.join(", and ")}. ${r.items} ${r.items === 1 ? "item" : "items"} and ${r.files} of your own files came back. Nothing was removed.`
    : "Everything in this backup was already here, so nothing changed.";
  $("#bkOut").innerHTML = `<div class="banner" style="margin-top:12px"><div class="grow"><b>Restored your library${r.from ? " from " + esc(r.from) : ""}</b><p>${text}</p></div></div>`;
  toast("Library restored");
}
$("#bkFile").onchange = async e => {
  const file = e.target.files[0]; e.target.value = "";
  if (!file) return;
  try {
    const r = await fetch("/api/backup/restore", {method: "POST", headers: {"X-Token": T, "X-Filename": encodeURIComponent(file.name)}, body: file});
    const j = await r.json(); if (!r.ok) throw new Error(j.error || r.statusText);
    const {restored, ...st} = j; S = st; renderAll(); showRestored(restored);
  } catch (err) { $("#bkOut").innerHTML = `<div class="banner err" style="margin-top:12px"><div class="grow"><b>Couldn't restore</b><p>${esc(err.message)}</p></div></div>`; }
};

/* ---------- new Minecraft versions ---------- */
let newVerPoll;
function renderNewVersion() {
  const v = S.new_version, box = $("#newVer");
  const navI = $(".nav[data-tab=install]");
  let dot = navI.querySelector(".dot-new");
  if (v && !dot) navI.insertAdjacentHTML("beforeend", `<span class="dot-new" title="Minecraft ${esc(v)} is out"></span>`);
  if (!v && dot) dot.remove();
  box.classList.toggle("hidden", !v);
  if (!v) return;
  $("#newVerNum").textContent = v;
  $("#newVerTitle").textContent = `Minecraft ${v} is out`;
  const c = S.newest_check;
  const n = S.favorites.length;
  $("#newVerText").textContent = c
    ? (c.ready === c.total ? `All ${c.total} of your items are ready for it.`
       : `${c.ready} of ${c.total} of your items are ready for it.` + (c.not_ready.length ? ` Not out yet: ${c.not_ready.slice(0, 4).join(", ")}${c.not_ready.length > 4 ? " and more" : ""}.` : ""))
    : (S.checking || n ? "Checking which of your mods are ready for it..." : "Add some mods to your library, then install them for it.");
  $("#newVerGo").textContent = `Install for ${v}`;
  clearTimeout(newVerPoll);
  if (!c && n) newVerPoll = setTimeout(refreshVersions, 4000);  // the check runs in the background
}
async function refreshVersions(force = false) {
  try {
    const r = await api("/api/versions", {refresh: force});
    const changed = JSON.stringify((S.versions || []).map(x => x.v)) !== JSON.stringify(r.versions.map(x => x.v));
    Object.assign(S, r);
    if (changed) renderVersions(getVersion());
    renderNewVersion();
  } catch (e) {}
}
$("#newVerGo").onclick = () => {
  const v = S.new_version;
  go("install");
  renderVersions(v);
  updateSteps();
  $("#installBtn").focus();
  toast(`Set to Minecraft ${v}. Pick where to install, then Install`);
};
$("#newVerLater").onclick = async () => { Object.assign(S, await api("/api/versions/seen")); renderNewVersion(); renderVersions(getVersion()); };
setInterval(() => refreshVersions(true), 15 * 60 * 1000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshVersions(true); });
// updates: pick up anything the background check found, and check again when you come back after a while
async function pollUpdate() {
  try {
    const r = await api("/api/update/status");
    const was = S.update && S.update.version;
    S.update = r.update; if (r.update_last_check) S.update_last_check = r.update_last_check;
    renderUpdateBits();
    if (r.update && r.update.version !== was) toast(`ModHub ${r.update.version} is ready. It installs next time you open ModHub, or update now in Settings.`);
  } catch (e) {}
}
setInterval(pollUpdate, 5 * 60 * 1000);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  api("/api/update/nudge").then(r => { if (r.nudged) setTimeout(pollUpdate, 20000); else pollUpdate(); }).catch(() => {});
});
window.addEventListener("focus", () => refreshVersions(true));

/* "/" jumps to search */
document.addEventListener("keydown", e => {
  if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
    e.preventDefault(); go("library"); $("#q").focus();
  }
});

/* ---------- app shortcut ---------- */
function shortcutWhere() {
  return {Windows: "your desktop and Start menu", Darwin: "your Applications folder, so it shows up in Launchpad and Spotlight"}[S.platform] || "your app menu and desktop";
}
function renderAppBits() {
  renderLinks();
  $("#shortcutText").textContent = `Add ModHub to ${shortcutWhere()}, so it opens in its own window without running the script.`;
  $("#shortcutHelp").textContent = `Adds ModHub to ${shortcutWhere()}. If you move ${S.frozen ? (/Mac/.test(navigator.userAgent) ? "ModHub" : "ModHub.exe") : "modhub.py"}, add the shortcut again.`;
  $("#shortcutBanner").classList.toggle("hidden", !!S.shortcut_done || !S.favorites.length);
  renderWindowBits();
  $("#quitHelp").textContent = S.in_window ? "Closing the ModHub window also stops it." : "ModHub keeps running in the background until you stop it.";
}
async function addShortcut(b) {
  if (b) b.disabled = true;
  try {
    const r = await api("/api/shortcut");
    S.shortcut_done = true; renderAppBits();
    toast("Added ModHub to " + r.made.join(" and "));
  } catch (err) { toast(err.message); }
  if (b) b.disabled = false;
}
document.addEventListener("click", e => { const b = e.target.closest("[data-shortcut]"); if (b) addShortcut(b); });
$("#shortcutLater").onclick = async () => { S.shortcut_done = true; renderAppBits(); api("/api/dismiss_shortcut").catch(() => {}); };

/* ---------- settings ---------- */
function renderSettings() {
  $("#dataDir").textContent = S.data_dir;
  $("#aboutVer").textContent = S.version;
  $$("[data-path]").forEach(i => { i.value = S.paths[i.dataset.path] || ""; i.placeholder = S.default_paths[i.dataset.path] || ""; });
}
$("#saveSettings").onclick = async () => {
  const btn = $("#saveSettings");
  const body = {paths: {}};
  $$("[data-path]").forEach(i => body.paths[i.dataset.path] = i.value);
  btn.disabled = true; btn.textContent = "Saving...";
  try {
    S = await api("/api/settings", body);
    renderAll(); toast("Folders saved");
  } catch (e) {
    toast(e.message);
  }
  btn.disabled = false; btn.textContent = "Save folders";
};

$("#quitBtn").onclick = async () => {
  if (!(await askConfirm("You can open it again any time.", {title: "Stop ModHub?", ok: "Stop"}))) return;
  await api("/api/quit").catch(() => {});
  setTimeout(() => window.close(), 150);
  document.body.innerHTML = `<main style="padding:60px"><h1>ModHub has stopped</h1><p class="lede">You can close this tab.</p></main>`;
};


/* ---------- premium pass 2 ---------- */
// live install view
let liveBase = "", liveN = 0, ringShown = 0, ringAnim = 0;
const RING_C = 175.93;
function liveReset(title) {
  liveBase = title; liveN = 0; ringShown = 0;
  $("#liveTitle").textContent = title; $("#liveList").innerHTML = "";
  $("#ring").classList.remove("done"); $("#ringArc").style.strokeDashoffset = RING_C; $("#ringPct").textContent = "0%";
}
function liveProgress(p) {
  p = Math.max(0, Math.min(1, p || 0));
  $("#ringArc").style.strokeDashoffset = RING_C * (1 - p);
  const from = ringShown, to = Math.round(p * 100), t0 = performance.now();
  cancelAnimationFrame(ringAnim);
  if (REDUCED) { ringShown = to; $("#ringPct").textContent = to + "%"; return; }
  (function tick(t) {
    const k = Math.min(1, (t - t0) / 450), v = Math.round(from + (to - from) * (1 - Math.pow(1 - k, 3)));
    ringShown = v; $("#ringPct").textContent = v + "%";
    if (k < 1) ringAnim = requestAnimationFrame(tick);
  })(t0);
}
function liveLines(lines) {
  const list = $("#liveList");
  lines.forEach(l => {
    if (!l.startsWith("  + ")) return;
    const sp = document.createElement("span"); sp.textContent = l.slice(4).trim();
    list.append(sp); liveN++;
  });
  while (list.children.length > 18) list.firstElementChild.remove();
  if (liveN) $("#liveTitle").textContent = `${liveBase} (${liveN} added so far)`;
}
async function liveDone() {
  liveProgress(1); $("#ring").classList.add("done");
  $("#liveTitle").textContent = liveN ? `Done, ${liveN} added` : "Done";
  if (!REDUCED) await new Promise(r => setTimeout(r, 600));
}

// a soft ripple where you click a button
document.addEventListener("pointerdown", e => {
  const b = e.target.closest(".btn");
  if (!b || b.disabled || LESS) return;
  const z = uiZoom(), r = b.getBoundingClientRect(), size = Math.max(r.width, r.height) * 2.2 / z;
  const rp = document.createElement("span");
  rp.className = "ripple";
  Object.assign(rp.style, {width: size + "px", height: size + "px", left: ((e.clientX - r.left) / z - size / 2) + "px", top: ((e.clientY - r.top) / z - size / 2) + "px"});
  b.appendChild(rp); setTimeout(() => rp.remove(), 650);
});

// the page title turns into a frosted bar when you scroll
function checkTopbar() {
  const sec = $$("main > section").find(x => !x.classList.contains("hidden"));
  const h1 = sec && sec.querySelector("h1");
  const show = !!h1 && h1.getBoundingClientRect().bottom < 8;
  if (show) $("#topTitle").textContent = h1.textContent;
  $("#topbar").classList.toggle("show", show);
}
window.addEventListener("scroll", checkTopbar, {passive: true});
$("#topUp").onclick = () => window.scrollTo({top: 0, behavior: REDUCED ? "auto" : "smooth"});

// hover labels on library slots
const tip = document.createElement("div"); tip.id = "tip"; document.body.appendChild(tip);
let tipTimer, tipFor = null;
function hideTip() { clearTimeout(tipTimer); clearTimeout(tipLeave); tip.classList.remove("on", "menu"); tipFor = null; }
let tipLeave;
// mods in the Library get a small menu you can move the mouse onto; everything else gets a plain tooltip
function tipMenu(el) {
  const cell = el.closest("#inv .cell"); if (!cell || !cell.dataset.mp) return "";
  const m = (S.favorites || []).find(f => f.source === "modrinth" && String(f.id) === cell.dataset.mp);
  const url = m && safeUrl(m.url) ? m.url : "";
  if (!url) return "";
  return `<div class="tip-acts"><a href="${esc(url)}" target="_blank" rel="noopener" data-ta="web">Open on Modrinth <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17L17 7M8 7h9v9"/></svg></a><button data-ta="copy" data-url="${esc(url)}">Copy link</button></div>`;
}
function tipHead(el) {
  const cell = el.closest("#inv .cell"); if (!cell) return `<b>${esc(el.dataset.tip)}</b>`;
  const img = cell.querySelector(".slot img"), own = cell.classList.contains("own");
  return `<div class="tip-h">${img ? `<img src="${esc(img.getAttribute("src"))}" alt="" referrerpolicy="no-referrer">` : `<span class="tip-l">${esc((el.dataset.tip || "?")[0])}</span>`}<div><b>${esc(el.dataset.tip)}</b><small>${own ? "Your own file" : "From Modrinth"}</small></div></div>`;
}
tip.addEventListener("click", e => {
  const a = e.target.closest("[data-ta]"); if (!a || !tipFor) return;
  if (a.dataset.ta === "web") { hideTip(); return; }
  e.preventDefault();
  if (a.dataset.ta === "copy") { copyText(a.dataset.url, "Link copied"); a.textContent = "Copied"; setTimeout(hideTip, 700); }
});
tip.addEventListener("pointerenter", () => clearTimeout(tipLeave));
tip.addEventListener("pointerleave", e => { if (!(e.relatedTarget && tipFor && tipFor.contains(e.relatedTarget))) tipLeave = setTimeout(hideTip, 180); });
document.addEventListener("pointerover", e => {
  if (tip.contains(e.target)) return;
  const el = e.target.closest("[data-tip]");
  if (el === tipFor) { clearTimeout(tipLeave); return; }
  if (tip.classList.contains("menu") && tipFor) {  // give the mouse a moment to reach the menu
    clearTimeout(tipLeave);
    if (!el) { tipLeave = setTimeout(hideTip, 220); return; }
  }
  hideTip();
  if (!el) return;
  tipFor = el;
  tipTimer = setTimeout(() => {
    const d = el.dataset.tipD, h = el.dataset.tipH, menu = tipMenu(el);
    const inLib = !!el.closest("#inv .cell");
    tip.innerHTML = (inLib ? tipHead(el) : `<b>${esc(el.dataset.tip)}</b>`) + (d ? `<span class="tip-d">${esc(d.length > 140 ? d.slice(0, 137) + "..." : d)}</span>` : "") + (menu || (h ? `<em>${esc(h)}</em>` : ""));
    tip.classList.toggle("menu", !!menu); tip.classList.toggle("lib", inLib);
    const r = el.getBoundingClientRect(), tr = tip.getBoundingClientRect(), gap = menu ? 4 : 10;
    let x = r.left + r.width / 2 - tr.width / 2, y = r.top - tr.height - gap;
    tip.classList.toggle("below", y < 8);
    if (y < 8) y = r.bottom + gap;
    x = Math.max(8, Math.min(innerWidth - tr.width - 8, x));
    const z = uiZoom();
    Object.assign(tip.style, {left: x / z + "px", top: y / z + "px"});
    tip.classList.add("on");
  }, 280);
});
["scroll", "keydown"].forEach(ev => document.addEventListener(ev, hideTip, {passive: true, capture: true}));
document.addEventListener("pointerdown", e => { if (!tip.contains(e.target)) hideTip(); }, {passive: true, capture: true});

// small blocky pictures for empty pages
function emptyArt(kind) {
  const ART = {
    chest: ["................", ".KKKKKKKKKKKKKK.", ".KbbbbbbbbbbbbK.", ".KbBBBBBBBBBBbK.", ".KbBBBBBBBBBBbK.", ".KKKKKKKKKKKKKK.", ".KbbbbbGGbbbbbK.",
            ".KBBBBBGGBBBBBK.", ".KbBBBBBBBBBBbK.", ".KbBBBBBBBBBBbK.", ".KbBBBBBBBBBBbK.", ".KbbbbbbbbbbbbK.", ".KKKKKKKKKKKKKK.", "................"],
    anvil: ["................", "................", ".KKKKKKKKKKKKK..", "KAAAAAAAAAAAAAK.", "KAaaaaaaaaaaaAK.", ".KKKKAAAAAKKKK..", "....KAaaaAK.....",
            "....KAaaaAK.....", "...KKAAAAAKK....", "..KAAAAAAAAAK...", "..KAaaaaaaaaAK..", "..KKKKKKKKKKKK..", "................", "................"],
  };
  const C = {K: "#121216", b: "#3b3b44", B: "#2b2b32", G: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#d7263d", A: "#4a4a53", a: "#34343b"};
  let rects = "";
  ART[kind].forEach((row, y) => [...row].forEach((ch, x) => { if (C[ch]) rects += `<rect x="${x}" y="${y}" width="1.02" height="1.02" fill="${C[ch]}"/>`; }));
  const sparks = kind === "anvil" ? `<g class="bob"><rect x="12" y="0" width="1" height="1" style="fill:var(--accent-2)"/><rect x="14" y="1" width="1" height="1" fill="#f0a43a"/><rect x="11" y="1" width="1" height="1" fill="#f0a43a" opacity=".6"/></g>` : "";
  return `<svg class="art" viewBox="0 0 16 14" shape-rendering="crispEdges" aria-hidden="true">${rects}${sparks}</svg>`;
}

// command palette (Ctrl+K)
const ICON = {
  bolt: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/></svg>`,
  plus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M12 5v14M5 12h14"/></svg>`,
  search: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>`,
  save: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3v12m0 0l-4-4m4 4l4-4M5 21h14"/></svg>`,
  swap: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/></svg>`,
  file: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M14 3H6v18h12V7l-4-4z"/><path d="M14 3v4h4"/></svg>`,
};
const navIcon = t => ($(`.nav[data-tab="${t}"] svg`) || {}).outerHTML || "";
const after = fn => setTimeout(fn, 260);
function palItems(q) {
  const out = [];
  const add = (g, t, run, o = {}) => out.push({g, t, run, s: o.s || "", ico: o.ico || "", rank: o.rank || 0});
  [["library", "Library"], ["discover", "Discover"], ["install", "Install"], ["instances", "Instances"], ["ports", "Ports"], ["settings", "Settings"]]
    .forEach(([id, n]) => add("Pages", n, () => go(id), {ico: navIcon(id), s: "Page"}));
  const live = (S.installs || []).filter(r => !r.export);
  add("Actions", "Install my mods", () => go("install"), {ico: navIcon("install")});
  if (live.length) add("Actions", "Update all my instances", () => { go("instances"); after(() => $("#updAll").click()); }, {ico: ICON.bolt, s: `${live.length} ${live.length === 1 ? "instance" : "instances"}`});
  add("Actions", "Import mods from a launcher", () => openImport(), {ico: ICON.plus});
  add("Actions", "Add files from CurseForge", () => openFiles(), {ico: ICON.file});
  add("Actions", "New loadout", () => openLoadout(), {ico: ICON.plus});
  add("Actions", "Save a library backup", () => { go("settings"); after(() => $("#bkSave").click()); }, {ico: ICON.save});
  const dark = document.documentElement.dataset.mode !== "light";
  add("Actions", dark ? "Switch to light mode" : "Switch to dark mode", () => setTheme({mode: dark ? "light" : "dark"}), {ico: ICON.swap});
  if (q) ACCENTS.filter(a => a[0] !== (S.theme || {}).accent).forEach(([id, n, c]) =>
    add("Colours", `${n} colour theme`, () => setTheme({accent: id}), {ico: `<i style="width:14px;height:14px;border-radius:4px;background:${c}"></i>`}));
  add("Actions", "Add ModHub to the desktop and Start menu", () => addShortcut(), {ico: ICON.plus});
  add("Actions", "How to use ModHub", () => openModal("#helpModal"), {ico: ICON.file});
  add("Actions", "What's new in ModHub", () => showHistory(), {ico: ICON.file, s: `Version ${S.version}`});
  add("Actions", "Check for ModHub updates", () => { go("settings"); after(() => $("#updCheck").click()); }, {ico: ICON.search});
  (S.loadouts || []).filter(l => l.id !== S.active_loadout).forEach(l =>
    add("Loadouts", `Switch to ${l.name}`, () => switchLoadout(l.id), {ico: ICON.swap, s: `${l.count || 0} items`}));
  live.forEach(r => add("Instances", `Update ${r.name}`, () => { go("instances"); after(() => { const b = $(`[data-iup="${CSS.escape(r.id)}"]`); if (b) { b.scrollIntoView({block: "center"}); b.click(); } }); },
    {ico: navIcon("instances"), s: `Minecraft ${r.version}`}));
  if (q) {
    S.favorites.forEach(m => add("Your library", m.name, () => {
      if (m.source === "local") { openItem(m.id); return; }
      openModPage(m);
    }, {ico: ico(m, "x").replace(/^<div class="x">|<\/div>$/g, ""), s: KIND_LABEL[m.kind || "mod"]}));
  }
  return out;
}
function palScore(text, q) {
  const t = text.toLowerCase();
  const i = t.indexOf(q);
  if (i >= 0) return 200 - i - (i > 0 && t[i - 1] !== " " ? 40 : 0);
  let j = 0;
  for (const ch of t) if (ch === q[j]) j++;
  return j === q.length ? 20 : -1;
}
function palMark(text, q) {
  const i = q ? text.toLowerCase().indexOf(q) : -1;
  return i < 0 ? esc(text) : esc(text.slice(0, i)) + `<mark>${esc(text.slice(i, i + q.length))}</mark>` + esc(text.slice(i + q.length));
}
let palSel = 0, palShown = [];
function palRender() {
  const q = $("#palQ").value.trim().toLowerCase();
  let items = palItems(q);
  if (q) {
    items = items.map(x => ({...x, rank: palScore(x.t, q)})).filter(x => x.rank >= 0);
    const order = ["Pages", "Actions", "Loadouts", "Instances", "Colours", "Your library"];
    items.sort((a, b) => b.rank - a.rank || order.indexOf(a.g) - order.indexOf(b.g));
    items = items.slice(0, 12);
    items.push({g: "Modrinth", t: `Search Modrinth for "${$("#palQ").value.trim()}"`, ico: ICON.search, s: "Library", run: () => { go("library"); $("#q").value = $("#palQ").value.trim(); search(); }});
  }
  palShown = items; palSel = Math.min(palSel, items.length - 1);
  if (!items.length) { $("#palList").innerHTML = `<div class="pal-none">Nothing matches.</div>`; return; }
  let h = "", g = null;
  items.forEach((x, i) => {
    if (!q && x.g !== g) { g = x.g; h += `<div class="pal-g">${esc(g)}</div>`; }
    h += `<div class="pi ${i === palSel ? "sel" : ""}" data-pi="${i}" role="option"><span class="pico">${x.ico}</span><span class="pt">${palMark(x.t, q)}</span><span class="ps">${esc(x.s)}</span></div>`;
  });
  $("#palList").innerHTML = h;
  const sel = $(".pi.sel"); if (sel) sel.scrollIntoView({block: "nearest"});
}
function palRun(i) {
  const x = palShown[i]; if (!x) return;
  closePal(); x.run();
}
function openPal() {
  if ($("#pal")) return;
  hideTip();
  const d = document.createElement("div");
  d.className = "pal-scrim"; d.id = "pal";
  d.innerHTML = `<div class="pal" role="dialog" aria-label="Jump to anything">
    <div class="pal-q">${ICON.search}<input id="palQ" placeholder="Type a page, a mod, a loadout or an action" autocomplete="off" spellcheck="false"></div>
    <div class="pal-list" id="palList" role="listbox"></div>
    <div class="pal-foot"><span><kbd>&uarr;</kbd><kbd>&darr;</kbd>to move</span><span><kbd>Enter</kbd>to open</span><span><kbd>Esc</kbd>to close</span></div></div>`;
  document.body.appendChild(d);
  palSel = 0; palRender();
  const inp = $("#palQ"); inp.focus();
  inp.oninput = () => { palSel = 0; palRender(); };
  inp.onkeydown = e => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); palSel = (palSel + (e.key === "ArrowDown" ? 1 : -1) + palShown.length) % Math.max(palShown.length, 1); palRender(); }
    else if (e.key === "Enter") { e.preventDefault(); palRun(palSel); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closePal(); }
  };
  d.onclick = e => { const it = e.target.closest("[data-pi]"); if (it) palRun(+it.dataset.pi); else if (!e.target.closest(".pal")) closePal(); };
  d.onpointermove = e => { const it = e.target.closest("[data-pi]"); if (it && +it.dataset.pi !== palSel) { palSel = +it.dataset.pi; $$(".pi").forEach(x => x.classList.toggle("sel", +x.dataset.pi === palSel)); } };
}
function closePal() { const d = $("#pal"); if (d) d.remove(); }
$("#palBtn").onclick = openPal;
document.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K")) { e.preventDefault(); $("#pal") ? closePal() : openPal(); }
});

// start-up splash
const splashT0 = performance.now();
function hideSplash() {
  const sp = $("#splash"); if (!sp) return;
  if (REDUCED) { sp.remove(); return; }
  setTimeout(() => { sp.classList.add("out"); setTimeout(() => sp.remove(), 260); }, Math.max(0, 260 - (performance.now() - splashT0)));
}
setTimeout(hideSplash, 4000);

/* ---------- discover ---------- */
let discKind = "mod", discSeq = 0, discData = null, discStale = true;
const LOADER_LABEL = {fabric: "Fabric", quilt: "Quilt", forge: "Forge", neoforge: "NeoForge"};
function discOptions() {
  const list = (S.versions || []).filter(v => v.type === "release").slice(0, 40).map(v => v.v);
  const want = $("#discVer").value || getVersion() || list[0] || "";
  if (want && !list.includes(want)) list.unshift(want);
  $("#discVer").innerHTML = list.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join("");
  if (want) $("#discVer").value = want;
  if (!$("#discLoader").dataset.set) $("#discLoader").value = loader || "fabric";
}
async function loadDiscover() {
  discOptions(); discStale = false;
  $("#discLoaderWrap").classList.toggle("hidden", discKind !== "mod");
  const seq = ++discSeq, out = $("#discOut");
  out.innerHTML = `<div class="disc-sec"><div class="dgrid">${Array.from({length: 8}, () => `<div class="dskel"></div>`).join("")}</div></div>`;
  try {
    const d = await api("/api/discover", {kind: discKind, version: $("#discVer").value, loader: $("#discLoader").value});
    if (seq !== discSeq) return;
    discData = d; renderDiscover();
  } catch (e) {
    if (seq !== discSeq) return;
    out.innerHTML = `<div class="banner err"><div class="grow"><b>Couldn't load Discover</b><p>${esc(e.message)}</p></div><button class="btn sm" id="discRetry">Try again</button></div>`;
    $("#discRetry").onclick = loadDiscover;
  }
}
function dcard(m, i, pick, shots) {
  const art = `<span class="mid">${ico(m)}</span>`;
  return `<div class="dcard ${shots ? "has-shot" : ""} ${pick ? "pick" : ""}" data-dk="${i}" role="button" tabindex="0" aria-label="${esc(m.name)}">
    ${shots ? "" : "<!--"}<div class="shot ${safeUrl(m.shot) ? "" : "empty"}">${safeUrl(m.shot) ? `<img src="${esc(m.shot)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.parentElement.classList.add('empty');this.remove()">` : ""}${art}</div>${shots ? "" : "-->"}
    <div class="top">${ico(m)}<div style="min-width:0"><div class="nm">${esc(m.name)}</div><div class="by">${m.author ? "by " + esc(m.author) : "Modrinth"}</div></div></div>
    ${pick && m.why ? `<div class="why"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg><span>${esc(m.why)}</span></div>` : `<div class="ds">${esc(m.desc)}</div>`}
    <div class="ft"><span>${fmt(m.downloads)} downloads</span>${isFav(m) ? `<span class="added"><svg width="13" height="13" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M2 7.5l3 3 7-7"/></svg>In library</span>` : `<button class="btn sm go" data-dadd>Add</button>`}</div>
  </div>`;
}
function renderDiscover() {
  const d = discData; if (!d) return;
  const v = esc($("#discVer").value), K = {mod: "mods", resourcepack: "resource packs", shader: "shaders"}[discKind];
  const all = [];
  const sec = (title, small, list, pick) => {
    if (!list || !list.length) return "";
    const shots = list.filter(m => safeUrl(m.shot)).length >= list.length / 2;
    return `<div class="disc-sec"><h3>${title}<small>${small}</small></h3><div class="dgrid">${list.map(m => { all.push(m); return dcard(m, all.length - 1, pick, shots); }).join("")}</div></div>`;
  };
  const ids = new Set((d.popular || []).map(m => m.id));
  let h = sec("Goes with your library", "Picked for what you already have", d.picks, true)
        + sec(`Popular for ${v}`, `The most followed ${K} that are out for ${v}`, d.popular)
        + sec("Recently updated", `Just updated for ${v}`, (d.updated || []).filter(m => !ids.has(m.id)));
  if (!h) h = `<div class="empty" style="margin-top:24px">${emptyArt("chest")}<h3>Nothing out for ${v} yet</h3><p>Mods take a little while to catch up after a new Minecraft version. Try an earlier version, or check back in a few days.</p></div>`;
  $("#discOut").innerHTML = h;
  stagger($("#discOut"), ".dcard");
  $$("#discOut [data-dk]").forEach(c => {
    const m = all[+c.dataset.dk];
    c.onclick = e => { const b = e.target.closest("[data-dadd]"); if (b) addToLibrary(m, b); else openModPage(m); };
    c.onkeydown = e => { if (e.key === "Enter" && e.target === c) openModPage(m); };
  });
}
async function addToLibrary(m, btn) {
  if (btn) btn.disabled = true;
  try {
    S.favorites = (await api("/api/favorites/add", {mod: {source: "modrinth", id: m.id, slug: m.slug, name: m.name, desc: m.desc, icon: m.icon, url: m.url, kind: m.kind || "mod"}})).favorites;
    renderInventory(); if (discData) renderDiscover(); if (lastResults.length) renderResults();
    toast(`Added ${m.name} to your library`);
    return true;
  } catch (e) { toast(e.message); if (btn) btn.disabled = false; return false; }
}
$$("#discKind button").forEach(b => b.onclick = () => { discKind = b.dataset.dkind; $$("#discKind button").forEach(x => x.classList.toggle("on", x === b)); settle(); loadDiscover(); });
$("#discVer").onchange = loadDiscover;
$("#discLoader").onchange = () => { $("#discLoader").dataset.set = "1"; loadDiscover(); };

/* ---------- mod pages ---------- */
let mpSeq = 0;
function pageContext() {
  const onDisc = !$("#tab-discover").classList.contains("hidden");
  return onDisc ? {version: $("#discVer").value, loader: $("#discLoader").value} : {version: getVersion(), loader: loader || "fabric"};
}
function plainBody(md) {
  return (md || "").replace(/<!--[\s\S]*?-->/g, "").replace(/<br\s*\/?>/gi, "\n").replace(/<\/(p|div|h\d|li)>/gi, "\n").replace(/<[^>]+>/g, "")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "").replace(/&nbsp;/g, " ").replace(/\n{3,}/g, "\n\n").trim();
}
async function openModPage(m) {
  const ctx = pageContext(), seq = ++mpSeq;
  $("#mpBody").innerHTML = `<div class="mp-head">${ico(m)}<div class="grow"><h2 id="mpTitle">${esc(m.name)}</h2><div class="sub"><span class="spin"></span>&nbsp; Loading its page</div></div></div><div style="padding:0 30px 30px"><div class="dskel" style="height:190px"></div></div>`;
  openModal("#modModal");
  try {
    const p = await api("/api/project", {id: m.id, version: ctx.version, loader: ctx.loader});
    if (seq === mpSeq) renderModPage(p, ctx);
  } catch (e) {
    if (seq === mpSeq) $("#mpBody").innerHTML = `<div class="mp-head"><div class="grow"><h2 id="mpTitle">${esc(m.name)}</h2></div></div><div style="padding:0 30px 30px"><div class="banner err" style="margin:0"><div class="grow"><b>Couldn't load this page</b><p>${esc(e.message)}</p></div></div><div class="foot"><button class="btn" data-close>Close</button></div></div>`;
  }
}
function fallBack(img, url) { if (img && url) img.onerror = () => { img.onerror = null; if (img.src !== url) img.src = url; }; }
const BELL = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg>`;
function watchKey(p, ctx) { return `modrinth:${p.id}|${ctx.version}|${(p.kind || "mod") === "mod" ? ctx.loader : ctx.loader}`; }
function watchBox(p, ctx, ldr) {
  const v = esc(ctx.version), w = (S.watch_list || []).find(x => x.wk === watchKey(p, ctx));
  const head = `<b>Not out for Minecraft ${v}${esc(ldr)} yet.</b> ${p.newest_mc ? `It supports up to ${esc(p.newest_mc)}.` : ""}`;
  if (!w) return `<div class="mp-status no"><span class="dot" style="background:var(--amber)"></span><span class="grow">${head}</span>
    <button class="btn sm bell" id="mpWatch">${BELL}Tell me when it's out</button></div>`;
  return `<div class="mp-status no watching"><span class="bell-on" aria-hidden="true">${BELL}</span><span class="grow">${head} <b class="w-on">You're watching it.</b> ModHub checks every hour.
    <label class="check w-auto"><input type="checkbox" id="mpAuto" ${w.auto ? "checked" : ""}> Add it to my library and instances when it's out</label></span>
    <button class="btn sm quiet" id="mpUnwatch">Stop watching</button></div>`;
}
function renderModPage(p, ctx) {
  const fav = isFav(p), kind = p.kind || "mod", v = esc(ctx.version || "");
  const ldr = kind === "mod" ? ` with ${LOADER_LABEL[ctx.loader] || ""}` : "";
  const status = !ctx.version ? "" : p.ready
    ? `<div class="mp-status ok"><span class="dot" style="background:var(--ready)"></span><span><b>Ready for Minecraft ${v}</b>${esc(ldr)}. Version ${esc(p.ready.version)}${p.ready.type !== "release" ? " (beta)" : ""}.</span></div>`
    : watchBox(p, ctx, ldr);
  const body = plainBody(p.body);
  const short = body.length > 4000 ? body.slice(0, 4000).replace(/\s+\S*$/, "") + "..." : body;
  const links = Object.entries(p.links || {}).map(([k, u]) => `<a class="mp-chip" href="${esc(u)}" target="_blank" rel="noopener">${{source_url: "Source code", issues_url: "Report a bug", wiki_url: "Wiki", discord_url: "Discord"}[k]}</a>`).join("");
  const hero = p.gallery[0];
  $("#mpBody").innerHTML = `
    ${hero ? `<div class="mp-banner" data-zoom="0"><img src="${esc(hero.full || hero.url)}" alt="${esc(hero.title)}" decoding="async" referrerpolicy="no-referrer"></div>` : ""}
    <div class="mp-head ${hero ? "on-banner" : ""}">${ico(p)}
      <div class="grow"><h2 id="mpTitle">${esc(p.name)}</h2><div class="sub">${esc(p.desc)}</div>${p.author ? `<div class="help" style="margin-top:4px">by ${esc(p.author)}</div>` : ""}</div>
    </div>
    <div class="mp-acts" style="padding:0 30px 18px">
      ${fav ? `<span class="added"><svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M2 7.5l3 3 7-7"/></svg>In your library</span>` : `<button class="btn go" id="mpAdd">Add to my library</button>`}
      ${safeUrl(p.url) ? `<a class="btn quiet" href="${esc(p.url)}" target="_blank" rel="noopener">Open on Modrinth</a>` : ""}
      <button class="btn quiet" data-close style="margin-left:auto">Close</button>
    </div>
    ${status}
    ${p.gallery.length > 1 ? `<div class="mp-gal">${p.gallery.slice(1).map((g, i) => `<img src="${esc(g.url)}" alt="${esc(g.title)}" loading="lazy" decoding="async" referrerpolicy="no-referrer" data-zoom="${i + 1}">`).join("")}</div>` : ""}
    <div class="mp-grid">
      <div class="mp-body">${body ? mdRich(short, {images: true, headings: true}) : `<p>${esc(p.desc)}</p>`}
        ${body.length > 4000 && safeUrl(p.url) ? `<p style="margin-top:12px"><a href="${esc(p.url)}" target="_blank" rel="noopener">Read the full description on Modrinth</a></p>` : ""}</div>
      <dl class="mp-facts">
        <div><dt>Downloads</dt><dd>${fmt(p.downloads)}, followed by ${fmt(p.followers)}</dd></div>
        ${p.needs.length ? `<div><dt>Needs</dt><dd>${p.needs.map((n, i) => `<button class="mp-chip" data-need="${i}">${ico(n)}${esc(n.name)}</button>`).join("")}</dd></div>` : ""}
        ${kind === "mod" && p.loaders.length ? `<div><dt>Works with</dt><dd>${p.loaders.filter(l => LOADER_LABEL[l]).map(l => LOADER_LABEL[l]).join(", ") || esc(p.loaders.join(", "))}</dd></div>` : ""}
        ${p.newest_mc ? `<div><dt>Newest Minecraft</dt><dd>${esc(p.newest_mc)}</dd></div>` : ""}
        ${p.categories.length ? `<div><dt>Tags</dt><dd>${p.categories.map(c => `<span class="mp-chip static">${esc(c.replace(/-/g, " "))}</span>`).join("")}</dd></div>` : ""}
        ${p.license ? `<div><dt>Licence</dt><dd>${esc(p.license)}</dd></div>` : ""}
        ${p.updated ? `<div><dt>Last updated</dt><dd>${esc(timeAgo(p.updated))}</dd></div>` : ""}
        ${links ? `<div><dt>Links</dt><dd>${links}</dd></div>` : ""}
      </dl>
    </div>`;
  $("#mpBody").scrollTop = 0;
  if ($("#mpAdd")) $("#mpAdd").onclick = async () => { if (await addToLibrary(p, $("#mpAdd"))) renderModPage(p, ctx); };
  if ($("#mpWatch")) $("#mpWatch").onclick = async () => {
    try { S = await api("/api/watch/add", {mod: {id: p.id, slug: p.slug, name: p.name, icon: p.icon, url: p.url, desc: p.desc, kind: p.kind || "mod"}, version: ctx.version, loader: ctx.loader, auto: false});
      renderModPage(p, ctx); renderHome(); toast(`ModHub will tell you when ${p.name} is out for ${ctx.version}`); } catch (e) { toast(e.message); }
  };
  const wk = watchKey(p, ctx);
  if ($("#mpAuto")) $("#mpAuto").onchange = async e => { try { S = await api("/api/watch/auto", {wk, on: e.target.checked}); renderHome(); } catch (err) { toast(err.message); } };
  if ($("#mpUnwatch")) $("#mpUnwatch").onclick = async () => { try { S = await api("/api/watch/remove", {wk}); renderModPage(p, ctx); renderHome(); } catch (e) { toast(e.message); } };
  $$("#mpBody [data-need]").forEach(b => b.onclick = () => openModPage(p.needs[+b.dataset.need]));
  if (hero) fallBack($(".mp-banner img"), hero.url);
  $$("#mpBody [data-zoom]").forEach(el => el.onclick = () => {
    const g = p.gallery[+el.dataset.zoom]; if (!g) return;
    const z = document.createElement("div"); z.className = "mp-zoom";
    z.innerHTML = `<img src="${esc(g.full || g.url)}" alt="${esc(g.title)}" referrerpolicy="no-referrer">${g.title ? `<span>${esc(g.title)}</span>` : ""}`;
    fallBack(z.querySelector("img"), g.url);
    z.onclick = () => z.remove(); document.body.appendChild(z);
  });
}

/* ---------- themes ---------- */
const ACCENTS = [["crimson", "Crimson", "#d7263d"], ["rose", "Rose", "#d62976"], ["violet", "Violet", "#7c3aed"], ["ocean", "Ocean", "#2563eb"], ["emerald", "Emerald", "#0e9e5a"], ["amber", "Amber", "#ca7008"],
  ["sunset", "Sunset", "#f46220", "#db2777"], ["aurora", "Aurora", "#14b8a6", "#7c3aed"], ["nether", "Nether", "#e24216", "#8c1018"], ["ender", "The End", "#a855f7", "#401e8c"],
  ["cherry", "Cherry", "#e25492", "#b02a68"], ["mint", "Mint", "#0ea674", "#067454"]];
const SECRET_ACCENTS = [["lime", "Retro green", "#4ac440", "#228024", "retro"], ["rainbow", "Rainbow", "#7c3aed", "#ec4899", "rainbow"],
  ["diamond", "Diamond", "#22d3ee", "#0e7490", "diamond"], ["owl", "Night owl", "#f5b032", "#1e3078", "nightowl"], ["mono", "Void", "#d6d6de", "#5a5a64", "void"],
  ["ghost", "Ghost", "#808ca8", "#60688c", "ghost"], ["gold", "Gold", "#eaaa08", "#925806", "golden"], ["redstone", "Redstone", "#e41824", "#6e0008", "redstone"]];
const THEME_DEFAULT = {mode: "dark", accent: "crimson", custom: "#d7263d", bg: "gradient", dir: "top", strength: 55, radius: "rounded", side: "glass", size: "100", motion: "fluid", font: "normal"};
const lightQuery = matchMedia("(prefers-color-scheme: light)");
function accentTriplets(hex) {
  const n = parseInt(hex.slice(1), 16), c = [n >> 16 & 255, n >> 8 & 255, n & 255];
  const mix = (w, k) => c.map(v => Math.round(v + (w - v) * k)).join(" ");
  return [c.join(" "), mix(255, .18), mix(0, .28)];
}
function applyTheme(t, animate = false) {
  t = {...THEME_DEFAULT, ...t};
  const d = document.documentElement;
  if (animate && !REDUCED) { d.classList.add("theming"); setTimeout(() => d.classList.remove("theming"), 420); }
  Object.assign(d.dataset, {pref: t.mode, accent: t.accent, bg: t.bg, dir: t.dir, radius: t.radius, side: t.side, motion: t.motion, font: t.font || "normal"});
  d.dataset.mode = t.mode === "system" ? (lightQuery.matches ? "light" : "dark") : t.mode;
  d.style.setProperty("--bgk", (t.strength / 100).toFixed(2));
  d.style.setProperty("--ui-zoom", (+t.size / 100).toFixed(2));
  if (t.accent === "custom") { const [a, b, c] = accentTriplets(t.custom); d.style.setProperty("--acc", a); d.style.setProperty("--acc2", b); d.style.setProperty("--acc3", c); }
  else ["--acc", "--acc2", "--acc3"].forEach(v => d.style.removeProperty(v));
  clearInterval(window.rainbowTimer);
  if (t.accent === "rainbow" && t.motion !== "off" && !motionQuery.matches) {
    let h = 270; const hx = (h, l) => { const f = n => { const k = (n + h / 30) % 12, a = .62 * Math.min(l, 1 - l); return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); }; return `${f(0)} ${f(8)} ${f(4)}`; };
    window.rainbowTimer = setInterval(() => { h = (h + 1.2) % 360; d.style.setProperty("--acc", hx(h, .52)); d.style.setProperty("--acc2", hx(h + 25, .62)); d.style.setProperty("--acc3", hx(h + 70, .42)); }, 60);
  }
  REDUCED = motionQuery.matches || t.motion === "off";
  LESS = REDUCED || t.motion === "less";
  if (typeof settle === "function") { settle(); setTimeout(settle, 60); }
}
lightQuery.addEventListener("change", () => { if (S && S.theme && S.theme.mode === "system") applyTheme(S.theme, true); });
function renderTheme() {
  const t = {...THEME_DEFAULT, ...(S.theme || {})};
  $$("#themeMode button").forEach(b => { b.classList.toggle("on", b.dataset.mode === t.mode); b.setAttribute("aria-checked", b.dataset.mode === t.mode); });
  $$("[data-opt]").forEach(g => g.querySelectorAll("button").forEach(b => { const on = String(t[g.dataset.opt]) === b.dataset.v; b.classList.toggle("on", on); b.setAttribute("aria-checked", on); }));
  $("#accentPick").innerHTML = ACCENTS.concat(SECRET_ACCENTS.filter(x => (S.secrets || []).includes(x[4]))).map(([id, n, c]) => `<button class="sw ${id === t.accent ? "on" : ""}" data-accent="${id}" style="--sw:${c}" role="radio" aria-checked="${id === t.accent}" title="${n}" aria-label="${n}"><i></i></button>`).join("")
    + `<label class="sw custom ${t.accent === "custom" ? "on" : ""}" style="--sw:${t.custom}" title="Pick any colour"><i></i><input type="color" id="customColor" value="${t.custom}" aria-label="Pick any colour"></label>`;
  $$("#accentPick [data-accent]").forEach(b => b.onclick = () => setTheme({accent: b.dataset.accent}));
  const cc = $("#customColor");
  cc.oninput = () => { const v = cc.value; cc.parentElement.style.setProperty("--sw", v); S.theme = {...t, accent: "custom", custom: v}; applyTheme(S.theme); $$("#accentPick .sw").forEach(x => x.classList.toggle("on", x.classList.contains("custom"))); };
  cc.onchange = () => setTheme({accent: "custom", custom: cc.value});
  $("#bgStrength").value = t.strength; $("#bgStrengthVal").textContent = t.strength + "%";
  renderThemeTiles(t);
  $$("[data-needs-bg]").forEach(r => r.classList.toggle("hidden", t.bg === "plain"));
  settle();
}
const PRESETS = [
  {id: "crimson", n: "Crimson", m: "Dark, gradient", t: {mode: "dark", accent: "crimson", bg: "gradient", dir: "top"}},
  {id: "rose", n: "Rose", m: "Dark, vivid", t: {mode: "dark", accent: "rose", bg: "vivid", dir: "corner"}},
  {id: "violet", n: "Violet", m: "Light, gradient", t: {mode: "light", accent: "violet", bg: "gradient", dir: "top"}},
  {id: "ocean", n: "Ocean", m: "Dark, glow", t: {mode: "dark", accent: "ocean", bg: "glow", dir: "corner"}},
  {id: "emerald", n: "Emerald", m: "Light, from the side", t: {mode: "light", accent: "emerald", bg: "gradient", dir: "side"}},
  {id: "amber", n: "Amber", m: "Dark, from the bottom", t: {mode: "dark", accent: "amber", bg: "gradient", dir: "bottom"}},
  {id: "midnight", n: "Midnight", m: "Dark, plain", t: {mode: "dark", accent: "crimson", bg: "plain", dir: "top"}},
  {id: "snow", n: "Snow", m: "Light, plain", t: {mode: "light", accent: "ocean", bg: "plain", dir: "top"}},
  {id: "sunset", n: "Sunset", m: "Dark, orange to pink", t: {mode: "dark", accent: "sunset", bg: "vivid", dir: "corner"}},
  {id: "aurora", n: "Aurora", m: "Dark, drifting lights", t: {mode: "dark", accent: "aurora", bg: "aurora", dir: "top"}},
  {id: "nether", n: "Nether", m: "Dark, rising embers", t: {mode: "dark", accent: "nether", bg: "embers", dir: "bottom"}},
  {id: "end", n: "The End", m: "Dark, twinkling stars", t: {mode: "dark", accent: "ender", bg: "stars", dir: "top"}},
  {id: "deepsea", n: "Deep sea", m: "Dark, rising bubbles", t: {mode: "dark", accent: "ocean", bg: "embers", dir: "top"}},
  {id: "cherry", n: "Cherry", m: "Light, blossom pink", t: {mode: "light", accent: "cherry", bg: "aurora", dir: "top"}},
  {id: "mint", n: "Mint", m: "Light, fresh glow", t: {mode: "light", accent: "mint", bg: "glow", dir: "corner"}},
];
const SECRET_PRESETS = {
  rainbow: {id: "rainbow", n: "Rainbow", m: "Secret: every colour", t: {mode: "dark", accent: "rainbow", bg: "aurora", dir: "top"}},
  retro: {id: "retro", n: "Retro", m: "Secret: old-school screen", t: {mode: "dark", accent: "lime", bg: "glow", dir: "corner", font: "mono"}},
  diamond: {id: "diamond", n: "Diamond", m: "Secret: ice-cold sparkle", t: {mode: "dark", accent: "diamond", bg: "stars", dir: "corner"}},
  nightowl: {id: "nightowl", n: "Night owl", m: "Secret: for late nights", t: {mode: "dark", accent: "owl", bg: "stars", dir: "top"}},
  void: {id: "void", n: "Void", m: "Secret: nothing but black", t: {mode: "dark", accent: "mono", bg: "plain", dir: "top"}},
  ghost: {id: "ghost", n: "Ghost", m: "Secret: pale and see-through", t: {mode: "light", accent: "ghost", bg: "aurora", dir: "top"}},
  golden: {id: "golden", n: "Gold", m: "Secret: for big collections", t: {mode: "dark", accent: "gold", bg: "embers", dir: "bottom"}},
  redstone: {id: "redstone", n: "Redstone", m: "Secret: powered up, blocky letters", t: {mode: "dark", accent: "redstone", bg: "pulse", dir: "bottom", font: "pixel"}},
};
// gentle nudges towards the secret themes: cryptic, never the answer itself
const SECRET_HINTS = {
  rainbow: "Old cheat codes never really die. It starts with up, up...",
  retro: "The logo gets a little dizzy if you keep clicking it.",
  diamond: "The search box on the Library page understands chat commands. Give yourself something shiny.",
  redstone: "Same search box. Ask for the red dust that powers everything.",
  void: "Chat command: what's the quickest way out of the world?",
  ghost: "Chat command: switch to the game mode where you can fly through walls.",
  nightowl: "Some themes only come out long after bedtime.",
  golden: "Collectors get a shiny reward. Keep filling your library.",
};
let hintAt = -1;
function mysteryTile() {
  const all = Object.keys(SECRET_PRESETS), left = all.filter(k => !(S.secrets || []).includes(k));
  if (!left.length) return "";
  const shown = hintAt >= 0 ? SECRET_HINTS[left[hintAt % left.length]] : "";
  return `<button class="ttile mystery" id="secretHint" type="button" aria-live="polite"><span class="myq" aria-hidden="true">?</span>
    <b>Secret themes</b><small>${shown ? esc(shown) : `\u2605 ${all.length - left.length} of ${all.length} found. Click for a hint`}</small></button>`;
}
const SECRET_NAMES = {rainbow: "Rainbow", retro: "Retro", diamond: "Diamond", nightowl: "Night owl", void: "Void", ghost: "Ghost", golden: "Gold", redstone: "Redstone"};
const ACCENT_HEX = Object.fromEntries(ACCENTS.concat(SECRET_ACCENTS).map(a => [a[0], a[2]]));
const ACCENT_HEX2 = Object.fromEntries(ACCENTS.concat(SECRET_ACCENTS).map(a => [a[0], a[3] || a[2]]));
function tileBg(t, hex) {
  const dark = t.mode !== "light", base = dark ? "#0b0b0d" : "#f7f7f9", clear = dark ? "rgba(11,11,13,0)" : "rgba(247,247,249,0)";
  const deg = {top: "180deg", corner: "150deg", side: "90deg", bottom: "0deg"}[t.dir] || "180deg";
  const pos = {top: "50% 0%", corner: "0% 0%", side: "0% 50%", bottom: "50% 100%"}[t.dir] || "50% 0%";
  const h2 = ACCENT_HEX2[t.accent] || hex;
  if (t.accent === "rainbow") return `linear-gradient(135deg, #ef4444aa, #f59e0baa, #22c55eaa, #3b82f6aa, #a855f7aa), ${base}`;
  if (t.bg === "aurora") return `radial-gradient(70% 80% at 15% 0%, ${hex}${dark ? "bb" : "77"}, ${clear} 70%), radial-gradient(70% 70% at 90% 20%, ${h2}${dark ? "aa" : "66"}, ${clear} 70%), ${base}`;
  if (t.bg === "stars") return `radial-gradient(1.5px 1.5px at 20% 30%, #fff, transparent), radial-gradient(1.5px 1.5px at 70% 20%, #fff, transparent), radial-gradient(1px 1px at 45% 60%, #fff, transparent), radial-gradient(1.5px 1.5px at 85% 55%, #fff, transparent), radial-gradient(1px 1px at 30% 80%, #fff, transparent), radial-gradient(110% 80% at 50% 0%, ${hex}99, ${clear} 70%), radial-gradient(90% 70% at 100% 100%, ${h2}99, ${clear} 70%), ${base}`;
  if (t.bg === "embers") return `radial-gradient(2px 2px at 20% 70%, ${hex}, transparent), radial-gradient(2px 2px at 60% 50%, ${hex}, transparent), radial-gradient(1.5px 1.5px at 80% 80%, ${hex}, transparent), radial-gradient(1.5px 1.5px at 40% 35%, ${hex}, transparent), linear-gradient(${t.dir === "top" ? "180deg" : "0deg"}, ${hex}aa, ${h2}55 45%, ${clear} 85%), ${base}`;
  if (t.bg === "pulse") return `radial-gradient(120% 80% at 50% 110%, ${hex}dd, ${clear} 70%), radial-gradient(2px 2px at 30% 60%, ${hex}, transparent), radial-gradient(2px 2px at 70% 40%, ${hex}, transparent), ${base}`;
  if (t.bg === "plain") return base;
  if (t.bg === "glow") return `radial-gradient(130% 95% at ${pos}, ${hex}${dark ? "8c" : "5e"}, ${clear} 70%), ${base}`;
  if (t.bg === "vivid") return dark ? `linear-gradient(${deg}, ${hex}, ${hex}66 55%, ${base})` : `linear-gradient(${deg}, ${hex}bb, ${hex}33 60%, ${base})`;
  return `linear-gradient(${deg}, ${hex}${dark ? "8c" : "61"}, ${clear} 75%), ${base}`;
}
function tileHtml(id, name, sub, t, hex, on, extra = "", tag = "button") {
  const dark = t.mode !== "light";
  return `<${tag} class="ttile ${on ? "on" : ""} ${dark ? "dk" : "lt"}" data-preset="${id}" role="radio" aria-checked="${on}" data-tip="${esc(name)}" data-tip-d="${esc(sub)}" style="--tbg:${tileBg(t, hex)};--tc:${hex}">
    <span class="tbars" aria-hidden="true"><i></i><s></s></span><b>${esc(name)}</b><small>${esc(sub)}</small>${extra}</${tag}>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest("#secretHint"); if (!b) return;
  e.stopPropagation(); hintAt++;
  const left = Object.keys(SECRET_PRESETS).filter(k => !(S.secrets || []).includes(k));
  const sm = b.querySelector("small"); sm.classList.remove("hint-in"); void sm.offsetWidth;
  sm.textContent = SECRET_HINTS[left[hintAt % left.length]]; sm.classList.add("hint-in");
}, true);
function renderThemeTiles(t) {
  const resolved = t.mode;
  const match = p => p.t.mode === resolved && p.t.accent === t.accent && p.t.bg === t.bg && (p.t.bg === "plain" || p.t.dir === t.dir) && (p.t.font || "normal") === (t.font || "normal");
  const secrets = (S.secrets || []).map(k => SECRET_PRESETS[k]).filter(Boolean);
  const sc = $("#secretCount"); if (sc) { const all = secrets.length === Object.keys(SECRET_PRESETS).length; sc.classList.toggle("hidden", !all); sc.textContent = `\u2605 You found all ${secrets.length} secret themes!`; }
  const custom = t.accent === "custom";
  $("#themeGrid").innerHTML = PRESETS.concat(secrets).map(p => tileHtml(p.id, p.n, p.m, p.t, ACCENT_HEX[p.t.accent], !custom && match(p)).replace('class="ttile', SECRET_PRESETS[p.id] ? 'class="ttile secret' : 'class="ttile')).join("")
    + tileHtml("custom", "Your colour", custom ? "Click to change it" : "Any colour you pick", {mode: t.mode === "light" ? "light" : "dark", bg: t.bg === "plain" ? "gradient" : t.bg, dir: t.dir}, t.custom, custom,
      `<input type="color" id="customTile" value="${t.custom}" aria-label="Pick your colour">`, "label") + mysteryTile();
  $$("#themeGrid button[data-preset]").forEach(b => b.onclick = () => { const p = PRESETS.find(x => x.id === b.dataset.preset) || SECRET_PRESETS[b.dataset.preset]; setTheme({font: "normal", ...p.t}); });
  const ct = $("#customTile");
  ct.oninput = () => { S.theme = {...t, accent: "custom", custom: ct.value, bg: t.bg === "plain" ? "gradient" : t.bg}; applyTheme(S.theme); };
  ct.onchange = () => setTheme({accent: "custom", custom: ct.value, bg: t.bg === "plain" ? "gradient" : t.bg});
}
let themeSave;
async function setTheme(patch, quiet = false) {
  S.theme = {...THEME_DEFAULT, ...(S.theme || {}), ...patch};
  applyTheme(S.theme, !quiet); renderTheme();
  clearTimeout(themeSave);
  themeSave = setTimeout(async () => { try { S.theme = (await api("/api/theme", patch)).theme; } catch (e) { toast(e.message); } }, quiet ? 250 : 0);
}
$$("#themeMode button").forEach(b => b.onclick = () => setTheme({mode: b.dataset.mode}));
$$("[data-opt]").forEach(g => g.addEventListener("click", e => { const b = e.target.closest("button[data-v]"); if (b) setTheme({[g.dataset.opt]: g.dataset.opt === "strength" ? +b.dataset.v : b.dataset.v}); }));
$("#bgStrength").oninput = e => { const v = +e.target.value; $("#bgStrengthVal").textContent = v + "%"; document.documentElement.style.setProperty("--bgk", (v / 100).toFixed(2)); };
$("#bgStrength").onchange = e => setTheme({strength: +e.target.value}, true);
$("#themeReset").onclick = async () => {
  try { S.theme = (await api("/api/theme", {reset: true})).theme; applyTheme(S.theme, true); renderTheme(); toast("Appearance reset"); } catch (e) { toast(e.message); }
};

function renderAll() { renderHome(); renderDev(); renderTheme(); renderCrashes(); renderLoadouts(); renderCatchUp(); renderInstances(); renderNewVersion(); renderUpdateBits(); renderAppBits(); renderInventory(); renderSettings(); renderLaunchers(); updateSteps(); }

(async function init() {
  S = await api("/api/state");
  if (S.theme) applyTheme(S.theme);
  if (S.just_updated) { const ju = S.just_updated; setTimeout(() => showJustUpdated(ju), 1000); api("/api/update/dismiss_note").catch(() => {}); }
  const last = S.last || {};
  setLoader(last.loader || S.loader || "fabric");
  launcher = last.launcher || (S.launchers.find(l => l.found && l.id !== "lunar") || {}).id || null;
  renderAll();
  renderVersions(last.version);
  updateSteps();
  renderStarter();
  refreshPortCount();
  if (S.favorites.length && last.version) go("install");
  settle(); setTimeout(settle, 300);
  hideSplash();
  renderNotesDot();
  if (!(S.versions || []).length) { setTimeout(refreshVersions, 1500); setTimeout(refreshVersions, 5000); }  // very first start: the list arrives a moment later
  renderSoundOpt();
  document.documentElement.classList.toggle("fx-packs", feat("packmotion"));
  placePill(false);
})();

/* ---------- sounds: small clicks and ticks, made on the fly, no sound files ---------- */
var SFX = (() => {
  let ctx = null, last = 0, lastEl = null, scrolled = 0;
  ["wheel", "scroll"].forEach(ev => addEventListener(ev, () => { scrolled = performance.now(); }, {passive: true, capture: true}));
  const level = () => {
    try {
      const v = localStorage.getItem("mh-sfx-vol");
      if (v !== null) return Math.max(0, Math.min(1, +v));
      const old = localStorage.getItem("mh-sound");
      return old === "off" ? 0 : old === "quiet" ? .5 : .7;
    } catch (e) { return .7; }
  };
  const on = () => (S && (S.features || []).includes("sounds")) && level() > 0;
  const vol = () => level() / .7;
  function ac() {
    if (!ctx) { try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return null; } }
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    return ctx;
  }
  function tone(f1, f2, dur, gain, type = "sine", delay = 0) {
    const c = ac(); if (!c || c.state !== "running") return;
    const t = c.currentTime + delay, o = c.createOscillator(), g = c.createGain();
    o.type = type; o.frequency.setValueAtTime(f1, t); o.frequency.exponentialRampToValueAtTime(f2, t + dur);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain * vol(), t + .009); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    o.connect(g).connect(c.destination); o.start(t); o.stop(t + dur + .02);
  }
  const sounds = {
    hover: () => tone(1100, 900, .03, .005),
    soft: () => tone(980, 820, .028, .0045),
    click: () => tone(520, 400, .05, .014),
    pick: () => { tone(500, 480, .045, .013); tone(750, 730, .06, .01, "sine", .04); },
    add: () => { tone(660, 660, .07, .012); tone(990, 990, .1, .01, "sine", .055); },
    done: () => { tone(523, 523, .08, .011); tone(659, 659, .08, .011, "sine", .075); tone(784, 784, .14, .011, "sine", .15); },
    open: () => tone(380, 620, .08, .01),
    close: () => tone(620, 380, .07, .009),
  };
  function play(name, el) {
    if (!on() || !sounds[name]) return;
    const now = performance.now();
    if (name === "hover" || name === "soft") {
      if (el === lastEl || now - last < 70 || now - scrolled < 200) return;  // quiet while scrolling
      lastEl = el; last = now;
    }
    sounds[name]();
  }
  // browsers only allow sound after the first click or key press
  ["pointerdown", "keydown"].forEach(ev => document.addEventListener(ev, () => { if (on()) ac(); }, {capture: true}));
  const HOVER = ".nav, .sp, .lochip, .seg button, .tab, .dtab, .kpill";
  // the right-hand side gets an even softer tick, so browsing pages feels alive without being busy
  const HOVER_MAIN = "main :is(.btn, .slot, .dcard, .inst, .lopt, .res, .chip, .pal, .card-link, .opt-l, summary, .ren, .ed)";
  document.addEventListener("pointerover", e => {
    const t = e.target.closest ? e.target : null; if (!t) return;
    const el = t.closest(HOVER);
    if (el) return play("hover", el);
    const m = t.closest(HOVER_MAIN);
    if (m && !m.disabled) return play("soft", m);
    if (!t.closest("button, .slot, .dcard, .inst, .lopt, .res")) lastEl = null;
  });
  document.addEventListener("click", e => {
    const el = e.target.closest && e.target.closest("button, [role=button], .nav, .sp, a");
    if (!el || el.disabled) return;
    if (el.matches(".nav, .sp, .lochip")) play("pick");
    else if (el.matches(".btn.go")) play("click");
    else play("click");
  }, true);
  return {play, level, ac, set(v) { try { localStorage.setItem("mh-sfx-vol", v); } catch (e) {} if (v > 0) { ac(); clearTimeout(this._t); this._t = setTimeout(() => sounds.pick(), 60); } }};
})();


function renderSoundOpt() {
  $("#soundOpt").classList.toggle("hidden", !(S.features || []).includes("sounds"));
  const sv = Math.round(SFX.level() * 100);
  $("#sfxVol").value = sv; $("#sfxVolV").textContent = sv ? sv + "%" : "Off";
}
$("#sfxVol").oninput = e => { const v = +e.target.value / 100; SFX.set(v); $("#sfxVolV").textContent = v ? Math.round(v * 100) + "%" : "Off"; };


/* ---------- easter eggs ---------- */
function fxLayer(cls, html, ms) {
  const el = document.createElement("div"); el.className = "fx " + cls; el.setAttribute("aria-hidden", "true"); el.innerHTML = html;
  document.body.appendChild(el); if (ms) setTimeout(() => el.remove(), ms); return el;
}
function blockParty(n = 90) {
  if (REDUCED) return;
  const cols = ["rgb(var(--acc))", "rgb(var(--acc2))", "#45b97c", "#f0a43a", "#7cb8ff", "#f3f1ef", "#8a5a3c"];
  let h = "";
  for (let i = 0; i < n; i++) h += `<i style="left:${Math.random() * 100}%;--w:${6 + Math.random() * 10 | 0}px;--c:${cols[i % cols.length]};--d:${(Math.random() * .7).toFixed(2)}s;--t:${(2 + Math.random() * 1.6).toFixed(2)}s;--x:${(Math.random() * 160 - 80) | 0}px;--r:${(Math.random() * 900 - 450) | 0}deg"></i>`;
  fxLayer("party", h, 4200);
}
let weatherEl = null;
function weather(kind, ms) {
  if (weatherEl) { weatherEl.remove(); weatherEl = null; }
  if (!kind || REDUCED) return;
  let h = "";
  const n = kind === "rain" ? 110 : 70;
  for (let i = 0; i < n; i++) h += `<i style="left:${Math.random() * 100}%;--d:-${(Math.random() * (kind === "rain" ? .7 : 7)).toFixed(2)}s;--t:${(5 + Math.random() * 5).toFixed(1)}s;--x:${kind === "snow" ? (Math.random() * 80 - 40 | 0) : -30}px"></i>`;
  weatherEl = fxLayer(kind, h, ms || 0);
  if (ms) setTimeout(() => { weatherEl = null; }, ms);
}
async function unlockSecret(name, how) {
  try {
    const r = await api("/api/secret", {name});
    S.secrets = r.secrets; renderTheme();
    const title = SECRET_NAMES[name];
    toast(r.new ? `${how} You unlocked the ${title} theme. It's in Settings, under Appearance.` : `${how} You already have the ${title} theme.`);
    return r.new;
  } catch (e) { toast(e.message); }
}
function runCommand(raw) {
  const c = raw.trim().toLowerCase().replace(/\s+/g, " ");
  if (!c.startsWith("/")) return false;
  const say = m => toast(m);
  if (c === "/time set night" || c === "/time set midnight") { setTheme({mode: "dark"}); say("Set the time to night."); }
  else if (c === "/time set day" || c === "/time set noon") { setTheme({mode: "light"}); say("Set the time to day."); }
  else if (c === "/weather rain" || c === "/weather thunder") { weather("rain", 20000); say("Changing to rainy weather."); }
  else if (c === "/weather clear") { weather(null); say("Changing to clear weather."); }
  else if (c === "/gamemode creative") { blockParty(); say("Set own game mode to Creative Mode."); }
  else if (c === "/gamemode survival") { say("Set own game mode to Survival Mode. Your mods are still safe."); }
  else if (c === "/gamemode spectator") { document.documentElement.animate([{opacity: 1}, {opacity: .35}, {opacity: 1}], {duration: 2200}); unlockSecret("ghost", "Set own game mode to Spectator Mode."); }
  else if (c.startsWith("/give") && c.includes("diamond")) { blockParty(60); unlockSecret("diamond", "You got a diamond!"); }
  else if (c.startsWith("/give") && c.includes("redstone")) { document.documentElement.animate([{filter: "brightness(1)"}, {filter: "brightness(1.6) saturate(1.4)"}, {filter: "brightness(1)"}], {duration: 700, iterations: 2}); unlockSecret("redstone", "Powered up!"); }
  else if (c.startsWith("/give")) { blockParty(40); say("There are no diamonds here, but here are some blocks."); }
  else if (c === "/kill" || c === "/kill @s") { document.documentElement.animate([{filter: "brightness(1)"}, {filter: "brightness(0)"}, {filter: "brightness(1)"}], {duration: 1600}); unlockSecret("void", "ModHub fell out of the world."); }
  else if (c === "/seed") { say("Seed: [" + (Math.random() * 2 ** 53 | 0) * (Math.random() < .5 ? -1 : 1) + "]"); }
  else if (c === "/help" || c === "/?") { say("Try /time set night, /weather rain, /gamemode creative and /seed. A few others are hidden, and some of them unlock things."); }
  else say(`Unknown command: ${raw.trim()}. Try /help.`);
  return true;
}
// up, up, down, down, left, right, left, right, B, A
(() => {
  const code = ["ArrowUp", "ArrowUp", "ArrowDown", "ArrowDown", "ArrowLeft", "ArrowRight", "ArrowLeft", "ArrowRight", "b", "a"]; let at = 0;
  addEventListener("keydown", e => {
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    at = k === code[at] ? at + 1 : (k === code[0] ? 1 : 0);
    if (at === code.length) { at = 0; blockParty(140); unlockSecret("rainbow", "Cheat code accepted!"); }
  });
})();
// click the logo five times in a row
(() => {
  const b = $(".brand"); if (!b) return; let n = 0, t;
  b.style.cursor = "default";
  b.addEventListener("click", () => {
    clearTimeout(t); t = setTimeout(() => n = 0, 1400);
    b.classList.remove("twirl"); void b.offsetWidth; b.classList.add("twirl");
    if (++n === 5) { n = 0; unlockSecret("retro", "Old-school mode found!"); }
    b.querySelector(".mark").addEventListener("animationend", () => b.classList.remove("twirl"), {once: true});
  });
})();
// night owls and big collections
(() => {
  const has = k => (S && S.secrets || []).includes(k);
  const check = () => {
    if (!S || !S.favorites) return;
    const h = new Date().getHours();
    if (h >= 2 && h < 5 && !has("nightowl")) unlockSecret("nightowl", "Still up?");
    if (S.favorites.length >= 25 && !has("golden")) unlockSecret("golden", "25 mods in your library!");
  };
  setTimeout(check, 4000); setInterval(check, 30000);
})();
(() => {
  const lab = $("#verLabel"); if (!lab) return; let n = 0, t;
  lab.addEventListener("click", e => {
    if (!(e.altKey && e.shiftKey)) { n = 0; return; }
    const onSettings = $(".nav[data-tab=settings]") && $(".nav[data-tab=settings]").classList.contains("on");
    if (!onSettings) { n = 0; return; }
    clearTimeout(t); t = setTimeout(() => n = 0, 2000);
    if (++n < 3) return; n = 0;
    const box = document.createElement("input");
    box.type = "password"; box.autocomplete = "off"; box.spellcheck = false; box.setAttribute("aria-label", "›");
    box.style.cssText = "width:100%;background:transparent;border:0;border-bottom:1px solid rgb(var(--hi) / .15);color:var(--muted);font:inherit;padding:2px 0;outline:none";
    lab.replaceWith(box); box.focus();
    const done = () => { box.replaceWith(lab); };
    box.addEventListener("blur", () => setTimeout(done, 150));
    box.addEventListener("keydown", async ev => {
      if (ev.key === "Escape") return done();
      if (ev.key !== "Enter") return;
      const code = box.value; box.value = ""; box.disabled = true;
      try {
        const r = await api("/api/secret/dev", {code});
        if (r.ok) { S.secrets = r.secrets; S.dev_mode = true; renderTheme(); renderDev(); blockParty(160); toast("Developer code accepted. Every secret theme is unlocked, and the Developer card is in Settings."); }
      } catch (e) {}
      done();
    });
  });
})();
// a little snow at the end of the year
(() => { const d = new Date(); if (d.getMonth() === 11 && d.getDate() >= 20) setTimeout(() => weather("snow", 30000), 2500); })();

/* ---------- Fluid motion trial ---------- */
const FLUID = () => document.documentElement.dataset.motion === "fluid" && !motionQuery.matches;
// big titles shrink and fade as you scroll, like an iPhone's large titles
function fluidTitle() {
  if (!FLUID()) return;
  const sec = $$("main > section").find(x => !x.classList.contains("hidden")), h1 = sec && sec.querySelector("h1");
  if (!h1) return;
  const k = Math.min(1, Math.max(0, window.scrollY / 110));
  h1.style.transform = `translateY(${(k * 10).toFixed(1)}px) scale(${(1 - k * .28).toFixed(3)})`;
  h1.style.opacity = (1 - k * .9).toFixed(3);
}
window.addEventListener("scroll", () => requestAnimationFrame(fluidTitle), {passive: true});
// cards ease in as they come into view
const FLUID_SEL = ".card, .inst, .dcard, .res, .lopt, .empty, .ttile, .starter, .results, .banner, .slot";
const flIO = "IntersectionObserver" in window ? new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting) return; flIO.unobserve(e.target); e.target.classList.add("fl-in"); e.target.classList.remove("fl-pre");
  setTimeout(() => { e.target.classList.remove("fl-in"); e.target.style.removeProperty("--fd"); }, 1400);
}), {threshold: .08}) : null;
function fluidReveal(root) {
  if (!FLUID() || !flIO || !root) return;
  let i = 0;
  root.querySelectorAll(FLUID_SEL).forEach(el => {
    if (el.closest(".fl-pre") || !el.offsetParent) return;
    el.classList.add("fl-pre"); el.style.setProperty("--fd", Math.min(i++, 10) * 45 + "ms"); flIO.observe(el);
  });
}
const _go = go;
go = function (tab) {
  $$("main h1").forEach(h => { h.style.transform = ""; h.style.opacity = ""; });
  _go(tab);
  if (FLUID()) requestAnimationFrame(() => fluidReveal($("#tab-" + tab)));
};
$$(".nav").forEach(b => b.onclick = () => go(b.dataset.tab));
// pop-ups slide up like sheets, and the app shrinks back behind them
const sheetMO = new MutationObserver(() => {
  const open = $$(".scrim").some(m => !m.classList.contains("hidden"));
  document.documentElement.classList.toggle("sheet-open", open && FLUID());
});
$$(".scrim").forEach(m => sheetMO.observe(m, {attributes: true, attributeFilter: ["class"]}));

/* ---------- 4.0: Home ---------- */
let homePicks = null, homePicksFor = "", modCheckRunning = false;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
function renderHome() {
  if (!S || !$("#tab-home")) return;
  const h = new Date().getHours();
  $("#homeHello").textContent = h < 5 ? "Up late?" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  const mu = S.mod_updates || null, ups = (mu && mu.items) || [];
  const inst = (S.installs || []).filter(r => !r.export);
  const navH = $("#navHome"); if (navH) navH.textContent = ups.length ? ups.length : "";
  // live count question, asked once
  // updates
  let u = `<div class="hc-h"><div class="grow"><h3>Mod updates</h3><small>${mu ? `Checked ${esc(timeAgo(mu.at))}` : inst.length ? "Not checked yet" : ""}</small></div>${ups.length ? `<span class="n">${ups.length}</span>` : ""}</div>`;
  if (!inst.length) u += `<p class="h-empty">Install your mods once and ModHub keeps an eye on updates for them here.</p><div class="h-more"><button class="btn go" data-go="install">Install my mods</button></div>`;
  else if (modCheckRunning) u += `<p class="h-empty"><span class="spin"></span> Checking ${plural(inst.length, "instance", "instances")} for newer versions...</p>`;
  else if (!ups.length) u += `<p class="h-empty">${mu ? "Everything's up to date." : "ModHub hasn't looked for updates yet."}</p><div class="h-more"><button class="btn" id="homeCheck">Check now</button></div>`;
  else {
    u += ups.slice(0, 5).map(x => `<div class="hrow">${ico(x)}<div class="body"><div class="t">${esc(x.name)}</div><div class="s">${esc(x.instance_name)}</div></div><div class="ver">${esc(x.from)} &rarr; <b>${esc(x.to)}</b></div></div>`).join("");
    u += `<div class="h-more"><button class="btn go" id="homeUpdAll">Update all</button><button class="btn" id="homeUpdSee">See what's new${ups.length > 5 ? ` (${ups.length})` : ""}</button><button class="btn quiet" id="homeCheck">Check again</button></div>`;
  }
  $("#homeUpd").innerHTML = u;
  // instances
  const recent = inst.slice().sort((a, b) => (b.updated || "").localeCompare(a.updated || "")).slice(0, 4);
  $("#homeInst").innerHTML = `<div class="hc-h"><div class="grow"><h3>Your instances</h3><small>${inst.length ? plural(inst.length, "instance", "instances") : ""}</small></div></div>`
    + (recent.length ? recent.map(r => `<div class="hrow"><div class="ico">${esc((r.launcher_name || "?")[0])}</div><div class="body"><div class="t">${esc(r.name)}</div><div class="s">Minecraft ${esc(r.version)} with ${esc(({fabric: "Fabric", quilt: "Quilt", forge: "Forge", neoforge: "NeoForge"})[r.loader] || r.loader)}, ${esc(r.launcher_name)}</div></div><div class="ver">${esc(timeAgo(r.updated))}</div></div>`).join("")
       + `<div class="h-more"><button class="btn" data-go="instances">See all</button></div>`
      : `<p class="h-empty">Nothing installed yet.</p><div class="h-more"><button class="btn" data-go="install">Install</button></div>`);
  // recent fixes
  const fixes = (S.crashes || []).filter(c => c.autofix && (c.autofix.fixed || []).length).slice(-3).reverse();
  $("#homeFix").innerHTML = `<div class="hc-h"><div class="grow"><h3>Recent fixes</h3><small>Problems ModHub sorted out for you</small></div></div>`
    + (fixes.length ? fixes.map(c => `<div class="hrow"><div class="ico" style="color:var(--ready)">&#10003;</div><div class="body"><div class="t">${esc(c.instance || "An instance")}</div><div class="s">${plural((c.autofix.fixed || []).length, "fix", "fixes")}${c.kind === "precheck" ? " before you played" : " after a crash"}</div></div><div class="ver">${esc(timeAgo(c.at || c.time || ""))}</div></div>`).join("")
      : `<p class="h-empty">Nothing's needed fixing lately. ModHub checks your mods whenever they change.</p>`);
  renderHomeWatch(); renderHomeLive();
  $("#homePop").classList.toggle("hidden", !(S.features || []).includes("popular"));
  $("#storageCard").classList.toggle("hidden", !(S.features || []).includes("storage"));
  if ((S.features || []).includes("popular")) renderHomePop();
  // picks
  renderHomePicks();
  $("#homeCheck") && ($("#homeCheck").onclick = checkModUpdates);
  $("#homeUpdAll") && ($("#homeUpdAll").onclick = () => applyModUpdates());
  $("#homeUpdSee") && ($("#homeUpdSee").onclick = openModUpdates);
  // look for updates when they're old
  if (inst.length && !modCheckRunning && (!mu || Date.now() - Date.parse(mu.at) > 6 * 3600e3) && !renderHome.asked) { renderHome.asked = true; checkModUpdates(true); }
}
async function renderHomePicks() {
  const box = $("#homePicks"); if (!box) return;
  const v = (S.last || {}).version || ((S.versions || []).find(x => x.type === "release") || {}).v || "", ld = (S.last || {}).loader || S.loader || "fabric";
  const head = `<div class="hc-h"><div class="grow"><h3>Worth a look</h3><small>${v ? `Picked for Minecraft ${esc(v)} and the mods you have` : ""}</small></div><button class="btn quiet sm" data-go="discover">Discover</button></div>`;
  if (!S.favorites.length) { box.innerHTML = head + `<p class="h-empty">Add a few mods to your library and ModHub suggests ones that go with them.</p>`; return; }
  const key = v + "|" + ld + "|" + S.favorites.length;
  if (homePicks && homePicksFor === key) return paint();
  box.innerHTML = head + `<div class="hpicks">${Array.from({length: 4}, () => `<div class="dskel" style="height:60px"></div>`).join("")}</div>`;
  try { const d = await api("/api/discover", {kind: "mod", version: v, loader: ld}); homePicks = (d.picks && d.picks.length ? d.picks : d.popular || []).filter(m => !isFav(m)).slice(0, 6); homePicksFor = key; }
  catch (e) { box.innerHTML = head + `<p class="h-empty">Couldn't load suggestions right now.</p>`; return; }
  paint();
  function paint() {
    box.innerHTML = head + (homePicks.length ? `<div class="hpicks">${homePicks.map((m, i) => `<button class="hpick" data-hp="${i}">${ico(m)}<div class="body"><div class="t">${esc(m.name)}</div><div class="s">${esc(m.why || m.desc || "")}</div></div></button>`).join("")}</div>` : `<p class="h-empty">You've already got the popular ones. Nice.</p>`);
    $$("#homePicks [data-hp]").forEach(b => b.onclick = () => openModPage(homePicks[+b.dataset.hp]));
  }
}
async function checkModUpdates(quiet) {
  if (modCheckRunning) return;
  modCheckRunning = true; renderHome();
  try {
    const r = await follow((await api("/api/mods/updates")).job);
    S.mod_updates = r;
    if (quiet !== true) toast(r.items.length ? `${plural(r.items.length, "update", "updates")} waiting` : "Everything's up to date");
  } catch (e) { if (quiet !== true) toast(e.message); }
  modCheckRunning = false; renderHome();
}
function openModUpdates() {
  const ups = (S.mod_updates || {}).items || [];
  const by = {}; ups.forEach(x => (by[x.instance] = by[x.instance] || []).push(x));
  $("#updMBody").innerHTML = `<h2 id="updMTitle">Mod updates</h2><p class="lede">${plural(ups.length, "newer version", "newer versions")} across ${plural(Object.keys(by).length, "instance", "instances")}. Open one to see what changed.</p>`
    + Object.entries(by).map(([iid, list]) => `<div class="um-inst"><h4>${esc(list[0].instance_name)}<small>Minecraft ${esc(list[0].version)}</small><button class="btn sm" data-umi="${esc(iid)}">Update</button></h4>`
      + list.map(x => `<details class="um-mod"><summary>${ico(x)}<span class="t">${esc(x.name)}</span><span class="ver">${esc(x.from)} &rarr; <b>${esc(x.to)}</b></span></summary><div class="um-log">${x.changelog ? esc(x.changelog.replace(/!\[[^\]]*\]\([^)]*\)/g, "").replace(/[#*`]/g, "").trim()) : "No changelog for this version."}</div></details>`).join("") + `</div>`).join("")
    + `<div class="foot"><button class="btn quiet" data-close>Close</button><button class="btn go" id="umAll">Update all</button></div>`;
  openModal("#updModal");
  $("#umAll").onclick = () => { closeModals(); applyModUpdates(); };
  $$("#updMBody [data-umi]").forEach(b => b.onclick = () => { closeModals(); applyModUpdates([b.dataset.umi]); });
}
async function applyModUpdates(ids) {
  toast("Updating your mods...");
  try {
    const r = await follow((await api("/api/mods/updates/apply", ids ? {instances: ids} : {})).job);
    const n = (r.summary || []).reduce((a, x) => a + ((x.updates || []).length), 0), bad = (r.summary || []).filter(x => x.error);
    S = await api("/api/state"); renderAll();
    toast(bad.length ? `${bad[0].name}: ${bad[0].error}` : `Updated ${plural(n, "mod", "mods")}. Restart Minecraft to use them.`);
  } catch (e) { toast(e.message); }
}
$("#homeShare").onclick = () => openShare("give");
$("#libShare").onclick = () => openShare("give");

/* ---------- 4.0: sharing ---------- */
function openShare(tab) {
  $("#shareLo").innerHTML = (S.loadouts || []).map(l => `<option value="${esc(l.id)}" ${l.id === S.active_loadout ? "selected" : ""}>${esc(l.name)}</option>`).join("");
  const vs = (S.versions || []).filter(v => v.type === "release").slice(0, 40).map(v => v.v);
  $("#shareVer").innerHTML = vs.map(v => `<option>${esc(v)}</option>`).join("");
  if ((S.last || {}).version && vs.includes(S.last.version)) $("#shareVer").value = S.last.version;
  $("#shareLoader").value = (S.last || {}).loader || S.loader || "fabric";
  $("#shareSaved").textContent = ""; $("#sharePrev").innerHTML = ""; $("#shareIn").value = "";
  $("#clipSet").checked = S.clip_detect !== false;
  shareTab(tab || "give"); openModal("#shareModal"); settle();
  if ((tab || "give") === "give") loadShareCode();
}
function shareTab(t) {
  $$("[data-stab]").forEach(b => { b.classList.toggle("on", b.dataset.stab === t); b.setAttribute("aria-selected", b.dataset.stab === t); });
  $("#shareGive").classList.toggle("hidden", t !== "give"); $("#shareGet").classList.toggle("hidden", t !== "get"); settle();
}
$$("[data-stab]").forEach(b => b.onclick = () => { shareTab(b.dataset.stab); if (b.dataset.stab === "give") loadShareCode(); });
const PACK_PAGE = "https://modhub-mc.github.io/pack/";
function packLink(code) { return PACK_PAGE + "#" + code; }
async function loadShareCode() {
  $("#shareCode").value = ""; $("#shareLink").value = ""; $("#shareNote").textContent = "";
  try {
    const r = await api("/api/share/code", {loadout: $("#shareLo").value});
    $("#shareCode").value = r.code; $("#shareLink").value = packLink(r.code); renderLiveBox();
    $("#shareNote").textContent = `${plural(r.count, "mod", "mods")} from ${r.name}.` + (r.own ? ` ${plural(r.own, "file you added yourself isn't", "files you added yourself aren't")} included. Share a .mrpack to bring them along.` : "");
  } catch (e) { $("#shareNote").textContent = e.message; renderLiveBox(); }
}
$("#shareLo").onchange = loadShareCode;
function renderLiveBox() {
  const box = $("#liveBox"); if (!box) return;
  const lid = $("#shareLo").value, h = (S.live_packs || []).find(l => l.loadout === lid && l.role === "host");
  if (!S.live_enabled && !h) { box.innerHTML = ""; return; }
  box.innerHTML = h
    ? `<div class="live-on"><div class="grow"><b><span class="live-dot"></span>Live</b><p class="help">Friends who open this code get your changes as you make them.</p>
        <div class="share-code"><input readonly value="${esc(packLink(h.code))}" aria-label="Live link"><button class="btn go" id="liveCopy">Copy link</button></div></div>
        <button class="btn quiet sm" id="liveStop">Stop sharing live</button></div>`
    : `<div class="live-off"><div class="grow"><b>Keep it live</b><p class="help">Get a short code that stays in sync: when you add or remove mods here, your friends' ModHub offers them the update.</p></div>
        <button class="btn" id="liveStart">Make it live</button></div>`;
  if ($("#liveCopy")) $("#liveCopy").onclick = () => copyText(packLink(h.code), "Live link copied");
  if ($("#liveStop")) $("#liveStop").onclick = async e => { if (!confirmInline(e.currentTarget, "Sure? Click again")) return; try { S = await api("/api/share/live/stop", {loadout: lid}); renderLiveBox(); renderHomeLive(); } catch (err) { toast(err.message); } };
  if ($("#liveStart")) $("#liveStart").onclick = async e => {
    const b = e.currentTarget; b.disabled = true; b.innerHTML = `<span class="spin"></span> Making it live`;
    try { const r = await api("/api/share/live/start", {loadout: lid}); const {code, name, ...st} = r; S = st; renderLiveBox(); renderHomeLive(); toast(`${name} is live`); }
    catch (err) { toast(err.message); b.disabled = false; b.textContent = "Make it live"; }
  };
}
$("#shareCopy").onclick = async () => { const t = $("#shareCode").value; if (!t) return; try { await navigator.clipboard.writeText(t); } catch (e) { $("#shareCode").select(); document.execCommand("copy"); } toast("Share code copied"); };
function savedLine(r) {
  $("#shareSaved").innerHTML = `Saved <b>${esc(r.file)}</b> in your ${esc(r.where)} folder. <button class="linkbtn" id="shareShow">Show it</button>`;
  $("#shareShow").onclick = () => api("/api/open", {path: r.path}).catch(e => toast(e.message));
}
$("#shareFile").onclick = async () => { try { savedLine(await api("/api/share/file", {loadout: $("#shareLo").value})); } catch (e) { toast(e.message); } };
$("#shareMr").onclick = async () => {
  const b = $("#shareMr"); b.disabled = true; $("#shareSaved").innerHTML = `<span class="spin"></span> Making the modpack...`;
  try {
    const r = await follow((await api("/api/share/mrpack", {loadout: $("#shareLo").value, version: $("#shareVer").value, loader: $("#shareLoader").value})).job);
    savedLine(r);
    if ((r.left_out || []).length) $("#shareSaved").insertAdjacentHTML("beforeend", `<br>Left out because they aren't out for ${esc($("#shareVer").value)} yet: ${r.left_out.map(x => esc(x.name)).join(", ")}.`);
  } catch (e) { $("#shareSaved").textContent = e.message; }
  b.disabled = false;
};
$("#shareOpen").onclick = async () => {
  const code = $("#shareIn").value.trim(); if (!code) return $("#shareIn").focus();
  $("#sharePrev").innerHTML = `<p class="help"><span class="spin"></span> Looking up the mods...</p>`;
  try { showSharePreview(await api("/api/share/preview", {code})); } catch (e) { $("#sharePrev").innerHTML = `<p class="help" style="color:var(--missing)">${esc(e.message)}</p>`; }
};
$("#sharePick").onclick = () => $("#shareFileIn").click();
$("#shareFileIn").onchange = async e => {
  const file = e.target.files[0]; e.target.value = ""; if (!file) return;
  $("#sharePrev").innerHTML = `<p class="help"><span class="spin"></span> Reading ${esc(file.name)}...</p>`;
  try {
    const r = await fetch("/api/local/upload", {method: "POST", headers: {"X-Token": T, "X-Filename": encodeURIComponent(file.name)}, body: file});
    const j = await r.json().catch(() => ({error: r.statusText}));
    if (!r.ok) throw new Error(j.error || r.statusText);
    if (!j.share) throw new Error("That file isn't a shared modpack.");
    showSharePreview(j.share);
  } catch (err) { $("#sharePrev").innerHTML = `<p class="help" style="color:var(--missing)">${esc(err.message)}</p>`; }
};
function showSharePreview(p) {
  const active = (S.loadouts || []).find(l => l.id === S.active_loadout) || {name: "your library"};
  const n = p.items.length + (p.own || []).length;
  $("#sharePrev").innerHTML = `<h4 class="share-h">${esc(p.name)}</h4><p class="help">${plural(n, "item", "items")}${p.missing ? `. ${plural(p.missing, "mod couldn't", "mods couldn't")} be found on Modrinth and won't be added` : ""}.</p>
    <div class="sp-list">${p.items.map(m => `<div class="hrow">${ico(m)}<div class="body"><div class="t">${esc(m.name)}</div></div></div>`).join("")}${(p.own || []).map(f => `<div class="hrow"><div class="ico">+</div><div class="body"><div class="t">${esc(f)}</div><div class="s">Included file</div></div></div>`).join("")}</div>
    ${p.live ? `<div class="live-note"><span class="live-dot"></span><span><b>This is a live pack.</b> When your friend changes it, ModHub offers you the update. To follow it, add it as a new loadout.</span></div>` : ""}
    <div class="sp-mode"><label class="check"><input type="radio" name="spMode" value="new" checked> Add as a new loadout called <input id="spName" value="${esc(p.name)}" maxlength="40" style="margin-left:6px;width:200px"></label>
    <label class="check"><input type="radio" name="spMode" value="add"> Add to ${esc(active.name)}</label></div>
    <div class="actions"><button class="btn go" id="spGo">Add to ModHub</button></div>`;
  $("#spGo").onclick = async () => {
    try {
      const mode = ($("input[name=spMode]:checked") || {}).value || "new";
      const r = await api("/api/share/import", {token: p.token, mode, name: $("#spName").value.trim()});
      const {added, own, loadout, ...st} = r; S = st; renderAll(); closeModals(); go("library");
      toast(`Added ${plural(added + own, "item", "items")} to ${loadout}` + (r.following ? ". You're following it." : ""));
    } catch (e) { toast(e.message); }
  };
}


/* ---------- announcements (everyone) ---------- */
function renderNotice(n, preview) {
  n = n || (S && S.notice);
  const box = $("#noticeBox"); if (!box) return;
  if (!n || !n.text) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="notice ${preview ? "preview" : ""}" role="status"><span class="ni"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/></svg></span>
    <div class="grow">${esc(n.text)}${preview ? ` <b style="color:var(--muted)">(preview, only you can see this)</b>` : ""}</div>
    ${safeUrl(n.link) ? `<a class="btn sm" href="${esc(n.link)}" target="_blank" rel="noopener">${esc((n.label || "").trim() || "Learn more")}</a>` : ""}<button class="btn sm quiet" id="noticeX">${preview ? "Close preview" : "Dismiss"}</button></div>`;
  $("#noticeX").onclick = async () => { if (!preview) { await api("/api/notice/dismiss").catch(() => {}); S.notice = null; } renderNotice(); };
}

/* ---------- developer options ---------- */
const DEV_ICONS = {
  stats: '<path d="M4 19V10M10 19V5M16 19v-8M22 19H2"/>',
  downloads: '<path d="M12 3v12m0 0l-5-5m5 5l5-5M4 20h16"/>',
  beta: '<path d="M9 3h6M10 3v6L4.5 18a2 2 0 0 0 1.7 3h11.6a2 2 0 0 0 1.7-3L14 9V3"/><path d="M7 14h10"/>',
  versions: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 8v4l3 2"/>',
  previews: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  announce: '<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 6a9 9 0 0 1 0 12"/>',
  debug: '<path d="M8 9l-4 3 4 3M16 9l4 3-4 3M13.5 6l-3 12"/>'};
const DEV_INFO = {
  stats: ["Download stats", "Totals from GitHub", "Total downloads across every release, and for the newest one."],
  downloads: ["Downloads", "By platform", "A table of Windows, Mac and Linux downloads for each version."],
  beta: ["Beta channel", "Test versions first", "Your copy gets test versions from the beta branch before everyone else."],
  versions: ["Version picker", "Any past version", "Install any earlier version of ModHub, then go back to normal updates when you're done."],
  previews: ["Previews", "See what players see", "Show What's new, a fix banner and other screens on your screen only. Nothing changes for players."],
  announce: ["Announcements", "Message everyone", "Post a short message at the top of everyone's ModHub. Each person can dismiss it."],
  debug: ["Debug tools", "Log, settings, caches", "Show the log and settings file, clear caches and replay first-run screens."]};
const DEV_LABELS = Object.fromEntries(Object.entries(DEV_INFO).map(([k, v]) => [k, v[0]]));
const devSvg = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${DEV_ICONS[k]}</svg>`;
let devTimer = null;
function renderDev() {
  const card = $("#devCard"); if (!card || !S) return;
  card.classList.toggle("hidden", !S.dev_mode);
  clearInterval(devTimer);
  renderNotice();
  if (!S.dev_mode) return;
  const f = S.dev_features || {};
  $("#devSwitches").innerHTML = Object.entries(DEV_INFO).map(([k, [name, sub, tip]]) =>
    `<label class="dev-tile ${f[k] ? "on" : ""}" data-tip="${esc(name)}" data-tip-d="${esc(tip)}${f[k] ? " On." : " Off."} Click to switch it ${f[k] ? "off" : "on"}."><span class="di">${devSvg(k)}</span><span class="dn">${esc(name)}<small>${esc(sub)}</small></span><input type="checkbox" data-devf="${k}" ${f[k] ? "checked" : ""} aria-label="${esc(name)}: ${esc(tip)}"></label>`).join("");
  $$("#devSwitches [data-devf]").forEach(c => c.onchange = async () => {
    try { S.dev_features = (await api("/api/dev/features", {set: {[c.dataset.devf]: c.checked}})).dev_features; renderDev();
      if (c.dataset.devf === "beta") toast(c.checked ? "Beta channel on. ModHub now gets test versions from the beta branch." : "Beta channel off. Back to public updates."); }
    catch (e) { toast(e.message); }
  });
  const sec = (k, title, inner) => f[k] ? `<div class="dev-sec" id="dev-${k}"><h4><span class="si">${devSvg(k)}</span>${title}</h4>${inner}</div>` : "";
  const versions = (S.changelog || []).map(e => e.version);
  $("#devBody").innerHTML =
    sec("stats", "Downloads", `<div class="dev-stats"><div><span class="dev-n" id="devDl">-</span><span class="dev-l">downloads, all versions</span></div><div><span class="dev-n" id="devLatest">-</span><span class="dev-l" id="devLatestL">downloads of the newest version</span></div></div><p class="help" id="devNote"></p>`)
    + sec("downloads", "Downloads by platform", `<div id="devDls"><p class="help"><span class="spin"></span> Loading...</p></div>`)
    + sec("beta", "Beta channel", `<p class="help">Your copy checks the <b>beta</b> branch on GitHub for test versions, so you get them before anyone else. ${S.update_last_check ? `Last check: ${esc(S.update_last_check.status === "error" ? "didn't work (" + S.update_last_check.message + ")" : S.update_last_check.status === "downloaded" ? "downloaded " + S.update_last_check.version : "up to date")}.` : ""}</p><div class="dev-row"><button class="btn" id="devBetaCheck">Check the beta branch now</button></div>`)
    + sec("versions", "Version picker", `<p class="help">Install any version of ModHub. ModHub restarts on it.${S.pinned ? " <b>You're on a version you picked</b>, so the ModHub app won't swap it for its own." : ""}</p><div class="dev-row"><select id="devVerSel"><option>Loading...</option></select><button class="btn go" id="devVerGo">Install</button>${S.pinned ? `<button class="btn quiet" id="devUnpin">Back to normal updates</button>` : ""}</div><p class="help" id="devVerNote"></p>`)
    + sec("previews", "Previews", `<p class="help">See what players see. These only show on your screen and change nothing.</p><div class="dev-row"><select id="devPvVer">${versions.map(v => `<option>${esc(v)}</option>`).join("")}</select><button class="btn" id="pvWn">What's new</button><button class="btn" id="pvFix">Fix banner</button><button class="btn" id="pvMc">New Minecraft version</button><button class="btn" id="pvUpd">Mod updates</button><button class="btn" id="pvNotice">Announcement</button></div>`)
    + sec("announce", "Announcement", `<p class="help">Shows at the top of everyone's ModHub within about 30 minutes, until they dismiss it.${S.notice ? ` Live now: "${esc(S.notice.text)}"` : ""}</p>
       <div class="dev-form"><textarea id="anText" rows="2" maxlength="280" placeholder="Minecraft 26.5 support is coming this week!"></textarea>
       <div class="dev-row"><input id="anLink" placeholder="Link (optional, https://...)" style="flex:1"><input id="anLabel" placeholder="Button text: Learn more" maxlength="30" style="flex:0 1 190px" title="What the link's button says"><label class="help" style="margin:0">Hide after <input type="date" id="anUntil"></label></div>
       ${S.dev_has_token ? `<p class="help" style="margin:0">GitHub access is set up. <button class="linkbtn" id="anTokChange">Change token</button></p><input id="anToken" type="password" class="hidden" placeholder="New GitHub token">` : `<input id="anToken" type="password" placeholder="GitHub access token (needed once)">`}
       <div class="dev-row"><button class="btn" id="anPreview">Preview here</button><button class="btn go" id="anPublish">Publish to everyone</button>${S.notice ? `<button class="btn quiet" id="anRemove">Remove the live one</button>` : ""}</div><p class="help" id="anOut"></p></div>`)
    + (Object.values(f).some(Boolean) ? "" : `<div class="dev-empty">Every option is off. Switch one on above.</div>`)
    + sec("debug", "Debug tools", `<div class="dev-row"><button class="btn" data-dbg="log">Show log</button><button class="btn" data-dbg="config">Show settings file</button><button class="btn" data-dbg="clear">Clear caches</button><button class="btn" data-dbg="replay">Replay first-run screens</button></div><pre class="dev-out hidden" id="dbgOut"></pre>`);
  wireDev();
}
function wireDev() {
  const f = S.dev_features || {};
  if (f.stats) { loadDev(); devTimer = setInterval(() => { if (!$("#tab-settings").classList.contains("hidden")) loadDev(); }, 60000); }
  if (f.downloads) api("/api/dev/downloads").then(d => {
    const n = x => Number(x).toLocaleString();
    $("#devDls").innerHTML = `<table class="dev-table"><tr><th>Version</th><th>Windows</th><th>Mac</th><th>Linux</th><th>Total</th></tr>`
      + d.versions.map(r => `<tr><td>${esc(r.version)}</td><td>${n(r.windows)}</td><td>${n(r.mac)}</td><td>${n(r.linux)}</td><td>${n(r.windows + r.mac + r.linux)}</td></tr>`).join("")
      + `<tr><th>All versions</th><th>${n(d.total.windows)}</th><th>${n(d.total.mac)}</th><th>${n(d.total.linux)}</th><th>${n(d.all)}</th></tr></table>`;
  }).catch(e => { $("#devDls").innerHTML = `<p class="help">${esc(e.message)}</p>`; });
  if ($("#devBetaCheck")) $("#devBetaCheck").onclick = async () => { try { const r = await api("/api/update/check"); S.update = r.update; if (r.update_last_check) S.update_last_check = r.update_last_check; renderUpdateBits(); renderDev(); toast(r.update ? `ModHub ${r.update.version} is ready to install` : "No newer version on the beta branch"); } catch (e) { toast(e.message); } };
  if (f.versions) api("/api/dev/versions").then(d => {
    $("#devVerSel").innerHTML = d.versions.map(v => `<option value="${esc(v.sha)}" data-v="${esc(v.version)}" ${v.version === d.current ? "selected" : ""}>ModHub ${esc(v.version)}${v.version === d.current ? " (current)" : ""}, ${esc(v.date)}</option>`).join("");
  }).catch(e => { $("#devVerNote").textContent = e.message; });
  if ($("#devVerGo")) $("#devVerGo").onclick = async () => {
    const o = $("#devVerSel").selectedOptions[0]; if (!o || !o.value) return;
    if (!(await askConfirm("ModHub restarts on it.", {title: `Install ModHub ${o.dataset.v}?`, ok: "Install"}))) return;
    $("#devVerNote").innerHTML = `<span class="spin"></span> Installing ModHub ${esc(o.dataset.v)}...`;
    try { await follow((await api("/api/dev/versions/install", {sha: o.value, version: o.dataset.v})).job);
      document.body.innerHTML = `<main style="padding:60px"><h1>Switching to ModHub ${esc(o.dataset.v)}</h1><p class="lede">ModHub reopens in a moment. You can close this window.</p></main>`;
      setTimeout(() => window.close(), 2000);
    } catch (e) { $("#devVerNote").textContent = e.message; }
  };
  if ($("#devUnpin")) $("#devUnpin").onclick = async () => { await api("/api/dev/versions/unpin"); S.pinned = false; await api("/api/update/check").catch(() => {}); toast("Back to normal updates. The newest version installs next time you open ModHub."); renderDev(); };
  if ($("#pvWn")) {
    $("#pvWn").onclick = () => { const v = $("#devPvVer").value, i = (S.changelog || []).findIndex(e => e.version === v), prev = (S.changelog[i + 1] || {}).version || v; showJustUpdated({from: prev, to: v}); };
    $("#pvFix").onclick = () => { S.crashes = (S.crashes || []).concat([{id: "preview", install_id: "preview", kind: "precheck", instance: "Preview instance", at: new Date().toISOString(), file: "", autofix: {status: "fixed", fixed: ["Turned off the extra copy of Sodium, kept sodium-26.4.jar.", "Added Fabric API."], still: []}}]); renderCrashes(); go("home"); window.scrollTo(0, 0); setTimeout(() => { S.crashes = S.crashes.filter(c => c.id !== "preview"); }, 100); };
    $("#pvMc").onclick = () => { const was = S.new_version; S.new_version = "99.1"; renderNewVersion(); go("home"); window.scrollTo(0, 0); setTimeout(() => { S.new_version = was; }, 100); toast("Showing a pretend Minecraft 99.1. It goes away when you refresh."); };
    $("#pvUpd").onclick = () => { const was = S.mod_updates; S.mod_updates = {at: new Date().toISOString(), items: [{instance: "x", instance_name: "Preview instance", version: "26.4", name: "Sodium", icon: "", from: "0.9.2", to: "0.9.3", changelog: "Fixes a crash in the Nether.\nAbout 15% more FPS in caves."}, {instance: "x", instance_name: "Preview instance", version: "26.4", name: "Iris Shaders", icon: "", from: "1.11.7", to: "1.12.1", changelog: "Better shadows."}]}; go("home"); renderHome(); openModUpdates(); setTimeout(() => { S.mod_updates = was; }, 200); };
    $("#pvNotice").onclick = () => { renderNotice({text: ($("#anText") && $("#anText").value.trim()) || "This is how an announcement looks.", link: ($("#anLink") && $("#anLink").value.trim()) || "", label: ($("#anLabel") && $("#anLabel").value.trim()) || ""}, true); go("home"); window.scrollTo(0, 0); };
  }
  if ($("#anPreview")) {
    $("#anPreview").onclick = () => { const t = $("#anText").value.trim(); if (!t) return $("#anText").focus(); renderNotice({text: t, link: $("#anLink").value.trim(), label: $("#anLabel").value.trim()}, true); window.scrollTo({top: 0, behavior: "smooth"}); };
    if ($("#anTokChange")) $("#anTokChange").onclick = () => $("#anToken").classList.remove("hidden");
    const publish = async (text) => {
      $("#anOut").innerHTML = `<span class="spin"></span> Publishing...`;
      try { const r = await api("/api/dev/notice", {text, link: $("#anLink").value.trim(), label: $("#anLabel").value.trim(), until: $("#anUntil").value, token: $("#anToken").value.trim()});
        S.notice = r.notice; S.dev_has_token = true; renderDev(); toast(text ? "Published. Everyone sees it within about 30 minutes." : "Removed the announcement."); }
      catch (e) { $("#anOut").textContent = e.message; }
    };
    $("#anPublish").onclick = async () => { const t = $("#anText").value.trim(); if (!t) return $("#anText").focus(); if (await askConfirm("It shows at the top of everyone's ModHub within about 30 minutes.", {title: "Publish to everyone?", ok: "Publish"})) publish(t); };
    if ($("#anRemove")) $("#anRemove").onclick = () => publish("");
  }
  $$("[data-dbg]").forEach(b => b.onclick = async () => {
    try { const r = await api("/api/dev/debug", {action: b.dataset.dbg}); const o = $("#dbgOut"); o.textContent = r.text; o.classList.remove("hidden");
      if (b.dataset.dbg === "replay") { try { localStorage.removeItem(SEEN_KEY); } catch (e) {} S = await api("/api/state"); renderAll(); }
    } catch (e) { toast(e.message); }
  });
}
function confirmDanger(msg) { return askConfirm(msg); }
async function loadDev() {
  const num = n => n == null ? "-" : Number(n).toLocaleString();
  if (!$("#devDl")) return;
  try {
    const d = await api("/api/dev/stats");
    $("#devDl").textContent = num(d.downloads);
    $("#devLatest").textContent = d.latest ? num(d.latest.downloads) : "-";
    $("#devLatestL").textContent = d.latest ? `downloads of ${d.latest.tag}` : "downloads of the newest version";
    $("#devNote").textContent = `From GitHub's download counts, across ${d.releases} releases. Updated ${timeAgo(d.at)}.`;
  } catch (e) { if ($("#devNote")) $("#devNote").textContent = e.message; }
}
$("#devLeave").onclick = async () => { await api("/api/dev/leave"); S.dev_mode = false; renderDev(); toast("Left developer mode. Your developer code brings it back, with the same options."); };

/* 4.6 refresh: cursor glow on cards, badge bumps */
(function () {
  const SEL = ".card,.inst,.dcard,.lopt,.live,.results";
  let raf = 0, last = null;
  document.addEventListener("pointermove", e => {
    last = e;
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      const el = last.target.closest && last.target.closest(SEL);
      if (!el) return;
      if (!el.classList.contains("glow")) el.classList.add("glow");
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", (last.clientX - r.left) + "px");
      el.style.setProperty("--my", (last.clientY - r.top) + "px");
    });
  }, {passive: true});
  const seen = new WeakMap();
  new MutationObserver(list => list.forEach(m => {
    const el = m.target.nodeType === 1 ? m.target : m.target.parentElement;
    if (!el || !el.classList || !el.classList.contains("n")) return;
    const v = el.textContent;
    if (seen.has(el) && seen.get(el) !== v && v) { el.classList.remove("bump"); void el.offsetWidth; el.classList.add("bump"); }
    seen.set(el, v);
  })).observe(document.querySelector(".side") || document.body, {subtree: true, childList: true, characterData: true});
})();
</script>
</body>
</html>
'''

if __name__ == "__main__":
    main()
