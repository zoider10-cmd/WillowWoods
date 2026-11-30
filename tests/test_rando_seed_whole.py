"""A randomizer seed cut short never looks finished (tools/rando/rando_seed.py).

rando_stamp.txt says a seed is finished: with --if-changed, a seed whose stamp is today's is left as it is, and the launchers keep
it as the save's. Stopped part way (a crash, a kill, a full drive, a file another program holds), the tool left:
- the old seed half deleted under its stamp, which went near the end: now the spoiler and the stamp go first
- files that nothing lists any more, under the next seed's stamp: now what has no stamp or no list is cleared before anything is
  made, and with nothing to shuffle
- the first of two goes under the seed's own stamp, without its check rules: now its stamp has another name (FIRST_STAMP), which only the
  second go reads, as it read the stamp before
A spoiler is never there without a stamp (that is how a seed from before Major items is known). A stamp that is today's counts
only while every listed file is there (an older launcher's copy that stopped part way has its stamp too).

The real functions on made-up seeds, each file step failing in turn; and the real tool, with nothing to shuffle.

python -I -B tests/test_rando_seed_whole.py
"""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = []
TOOL = ROOT / "tools" / "rando" / "rando_seed.py"
sys.path.insert(0, str(TOOL.parent))
spec = importlib.util.spec_from_file_location("rando_seed_whole", TOOL)
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)
FILES = {"romfs/a.zs": "a", "romfs/deep/b.zs": "b", "romfs/deep/c.zs": "c"}


class Stop(Exception):
    """the process ended there"""


