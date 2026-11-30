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
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nx2" / "make_game.py"
sys.path.insert(0, str(ROOT / "nx2"))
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
                     staged_randomizer=lambda out: [], end_stale_games=lambda dirs: [], place_ngx_runtime=lambda out: None,
                     shader_list_current=lambda *a: True, seed_pipelines=lambda out: None, ship_state_list=lambda out: None,
                     game_title=SimpleNamespace(write_png=lambda *a: True), prune_object_cache=lambda work: 0,
                     keep_translation=lambda *a: None, _object_store=SimpleNamespace(prune=lambda: (0, 0)))
        names.update(patches)
        with mock.patch.dict(os.environ):
            os.environ.pop("HOOKSHOT_TOOLS", None)
            with mock.patch("builtins.print"):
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

        def stop(*a):
            raise Stopped
        with self.assertRaises(Stopped):
            self.update(ship_state_list=stop)
        self.assertTrue(self.mark.is_file())

    def test_the_mark_stays_when_a_new_file_is_gone_at_the_end(self):
        def lose(out):
            (self.out / "hookshot_vk.so").unlink()
        with self.assertRaises(SystemExit):
            self.update(ship_state_list=lose)
        self.assertTrue(self.mark.is_file())

    def test_something_else_in_the_marks_place_stops_before_any_swap(self):
        (self.root / "elsewhere").write_bytes(b"the player's")
        self.mark.symlink_to(self.root / "elsewhere")
        with self.assertRaises(SystemExit):
            self.update()
        self.assertEqual(self.contents(), [b"old"] * 3)
        self.assertEqual((self.root / "elsewhere").read_bytes(), b"the player's")
        self.assertTrue(self.mark.is_symlink())

    def test_only_an_update_on_linux_makes_one(self):
        for how in (dict(update=False), dict(linux=False)):
            with self.subTest(**how):
                seen = []
                self.update(ship_state_list=lambda out, seen=seen: seen.append(os.path.lexists(self.mark)), **how)
                self.assertEqual(seen, [False])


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
                    ran = subprocess.run([str(script)], text=True, capture_output=True, timeout=30)
                    if there:   # (the app says it itself: willow_app.py)
                        self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "app"))
                    elif mark:
                        self.assertNotEqual(ran.returncode, 0)
                        self.assertEqual(ran.stdout, "")
                        self.assertIn("finish", ran.stderr)
                    else:
                        self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "game"))


if __name__ == "__main__":
    unittest.main()
