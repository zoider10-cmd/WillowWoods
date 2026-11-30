"""The seed and cosmetics tools write nothing in a game folder whose update was cut short (nx2/make_game.py's .willow-update).

An older launcher (v0.1.10) runs them at Play, and keeps the seed as the save's, before it starts the game, which then refuses
(host/update_mark.h). A newer seed tool writes every older seed again, so a run's items could move, or be placed by new code with
old rules. The real scripts are run as the launchers do, on a folder with nothing but the mark to find: they stop before they
need anything of the game. Without the mark, they go on to what isn't there.

python -I -B tests/test_rando_update_mark.py
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()
