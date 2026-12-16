# Ace Combat 7 Resolution Fix for the Steam Deck and Linux

This mod adapts Ace Combat 7 (AC7) to work with Steam Deck resolutions. This fork automates installation and setup.

You can patch the game directly on the Steam Deck without a mouse, keyboard, or Windows.

It also works on desktop Linux. The installer defaults to **1280×800** on SteamOS and detects your display resolution on other Linux systems using `xrandr`.

For more details, see the [original repository](https://github.com/massimilianodelliubaldini/ac7-ultrawide). The [Steam guide](https://steamcommunity.com/sharedfiles/filedetails/?id=3372732277) covers the older manual setup.

## How to Use

Use this mod for **offline single-player only**. Multiplayer has not been tested.

1. Launch AC7 once through Steam, then close it.
2. In Desktop Mode, open Konsole and download the scripts.

```bash
git clone https://github.com/Flumeded/ac7-ultrawide-steamdeck.git
cd ac7-ultrawide-steamdeck
```

If you already have a clean copy of this repository, run `git pull --ff-only` inside it instead.

### Already patched and getting a fatal error?

```bash
./patch.sh --fix-nvapi
```

Try launching AC7 again. If it works, you're done.

This checks the old mod files and renames 3Dmigoto's known `nvapi64.dll` to `nvapi64.dll.disabled`. It leaves the game executable and Proton settings unchanged.

### Fresh install

The script uses your existing [Protontricks](https://github.com/Matoking/protontricks) installation, preferring the native version over Flatpak. If it's missing, the script installs it from Flathub automatically. On Linux systems without Flatpak, install Protontricks with your package manager first.

```bash
./patch.sh
```

Start the game through Steam 💫

For an external display, use the resolution you play at, for example `./patch.sh --resolution 3440x1440`.

## What It Does

- Finds AC7 in your Steam libraries.
- Downloads and verifies Steamless and 3Dmigoto.
- Backs up the original `Ace7Game.exe` and patches a temporary copy automatically.
- Removes black bars, adjusts the field of view and recenters the HUD.

## Proton Compatibility

AC7 launched on Steam Deck with Proton 8–11 and Experimental. Free Flight was tested at 1280×800 on Proton 9. The installer skips the extra `nvapi64.dll` that caused startup crashes, so you no longer need to force Proton 8.

## Uninstallation

Close the game and run the following command from the repository folder.

```bash
./cleanup.sh
```

This restores the original executable from `.ac7-ultrawide/` and removes the installed mod files.

**Older installations** don't have this backup. Move the old mod files out of the game folder, then use **Steam → Properties → Installed Files → Verify integrity of game files** to restore the original executable.
