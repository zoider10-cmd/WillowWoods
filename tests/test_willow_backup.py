"""builder/linux/willow_backup.py: before this version's first change, everything a player could lose is copied, and checked.
Never counted unless it is whole, never changed afterwards, and no dead end when it can't be made. Folders made here alone.

python -I -B tests/test_willow_backup.py"""
import importlib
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
backup = play = None
QUIET = mock.patch.dict(os.environ, {"PATH": "/nonexistent"})


def setUpModule():
    global backup, play
    QUIET.start()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        os.environ.pop(name, None)
    if os.name != "nt":
        play = importlib.import_module("willow_play")
        backup = importlib.import_module("willow_backup")


def tearDownModule():
    QUIET.stop()


# (one of each thing a player could lose: the saves, the seeds, the records, the settings, and what a stopped change left)
HELD = ["hookshot_options.ini", "hookshot_options.ini.part", "hookshot_options.ini.wold", "hookshot_cosmetics.ini", "hookshot_env.txt", "language.txt",
        "rando_last_settings.txt", "item_slots.txt", "wheel_layout.txt", "hookshot_version.txt",
        "user/save/a/progress.sav", "user/save.old/a/progress.sav", "user/save_rando/a/progress.sav", "user/save_mq/a/progress.sav",
        "user/save_slots/save_rando.txt", "user/save_slots/save_rando/B/a/progress.sav",
        "user/save_slots/save_rando/B.collected.txt", "user/save_slots/save_rando/B.collected.txt.before",
        "user/save_slots/seeds/A.txt", "user/save_slots/seeds/A.txt.was", "user/save_slots/seeds/A/romfs/a.bin",
        "user/save_slots/seeds/A.old/romfs/a.bin", "user/save_slots/.n/romfs/a.bin", "user/save_slots/.o/A/romfs/a.bin", "user/save_slots/.g/A/romfs/a.bin", "user/save_copies/save_rando/one/progress.sav",
        "user/willow_stage/old_record.txt", "user/willow_stage_1/old_record.txt", "user/willow_switching.txt",
        "user/willow_seeds_set_aside/0001/seed/romfs/a.bin", "user/play_mode.txt", "user/hookshot_options.ini", "user/mouse_sens.txt",
        "mods/rando-seed/romfs/a.bin", "mods/rando-seed/rando_stamp.txt", "mods/.o/romfs/a.bin", "mods/.s/romfs/a.bin",
        "rando/collected.txt", "rando/junk.txt", "rando/doors_seen.txt", "rando/boss_rooms_seen.txt", "rando/hints_heard.txt",
        "rando/run_stats.txt", "rando/my_check_rules.txt", "rando/launcher_played.txt", "rando/test_pins.txt", "rando/last_run.txt"]
