"""Build AC7 display changes in memory. Never write to the live install here."""

import math
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HUD = 'Mods/hudtextfix.ini'
SUBS = 'ShaderFixes/da86a094e768f000-vs_replace.txt'
BARS = bytes.fromhex('48 81 EC D0 00 00 00 F6 41 2C 01')
FOV = bytes.fromhex('35 FA 0E 3C D8 F5')


def resolution(value=None):
    if value is None:
        release = Path('/etc/os-release')
        if release.exists() and 'SteamOS' in release.read_text():
            # The built-in Deck display can report portrait dimensions.
            return 1280, 800
        try:
            displays = subprocess.check_output(['xrandr', '--query'], text=True)
        except (OSError, subprocess.CalledProcessError):
            displays = ''
        modes = re.findall(r' connected (primary )?(\d+x\d+)[+-]', displays)
        value = next((m for primary, m in modes if primary), None)
        if not value and len(modes) == 1:
            value = modes[0][1]
    if not value or not re.fullmatch(r'[1-9]\d{1,4}x[1-9]\d{1,4}', value):
        raise ValueError('Specify the game resolution, e.g. --resolution 1280x800.')
    width, height = map(int, value.split('x'))
    if width / height < 1.6:
        raise ValueError('The FOV calculation requires 16:10 or wider. Check --resolution.')
    return width, height


def replace_once(data, old, new, name):
    count = data.count(old)
    if count != 1:
        raise ValueError(f'{name}: expected one match, found {count}. '
                         'Check the game build and restore original files before retrying.')
    return data.replace(old, new, 1)


def patch_exe(data, aspect):
    # Preserve vertical FOV. The original mod calibrated this linear approximation
    # at 90 and 106.7 degrees. Only the first three bytes encode the value.
    degrees = math.degrees(2 * math.atan(aspect * 9 / 16))
    encoded = round(129591 * degrees - 10681633)
    if not 0 <= encoded <= 0xffffff:
        raise ValueError('FOV is outside the supported range.')
    data = replace_once(data, BARS, BARS[:-1] + b'\x00', 'Black bars')
    return replace_once(data, FOV, encoded.to_bytes(3, 'little') + FOV[3:], 'FOV')


def mod_files(archive, aspect):
    files = {name: archive.read('x64/' + name) for name in
             ('d3d11.dll', 'd3dcompiler_46.dll', 'd3dx.ini')}
    config = replace_once(files['d3dx.ini'], b';include_recursive = Mods',
                          b'include_recursive = Mods', '3Dmigoto Mods')
    files['d3dx.ini'] = replace_once(config, b'hunting=1', b'hunting=0', '3Dmigoto hunting')
    hud = (1920 - aspect * 1080) / 3840
    subs = 1 - (16 / 9) / aspect
    files[HUD] = replace_once((ROOT / HUD).read_bytes(), b'\\nadd ${register}, ${register}, l(-0.0000)',
                              b'\\nadd ${register}, ${register}, l(' + f'{hud:.4f})'.encode(), 'HUD')
    files[SUBS] = replace_once((ROOT / SUBS).read_bytes(), b'o0.x+=0.2558;',
                               f'o0.x+={subs:.4f};'.encode(), 'Subtitles')
    return files
