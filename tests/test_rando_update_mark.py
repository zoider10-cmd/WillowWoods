"""The seed and cosmetics tools write nothing in a game folder whose update was cut short (nx2/make_game.py's .willow-update).

An older launcher (v0.1.10) runs them at Play, and keeps the seed as the save's, before it starts the game, which then refuses
(host/update_mark.h). A newer seed tool writes every older seed again, so a run's items could move, or be placed by new code with
old rules. The real scripts are run as the launchers do, on a folder with nothing but the mark to find: they stop before they
need anything of the game. Without the mark, they go on to what isn't there.

python -I -B tests/test_rando_update_mark.py
"""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = []
SAYS = "didn't finish"


class Tools(unittest.TestCase):
    def run_tool(self, script, game, *args):
        return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "rando" / script)] + list(args), cwd=game, text=True,
                              capture_output=True, timeout=120, stdin=subprocess.DEVNULL)

    def test_nothing_is_written_with_the_mark_there(self):
        for script, mod in (("rando_seed.py", "rando-seed"), ("rando_cosmetics.py", "cosmetics")):
            for kind in ("file", "folder", "link", None):
                for how in ("romfs", "--game"):
                    if kind == "link" and os.name == "nt":
                        continue
                    with self.subTest(script=script, mark=kind, how=how), tempfile.TemporaryDirectory(prefix="willow-mark-") as tmp:
                        game, elsewhere = Path(tmp) / "a game é", Path(tmp) / "elsewhere" / "romfs"
                        (game / "mods" / mod).mkdir(parents=True)
                        (game / "romfs").mkdir()
                        elsewhere.mkdir(parents=True)
                        (game / "mods" / mod / "stamp.txt").write_text("the player's", encoding="utf-8")
                        (game / "hookshot_options.ini").write_text("rando_on=1\nrando_seed=5\nrando_chests=3\n", encoding="utf-8")
                        mark = game / ".willow-update"
                        if kind:
                            {"file": lambda: mark.write_text("{}"), "folder": mark.mkdir, "link": lambda: mark.symlink_to("nowhere")}[kind]()
                        before = {str(p): p.read_bytes() if p.is_file() else None for p in game.rglob("*")}
                        args = [str(game / "romfs")] if how == "romfs" else [str(elsewhere), "--game", str(game)]
                        for more in ([], ["--if-changed"]):
                            done = self.run_tool(script, tmp, *args, *more)
                            if kind:
                                self.assertNotEqual(0, done.returncode, done.stdout)
                                self.assertIn(SAYS, done.stdout + done.stderr)
                                self.assertNotIn("Traceback", done.stderr)
                                self.assertEqual(before, {str(p): p.read_bytes() if p.is_file() else None for p in game.rglob("*")})
                            else:
                                self.assertNotIn(SAYS, done.stdout + done.stderr)


class SecondLook(unittest.TestCase):
    """a tool that was started before the mark looks again just before it writes, and a first seed whose second go doesn't come
    out (its check rules' lines are only in that one) is never left as a finished one"""

    def test_each_tool_looks_again_just_before_its_first_write(self):
        for script, first in (("rando_seed.py", "    removed = remove_old(mod)\n"), ("rando_cosmetics.py", "    removed = remove_old(mod) + remove_old(model_mod)\n")):
            source = (ROOT / "tools" / "rando" / script).read_text(encoding="utf-8")
            self.assertEqual(1, source.count(first), script)
            self.assertTrue(source[:source.index(first)].endswith("    stop_if_cut_short(game)   # (again: it may have begun since)\n"), script)
            for early in re.findall(r"\n( +)n = 0 if a\.dry_run else remove_old", source):   # (nothing to make: the old one goes)
                at = source.index("\n" + early + "n = 0 if a.dry_run else remove_old")
                self.assertTrue(source[:at + 1].endswith(early + "stop_if_cut_short(game)   # (again: it may have begun since)\n"), script)

    def test_a_first_go_whose_second_fails_is_not_left_as_finished(self):
        spec = importlib.util.spec_from_file_location("rando_seed_mark", ROOT / "tools" / "rando" / "rando_seed.py")
        seed = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(ROOT / "tools" / "rando"))
        try:
            spec.loader.exec_module(seed)
        except ImportError as e:
            self.skipTest("the seed tool needs %s" % e.name)
        for code, stays in ((0, True), (1, False), (None, False)):   # (None: it can't even be started)
            with self.subTest(second_go_exits=code), tempfile.TemporaryDirectory(prefix="willow-mark-") as tmp:
                stamp, spoiler, checks = (Path(tmp) / n for n in ("rando_stamp.txt", "spoiler.txt", "checks.txt"))

                def first():
                    for path in (stamp, spoiler, checks):
                        path.write_text("the gating items", encoding="utf-8")
                    seed.STAMP_PATH, seed.USER_AGAIN = str(stamp), True

                def second(name):
                    if code is None:
                        raise OSError("no memory")
                    return code, [], "stopped", None
                with mock.patch.object(seed, "main", first), mock.patch.object(seed, "go", second), \
                        contextlib.redirect_stdout(io.StringIO()):
                    if code == 0:
                        seed.make()
                    else:
                        with self.assertRaises((SystemExit, OSError)) as stopped:
                            seed.make()
                        self.assertIn("no memory" if code is None else "stopped", str(stopped.exception))
                # (no spoiler without its stamp: that is how a seed from before Major items is known. checks.txt: the next try's)
                self.assertEqual((stays, stays, True), (stamp.exists(), spoiler.exists(), checks.exists()))

    def test_main_says_where_its_stamp_is_before_there_can_be_a_second_go(self):
        source = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
        self.assertEqual(1, source.count("    STAMP_PATH = stamp_path\n"))
        self.assertLess(source.index("    STAMP_PATH = stamp_path\n"), source.index("    USER_AGAIN = not same_seed"))


if __name__ == "__main__":
    unittest.main()