NOT_HELD = ["image.bin", "romfs/big.bin", "mods/a-players-mod/x.bin", "mods/cosmetics/x.bin", "rando/rando_seed.py", "user/cache/x",
            "user/save_bench/x", "user/willow_play.lock", "logs/x.log"]


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Backup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-backup-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(os.path.realpath(self.tmp.name)) / "game"
        self.game = str(self.dir)
        for name in HELD + NOT_HELD:
            self.put(name, "this is " + name)
        (self.dir / "user/save_slots/save_rando/Empty").mkdir()
        self.asked, self.said = [], []

    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def tree(self, top=None, without=("backups",)):
        top = Path(top or self.dir)
        return {str(p.relative_to(top)): p.read_bytes() for p in top.rglob("*")
                if p.is_file() and p.relative_to(top).parts[0] not in without}

    def ask(self, *answers):
        left = list(answers)

        def asked(title, text, choices):
            self.asked.append((title, text, [tag for tag, _ in choices]))
            answer = left.pop(0) if left else None
            self.assertIn(answer, [None] + [tag for tag, _ in choices], title)
            return answer
        return asked

    def ensure(self, *answers, folder=None, closed=lambda: None, notice=lambda text: None, page=lambda: None):
        return backup.ensure(self.game, self.ask(*answers), lambda: folder, self.said.append, closed, notice, page)

    def made(self):
        root = self.dir / "backups"
        return sorted(p.name for p in root.iterdir()) if root.is_dir() else []

    # ---- what it holds ----
    def test_it_holds_all_a_player_could_lose_byte_for_byte(self):
        before = self.tree()
        self.assertTrue(self.ensure())
        self.assertEqual(([], ["01"]), (self.asked, self.made()))
        self.assertEqual(before, self.tree(), "it changed something")
        to = self.dir.parent / "back"
        backup.put_back(str(self.dir / "backups/01"), str(to))
        self.assertEqual({n: before[n] for n in HELD}, self.tree(to))
        self.assertTrue((to / "user/save_slots/save_rando/Empty").is_dir(), "an empty folder too")
        self.assertEqual("whole", backup.found(self.game))

    def test_no_copied_path_is_longer_than_where_it_came_from_where_names_can_be_long(self):
        # (Windows: a whole path of 260 letters can't be copied. A save's name can have 80)
        self.assertTrue(self.ensure())
        for top in ("user/save_slots", "user/save_copies", "mods/rando-seed", "user/willow_seeds_set_aside"):
            for rel in HELD:
                if rel.startswith(top + "/"):
                    for folder in ("n", "01"):
                        self.assertLessEqual(len("backups/%s/%s" % (folder, backup.short(rel))), len(rel), rel)

    def test_the_written_steps_give_back_all_of_it_and_nothing_newer(self):
        """how to restore.txt followed word for word, on a game that went on after the backup"""
        for name in ("rando/collected.txt", "user/willow_switching.txt", "mods/.o/romfs/a.bin", "rando/test_pins.txt",
                     "hookshot_options.ini.part", "user/willow_stage_1/old_record.txt"):   # (none of these when it was made)
            (self.dir / name).unlink()
        for name in ("mods/.o", "user/willow_stage_1"):
            shutil.rmtree(self.dir / name)
        before = self.tree()
        self.assertTrue(self.ensure())
        for name in HELD:   # (then all of them, changed)
            self.put(name, "newer")
        self.put("mods/rando-seed/romfs/newer.bin", "newer")
        self.put("user/save_rando/a/newer.sav", "newer")
        newer = self.tree()
        top, aside = self.dir / "backups/01", self.dir.parent / "before restore"
        how = (top / "how to restore.txt").read_text()
        for name in [line[6:] for line in how.splitlines() if line.startswith("    - ")]:
            ends = ["", ".part", ".new", ".back", ".hosnew", ".wnew", ".wold"] if name.endswith((".txt", ".ini")) and "*" not in name else [""]
            for end in ends:
                for path in sorted(self.dir.glob(name + end)):
                    to = aside / path.relative_to(self.dir)
                    to.parent.mkdir(parents=True, exist_ok=True)
                    path.rename(to)
        self.assertEqual(sorted(NOT_HELD), sorted(self.tree()), "something of the newer game is left to be mixed in")
        for line in how.splitlines():
            if "  ->  " in line:
                name, _, to = line.strip().partition("  ->  ")
                to = self.dir if name == "o" else self.dir / to
                if (top / name).is_dir():
                    shutil.copytree(top / name, to, dirs_exist_ok=True)
        self.assertEqual(before, self.tree())
        self.assertEqual({k: v for k, v in newer.items() if k in HELD or "newer" in k}, self.tree(aside, ()), "nothing was thrown away")
        self.assertEqual({"a-players-mod", "cosmetics", "rando-seed", ".s"}, set(os.listdir(self.dir / "mods")))

    def test_a_restore_by_hand_has_the_empty_folders_too(self):
        self.assertTrue(self.ensure())
        top, to = self.dir / "backups/01", self.dir.parent / "by hand"
        for name, place in list(backup.AREAS) + [("o", "")]:
            if (top / name).is_dir():
                shutil.copytree(top / name, to / place, dirs_exist_ok=True)
        _, _, dirs = backup.read(str(top))
        self.assertIn("user/save_slots/save_rando/Empty", dirs)
        self.assertEqual([], [d for d in dirs if not (to / d).is_dir()])

    def test_a_change_of_save_cut_short_can_be_undone_after_a_restore_by_hand(self):
        menu, plan = importlib.import_module("willow_menu"), importlib.import_module("willow_plan")

        class Killed(BaseException):
            pass
        points = 0
        for at in range(1, 30):
            game = self.dir.parent / ("cut%d" % at)
            for name, text in (("hookshot_options.ini", "rando_on=1\nrando_seed=5\nrando_chests=0\n"), ("rando/collected.txt", "A's record"),
                               ("user/save_slots/save_rando.txt", "A\n1|A\n2|B\n"), ("user/save_rando/x/p.sav", "A's"),
                               ("user/save_slots/seeds/A.txt", "rando_seed=5\nrando_chests=0\n"), ("mods/x.txt", "x")):
                (game / name).parent.mkdir(parents=True, exist_ok=True)
                (game / name).write_text(text)
            before, real, left = self.tree(game), plan.move, [at]

            def move(*args):
                left[0] -= 1
                if not left[0]:
                    raise Killed()
                real(*args)
            try:
                with mock.patch.object(plan, "move", move):
                    menu.switch(str(game), menu.free_save(str(game)), ["rando_seed=8", "rando_chests=3"])
                break
            except Killed:
                points += 1
            self.assertTrue(backup.ensure(str(game), self.ask(), lambda: None, self.said.append, lambda: None))
            to = self.dir.parent / ("restored%d" % at)
            for folder in ("rando", "mods"):   # (a game folder's own, with its tools and the player's mods)
                (to / folder).mkdir(parents=True)
            for name, place in list(backup.AREAS) + [("o", "")]:
                if (game / "backups/01" / name).is_dir():
                    shutil.copytree(game / "backups/01" / name, to / place, dirs_exist_ok=True)
            plan.undo(str(to), plan.read(str(to)), lambda: None)
            del before["mods/x.txt"]   # (a player's own mod isn't in it)
            now = self.tree(to)
            self.assertEqual(before, {k: now.get(k) for k in before}, at)
        self.assertGreater(points, 5)

    # ---- once, for each step of this version ----
    def test_it_is_made_once_and_never_changed(self):
        self.assertTrue(self.ensure())
        first = self.tree(self.dir / "backups", ())
        self.put("rando/collected.txt", "later progress")
        for _ in range(2):
            self.assertTrue(self.ensure())
        self.assertEqual(first, self.tree(self.dir / "backups", ()))
        with mock.patch.object(backup, "STEP", backup.STEP + 1):   # (a version that changes saves in a new way)
            self.assertIsNone(backup.found(self.game))
            self.assertTrue(self.ensure())
        self.assertEqual(["01", "02"], self.made())
        self.assertEqual(first, {k: v for k, v in self.tree(self.dir / "backups", ()).items() if k.startswith("01/")})

    def test_it_says_that_it_is_making_one_before_it_begins_and_only_then(self):
        # (the owner's 629 MB took 8 s: with nothing said, it looks as if nothing happened)
        noticed = []
        self.assertTrue(self.ensure(notice=lambda text: noticed.append((text, self.made()))))
        self.assertEqual([[]], [made for _, made in noticed])
        self.assertIn("backup", noticed[0][0])
        self.assertTrue(self.ensure(notice=noticed.append))
        self.assertEqual(1, len(noticed), "said again at a later start")
        # (a notice that can't be shown stops nothing)
        shutil.rmtree(self.dir / "backups")

        def fails(text):
            raise OSError("no notices here")
        self.assertTrue(self.ensure(notice=fails))

    def test_one_that_is_gone_or_wrong_does_not_count_and_is_left(self):
        def file_gone(top):
            (top / "o/rando/collected.txt").unlink()

        def size(top):
            (top / "o/rando/collected.txt").write_text("x")

        def list_cut(top):
            path = top / "backup.txt"
            path.write_text(path.read_text().rsplit("\n", 2)[0] + "\n")

        def list_gone(top):
            (top / "backup.txt").unlink()
        for n, harm in enumerate((file_gone, size, list_cut, list_gone)):
            with self.subTest(harm.__name__):
                self.assertTrue(self.ensure())
                top = self.dir / "backups" / ("%02d" % (n + 1))
                harm(top)
                left = self.tree(top, ())
                self.assertIsNone(backup.found(self.game))
                self.said.clear()
                self.assertTrue(self.ensure())
                self.assertEqual("whole", backup.found(self.game))
                self.assertEqual(left, self.tree(top, ()))
                self.assertIn("as things are now", " ".join(self.said))
        shutil.rmtree(self.dir / "backups")
        self.assertIsNone(backup.found(self.game))

    # ---- only a whole one counts ----
    def test_a_stop_or_an_error_at_any_step_never_leaves_one_that_counts(self):
        class Killed(BaseException):
            pass
        names = ("rename", "replace", "mkdir", "fsync")
        real = {n: getattr(os, n) for n in names}
        before = self.tree()
        for error in (Killed(), OSError(28, "No space left on device")):
            steps = 0
            for fail in range(1, 5000, 7):
                shutil.rmtree(self.dir / "backups", ignore_errors=True)
                count = [0]

                def step(name):
                    def run(*args, **more):
                        count[0] += 1
                        if count[0] == fail or count[0] > fail and isinstance(error, Killed):
                            raise error
                        return real[name](*args, **more)
                    return run
                whole = False
                with mock.patch.object(backup, "sync_drive", lambda path: False), \
                        mock.patch.multiple(os, **{n: step(n) for n in names}):
                    try:
                        whole = self.ensure()
                    except Killed:
                        pass
                if count[0] < fail:
                    self.assertTrue(whole)
                    break
                steps += 1
                self.assertEqual(before, self.tree())
                if backup.found(self.game):   # (stopped after its last step)
                    backup.check(str(self.dir / "backups/01"), True)
                else:
                    self.assertFalse(whole)
                    self.assertTrue(self.ensure(), "no way on after it")
                    self.assertNotIn("n", self.made())
            self.assertGreater(steps, 8)

    def test_a_file_that_changes_while_it_is_copied_is_never_mixed_in(self):
        real, changes = shutil.copyfileobj, [0]

        def copy(source, *rest, **more):
            real(source, *rest, **more)
            if str(source.name).endswith("collected.txt") and changes[0] > 0:
                changes[0] -= 1
                self.put("rando/collected.txt", "changed %d" % changes[0])
        for times, made in ((1, True), (99, False)):
            with self.subTest(times=times), mock.patch.object(backup.shutil, "copyfileobj", copy):
                shutil.rmtree(self.dir / "backups", ignore_errors=True)
                changes[0] = times
                self.assertEqual(made, self.ensure())
                if made:
                    backup.check(str(self.dir / "backups/01"), True)
                    self.assertEqual("changed 0", (self.dir / "backups/01/o/rando/collected.txt").read_text())
                else:
                    self.assertIn("changed while", self.asked[-1][1])
                    self.assertNotIn("01", self.made())

    def test_a_new_file_while_it_is_copied_is_seen(self):
        real, left = shutil.copyfileobj, [1]

        def copy(*args, **more):
            real(*args, **more)
            if left[0]:
                left[0] = 0
                self.put("user/save_rando/new/progress.sav", "new")
        with mock.patch.object(backup.shutil, "copyfileobj", copy):
            self.assertTrue(self.ensure())
        self.assertEqual("new", (self.dir / "backups/01/o/user/save_rando/new/progress.sav").read_text())

    def test_a_new_folder_while_it_is_copied_is_seen(self):
        real, looks = backup.look, []

        def look(*args):
            looks.append(1)
            if len(looks) == 2:   # (the second look, once all is copied)
                (self.dir / "user/save_slots/save_rando/Made meanwhile").mkdir()
            return real(*args)
        with mock.patch.object(backup, "look", look):
            self.assertTrue(self.ensure())
        self.assertEqual(4, len(looks), "copied again, and looked at again")
        self.assertIn("user/save_slots/save_rando/Made meanwhile", backup.read(str(self.dir / "backups/01"))[2])

    def test_the_games_drive_keeps_room_for_the_next_plays_seeds(self):
        self.put("mods/rando-seed/romfs/a.bin", "x" * 5000)
        seen = backup.look(self.game, backup.root(self.game))
        files = sorted(seen.files)
        largest = sum(size for rel, (size, *_) in seen.files.items() if rel.startswith("mods/rando-seed/"))
        self.assertEqual(2 * largest, backup.room(seen, files, True) - backup.room(seen, files, False))

    def test_each_copy_is_read_again(self):
        real = shutil.copyfileobj

        def copy(source, to, *rest, **more):
            real(source, to, *rest, **more)
            if str(source.name).endswith("collected.txt"):
                to.seek(0)
                to.write(b"X")   # (a drive that writes it wrong: as long as it was)
        with mock.patch.object(backup.shutil, "copyfileobj", copy):
            self.assertFalse(self.ensure())
        self.assertIn("rando/collected.txt", self.asked[-1][1])
        self.assertIsNone(backup.found(self.game))

    def test_all_it_names_is_on_the_drive_before_its_list_is_written(self):
        synced, real_open, real_sync = [], open, backup.sync_tree

        def files(top):
            return {n for n in self.tree(top, ()) if n not in (backup.LIST, backup.MARK)}

        def sync(top):
            real_sync(top)
            synced.append(files(top))

        def opened(path, mode="r", *rest, **more):
            if str(path).endswith("/n/" + backup.LIST) and "w" in mode:
                self.assertEqual([files(os.path.dirname(path))], synced)
                self.assertEqual(len(HELD) + 1, len(synced[0]), "each file, and how to restore them")
                synced.append("the list")
            return real_open(path, mode, *rest, **more)
        with mock.patch.object(backup, "sync_tree", sync), mock.patch.object(backup, "open", opened, create=True):
            self.assertTrue(self.ensure())
        self.assertEqual("the list", synced[-1])

    # ---- when it can't be made ----
    def full(self, where=""):
        real = shutil.copyfileobj

        def copy(source, to, *rest, **more):
            if str(to.name).startswith(where):
                raise OSError(28, "No space left on device")
            return real(source, to, *rest, **more)
        return mock.patch.object(backup.shutil, "copyfileobj", copy)

    def test_no_backup_no_change_and_no_start(self):
        before = self.tree()
        with self.full():
            for answers in ((), ("close",), ("again",), ("again", "again", "close")):
                with self.subTest(answers=answers):
                    self.assertFalse(self.ensure(*answers))
                    self.assertEqual((before, []), (self.tree(), [n for n in self.made() if n != "elsewhere.txt"]))
                    for _, text, tags in self.asked:
                        self.assertIn("No space left", text)
                        self.assertNotIn("without", tags, "not before another folder was tried too")
                        self.assertEqual("again", tags[0])

    def test_the_download_page_can_be_opened_and_the_choices_are_still_there(self):
        # (a newer version may put right what stops the backup, and the menu's own way to it comes after the backup)
        before, opened = self.tree(), []
        other = self.dir.parent / "another drive"
        other.mkdir()
        with self.full():
            self.assertFalse(self.ensure("page", "page", "folder", "page", "close", folder=str(other), page=lambda: opened.append(self.tree())))
        self.assertEqual([before] * 3, opened)
        self.assertEqual((before, []), (self.tree(), [n for n in self.made() if n != "elsewhere.txt"]))
        tags = [t for _, _, t in self.asked]
        self.assertEqual(["again", "folder", "page", "close"], tags[0])
        self.assertEqual((tags[0], tags[0]), (tags[1], tags[2]), "it counts as no try")
        self.assertEqual(["again", "folder", "page", "without", "close"], tags[3])
        self.assertEqual(tags[3], tags[4])
        self.assertIn("No space left", self.asked[-1][1])

        def fails():
            raise OSError("no browser here")
        with self.full():
            self.assertFalse(self.ensure("page", "close", page=fails))
        self.assertIn("github.com/zoider10-cmd/WillowWoods/releases", self.asked[-1][1], "its address, to open by hand")

    def test_play_opens_willow_woods_own_releases_page(self):
        ran = []

        def popen(command, **more):
            ran.append(command)
            return mock.Mock(poll=lambda: 0)
        update = importlib.import_module("willow_update")
        self.assertTrue(update.open_all(popen))
        self.assertEqual([["xdg-open", "https://github.com/zoider10-cmd/WillowWoods/releases"]], ran)
        with mock.patch.object(update, "open_all", lambda: False), self.assertRaises(OSError):
            play.open_releases()

    def test_no_finished_one_is_left_uncounted_when_where_it_is_cannot_be_written(self):
        other, real = self.dir.parent / "another drive", play.write_lines
        other.mkdir()

        def write(path, lines):
            if path.endswith("elsewhere.txt"):
                raise OSError(28, "No space left on device")
            real(path, lines)
        with self.full(str(self.dir)), mock.patch.object(play, "write_lines", write):
            self.assertFalse(self.ensure("folder", "again", "again", "close", folder=str(other)))
        self.assertEqual([], [str(p) for p in other.rglob("*") if p.is_file()], "each try left a whole backup")
        self.said.clear()
        with self.full(str(self.dir)):
            self.assertTrue(self.ensure("folder", folder=str(other)))
        self.assertEqual(["01"], os.listdir(other / "Willow Woods backups"))
        self.assertEqual(("whole", []), (backup.found(self.game), self.said))

    def test_one_whose_last_step_fails_is_not_said_to_have_been_there_nor_made_twice(self):
        other = self.dir.parent / "another drive"
        other.mkdir()
        rename, sync = os.rename, play.sync

        def no_rename(a, b):
            if os.path.basename(b) == "01":
                raise OSError(5, "Input/output error")
            return rename(a, b)
        with self.full(str(self.dir)), mock.patch.object(os, "rename", no_rename):
            self.assertFalse(self.ensure("folder", "close", folder=str(other)))
        self.assertEqual([], backup.elsewhere(self.game))
        self.assertNotIn("The one made before", self.asked[-1][1])

        def no_sync(path):
            if os.path.isdir(os.path.join(path, "01")):
                raise OSError(5, "Input/output error")
            return sync(path)
        with self.full(str(self.dir)), mock.patch.object(play, "sync", no_sync):
            self.assertTrue(self.ensure("folder", "again", folder=str(other)))
        self.assertEqual(["01"], os.listdir(other / "Willow Woods backups"))

    def test_a_file_where_the_backups_go_is_told_and_is_no_dead_end(self):
        self.put("backups", "a player's own file")
        before = self.tree(without=())
        self.assertFalse(self.ensure("again", "close"))
        self.assertEqual(before, self.tree(without=()))
        self.assertEqual(["again", "folder", "page", "close"], self.asked[0][2])
        self.assertIn("Move", self.asked[0][1])
        self.assertIn(str(self.dir / "backups"), self.asked[0][1])
        (self.dir / "backups").rename(self.dir / "my own file")
        self.assertTrue(self.ensure())

    def test_a_drive_whose_folders_cannot_be_flushed_is_no_dead_end(self):
        fsync = os.fsync

        def fails(fd):
            if os.path.isdir("/proc/self/fd/%d" % fd):
                raise OSError(22, "Invalid argument")
            return fsync(fd)
        menu, plan = importlib.import_module("willow_menu"), importlib.import_module("willow_plan")
        game = self.dir.parent / "such a drive"
        for name, text in (("hookshot_options.ini", "rando_on=0\n"), ("user/save_slots/save_rando.txt", "A\n1|A\n2|B\n"),
                           ("user/save_rando/x/p.sav", "A's"), ("user/save_slots/save_rando/B/x/p.sav", "B's"), ("mods/x", "")):
            (game / name).parent.mkdir(parents=True, exist_ok=True)
            (game / name).write_text(text)
        real, left = plan.move, [3]

        def move(*args):
            left[0] -= 1
            if not left[0]:
                raise KeyboardInterrupt()
            real(*args)
        with mock.patch.object(os, "fsync", fails), mock.patch.object(play, "sync_drive", lambda path: False):
            self.assertTrue(backup.ensure(str(game), self.ask(), lambda: None, self.said.append, lambda: None))
            menu.switch(str(game), "B")
            with mock.patch.object(plan, "move", move), self.assertRaises(KeyboardInterrupt):
                menu.switch(str(game), "A")
            self.assertTrue(plan.recover(str(game), lambda *question: "undo", self.said.append, lambda: None, lambda: True))
        self.assertFalse(os.path.lexists(play.switching(str(game))))
        self.assertEqual("B's", (game / "user/save_rando/x/p.sav").read_text())

    def test_trying_again_works_once_there_is_room(self):
        left = [2]
        real = shutil.copyfileobj

        def copy(*args, **more):
            if left[0]:
                left[0] -= 1
                raise OSError(28, "No space left on device")
            return real(*args, **more)
        with mock.patch.object(backup.shutil, "copyfileobj", copy):
            self.assertTrue(self.ensure("again", "again"))
        self.assertEqual("whole", backup.found(self.game))

    def test_too_little_room_is_seen_before_anything_is_copied(self):
        with mock.patch.object(backup.shutil, "disk_usage", lambda path: mock.Mock(free=1000)), \
                mock.patch.object(backup.shutil, "copyfileobj", lambda *a, **k: self.fail("copied")):
            self.assertFalse(self.ensure())
        self.assertIn("free", self.asked[-1][1])
        self.assertEqual([], self.made())

    def test_another_folder_can_hold_it_and_counts_only_while_it_is_there(self):
        other = self.dir.parent / "another drive"
        other.mkdir()
        with self.full(str(self.dir)):
            self.assertTrue(self.ensure("folder", folder=str(other)))
        self.assertEqual((["elsewhere.txt"], "whole"), (self.made(), backup.found(self.game)))
        self.assertTrue(self.ensure())
        away = self.dir.parent / "away"
        other.rename(away)
        self.assertIsNone(backup.found(self.game))
        with self.full():
            self.assertFalse(self.ensure())
        self.assertIn(str(other), self.asked[-1][1], "where it was")
        away.rename(other)
        self.assertEqual("whole", backup.found(self.game))
        # (another game's backup in the same place isn't this one's)
        path = next(other.rglob("backup.txt"))
        path.write_text(path.read_text().replace("\nid ", "\nid f"))
        self.assertIsNone(backup.found(self.game))

    def test_a_folder_the_game_uses_is_refused(self):
        for name in ("", "user", "mods", "mods/rando-seed", "backups"):
            with self.subTest(name), self.full(str(self.dir)):
                self.assertFalse(self.ensure("folder", folder=str(self.dir / name)))
                self.assertIn("can't be used", self.asked[-1][1])
                self.assertEqual([], [p for p in self.dir.rglob("Willow Woods backups")])
        other = self.dir.parent / "another drive"
        (other / "in").mkdir(parents=True)
        (other / "in/link").symlink_to(self.dir / "user")
        for folder in (other / "in/link", other / "not there"):
            with self.full(str(self.dir)):
                self.assertFalse(self.ensure("folder", folder=str(folder)))
                self.assertIn("can't be used", self.asked[-1][1])
        with self.full(str(self.dir)):
            self.assertFalse(self.ensure("folder", folder=None), "no folder was chosen")

    def test_the_last_choice_comes_only_after_both_failed_and_never_counts_as_whole(self):
        other = self.dir.parent / "another drive"
        other.mkdir()
        bad = self.dir / "user/save_slots/save_rando/B/a/progress.sav"
        real = open

        def opened(path, *rest, **more):
            if os.fspath(path) == str(bad) if not isinstance(path, int) else False:
                raise OSError(5, "Input/output error")
            return real(path, *rest, **more)
        with mock.patch.object(backup, "open", opened, create=True):
            self.assertFalse(self.ensure("again", "folder", "close", folder=str(other)))
            tags = [t for _, _, t in self.asked]
            self.assertEqual([False, False, True], ["without" in t for t in tags])
            self.assertNotIn("without", (tags[2][0], tags[2][-1]), "neither the first choice nor the last")
            self.assertIn("user/save_slots/save_rando/B/a/progress.sav", self.asked[-1][1])
            self.assertIsNone(backup.found(self.game))
            self.asked.clear()
            self.assertTrue(self.ensure("folder", "without", folder=str(other)))
            self.assertEqual("incomplete", backup.found(self.game))
            self.asked.clear()
            self.assertTrue(self.ensure(), "its answer is remembered")
            self.assertEqual([], self.asked)
        text = (self.dir / "backups/01/backup.txt").read_text()
        self.assertIn("\nwhole no\n", text)
        self.assertIn("\nmissing user/save_slots/save_rando/B/a/progress.sav|", text)
        to = self.dir.parent / "back"
        backup.put_back(str(self.dir / "backups/01"), str(to))
        self.assertEqual(set(HELD) - {"user/save_slots/save_rando/B/a/progress.sav"}, set(self.tree(to)))
        # (a later step asks again: the answer was for this one)
        with mock.patch.object(backup, "STEP", backup.STEP + 1):
            self.assertIsNone(backup.found(self.game))

    def test_with_room_for_the_saves_alone_the_seeds_are_left_out_and_listed(self):
        other = self.dir.parent / "another drive"
        other.mkdir()
        self.put("user/save_slots/seeds/A/romfs/big.bin", "x" * (40 << 20))
        with mock.patch.object(backup.shutil, "disk_usage", lambda path: mock.Mock(free=20 << 20)):
            self.assertFalse(self.ensure("folder", "close", folder=str(other)))
            self.assertTrue(self.ensure("folder", "without", folder=str(other)))
        self.assertEqual("incomplete", backup.found(self.game))
        to = self.dir.parent / "back"
        backup.put_back(str(self.dir / "backups/01"), str(to))
        got, seeds = set(self.tree(to)), {n for n in HELD if n.startswith(backup.BIG)}
        self.assertEqual(set(HELD) - seeds, got)
        self.assertIn("user/save_rando/a/progress.sav", got)
        self.assertFalse((self.dir / "backups/01" / backup.short("mods/rando-seed")).exists(), "an empty folder for a seed that isn't in it")
        text = (self.dir / "backups/01/backup.txt").read_text()
        for rel in seeds | {"user/save_slots/seeds/A/romfs/big.bin"}:
            self.assertIn("\nmissing %s|there was no room for it\n" % rel, text)

    def test_a_seed_that_waits_anywhere_never_stops_an_incomplete_one(self):
        for at in ("seeds/A", ".n", ".o/A", ".g/A", ".d"):
            with self.subTest(at):
                shutil.rmtree(self.dir / "backups", ignore_errors=True)
                for left in (self.dir / "user").rglob("big.bin"):
                    left.unlink()
                big = "user/save_slots/%s/romfs/big.bin" % at
                self.put(big, "x" * (40 << 20))
                with mock.patch.object(backup.shutil, "disk_usage", lambda path: mock.Mock(free=20 << 20)):
                    other = self.dir.parent / ("other " + at.replace("/", " "))
                    other.mkdir()
                    self.assertTrue(self.ensure("folder", "without", folder=str(other)))
                self.assertIn("\nmissing %s|there was no room for it\n" % big, (self.dir / "backups/01/backup.txt").read_text())

    def test_when_even_that_cannot_be_written_nothing_starts(self):
        other = self.dir.parent / "another drive"
        other.mkdir()
        with self.full():
            self.assertFalse(self.ensure("folder", "without", "close", folder=str(other)))
        self.assertIsNone(backup.found(self.game))

    # ---- unfinished ones ----
    def test_our_unfinished_one_is_replaced_and_no_one_elses(self):
        self.put("backups/n/unfinished.txt", backup.UNFINISHED + "\n" + self.game + "\n")
        self.put("backups/n/o/rando/collected.txt", "half")
        self.put("backups/01/a players own.txt", "theirs")
        self.assertTrue(self.ensure())
        self.assertEqual(["01", "02"], self.made())
        self.assertEqual("theirs", (self.dir / "backups/01/a players own.txt").read_text())
        self.assertFalse((self.dir / "backups/02/unfinished.txt").exists())
        shutil.rmtree(self.dir / "backups")
        for text in (None, "something else\n", backup.UNFINISHED + "\n/another/game\n"):
            with self.subTest(text=text):
                self.put("backups/n/theirs.txt", "theirs")
                if text:
                    self.put("backups/n/unfinished.txt", text)
                self.assertFalse(self.ensure())
                self.assertEqual("theirs", (self.dir / "backups/n/theirs.txt").read_text())

    # ---- links ----
    def test_links_are_followed_at_the_top_and_never_below(self):
        drive = self.dir.parent / "drive"
        drive.mkdir()
        (self.dir / "mods").rename(drive / "mods")
        (self.dir / "mods").symlink_to(drive / "mods")
        self.assertTrue(self.ensure())
        self.assertEqual("this is mods/rando-seed/romfs/a.bin", (self.dir / "backups/01/m/romfs/a.bin").read_text())
        self.assertIn("link mods|%s\n" % (drive / "mods"), (self.dir / "backups/01/backup.txt").read_text())
        shutil.rmtree(self.dir / "backups")
        (drive / "private.txt").write_text("elsewhere")
        for target in (drive / "private.txt", drive, drive / "gone", self.dir):
            with self.subTest(str(target)):
                link = self.dir / "user/save_rando/a/link"
                link.symlink_to(target)
                self.assertFalse(self.ensure())
                self.assertIn("user/save_rando/a/link", self.asked[-1][1])
                self.assertEqual([], self.made())
                link.unlink()
        self.assertEqual("elsewhere", (drive / "private.txt").read_text())

    # ---- the game, and Play ----
    def test_the_game_opened_meanwhile_stops_it(self):
        class Open(OSError):
            pass
        for at in (1, 2, 3):
            with self.subTest(at=at):
                shutil.rmtree(self.dir / "backups", ignore_errors=True)
                count = [0]

                def closed():
                    count[0] += 1
                    if count[0] == at:
                        raise Open("it is open")
                with self.assertRaises(Open):
                    self.ensure(closed=closed)
                    self.ensure(closed=closed)
                self.assertNotIn("n", self.made())

    def play(self, *args, before=None):
        self.put("hookshot", "#!/bin/sh\ntrue\n")
        os.chmod(self.dir / "hookshot", 0o755)
        (self.dir / "user/willow_switching.txt").unlink(missing_ok=True)
        told = []
        with mock.patch.object(play, "tell", told.append), mock.patch.object(os, "execve", lambda *a: self.fail("started")):
            return play.main([self.game, *args], before), told

    def test_play_makes_it_before_the_menu_and_every_change(self):
        seen = []

        def menu(game):
            seen.append((backup.found(game), self.tree(without=("backups",)) == before))
            return False
        self.play("--prepare", before=lambda game: False)
        shutil.rmtree(self.dir / "backups")
        before = self.tree()
        self.assertEqual(0, self.play(before=menu)[0])
        self.assertEqual([("whole", True)], seen)

    def test_play_opens_nothing_without_it(self):
        self.play("--prepare", before=lambda game: False)
        shutil.rmtree(self.dir / "backups")
        before = self.tree()
        with self.full(), mock.patch.object(play, "prepare", lambda *a: self.fail("prepared")):
            code, told = self.play(before=lambda game: self.fail("the menu was shown"))
        self.assertEqual((1, before), (code, self.tree()))

    def test_the_package_has_it(self):
        source = (ROOT / "scripts/linux/willow_package.py").read_text(encoding="utf-8")
        self.assertIn('"builder/linux/willow_backup.py"', source)


if __name__ == "__main__":
    unittest.main()
