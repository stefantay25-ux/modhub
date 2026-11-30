# ModHub

Install your Minecraft mods, resource packs and shaders into any version and any launcher. ModHub moves your mods to new Minecraft versions, fixes mods that don't work together before you play, and keeps everything up to date.

Website: **[modhub-mc.github.io](https://modhub-mc.github.io)**

## Download

| | |
|---|---|
| Windows 10 and 11 | [ModHub.exe](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub.exe) |
| Mac (Apple chips) | [ModHub-mac.zip](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub-mac.zip) |
| Mac (Intel) | [ModHub-mac-intel.zip](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub-mac-intel.zip) |
| Linux | [ModHub-linux.tar.gz](https://github.com/stefantay25-ux/modhub/releases/latest/download/ModHub-linux.tar.gz) |

You can also run [`modhub.py`](modhub.py) directly with Python 3.8 or newer. ModHub keeps itself up to date.

## What it does

- One library of mods, installed into the Minecraft Launcher, Prism, Modrinth App, CurseForge, or any mods folder
- Moves your mods to a new Minecraft version, and adds mods the day they come out for it
- Checks your mods before you play and fixes "Incompatible mods found!" by itself
- Updates every mod in one click, and shares modpacks with a link

## How it's built

Every release is built by [GitHub Actions](.github/workflows/build-exe.yml) from the code in this repository, then scanned by Microsoft Defender and ClamAV before it's published. See the [code signing policy](https://modhub-mc.github.io/code-signing/).

## Privacy

ModHub doesn't collect anything about you. It connects to Modrinth for mods, GitHub for its own updates, and the mod loaders' servers for version lists. Details are in the [privacy policy](https://modhub-mc.github.io/privacy/).

## Uninstall

In ModHub, open **Settings**, scroll to the bottom and choose **Remove ModHub**. One button removes everything ModHub added, including the file you downloaded. Your Minecraft instances and mods are left alone.

## Licence

[MIT](LICENSE). Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
