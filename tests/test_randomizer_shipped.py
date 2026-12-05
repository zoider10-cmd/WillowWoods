"""Willow Woods is never built without its randomizer. The Linux AppImage's tools (scripts/linux/appimage.sh's own copy, run
into a temporary folder) have it, with its tables, its evfl library and their licences, and a build from tools that lack any
of it stops before it reads the game (nx2/make_game.py). 2026-11-28: appimage.sh left tools/rando out, and make_game.py passed
over a missing randomizer, so every Linux player's build would have ended well, with no randomizer. No game is read.

    python -I -B tests/test_randomizer_shipped.py
"""
import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nx2"))
import make_game  # noqa: E402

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


class InTheGameFolder(unittest.TestCase):
    """make_game.py's finish: its own copy and swap, cut from main()"""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="willow-shipped-")
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "game"
        self.out.mkdir()
        source = (ROOT / "nx2/make_game.py").read_text(encoding="utf-8")
        start = source.index("    staged += staged_randomizer(out)\n")
        end = source.index("    if staged:\n        note_installed(out, installed, staged)\n", start)
        self.finish = textwrap.dedent(source[start:end]) + "if staged:\n    note_installed(out, installed, staged)\n"

    def run_finish(self, update=None):
        names = dict(vars(make_game), out=str(self.out), game_dir=str(self.out), staged=[], end_stale_games=lambda dirs: [],
                     staged_coop=lambda out: [],   # (co-op's parts, when this checkout has them: tests/test_coop_release.py)
                     a=types.SimpleNamespace(update=update),
                     PHASES=types.SimpleNamespace(part=lambda name: None))
        exec(compile(self.finish, "make_game.py's finish", "exec"), names)

    def files(self):
        return {str(p.relative_to(self.out / "rando")).replace(os.sep, "/"): p.read_bytes()
                for p in (self.out / "rando").rglob("*") if p.is_file() and "__pycache__" not in p.parts}

    def source(self):
        return {n: (ROOT / RANDO / n).read_bytes() for n in make_game.RANDO_FILES}

    def test_a_game_folder_gets_all_of_it_and_it_starts(self):
        self.run_finish()
        self.assertEqual(self.source(), self.files())
        self.run_finish()   # (a second build: nothing has changed)
        self.assertEqual(self.source(), self.files())
        for script in ("rando_seed.py", "rando_cosmetics.py"):
            done = subprocess.run([sys.executable, "-I", "-B", str(self.out / "rando" / script), "--help"],
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(0, done.returncode, done.stderr)
        done = subprocess.run([sys.executable, "-I", "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1])\n"
                               "import evfl, evfl.flowchart, evfl.timeline; print(evfl.__file__)", str(self.out / "rando")],
                              capture_output=True, text=True, timeout=60)
        self.assertIn(str(self.out / "rando" / "evfl"), done.stdout, done.stderr)

    def test_an_update_replaces_the_tools_and_leaves_the_players_files(self):
        self.run_finish()
        (self.out / "rando/rando_seed.py").write_text("old")
        (self.out / "rando/my_check_rules.txt").write_text("mine")
        (self.out / "rando/collected.txt").write_text("run")
        self.assertFalse((self.out / make_game.UPDATE_MARK).exists(), "no game was there yet")
        (self.out / "image.bin").write_text("a game")
        self.run_finish(update=str(self.out))
        # (the mark of an update under way: main() takes it away at its end, tests/test_update_mark.py)
        self.assertTrue((self.out / make_game.UPDATE_MARK).is_file())
        self.assertEqual(dict(self.source(), **{"my_check_rules.txt": b"mine", "collected.txt": b"run"}), self.files())

    def test_a_full_disk_part_way_leaves_the_old_one_whole(self):
        self.run_finish()
        for name in make_game.RANDO_FILES:
            (self.out / "rando" / name).write_text("old " + name)
        real, left = shutil.copy2, [7]

        def full(src, dst):
            left[0] -= 1
            if left[0] < 0:
                raise OSError(errno.ENOSPC, "No space left on device")
            return real(src, dst)
        with mock.patch.object(shutil, "copy2", full), self.assertRaises(OSError):
            self.run_finish()
        self.assertEqual({n: ("old " + n).encode() for n in make_game.RANDO_FILES},
                         {n: data for n, data in self.files().items() if not n.endswith(".new")})
        self.run_finish()
        self.assertEqual(self.source(), self.files(), "the next build puts it right, and no .new is left")

    def test_the_list_has_all_of_evfl_and_the_tables_the_seed_tool_names(self):
        tracked = subprocess.run(["git", "ls-files", "-z", RANDO + "evfl"], cwd=ROOT, capture_output=True, text=True)
        if tracked.returncode == 0 and tracked.stdout:
            self.assertEqual({n[len(RANDO):] for n in tracked.stdout.split("\0") if n},
                             {n for n in make_game.RANDO_FILES if n.startswith("evfl/")})
        seed = (ROOT / RANDO / "rando_seed.py").read_text(encoding="utf-8")
        named = {n for n in re.findall(r'^[A-Z0-9_]+ = "([a-z0-9_]+\.json)"', seed, re.M)}
        self.assertGreaterEqual(len(named), 5)
        self.assertEqual(set(), named - set(make_game.RANDO_FILES))
        self.assertEqual(set(), set(NEEDED) - set(make_game.RANDO_FILES))


if __name__ == "__main__":
    unittest.main()
