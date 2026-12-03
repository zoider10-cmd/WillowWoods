"""builder/linux/willow_play.py, Willow Woods' Play on Linux: a save's seed is never changed without an answer, a failed seed
is never kept as a save's, and the game reads the settings the seed tool reads. No game, no dialog: a folder made here."""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's Play (fcntl, /proc)"}


# (no check here can open a window, whatever it or the code does wrong: no dialog program is found, and there is no screen. It
#  happened on 2026-11-29: a new message waited for a click, and the whole check with it)
QUIET = mock.patch.dict(os.environ, {"PATH": "/nonexistent"})


def setUpModule():
    QUIET.start()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        os.environ.pop(name, None)


def tearDownModule():
    QUIET.stop()


def load():
    spec = importlib.util.spec_from_file_location("willow_play", ROOT / "builder" / "linux" / "willow_play.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(os.name == "nt", "Linux's Play")
class WillowPlay(unittest.TestCase):
    def setUp(self):
        self.wp = load()
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-play-")
        self.addCleanup(self.tmp.cleanup)
        self.game = Path(self.tmp.name) / "game"
        self.put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\nrando_hints=1\npad_a=1\n")
        self.put("user/save_slots/save_rando.txt", "Save 3\n1|Save 1\n2|Save 3\n")
        self.put("user/save_rando/acc/progress.sav", "progress")
        self.put("mods/rando-seed/romfs/a.bin", "seed five")
        self.put("mods/rando-seed/rando_manifest.txt", "romfs/a.bin\n")
        self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 5 chests 3\nfixes 1\n")   # (what the seed tool writes last)
        self.asked, self.ran = [], []

    def put(self, name, text):
        path = self.game / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.game / name).read_text(encoding="utf-8")

    def tree(self):
        return {str(p.relative_to(self.game)): p.read_bytes() for p in self.game.rglob("*") if p.is_file()}

    def ask(self, *answers):
        left = list(answers)

        def asked(title, text, choices):
            self.asked.append((title, text, choices))
            return left.pop(0)
        return asked

    def tool(self, *problems):
        left = list(problems)

        def ran(game, script, mod, on, log):
            self.ran.append((script, on))
            return left.pop(0) if left else None
        return ran

    def another_seed(self):
        """Save 3 kept on seed 5, then the settings and the files made seed 9's"""
        self.wp.seed_keep(str(self.game), "Save 3")
        self.put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=9\nrando_chests=1\nrando_hints=0\npad_a=1\n")
        self.put("mods/rando-seed/romfs/a.bin", "seed nine")
        self.put("mods/rando-seed/romfs/only_nine.bin", "nine")

    def prepare(self, ask, tool):
        return self.wp.prepare(str(self.game), ask, tool)

    def test_the_settings_that_move_no_item_are_the_windows_launchers(self):
        source = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
        block = re.search(r"NoItemKeys = new HashSet<string> \{(.*?)\};", source, re.S)
        self.assertIsNotNone(block)
        self.assertEqual(set(re.findall(r'"(rando_\w+)"', block.group(1))), set(self.wp.NO_ITEM_KEYS))

    def test_the_same_seed_is_not_asked_about_and_is_kept(self):
        self.assertTrue(self.prepare(self.ask(), self.tool()))
        self.assertEqual([], self.asked)
        self.assertEqual([("rando_seed.py", True), ("rando_cosmetics.py", False)], self.ran)
        self.assertEqual("rando_seed=5\nrando_chests=3\nrando_hints=1\n", self.read("user/save_slots/seeds/Save 3.txt"))
        self.assertEqual("seed five", self.read("user/save_slots/seeds/Save 3/romfs/a.bin"))

    def test_no_answer_changes_nothing_and_starts_nothing(self):
        self.another_seed()
        before = self.tree()
        self.assertFalse(self.prepare(self.ask(None), self.tool()))
        self.assertEqual(before, self.tree())
        self.assertEqual([], self.ran)
        self.assertEqual("own", self.asked[0][2][0][0], "its own seed is the first choice")
        self.assertIn("Seed number: 5 -> 9", self.asked[0][1])
        self.assertNotIn("Hints", self.asked[0][1], "a setting that moves no item is not listed")

    def test_its_own_seed_comes_back_whole(self):
        self.another_seed()
        self.assertTrue(self.prepare(self.ask("own"), self.tool()))
        self.assertEqual("dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\nrando_hints=1\npad_a=1\n",
                         self.read("hookshot_options.ini"))
        self.assertEqual("seed five", self.read("mods/rando-seed/romfs/a.bin"))
        self.assertFalse((self.game / "mods/rando-seed/romfs/only_nine.bin").exists())
        self.assertEqual("seed five", self.read("user/save_slots/seeds/Save 3/romfs/a.bin"))

    def test_the_new_settings_become_the_saves(self):
        self.another_seed()

        def made(game, script, *rest):
            self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 9 chests 1\nfixes 1\n")
        self.assertTrue(self.prepare(self.ask("new"), made))
        self.assertIn("rando_seed=9", self.read("user/save_slots/seeds/Save 3.txt"))
        self.assertEqual("seed nine", self.read("user/save_slots/seeds/Save 3/romfs/a.bin"))

    def test_only_settings_that_move_no_item_or_a_0_left_out_are_not_another_seed(self):
        self.wp.seed_keep(str(self.game), "Save 3")
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=3\nrando_hints=0\nrando_frogs=0\n")
        self.assertFalse(self.wp.seed_differs(str(self.game), "Save 3"))

    # ---- a run's items never move ----
    CHECKS = "# the checks\nForest|Chest|F|CA|1 2 3|-|00000000000000aa|Bow|1 2 4\nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut\n" \
             "Market|Shelf 1|M|CA|7 8 9|BM|-|Bomb\n"

    def seed_files(self, checks, doors="Forest|Fire|The Forest|The Fire\n"):
        self.put("mods/rando-seed/checks.txt", checks)
        self.put("mods/rando-seed/entrances.txt", doors)

    def run_on_a_seed(self):
        """Save 3 on a seed, then a setting that moves no item changed"""
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=3\nrando_hints=1\n")
        self.seed_files(self.CHECKS)
        self.wp.seed_keep(str(self.game), "Save 3")
        self.put("hookshot_options.ini", self.read("hookshot_options.ini").replace("rando_hints=1", "rando_hints=0"))

    def writes(self, checks, doors="Forest|Fire|The Forest|The Fire\n", problem=None):
        def ran(game, script, mod, on, log):
            if script == "rando_seed.py":
                self.seed_files(checks, doors)
                self.put("mods/rando-seed/only_new.txt", "new")
                return problem
        return ran

    def same_seeds(self):
        """other lists of the same seed: said otherwise, longer, without one check"""
        c = self.CHECKS
        return (c, c.replace("\n", "\r\n"), c.replace("Chest", "Big chest").replace("|-|", "|ZL|"),
                c + "New|Check|N|CA|1 1 1|-|00000000000000cc|Boomerang\n", c.replace("Shelf 1", "The first shelf"))

    def other_seeds(self):
        c = self.CHECKS
        return c.replace("aa|Bow", "aa|Nut"), c.replace("-|Bomb", "-|Bow"), "", "# the checks\nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut\n"

    def test_a_seed_written_again_in_place_is_kept(self):
        for checks in self.same_seeds():
            with self.subTest(checks=checks):
                self.run_on_a_seed()
                self.assertTrue(self.prepare(self.ask(), self.writes(checks, "Forest|Fire|Another word|For it\r\n")))
                self.assertIn("rando_hints=0", self.read("user/save_slots/seeds/Save 3.txt"))
                self.assertTrue((self.game / "user/save_slots/seeds/Save 3/only_new.txt").exists())

    def test_one_that_moved_is_never_kept(self):
        moved = [(checks,) for checks in self.other_seeds()] + [(self.CHECKS, "Forest|Water|a|b\n"), (self.CHECKS, "")]
        for seed in moved:
            for answer, started in (("yes", True), ("no", False), (None, False)):
                with self.subTest(seed=seed, answer=answer):
                    self.run_on_a_seed()
                    if (self.game / "mods/rando-seed/only_new.txt").exists():
                        self.fail("the seed that moved was left")
                    before = {k: v for k, v in self.tree().items() if k.startswith(("user/", "mods/"))}
                    self.assertEqual(started, self.prepare(self.ask(answer), self.writes(*seed)))
                    self.assertEqual(before, {k: v for k, v in self.tree().items() if k.startswith(("user/", "mods/"))})
                    self.assertIn("rando_hints=1", self.read("hookshot_options.ini"))

    def test_a_tool_that_fails_half_way_leaves_the_run_its_own_seed(self):
        self.run_on_a_seed()
        files = {k: v for k, v in self.tree().items() if k.startswith("mods/")}
        self.assertFalse(self.prepare(self.ask("no"), self.writes("half", problem="it stopped")))
        self.assertEqual(files, {k: v for k, v in self.tree().items() if k.startswith("mods/")})

    def test_a_seed_kept_without_its_list_is_played_as_before(self):
        self.wp.seed_keep(str(self.game), "Save 3")
        self.assertTrue(self.prepare(self.ask(), self.writes(self.CHECKS)))
        self.assertTrue((self.game / "user/save_slots/seeds/Save 3/only_new.txt").exists())

    def test_the_windows_launcher_has_the_same_rules(self):
        source = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
        for name, want in (("string[] DoorKeys = {", set(self.wp.DOOR_KEYS)),
                           ("DoorsRead = new HashSet<string> {", set(self.wp.DOORS_READ))):
            self.assertEqual(want, set(re.findall(r'"(rando_\w+)"', source[source.index(name):].split("}")[0])))
        play = source[source.index("public static bool PlaySeed("):source.index("static bool Keeping(")]
        steps = [play.index(s) for s in ('own = answer == "own";', "string problem = tool();", "SeedIn(dir, name); back = true;", 'ask("back"', "if (SeedBad(dir)) {",
                                         "if (problem == null) return Keeping(", 'ask(lost ? "moved" : "failed"')]
        self.assertEqual(sorted(steps), steps, "put back before anything is asked, and kept as the save's only when it was made")

    def test_the_new_settings_chosen_are_not_held_to_the_old_seed(self):
        self.run_on_a_seed()
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=9\nrando_chests=3\n")

        def made(*args):
            self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 9 chests 3\nfixes 1\n")
            return self.writes(self.other_seeds()[0])(*args)
        self.assertTrue(self.prepare(self.ask("new"), made))
        self.assertIn("aa|Nut", self.read("user/save_slots/seeds/Save 3/checks.txt"))

    def test_an_empty_save_is_not_asked_about(self):
        self.another_seed()
        (self.game / "user/save_rando/acc/progress.sav").unlink()
        self.assertTrue(self.prepare(self.ask(), self.tool()))
        self.assertEqual([], self.asked)

    def test_a_seed_that_is_not_finished_is_never_played(self):
        import shutil
        # (played on, the next Play would make it again, with its items elsewhere, under the save)
        for stamped in (True, False):
            with self.subTest(stamped=stamped):
                self.asked.clear()
                told = []
                shutil.rmtree(self.game / "user/save_slots/seeds", ignore_errors=True)   # (no copy of it: the first one kept it)
                self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 5 chests 3\n")   # (its settings' own: else it is asked about)
                if not stamped:
                    (self.game / "mods/rando-seed/rando_stamp.txt").unlink()
                with mock.patch.object(self.wp, "tell", told.append):
                    started = self.wp.prepare(str(self.game), self.ask("yes"), self.tool("no memory"))
                # (unfinished, with no copy: asked before it is made again, and then not played)
                self.assertEqual((stamped, True, not stamped), (started, bool(self.asked), bool(told)))
                if told:
                    self.assertIn("no memory", told[0])
                    self.assertIn("not finished", told[0])
        # (no seed at all: the game's own items, once both questions are answered)
        shutil.rmtree(self.game / "mods/rando-seed")
        self.assertTrue(self.wp.prepare(str(self.game), self.ask("yes", "yes"), self.tool("no memory")))

    def test_an_unfinished_seed_is_never_kept_or_played_though_the_tool_says_all_is_well(self):
        self.another_seed()
        kept = self.read("user/save_slots/seeds/Save 3.txt")
        (self.game / "mods/rando-seed/rando_stamp.txt").unlink()
        told = []
        with mock.patch.object(self.wp, "tell", told.append):
            self.assertFalse(self.prepare(self.ask("new", "yes"), lambda *a: None))
        self.assertIn("not finished", told[0])
        self.wp.seed_keep(str(self.game), "Save 3")
        self.assertEqual(kept, self.read("user/save_slots/seeds/Save 3.txt"))

    def test_a_kept_seed_never_has_anothers_settings_wherever_keeping_it_stops(self):
        import shutil

        class Killed(Exception):
            pass
        names, root = ("rename", "replace", "remove"), self.game / "user/save_slots/seeds"
        real = {n: getattr(os, n) for n in names}
        for error in (Killed(), OSError(28, "No space left on device")):
            for fail in range(1, 30):
                shutil.rmtree(root, ignore_errors=True)
                shutil.rmtree(root.with_name(".o"), ignore_errors=True)   # (where an old one waits)
                for number in ("5", "9"):   # (5 is kept; 9 is the seed there is when it is kept in its place)
                    self.put("hookshot_options.ini", "rando_on=1\nrando_seed=%s\nrando_chests=3\n" % number)
                    for name, text in (("romfs/a.bin", "seed " + number), ("rando_manifest.txt", "romfs/a.bin\n"),
                                       ("rando_stamp.txt", "placement 50 seed %s chests 3\n" % number),
                                       ("checks.txt", "Forest|Chest|F|CA|1 2 3|-|00000000000000aa|Item %s\n" % number)):
                        self.put("mods/rando-seed/" + name, text)
                    if number == "5":
                        self.wp.seed_keep(str(self.game), "Save 3")
                count = [0]

                def step(name):
                    def run(*args, **kwargs):
                        count[0] += 1
                        if count[0] == fail or (count[0] > fail and isinstance(error, Killed)):   # (a kill: nothing after it)
                            raise error
                        return real[name](*args, **kwargs)
                    return run
                with mock.patch.multiple(os, **{n: step(n) for n in names}), self.subTest(fail=fail, error=repr(error)):
                    try:
                        self.wp.seed_keep(str(self.game), "Save 3")
                    except (OSError, Killed):
                        pass
                text, files = root / "Save 3.txt", root / "Save 3" / "romfs" / "a.bin"
                with self.subTest(after=fail, error=repr(error)):
                    if text.is_file():
                        number = "9" if "rando_seed=9" in text.read_text() else "5"
                        there = files if files.is_file() else root.with_name(".o") / "Save 3" / "romfs" / "a.bin"
                        self.assertEqual("seed " + number, there.read_text())
                    if not isinstance(error, Killed):
                        self.assertTrue(files.is_file(), "an error, not a kill: a whole seed's files are kept")
                        if files.read_text() == "seed 5":
                            self.assertTrue(text.is_file(), "nothing was changed: its settings are there too")
                    # (the next Play goes on with the seed there is, or asks; it never mixes the two)
                    self.asked.clear()
                    self.assertTrue(self.prepare(self.ask("new"), lambda *a: None))
                    self.assertIn("rando_seed=9", self.read("hookshot_options.ini"))
                    self.assertEqual("seed 9", self.read("mods/rando-seed/romfs/a.bin"))
                    self.assertEqual(["seed 9", True], [files.read_text(), "rando_seed=9" in text.read_text()])
                if count[0] < fail:
                    break
            self.assertGreater(fail, 3)

    KEPT = "user/save_slots/seeds/Save 3"

    def live(self):
        return {k: v for k, v in self.tree().items() if k.startswith("mods/")}

    def test_a_kept_copy_that_is_not_whole_never_replaces_the_seed_there_is(self):
        # (v0.1.10's copies could stop part way, and it hid that. Whatever the tool then does, the whole one stays)
        for gone in ("romfs/a.bin", "rando_stamp.txt", "rando_manifest.txt"):
            for empty in (False, True):
                with self.subTest(gone=gone, empty=empty):
                    self.run_on_a_seed()
                    kept = self.game / self.KEPT / gone
                    kept.write_text("") if empty else kept.unlink()
                    before = self.live()
                    self.assertTrue(self.prepare(self.ask("yes"), self.tool("no zstandard")))
                    self.assertEqual(before, self.live())
                    self.assertTrue(self.wp.seed_ok(str(self.game / self.KEPT), self.wp.read_lines(str(self.game / self.KEPT) + ".txt")))

    def test_a_kept_copy_with_anothers_settings_never_replaces_the_seed_there_is(self):
        self.run_on_a_seed()
        self.put(self.KEPT + ".txt", "rando_seed=9\nrando_chests=3\n")   # (v0.1.10 wrote the settings first, then stopped)
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=9\nrando_chests=3\n")
        self.put("mods/rando-seed/rando_stamp.txt", "placement 42 seed 9 chests 3\n")
        self.seed_files(self.other_seeds()[0])
        before = self.live()
        self.prepare(self.ask("no"), self.tool("no zstandard"))
        self.assertEqual(before, self.live())

    def test_a_seed_with_other_items_is_not_kept_over_half_of_the_saves_own(self):
        self.run_on_a_seed()   # (the same number, but made by other rules: its items are elsewhere)
        (self.game / self.KEPT / "romfs/a.bin").unlink()
        self.seed_files(self.other_seeds()[0])
        before = {k: v for k, v in self.tree().items() if k.startswith(self.KEPT)}
        self.assertFalse(self.prepare(self.ask("no"), self.tool()))
        self.assertEqual(before, {k: v for k, v in self.tree().items() if k.startswith(self.KEPT)})

    def test_its_own_seed_never_costs_the_whole_one_there_is(self):
        # (an older launcher's copy stopped part way, then a setting was changed: "its own seed" put the half over the whole one)
        self.run_on_a_seed()
        kept, text = self.game / self.KEPT, self.read(self.KEPT + ".txt")
        (kept / "romfs/a.bin").unlink()
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=2\n")
        self.assertTrue(self.prepare(self.ask("own"), self.tool()))
        self.assertEqual(["seed five"] * 2, [self.read("mods/rando-seed/romfs/a.bin"), self.read(self.KEPT + "/romfs/a.bin")])
        self.assertEqual([text] * 2, [self.read(self.KEPT + ".txt"), self.read("hookshot_options.ini").replace("rando_on=1\n", "")])

    def test_a_kept_copy_is_only_repaired_with_the_same_seed(self):
        for stamp in ("placement 50 seed 9 chests 3", "placement 50 seed 5 chests 1", "placement 50 seed 5 chests 3 keys 2"):
            with self.subTest(stamp=stamp):
                self.run_on_a_seed()
                (self.game / self.KEPT / "romfs/a.bin").unlink()
                self.put("mods/rando-seed/rando_stamp.txt", stamp + "\n")
                self.assertFalse(self.wp.seed_repair(str(self.game), "Save 3"))
                self.assertFalse((self.game / self.KEPT / "romfs/a.bin").exists())
                self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 5 chests 3\n")
        self.seed_files(self.other_seeds()[0])
        self.assertFalse(self.wp.seed_repair(str(self.game), "Save 3"), "its items are elsewhere")
        self.seed_files(self.CHECKS)
        self.assertTrue(self.wp.seed_repair(str(self.game), "Save 3"))
        self.assertTrue(self.wp.seed_repair(str(self.game), "Save 3"), "whole already")

    def test_a_save_whose_seed_is_gone_is_asked_about(self):
        import shutil
        self.run_on_a_seed()
        for kept in (True, False):
            shutil.rmtree(self.game / self.KEPT, ignore_errors=True)
            shutil.rmtree(self.game / "mods/rando-seed", ignore_errors=True)
            if not kept:
                (self.game / (self.KEPT + ".txt")).unlink()
            self.ran.clear()
            self.assertFalse(self.prepare(self.ask("no"), self.tool()))
            self.assertEqual([], self.ran)
            self.assertIn("items can move", self.asked[-1][1])
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=0\n")
        self.assertTrue(self.prepare(self.ask(), self.tool()), "with Chests off there is no seed: nothing to ask")
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=3\n")
        (self.game / "user/save_rando/acc/progress.sav").unlink()
        self.assertTrue(self.prepare(self.ask(), self.tool()), "nor for a new game")

    def test_moved_items_played_on_after_the_warning_are_kept(self):
        self.run_on_a_seed()
        (self.game / self.KEPT / "romfs/a.bin").unlink()
        (self.game / "mods/rando-seed/rando_stamp.txt").unlink()   # (cut short, and half a copy: agreed to be made again)
        made = self.writes(self.other_seeds()[0])

        def tool(*args):
            self.put("mods/rando-seed/rando_stamp.txt", "placement 51 seed 5 chests 3\n")
            return made(*args)
        self.assertTrue(self.prepare(self.ask("yes", "yes"), tool))
        self.assertIn("moved its items", self.asked[-1][1])
        self.assertIn("aa|Nut", self.read(self.KEPT + "/checks.txt"))
        self.asked.clear()
        self.assertTrue(self.prepare(self.ask(), tool), "not asked again")
        # (but never after the tool failed)
        before = self.read(self.KEPT + "/checks.txt")
        (self.game / self.KEPT / "romfs/a.bin").unlink()
        self.seed_files(self.CHECKS)
        self.assertTrue(self.prepare(self.ask("yes"), self.tool("no memory")))
        self.assertEqual(before, self.read(self.KEPT + "/checks.txt"))

    def test_moved_items_with_no_whole_copy_are_asked_about_and_never_kept(self):
        self.run_on_a_seed()
        (self.game / self.KEPT / "romfs/a.bin").unlink()
        (self.game / "mods/rando-seed/romfs/a.bin").unlink()   # (nor is the seed there whole: nothing to keep instead)
        before = {k: v for k, v in self.tree().items() if k.startswith(self.KEPT)}
        def made(*args):   # (whole again, its items elsewhere)
            self.put("mods/rando-seed/romfs/a.bin", "made again")
            return self.writes(self.other_seeds()[0])(*args)
        self.assertFalse(self.prepare(self.ask("yes", "no"), made))
        self.assertIn("items can move", self.asked[0][1])
        self.assertIn("moved its items", self.asked[-1][1])
        self.assertEqual(before, {k: v for k, v in self.tree().items() if k.startswith(self.KEPT)})

    def test_an_unfinished_seed_with_no_copy_is_made_again_only_after_asking(self):
        (self.game / "mods/rando-seed/rando_stamp.txt").unlink()
        for answer in ("no", None):
            self.assertFalse(self.prepare(self.ask(answer), self.tool()))
            self.assertEqual([], self.ran, "the tool ran before the answer")
        self.assertIn("items can move", self.asked[-1][1])

        def tool(game, script, *rest):
            self.put("mods/rando-seed/rando_stamp.txt", "placement 51 seed 5 chests 3\n")
        self.assertTrue(self.prepare(self.ask("yes"), tool))

    def test_a_save_with_none_kept_has_its_seed_kept_before_the_tool_runs(self):
        self.seed_files(self.CHECKS)
        before = self.live()
        self.assertFalse(self.prepare(self.ask("no"), self.writes(self.other_seeds()[0])))
        self.assertEqual(before, self.live())
        self.assertEqual("seed five", self.read(self.KEPT + "/romfs/a.bin"))

    def test_an_earlier_seed_tool_has_ended_before_the_seed_is_touched(self):
        # (todo T19: a menu closed by force leaves its tool writing the seed; Play in the next one copied it half made)
        before, order = self.tree(), []

        def wait(game):
            order.append(("wait", self.tree() == before))
        tool = self.tool()
        self.assertTrue(self.wp.prepare(str(self.game), self.ask(),
                                        lambda *a: (order.append(("tool",)), tool(*a))[1], wait=wait))
        self.assertEqual(("wait", True), order[0], "the seed was touched before an earlier tool had ended: %r" % order)
        self.assertEqual(1, order.count(("wait", True)))
        # (the real one: the game's own tool, --wait, nothing else)
        self.put("rando/rando_seed.py", "")
        (self.game / "romfs").mkdir()
        ran = []
        self.wp.wait_tool(str(self.game), run=lambda args, **k: ran.append(args) or SimpleNamespace(returncode=0, stdout=""))
        self.assertEqual([[sys.executable, "-I", str(self.game / "rando" / "rando_seed.py"), str(self.game / "romfs"), "--wait"]], ran)
        ran.clear()
        os.remove(self.game / "rando" / "rando_seed.py")
        self.wp.wait_tool(str(self.game), run=lambda args, **k: ran.append(args))
        self.assertEqual([], ran, "a game folder without the tool: nothing to wait for")

    def test_a_kept_seed_waiting_under_its_old_name_comes_back(self):
        self.run_on_a_seed()
        text, kept = self.read(self.KEPT + ".txt"), self.game / self.KEPT
        os.rename(kept, str(kept) + ".old")
        self.put("mods/rando-seed/romfs/a.bin", "another save's")
        self.wp.seed_in(str(self.game), "Save 3")
        self.assertEqual(["seed five"] * 2, [self.read("mods/rando-seed/romfs/a.bin"), self.read(self.KEPT + "/romfs/a.bin")])
        # (and its settings, put aside before its files changed)
        os.rename(str(kept) + ".txt", str(kept) + ".txt.was")
        self.wp.seed_settle(str(self.game), "Save 3")
        self.assertEqual(text, self.read(self.KEPT + ".txt"))
        # (not beside files of another seed: those were changed already)
        os.rename(str(kept) + ".txt", str(kept) + ".txt.was")
        self.put(self.KEPT + "/rando_stamp.txt", "placement 50 seed 9 chests 3\n")
        self.wp.seed_settle(str(self.game), "Save 3")
        self.assertFalse(os.path.exists(str(kept) + ".txt"))

    def test_a_copy_that_fails_leaves_nothing_behind_and_a_link_is_no_dead_end(self):
        import shutil
        files, target = self.game / "from", self.game / "target"
        self.put("from/a", "new")

        def half(source, new, **more):
            os.makedirs(new)
            raise OSError(28, "No space left on device")
        self.put("target/a", "old")
        with mock.patch.object(shutil, "copytree", half), self.assertRaises(OSError):
            self.wp.replace_tree(str(self.game), str(files), str(target))
        self.assertEqual(["old", False], [self.read("target/a"), os.path.lexists(str(target) + ".new")])
        shutil.rmtree(target)
        self.put("elsewhere/a", "the player's")
        target.symlink_to(self.game / "elsewhere")
        for _ in range(3):
            self.wp.replace_tree(str(self.game), str(files), str(target))
            self.assertEqual(["new", "the player's"], [self.read("target/a"), self.read("elsewhere/a")])
            self.assertFalse(os.path.lexists(str(target) + ".old"))

    def test_a_seed_that_failed_is_never_kept(self):
        for answer, started in (("yes", True), ("no", False), (None, False)):
            with self.subTest(answer=answer):
                self.another_seed()
                kept = self.read("user/save_slots/seeds/Save 3.txt")
                self.assertEqual(started, self.prepare(self.ask("new", answer), self.tool("no zstandard")))
                self.assertEqual(kept, self.read("user/save_slots/seeds/Save 3.txt"))
                self.put("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=3\n")
                self.put("mods/rando-seed/romfs/a.bin", "seed five")

    def test_the_randomizer_off_makes_no_seed(self):
        self.another_seed()
        self.put("hookshot_options.ini", "rando_on=0\nrando_seed=9\n")
        self.assertTrue(self.prepare(self.ask(), self.tool()))
        self.assertEqual([("rando_cosmetics.py", False)], self.ran)

    def test_a_copy_that_fails_leaves_the_seed_as_it_was(self):
        self.another_seed()
        before = self.tree()

        def full(source, target):
            os.makedirs(target)
            raise OSError("No space left on device")
        self.wp.shutil = SimpleNamespace(copytree=full, rmtree=self.wp.shutil.rmtree)
        with self.assertRaises(OSError):
            self.wp.seed_in(str(self.game), "Save 3")
        self.assertEqual(before, self.tree())

    def test_a_stop_between_the_two_renames_is_put_right(self):
        mod = self.game / "mods" / "rando-seed"
        kept = self.game / "kept"
        self.put("kept/b.bin", "b")
        os.rename(mod, mod.with_name(".o"))   # (in mods/: a name the game loads no mod from)

        def full(source, target):
            raise OSError("No space left on device")
        real = self.wp.shutil
        self.wp.shutil = SimpleNamespace(copytree=full, rmtree=real.rmtree)
        with self.assertRaises(OSError):
            self.wp.replace_tree(str(self.game), str(kept), str(mod))
        self.assertEqual("seed five", self.read("mods/rando-seed/romfs/a.bin"))

    def test_zenitys_list_shows_every_letter_of_the_question(self):
        # (it reads its text as Pango markup whatever --no-markup says, after C's escapes: one "&" or "<" made all of it blank)
        ran = []

        def run(command, **how):
            ran.append(command)
            return SimpleNamespace(stdout="-hard mode\n", returncode=0)
        text = 'Zelda & Link <module>\\new "C:\\x" 5 > 3'
        rows = [("-hard mode", "-hard mode & <more>"), ("b", "B")]
        self.assertEqual("-hard mode", self.wp.choose("T & <t>", text, rows, lambda name: name == "zenity", run))
        command = ran[0]
        shown = next(a for a in command if a.startswith("--text="))[7:]
        self.assertEqual(text, shown.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").replace("\\\\", "\\"))
        self.assertNotRegex(shown, r"&(?!lt;|gt;|amp;)|[<>]")
        self.assertEqual(2 * text.count("\\"), shown.count("\\"), "each backslash twice")
        self.assertNotIn("--no-markup", command)
        self.assertEqual(["--", "-hard mode", "-hard mode & <more>", "b", "B"], command[command.index("--"):], "names that look like options")

    def test_kdialog_takes_names_that_look_like_options(self):
        ran = []

        def run(command, **how):
            ran.append(command)
            return SimpleNamespace(stdout="2\n", returncode=0)
        self.assertEqual("2", self.wp.choose("T", "-which?", [("1", "Owl"), ("2", "-hard mode")], lambda name: name == "kdialog", run))
        command = ran[0]
        self.assertEqual(["--menu", "-which?", "--", "1", "Owl", "2", "-hard mode"], command[command.index("--menu"):])

    def test_an_answer_is_what_the_dialog_prints(self):
        choices = [("own", "Own"), ("new", "New")]
        for has in ("kdialog", "zenity"):
            for code, out, want in ((0, "new\n", "new"), (0, "own\n", "own"), (1, "", None), (0, "", None),
                                    (1, "new\n", None), (134, "", None), (0, "else\n", None)):
                with self.subTest(dialog=has, code=code, out=out):
                    got = self.wp.choose("t", "x", choices, which=lambda n: n == has,
                                         run=lambda *a, **k: SimpleNamespace(returncode=code, stdout=out))
                    self.assertEqual(want, got)
        with open(os.devnull, "w") as quiet:
            err, sys.stderr = sys.stderr, quiet
            try:
                self.assertIsNone(self.wp.choose("t", "x", choices, which=lambda n: None))
            finally:
                sys.stderr = err

    def test_a_tool_is_run_and_its_words_kept(self):
        self.put("romfs/x", "")
        self.put("rando/rando_seed.py", "import sys\nprint('made', sys.argv[2])\n")
        self.assertIsNone(self.wp.run_tool(str(self.game), "rando_seed.py", "rando-seed", True, "last_run.txt"))
        self.assertEqual("made --if-changed\n", self.read("rando/last_run.txt"))
        self.put("rando/rando_seed.py", "import sys\nsys.exit('no such place')\n")
        self.assertEqual("no such place",
                         self.wp.run_tool(str(self.game), "rando_seed.py", "rando-seed", True, "last_run.txt"))

    def test_the_game_reads_the_seed_tools_settings_and_never_updates_itself(self):
        env = self.wp.game_env("/g", {"HOOKSHOT_TOOLS": "x", "PYTHONHOME": "x", "LD_LIBRARY_PATH": "x", "HOME": "/h"})
        self.assertEqual({"HOME": "/h", "HOOKSHOT_NO_UPDATE_CHECK": "1", "HOS_MASTER_QUEST": "0",
                          "HOS_OPTIONS_FILE": "/g/hookshot_options.ini"}, env)
        self.assertIn('getenv("HOS_OPTIONS_FILE")', (ROOT / "host" / "options_path.c").read_text(encoding="utf-8"))

    def test_the_game_is_started_on_its_own_saves_and_a_second_play_is_refused(self):
        self.put("image.bin", "")
        self.put("hookshot_options.ini", "rando_on=0\n")
        self.put("hookshot", "#!/bin/sh\necho \"$@\" > started.txt\necho \"$HOS_OPTIONS_FILE\" >> started.txt\n"
                             "touch ready\nwhile [ ! -e stop ]; do sleep 0.05; done\n")
        os.chmod(self.game / "hookshot", 0o755)
        play = [sys.executable, "-I", str(ROOT / "builder/linux/willow_play.py"), str(self.game)]
        env = dict(os.environ, PATH="/nonexistent:/usr/bin:/bin")
        first = subprocess.Popen(play, env=env)
        try:
            for _ in range(200):
                if (self.game / "ready").exists():
                    break
                try:
                    first.wait(0.05)
                    break
                except subprocess.TimeoutExpired:
                    pass
            self.assertTrue((self.game / "ready").exists())
            # (no dialog in a check: an empty PATH has neither kdialog nor zenity)
            second = subprocess.run(play, env=dict(os.environ, PATH="/nonexistent"), capture_output=True, text=True, timeout=20)
            self.assertEqual(1, second.returncode)
            self.assertIn("already running", second.stderr)
        finally:
            (self.game / "stop").touch()
            first.wait(20)
        real = os.path.realpath(self.game)
        self.assertEqual("--user %s/user\n%s/hookshot_options.ini\n" % (real, real), self.read("started.txt"))


@unittest.skipIf(os.name == "nt", "Linux's Play")
class CutShort(unittest.TestCase):
    """a folder whose update (nx2/make_game.py's UPDATE_MARK) or install didn't finish: the app and the desktop shortcut both
    open a game through willow_play.main()"""

    def setUp(self):
        self.play = load()
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-cut-short-")
        self.addCleanup(self.tmp.cleanup)
        self.game = Path(self.tmp.name)
        (self.game / "hookshot").write_text("")
        (self.game / "hookshot").chmod(0o755)
        (self.game / "image.bin").write_text("")
        self.told, self.did = [], []

    def open(self, before=None, prepare=lambda game: True):
        def started(*a):
            self.did.append("started")
            raise OSError("the game, started here")
        with mock.patch.object(self.play, "tell", self.told.append), mock.patch.object(self.play, "prepare", prepare), \
                mock.patch.object(self.play.os, "execve", started), mock.patch.object(self.play.os, "chdir"):
            return self.play.main([str(self.game)], before)

    def test_nothing_is_opened_asked_or_changed(self):
        for name in (".willow-update", ".willow-install"):
            for kind in ("file", "link", "folder"):
                for exe in (True, False):   # (and it says so, not that there is no game, when that is gone too)
                    with self.subTest(mark=name, kind=kind, exe=exe):
                        mark = self.game / name
                        {"file": lambda: mark.write_text("{}"), "link": lambda: mark.symlink_to("nowhere"),
                         "folder": mark.mkdir}[kind]()
                        (self.game / "hookshot").chmod(0o755 if exe else 0o644)
                        self.told.clear()
                        self.did.clear()
                        before = sorted(os.listdir(self.game))
                        try:
                            self.assertEqual(1, self.open(lambda game: self.did.append("menu"),
                                                          lambda game: self.did.append("seed")))
                            self.assertEqual(([], before), (self.did, sorted(os.listdir(self.game))))
                            self.assertEqual(1, len(self.told))
                            self.assertIn("didn't finish", self.told[0])
                            self.assertIn("update" if name == ".willow-update" else "install", self.told[0])
                        finally:
                            mark.rmdir() if kind == "folder" else mark.unlink()
        (self.game / "hookshot").chmod(0o755)
        self.did.clear()
        self.open()
        self.assertEqual(["started"], self.did, "without a mark it starts")

    def test_one_that_comes_before_the_lock_is_held_changes_nothing(self):
        real = self.play.fcntl.flock

        def locked(*a):   # (a build that held the lock made the mark, and was stopped, just before this got it)
            (self.game / ".willow-update").write_text("{}")
            return real(*a)
        with mock.patch.object(self.play.fcntl, "flock", locked):
            self.assertEqual(1, self.open(lambda game: self.did.append("menu"), lambda game: self.did.append("seed")))
        self.assertEqual([], self.did)
        self.assertIn("didn't finish", self.told[0])

    def test_an_install_cut_short_twice_is_finished_as_an_install(self):
        # (its second try goes over a program of its own, and makes an update's mark too; there is no update to run again)
        for name in (".willow-update", ".willow-install"):
            (self.game / name).write_text("{}")
        said = self.play.cut_short(str(self.game))
        self.assertIn("The install of", said)
        self.assertNotIn("run the update again", said)

    def test_a_build_that_is_under_way_is_not_called_an_open_game_or_a_failed_update(self):
        import fcntl
        (self.game / ".willow-update").write_text("{}")
        self.assertIn("running now", self.play.cut_short(str(self.game)))
        (self.game / ".willow-update").unlink()
        (self.game / "user").mkdir()
        with open(self.game / "user" / "willow_play.lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            self.assertEqual(1, self.open())
        self.assertIn("built or updated", self.told[-1])
        self.assertEqual([], self.did)

    def test_one_that_comes_while_the_menu_or_the_seed_is_at_work_stops_the_start(self):
        def update(game):
            (self.game / ".willow-update").write_text("{}")
            return True
        for how in (dict(before=update), dict(prepare=update)):
            with self.subTest(at=list(how)):
                self.told.clear()
                self.did.clear()
                try:
                    self.assertEqual(1, self.open(**how))
                    self.assertEqual([], self.did)
                    self.assertIn("didn't finish", self.told[0])
                finally:
                    (self.game / ".willow-update").unlink()

    def test_the_marks_are_the_installers_and_the_updates(self):
        source = (ROOT / "nx2/make_game.py").read_text(encoding="utf-8")
        self.assertIn('UPDATE_MARK = "%s"\n' % ".willow-update", source)
        source = (ROOT / "builder/linux/willow_install.py").read_text(encoding="utf-8")
        self.assertIn('MARK, WORK = "%s",' % ".willow-install", source)


class UpdateCheck(unittest.TestCase):
    def test_the_games_update_check_asks_willow_woods_alone(self):
        source = (ROOT / "host" / "hos_update.c").read_text(encoding="utf-8")
        linux = source[source.index("#elif defined(__linux__)"):]
        self.assertNotIn("NotRexed", linux)
        self.assertIn("https://api.github.com/repos/zoider10-cmd/WillowWoods/releases?per_page=1", linux)
        self.assertIn('"https://github.com/zoider10-cmd/WillowWoods/releases"', linux)
        self.assertNotIn("execl(builder", linux, "no other project's builder is started")


@unittest.skipIf(os.name == "nt", "Linux's Play")
class TheLock(unittest.TestCase):
    def test_a_game_that_was_not_started_can_be_opened_again(self):
        # (the menu's "Choose another game": there and back, in one process)
        play = load()
        with tempfile.TemporaryDirectory(prefix="willow-lock-") as tmp:
            for name in ("hookshot", "image.bin"):
                (Path(tmp) / name).write_text("")
            (Path(tmp) / "hookshot").chmod(0o755)
            told, seen = [], []

            def before(game):
                seen.append(game)
                if len(seen) == 1:   # (while its menu is open, a second start is refused)
                    self.assertEqual(1, play.main([tmp], before))
                return False
            with mock.patch.object(play, "tell", told.append):
                self.assertEqual(0, play.main([tmp], before))
                self.assertEqual(1, len([t for t in told if "already running" in t]))
                self.assertEqual(0, play.main([tmp], before))
            self.assertEqual((2, 1), (len(seen), len(told)))


if __name__ == "__main__":
    unittest.main()
