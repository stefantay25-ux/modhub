<p align="center">
  <img src=".github/readme/icon.png" width="88" alt="ModHub icon">
</p>

<h1 align="center">ModHub</h1>

<p align="center">
  <b>All your Minecraft mods in one place. Install them into any version, in any launcher.</b><br>
  ModHub moves your mods to new Minecraft versions, fixes mods that don't work together before you play, and keeps everything up to date.
</p>

<p align="center">
  <a href="https://github.com/stefantay25-ux/modhub/releases/latest"><img src="https://img.shields.io/github/v/release/stefantay25-ux/modhub?label=latest&color=e11d48" alt="Latest version"></a>
  <a href="https://github.com/stefantay25-ux/modhub/releases"><img src="https://img.shields.io/github/downloads/stefantay25-ux/modhub/total?color=e11d48" alt="Downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/stefantay25-ux/modhub?color=555" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub.exe"><b>Download for Windows</b></a>
  &nbsp;·&nbsp;
  <a href="#download">Mac and Linux</a>
  &nbsp;·&nbsp;
  <a href="https://modhub-mc.github.io">Website</a>
</p>

<p align="center">
  <img src=".github/readme/library.webp" width="860" alt="ModHub, with a modpack that's ready to play">
</p>

## What it does

### Find mods that go with what you have
Search Modrinth, add mods from CurseForge by dropping in the file, browse what's popular for your version, and get picks that go with the mods you already use.

<img src=".github/readme/discover.webp" width="800" alt="Finding mods in ModHub">

### Install into any launcher
Modpacks of mods, resource packs and shaders, installed into the Minecraft Launcher, Prism, MultiMC, the Modrinth App, CurseForge, Lunar Client, OneClient, NoRisk, Dawn (Feather), LabyMod, ATLauncher, GDLauncher, X Minecraft Launcher, HMCL, the FTB App, SKlauncher, Technic, or any mods folder. Add a mod later and it goes into the same one.

<img src=".github/readme/install.webp" width="800" alt="Installing mods into a launcher">

### Know what works before you install
ModHub shows which mods haven't updated to your Minecraft version yet, so you can wait for them, skip them or swap them. Then it checks the rest work together, and fixes missing or clashing mods by itself.

<img src=".github/readme/fix.webp" width="800" alt="ModHub showing which mods are ready">

### Make it yours
Pick a theme or make your own colour.

<img src=".github/readme/themes.webp" width="800" alt="Choosing a theme in ModHub">

### And more
- Moves your mods to a new Minecraft version, and adds mods the day they come out for it
- Updates every mod in one click
- As many modpacks as you like, each with its own cover
- Changes a mod's settings with switches and sliders
- Shares modpacks with a link
- Keeps itself up to date

## Download

| | |
|---|---|
| Windows 10 and 11 | [ModHub.exe](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub.exe) |
| Mac (Apple chips) | [ModHub-mac.zip](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub-mac.zip) |
| Mac (Intel) | [ModHub-mac-intel.zip](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub-mac-intel.zip) |
| Linux | [ModHub-linux.tar.gz](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub-linux.tar.gz) |

Already have ModHub? It updates to 5.0 by itself.

## Ideas and feedback

Found a bug or have an idea? [Open an issue](https://github.com/stefantay25-ux/modhub/issues). If ModHub saves you time, a ⭐ helps other players find it.

## How it's built

ModHub is a small app written in Rust, in [`app/`](app). Every release is built by [GitHub Actions](.github/workflows/release.yml) from the code in this repository, tested on Windows, Mac and Linux, then scanned by Microsoft Defender and ClamAV before it's published. [`modhub.py`](modhub.py) is the last version of the old Python app, which moves people over to this one. See the [code signing policy](https://modhub-mc.github.io/code-signing/).

## Privacy

ModHub doesn't collect anything about you. It connects to Modrinth for mods, GitHub for its own updates, and the mod loaders' servers for version lists. Details are in the [privacy policy](https://modhub-mc.github.io/privacy/).

## Uninstall

In ModHub, open **Settings**, scroll to the bottom and choose **Remove ModHub**. One button removes everything ModHub added, including the file you downloaded. Your Minecraft instances and mods are left alone.

## Licence

[MIT](LICENSE). Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
