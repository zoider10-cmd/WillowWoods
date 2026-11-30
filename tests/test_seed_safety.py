"""No seed is lost, replaced by half a seed or mixed with another's, whatever is played or changed: tests/seed_cases.py's cases on
Linux's menu, and Linux's own. No game, no dialog, no seed tool: folders made here.

python -I -B tests/test_seed_safety.py"""
import errno
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl)"}
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "builder" / "linux")]
import seed_cases  # noqa: E402

if os.name != "nt":
    import willow_menu as menu  # noqa: E402
    import willow_play as play  # noqa: E402

# (no check here can open a window, whatever it or the code does wrong: no dialog program is found, and there is no screen)
QUIET = mock.patch.dict(os.environ, {"PATH": "/nonexistent"})


def setUpModule():
    QUIET.start()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        os.environ.pop(name, None)


def tearDownModule():
    QUIET.stop()


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-seeds-")
        self.addCleanup(self.tmp.cleanup)
        self.told, self.asked, self.count = [], [], 0
        for module, name in ((play, "tell"), (menu, "notice")):
            patch = mock.patch.object(module, name, self.told.append)
            patch.start()
            self.addCleanup(patch.stop)

    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def seed(self, at, seed):
        number, body, items, wrong = seed
        for name in ("a", "b"):
            self.put("%s/romfs/%s.bin" % (at, name), body)
        self.put(at + "/rando_manifest.txt", "romfs/a.bin\nromfs/b.bin\n")
        words = wrong[6:] if wrong.startswith("stamp ") else ""
        self.put(at + "/rando_stamp.txt", "placement 51 seed %d chests 3 keys 0%s\nfixes 110\n" % (number, words and " " + words))
        self.put(at + "/checks.txt", "".join("F|C%d|F|CA|1 2 3|-|%016x|%s\n" % (i, i, item) for i, item in enumerate(items)))
        for word, name in (("no b", "romfs/b.bin"), ("no stamp", "rando_stamp.txt"), ("no list", "rando_manifest.txt"), ("no checks", "checks.txt")):
            if word in wrong:
                (self.dir / at / name).unlink()

    def make(self, c):
        self.count += 1
        self.dir = Path(self.tmp.name) / str(self.count)
        self.game = str(self.dir)
        self.put("hookshot_options.ini", "dlss=3\nrando_on=%d\n%spad_a=1\n" % (c["on"], c["options"]))
        self.put("user/save_slots/save_rando.txt", "A\n1|A\n2|B\n")
        (self.dir / "user/save_rando").mkdir(parents=True)
        if c["progress"]:
            self.put("user/save_rando/x/progress.sav", "A's")
        self.put("rando/collected.txt", "A's record")
        self.put("user/save_slots/save_rando/B/x/progress.sav", "B's")
        self.put("user/save_slots/save_rando/B.collected.txt", "B's record")
        for name, text in c["settings"].items():
            self.put("user/save_slots/seeds/%s.txt" % name, text)
        for at, seed in [("user/save_slots/seeds/" + n, s) for n, s in c["kept"].items()] + list(c["left"].items()):
            self.seed(at, seed)
        if c["live"]:
            self.seed("mods/rando-seed", c["live"])

    def tree(self):
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*")
                if p.is_file() and not p.name.startswith("last_")}

    def body(self, at):
        """the body of the seed there, by its first file; None: none"""
        try:
            return (self.dir / at / "romfs" / "a.bin").read_text(encoding="utf-8")
        except OSError:
            return None

    def whole(self):
        """the bodies of the whole seeds there are, wherever they are (by this check's own look at them, never the code's)"""
        found = []
        for a in self.dir.rglob("romfs/a.bin"):
            b, top = a.with_name("b.bin"), a.parent.parent
            if b.is_file() and a.read_bytes() == b.read_bytes() != b"" and all(
                    (top / n).is_file() and (top / n).stat().st_size for n in ("rando_stamp.txt", "rando_manifest.txt", "checks.txt")):
                found.append(a.read_text(encoding="utf-8"))
        return found

    def aside(self):
        """the bodies of the seeds that are in no place the game or the menu uses"""
        used = {self.dir / "mods/rando-seed", self.dir / "user/save_slots/seeds/A", self.dir / "user/save_slots/seeds/B"}
        return sorted(a.read_text(encoding="utf-8") for a in self.dir.rglob("romfs/a.bin") if a.parent.parent not in used)

    def ask(self, *answers):
        left = list(answers)

        def asked(title, text, choices):
            self.asked.append((title, text))
            answer = left.pop(0) if left else None
            self.assertIn(answer, [None] + [tag for tag, _ in choices], title)
            return answer
        return asked

    def tool(self, does):
        def ran(game, script, mod, on, log):
            if script != "rando_seed.py" or does == "nothing":
                return None
            if does == "fails":
                return "no zstandard"
            number = int(play.values(play.seed_lines(game))["rando_seed"])
            shutil.rmtree(self.dir / "mods/rando-seed", ignore_errors=True)
            if does in ("none", "gone"):
                return None if does == "none" else "it was killed"
            self.seed("mods/rando-seed", (number, "MADE %d" % number, seed_cases.X if does == "again" else ("Other",) * 4,
                                          "no b, no stamp" if does == "half" else ""))
            return "it was killed" if does == "half" else None
        return ran

    def do(self, c):
        if c["do"] == "switch":
            menu.switch(self.game, "B")
            return None
        return play.prepare(self.game, self.ask(*c["answers"]), self.tool(c["tool"]))


class Cases(Base):
    def test_every_shared_case(self):
        for c in seed_cases.CASES:
            with self.subTest(c["name"]):
                self.make(c)
                before, whole = self.tree(), self.whole()
                want, started = c["want"], self.do(c)
                lost = sorted(set(whole) - set(self.whole()) - set(c["may_go"]))
                self.assertEqual([], lost, "a whole seed was lost")
                if "started" in want:
                    self.assertEqual(want["started"], started)
                if want.get("same"):
                    self.assertEqual(before, self.tree())
                if "live" in want:
                    self.assertEqual(want["live"], self.body("mods/rando-seed"))
                for name, body in want.get("kept", {}).items():
                    self.assertEqual(body, self.body("user/save_slots/seeds/" + name), name)
                if "aside" in want:
                    self.assertEqual(sorted(want["aside"]), self.aside())

    def test_again_and_again_sets_nothing_more_aside(self):
        for c in seed_cases.CASES:
            if c["do"] != "play" or not c["want"].get("started"):
                continue
            with self.subTest(c["name"]):
                self.make(c)
                self.do(c)
                once = self.aside()
                for _ in range(3):
                    play.prepare(self.game, self.ask("yes", "yes"), self.tool(c["tool"]))
                self.assertEqual(once, self.aside())


