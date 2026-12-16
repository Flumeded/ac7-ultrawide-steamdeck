"""Offline regression tests for Protontricks discovery and installation."""

import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import install


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.commands = {'curl', 'flatpak'}
        which = patch('install.shutil.which', side_effect=lambda cmd: cmd if cmd in self.commands else None)
        run = patch('install.subprocess.run')
        self.addCleanup(which.stop)
        self.addCleanup(run.stop)
        which.start()
        self.run = run.start()

    def results(self, *codes):
        self.run.side_effect = [CompletedProcess([], code) for code in codes]

    def test_native_preferred(self):
        self.commands.add('protontricks-launch')
        self.assertEqual(install.launcher(auto_install=True), ['protontricks-launch'])
        self.run.assert_not_called()

    def test_existing_flatpak(self):
        self.results(0)
        self.assertEqual(install.launcher(auto_install=True),
                         ['flatpak', 'run', '--command=protontricks-launch', install.FLATPAK])
        self.assertEqual(self.run.call_count, 1)

    def test_install_then_verify(self):
        self.results(1, 0, 0)
        runner = install.launcher(auto_install=True)
        self.assertEqual(runner[-1], install.FLATPAK)
        self.assertEqual([entry.args[0] for entry in self.run.call_args_list], [
            ['flatpak', 'info', install.FLATPAK],
            ['flatpak', 'install', '-y', 'flathub', install.FLATPAK],
            ['flatpak', 'info', install.FLATPAK],
        ])

    def test_no_flatpak(self):
        self.commands.remove('flatpak')
        with self.assertRaisesRegex(ValueError, 'package manager'):
            install.launcher(auto_install=True)
        self.run.assert_not_called()

    def test_install_failure_or_missing_app_after_install(self):
        for codes in [(1, 1), (1, 0, 1)]:
            with self.subTest(codes=codes):
                self.results(*codes)
                with self.assertRaisesRegex(ValueError, 'flatpak install flathub'):
                    install.launcher(auto_install=True)

    def test_check_does_not_install(self):
        with tempfile.TemporaryDirectory() as root:
            library = Path(root)
            game = library / 'common' / 'ACE COMBAT 7'
            game.mkdir(parents=True)
            (game / install.EXE).write_bytes(b'original')
            (library / 'compatdata/502500/pfx/drive_c').mkdir(parents=True)
            self.results(1)
            args = ['install.py', '--check', '--game-dir', str(game), '--resolution', '1280x800']
            with patch.object(sys, 'argv', args), self.assertRaisesRegex(ValueError, 'missing'):
                install.main()
            self.assertEqual(self.run.call_count, 1)
            self.assertEqual(self.run.call_args.args[0], ['flatpak', 'info', install.FLATPAK])
            self.assertEqual(list(game.iterdir()), [game / install.EXE])
            self.assertEqual((game / install.EXE).read_bytes(), b'original')
