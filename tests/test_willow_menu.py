"""builder/linux/willow_menu.py and willow_ids.py, Willow Woods' menu on Linux: its seed IDs are the game's own
(gpu/vk/oot_rando.h, compiled here), a new seed only ever goes to an empty save, and changing the save is all done or not at
all, whichever step fails. No game, no dialog: a folder made here."""
import importlib
import os
import random
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_ARGS = ["--cc", "gcc"]
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl, /proc)"}
CC = sys.argv[sys.argv.index("--cc") + 1] if "--cc" in sys.argv else "gcc"
if os.name != "nt":
    sys.path.insert(0, str(ROOT / "builder" / "linux"))
    ids, menu, play = (importlib.import_module(n) for n in ("willow_ids", "willow_menu", "willow_play"))

HEADER_PROGRAM = r"""
#include "%s"
int main(void) {   /* the table, then an ID for each line "<seed> <choice> <choice> ..." */
    for (int i = 0; i < OOT_RANDO_N; i++) {
        printf("%%s\t%%s", oot_rando_settings[i].key, oot_rando_settings[i].label);
        for (int c = 0; c < oot_rando_settings[i].count; c++) printf("\t%%s", oot_rando_settings[i].choices[c]);
        printf("\n");
    }
    printf("--\n");
    OotRando r;
    char id[OOT_RANDO_ID_TEXT];
    while (memset(&r, 0, sizeof r), scanf("%%d", &r.seed) == 1) {
        for (int i = 0; i < OOT_RANDO_N; i++) if (scanf("%%d", &r.v[i]) != 1) return 1;
        oot_rando_id(&r, id);
        printf("%%s\n", id);
    }
    return 0;
}
"""


