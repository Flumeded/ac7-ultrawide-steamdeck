# Ace Combat 7 Resolution Fix for the Steam Deck and Linux

This mod adapts Ace Combat 7 (AC7) to work seamlessly with Steam Deck resolutions. This fork provides configuration automation, making installation and setup as easy as possible.

It enables you to patch the game without needing a mouse, keyboard, or Windows.

It will also work with any regular Linux installation.  
Just make sure [protontriks](https://github.com/Matoking/protontricks) is installed.
Required resolution will be retrieved automatically during installation.

For more details, refer to the [original repository](https://github.com/massimilianodelliubaldini/ac7-ultrawide).  

If you require a more detailed installation guide, please refer to this [steam guide](https://steamcommunity.com/sharedfiles/filedetails/?id=3372732277)

## How to Use

Clone the repository, navigate into the folder, make the script executable, and then run the patch script:

```bash
git clone https://github.com/Flumeded/ac7-ultrawide-steamdeck
cd ac7-ultrawide-steamdeck
chmod +x patch.sh
```
If your Steam folder isn't on the default directory `~/.local/share/Steam`, change `$STEAM_PATH` value in line 6 in `patch.sh` and `cleanup.sh`.

Execute the script:
```bash
./patch.sh
```
When it was executed, it will show you the correct wine path for the `Ace7Game.exe` file. Mine for exemple:
![Wine path for Ace7Game.exe file](.img/path.png)

Just copy that path and, when Steamless window open, paste it on the first input field and then press `Unpack file` button, just like that:
![Steamless application window](.img/steamless.png)

Follow the instructions displayed in the console.

In Steam:
- Right-click on the game → Properties...
- Compatibility → Force the use of a specific Steam Play compatibility tool
- Select Proton 8.0-5
- Start the game 💫
- It will appear not to have changed at all, but it did. Just start any gameplay mode and you will see.
- Enjoy!


Note:
- On my machine, Proton 8.0-5 doesn't work. I used with 9.0-4 instead and worked perfectly.

## What It Does

- Ensures **protontricks** is installed.
- Downloads necessary files for the patch.
- Opens **winecfg** to manually enable hidden files in the file explorer.
- Launches **steamless** for manually patching the AC7 executable.
- Starts a Python script to apply the resolution fix.

## Uninstallation

1. Delete `d3d11.dll` from your game directory.
2. Delete `Ace7Game.exe` from your game directory.
3. Use "Verify integrity of game files" in Steam to re-download the most up-to-date executable.

