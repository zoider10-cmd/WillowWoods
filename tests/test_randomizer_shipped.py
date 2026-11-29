"""Willow Woods is never built without its randomizer. The Linux AppImage's tools (scripts/linux/appimage.sh's own copy, run
into a temporary folder) have it, with its tables, its evfl library and their licences, and a build from tools that lack any
of it stops before it reads the game (nx2/make_game.py). 2026-11-28: appimage.sh left tools/rando out, and make_game.py passed
over a missing randomizer, so every Linux player's build would have ended well, with no randomizer. No game is read.

    python -I -B tests/test_randomizer_shipped.py
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RANDO = "tools/rando/"
NEEDED = ["rando_seed.py", "rando_cosmetics.py", "atlas_ways.json", "ATLAS_NOTICE.txt", "dungeon_rules.json",
          "dungeon_rules_25.json", "overworld_rules.json", "dungeon_keyless.json", "check_rules.txt", "evfl/__init__.py",
          "evfl/LICENSE"]


def package(tools):
    """appimage.sh's own copy of the tools into <tools> (its T), as tests/test_appimage_player_build.py runs it"""
    script = (ROOT / "scripts/linux/appimage.sh").read_text(encoding="utf-8")
    start = script.index("# ---- the tools (the sources")
    end = script.index("# ---- what it starts with", start)
    subprocess.run(["bash", "-u", "-c", script[start:end]], cwd=ROOT, env=dict(os.environ, T=str(tools), VERSION="test"),
                   capture_output=True, text=True)


@unittest.skipUnless(sys.platform.startswith("linux"), "the AppImage is made on Linux")
class FromTheAppImage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="willow-shipped-")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.tools = cls.root / "tools"
        cls.tools.mkdir()
        package(cls.tools)

    def build(self):
        """make_game.py from those tools, with no game to read: what it says first"""
        done = subprocess.run([sys.executable, "-I", "-B", str(self.tools / "nx2/make_game.py"), "--romfs",
                               str(self.root / "no-romfs"), "--exefs", str(self.root / "no-exefs"), "--out",
                               str(self.root / "game"), "--work", str(self.root / "work")],
                              capture_output=True, text=True, timeout=60)
        self.assertNotEqual(0, done.returncode)
        self.assertFalse((self.root / "game").exists(), "nothing is made")
        return done.stdout + done.stderr

    def test_the_appimage_has_the_randomizer(self):
        self.assertTrue((self.tools / "nx2/make_game.py").is_file(), "the copy did not run")
        self.assertEqual([], [name for name in NEEDED if not (self.tools / RANDO / name).is_file()])
        self.assertNotIn("randomizer", self.build(), "a whole one is no reason to stop")

    def test_the_appimage_has_only_the_projects_own_files_of_it(self):
        tracked = subprocess.run(["git", "ls-files", "-z", RANDO], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        shipped = {str(p.relative_to(self.tools)) for p in (self.tools / RANDO).rglob("*") if p.is_file()}
        self.assertEqual(set(tracked.split("\0")) - {""}, shipped)

    def test_a_build_without_any_part_of_it_stops_first(self):
        for name in NEEDED:
            path, aside = self.tools / RANDO / name, self.root / "aside"
            there = path.is_file()
            if there:
                path.rename(aside)
            try:
                with self.subTest(name=name):
                    said = self.build()
                    self.assertIn("randomizer", said)
                    self.assertIn(name, said)
            finally:
                if there:
                    aside.rename(path)


if __name__ == "__main__":
    unittest.main()