@unittest.skipIf(os.name == "nt", "Linux's menu")
class SeedIDs(unittest.TestCase):
    def test_the_table_and_the_ids_are_the_games(self):
        rows, rng, asked = ids.table(), random.Random(20261128), []
        for n in range(400):   # (every form: the settings past a place left at 0)
            last = rng.choice((0, 5, 16, 17, 28, 29, 41, 42, 53, 54, len(rows)))
            asked.append((rng.choice((0, 1, ids.SEED_MAX, rng.randint(0, ids.SEED_MAX))),
                          [rng.randrange(len(c)) if i < last else 0 for i, (_, _, c) in enumerate(rows)]))
        with tempfile.TemporaryDirectory(prefix="willow-ids-") as tmp:
            source, exe = Path(tmp) / "ids.c", Path(tmp) / "ids"
            source.write_text(HEADER_PROGRAM % (ROOT / "gpu" / "vk" / "oot_rando.h").as_posix(), encoding="utf-8")
            subprocess.run([CC, "-std=c11", "-w", str(source), "-o", str(exe)], check=True)
            said = subprocess.run([str(exe)], input="\n".join("%d %s" % (s, " ".join(map(str, v))) for s, v in asked),
                                  capture_output=True, text=True, check=True).stdout
        table, made = said.split("--\n")
        self.assertEqual([tuple(line.split("\t")) for line in table.splitlines()],
                         [(k, label, *choices) for k, label, choices in rows])
        made = made.split()
        self.assertEqual(len(asked), len(made))
        self.assertEqual({15, 20, 25, 30, 35}, {len(i.replace("-", "")) for i in made})
        for (seed, values), want in zip(asked, made):
            picks = {row[0]: v for row, v in zip(rows, values)}
            self.assertEqual(want, ids.make(seed, picks))
            self.assertEqual((seed, picks), ids.read(" " + want.lower().replace("0", "o").replace("1", "l") + "\n"))

    def test_a_wrong_id_is_refused(self):
        good = ids.make(12345, {"rando_chests": 3})
        typo = ("2" if good[0] != "2" else "3") + good[1:]
        for text in ("", "hello!", good[:-1], good + "0", typo, "0" * 36, "U" + good[1:], "١" * 15, "0" * 15):
            with self.subTest(text=text), self.assertRaises(ids.BadID):
                ids.read(text)

    def test_settings_are_said_in_words(self):
        self.assertEqual("- Chests: Overworld -> All", play.say_change("rando_chests", "1", "3"))
        self.assertEqual("- Seed number: 5 -> 9", play.say_change("rando_seed", "5", "9"))
        self.assertEqual("- Chests: Off -> 77", play.say_change("rando_chests", "0", "77"))


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Saves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-menu-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "game"
        self.game = str(self.dir)
        self.put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\nrando_start_items=KS\npad_a=1\n")
        # (as Windows writes it: its line ends, a slot's number before its name, a save beyond the ten without one)
        self.put("user/save_slots/save_rando.txt", "Save 3\r\n1|Save 1\r\n2|Owl\r\n3|Save 3\r\nExtra\r\n")
        self.put("user/save_rando/acc/progress.sav", "three")
        self.put("rando/collected.txt", "three's record")
        self.put("mods/rando-seed/romfs/a.bin", "seed five")
        self.put("mods/rando-seed/rando_manifest.txt", "romfs/a.bin\n")
        self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 5 chests 3\n")   # (what the seed tool writes last)
        self.put("mods/rando-seed/only_five.txt", "five")
        self.put("user/save_slots/save_rando/Owl/acc/progress.sav", "owl")
        self.put("user/save_slots/save_rando/Owl.collected.txt", "owl's record")
        self.put("user/save_slots/seeds/Owl.txt", "rando_seed=7\nrando_chests=1\n")
        self.put("user/save_slots/seeds/Owl/romfs/a.bin", "seed seven")
        self.put("user/save_slots/seeds/Owl/rando_manifest.txt", "romfs/a.bin\n")
        self.put("user/save_slots/seeds/Owl/rando_stamp.txt", "placement 50 seed 7 chests 1\n")
        self.put("user/save_slots/save_rando/Extra/acc/progress.sav", "extra")
        play.seed_keep(self.game, "Save 3")
        told = mock.patch.object(play, "tell", lambda text: self.told.append(text))
        noticed = mock.patch.object(menu, "notice", lambda text: None)
        self.told = []
        for patch in (told, noticed):
            patch.start()
            self.addCleanup(patch.stop)

    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read(self, name):
        return (self.dir / name).read_bytes().decode("utf-8")

    def tree(self):
        """every file but the stage's and a write's own .part"""
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*")
                if p.is_file() and "willow_stage" not in p.parts and p.suffix != ".part"}

    def answers(self, *left):
        left, self.asked = list(left), []

        def ask(title, text, choices=None, *rest):
            self.asked.append((title, text, choices))
            return left.pop(0)
        return ask

    def made(self, game, script, mod, on, log):
        now = play.values(play.seed_lines(game))
        self.put("mods/rando-seed/romfs/a.bin", "a new seed")
        self.put("mods/rando-seed/rando_manifest.txt", "romfs/a.bin\n")
        self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed %s chests %s\n" % (now["rando_seed"], now.get("rando_chests", "0")))
        return None

    def test_the_list_is_read_as_windows_writes_it(self):
        current, names, slots = menu.saves(self.game)
        self.assertEqual(("Save 3", ["Save 1", "Owl", "Save 3", "Extra"]), (current, names))
        self.assertEqual({"save 1": 1, "owl": 2, "save 3": 3}, slots)
        (self.dir / "user/save_slots/save_rando.txt").unlink()
        current, names, slots = menu.saves(self.game)
        self.assertEqual("Save 1", current)
        self.assertEqual(["Save %d" % n for n in range(1, 11)] + ["Extra", "Owl"], names)
        self.assertEqual(10, len(slots))

    def test_there_and_back_changes_nothing(self):
        before = self.tree()
        menu.switch(self.game, "Owl")
        self.assertEqual("owl", self.read("user/save_rando/acc/progress.sav"))
        self.assertEqual("owl's record", self.read("rando/collected.txt"))
        self.assertEqual("three", self.read("user/save_slots/save_rando/Save 3/acc/progress.sav"))
        self.assertEqual("three's record", self.read("user/save_slots/save_rando/Save 3.collected.txt"))
        self.assertEqual("seed seven", self.read("mods/rando-seed/romfs/a.bin"))
        self.assertFalse((self.dir / "mods/rando-seed/only_five.txt").exists())
        self.assertEqual("dlss=3\nrando_on=1\nrando_seed=7\nrando_chests=1\npad_a=1\n", self.read("hookshot_options.ini"))
        self.assertEqual("Owl\n1|Save 1\n2|Owl\n3|Save 3\nExtra\n", self.read("user/save_slots/save_rando.txt"))
        self.assertEqual(["rando-seed"], os.listdir(self.dir / "mods"), "nothing else the game would load as a mod")
        menu.switch(self.game, "save 3")
        after = self.tree()
        listed = "user/save_slots/save_rando.txt"
        self.assertEqual(before.pop(listed).replace(b"\r\n", b"\n"), after.pop(listed))
        self.assertEqual(before, after)

    def fail_each_step(self, act):
        """act run over and over, its 1st, 2nd, 3rd... file step failing: each time every file is as it was"""
        before, real = self.tree(), {n: getattr(os, n) for n in ("rename", "replace", "mkdir")}
        mods = sorted(os.listdir(self.dir / "mods"))
        for fail in range(1, 200):
            left = [fail]

            def step(name):
                def run(*args, **kwargs):
                    # (makedirs asks for folders that are there too, and takes any error then: not a step)
                    # (nor is taking the seed that was played away, once it is all over: that can wait for the next change)
                    there = name == "mkdir" and os.path.isdir(args[0]) or str(args[-1]).endswith("/mods/.d")
                    if not there and "willow_switching" not in str(args[-1]):
                        left[0] -= 1
                        if left[0] == 0:
                            raise OSError("step %d (%s) failed" % (fail, name))
                    return real[name](*args, **kwargs)
                return run
            with mock.patch.multiple(os, **{n: step(n) for n in real}):
                try:
                    act()
                    stopped = False
                except (OSError, menu.SaveError, menu.shutil.Error):
                    stopped = True
            if left[0] > 0:
                self.assertFalse(stopped)
                return fail - 1
            self.assertTrue(stopped, "step %d's failure was not noticed" % fail)
            self.assertEqual(before, self.tree(), "after step %d failed" % fail)
            self.assertEqual(mods, sorted(os.listdir(self.dir / "mods")), "after step %d failed" % fail)
            self.assertFalse(os.path.lexists(play.switching(self.game)))
        self.fail("it never ended")

    def test_whichever_step_of_a_change_fails_everything_is_put_back(self):
        self.assertGreater(self.fail_each_step(lambda: menu.switch(self.game, "Owl")), 8)
        self.assertEqual("owl", self.read("user/save_rando/acc/progress.sav"))

    def test_whichever_step_of_a_new_save_fails_everything_is_put_back(self):
        self.put("hookshot_options.ini", self.read("hookshot_options.ini").replace("rando_on=1", "rando_on=0"))
        lines = menu.new_lines(self.game, 9)
        self.assertGreater(self.fail_each_step(lambda: menu.switch(self.game, menu.free_save(self.game), lines)), 6)
        self.assertIn("rando_on=1", self.read("hookshot_options.ini"))

    def test_a_full_drive_changes_nothing_wherever_it_fills_and_locks_nothing(self):
        # (all that needs room is made before the first move: the seed's copy, each next text, and the plan)
        real_copy, real_write = play.copy_tree, play.write_lines
        for lines in (None, menu.new_lines(self.game, 9)):
            before, mods = self.tree(), os.listdir(self.dir / "mods")
            for fail in range(1, 20):
                left = [fail]

                def full(act, half):
                    def run(*args):
                        left[0] -= 1
                        if not left[0]:
                            half(*args)
                            raise OSError(28, "No space left on device")
                        return act(*args)
                    return run
                with self.subTest(new=lines is not None, fail=fail), \
                        mock.patch.object(play, "copy_tree", full(real_copy, lambda source, new: os.makedirs(new))), \
                        mock.patch.object(play, "write_lines", full(real_write, lambda path, text: None)):
                    try:
                        menu.switch(self.game, "Owl" if lines is None else menu.free_save(self.game), lines)
                    except OSError as e:
                        self.assertNotIsInstance(e, menu.SaveError)
                    if left[0] <= 0:
                        self.assertEqual((before, mods), (self.tree(), os.listdir(self.dir / "mods")))
                        self.assertFalse(os.path.lexists(play.switching(self.game)))
                        self.assertFalse(os.path.lexists(play.stage(self.game)))
                        self.assertEqual([], [p for p in self.dir.rglob("*") if p.name.endswith((".wnew", ".wold"))])
                if left[0] > 0:
                    break
            self.assertGreater(fail, 3)
            menu.switch(self.game, "Save 3")

    def contents(self):
        """every file's contents, wherever it is (the stage too), without the list, the settings and the marker"""
        found = []
        for p in self.dir.rglob("*"):
            if p.is_file() and not p.is_symlink() and p.name not in ("save_rando.txt", "hookshot_options.ini", "willow_switching.txt"):
                found.append(p.read_bytes())
        return found

    def test_one_move_back_that_fails_never_costs_the_only_copy_of_a_file(self):
        self.put("user/save_slots/save_rando/Owl.collected.txt", "owl's only record")
        self.put("user/save_slots/save_rando/Save 3.collected.txt", "an old record of three's")
        self.put("rando/collected.txt", "three's only record")
        options, listed = self.read("hookshot_options.ini"), self.read("user/save_slots/save_rando.txt")
        had, real, tried = self.contents() + [options.encode(), listed.encode()], os.rename, 0
        for fail in range(1, 14):
            copy = self.dir.parent / ("%s-before-%d" % (self.dir.name, fail))
            shutil.copytree(self.dir, copy, symlinks=True)
            back = [0]

            def rename(source, target):
                # (not what is taken away once it is over, and the plan is gone)
                if os.path.lexists(play.switching(self.game)) and (back[0] or str(source).endswith("save_rando.txt.wnew")):   # (the last move fails, then one of those back)
                    back[0] += 1
                    if back[0] in (1, fail + 1):
                        raise OSError(5, "Input/output error")
                return real(source, target)
            try:
                with mock.patch.object(os, "rename", rename), self.assertRaises((OSError, menu.SaveError)):
                    menu.switch(self.game, "Owl")
                now = [p.read_bytes() for p in self.dir.rglob("*") if p.is_file()]
                for data in had:
                    self.assertIn(data, now, "lost when move %d back failed" % fail)
                if back[0] > fail:
                    tried += 1
                    self.assertTrue(os.path.isfile(play.switching(self.game)), "not all is back: it stays locked")
            finally:
                shutil.rmtree(self.dir)
                real(copy, self.dir)
        self.assertGreater(tried, 8)

    def test_an_unfinished_seed_is_never_left_behind_or_kept(self):
        (self.dir / "mods/rando-seed/rando_stamp.txt").unlink()
        shutil.rmtree(self.dir / "user/save_slots/seeds")
        before = self.tree()
        options = self.read("hookshot_options.ini")
        self.put("hookshot_options.ini", options.replace("rando_on=1", "rando_on=0"))
        off = self.dir.parent / (self.dir.name + "-off")
        shutil.copytree(self.dir, off, symlinks=True)
        menu.switch(str(off), "Owl")   # (off: Play makes no seed, so it can't be asked for)
        shutil.rmtree(off)
        self.put("hookshot_options.ini", options)
        with self.assertRaises(menu.SaveError) as stopped:   # (a save with progress and none kept would come back to another's)
            menu.switch(self.game, "Owl")
        self.assertIn("isn't finished", str(stopped.exception))
        self.assertEqual(before, self.tree())
        self.assertFalse(os.path.lexists(play.switching(self.game)))
        self.assertFalse(os.path.lexists(play.stage(self.game)))

    def test_changing_saves_never_costs_the_only_whole_copy_of_a_seed(self):
        kept, mod = self.dir / "user/save_slots/seeds/Save 3", self.dir / "mods/rando-seed"
        menu.play.seed_keep(self.game, "Save 3")
        text = self.read("user/save_slots/seeds/Save 3.txt")
        number = next(line for line in text.splitlines() if line.startswith("rando_seed=")).partition("=")[2]
        chests = next((line.partition("=")[2] for line in text.splitlines() if line.startswith("rando_chests=")), "0")
        for folder in (kept, mod):
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "rando_manifest.txt").write_text("romfs/a.bin\n")
            (folder / "rando_stamp.txt").write_text("placement 50 seed %s chests %s\n" % (number, chests))
            (folder / "checks.txt").write_text("Forest|Chest|F|CA|1 2 3|-|00000000000000aa|Bow\n")   # (how it is told to be the same)
        (kept / "romfs/a.bin").unlink()   # (an older launcher's copy that stopped part way)
        whole = (mod / "romfs/a.bin").read_bytes()
        menu.switch(self.game, "Owl")
        self.assertEqual([whole, text], [(kept / "romfs/a.bin").read_bytes(), self.read("user/save_slots/seeds/Save 3.txt")])
        menu.switch(self.game, "Save 3")
        self.assertEqual(whole, (mod / "romfs/a.bin").read_bytes())
        # (not surely the same seed: it is set aside, so that a damaged copy never stops a change of save, and both stay)
        (kept / "romfs/a.bin").unlink()
        (mod / "rando_stamp.txt").write_text("placement 50 seed %s chests %s\n" % (number + "9", chests))
        before = {str(p.relative_to(mod)): p.read_bytes() for p in mod.rglob("*") if p.is_file()}
        half = {str(p.relative_to(kept)): p.read_bytes() for p in kept.rglob("*") if p.is_file()}
        menu.switch(self.game, "Owl")
        self.assertEqual("seed seven", self.read("mods/rando-seed/romfs/a.bin"))
        aside = self.dir / "user/willow_seeds_set_aside/0001"
        self.assertEqual(before, {str(p.relative_to(aside / "seed")): p.read_bytes() for p in (aside / "seed").rglob("*") if p.is_file()})
        self.assertEqual(half, {str(p.relative_to(kept)): p.read_bytes() for p in kept.rglob("*") if p.is_file()})
        self.assertEqual(text, (aside / "settings.txt").read_text())
        self.assertIn("Save 3", (aside / "why.txt").read_text())

    def test_undoes_that_all_fail_stop_everything_after(self):
        real, n = os.rename, [0]

        def rename(*args):
            n[0] += 1
            if n[0] >= 2:
                raise OSError("the disk is gone")
            return real(*args)
        with mock.patch.object(os, "rename", rename), self.assertRaises(menu.SaveError):
            menu.switch(self.game, "Owl")
        self.assertTrue(os.path.isfile(play.switching(self.game)))
        self.put("image.bin", "")
        self.put("hookshot", "#!/bin/sh\ntouch started\n")
        os.chmod(self.dir / "hookshot", 0o755)
        before, asked = self.tree(), []
        with mock.patch.object(play, "choose", lambda *question: asked.append(question)):   # (no answer)
            self.assertEqual(1, play.main([self.game], lambda game: self.fail("the menu is not shown")))
        self.assertIn("cut short", asked[-1][0])
        self.assertTrue(os.path.isfile(play.switching(self.game)))
        self.assertFalse((self.dir / "started").exists())
        self.assertEqual(before, {k: v for k, v in self.tree().items() if not k.endswith("willow_play.lock") and not k.startswith("backups/")})

    def test_saves_waiting_under_the_name_played_stop_the_change(self):
        self.put("user/save_slots/save_rando/save 3/acc/progress.sav", "another")
        before = self.tree()
        for act in (lambda: menu.switch(self.game, "Owl"), lambda: menu.switch(self.game, "nothing"),
                    lambda: menu.switch(self.game, "../../save"), lambda: menu.switch(self.game, "Owl", ["rando_seed=1"])):
            with self.assertRaises(menu.SaveError):
                act()
            self.assertEqual(before, self.tree())

    def test_a_new_seed_goes_to_an_empty_save_alone(self):
        before = self.tree()
        self.assertEqual("Save 1", menu.free_save(self.game))
        self.assertTrue(menu.menu(self.game, self.answers("new", "yes"), None, self.made))
        self.assertIn('"Save 3" is kept as it is', self.asked[1][1])
        self.assertEqual("no", self.asked[1][2][0][0], "Cancel is the first choice")
        self.assertEqual("Save 1", menu.saves(self.game)[0])
        self.assertEqual([], [f for f in (self.dir / "user/save_rando").rglob("*")])
        self.assertFalse((self.dir / "rando/collected.txt").exists())
        self.assertNotIn("rando_seed=5\n", self.read("hookshot_options.ini"))
        self.assertIn("rando_chests=3\n", self.read("hookshot_options.ini"))
        self.assertEqual("a new seed", self.read("user/save_slots/seeds/Save 1/romfs/a.bin"))
        menu.switch(self.game, "Save 3")
        after = self.tree()
        for name in before:
            if name != "user/save_slots/save_rando.txt":
                self.assertEqual(before[name], after[name], name)
        self.assertEqual("Save 4", (self.put("user/save_slots/save_rando.txt", "Save 3\n3|Save 3\n4|Save 4\n"),
                                    menu.free_save(self.game))[1], "not Save 1: it has a seed now")

    def test_a_new_player_chooses_a_preset_for_the_first_seed(self):
        # (2026-11-28, the first install from the AppImage: with no settings yet, New seed made none, "Are Chests off?")
        layout = importlib.import_module("willow_layout")
        for options in ("", "dlss=3\n", "rando_on=0\nrando_chests=0\n"):
            for number, (name, _) in enumerate(layout.PRESETS):
                with self.subTest(options=options, name=name):
                    with tempfile.TemporaryDirectory(prefix="willow-new-") as tmp:
                        self.dir, self.game = Path(tmp), tmp
                        (self.dir / "user").mkdir()
                        if options:
                            self.put("hookshot_options.ini", options)
                        self.assertTrue(menu.menu(tmp, self.answers("new", str(number), "yes"), None, self.made))
                        self.assertEqual((layout.preset(number), []), menu.settings_now(tmp))
                        self.assertTrue(play.rando_on(tmp))
                        self.assertEqual("dlss=3" in options, "dlss=3" in self.read("hookshot_options.ini"))
        self.assertEqual(["Beginner", "Standard", "Everything shuffled"], [c[1].partition(" (")[0] for c in self.asked[1][2][:3]])

    def test_a_new_player_can_choose_each_setting_or_nothing(self):
        self.put("hookshot_options.ini", "dlss=3\n")
        before, windows = self.tree(), []
        for left in (("new", None, None), ("new", "0", "no", None), ("new", "settings", None)):
            with self.subTest(answers=left):
                self.assertFalse(menu.menu(self.game, self.answers(*left), None, self.made, windows.append))
                self.assertEqual(before, self.tree())
        self.assertEqual(1, len(windows), "the settings' window")

    def test_settings_that_are_there_are_used_without_a_question(self):
        self.put("hookshot_options.ini", "rando_on=0\nrando_seed=5\nrando_skulltulas=1\n")
        self.assertTrue(menu.menu(self.game, self.answers("new", "yes"), None, self.made))
        self.assertIn("rando_skulltulas=1\n", self.read("hookshot_options.ini"))

    def new_folder(self, options=""):
        tmp = tempfile.TemporaryDirectory(prefix="willow-new-")
        self.addCleanup(tmp.cleanup)
        self.dir, self.game = Path(tmp.name), tmp.name
        (self.dir / "user").mkdir()
        if options:
            self.put("hookshot_options.ini", options)

    def test_play_with_the_randomizer_off_offers_it_first(self):
        # (2026-11-28: a first install's Play started the normal game, and asked nothing)
        layout = importlib.import_module("willow_layout")
        for options in ("", "dlss=3\n", "rando_on=0\n"):
            for number in range(len(layout.PRESETS)):
                with self.subTest(options=options, number=number):
                    self.new_folder(options)
                    self.assertTrue(menu.menu(self.game, self.answers("play", str(number), "yes"), None, self.made))
                    self.assertEqual((layout.preset(number), []), menu.settings_now(self.game))
                    self.assertTrue(play.rando_on(self.game))
                    self.assertEqual("no", self.asked[2][2][0][0], "the seed is still confirmed")
        tags = [tag for tag, _ in self.asked[1][2]]
        self.assertEqual(["0", "1", "2", "settings", "off"], tags, "Beginner first, the normal game last")

    def test_play_with_settings_chosen_offers_those_first(self):
        self.put("hookshot_options.ini", "rando_on=0\nrando_seed=5\nrando_chests=3\nrando_start_items=KS\n")
        before = self.tree()
        self.assertTrue(menu.menu(self.game, self.answers("play", "mine", "yes"), None, self.made))
        self.assertEqual(["mine", "0", "1", "2", "settings", "off"], [tag for tag, _ in self.asked[1][2]])
        self.assertIn("rando_chests=3\n", self.read("hookshot_options.ini"))
        self.assertIn("rando_start_items=KS\n", self.read("hookshot_options.ini"))
        self.assertEqual("Save 1", menu.saves(self.game)[0])
        menu.switch(self.game, "Save 3")
        self.assertEqual(before["user/save_rando/acc/progress.sav"], self.tree()["user/save_rando/acc/progress.sav"])
        self.assertEqual(before["user/save_slots/save_rando/Owl/acc/progress.sav"],
                         self.tree()["user/save_slots/save_rando/Owl/acc/progress.sav"])

    def test_play_without_the_randomizer_is_chosen_on_purpose_and_asked_again(self):
        self.new_folder("dlss=3\n")
        before = self.tree()
        for _ in range(2):
            self.assertTrue(menu.menu(self.game, self.answers("play", "off"), None, self.made))
            self.assertEqual(before, self.tree())

    def test_play_cancelled_goes_back_to_the_menu_and_changes_nothing(self):
        for options in ("", "rando_on=0\nrando_chests=3\n"):
            self.new_folder(options)
            before, windows = self.tree(), []
            for left in (("play", None, None), ("play", "0", "no", None), ("play", "0", None, None),
                         ("play", "settings", None)):
                with self.subTest(options=options, answers=left):
                    self.assertFalse(menu.menu(self.game, self.answers(*left), None, self.made, windows.append))
                    self.assertEqual("play", self.asked[-1][2][0][0], "the menu again")
                    self.assertEqual(before, self.tree())
            self.assertEqual(1, len(windows))

    def test_play_after_a_seed_that_could_not_be_made_starts_nothing(self):
        self.new_folder()
        self.assertFalse(menu.menu(self.game, self.answers("play", "0", "yes", None), None, lambda *a: "no zstandard"))
        self.assertFalse(play.rando_on(self.game))
        self.assertIn("no zstandard", self.told[0])

    def test_play_with_the_randomizer_on_asks_nothing(self):
        before = self.tree()
        self.assertTrue(menu.menu(self.game, self.answers("play"), None, self.made))
        self.assertEqual((1, before), (len(self.asked), self.tree()))

    def test_another_game_is_offered_only_where_there_is_a_way_to_open_it(self):
        before = self.tree()
        self.assertFalse(menu.menu(self.game, self.answers(None), None, self.made))
        self.assertNotIn("other", [tag for tag, _ in self.asked[0][2]])
        went = [False, True]
        self.assertFalse(menu.menu(self.game, self.answers("other", "other"), None, self.made, others=lambda: went.pop(0)))
        self.assertEqual(([], 2), (went, len(self.asked)), "cancelled, the menu is there again; chosen, it ends")
        self.assertEqual("Choose another game or install…", dict(self.asked[0][2])["other"])
        self.assertEqual("play", self.asked[0][2][0][0])
        self.assertEqual(before, self.tree())

    def test_a_save_with_a_seed_or_a_record_is_not_free(self):
        self.put("user/save_slots/seeds/save 1.txt", "rando_seed=3\n")
        self.assertEqual("Save 11", menu.free_save(self.game))
        self.put("user/save_slots/save_rando/Save 11.collected.txt", "left")
        self.assertEqual("Save 12", menu.free_save(self.game))

    def test_no_is_no(self):
        before = self.tree()
        for left in ((None,), ("new", None, None), ("new", "no", None), ("save", None, None), ("save", "2", "no", None),
                     ("save", "2", None, None), ("paste", None)):
            with self.subTest(answers=left):
                self.assertFalse(menu.menu(self.game, self.answers(*left), lambda *a: None, self.made))
                self.assertEqual(before, self.tree())

    def test_a_seed_that_could_not_be_made_puts_the_save_before_back(self):
        for on in ("1", "0"):
            for tool in (lambda *a: "no zstandard", lambda *a: None):   # (it failed; it made nothing)
                with self.subTest(on=on):
                    self.put("hookshot_options.ini", "dlss=3\nrando_on=%s\nrando_seed=5\nrando_chests=3\n"
                                                     "rando_start_items=KS\npad_a=1\n" % on)
                    self.put("user/save_slots/save_rando.txt", "Save 3\n1|Save 1\n2|Owl\n3|Save 3\nExtra\n")
                    before = self.tree()
                    self.assertFalse(menu.menu(self.game, self.answers("new", "yes", None), None, tool))
                    self.assertEqual(before, self.tree())
                    self.assertIn('"Save 3" is the save played, as before', self.told[-1])

    # ---- Archipelago (willow_ap.py; the owner, 2026-12-04) ----
    def ap_file(self, name="game.apww.json", slot="Owner", seed="69499879281100369370"):
        self.put("elsewhere/" + name, '{"format": "willow-woods-archipelago", "slot": "%s", "seed": "%s", "receive": {}}' % (slot, seed))
        return str(self.dir / "elsewhere" / name)

    def test_an_archipelago_game_goes_to_a_new_empty_save(self):
        chosen = self.ap_file()
        before = self.tree()
        with mock.patch.object(menu.ap, "pick_file", lambda: chosen):
            self.assertTrue(menu.menu(self.game, self.answers("archipelago", "other", "yes"), None, self.made))
        self.assertEqual("Save 1", menu.saves(self.game)[0], "the Archipelago seed is a new game's")
        self.assertIn('"Save 3" is kept as it is', self.asked[2][1])
        self.assertEqual("no", self.asked[2][2][0][0], "Cancel is the first choice")
        self.assertEqual(self.read("elsewhere/game.apww.json"), self.read("rando/archipelago.apww.json"))
        self.assertFalse((self.dir / "rando/archipelago.apww.json.before").exists())
        self.assertEqual("Playing Owner's Archipelago game, seed 694998...", menu.ap.status(self.game))
        menu.switch(self.game, "Save 3")
        after = self.tree()
        for name in before:
            if name != "user/save_slots/save_rando.txt":
                self.assertEqual(before[name], after[name], name)

    def test_an_archipelago_seed_that_could_not_be_made_changes_nothing(self):
        chosen = self.ap_file()
        for problem, words in (("a long tale ... or leave Archipelago (rando_seed.py --ap-leave: the game folder's", "other Randomizer settings"),
                               ("no zstandard", "could not be made")):
            with self.subTest(problem=problem):
                before = self.tree()
                with mock.patch.object(menu.ap, "pick_file", lambda: chosen):
                    self.assertFalse(menu.menu(self.game, self.answers("archipelago", "other", "yes", None), None, lambda *a: problem))
                self.assertEqual(before, self.tree())
                self.assertIn(words, self.told[-1])
                self.assertIn('"Save 3" is the save played, as before', self.told[-1])

    def test_a_file_that_is_not_archipelagos_is_refused(self):
        self.put("elsewhere/x.apww.json", '{"format": "something else"}')
        before = self.tree()
        with mock.patch.object(menu.ap, "pick_file", lambda: str(self.dir / "elsewhere/x.apww.json")):
            self.assertFalse(menu.menu(self.game, self.answers("archipelago", "other", None), None, self.made))
        self.assertEqual(before, self.tree())
        self.assertIn("not a Willow Woods file from Archipelago", self.told[-1])

    def test_leaving_archipelago_sets_its_file_aside_and_new_seed_waits_for_it(self):
        self.put("rando/archipelago.apww.json", self.read_ap(self.ap_file()))
        self.assertFalse(menu.menu(self.game, self.answers("new", None), None, self.made))
        self.assertIn("leave it first", self.told[-1])
        self.assertIn("Archipelago: Playing Owner's", [w for t, w in self.asked[0][2] if t == "archipelago"][0])
        with mock.patch.object(menu, "inform", lambda *a: None):   # (no dialog opened by a test)
            self.assertFalse(menu.menu(self.game, self.answers("archipelago", "leave", "yes", None), None, self.made))
        self.assertFalse((self.dir / "rando/archipelago.apww.json").exists())
        self.assertTrue((self.dir / "rando/archipelago.apww.json.left").exists())
        self.assertIsNone(menu.ap.status(self.game))

    def test_make_my_files_asks_a_name_and_runs_the_seed_tool(self):
        ran, typed = [], iter(["a:b", " Link ", None])
        with mock.patch.object(menu.ap, "setup", lambda game, name, *a, **k: ran.append(name)), \
             mock.patch.object(menu, "inform", lambda *a: None), mock.patch.object(menu, "notice", lambda *a: None):
            self.assertFalse(menu.menu(self.game, self.answers("archipelago", "setup", None), lambda *a: next(typed), self.made))
        self.assertEqual(["Link"], ran)
        self.assertIn("1 to 16 letters", self.told[-1])
        self.assertIn(("setup", "Make my files for Archipelago…"), self.asked[1][2])

    def read_ap(self, path):
        return Path(path).read_text(encoding="utf-8")

    def test_a_pasted_id_is_the_new_saves_settings(self):
        self.put("hookshot_options.ini", self.read("hookshot_options.ini") + "rando_import=XXXXX\n")
        wanted = ids.make(4242, {"rando_chests": 1, "rando_no_logic": 1})
        self.assertTrue(menu.menu(self.game, self.answers("paste", "yes"), lambda *a: wanted.lower(), self.made))
        self.assertIn(wanted, self.asked[1][1])
        self.assertIn("starting items", self.asked[1][1])
        self.assertEqual(wanted, menu.id_of(play.seed_lines(self.game)))
        options = self.read("hookshot_options.ini")
        self.assertIn("rando_start_items=KS\n", options)
        self.assertNotIn("rando_import", options)
        self.assertEqual(1, options.count("rando_chests="))
        self.assertIn("rando_on=1\n", options)

    def test_a_wrong_id_changes_nothing(self):
        before = self.tree()
        self.assertFalse(menu.menu(self.game, self.answers("paste", None), lambda *a: "12345-12345-12345", self.made))
        self.assertIn("That is not a seed ID", self.told[-1])
        self.assertEqual(before, self.tree())

    def test_the_id_shown_is_the_saves_own(self):
        shown = []
        self.put("hookshot_options.ini", "rando_on=1\nrando_seed=99\nrando_chests=1\n")
        menu.menu(self.game, self.answers("id", None), lambda title, text, value: shown.append(value), self.made)
        self.assertEqual([ids.make(5, {"rando_chests": 3})], shown)

    def test_choosing_a_save_then_play(self):
        self.assertTrue(menu.menu(self.game, self.answers("save", "1", "play"), None, self.made))
        self.assertEqual(["Owl", "Extra   (no seed of its own kept)"], [words for _, words in self.asked[1][2]])
        self.assertEqual("Owl", menu.saves(self.game)[0])

    def test_a_line_typed(self):
        for code, out, want in ((0, " ABC \n", "ABC"), (1, "ABC\n", None), (0, "", "")):
            self.assertEqual(want, menu.ask_text("t", "x", which=lambda n: n == "kdialog",
                                                 run=lambda *a, **k: SimpleNamespace(returncode=code, stdout=out)))
        self.assertIsNone(menu.ask_text("t", "x", which=lambda n: None))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
