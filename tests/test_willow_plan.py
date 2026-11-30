"""builder/linux/willow_plan.py: a change of save is only moves, all written down before the first. Cut short anywhere, it is
undone after asking, and only when every place is exactly as one point of the plan says. Anything else stays as it is, locked.
No game, no dialog: folders made here.

python -I -B tests/test_willow_plan.py"""
import importlib
import itertools
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl)"}
sys.path.insert(0, str(ROOT / "builder" / "linux"))
menu = play = plan = None
QUIET = mock.patch.dict(os.environ, {"PATH": "/nonexistent"})


def setUpModule():
    global menu, play, plan
    QUIET.start()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        os.environ.pop(name, None)
    if os.name != "nt":
        play, menu, plan = (importlib.import_module(n) for n in ("willow_play", "willow_menu", "willow_plan"))


def tearDownModule():
    QUIET.stop()


STEPS = ("rename", "replace", "mkdir", "remove", "rmdir", "unlink")


def stopped(act, at):
    """act in a process of its own, which ends at once just before its at-th file step (a kill: nothing is put back after it).
    Whether it was stopped there"""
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
        for name in STEPS:
            setattr(os, name, step(getattr(os, name)))
        try:
            act()
        except BaseException:
            os._exit(1)
        os._exit(0)
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 9


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Plan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-plan-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(os.path.realpath(self.tmp.name)) / "game"
        self.game, self.told, self.asked = str(self.dir), [], []
        patch = mock.patch.object(play, "tell", self.told.append)
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def seed(self, at, number, body):
        self.put(at + "/romfs/a.bin", body)
        self.put(at + "/rando_manifest.txt", "romfs/a.bin\n")
        self.put(at + "/rando_stamp.txt", "placement 51 seed %d chests 3 keys 0\nfixes 110\n" % number)
        self.put(at + "/checks.txt", "F|C|F|CA|1 2 3|-|00aa|%s\n" % body)

    ALL = (1, 1, 1, 1, 1, 1, 1, 1)

    def make(self, v=ALL):
        """A played, B chosen. v: A has progress, B has a folder, A a record, B one, A an old one, there is a seed, B has one
        kept (files and settings), there is a list"""
        progress, folder, record, b_record, old, live, b_seed, listed = v
        shutil.rmtree(self.dir, ignore_errors=True)
        self.told.clear()
        self.asked.clear()
        self.put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\npad_a=1\n")
        if listed:
            self.put("user/save_slots/save_rando.txt", "Save 1\r\n1|Save 1\r\n2|Save 2\r\n")
        (self.dir / "user/save_rando").mkdir(parents=True)
        (self.dir / "rando").mkdir()
        for there, name, text in ((progress, "user/save_rando/x/p.sav", "A"), (folder, "user/save_slots/save_rando/Save 2/x/p.sav", "B"),
                                  (record, "rando/collected.txt", "A's record"), (b_record, "user/save_slots/save_rando/Save 2.collected.txt", "B's record"),
                                  (old, "user/save_slots/save_rando/Save 1.collected.txt", "A's old record")):
            if there:
                self.put(name, text)
        self.put("user/save_slots/seeds/Save 1.txt", "rando_seed=5\nrando_chests=%d\n" % (3 if live else 0))
        if live:
            self.seed("mods/rando-seed", 5, "five")
            self.seed("user/save_slots/seeds/Save 1", 5, "five")
        else:
            self.put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=0\npad_a=1\n")
        if b_seed:
            self.put("user/save_slots/seeds/Save 2.txt", "rando_seed=7\nrando_chests=3\n")
            self.seed("user/save_slots/seeds/Save 2", 7, "seven")

    def tree(self):
        """every file, without what a change of save keeps to itself, and the backup"""
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*") if p.is_file() and not p.is_symlink() and
                p.relative_to(self.dir).parts[0] != "backups" and "willow_" not in str(p) and not p.name.endswith((".wnew", ".wold", ".part")) and
                not {".n", ".d"} & set(p.parts)}

    def every(self):
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*") if p.is_file() and
                p.relative_to(self.dir).parts[0] != "backups" and p.name != "willow_play.lock"}

    def there(self):
        return os.path.lexists(play.switching(self.game))

    def switch(self, new=None):
        return menu.switch(self.game, menu.free_save(self.game) if new else "Save 2", new)

    def start(self, answer, before=None):
        """the menu's start, its question answered; the menu itself is not shown unless before is given"""
        self.put("image.bin", "")
        self.put("hookshot", "#!/bin/sh\ntrue\n")
        os.chmod(self.dir / "hookshot", 0o755)

        def ask(title, text, choices):
            self.asked.append((title, text, [tag for tag, _ in choices]))
            return answer
        shown = []
        with mock.patch.object(play, "choose", ask), mock.patch.object(os, "execve", lambda *a: self.fail("the game was started")):
            code = play.main([self.game], lambda game: shown.append(1) or (before(game) if before else False))
        return code, bool(shown)

    # ---- cut short anywhere ----
    def test_one_that_was_done_is_not_finished_under_the_game(self):
        self.make()
        with mock.patch.object(plan, "finish", lambda *args: None):
            self.switch()
        whole, before = plan.read(self.game), self.every()

        def closed():
            raise play.NotNow("it is open")
        with self.assertRaises(play.NotNow):
            plan.settle(self.game, whole, closed)
        self.assertEqual((True, before), (self.there(), self.every()))

    def test_cut_short_anywhere_it_is_undone_and_so_is_an_undo_cut_short(self):
        starts = [v for v in itertools.product((1, 0), repeat=8) if (v[1] or v[6]) and (v[7] or sum(v) > 5)]
        starts = [self.ALL] + starts[1::6]
        stops = undone = again = done = 0
        for v in starts:
            for at in range(1, 400):
                self.make(v)
                before = self.tree()
                if not stopped(self.switch, at):
                    break
                stops += 1
                if not self.there():   # (before the plan, or after the change)
                    now = self.tree()
                    if now != before:
                        self.assertIn(b"Save 2", now["user/save_slots/save_rando.txt"].split(b"\n")[0], (v, at))
                        done += 1
                    continue
                with self.subTest(v=v, at=at):
                    point = plan.where(self.game, plan.read(self.game))
                    if point == len(plan.read(self.game).moves):   # (all moved: it is done)
                        plan.settle(self.game, plan.read(self.game), lambda: None)
                        done += 1
                        self.assertFalse(self.there())
                        continue
                    undone += 1
                    keep = self.dir.with_name("keep")
                    shutil.rmtree(keep, ignore_errors=True)
                    shutil.copytree(self.dir, keep, symlinks=True)
                    for stop in range(1, 60):   # (the undo cut short in its turn, then begun again)
                        shutil.rmtree(self.dir)
                        shutil.copytree(keep, self.dir, symlinks=True)
                        cut = stopped(lambda: plan.undo(self.game, plan.read(self.game), lambda: None), stop)
                        if cut and self.there():
                            again += 1
                            plan.undo(self.game, plan.read(self.game), lambda: None)
                        self.assertEqual(before, self.tree(), (v, at, stop))
                        self.assertFalse(self.there())
                        if not cut:
                            break
                        if v != self.ALL:
                            break
        self.assertGreater(min(undone, done, again), 20)
        self.assertGreater(stops, 400)

    def test_wherever_it_stops_nothing_is_set_aside_that_is_kept_already(self):
        # (seen with the owner's seeds: half of one that was being taken away was set aside, about 40 MB each time)
        for at in range(1, 400):
            self.make()
            if not stopped(self.switch, at):
                break
            if self.there():
                p = plan.read(self.game)
                (plan.settle if plan.where(self.game, p) == len(p.moves) else plan.undo)(self.game, p, lambda: None)
            with self.subTest(at=at):
                for name in ("Save 2", "Save 1", "Save 2"):
                    menu.switch(self.game, name)
                self.assertFalse(os.path.lexists(play.aside_root(self.game)))
                self.assertEqual(["rando-seed"], os.listdir(self.dir / "mods"))
        self.assertGreater(at, 30)

    def cut(self, v=ALL, at=None):
        """the change cut short with about half its moves made (at: just that many)"""
        for stop in range(1, 400):
            self.make(v)
            self.assertTrue(stopped(self.switch, stop))
            if self.there():
                p = plan.read(self.game)
                point = plan.where(self.game, p)
                if point == (len(p.moves) // 2 if at is None else at):
                    return p, point
        self.fail("never there")

    def test_whatever_else_changed_it_stays_locked_and_as_it_is(self):
        p, _ = self.cut()
        for point in range(len(p.moves) + 1):
            places = plan.places(p, point, self.game)
            for rel in sorted(places):
                self.cut(at=point)
                path = self.dir / rel
                if places[rel] is None:      # (something came to where nothing should be)
                    self.put(rel if not rel.startswith("mods/") else rel + "/x", "new")
                elif path.is_dir():          # (the game was played, or a file went)
                    self.put(rel + "/new.sav", "played since")
                else:
                    path.write_bytes(path.read_bytes() + b"x")
                self.locked(point, rel)
        # (and one that is gone)
        for rel, kind in plan.places(p, 2, self.game).items():
            if kind:
                self.cut(at=2)
                path = self.dir / rel
                shutil.rmtree(path) if path.is_dir() else path.unlink()
                self.locked(2, rel)

    def locked(self, *what):
        before = self.every()
        with self.subTest(what=what):
            with self.assertRaises(plan.NotProved):
                plan.undo(self.game, plan.read(self.game), lambda: None)
            self.told.clear()
            self.assertEqual((1, False), self.start("undo"))
            self.assertEqual([], self.asked, "it was offered")
            self.assertIn("github.com/zoider10-cmd/WillowWoods/issues", self.told[-1])
            now = self.every()
            for added in ("image.bin", "hookshot"):
                now.pop(added)
            self.assertEqual(before, now)

    def test_a_plan_that_is_not_whole_or_an_old_mark_is_never_guessed_at(self):
        self.cut()
        text = (self.dir / "user/willow_switching.txt").read_text()
        lines = text.splitlines(keepends=True)
        for wrong in ("", "from=Save 1\nto=Save 2\n", "".join(lines[:-1]), "".join(lines[:3]), text[:-3], text.replace("willow-switch 1", "willow-switch 2"),
                      "".join(lines[:4] + lines[5:]), text.replace("user/save_rando|", "../elsewhere|", 1), text.replace("mods/.s", "/tmp/.s")):
            self.cut()
            self.put("user/willow_switching.txt", wrong)
            before = self.every()
            with self.subTest(wrong=wrong[:60]):
                self.assertEqual((1, False), self.start("undo"))
                self.assertEqual([], self.asked)
                self.assertEqual(before, {k: v for k, v in self.every().items() if k not in ("image.bin", "hookshot")})

    # ---- the question ----
    def test_it_is_asked_about_after_the_backup_and_no_changes_nothing(self):
        import willow_backup as backup
        for answer in ("no", None):
            self.cut()
            before = self.every()
            self.assertEqual((1, False), self.start(answer))
            self.assertEqual("whole", backup.found(self.game))
            self.assertIn("user/willow_switching.txt", (self.dir / "backups/01/backup.txt").read_text(), "as it was found")
            self.assertEqual(before, {k: v for k, v in self.every().items() if k not in ("image.bin", "hookshot")})
            self.assertEqual("undo", self.asked[0][2][0])
            self.assertIn("\"Save 1\"", self.asked[0][1])

    def test_yes_undoes_it_and_the_menu_opens(self):
        self.make()
        before = self.tree()
        self.cut()
        self.assertEqual((0, True), self.start("undo"))
        self.assertEqual(before, {k: v for k, v in self.tree().items() if k not in ("image.bin", "hookshot")})
        self.assertFalse(self.there())
        self.asked.clear()
        self.assertEqual((0, True), self.start(None))
        self.assertEqual([], self.asked, "nothing is asked again")
        menu.switch(self.game, "Save 2")   # (and saves can be changed again)
        self.assertEqual("B", (self.dir / "user/save_rando/x/p.sav").read_text())

    def test_one_that_was_done_is_only_finished(self):
        p, _ = self.cut()
        self.cut(at=len(p.moves))
        self.assertEqual((0, True), self.start(None))
        self.assertEqual([], self.asked)
        self.assertFalse(self.there())
        self.assertEqual("B", (self.dir / "user/save_rando/x/p.sav").read_text())
        self.assertEqual("seven", (self.dir / "mods/rando-seed/romfs/a.bin").read_text())
        self.assertEqual(["rando-seed"], os.listdir(self.dir / "mods"))

    def test_it_changed_while_it_was_asked(self):
        self.cut()

        def ask(*question):
            self.put("rando/new.txt", "x")
            self.put("hookshot_options.ini", "changed meanwhile\n")
            return "undo"
        self.start(None)
        with mock.patch.object(play, "choose", ask):
            before = self.dir / "user/willow_switching.txt"
            code = play.main([self.game], lambda game: self.fail("the menu was shown"))
        self.assertEqual((1, True), (code, before.exists()))
        self.assertEqual("changed meanwhile\n", (self.dir / "hookshot_options.ini").read_text())

    # ---- the game, errors ----
    def test_the_game_opened_in_the_middle_stops_it_there_and_it_is_undone_later(self):
        self.make()
        before, real, count = self.tree(), play.check_closed, [0]
        p, _ = self.cut()
        for at in range(1, len(p.moves) + 1):
            self.make()
            moved, rename = [], os.rename

            def renamed(a, b):
                if self.there():
                    moved.append(a)
                return rename(a, b)

            def closed(game):
                if self.there() and len(moved) >= at:
                    raise play.NotNow("it is open")
                return real(game)
            with self.subTest(at=at), mock.patch.object(play, "check_closed", closed), mock.patch.object(os, "rename", renamed):
                if at < len(p.moves):
                    with self.assertRaises(menu.SaveError) as stop:
                        self.switch()
                    self.assertIn("stopped part way", str(stop.exception))
                    self.assertEqual(at, len(moved), "it moved something more, or back")
                    self.assertEqual(at, plan.where(self.game, plan.read(self.game)))
                    with self.assertRaises(play.NotNow):   # (nor is it undone while it is open)
                        plan.undo(self.game, plan.read(self.game), lambda: play.check_closed(self.game))
                    self.assertEqual(at, len(moved))
                    count[0] += 1
            if at < len(p.moves):
                plan.undo(self.game, plan.read(self.game), lambda: None)
                self.assertEqual(before, self.tree())
        self.assertGreater(count[0], 6)

    def test_an_error_is_undone_at_once_and_one_in_the_undo_is_left_for_the_next_start(self):
        self.make()
        before, real = self.tree(), os.rename
        p, _ = self.cut()
        for fail in range(1, len(p.moves) + 1):
            for also in (None, *range(1, fail)):
                self.make()
                count, back = [0], [0]

                def rename(a, b):
                    if self.there():
                        if count[0] >= fail:   # (in the undo)
                            back[0] += 1
                            if back[0] == also:
                                raise OSError(5, "Input/output error")
                        else:
                            count[0] += 1
                            if count[0] == fail:
                                raise OSError(28, "No space left on device")
                    return real(a, b)
                with self.subTest(fail=fail, also=also):
                    with mock.patch.object(os, "rename", rename), self.assertRaises((OSError, menu.SaveError)) as stop:
                        self.switch()
                    if also is None:
                        self.assertEqual((before, False), (self.tree(), self.there()))
                    else:
                        self.assertTrue(self.there())
                        self.assertIn("next time", str(stop.exception))
                        self.assertEqual((0, True), self.start("undo"))
                        self.assertEqual(before, {k: v for k, v in self.tree().items() if k not in ("image.bin", "hookshot")})

    def test_once_it_has_begun_nothing_is_written_so_a_full_drive_cannot_stop_it_or_its_undo(self):
        real = open

        def opened(path, mode="r", *rest, **more):
            if self.there() and set(mode) & set("wxa+"):
                self.fail("written after the first move: %s" % path)
            return real(path, mode, *rest, **more)
        for new in (None, ["rando_seed=9", "rando_chests=3"]):
            self.make()
            with mock.patch("builtins.open", opened):
                self.switch(new)
        self.cut()
        with mock.patch("builtins.open", opened):
            plan.undo(self.game, plan.read(self.game), lambda: None)

    def test_the_plan_is_whole_and_on_the_drive_before_the_first_move(self):
        self.make()
        synced, real_sync, real_rename, seen = set(), os.fsync, os.rename, []

        def note(fd):
            synced.add(os.fstat(fd).st_ino)
            return real_sync(fd)

        def rename(a, b):
            if self.there() and not seen:
                path = self.dir / "user/willow_switching.txt"
                seen.append(0 == plan.where(self.game, plan.read(self.game)))
                self.assertIn(path.stat().st_ino, synced)
                self.assertIn(path.parent.stat().st_ino, synced)
            return real_rename(a, b)
        with mock.patch.object(os, "fsync", note), mock.patch.object(os, "rename", rename):
            self.switch()
        self.assertEqual([True], seen)

    def test_a_link_in_a_save_is_no_dead_end_and_is_never_followed(self):
        for at in ("user/save_rando/link", "user/save_slots/save_rando/Save 2/x/link"):
            for target in ("../elsewhere.txt", "/not/there"):
                self.make()
                self.put("elsewhere.txt", "the player's")
                (self.dir / at).symlink_to(target)
                with self.subTest(at=at, target=target):
                    self.switch()
                    self.assertEqual("B", (self.dir / "user/save_rando/x/p.sav").read_text())
                    menu.switch(self.game, "Save 1")
                    self.assertEqual(target, os.readlink(self.dir / at))
                    self.assertEqual("the player's", (self.dir / "elsewhere.txt").read_text())
        # (and one that leads elsewhere now is a change)
        self.make()
        one = plan.what(str(self.dir / "user/save_rando"))
        (self.dir / "user/save_rando/x/link").symlink_to("a")
        two = plan.what(str(self.dir / "user/save_rando"))
        (self.dir / "user/save_rando/x/link").unlink()
        (self.dir / "user/save_rando/x/link").symlink_to("b")
        self.assertEqual(3, len({one, two, plan.what(str(self.dir / "user/save_rando"))}))

    def test_a_file_with_another_name_in_a_folder_is_a_change(self):
        self.cut(at=2)
        rel = next(r for r, kind in plan.places(plan.read(self.game), 2, self.game).items() if kind and kind.startswith("dir ") and kind != plan.EMPTY)
        path = next(p for p in (self.dir / rel).rglob("*") if p.is_file())
        path.rename(path.with_name("another name"))
        self.locked("another name in", rel)

    def test_a_move_never_goes_over_a_file_that_came_meanwhile(self):
        p, _ = self.cut()
        for n, (source, target, kind) in enumerate(p.moves):
            if not kind.startswith("file "):
                continue
            self.make()
            count = [0]

            def closed(game):
                if self.there():
                    count[0] += 1
                    if count[0] == n + 1:
                        self.put(target, "came just now")
            with self.subTest(target=target), mock.patch.object(play, "check_closed", closed), self.assertRaises((OSError, menu.SaveError)):
                self.switch()
            self.assertEqual(n + 1, count[0])
            self.assertEqual("came just now", (self.dir / target).read_text())
            self.assertTrue(self.there(), "it isn't as any point says: locked")

    def test_the_moves_are_on_the_drive_before_the_plan_goes(self):
        p, _ = self.cut()
        for act in (lambda: self.switch(), lambda: plan.undo(self.game, plan.read(self.game), lambda: None)):
            if act.__code__.co_names[0] == "switch":
                self.make()
            else:
                self.cut()
            synced, removed, real, remove = [], [], play.sync, os.remove

            def sync(path):
                if self.there():
                    synced.append(os.path.relpath(path, self.game))
                return real(path)

            def gone(path, **more):
                if str(path) == play.switching(self.game):
                    removed.append(set(synced))
                return remove(path, **more)
            with mock.patch.object(play, "sync", sync), mock.patch.object(os, "remove", gone):
                act()
            folders = {os.path.dirname(rel) or "." for m in p.moves for rel in m[:2]}
            self.assertEqual(1, len(removed))
            self.assertLessEqual(folders, removed[0])

    # ---- v0.1.10's ----
    def test_a_save_that_also_waits_under_its_own_name_is_not_played(self):
        for name in ("Save 1", "save 1"):
            for played in (False, True):
                with self.subTest(name=name, played=played):
                    self.make()
                    os.rename(self.dir / "user/save_rando", self.dir / "user/save_slots/save_rando" / name)
                    if played:
                        self.put("user/save_rando/x/p.sav", "a new game, begun by mistake")
                    before = self.every()
                    self.assertFalse(play.prepare(self.game, lambda *q: self.fail("asked"), lambda *t: self.fail("the tool ran")))
                    self.assertEqual(before, self.every())
                    for where in ("save_slots/save_rando/" + name, "user/save_rando"):
                        self.assertIn(where, self.told[-1])
                    self.assertIn("github.com/zoider10-cmd/WillowWoods/issues", self.told[-1])
        # (an empty folder of that name is nothing, nor is it one with the randomizer off)
        self.make()
        (self.dir / "user/save_slots/save_rando/Save 1").mkdir()
        self.assertTrue(play.prepare(self.game, lambda *q: self.fail("asked"), lambda *t: None))

    def test_the_package_has_it_and_the_backup_what_it_leaves(self):
        import willow_backup as backup
        self.assertIn('"builder/linux/willow_plan.py"', (ROOT / "scripts/linux/willow_package.py").read_text(encoding="utf-8"))
        p, _ = self.cut()
        for point in range(len(p.moves) + 1):
            self.cut(at=point)
            held = backup.look(self.game, backup.root(self.game))
            for rel, kind in plan.places(p, point, self.game).items():
                if kind and kind != plan.EMPTY:
                    self.assertTrue(rel in held.files or rel in held.dirs, (point, rel))


if __name__ == "__main__":
    unittest.main()
