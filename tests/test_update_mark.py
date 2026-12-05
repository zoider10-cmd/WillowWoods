"""An update on Linux that is cut short while it changes the game leaves .willow-update in the folder, and a folder with it (or
with .willow-install, an install's) is not started by its own starter (builder/linux/hookshot-folder).

The update (nx2/make_game.py --update) copies every new file beside the old one, then swaps them one by one: a stop between two
swaps leaves old and new files that still start as a game. The mark has to be there before the first swap and until the last
thing the finish writes, and a next update has to take it away. The real statements of make_game.py's main(), from the first
copy to the build's times, run on made-up files, with stand-ins for the scripts they start; "stopped" is an exception that
nothing there catches. Not checked: a real power cut, and the real files.

python -I -B tests/test_update_mark.py
"""
import ast
import errno
import importlib.util
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nx2" / "make_game.py"
sys.path.insert(0, str(ROOT / "nx2"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import between  # noqa: E402
spec = importlib.util.spec_from_file_location("make_game_mark", SOURCE)
make_game = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_game)
MARK, INSTALL_MARK = ".willow-update", ".willow-install"


class Stopped(BaseException):
    """the PC stops here"""


def assigned(node, name):
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)


def finish():
    main = next(n for n in ast.parse(SOURCE.read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    start = next(i for i, n in enumerate(main.body) if assigned(n, "staged"))
    end = next(i for i, n in enumerate(main.body) if i > start and assigned(n, "total_seconds"))
    return compile(ast.Module(body=main.body[start:end], type_ignores=[]), str(SOURCE), "exec")


FINISH = finish()


class UpdateMark(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="hookshot-mark-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out, self.work = self.root / "game", self.root / "work"
        for d in (self.out, self.root / "tools"):
            d.mkdir(parents=True)
        self.files = ("hookshot", "hookshot_vk.so")
        for n in self.files:
            (self.out / n).write_bytes(b"old " + n.encode())
        (self.out / "image.bin").write_bytes(b"old image")
        self.mark = self.out / MARK

    def packaged(self):
        """the folder as the AppImage builds it: the game in bin/, its starter in the folder"""
        starter = self.root / "tools" / "builder" / "linux" / "hookshot-folder"
        starter.parent.mkdir(parents=True)
        starter.write_text("#!/bin/sh\n", encoding="utf-8")
        (self.out / "bin").mkdir()
        for n in self.files:
            (self.out / n).rename(self.out / "bin" / n)
        (self.out / "hookshot").write_text("old starter", encoding="utf-8")
        self.tools = "tools"

    def update(self, update=True, linux=True, run=lambda *a, **k: 0, **patches):
        for n, d in [(n, "build") for n in self.files] + [("image.bin", "image")]:   # (a whole update lets its build files go)
            (self.work / "sa" / d).mkdir(parents=True, exist_ok=True)
            (self.work / "sa" / d / n).write_bytes(b"new " + n.encode())
        phases = SimpleNamespace(part=lambda *a: None)
        names = dict(make_game.__dict__, built=str(self.work / "sa" / "build"), out=str(self.out), work=str(self.work),
                     romfs=str(self.out / "romfs"), exefs=str(self.work / "exefs"), key="key", env={},
                     ROOT=str(self.root / "tools"), LINUX=linux, PHASES=phases, run=run, BESIDE=list(self.files),
                     a=SimpleNamespace(fsr=False, no_fsr=False, update=str(self.out) if update else None, language="en-US",
                                       fetch_fsr_runtime=False, fetch_xess_runtime=False),
                     staged_randomizer=lambda out: [], staged_coop=lambda out: [], end_stale_games=lambda dirs: [], place_ngx_runtime=lambda out: None,
                     shader_list_current=lambda *a: True, seed_pipelines=lambda out: None, ship_state_list=lambda out: None,
                     game_title=SimpleNamespace(write_png=lambda *a: True), prune_object_cache=lambda work: 0,
                     keep_translation=lambda *a: None, _object_store=SimpleNamespace(prune=lambda: (0, 0)))
        names.update(patches)
        with mock.patch.dict(os.environ):
            os.environ.pop("HOOKSHOT_TOOLS", None)
            if getattr(self, "tools", None):
                os.environ["HOOKSHOT_TOOLS"] = self.tools
            with mock.patch("builtins.print"), mock.patch.object(make_game, "ROOT", names["ROOT"]):
                exec(FINISH, names)

    def contents(self):
        return [(self.out / n).read_bytes().split()[0] for n in (*self.files, "image.bin")]

    def test_a_whole_update_leaves_no_mark(self):
        self.update()
        self.assertEqual(self.contents(), [b"new"] * 3)
        self.assertFalse(os.path.lexists(self.mark))

    def test_no_mark_while_the_new_files_are_only_copied(self):
        copy, seen = shutil.copy2, []

        def copying(src, dst):
            seen.append(self.mark.exists())
            if len(seen) == 3:
                raise Stopped
            return copy(src, dst)
        with mock.patch.object(make_game.shutil, "copy2", copying), self.assertRaises(Stopped):
            self.update()
        self.assertEqual((seen, self.mark.exists()), ([False] * 3, False))
        self.assertEqual(self.contents(), [b"old"] * 3)

    def test_a_stop_at_any_swap_leaves_the_mark_and_the_next_update_takes_it_away(self):
        replace = os.replace
        for at in range(3):
            for after in (False, True):
                with self.subTest(swap=at, after=after):
                    for n in (*self.files, "image.bin"):
                        (self.out / n).write_bytes(b"old " + n.encode())
                    swaps = []

                    def swapping(src, dst, *rest, at=at, after=after, swaps=swaps, **more):
                        mine = str(src).endswith(".new") and Path(dst).name in (*self.files, "image.bin")
                        if mine:
                            self.assertTrue(self.mark.is_file(), "no mark before a swap")
                            swaps.append(dst)
                            if len(swaps) == at + 1 and not after:
                                raise Stopped
                        replace(src, dst, *rest, **more)
                        if mine and len(swaps) == at + 1:
                            raise Stopped
                    with mock.patch.object(make_game.os, "replace", swapping), self.assertRaises(Stopped):
                        self.update()
                    self.assertTrue(self.mark.is_file())
                    self.assertEqual(self.contents().count(b"new"), at + after)
                    self.update()
                    self.assertEqual(self.contents(), [b"new"] * 3)
                    self.assertFalse(os.path.lexists(self.mark))

    def test_the_mark_stays_until_the_last_file_is_written(self):
        seen = []

        def script(command, *a, **k):
            seen.append(self.mark.is_file())
            return 0
        self.update(run=script, ship_state_list=lambda out: seen.append(self.mark.is_file()))
        self.assertGreater(len(seen), 3)
        self.assertTrue(all(seen), seen)

        for n in self.files:   # (other files than the new ones again: nothing to change makes no mark)
            for path in self.out.rglob(n):
                path.write_bytes(b"old " + n.encode())
        (self.out / make_game.INSTALLED_NOTE).unlink()

        def stop(*a):
            raise Stopped
        with self.assertRaises(Stopped):
            self.update(ship_state_list=stop)
        self.assertTrue(self.mark.is_file())

    def test_the_launcher_is_swapped_in_whole_after_everything_else(self):
        new = self.root / "tools" / "launcher" / "Willow Woods Launcher.exe"
        new.parent.mkdir()
        new.write_bytes(b"new launcher")
        (self.root / "tools" / "VERSION").write_text("v9\n", encoding="utf-8")
        mine, copy, replace, seen = self.out / new.name, shutil.copy2, os.replace, []
        mine.write_bytes(b"old launcher")
        older = self.out / "Mako Launcher.exe"
        older.write_bytes(b"an older one")

        def half(src, dst, *a, **k):
            if "Launcher.exe" in str(dst):
                Path(dst).write_bytes(b"new lau")
                raise OSError(errno.ENOSPC, "full")
            return copy(src, dst, *a, **k)
        # (an update that leaves the launcher there was is not finished: that one offers the update again and has none of the new
        #  one's care for saves and seeds. Said, and the mark stays, so the next update goes on from here)
        with mock.patch.object(make_game.shutil, "copy2", half), self.assertRaises(SystemExit):
            self.update()
        self.assertEqual((b"old launcher", True, True), (mine.read_bytes(), older.exists(), self.mark.is_file()))
        self.assertEqual([], [p.name for p in self.out.iterdir() if p.name.endswith(".new")], "no part of it is left")
        synced, sync = [], make_game.sync_path

        def syncing(path):
            synced.append(Path(path).name)
            return sync(path)
        for n in self.files:
            for path in self.out.rglob(n):
                path.write_bytes(b"old " + n.encode())
        (self.out / make_game.INSTALLED_NOTE).unlink()
        (self.out / "hookshot_version.txt").unlink()

        def swapping(src, dst, *a, **k):
            if Path(dst).name == new.name:
                seen.append((self.mark.is_file(), (self.out / "language.txt").is_file(), (self.out / "hookshot_version.txt").is_file(),
                             Path(src).read_bytes(), new.name + ".new" in synced))
            return replace(src, dst, *a, **k)
        with mock.patch.object(make_game.os, "replace", swapping), mock.patch.object(make_game, "sync_path", syncing):
            self.update(ship_state_list=lambda out: self.assertEqual(b"old launcher", mine.read_bytes()))
        self.assertEqual([(True, True, True, b"new launcher", True)], seen)
        self.assertEqual((b"new launcher", False, False), (mine.read_bytes(), older.exists(), self.mark.exists()))
        self.assertEqual([], [p.name for p in self.out.iterdir() if p.name.endswith(".new")])

    def test_a_language_chosen_while_it_is_built_stays(self):
        language = self.out / "language.txt"
        for update, want in ((True, "\nde\n"), (False, "\nen-US\n")):   # (a build's is chosen with it)
            with self.subTest(update=update):
                language.write_text("# words\n\nde\n", encoding="utf-8")
                self.update(update)
                self.assertIn(want, language.read_text(encoding="utf-8"))

    def test_the_mark_stays_when_a_new_file_is_gone_at_the_end(self):
        def lose(out):
            (self.out / "hookshot_vk.so").unlink()
        with self.assertRaises(SystemExit):
            self.update(ship_state_list=lose)
        self.assertTrue(self.mark.is_file())

    def test_something_else_in_the_marks_place_stops_before_any_swap(self):
        (self.root / "elsewhere").write_bytes(b"the player's")
        try:
            self.mark.symlink_to(self.root / "elsewhere")
            still = self.mark.is_symlink
        except OSError:   # (Windows makes a link only for an administrator or in Developer Mode: a folder there instead)
            self.mark.mkdir()
            still = self.mark.is_dir
        with self.assertRaises(SystemExit):
            self.update()
        self.assertEqual(self.contents(), [b"old"] * 3)
        self.assertEqual((self.root / "elsewhere").read_bytes(), b"the player's")
        self.assertTrue(still())

    def test_a_rebuild_over_a_game_makes_one_and_a_first_build_does_not(self):
        for there in (True, False):
            with self.subTest(a_game_is_there=there):
                if not there:
                    for path in [p for p in self.out.rglob("*") if p.is_file()]:
                        path.unlink()
                seen = []
                self.update(False, ship_state_list=lambda out, seen=seen: seen.append(os.path.lexists(self.mark)))
                self.assertEqual(([there], False), (seen, os.path.lexists(self.mark)))

    def test_a_build_that_changes_no_game_file_makes_none(self):
        self.update()
        for before in (False, True):   # (one cut short after its last swap: this one finishes it)
            with self.subTest(mark_before=before):
                if before:
                    self.mark.write_text(make_game.UPDATE_MARK_TEXT, encoding="utf-8")
                seen = []
                self.update(ship_state_list=lambda out, seen=seen: seen.append(os.path.lexists(self.mark)))
                self.assertEqual(([before], False), (seen, os.path.lexists(self.mark)))

    def test_a_new_file_that_is_gone_before_the_first_swap_changes_nothing(self):
        for gone in ("hookshot", "hookshot_vk.so"):
            with self.subTest(gone=gone):
                real = make_game.mark_update

                def lose(out, staged, gone=gone):
                    next(Path(dst + ".new") for _, dst in staged if os.path.basename(dst) == gone).unlink()   # (Windows joins with its own separator)
                    return real(out, staged)
                with self.assertRaises(SystemExit):
                    self.update(mark_update=lose)
                self.assertEqual(([b"old"] * 3, False), (self.contents(), os.path.lexists(self.mark)))


@unittest.skipUnless(sys.platform.startswith("linux"), "an update on Linux: its folders' fsync, flock and /proc")
class HardCases(UpdateMark):
    """what the review of the mark's first version found (2026-11-29). The base class's checks run again here, in the
    AppImage's layout"""

    def setUp(self):
        super().setUp()
        self.packaged()

    def contents(self):
        return [(self.out / n).read_bytes().split()[0] for n in ("bin/hookshot", "bin/hookshot_vk.so", "image.bin")]

    def test_a_stop_at_any_swap_leaves_the_mark_and_the_next_update_takes_it_away(self):
        names = ("bin/hookshot", "bin/hookshot_vk.so", "image.bin", "hookshot")
        replace, order = os.replace, []

        def note(src, dst, *rest, **more):
            if str(src).endswith(".new") and str(Path(dst).relative_to(self.out)) in names:
                self.assertTrue(self.mark.is_file(), "no mark before a swap")
                order.append(str(Path(dst).relative_to(self.out)))
                replace(src, dst, *rest, **more)
                raise Stopped
            return replace(src, dst, *rest, **more)
        with mock.patch.object(make_game.os, "replace", note), self.assertRaises(Stopped):
            self.update()
        self.assertEqual(["bin/hookshot"], order, "the program, which looks for the mark, is the first")
        self.assertTrue(self.mark.is_file())
        self.update()
        self.assertEqual(([b"new"] * 3, False), (self.contents(), self.mark.exists()))

    def test_the_program_there_was_is_always_the_first_replaced(self):
        # (a folder from before bin/: the old program at its top, which looks for no mark, would stay until the starter's turn)
        replace = os.replace
        for flat in (False, True):
            with self.subTest(flat=flat):
                if flat:
                    for n in self.files:
                        (self.out / "bin" / n).replace(self.out / n)
                    (self.out / "bin").rmdir()
                    (self.out / make_game.INSTALLED_NOTE).unlink(missing_ok=True)
                order = []

                def note(src, dst, *rest, order=order, **more):
                    if str(src).endswith(".new") and Path(dst).name in ("hookshot", "hookshot_vk.so", "image.bin"):
                        order.append(str(Path(dst).relative_to(self.out)))
                    return replace(src, dst, *rest, **more)
                with mock.patch.object(make_game.os, "replace", note):
                    self.update()
                self.assertEqual(["hookshot", "bin/hookshot"] if flat else ["bin/hookshot", "hookshot"], order[:2])
                self.assertEqual({"bin/hookshot", "bin/hookshot_vk.so", "image.bin", "hookshot"}, set(order))
                self.assertEqual(len(order), len(set(order)))
                for n in ("bin/hookshot", "bin/hookshot_vk.so"):
                    self.assertTrue((self.out / n).is_file())

    def test_the_mark_stays_when_a_new_file_is_gone_at_the_end(self):
        with self.assertRaises(SystemExit):
            self.update(ship_state_list=lambda out: (self.out / "bin" / "hookshot_vk.so").unlink())
        self.assertTrue(self.mark.is_file())

    def failing(self, code, when):
        real = os.fsync

        def fsync(fd):
            if when(fd, os.readlink("/proc/self/fd/%d" % fd)):
                raise OSError(code, os.strerror(code))
            return real(fd)
        return mock.patch.object(make_game.os, "fsync", fsync)

    def test_a_drive_that_cannot_sync_folders_still_updates(self):
        for code in (errno.EINVAL, errno.ENOTSUP):
            with self.subTest(code=code), self.failing(code, lambda fd, path: stat.S_ISDIR(os.fstat(fd).st_mode)):
                self.update()
                self.assertEqual(([b"new"] * 3, False), (self.contents(), self.mark.exists()))

    def test_a_failure_before_the_first_swap_leaves_the_old_game_open(self):
        replace = os.replace

        def refused(src, dst, *rest, **more):
            if str(src).endswith(".new"):
                raise refused.error
            return replace(src, dst, *rest, **more)
        for what, patch in (
                ("a folder's sync", self.failing(errno.EIO, lambda fd, path: stat.S_ISDIR(os.fstat(fd).st_mode))),
                ("a new file's sync", self.failing(errno.EIO, lambda fd, path: path.endswith(".new"))),
                ("a new file's sync, not supported", self.failing(errno.EINVAL, lambda fd, path: path.endswith(".new"))),
                ("the mark's own", self.failing(errno.ENOSPC, lambda fd, path: path.endswith(MARK))),
                ("the first swap, not allowed", PermissionError(errno.EPERM, "no")),
                ("the first swap, another error", OSError(errno.EIO, "no"))):
            if isinstance(patch, OSError):
                refused.error = patch
                patch = mock.patch.object(make_game.os, "replace", refused)
            for before in (False, True):   # (a mark from an update cut short before stays: that folder may be a mix)
                with self.subTest(what=what, mark_before=before):
                    for n in ("bin/hookshot", "bin/hookshot_vk.so", "image.bin"):
                        (self.out / n).write_bytes(b"old " + n.encode())
                    (self.out / make_game.INSTALLED_NOTE).unlink(missing_ok=True)
                    self.mark.unlink(missing_ok=True)
                    if before:
                        self.mark.write_text(make_game.UPDATE_MARK_TEXT, encoding="utf-8")
                    with patch, self.assertRaises((SystemExit, OSError)):
                        self.update()
                    self.assertEqual(([b"old"] * 3, before), (self.contents(), os.path.lexists(self.mark)))

    def test_a_failure_after_the_first_swap_keeps_the_mark(self):
        replace, done = os.replace, []

        def second(src, dst, *rest, **more):
            if str(src).endswith(".new"):
                done.append(dst)
                if len(done) == 2:
                    raise PermissionError(errno.EPERM, "no")
            return replace(src, dst, *rest, **more)
        with mock.patch.object(make_game.os, "replace", second), self.assertRaises(SystemExit):
            self.update()
        self.assertTrue(self.mark.is_file())

    def test_a_rebuild_takes_away_the_mark_of_an_update_cut_short(self):
        self.mark.write_text(make_game.UPDATE_MARK_TEXT, encoding="utf-8")
        seen = []
        self.update(update=False, ship_state_list=lambda out: seen.append(self.mark.is_file()))
        self.assertEqual(([True], [b"new"] * 3, False), (seen, self.contents(), os.path.lexists(self.mark)))

    def test_everything_written_is_on_the_drive_before_the_mark_goes(self):
        tag = self.root / "tools" / "VERSION"
        tag.write_text("v9\n", encoding="utf-8")
        real_sync, real_remove, real_replace, log = os.fsync, os.remove, os.replace, []

        def fsync(fd):
            log.append(("sync", os.readlink("/proc/self/fd/%d" % fd)))
            return real_sync(fd)

        def remove(path, *a, **k):
            log.append(("remove", str(path)))
            return real_remove(path, *a, **k)

        def replace(src, dst, *a, **k):
            log.append(("replace", str(dst)))
            return real_replace(src, dst, *a, **k)

        def script(command, *a, **k):
            for option, value in zip(command, command[1:]):
                if option in ("--out", "--icons"):
                    path = Path(value)
                    path = path if path.suffix else path / "deep" / "file.bin"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("made", encoding="utf-8")
            return 0
        player = self.out / "user" / "save.sav"
        player.parent.mkdir()
        player.write_text("the player's", encoding="utf-8")
        with mock.patch.object(make_game.os, "fsync", fsync), mock.patch.object(make_game.os, "remove", remove), \
                mock.patch.object(make_game.os, "replace", replace):
            self.update(run=script)
        end = log.index(("remove", str(self.mark)))
        first = next(i for i, (what, path) in enumerate(log) if what == "replace" and path.endswith("bin/hookshot"))
        early, late = ({path for what, path in part if what == "sync"} for part in (log[:first], log[first:end]))
        for name in ("bin/hookshot.new", "bin/hookshot_vk.so.new", "image.bin.new", MARK, ""):
            self.assertIn(str(self.out / name).rstrip("/"), early)
        made = [p for p in self.out.rglob("*") if self.out / "user" not in (p, *p.parents) and p.suffix != ".json"]
        self.assertGreater(len(made), 12)
        self.assertEqual(set(), {str(p) for p in made} - late)
        self.assertTrue({str(self.out / "language.txt"), str(self.out / "hookshot_version.txt"), str(self.out)} <= late)
        self.assertNotIn(str(player), early | late)

    def test_one_build_at_a_time_changes_a_folder(self):
        import fcntl
        for update in (True, False):
            with self.subTest(update=update):
                fd = os.open(self.out, os.O_RDONLY)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    with self.assertRaises(SystemExit):
                        self.update(update=update)
                finally:
                    os.close(fd)
                self.assertEqual([b"old"] * 3, self.contents())
                self.assertFalse(list(self.out.rglob("*.new")))
                self.assertFalse(os.path.lexists(self.mark))

    def test_the_folder_is_held_until_the_mark_is_gone_then_let_go(self):
        import fcntl

        def free():
            fd = os.open(self.out, os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except BlockingIOError:
                return False
            finally:
                os.close(fd)
        seen, real = [], make_game.unmark_update

        def last(*a):
            real(*a)
            seen.append(free())
        self.update(ship_state_list=lambda out: seen.append(free()), unmark_update=last)
        self.assertEqual(([False, False], True), (seen, free()))

    def test_a_game_opened_while_the_files_are_copied_stops_it_before_the_first_swap(self):
        import fcntl
        real, fds = make_game.mark_update, []

        def play_opens(out, staged):   # (a folder never played in: it had no user/ for the first look)
            made = real(out, staged)
            (self.out / "user").mkdir(exist_ok=True)
            fds.append(os.open(self.out / "user" / "willow_play.lock", os.O_RDWR | os.O_CREAT, 0o644))
            fcntl.flock(fds[-1], fcntl.LOCK_EX | fcntl.LOCK_NB)
            return made
        for what, patches in (("Play", dict(mark_update=play_opens)), ("the program", {})):
            for before in (False, True):
                with self.subTest(what=what, mark_before=before):
                    shutil.rmtree(self.out / "user", ignore_errors=True)
                    self.mark.unlink(missing_ok=True)
                    if before:
                        self.mark.write_text(make_game.UPDATE_MARK_TEXT, encoding="utf-8")
                    seen = [0]

                    def look(folders, seen=seen):
                        seen[0] += 1
                        return [4242] if what == "the program" and seen[0] == 2 else []
                    with mock.patch.object(make_game, "running_games", look), self.assertRaises(SystemExit):
                        self.update(**patches)
                    self.assertEqual(([b"old"] * 3, before), (self.contents(), os.path.lexists(self.mark)))
                    while fds:
                        os.close(fds.pop())
        self.mark.unlink()
        self.update()
        self.assertEqual([b"new"] * 3, self.contents())

    def test_the_two_tools_come_next_the_seed_tool_first_and_on_the_drive(self):
        rando = self.root / "tools" / "tools" / "rando"
        rando.mkdir(parents=True)
        (self.out / "rando").mkdir()
        names = ("rules.json", "rando_cosmetics.py", "rando_seed.py")
        for n in names:
            (rando / n).write_text("new " + n)
            (self.out / "rando" / n).write_text("old " + n)
        real_sync, real_replace, log = os.fsync, os.replace, []

        def fsync(fd):
            log.append(("sync", os.readlink("/proc/self/fd/%d" % fd)))
            return real_sync(fd)

        def replace(src, dst, *a, **k):
            real_replace(src, dst, *a, **k)
            log.append(("replace", str(dst)))
        for unchanged in (False, True):   # (programs that are the same already aren't swapped: the tools still come first)
            with self.subTest(programs_unchanged=unchanged):
                if unchanged:
                    for n in names:
                        (self.out / "rando" / n).write_text("old " + n)
                    (self.out / "image.bin").write_bytes(b"old image")
                log.clear()
                with mock.patch.object(make_game.os, "fsync", fsync), mock.patch.object(make_game.os, "replace", replace), \
                        mock.patch.object(make_game, "RANDO_FILES", names), mock.patch.object(make_game, "ROOT", str(self.root / "tools")):
                    self.update(staged_randomizer=make_game.staged_randomizer)
                swaps = [(i, os.path.relpath(path, self.out)) for i, (what, path) in enumerate(log) if what == "replace"]
                order = [n for _, n in swaps]
                programs = [] if unchanged else ["bin/hookshot", "hookshot"]
                self.assertEqual(programs + ["rando/rando_seed.py", "rando/rando_cosmetics.py"], order[:len(programs) + 2])
                at = {n: i for i, n in swaps}
                cosmetics, after = at["rando/rando_cosmetics.py"], swaps[len(programs) + 2][0]
                synced = {path for what, path in log[cosmetics:after] if what == "sync"}
                self.assertIn(str(self.out / "rando" / "rando_cosmetics.py"), synced)
                synced = {path for what, path in log[at["rando/rando_seed.py"]:cosmetics] if what == "sync"}
                self.assertIn(str(self.out / "rando" / "rando_seed.py"), synced)

    def test_every_program_is_on_the_drive_before_any_other_file_is_swapped(self):
        for n in self.files:   # (from before bin/: the one at the top is replaced, and a new one comes in bin/)
            (self.out / "bin" / n).replace(self.out / n)
        real_sync, real_replace, log = os.fsync, os.replace, []

        def fsync(fd):
            log.append(("sync", os.readlink("/proc/self/fd/%d" % fd)))
            return real_sync(fd)

        def replace(src, dst, *a, **k):
            real_replace(src, dst, *a, **k)
            log.append(("replace", str(dst)))
        with mock.patch.object(make_game.os, "fsync", fsync), mock.patch.object(make_game.os, "replace", replace):
            self.update()
        programs = [str(self.out / "hookshot"), str(self.out / "bin" / "hookshot")]
        swaps = [i for i, (what, path) in enumerate(log) if what == "replace"]
        self.assertEqual(programs, [log[i][1] for i in swaps[:2]])
        for i, program in enumerate(programs):
            after = {path for what, path in log[swaps[i]:swaps[i + 1]] if what == "sync"}
            self.assertTrue({program, os.path.dirname(program)} <= after, (program, after))

    def test_a_game_in_the_other_layout_is_seen_too(self):
        asked = []
        with mock.patch.object(make_game, "running_games", lambda folders: asked.append(set(folders)) or []):
            self.update()
        self.assertGreater(len(asked), 1)
        for folders in asked:
            self.assertEqual({str(self.out), str(self.out / "bin")}, folders)

    def test_a_game_or_menu_that_is_open_stops_an_update_before_anything_changes(self):
        import fcntl
        (self.out / "user").mkdir()
        fd = os.open(self.out / "user" / "willow_play.lock", os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(SystemExit):
                self.update()
        finally:
            os.close(fd)
        self.assertEqual(([b"old"] * 3, False), (self.contents(), os.path.lexists(self.mark)))
        # (a game that Play didn't start: its program is this folder's, also when that file has been replaced)
        program = self.out / "bin" / "hookshot"
        shutil.copyfile(shutil.which("sleep"), program)
        program.chmod(0o755)
        for replaced in (False, True):
            with self.subTest(replaced=replaced):
                running = subprocess.Popen([str(program), "60"])
                try:
                    if replaced:
                        program.unlink()
                        program.write_bytes(b"old hookshot")
                    with self.assertRaises(SystemExit):
                        self.update()
                    self.assertFalse(os.path.lexists(self.mark))
                    self.assertFalse(list(self.out.rglob("*.new")))
                finally:
                    running.kill()
                    running.wait()
        self.update()
        self.assertEqual([b"new"] * 3, self.contents())


class Windows(UpdateMark):
    """the same with Windows' steps (make_game.LINUX off; the program is first in BESIDE there too), on this system's files:
    no folder can be synced, a file only through a handle that can write, and another program may hold one for a moment.
    Windows itself isn't run: its own locks, moves and drives are tried there"""

    def setUp(self):
        super().setUp()
        self.slept = []
        for patch in (mock.patch.object(make_game, "LINUX", False), mock.patch.object(make_game, "ON_WINDOWS", True, create=True),
                      mock.patch.object(make_game.time, "sleep", self.slept.append)):
            patch.start()
            self.addCleanup(patch.stop)
        self.locked = []
        self.lock = None   # (a build that has the folder)

        def lock(f):
            self.locked.append(f.name)
            if self.lock:
                raise OSError(errno.EACCES, "held")
        patch = mock.patch.object(make_game, "lock_file", lock, create=True)
        patch.start()
        self.addCleanup(patch.stop)

    def update(self, update=True, linux=False, **more):
        super().update(update, linux, **more)

    def test_a_read_only_file_stops_before_anything_is_swapped(self):
        # (Windows doesn't replace one: the update would stop there every time, after the program)
        (self.out / "image.bin").chmod(0o444)
        real = os.access

        def access(path, mode, **k):   # (also where the test runs as root)
            return real(path, mode, **k) and not (mode == os.W_OK and not os.stat(path).st_mode & stat.S_IWUSR)
        with mock.patch.object(make_game.os, "access", access), self.assertRaises(SystemExit):
            self.update()
        self.assertEqual(([b"old"] * 3, False), (self.contents(), os.path.lexists(self.mark)))
        self.assertEqual(0o444, stat.S_IMODE((self.out / "image.bin").stat().st_mode), "and it is never unlocked")

    def test_an_open_game_in_either_layout_stops_it_before_the_first_swap(self):
        for at in (1, 2):   # (found by the look before the copies, or by the one after the mark)
            with self.subTest(look=at):
                asked = []

                def look(folders, at=at, asked=asked):
                    asked.append(set(folders))
                    return [4242] if len(asked) == at else []
                with mock.patch.object(make_game, "end_stale_games", look), self.assertRaises(SystemExit):
                    self.update()
                self.assertEqual([{str(self.out), str(self.out / "bin")}] * at, asked)
                self.assertEqual(([b"old"] * 3, False), (self.contents(), os.path.lexists(self.mark)))

    def test_folders_are_never_opened_to_sync_and_files_can_be_written(self):
        real, opened = os.open, []

        def opening(path, flags, *a, **k):
            opened.append((os.fspath(path), flags))
            return real(path, flags, *a, **k)
        with mock.patch.object(make_game.os, "open", opening):
            self.update()
        synced = [(path, flags) for path, flags in opened if str(self.out) in path]
        self.assertGreater(len(synced), 6)
        for path, flags in synced:
            self.assertFalse(os.path.isdir(path), path)
            self.assertTrue(flags & os.O_RDWR, path)

    def test_a_file_held_for_a_moment_at_the_end_does_not_keep_a_whole_game_shut(self):
        remove, tries = os.remove, []

        def held(path, *a, **k):
            if str(path) == str(self.mark):
                tries.append(path)
                if len(tries) < 4:
                    raise PermissionError(errno.EACCES, "held")
            return remove(path, *a, **k)
        real = os.open

        def no_write(path, flags, *a, **k):   # (an antivirus reads the new program: it can't be opened to write)
            if os.fspath(path) == str(self.out / "hookshot_vk.so"):
                raise PermissionError(errno.EACCES, "held")
            return real(path, flags, *a, **k)
        with mock.patch.object(make_game.os, "remove", held), mock.patch.object(make_game.os, "open", no_write):
            self.update()
        self.assertEqual((4, False, [b"new"] * 3), (len(tries), self.mark.exists(), self.contents()))

    def test_a_mark_that_cannot_be_removed_is_said_and_stays(self):
        remove = os.remove

        def held(path, *a, **k):
            if str(path) == str(self.mark):
                raise PermissionError(errno.EACCES, "held")
            return remove(path, *a, **k)
        with mock.patch.object(make_game.os, "remove", held), self.assertRaises(SystemExit):
            self.update()
        self.assertTrue(self.mark.is_file())
        self.assertEqual(10, sum(self.slept), "seconds it is tried for")

    def test_a_launcher_that_stays_held_is_not_a_finished_update(self):
        """(known problem 12, seen in Windows 2026-11-30: the launcher's file held by another program, the update tried for 10 s,
        wrote one line and ended as a success with the old launcher beside the new game. The player was told nothing)"""
        new = self.root / "tools" / "launcher" / make_game.LAUNCHER
        new.parent.mkdir()
        new.write_bytes(b"new launcher")
        mine, replace, said = self.out / new.name, os.replace, []
        mine.write_bytes(b"old launcher")

        def held(src, dst, *a, **k):
            if Path(dst).name == new.name:
                raise PermissionError(errno.EACCES, "held")
            return replace(src, dst, *a, **k)
        with mock.patch.object(make_game.os, "replace", held), mock.patch.object(make_game, "say", lambda kind, text: said.append((kind, text))), \
                self.assertRaises(SystemExit) as stopped:
            self.update()
        self.assertEqual(1, stopped.exception.code)
        self.assertEqual((b"old launcher", [b"new"] * 3), (mine.read_bytes(), self.contents()))
        self.assertTrue(self.mark.is_file(), "the game stays shut until an update puts the new launcher there")
        self.assertEqual(10, sum(self.slept), "seconds it is tried for")
        self.assertEqual([], [p.name for p in self.out.iterdir() if p.name.endswith(".new")], "no part of it is left")
        errors = [text for kind, text in said if kind == "error"]
        self.assertEqual(1, len(errors), said)
        for words in ("launcher", "Tracker", "update this game again"):   # (what holds it most often, and what to do)
            self.assertIn(words, errors[0])
        self.update()   # (the next update, nothing holding it)
        self.assertEqual((b"new launcher", False), (mine.read_bytes(), os.path.lexists(self.mark)))

    def test_a_first_build_without_its_launcher_is_still_a_game(self):
        # (no launcher was there: nothing old is left to mislead, and hookshot.exe starts the game itself)
        new = self.root / "tools" / "launcher" / make_game.LAUNCHER
        new.parent.mkdir()
        new.write_bytes(b"new launcher")
        copy = shutil.copy2

        def full(src, dst, *a, **k):
            if "Launcher.exe" in str(dst):
                raise OSError(errno.ENOSPC, "full")
            return copy(src, dst, *a, **k)
        with mock.patch.object(make_game.shutil, "copy2", full):
            self.update(False)
        self.assertEqual(([b"new"] * 3, False, False), (self.contents(), (self.out / new.name).exists(), os.path.lexists(self.mark)))

    def test_one_build_at_a_time_changes_a_folder(self):
        self.lock = True
        for update in (True, False):
            with self.subTest(update=update):
                with self.assertRaises(SystemExit):
                    self.update(update)
                self.assertEqual([b"old"] * 3, self.contents())
                self.assertFalse(list(self.out.rglob("*.new")))
                self.assertFalse(os.path.lexists(self.mark))
        self.assertTrue(self.locked)


class BesideTheFinish(unittest.TestCase):
    def test_a_list_that_stays_held_stops_nothing_and_leaves_the_old_one(self):
        import pipeline_states
        for what, name in (("seed_pipelines", "cache/hookshot_pipelines.bin"), ("ship_state_list", "hookshot_pipeline_states_shipped.bin")):
            for tries in (3, 999):
                with self.subTest(step=what, held_for=tries), tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp:
                    (Path(tmp) / "hookshot_pipelines_seed.bin").write_bytes(b"newstamp")
                    mine = Path(tmp) / "game" / name
                    mine.parent.mkdir(parents=True)
                    mine.write_bytes(b"old")
                    replace, seen = os.replace, []

                    def held(src, dst, *a, **k):
                        seen.append(dst)
                        if len(seen) <= tries:
                            raise PermissionError(errno.EACCES, "held")
                        return replace(src, dst, *a, **k)
                    said = []
                    with mock.patch.object(make_game, "ROOT", tmp), mock.patch.object(make_game, "ON_WINDOWS", True), \
                            mock.patch.object(make_game.time, "sleep", lambda s: None), mock.patch.object(make_game.os, "replace", held), \
                            mock.patch.object(pipeline_states, "sources_dir", lambda root: tmp), \
                            mock.patch.object(pipeline_states, "merged", lambda src, strict: [1]), \
                            mock.patch.object(pipeline_states, "pack", lambda recs: b"new list"), \
                            mock.patch("builtins.print", lambda *a, **k: said.append(str(a[0]))):
                        getattr(make_game, what)(os.path.join(tmp, "game"))
                    self.assertEqual((tries == 999, tries != 999), (any("left as it was" in s for s in said), any(s.startswith("the shipped ") for s in said)))
                    self.assertEqual(tries == 999, mine.read_bytes() == b"old")
                    self.assertEqual([mine.name], [f.name for f in mine.parent.iterdir() if f.is_file() and f.name.startswith(mine.name)])

    def test_a_language_file_that_cannot_be_read_is_no_language(self):
        with tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp:
            # (an old encoding's letters are only in its comments: the game reads its code, host/nn_applet.c. Not UTF-16's)
            for data, want in ((b"# Fran\xe7ais\n\nfr\n", "fr"), (b"\xff\xfe\n", None), ("fr\n".encode("utf-16"), None)):
                (Path(tmp) / "language.txt").write_bytes(data)
                self.assertEqual(want, make_game.folder_language(tmp))

    def test_a_moments_hold_of_the_pipeline_list_stops_nothing(self):
        with tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp:
            (Path(tmp) / "hookshot_pipelines_seed.bin").write_bytes(b"newstamp")
            replace, tries = os.replace, []

            def held(src, dst, *a, **k):
                tries.append(dst)
                if len(tries) < 4:
                    raise PermissionError(errno.EACCES, "held")
                return replace(src, dst, *a, **k)
            with mock.patch.object(make_game, "ROOT", tmp), mock.patch.object(make_game, "ON_WINDOWS", True, create=True), \
                    mock.patch.object(make_game, "LINUX", False), mock.patch.object(make_game.time, "sleep", lambda s: None), \
                    mock.patch.object(make_game.os, "replace", held):
                make_game.seed_pipelines(os.path.join(tmp, "game"))
            self.assertEqual(4, len(tries))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Play's lock")
    def test_an_open_games_files_are_not_replaced_from_another_build(self):
        # (--romfs-from: the folders of a build that is there already; what is checked of them isn't looked at here)
        import fcntl
        source = between(SOURCE.read_text(encoding="utf-8"), "def romfs_from_build(", "\ndef ")
        start = source.index("    try:\n        link_or_copy(src_romfs, staged_romfs)")
        code = compile("def swap(other, out, src_romfs, src_kept, staged_romfs, staged_kept, romfs, kept, exefs, marks, stamp):\n" + source[start:],
                       "romfs_from_build", "exec")
        for opened in (True, False):
            with self.subTest(open=opened), tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp:
                names = ("other/romfs", "other/kept", "game/romfs", "game/kept", "game/user")
                for n in names:
                    (Path(tmp) / n).mkdir(parents=True)
                (Path(tmp) / "other/romfs/a").write_text("new")
                (Path(tmp) / "game/romfs/a").write_text("old")
                out = os.path.join(tmp, "game")
                (Path(out) / ".hookshot_romfs").write_text("stamp")
                fd = os.open(os.path.join(out, "user", "willow_play.lock"), os.O_RDWR | os.O_CREAT, 0o644)
                space = dict(make_game.__dict__, link_or_copy=shutil.copytree)
                exec(code, space)
                p = lambda n, tmp=tmp: os.path.join(tmp, n)   # noqa: E731
                args = (p("other"), out, p("other/romfs"), p("other/kept"), p("game/romfs.part"), p("game/kept.part"), p("game/romfs"),
                        p("game/kept"), p("exefs"), [os.path.join(out, n) for n in make_game.ROMFS_MARKS], "new stamp")
                try:
                    with mock.patch("builtins.print"), mock.patch.object(make_game, "running_games", lambda folders: []):
                        if opened:
                            fcntl.flock(fd, fcntl.LOCK_EX)
                            with self.assertRaises(SystemExit):
                                space["swap"](*args)
                        else:
                            self.assertTrue(space["swap"](*args))
                finally:
                    os.close(fd)
                    make_game.release_game()
                self.assertEqual("old" if opened else "new", (Path(out) / "romfs/a").read_text())
                self.assertEqual("stamp" if opened else "new stamp", (Path(out) / ".hookshot_romfs").read_text().strip())
                self.assertEqual([], [n for n in os.listdir(out) if n.endswith(".part")], "its copies are left behind")

    def test_the_pipeline_list_is_the_old_one_or_a_whole_new_one(self):
        with tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp:
            tools, out = Path(tmp) / "tools", Path(tmp) / "game"
            (out / "cache").mkdir(parents=True)
            tools.mkdir()
            (tools / "hookshot_pipelines_seed.bin").write_bytes(b"newstamp" + b"list" * 50)
            mine = out / "cache" / "hookshot_pipelines.bin"
            mine.write_bytes(b"oldstamp" + b"mine")

            def cut_short(src, dst, *a, **k):
                Path(dst).write_bytes(b"newstamp" + b"li")
                raise OSError(errno.ENOSPC, "full")
            with mock.patch.object(make_game, "ROOT", str(tools)):
                with mock.patch.object(make_game.shutil, "copyfile", cut_short), self.assertRaises(OSError):
                    make_game.seed_pipelines(str(out))
                self.assertEqual(b"oldstamp" + b"mine", mine.read_bytes())
                make_game.seed_pipelines(str(out))
            self.assertEqual((tools / "hookshot_pipelines_seed.bin").read_bytes(), mine.read_bytes())

    def test_the_folder_is_held_and_its_game_looked_for_before_the_build_changes_it(self):
        # (main() as it is written: what is before the finish isn't run here)
        main = next(n for n in ast.parse(SOURCE.read_text(encoding="utf-8")).body
                    if isinstance(n, ast.FunctionDef) and n.name == "main")

        def lines(name, argument=None):
            return [n.lineno for n in ast.walk(main) if isinstance(n, ast.Call) and
                    getattr(n.func, "id", getattr(n.func, "attr", None)) == name and
                    (argument is None or any(isinstance(x, ast.Name) and x.id == argument for a in n.args for x in ast.walk(a)))]
        marks = lines("open", "FSR_MARK") + lines("open", "FAST_MARK")
        removed = lines("rmtree", "romfs") + lines("rmtree", "kept") + lines("rmtree", "game")
        self.assertTrue(marks and removed)
        self.assertLess(min(lines("hold_game")), min(marks + removed))
        replaced = min(lines("rmtree", "romfs"))
        self.assertTrue([n for n in lines("close_to_games") if replaced - 4 <= n < replaced], "just before romfs is replaced")


@unittest.skipUnless(sys.platform.startswith("linux"), "a Windows game built on Linux")
class WindowsGameBuiltOnLinux(UpdateMark):
    """LINUX is off, but Linux's rules hold: it replaces a read-only file, and can sync one, and a folder"""

    def update(self, update=True, linux=False, **more):
        with mock.patch.object(make_game, "LINUX", False), mock.patch.object(make_game, "end_stale_games", lambda dirs: []):
            super().update(update, linux, **more)

    def test_a_read_only_file_is_replaced_and_synced_as_are_the_folders(self):
        (self.out / "image.bin").chmod(0o444)
        real, synced = os.fsync, set()

        def fsync(fd):
            synced.add(os.readlink("/proc/self/fd/%d" % fd))
            return real(fd)
        access = os.access
        with mock.patch.object(make_game.os, "fsync", fsync), mock.patch.object(
                make_game.os, "access", lambda path, mode, **k: False if mode == os.W_OK else access(path, mode, **k)):
            self.update()
        self.assertEqual(([b"new"] * 3, False), (self.contents(), self.mark.exists()))
        self.assertTrue({str(self.out), str(self.out / "image.bin.new"), str(self.out / "image.bin")} <= synced, synced)


class RealLock(unittest.TestCase):
    """lock_file() itself, on the system this runs on, and hold_game() with it: another process is refused until this lets go"""

    def test_another_process_is_refused_until_it_is_let_go(self):
        with tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp, mock.patch.dict(os.environ, {"TMP": tmp, "TEMP": tmp, "TMPDIR": tmp}):
            out = os.path.join(tmp, "a game")
            os.mkdir(out)
            other = "import sys; sys.path.insert(0, sys.argv[1]); import make_game as m; m.LINUX = sys.argv[3] == 'True'; " \
                "m.ON_WINDOWS = not m.LINUX; m.hold_game(sys.argv[2])"
            for linux in (False, True) if sys.platform.startswith("linux") else (False,):
                def tries(linux=linux):
                    return subprocess.run([sys.executable, "-I", "-B", "-c", other, str(ROOT / "nx2"), out, str(linux)],
                                          capture_output=True, text=True, timeout=60)
                with self.subTest(linux=linux), mock.patch.object(make_game, "LINUX", linux), \
                        mock.patch.object(make_game, "ON_WINDOWS", not linux, create=True), mock.patch.object(tempfile, "tempdir", None):
                    make_game.hold_game(out)
                    self.addCleanup(make_game.release_game)
                    refused = tries()
                    self.assertEqual(1, refused.returncode, refused.stderr)
                    self.assertIn("Another build", refused.stdout)
                    make_game.hold_game(out)   # (its own again: kept, not lost)
                    self.assertEqual(1, tries().returncode)
                    make_game.release_game()
                    free = tries()
                    self.assertEqual(0, free.returncode, free.stdout + free.stderr)
                    self.assertEqual([], os.listdir(out), "nothing is left in the game's folder")


class ProgramFirst(UpdateMark):
    def test_the_program_is_on_the_drive_before_anything_else_is_swapped(self):
        real_sync, real_replace, log = os.fsync, os.replace, []

        def fsync(fd):
            log.append(("sync", os.readlink("/proc/self/fd/%d" % fd)))
            return real_sync(fd)

        def replace(src, dst, *a, **k):
            real_replace(src, dst, *a, **k)
            log.append(("replace", str(dst)))
        for linux in (True, False):
            if not sys.platform.startswith("linux"):
                self.skipTest("/proc")
            with self.subTest(linux=linux), mock.patch.object(make_game.os, "fsync", fsync), \
                    mock.patch.object(make_game.os, "replace", replace), mock.patch.object(make_game, "LINUX", linux), \
                    mock.patch.object(make_game, "ON_WINDOWS", not linux, create=True), \
                    mock.patch.object(make_game, "lock_file", lambda f: None, create=True):
                log.clear()
                (self.out / make_game.INSTALLED_NOTE).unlink(missing_ok=True)
                self.update(linux=linux)
                swaps = [i for i, (what, path) in enumerate(log) if what == "replace"]
                self.assertEqual(str(self.out / "hookshot"), log[swaps[0]][1])
                between = {path for what, path in log[swaps[0]:swaps[1]] if what == "sync"}
                self.assertIn(str(self.out / "hookshot"), between)
                self.assertEqual(linux, str(self.out) in between)


@unittest.skipIf(os.name == "nt", "the Linux folder's starter")
class Starter(unittest.TestCase):
    def test_a_folder_with_a_mark_is_not_started(self):
        for mark in (None, MARK, INSTALL_MARK, "link"):
            for there in (True, False):
                with self.subTest(mark=mark, app=there), tempfile.TemporaryDirectory(prefix="hookshot-mark-") as tmp:
                    game, app = Path(tmp) / "a game", Path(tmp) / "app"
                    (game / "bin").mkdir(parents=True)
                    for path, says in ((game / "bin" / "hookshot", "game"), (app, "app")):
                        path.write_text("#!/bin/sh\necho %s\n" % says, encoding="utf-8")
                        path.chmod(0o755)
                    if not there:
                        app.unlink()
                    (game / "hookshot_version.txt").write_text("version=v1\nbuilder=%s\n" % app, encoding="utf-8")
                    if mark == "link":
                        (game / MARK).symlink_to(Path(tmp) / "nowhere")
                    elif mark:
                        (game / mark).write_text("{}\n", encoding="utf-8")
                    script = game / "hookshot"
                    shutil.copyfile(ROOT / "builder" / "linux" / "hookshot-folder", script)
                    script.chmod(0o755)
                    tools = Path(tmp) / "tools"   # (no dialog program to find, and no screen: no window)
                    tools.mkdir()
                    for name in ("sh", "dirname", "echo"):
                        os.symlink(shutil.which(name), tools / name)
                    ran = subprocess.run([str(script)], text=True, capture_output=True, timeout=30, env={"PATH": str(tools)})
                    if there:   # (the app says it itself: willow_app.py)
                        self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "app"))
                    elif mark:
                        self.assertNotEqual(ran.returncode, 0)
                        self.assertEqual(ran.stdout, "")
                        self.assertIn("finish", ran.stderr)
                    else:   # (never the game by itself: tests/test_linux_saves_stay.py)
                        self.assertEqual((1, ""), (ran.returncode, ran.stdout))
                        self.assertIn("moved, renamed or deleted", ran.stderr)


if __name__ == "__main__":
    unittest.main()