class Whole(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="willow-seed-")
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "a game é"
        self.mod = self.game / "mods" / "rando-seed"

    def put(self, stamp=True, listing=True):
        for rel, text in FILES.items():
            (self.mod / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.mod / rel).write_text(text)
        (self.mod / "checks.txt").write_text("checks")
        if stamp:
            (self.mod / "spoiler.txt").write_text("the gating items")
            (self.mod / "rando_stamp.txt").write_text("stamp A")
        if listing:
            (self.mod / "rando_manifest.txt").write_text("".join(rel + "\n" for rel in FILES))

    def there(self, name):
        return (self.mod / name).is_file()

    def steps(self, act, names, check, again):
        """act with its 1st, 2nd... file step failing (an error, then a kill): check after each; again makes the folder anew"""
        real = {n: getattr(os, n) for n in names}
        for error in (PermissionError(13, "held"), Stop()):
            for fail in range(1, 60):
                again()
                count = [0]

                def step(name):
                    def run(*args, **kwargs):
                        count[0] += 1
                        if count[0] == fail:
                            raise error
                        return real[name](*args, **kwargs)
                    return run
                with mock.patch.multiple(os, **{n: step(n) for n in names}), contextlib.suppress(OSError, Stop):
                    act()
                check("step %d, %r" % (fail, error))
                if count[0] < fail:
                    break
            self.assertGreater(fail, 3)
            self.assertLess(fail, 59)

    def test_a_seed_half_deleted_has_no_stamp(self):
        def check(when):
            if self.there("rando_stamp.txt"):
                for rel in list(FILES) + ["checks.txt", "rando_manifest.txt"]:
                    self.assertTrue(self.there(rel), "%s: %s is gone under the stamp" % (when, rel))
            else:
                self.assertFalse(self.there("spoiler.txt"), when + ": a spoiler without its stamp")
        self.steps(lambda: seed.remove_old(str(self.mod)), ("remove", "unlink", "rmdir"), check, self.put)

    def test_what_is_left_of_an_unfinished_seed_goes_before_the_next(self):
        beside = self.game / "mods" / "another" / "mine.txt"
        outside = self.game / "outside" / "mine.txt"
        for path in (beside, outside):
            path.parent.mkdir(parents=True)
            path.write_text("the player's")
        for stamp, listing in ((False, False), (False, True), (True, False)):
            with self.subTest(stamp=stamp, listing=listing):
                self.put(stamp, listing)
                (self.mod / "romfs" / "half.zs").write_text("not listed")
                if os.name != "nt":
                    (self.mod / "romfs" / "link").symlink_to(outside.parent)
                self.assertGreater(seed.remove_old(str(self.mod)), 0)
                self.assertFalse(os.path.lexists(self.mod))
                self.assertEqual(["the player's"] * 2, [beside.read_text(), outside.read_text()])
        self.assertEqual(0, seed.remove_old(str(self.mod)))

    def test_a_finished_seed_is_taken_away_by_its_list(self):
        self.put()
        (self.mod / "mine.txt").write_text("the player's")
        self.assertEqual(len(FILES) + 4, seed.remove_old(str(self.mod)))
        self.assertEqual(["mine.txt"], [p.name for p in self.mod.iterdir()])

    def test_a_seed_is_finished_by_its_stamp_last(self):
        def check(when):
            stamp, spoiler = (self.mod / n for n in ("rando_stamp.txt", "spoiler.txt"))
            if stamp.exists():
                self.assertEqual("stamp B", stamp.read_text(), when)
            if spoiler.exists():
                self.assertTrue(stamp.exists(), when + ": a spoiler without its stamp")
                self.assertEqual("spoiler B", spoiler.read_text(), when)
        synced = []

        def again():
            import shutil
            shutil.rmtree(self.mod, ignore_errors=True)
            self.put(stamp=False)
            synced.clear()
        self.steps(lambda: seed.finish_seed(str(self.mod), "stamp B", "spoiler B", False), ("replace", "fsync"), check, again)
        again()
        real, order = os.replace, []
        with mock.patch.object(os, "fsync", lambda fd: synced.append(fd)), \
                mock.patch.object(os, "replace", lambda a, b: (order.append((os.path.basename(b), len(synced))), real(a, b))):
            seed.finish_seed(str(self.mod), "stamp B", "spoiler B", False)
        self.assertEqual(["rando_stamp.txt", "spoiler.txt"], [name for name, _ in order])
        self.assertGreaterEqual(order[0][1], len(FILES) + 4, "every file is on the drive before the stamp")
        self.assertTrue(seed.seed_whole(str(self.mod)))

    def test_the_first_of_two_goes_is_not_finished(self):
        self.put(stamp=False)
        seed.finish_seed(str(self.mod), "stamp B", "spoiler B", True)
        self.assertFalse(self.there("rando_stamp.txt") or self.there("spoiler.txt"))
        self.assertEqual("stamp B", (self.mod / seed.FIRST_STAMP).read_text())
        self.assertTrue(self.there("checks.txt"), "the second go finds the rules' checks by it")

    def test_the_second_go_takes_away_only_what_the_first_wrote(self):
        self.put(stamp=False)
        (self.mod / "mine.txt").write_text("the player's")
        if os.name != "nt":
            (self.mod / "gone").symlink_to("nowhere")
        locked = self.mod / "locked.txt"
        locked.write_text("the player's")
        locked.chmod(0o444)
        seed.finish_seed(str(self.mod), "stamp B", "spoiler B", True)
        seed.remove_old(str(self.mod))
        left = {p.name for p in self.mod.iterdir()}
        self.assertEqual({"mine.txt", "locked.txt"} | ({"gone"} if os.name != "nt" else set()), left)
        seed.finish_seed(str(self.mod), "stamp B", "spoiler B", False)
        self.assertEqual("stamp B", (self.mod / "rando_stamp.txt").read_text())
        locked.chmod(0o644)

    @unittest.skipIf(os.name == "nt", "Windows syncs no folder")
    def test_a_drive_that_cant_sync_a_folder_still_gets_a_seed(self):
        import errno
        import stat
        real = os.fsync
        for number, works in ((errno.EINVAL, True), (errno.ENOTSUP, True), (errno.EIO, False)):
            def fsync(fd):
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    raise OSError(number, "folder")
                real(fd)
            self.put(stamp=False)
            with mock.patch.object(os, "fsync", fsync):
                if works:
                    seed.finish_seed(str(self.mod), "stamp B", "spoiler B", False)
                    self.assertGreater(seed.remove_old(str(self.mod)), 0)
                else:
                    with self.assertRaises(OSError):
                        seed.finish_seed(str(self.mod), "stamp B", "spoiler B", False)

    def test_a_stamp_counts_only_with_every_file_there(self):
        self.put()
        self.assertTrue(seed.seed_whole(str(self.mod)))
        for rel in list(FILES) + ["rando_manifest.txt"]:
            self.put()
            (self.mod / rel).unlink()
            self.assertFalse(seed.seed_whole(str(self.mod)), rel)
            self.put()
            (self.mod / rel).write_text("")
            self.assertFalse(seed.seed_whole(str(self.mod)), rel + " is empty")

    def test_main_uses_them(self):
        source = TOOL.read_text(encoding="utf-8")
        self.assertEqual(1, source.count("    finish_seed(mod, stamp, "))
        self.assertIn(" USER_AGAIN)\n", source[source.index("    finish_seed(mod, stamp, "):][:600])
        self.assertLess(source.index("    USER_AGAIN = not same_seed"), source.index("    finish_seed(mod, stamp, "))
        self.assertNotIn('open(stamp_path, "w"', source)
        self.assertNotIn('"spoiler.txt"), "w"', source)
        self.assertIn('was_path = os.path.join(mod, FIRST_STAMP) if SECOND_GO else stamp_path\n', source)
        self.assertEqual(1, source.count("open(stamp_path"), "only today's stamp is compared with the finished one")
        self.assertIn("was = open(was_path, encoding", source)
        self.assertIn("if seed_whole(mod) and open(stamp_path, encoding=\"utf-8\").read() == stamp:", source)

    def test_nothing_to_shuffle_leaves_nothing_of_an_unfinished_seed(self):
        self.put(stamp=False, listing=False)
        (self.game / "romfs").mkdir()
        (self.game / "hookshot_options.ini").write_text("rando_on=1\nrando_seed=5\nrando_chests=0\n")
        done = subprocess.run([sys.executable, "-I", "-B", str(TOOL), str(self.game / "romfs"), "--if-changed"], cwd=self.game, text=True,
                              capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("nothing to shuffle", done.stdout)
        self.assertFalse(os.path.lexists(self.mod))

    def test_settings_that_cant_be_trusted_never_take_the_seed_away(self):
        options = self.game / "hookshot_options.ini"
        (self.game / "romfs").mkdir(parents=True)
        bad = {"a Chests value there isn't": b"rando_on=1\nrando_chests=99\n", "a negative one": b"rando_on=1\nrando_chests=-1\n",
               "none": b"rando_on=1\nrando_chests=\n", "words": b"rando_on=1\nrando_chests=all\n", "on in words": b"rando_on=yes\nrando_chests=3\n",
               "a seed in words": b"rando_on=1\nrando_seed=abc\nrando_chests=3\n", "a folder": None}
        for name, data in bad.items():
            with self.subTest(name):
                self.put()
                if data is None:   # (there, but it can't be read: on Windows, another program can hold it)
                    options.unlink()
                    options.mkdir()
                else:
                    options.write_bytes(data)
                done = subprocess.run([sys.executable, "-I", "-B", str(TOOL), str(self.game / "romfs"), "--if-changed"], cwd=self.game, text=True,
                                      capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
                self.assertNotEqual(0, done.returncode, done.stdout)
                self.assertIn("Nothing written", done.stderr)
                self.assertNotIn("Traceback", done.stderr)
                self.assertTrue(self.there("rando_stamp.txt") and self.there("romfs/a.zs"))
        options.rmdir()
        for start in (b"\xef\xbb\xbf", b""):
            for end in (b"\n", b"\r\n"):
                options.write_bytes(start + end.join((b"rando_chests=3", b"rando_on=1", b"rando_seed=12", b"")))
                got = seed.settings(str(self.game))
                self.assertEqual((3, 1, 12), tuple(got[k] for k in ("rando_chests", "rando_on", "rando_seed")))
        options.unlink()
        self.assertEqual(0, seed.settings(str(self.game))["rando_on"], "no file: off, as before")


if __name__ == "__main__":
    unittest.main()