class Linux(Base):
    def test_looking_changes_nothing(self):
        for left in ("A", "B"):
            self.make(seed_cases.case("look", live=(5, "FIVE", seed_cases.X, ""), kept={"A.old": (5, "FIVE", seed_cases.X, "")},
                                      settings={"A": seed_cases.ON % 5}))
            os.rename(self.dir / "user/save_slots/seeds/A.old", self.dir / ("user/save_slots/seeds/%s.old" % left))
            self.put("user/save_slots/seeds/B.txt.was", seed_cases.ON % 5)
            before = self.tree()
            for name in ("A", "B"):
                menu.kept(self.game, name)
                play.seed_differs(self.game, name)
                menu.seed_of(self.game, name)
            menu.free_save(self.game)
            menu.saves(self.game)
            self.assertEqual(before, self.tree())

    def test_a_live_seed_left_under_its_waiting_name_is_never_lost(self):
        for c in seed_cases.CASES:
            if not c["live"] or c["live"][3] or "mods/.o" in c["left"]:
                continue
            with self.subTest(c["name"]):
                self.make(c)
                os.rename(self.dir / "mods/rando-seed", self.dir / "mods/.o")   # (a swap stopped between its two renames)
                whole, before = self.whole(), self.tree()
                started = self.do(c)
                self.assertEqual([], sorted(set(whole) - set(self.whole()) - set(c["may_go"])))
                if c["want"].get("same"):
                    self.assertEqual((False, before), (started, self.tree()))
                elif "live" in c["want"]:
                    self.assertEqual(c["want"]["live"], self.body("mods/rando-seed"))

    def test_mods_on_another_drive_is_no_dead_end(self):
        real = {n: getattr(os, n) for n in ("rename", "replace")}

        def apart(name):
            def run(source, target, **more):
                if ("/mods/" in str(source)) != ("/mods/" in str(target)):
                    raise OSError(errno.EXDEV, "Invalid cross-device link")
                return real[name](source, target, **more)
            return run
        for c in seed_cases.CASES:
            if c["want"].get("live") is None or c["name"].startswith("switch: the only whole seed, left"):
                continue
            with self.subTest(c["name"]):
                self.make(c)
                whole = self.whole()
                with mock.patch.multiple(os, **{n: apart(n) for n in real}):
                    self.do(c)
                self.assertEqual(c["want"]["live"], self.body("mods/rando-seed"))
                self.assertEqual([], sorted(set(whole) - set(self.whole()) - set(c["may_go"])))
                self.assertEqual([], [n for n in os.listdir(self.dir / "mods") if n[0] != "." and n != "rando-seed"],
                                 "the game would load it as a mod")

    def test_a_new_seed_that_fails_costs_nothing(self):
        # (a save with no progress, whose own copy is half: its whole seed is only the one there is)
        self.make(seed_cases.case("new", progress=False, settings={"A": seed_cases.ON % 5},
                                  kept={"A": (5, "HALF", seed_cases.X, "no b")}, live=(5, "FIVE", seed_cases.Y, "")))
        self.assertEqual("no zstandard", menu.new_save(self.game, menu.free_save(self.game), ["rando_seed=8", "rando_chests=3"],
                                                       self.tool("fails")))
        self.assertIn("FIVE", self.whole())

    def test_a_new_seed_waits_when_going_back_would_lose_what_the_save_is_played_on(self):
        # (found by test_seed_random.py: played after "Start anyway" on a seed that isn't the settings' own, so none is kept. When
        #  the new one failed, the save came back with no seed, and its items moved at its next Play with nobody asked)
        self.make(seed_cases.case("new", options=seed_cases.ON % 9, live=(5, "FIVE", seed_cases.X, ""), settings={"B": seed_cases.ON % 7},
                                  kept={"B": (7, "SEVEN", seed_cases.X, "")}))
        before = self.tree()
        ran = []
        said = menu.new_save(self.game, menu.free_save(self.game), ["rando_seed=8", "rando_chests=3"], lambda *a: ran.append(a))
        self.assertIn("Choose Play first", said)
        self.assertEqual((before, []), (self.tree(), ran))
        menu.switch(self.game, "B")   # (it's no dead end: another save can be chosen, and what there was is set aside)
        self.assertEqual(["FIVE"], self.aside())

    def test_the_game_opened_during_a_question_stops_every_change(self):
        for c in seed_cases.CASES:
            if not c["answers"] or not c["want"].get("started"):
                continue
            with self.subTest(c["name"]):
                self.make(c)
                opened, ran, at = [False], [], []
                answer, tool = self.ask(*c["answers"]), self.tool(c["tool"])

                def ask(*question):
                    opened[0] = True   # (while it is asked)
                    at.append(self.tree())
                    return answer(*question)

                def run(*what):
                    ran.append(opened[0])
                    return tool(*what)
                with mock.patch.object(play, "game_exe", lambda game: "/there/hookshot"), \
                        mock.patch.object(play, "running", lambda exe: opened[0]):
                    try:
                        self.assertFalse(play.prepare(self.game, ask, run))
                    except OSError as e:
                        self.assertIn("is open", str(e))
                self.assertEqual(at[0], self.tree())
                self.assertNotIn(True, ran)

    def test_the_game_open_stops_a_change_of_save(self):
        c = next(c for c in seed_cases.CASES if c["name"] == "a healthy change of save")
        self.make(c)
        before = self.tree()
        with mock.patch.object(play, "game_exe", lambda game: "/there/hookshot"), \
                mock.patch.object(play, "running", lambda exe: True), self.assertRaises((OSError, menu.SaveError)) as stopped:
            menu.switch(self.game, "B")
        self.assertIn("is open", str(stopped.exception))
        self.assertEqual(before, self.tree())

    def test_a_seed_that_cannot_be_kept_can_be_tried_again(self):
        c = next(c for c in seed_cases.CASES if c["name"] == "a first Play keeps the seed")
        real = shutil.copytree
        for answers, started in ((("again", "again"), True), (("again", "no"), False), ((), False)):
            with self.subTest(answers=answers):
                self.make(c)
                self.asked.clear()

                def full(*args, **more):
                    if len(self.asked) < 2:
                        raise OSError(28, "No space left on device")
                    return real(*args, **more)
                with mock.patch.object(shutil, "copytree", full):
                    self.assertEqual(started, play.prepare(self.game, self.ask(*answers), self.tool("nothing")))
                self.assertEqual("FIVE" if started else None, self.body("user/save_slots/seeds/A"))

    def test_what_cannot_be_set_aside_is_never_replaced(self):
        real = shutil.copytree
        for c in seed_cases.CASES:
            if not c["want"].get("aside") or c["left"] or c["name"].startswith("keep:"):   # (those: the next test)
                continue
            with self.subTest(c["name"]):
                self.make(c)
                live, whole, ran, answer = self.body("mods/rando-seed"), self.whole(), [], self.ask(*c["answers"])

                def ask(title, *rest):
                    return "no" if title == "The seed could not be kept" else answer(title, *rest)

                def full(source, *args, **more):
                    if os.path.realpath(source) == os.path.realpath(play.seed_mod(self.game)):
                        raise OSError(28, "No space left on device")
                    return real(source, *args, **more)

                def tool(*what):
                    ran.append(what)
                with mock.patch.object(shutil, "copytree", full):
                    try:   # (it says so, or asks to try again: not answered here)
                        started = menu.switch(self.game, "B") or True if c["do"] == "switch" else \
                            play.prepare(self.game, ask, tool)
                    except (OSError, menu.SaveError):
                        started = False
                self.assertFalse(started)
                self.assertEqual((live, whole, []), (self.body("mods/rando-seed"), self.whole(), ran))
                self.assertFalse(os.path.lexists(play.switching(self.game)))

    def test_a_kept_seed_that_cannot_be_set_aside_is_never_replaced(self):
        real = shutil.copytree
        for c in seed_cases.CASES:
            if not c["name"].startswith("keep:") or "FIVE" not in c["want"].get("aside", ()) or c["left"]:
                continue
            with self.subTest(c["name"]):
                self.make(c)
                kept = os.path.realpath(self.dir / "user/save_slots/seeds/A")

                def full(source, *args, **more):
                    if os.path.realpath(source) == kept:
                        raise OSError(28, "No space left on device")
                    return real(source, *args, **more)
                with mock.patch.object(shutil, "copytree", full):
                    self.assertFalse(play.prepare(self.game, self.ask("no"), self.tool(c["tool"])))
                self.assertEqual("FIVE", self.body("user/save_slots/seeds/A"))
                self.assertEqual(seed_cases.ON % 5, self.tree()["user/save_slots/seeds/A.txt"].decode())

    def test_the_game_opened_during_the_last_question_is_not_started_again(self):
        self.make(seed_cases.CASES[0])
        opened = []

        def tool(game, script, *rest):
            return "no colours" if script == "rando_cosmetics.py" else None
        with mock.patch.object(play, "game_exe", lambda game: "/there/hookshot"), \
                mock.patch.object(play, "running", lambda exe: bool(opened)), self.assertRaises(OSError) as stopped:
            play.prepare(self.game, lambda *question: opened.append(1) or "yes", tool)
        self.assertIn("is open", str(stopped.exception))

    def test_a_copy_is_checked_and_on_the_drive_before_it_is_used(self):
        c = next(c for c in seed_cases.CASES if c["name"] == "own: the only copy of the seed there is, is set aside")
        real, rename = shutil.copytree, os.rename

        def wrong(source, new, *args, **more):   # (it calls itself for each folder in it)
            real(source, new, *args, **more)
            b = Path(new) / "b.bin"
            if b.exists():
                b.write_bytes(b.read_bytes()[::-1])   # (as long as it was, but wrong)
        self.make(c)
        before = self.tree()
        with mock.patch.object(shutil, "copytree", wrong), self.assertRaises(OSError):
            play.seed_own(self.game, "A")
        self.assertEqual(before, self.tree())
        synced, used, real_sync = [], [], play.sync_tree

        def files(top):
            return {str(p.relative_to(top)): p.read_bytes() for p in Path(top).rglob("*") if p.is_file()}

        def note(top):
            real_sync(top)
            synced.append(files(top))

        def move(source, target):
            if os.path.basename(source) == ".n":
                used.append(target)
                seed = os.path.join(source, "seed")
                self.assertIn(files(seed if os.path.isdir(seed) else source), synced, "used before it was on the drive")
            return rename(source, target)
        with mock.patch.object(play, "sync_tree", note), mock.patch.object(os, "rename", move):
            self.assertIsNone(play.seed_own(self.game, "A"))
        self.assertEqual(2, len(used), "the seed set aside, and the one put back")

    def test_a_folder_is_put_on_the_drive_at_once_or_file_by_file(self):
        self.make(seed_cases.CASES[0])
        top, synced, fsync = str(self.dir / "mods"), set(), os.fsync
        self.assertTrue(play.sync_drive(top))

        def note(fd):
            synced.add(os.readlink("/proc/self/fd/%d" % fd))
            return fsync(fd)
        with mock.patch.object(os, "fsync", note):
            play.sync_tree(top)
            self.assertEqual(set(), synced)
            with mock.patch.object(play, "sync_drive", lambda path: False):
                play.sync_tree(top)
        top = os.path.realpath(top)
        self.assertEqual({top} | {os.path.join(top, str(p.relative_to(self.dir / "mods"))) for p in (self.dir / "mods").rglob("*")}, synced)

        class Broken:   # (an error of the drive's own is never taken for "can't be done so here")
            @staticmethod
            def syncfs(fd):
                play.ctypes.set_errno(errno.EIO)
                return -1
        with mock.patch.object(play.ctypes, "CDLL", lambda *a, **k: Broken), self.assertRaises(OSError) as stopped:
            play.sync_tree(top)
        self.assertEqual(errno.EIO, stopped.exception.errno)

    def test_a_play_with_nothing_changed_copies_and_moves_nothing(self):
        # (a copy that is put on the drive took about 3 s for a real seed, and each Play made two)
        self.make(next(c for c in seed_cases.CASES if c["name"] == "a healthy Play"))
        self.assertTrue(play.prepare(self.game, self.ask(), self.tool("nothing")))
        before = {p: p.stat().st_ino for p in self.dir.rglob("*")}

        def never(*args, **more):
            self.fail("copied or moved: %s" % (args,))
        with mock.patch.object(shutil, "copytree", never), mock.patch.object(os, "rename", never), \
                mock.patch.object(os, "replace", never):
            self.assertTrue(play.prepare(self.game, self.ask(), self.tool("nothing")))
        self.assertEqual(before, {p: p.stat().st_ino for p in self.dir.rglob("*")})
        # (a setting that moves no item: the settings alone are written again)
        self.put("hookshot_options.ini", self.tree()["hookshot_options.ini"].decode() + "rando_hints=1\n")
        with mock.patch.object(shutil, "copytree", never):
            self.assertTrue(play.prepare(self.game, self.ask(), self.tool("nothing")))
        self.assertIn("rando_hints=1", (self.dir / "user/save_slots/seeds/A.txt").read_text())

    def test_settings_that_cannot_be_written_bring_the_seed_back(self):
        c = next(c for c in seed_cases.CASES if c["name"] == "own: another save's seed is kept already")
        self.make(c)
        before, real = self.tree(), play.write_lines

        def write(path, lines):
            if path == play.options_file(self.game):
                raise OSError(28, "No space left on device")
            return real(path, lines)
        with mock.patch.object(play, "write_lines", write), self.assertRaises(OSError):
            play.seed_own(self.game, "A")
        self.assertEqual(before, self.tree())

    def test_a_seed_left_in_mods_by_a_change_of_save_is_set_aside(self):
        for name in (".s", ".o"):
            with self.subTest(name):
                self.make(next(c for c in seed_cases.CASES if c["name"] == "a healthy change of save"))
                self.seed("mods/" + name, (3, "THREE", seed_cases.Y, ""))
                menu.switch(self.game, "B")
                self.assertEqual((["THREE"], "SEVEN"), (self.aside(), self.body("mods/rando-seed")))
                self.assertEqual(["rando-seed"], os.listdir(self.dir / "mods"))

    def test_a_save_with_such_a_name_is_told_from_what_a_stop_left(self):
        # (00f5dc54 let a copy wait as X.old: still found, but only when nothing says that it is a save of that name)
        for what in ("left", "its settings", "its other settings", "the list", "the first line", "its saves", "its record", "other letters"):
            with self.subTest(what):
                self.make(seed_cases.case("name", options=seed_cases.ON % 9, live=(9, "NINE", seed_cases.Y, ""),
                                          settings={"A": seed_cases.ON % 5}, left={"user/save_slots/seeds/A.old": (5, "FIVE", seed_cases.X, "")}))
                listed = "user/save_slots/save_rando.txt"
                if what in ("its settings", "its other settings"):
                    self.put("user/save_slots/seeds/A.old.txt" + (".was" if what != "its settings" else ""), seed_cases.ON % 5)
                elif what in ("the list", "other letters"):
                    self.put(listed, "A\n1|A\n2|B\n%s\n" % ("A.old" if what == "the list" else "a.OLD"))
                elif what == "the first line":
                    self.put(listed, "A.old\n1|A\n2|B\n")
                elif what == "its record":
                    self.put("user/save_slots/save_rando/A.old.collected.txt", "A.old's")
                elif what == "its saves":
                    self.put("user/save_slots/save_rando/A.old/x/progress.sav", "A.old's")
                files = play.seed_find(self.game, "A")[1]
                self.assertEqual("A.old" if what == "left" else "A", os.path.basename(files))
                play.seed_settle(self.game, "A")
                if what == "left":   # (it is A's, and has its own name again)
                    self.assertEqual(("FIVE", None), tuple(self.body("user/save_slots/seeds/" + n) for n in ("A", "A.old")))
                    continue
                play.replace_tree(self.game, str(self.dir / "mods/rando-seed"), str(self.dir / "user/save_slots/seeds/A"))
                self.assertEqual("NINE", self.body("user/save_slots/seeds/A"))
                self.assertEqual("FIVE", self.body("user/save_slots/seeds/A.old"))

    def test_a_swap_stopped_at_any_step_costs_no_save_its_seed(self):
        for at in range(1, 40):
            self.make(next(c for c in seed_cases.CASES if c["name"] == "names: a save named A.old keeps its seed when A's is written again"))
            pid = os.fork()
            if not pid:
                left = [at]

                def step(real):
                    def run(*args, **more):
                        left[0] -= 1
                        if not left[0]:
                            os._exit(9)
                        return real(*args, **more)
                    return run
                os.rename, os.replace, os.mkdir = map(step, (os.rename, os.replace, os.mkdir))
                try:
                    play.prepare(self.game, lambda *question: None, self.tool("again"))
                finally:
                    os._exit(0)
            stopped = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 9
            self.assertEqual("SEVEN", self.body("user/save_slots/seeds/A.old"), at)
            titles = []   # (it is there, wherever it waits, and has the same items: it can be said that it was put back, and nothing else)
            self.assertTrue(play.prepare(self.game, lambda title, text, choices: titles.append(title) or
                                         ("yes" if title == "The save's own seed was put back" else None), self.tool("nothing")), (at, titles))
            self.assertIn(titles, ([], ["The save's own seed was put back"]), at)
            self.assertIn(self.body("mods/rando-seed"), ("FIVE", "MADE 5"), at)
            self.assertEqual(("whole", "whole"), (play.seed_state(self.game, "A"), play.seed_state(self.game, "A.old")), at)
            if not stopped:
                break
        self.assertGreater(at, 5)

    def test_a_kept_seed_is_found_where_a_stop_left_it_the_newest_place_first(self):
        waits, older = "user/save_slots/.o/A", "user/save_slots/seeds/A.old"
        for there, found in (((waits,), "WAITS"), ((older,), "OLDER"), ((waits, older), "WAITS")):
            for do in ("settle", "replace"):
                with self.subTest(there=there, do=do):
                    self.make(seed_cases.case("where", live=(5, "FIVE", seed_cases.X, ""), settings={"A": seed_cases.ON % 5}))
                    for at in there:
                        self.seed(at, (5, "WAITS" if at == waits else "OLDER", seed_cases.Y, ""))
                    self.assertEqual("whole", play.seed_state(self.game, "A"))
                    kept = str(self.dir / "user/save_slots/seeds/A")
                    if do == "settle":
                        play.seed_settle(self.game, "A")
                        self.assertEqual(found, self.body("user/save_slots/seeds/A"))
                    else:   # (both are handled, none is left to come back later, and the one that isn't replaced is set aside)
                        play.replace_tree(self.game, play.seed_mod(self.game), kept)
                        self.assertEqual("FIVE", self.body("user/save_slots/seeds/A"))
                        self.assertEqual([None, None], [self.body(at) for at in (waits, older)])
                        self.assertEqual(["OLDER"] if len(there) == 2 else [], self.aside())

    def test_new_seeds_old_copy_is_only_used_when_it_fits_the_saves_settings(self):
        # (the launcher's New seed lets it wait there. A held file or a stop can leave it, whole or in part, with the new settings)
        for number, wrong, fits in ((8, "", True), (7, "", False), (8, "no b", False), (8, "no stamp", False)):
            with self.subTest(number=number, wrong=wrong):
                self.make(seed_cases.case("g", live=(5, "FIVE", seed_cases.X, ""), kept={"A": (5, "FIVE", seed_cases.X, "")},
                                          settings={"A": seed_cases.ON % 5, "B": seed_cases.ON % 8},
                                          left={"user/save_slots/.g/B": (number, "WAITS", seed_cases.Y, wrong)}))
                before = self.tree()
                self.assertEqual("whole" if fits else "damaged", play.seed_state(self.game, "B"))
                self.assertEqual(before, self.tree())
                menu.switch(self.game, "B")
                self.assertEqual("WAITS" if fits else None, self.body("mods/rando-seed"))
                self.assertIn("rando_seed=8", self.tree()["hookshot_options.ini"].decode())
                self.assertIn("WAITS", [self.body("user/save_slots/.g/B"), self.body("user/save_slots/seeds/B")], "it was thrown away")

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can read all")
    def test_a_whole_kept_seed_that_cannot_be_read_is_never_replaced(self):
        # (really unreadable: "whole" also says no when it can't be read, so it can't be what decides)
        for names in (("checks.txt",), ("rando_manifest.txt",), ("rando_stamp.txt",), ("rando_manifest.txt", "checks.txt"), ("rando_manifest.txt", "rando_stamp.txt", "checks.txt", "romfs/a.bin", "romfs/b.bin")):
            with self.subTest(names=names):
                self.make(next(c for c in seed_cases.CASES if c["name"].startswith("keep: an empty save's")))
                files = [self.dir / "user/save_slots/seeds/A" / name for name in names]
                for path in files:
                    path.chmod(0)
                try:
                    self.assertFalse(play.prepare(self.game, self.ask("no"), self.tool("other")))
                finally:
                    for path in files:
                        if path.exists():
                            path.chmod(0o644)
                self.assertEqual("FIVE", self.body("user/save_slots/seeds/A"))
                self.assertIn("FIVE", self.whole())

    # (what takes a whole seed's only copy away: the case, where that copy is, and the step. Its answers let it go on)
    def steps_that_take_a_seed_away(self):
        X, Y, ON, case = seed_cases.X, seed_cases.Y, seed_cases.ON, seed_cases.case
        kept, live = "user/save_slots/seeds/A", "mods/rando-seed"
        off = "rando_seed=5\nrando_chests=0\n"

        def played(tool, *answers):
            return lambda: play.prepare(self.game, self.ask(*answers), self.tool(tool))
        return (
            ("another seed", case("u", progress=False, options=ON % 9, settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "")}), kept, played("other", "no")),
            ("Chests off", case("u", progress=False, options=off, settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "")}), kept, played("none", "no")),
            ("Chests off, chosen", case("u", options=off, settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "")}), kept, played("none", "new", "no")),
            ("the tool", case("u", live=(5, "FIVE", Y, ""), settings={"A": ON % 5}, kept={"A": (5, "KEPT", X, "")}), live, played("again", "no")),
            ("own", case("u", live=(5, "FIVE", Y, ""), settings={"A": ON % 9}, kept={"A": (9, "KEPT", X, "")}), live, played("nothing", "own", "no")),
            ("a change of save", case("u", live=(5, "FIVE", Y, ""), settings={"A": ON % 5, "B": ON % 7},
                                      kept={"A": (5, "KEPT", X, ""), "B": (7, "SEVEN", X, "")}), live, lambda: menu.switch(self.game, "B")),
            ("a new save taken away", case("u", live=(9, "NINE", Y, ""), settings={"New": ON % 5}, kept={"New": (5, "FIVE", X, "")}),
             "user/save_slots/seeds/New", lambda: menu.drop_new(self.game, "New")))

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can read all")
    def test_a_seed_that_cannot_be_read_is_never_taken_away_by_any_step(self):
        for name in ("rando_manifest.txt", "rando_stamp.txt"):
            for what, case, at, act in self.steps_that_take_a_seed_away():
                with self.subTest(name=name, what=what):
                    self.make(case)
                    path = self.dir / at / name
                    path.chmod(0)
                    try:
                        went = act()
                    except (OSError, menu.SaveError):
                        went = False
                    self.assertFalse(went)
                    for there in self.dir.rglob(name):   # (wherever it is now)
                        there.chmod(0o644)
                    self.assertEqual("FIVE", self.body(at))
                    self.assertIn("FIVE", self.whole())
                    self.assertFalse(os.path.lexists(play.switching(self.game)))
                    # (once it can be read, the same step goes on, and the seed is safe)
                    if what == "another seed":
                        self.assertTrue(play.prepare(self.game, self.ask(), self.tool("other")))
                    elif what == "the tool":
                        self.assertTrue(play.prepare(self.game, self.ask("yes", "yes"), self.tool("again")))
                    elif what in ("a change of save", "a new save taken away"):
                        act()
                    self.assertIn("FIVE", self.whole())

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can read all")
    def test_a_seed_that_can_be_read_again_a_moment_later_is_never_taken_for_a_damaged_one(self):
        # (another program lets go of the file between the two looks)
        real = play.seed_whole
        for name in ("rando_manifest.txt", "rando_stamp.txt"):
            for what, case, at, act in self.steps_that_take_a_seed_away():
                with self.subTest(name=name, what=what):
                    self.make(case)
                    top, seen = str(self.dir / at), []

                    def held(files):
                        if sys._getframe(1).f_code.co_name != "protect" or str(files) != top or seen:
                            return real(files)
                        seen.append(1)   # (that one look only)
                        os.chmod(os.path.join(files, name), 0)
                        try:
                            return real(files)
                        finally:
                            os.chmod(os.path.join(files, name), 0o644)
                    with mock.patch.object(play, "seed_whole", held):
                        try:
                            act()
                        except (OSError, menu.SaveError):
                            pass
                    self.assertTrue(seen, "it was never looked at")
                    self.assertIn("FIVE", self.whole())

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root can open all")
    def test_a_seed_whose_folder_cannot_be_opened_is_never_taken_for_an_empty_one(self):
        what, case, at, act = next(s for s in self.steps_that_take_a_seed_away() if s[0] == "the tool")
        self.make(case)
        ran = []

        def tool(game, script, *rest):
            ran.append(script)
            return "it can't list the folder"   # (as the real one would end)
        top = self.dir / at
        top.chmod(0)
        try:
            started = play.prepare(self.game, self.ask("no"), tool)
        finally:
            if top.exists():
                top.chmod(0o755)
        self.assertEqual((False, [], ["The seed could not be kept"]), (started, ran, [title for title, _ in self.asked]))
        self.assertEqual("FIVE", self.body(at))
        menu.switch(self.game, "B")
        self.assertIn("FIVE", self.whole())
        # (one that isn't there, or holds nothing, is still nothing to protect)
        (self.dir / "empty/romfs").mkdir(parents=True)
        for path in ("nowhere", "empty", "hookshot_options.ini"):
            self.assertIsNone(play.protect(self.game, str(self.dir / path), "why", half=True))

    def test_a_seed_that_is_damaged_but_can_be_read_stops_no_step(self):
        for wrong in ("no list", "no stamp", "no b"):
            for what, case, at, act in self.steps_that_take_a_seed_away():
                if what in ("the tool", "own"):   # (those ask, or put back, by what is wrong: seed_cases.py)
                    continue
                with self.subTest(wrong=wrong, what=what):
                    self.make(case)
                    self.seed(at, (5, "HALF", seed_cases.X, wrong))
                    act()   # (no error)
                    self.assertFalse(os.path.lexists(play.switching(self.game)))
        self.make(seed_cases.CASES[0])
        for path in ("nowhere", "user/save_slots/save_rando.txt"):   # (nor one that isn't there, or a file in its place)
            self.assertIsNone(play.protect(self.game, str(self.dir / path), "why"))

    def test_a_kept_seed_is_set_aside_with_its_own_settings(self):
        self.make(next(c for c in seed_cases.CASES if c["name"].startswith("keep: an empty save's")))
        self.assertTrue(play.prepare(self.game, self.ask(), self.tool("other")))
        self.assertEqual(seed_cases.ON % 5, self.tree()["user/willow_seeds_set_aside/0001/settings.txt"].decode())

    def test_only_the_new_settings_chosen_counts_as_the_players_choice(self):
        real, chosen = play.seed_keep, []

        def keep(game, name, choice=False):
            chosen.append(choice)
            real(game, name, choice)
        for answers, settings, tool, want in ((("own",), 5, "again", False), (("new",), 5, "other", True), (("yes", "yes"), 9, "other", False)):
            with self.subTest(answers=answers):
                self.make(seed_cases.case("chosen", options=seed_cases.ON % 9, live=(9, "NINE", seed_cases.Y, ""), settings={"A": seed_cases.ON % settings},
                                          kept={"A": (settings, "KEPT", seed_cases.X, "no b" if settings == 9 else "")}))
                chosen.clear()
                with mock.patch.object(play, "seed_keep", keep):
                    self.assertTrue(play.prepare(self.game, self.ask(*answers), self.tool(tool)))
                self.assertEqual({want}, set(chosen))

    def test_the_game_is_looked_for_before_an_old_seed_in_mods_is_taken_away(self):
        opened, real = self.opened(), play.protect
        self.make(next(c for c in seed_cases.CASES if c["name"].startswith("an old seed that waits in mods never")))

        def protect(*args, **more):
            there = real(*args, **more)
            opened[0] = True
            return there
        with mock.patch.object(play, "protect", protect), self.assertRaises(play.NotNow):
            play.guard_seed(self.game, "A", True)
        self.assertEqual("STALE", self.body("mods/.o"))

    def test_an_old_seed_that_waits_in_mods_and_cannot_be_set_aside_stops_the_tool(self):
        self.make(next(c for c in seed_cases.CASES if c["name"].startswith("an old seed that waits in mods never")))
        real, ran = shutil.copytree, []

        def full(source, *args, **more):
            if os.path.basename(source) == ".o":
                raise OSError(28, "No space left on device")
            return real(source, *args, **more)
        with mock.patch.object(shutil, "copytree", full):
            self.assertFalse(play.prepare(self.game, self.ask("no"), lambda *a: ran.append(a)))
        self.assertEqual(([], "NINE", "STALE"), (ran, self.body("mods/rando-seed"), self.body("mods/.o")))

    def test_a_drive_whose_folders_cannot_be_flushed_is_no_error_but_a_files_is(self):
        self.make(seed_cases.CASES[0])
        file, folder = str(self.dir / "hookshot_options.ini"), str(self.dir)
        for number in (errno.EINVAL, errno.ENOTSUP, errno.EBADF, errno.EIO, errno.ENOSPC):
            def fails(fd, number=number):
                raise OSError(number, os.strerror(number))
            with mock.patch.object(os, "fsync", fails):
                self.assertRaises(OSError, play.sync, file)
                if number in (errno.EIO, errno.ENOSPC):
                    self.assertRaises(OSError, play.sync, folder)
                else:
                    play.sync(folder)

    def test_what_its_own_seed_refused_says_to_do_works_with_one_save_too(self):
        for others in (True, False):
            with self.subTest(others=others):
                self.told.clear()
                self.make(seed_cases.case("own", options=seed_cases.ON % 9, live=(9, "NINE", seed_cases.Y, ""),
                                          settings={"A": seed_cases.ON % 5}, kept={"A": (5, "HALF", seed_cases.X, "no b")}))
                if not others:
                    shutil.rmtree(self.dir / "user/save_slots/save_rando")
                self.assertFalse(play.prepare(self.game, self.ask("own"), self.tool("other")))
                self.assertIn("Choose save", self.told[-1])
                self.assertIn("New seed", self.told[-1])
                if others:
                    menu.switch(self.game, "B")
                else:
                    self.assertIsNone(menu.new_save(self.game, menu.free_save(self.game), ["rando_seed=8", "rando_chests=3"], self.tool("other")))
                menu.switch(self.game, "A")
                self.assertEqual(b"A's", self.tree()["user/save_rando/x/progress.sav"])
                self.asked.clear()
                self.assertTrue(play.prepare(self.game, self.ask("yes", "yes"), self.tool("other")))
                self.assertEqual(["This save's seed isn't finished", "Your items have moved"], [title for title, _ in self.asked])
                self.assertEqual("MADE 5", self.body("mods/rando-seed"))

    # ---- the game is looked for right before each change ----
    def opened(self):
        """a switch for the game: opened[0] = True opens it"""
        opened = [False]
        for name, value in (("game_exe", lambda game: "/there/hookshot"), ("running", lambda exe: opened[0])):
            patch = mock.patch.object(play, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        return opened

    def test_each_change_of_a_seed_looks_for_the_game_itself(self):
        opened = self.opened()
        for what in ("protect", "seed_keep", "replace_tree", "replace_tree, after its copy"):
            with self.subTest(what):
                opened[0] = False
                self.make(seed_cases.case("open", options=seed_cases.ON % 9, live=(9, "NINE", seed_cases.Y, ""),
                                          settings={"A": seed_cases.ON % 5}, kept={"A": (5, "FIVE", seed_cases.X, "")}))
                kept, before, real = str(self.dir / "user/save_slots/seeds/A"), self.tree(), play.copy_tree
                opened[0] = what != "replace_tree, after its copy"

                def copy(source, new):
                    real(source, new)
                    opened[0] = True
                with mock.patch.object(play, "copy_tree", copy), self.assertRaises(play.NotNow):
                    if what == "protect":
                        play.protect(self.game, play.seed_mod(self.game), "why")
                    elif what == "seed_keep":
                        with mock.patch.object(play, "protect", lambda *a, **k: self.fail("it went on")):
                            play.seed_keep(self.game, "A")
                    else:
                        play.replace_tree(self.game, play.seed_mod(self.game), kept)
                self.assertEqual(before, self.tree())

    def test_the_game_opened_while_the_seed_tool_runs_stops_all_that_comes_after(self):
        opened = self.opened()
        for answers in ((), ("new",)):
            with self.subTest(answers=answers):
                opened[0] = False
                self.make(seed_cases.case("open", options=seed_cases.ON % (9 if answers else 5), live=(5, "FIVE", seed_cases.X, ""),
                                          settings={"A": seed_cases.ON % 5}, kept={"A": (5, "FIVE", seed_cases.X, "")}))
                after, tool = [], self.tool("other")

                def run(*what):
                    tool(*what)
                    after.append(self.tree())
                    opened[0] = True
                with mock.patch.object(play, "seed_whole", lambda files, real=play.seed_whole: self.fail("it went on") if opened[0] else real(files)), \
                        self.assertRaises(play.NotNow):
                    play.prepare(self.game, self.ask(*answers), run)
                self.assertEqual(after, [self.tree()])

    def test_the_game_opened_after_the_seed_is_kept_stops_the_colours(self):
        opened, ran = self.opened(), []
        self.make(seed_cases.CASES[0])
        real = play.seed_keep

        def keep(*args):
            real(*args)
            opened[0] = True
        with mock.patch.object(play, "seed_keep", keep), self.assertRaises(play.NotNow):
            play.prepare(self.game, self.ask(), lambda game, script, *rest: ran.append(script))
        self.assertEqual(["rando_seed.py"], ran)

    def test_the_game_opened_once_all_is_ready_leaves_no_plan(self):
        opened, real, wrote = self.opened(), play.write_lines, []
        self.make(next(c for c in seed_cases.CASES if c["name"] == "a healthy change of save"))
        before = self.tree()

        def write(path, lines):
            real(path, lines)
            wrote.append(os.path.basename(path))
            opened[0] = path.endswith("save_rando.txt.wnew")
        with mock.patch.object(play, "write_lines", write), self.assertRaises((OSError, menu.SaveError)):
            menu.switch(self.game, "B")
        self.assertNotIn("willow_switching.txt", wrote)
        self.assertEqual(before, self.tree())

    # ---- what else the review's mistakes got past ----
    def test_a_whole_kept_seed_is_set_aside_when_chests_are_turned_off(self):
        self.make(seed_cases.case("off", options="rando_seed=5\nrando_chests=0\n", settings={"A": seed_cases.ON % 5},
                                  kept={"A": (5, "FIVE", seed_cases.X, "")}))
        for chosen in (False, True):   # (also when the new settings were chosen: no new seed takes its place)
            with self.subTest(chosen=chosen):
                shutil.rmtree(self.dir / "user/willow_seeds_set_aside", ignore_errors=True)
                self.seed("user/save_slots/seeds/A", (5, "FIVE", seed_cases.X, ""))
                self.put("user/save_slots/seeds/A.txt", seed_cases.ON % 5)
                play.seed_keep(self.game, "A", chosen)
                self.assertEqual((["FIVE"], None), (self.aside(), self.body("user/save_slots/seeds/A")))
                settings = self.tree()["user/willow_seeds_set_aside/0001/settings.txt"].decode()
                self.assertEqual(seed_cases.ON % 5, settings, "with its own settings")

    def test_what_has_no_stamp_or_no_list_is_set_aside_also_with_a_whole_copy_kept(self):
        for wrong in ("no stamp", "no list"):
            with self.subTest(wrong):
                self.make(seed_cases.case("loose", live=(5, "LOOSE", seed_cases.Y, wrong), settings={"A": seed_cases.ON % 5},
                                          kept={"A": (5, "FIVE", seed_cases.X, "")}))
                self.assertTrue(play.prepare(self.game, self.ask("yes"), self.tool("again")))
                self.assertIn("LOOSE", self.aside())

    def test_a_new_save_taken_away_again_costs_no_whole_seed(self):
        self.make(seed_cases.CASES[0])
        self.put("user/save_slots/seeds/New.txt", seed_cases.ON % 8)
        self.seed("user/save_slots/seeds/New", (8, "EIGHT", seed_cases.Y, ""))
        menu.drop_new(self.game, "New")
        self.assertEqual((["EIGHT"], False), (self.aside(), os.path.lexists(self.dir / "user/save_slots/seeds/New")))

    def test_a_repair_needs_the_kept_settings_chests_and_keys(self):
        for settings, repaired in (("", True), ("rando_keys=0\n", True), ("rando_keys=2\n", False)):
            with self.subTest(settings):
                self.make(seed_cases.case("keys", live=(5, "FIVE", seed_cases.X, ""), settings={"A": seed_cases.ON % 5 + settings},
                                          kept={"A": (5, "HALF", seed_cases.X, "no b, no stamp")}))
                self.assertEqual(repaired, play.seed_repair(self.game, "A"))
        # (a stamp that doesn't say its Chests is no seed of settings that do)
        self.make(seed_cases.case("chests", live=(5, "FIVE", seed_cases.X, ""), settings={"A": "rando_seed=5\nrando_chests=1\n"},
                                  kept={"A": (5, "HALF", seed_cases.X, "no b, no stamp")}))
        self.assertFalse(play.seed_repair(self.game, "A"))

    def test_only_a_save_with_no_progress_can_have_a_seed_that_is_not_made_yet(self):
        for progress, state in ((False, "not made"), (True, "damaged")):
            self.make(seed_cases.case("state", progress=progress, settings={"A": seed_cases.ON % 5, "B": seed_cases.ON % 7}))
            self.assertEqual((state, "damaged"), (play.seed_state(self.game, "A"), play.seed_state(self.game, "B")))

    def test_files_with_no_settings_beside_them_are_no_safe_copy(self):
        # (nothing lists them as a save's, so anything may take them away)
        self.make(seed_cases.case("alone", live=(5, "FIVE", seed_cases.X, ""), kept={"Nobody": (5, "FIVE", seed_cases.X, "")}))
        there = play.protect(self.game, play.seed_mod(self.game), "why")
        self.assertEqual(str(self.dir / "user/willow_seeds_set_aside/0001/seed"), there)

    def test_a_seed_set_aside_has_its_number_on_the_drive_before_it_counts(self):
        self.make(seed_cases.CASES[0])
        synced, real = [], play.sync

        def sync(path):
            synced.append((path, sorted(os.listdir(path)) if os.path.isdir(path) else None))
            real(path)
        shutil.rmtree(self.dir / "user/save_slots/seeds")
        with mock.patch.object(play, "sync", sync):
            play.protect(self.game, play.seed_mod(self.game), "why")
        self.assertIn((play.aside_root(self.game), ["0001"]), synced)

    def test_a_copy_that_fails_part_way_can_be_tried_again_too(self):
        self.make(next(c for c in seed_cases.CASES if c["name"] == "a first Play keeps the seed"))

        def fails(source, new, **more):
            raise shutil.Error([(source, new, "Input/output error")])   # (copytree's own error, for one or more files)
        with mock.patch.object(shutil, "copytree", fails):
            self.assertFalse(play.prepare(self.game, self.ask("again", "no"), self.tool("nothing")))
        self.assertEqual(["The seed could not be kept"] * 2, [title for title, _ in self.asked])

    def test_the_settings_that_move_no_item_are_the_seed_tools(self):
        source = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
        line = next(x for x in source.splitlines() if x.startswith("QOL_STAMP = "))
        words = eval(line.partition("=")[2], {"START_RUPEES": 99})
        self.assertEqual(5, len(words))
        self.assertEqual("placement 51 seed 5", play.QOL_WORDS.sub("", "placement 51 seed 5" + "".join(words)))

    def test_the_seed_tool_holds_the_lock_when_its_menu_is_killed(self):
        import fcntl
        self.make(seed_cases.CASES[0])
        for name, text in (("image.bin", ""), ("hookshot", ""), ("romfs/x", ""),
                           ("rando/rando_seed.py", "import time\nopen('tool.began', 'w').close()\ntime.sleep(1.5)\nopen('tool.ended', 'w').close()\n")):
            self.put(name, text)
        os.chmod(self.dir / "hookshot", 0o755)
        menu_ = subprocess.Popen([sys.executable, "-I", "-B", str(ROOT / "builder/linux/willow_play.py"), self.game, "--prepare"],
                                 env={"PATH": "/nonexistent"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def wait(what):
            end = time.monotonic() + 20
            while not what():
                self.assertLess(time.monotonic(), end, "it never came")
                time.sleep(0.02)
        wait((self.dir / "tool.began").exists)
        menu_.kill()
        menu_.wait()
        lock = os.open(self.dir / "user/willow_play.lock", os.O_RDWR)
        self.addCleanup(os.close, lock)

        def free():
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except BlockingIOError:
                return False
        was_free, ended = free(), (self.dir / "tool.ended").exists()
        wait((self.dir / "tool.ended").exists)
        self.assertEqual((False, False), (was_free, ended))
        wait(free)   # (and it goes with the tool)


if __name__ == "__main__":
    unittest.main()
