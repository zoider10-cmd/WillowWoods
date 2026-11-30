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
        for word, name in (("no b", "romfs/b.bin"), ("no stamp", "rando_stamp.txt"), ("no list", "rando_manifest.txt")):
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
            self.seed("mods/rando-seed", (number, "MADE %d" % number, seed_cases.X if does == "again" else ("Other",) * 4, ""))
            return None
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
            if not c["want"].get("aside") or c["left"]:
                continue
            with self.subTest(c["name"]):
                self.make(c)
                live, whole, ran = self.body("mods/rando-seed"), self.whole(), []

                def full(source, *args, **more):
                    if os.path.realpath(source) == os.path.realpath(play.seed_mod(self.game)):
                        raise OSError(28, "No space left on device")
                    return real(source, *args, **more)

                def tool(*what):
                    ran.append(what)
                with mock.patch.object(shutil, "copytree", full), self.assertRaises((OSError, menu.SaveError)):
                    if c["do"] == "switch":
                        menu.switch(self.game, "B")
                    else:
                        play.prepare(self.game, self.ask(*c["answers"]), tool)
                self.assertEqual((live, whole, []), (self.body("mods/rando-seed"), self.whole(), ran))
                self.assertFalse(os.path.lexists(play.switching(self.game)))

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
