"""Install the AC7 display mod from a Linux Steam library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from resolution_patch import HUD, SUBS, mod_files, patch_exe, resolution

EXE = 'Ace7Game.exe'
BACKUP = '.ac7-ultrawide'
MODS = ('d3d11.dll', 'd3dcompiler_46.dll', 'd3dx.ini', HUD, SUBS)
# The 3Dmigoto 1.3.16 shim conflicts with Proton's DXVK-NVAPI on Steam Deck.
NVAPI = 'nvapi64.dll'
LEGACY_HASH = 'a393a6356923ae125ef24368d298b5401c6c1a1f6371e49382fd4599f7b9155f'
FLATPAK = 'com.github.Matoking.protontricks'
MIGOTO = ('https://github.com/bo3b/3Dmigoto/releases/download/1.3.16/3Dmigoto-1.3.16.zip',
          '1e097eaed99270f2444e3a70eff68194b751f6be19d0edadc40a780074152558')
STEAMLESS = ('https://github.com/atom0s/Steamless/releases/download/v3.1.0.5/'
             'Steamless.v3.1.0.5.-.by.atom0s.zip',
             'e3e2d22e098ff3fb359b2876aa2bed9596f0501e6ff588cbffae90a76d2dc4f5')


def find_game(directory):
    if directory:
        game = directory.expanduser().resolve()
        if not (game / EXE).is_file():
            raise ValueError(f'Missing {game / EXE}')
        return game
    home = Path.home()
    roots = [home / p for p in ('.local/share/Steam', '.steam/steam',
                                '.var/app/com.valvesoftware.Steam/.local/share/Steam')]
    if os.environ.get('STEAM_PATH'):
        roots = [Path(os.environ['STEAM_PATH']).expanduser()]
    libraries = set()
    for root in roots:
        libraries.add(root)
        vdf = root / 'steamapps/libraryfolders.vdf'
        if vdf.is_file():
            libraries.update(Path(p) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text()))
    games = {(lib / 'steamapps/common/ACE COMBAT 7').resolve() for lib in libraries
             if (lib / 'steamapps/common/ACE COMBAT 7' / EXE).is_file()}
    if len(games) != 1:
        raise ValueError(f'Found {len(games)} installations. Specify --game-dir "/path/to/ACE COMBAT 7".')
    return games.pop()


def flatpak_installed():
    return subprocess.run(['flatpak', 'info', FLATPAK], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def launcher(*, auto_install=False):
    if shutil.which('protontricks-launch'):
        return ['protontricks-launch']
    if not shutil.which('flatpak'):
        raise ValueError('Flatpak unavailable. Install Protontricks with your distribution’s '
                         'package manager, then run ./patch.sh again.')
    if not flatpak_installed():
        if not auto_install:
            raise ValueError('Protontricks is missing. Run ./patch.sh to install it from Flathub.')
        print('Installing Protontricks from Flathub…', flush=True)
        result = subprocess.run(['flatpak', 'install', '-y', 'flathub', FLATPAK])
        if result.returncode or not flatpak_installed():
            raise ValueError('Automatic Protontricks installation failed. Install it from Discover '
                             f'or run: flatpak install flathub {FLATPAK}')
    return ['flatpak', 'run', '--command=protontricks-launch', FLATPAK]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(release, path):
    url, expected = release
    print(f'Downloading {path.name}', flush=True)
    subprocess.run(['curl', '-fsSL', '--retry', '2', '--proto', '=https', '--max-time', '180',
                    '-o', path, url], check=True)
    if digest(path) != expected:
        raise ValueError(f'Unexpected SHA-256 for {path.name}. Stopping before extraction.')
    return zipfile.ZipFile(path)


def prepare(stage, exe, runner, aspect):
    with download(MIGOTO, stage / '3Dmigoto.zip') as archive:
        files = mod_files(archive, aspect)
    with download(STEAMLESS, stage / 'Steamless.zip') as archive:
        for name in archive.namelist():
            if name.startswith(('Plugins/', 'Steamless.CLI.exe')):
                archive.extract(name, stage)
    # Wine Mono can resolve the CLI's assemblies before the plugin loader runs.
    for dll in ('Steamless.API.dll', 'SharpDisasm.dll'):
        shutil.copyfile(stage / 'Plugins' / dll, stage / dll)
    shutil.copy2(exe, stage / EXE)
    print('Preparing a temporary copy of Ace7Game.exe…', flush=True)
    result = subprocess.run([*runner, '--appid', '502500', stage / 'Steamless.CLI.exe',
                             'Z:' + str(stage / EXE).replace('/', '\\')],
                            capture_output=True, text=True, errors='replace')
    output = stage / (EXE + '.unpacked.exe')
    if result.returncode or not output.is_file() or output.is_symlink():
        print((result.stdout + result.stderr)[-2500:], file=sys.stderr)
        raise ValueError('No unpacked file produced. Check Protontricks output and the selected Proton version.')
    files[EXE] = patch_exe(output.read_bytes(), aspect)
    return files


def check_paths(game):
    for name in (EXE, BACKUP, NVAPI, 'Mods', 'ShaderFixes', *MODS):
        if (game / name).is_symlink():
            raise ValueError(f'Refusing to modify symlink: {game / name}')


def install(game, stage, files, original):
    # Install the EXE last. No existing mod files may be overwritten.
    check_paths(game)
    backup = game / BACKUP
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    for name, data in files.items():
        target = stage / 'new' / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(data)
        if digest(target) != hashes[name]:
            raise ValueError(f'Verification failed: {name}')
    shutil.copymode(game / EXE, stage / 'new' / EXE)
    saved = stage / 'original'
    saved.mkdir()
    shutil.copy2(game / EXE, saved / EXE)
    if digest(saved / EXE) != original:
        raise ValueError('Game changed during installation. Please retry.')
    (saved / 'manifest.json').write_text(json.dumps({'original': original, 'installed': hashes}))
    saved.rename(backup)
    linked = []
    try:
        for name in files.keys() - {EXE}:
            target = game / name
            target.parent.mkdir(exist_ok=True)
            os.link(stage / 'new' / name, target)
            linked.append(target)
        if digest(game / EXE) != original:
            raise ValueError('Game changed during installation.')
        os.replace(stage / 'new' / EXE, game / EXE)
    except BaseException:
        if digest(game / EXE) == original:
            for path in linked:
                path.unlink()
            backup.rename(saved)
        raise


def fix_legacy(game):
    dll = game / NVAPI
    if not dll.is_file() or digest(dll) != LEGACY_HASH:
        raise ValueError('No known 3Dmigoto 1.3.16 nvapi64.dll found. Nothing changed.')
    if not all((game / name).is_file() for name in ('d3d11.dll', 'd3dx.ini', HUD, SUBS)):
        raise ValueError('Incomplete legacy installation. Nothing changed.')
    disabled = game / (NVAPI + '.disabled')
    os.link(dll, disabled)  # Fail if a previous backup already exists.
    dll.unlink()
    print(f'Disabled {dll.name}. Restore by renaming {disabled.name} back. EXE unchanged.')


def read_manifest(game):
    check_paths(game)
    backup = game / BACKUP
    if not backup.is_dir():
        raise ValueError('No backup from this installer. See README for legacy installs.')
    if any((backup / name).is_symlink() for name in (EXE, 'manifest.json')):
        raise ValueError('Unexpected symlink in backup.')
    manifest = json.loads((backup / 'manifest.json').read_text())
    if digest(backup / EXE) != manifest['original']:
        raise ValueError('Backup checksum failed. Use Steam verification.')
    return manifest


def verify(game):
    manifest = read_manifest(game)
    for name in (EXE, *MODS):
        if digest(game / name) != manifest['installed'][name]:
            raise ValueError(f'Checksum mismatch: {name}')
    if (game / NVAPI).exists():
        raise ValueError('Unexpected nvapi64.dll in the game directory.')
    print('Installed files and original EXE backup match their checksums.')


def uninstall(game):
    manifest = read_manifest(game)
    backup = game / BACKUP
    current = digest(game / EXE)
    if current not in (manifest['original'], manifest['installed'][EXE]):
        raise ValueError('Game EXE changed since installation. Will not overwrite it.')
    for name in MODS:
        target = game / name
        if target.exists() and digest(target) != manifest['installed'][name]:
            raise ValueError(f'{name} changed. Move it aside before uninstalling.')
    for name in MODS:
        (game / name).unlink(missing_ok=True)
    os.replace(backup / EXE, game / EXE)
    (backup / 'manifest.json').unlink()
    backup.rmdir()
    print('Original Ace7Game.exe restored. Mod removed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path)
    parser.add_argument('--resolution', metavar='WIDTHxHEIGHT')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Check prerequisites without changing files')
    mode.add_argument('--uninstall', action='store_true')
    mode.add_argument('--verify', action='store_true', help='Verify installed files and backup')
    mode.add_argument('--fix-nvapi', action='store_true', help='Disable the legacy 3Dmigoto NVAPI shim')
    args = parser.parse_args()
    game = find_game(args.game_dir)
    print(f'Game: {game}', flush=True)
    check_paths(game)
    if args.verify:
        return verify(game)
    if shutil.which('pgrep') and subprocess.run(
            ['pgrep', '-ix', r'Ace7Game\.exe'], stdout=subprocess.DEVNULL
    ).returncode == 0:
        raise ValueError('Close AC7 before continuing.')
    if args.uninstall:
        return uninstall(game)
    if args.fix_nvapi:
        return fix_legacy(game)
    if (game / NVAPI).exists():
        raise ValueError('Existing nvapi64.dll. For a legacy install try ./patch.sh --fix-nvapi.')
    if (game / BACKUP).exists():
        raise ValueError('Already installed or interrupted. Run ./cleanup.sh before reinstalling.')
    for name in MODS:
        if (game / name).exists():
            raise ValueError(f'Existing mod file: {name}. See README for migration.')
    if not (game.parent.parent / 'compatdata/502500/pfx/drive_c').is_dir():
        raise ValueError('Missing Proton prefix. Launch the game once and close it.')
    if not shutil.which('curl'):
        raise ValueError('Missing curl.')
    width, height = resolution(args.resolution)
    runner = launcher(auto_install=not args.check)
    print(f'Resolution: {width}x{height}. Launcher: {" ".join(runner)}')
    if args.check:
        return
    print('For offline single-player only. Close the game before installing.', flush=True)
    original = digest(game / EXE)
    with tempfile.TemporaryDirectory(prefix='ac7-stage-', dir=game) as temp:
        stage = Path(temp)
        files = prepare(stage, game / EXE, runner, width / height)
        install(game, stage, files, original)
    verify(game)
    print(f'Installed and verified. Original saved in {game / BACKUP}. Run ./cleanup.sh to restore.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as err:
        sys.exit(f'Error: {err}')
