"""What the Willow Woods AppImage opens (builder/linux/willow_app.py): the game folder chosen before, or the one asked for,
and only a built one. No window and no game: a folder made here.

    python -I -B tests/test_willow_app.py
"""
import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl, /proc)"}
if os.name != "nt":
    sys.path.insert(0, str(ROOT / "builder" / "linux"))
    app = importlib.import_module("willow_app")


@unittest.skipIf(os.name == "nt", "Linux's menu")
class App(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="willow-app-")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.told, self.played = [], []
        for patch in (mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.dir / "config")}),
                      mock.patch.object(app.play, "tell", self.told.append),
                      mock.patch.object(app.play, "main", lambda argv, before: self.played.append((argv, before)) or 7)):
            patch.start()
            self.addCleanup(patch.stop)

    def game(self, name="Games é/Willow Woods"):
        folder = self.dir / name
        folder.mkdir(parents=True)
        (folder / "hookshot").write_text("")
        (folder / "hookshot").chmod(0o755)
        (folder / "image.bin").write_text("")
        return str(folder)

    def find(self, answers, picks):
        found = app.find(lambda *a: answers.pop(0), lambda: picks.pop(0))
        self.assertEqual(([], []), (answers, picks))
        return found

    def test_a_folder_given_is_opened_with_the_menu_and_not_kept(self):
        for args in (["/x"], ["--play", "/x"], ["--launch", "/x"]):
            self.assertEqual(7, app.main(args, lambda name: name == "zenity"))
        self.assertEqual([(["/x"], app.menu.opened)] * 3, self.played)
        self.assertFalse((self.dir / "config").exists())

    def test_anything_else_opens_nothing(self):
        with mock.patch("sys.stdout"):
            for args in (["--update", "/x"], ["/x", "/y"], ["--repair"]):
                self.assertEqual(2, app.main(args, lambda name: True))
        self.assertEqual([], self.played)

    def test_the_one_picked_is_kept_and_not_asked_for_again(self):
        game = self.game()
        self.assertEqual(game, self.find(["pick", "pick", "pick"], [None, str(self.dir), game]))
        self.assertEqual(1, len(self.told))
        self.assertIn("no built game", self.told[0])
        self.assertEqual(game, self.find([], []))

    def test_closed_opens_nothing(self):
        for answer in ("close", None):
            self.assertIsNone(self.find([answer], []))
        self.assertFalse((self.dir / "config").exists())
        with mock.patch.object(app, "find", lambda: None):
            self.assertEqual(0, app.main([], lambda name: True))
        self.assertEqual([], self.played)

    def test_an_installed_folder_is_kept_and_opened(self):
        game = self.game()
        found = app.find(lambda *a: "install", lambda: self.fail("no folder is asked for"), lambda: game)
        self.assertEqual((game, game), (found, self.find([], [])))

    def test_an_install_that_is_closed_or_cannot_be_shown_asks_again(self):
        def none():
            raise app.install.InstallError("no GTK")
        answers = ["install", "install", "close"]
        installers = [lambda: None, none]
        self.assertIsNone(app.find(lambda *a: answers.pop(0), None, lambda: installers.pop(0)()))
        self.assertEqual(["no GTK"], self.told)

    def test_an_unfinished_install_is_never_opened(self):
        game = self.game()
        app.keep(game)
        for mark in (app.install.MARK_TEXT, "something else"):
            Path(game, app.install.MARK).write_text(mark)
            self.told.clear()
            self.assertIsNone(self.find(["pick", "close"], [game]))
            self.assertEqual(1, app.main([game], lambda name: True))
            self.assertEqual(2, len([t for t in self.told if "didn't finish" in t]))
        self.assertEqual([], self.played)

    def test_without_a_way_to_ask_it_says_so(self):
        said = []
        with mock.patch.object(app, "explain", said.append):
            self.assertEqual(1, app.main([], lambda name: False))
        self.assertIn("needs kdialog or zenity", said[0])
        self.assertEqual([], self.played)

    def test_it_is_said_with_whatever_there_is(self):
        ran = []

        def run(command, **how):
            ran.append(command[0])
            if command[0] == "gdbus":
                raise OSError("gone")
            return mock.Mock(returncode=command[0] == "notify-send")
        with mock.patch("sys.stderr"):
            self.assertTrue(app.explain("text", lambda name: True, run))
            self.assertFalse(app.explain("text", lambda name: False, run))
        self.assertEqual(["notify-send", "gdbus", "xmessage"], ran)

    def test_a_terminal_install_needs_no_dialog(self):
        with mock.patch.object(app.install, "terminal", lambda argv: (5, argv)):
            self.assertEqual((5, ["/a.nup", "/b"]), app.main(["--install", "/a.nup", "/b"], lambda name: False))

    def test_a_kept_folder_that_is_away_is_asked_for_and_not_forgotten(self):
        game = self.game()
        app.keep(game)
        os.rename(game, game + " away")
        self.assertIsNone(self.find(["close"], []))
        os.rename(game + " away", game)
        self.assertEqual(game, self.find([], []))

    def test_a_kept_file_that_cannot_be_read_is_asked_again(self):
        path = Path(app.choice_file())
        path.parent.mkdir(parents=True)
        for data in (b"", b"\xff\xfe", b"relative/path\n", b"a\0b\n"):
            path.write_bytes(data)
            self.assertIsNone(self.find(["close"], []))

    def test_a_choice_that_cannot_be_kept_still_opens(self):
        game = self.game()
        with mock.patch.object(os, "replace", side_effect=OSError("No space left on device")):
            self.assertEqual(game, self.find(["pick"], [game]))
        self.assertIn("asked for again", self.told[0])

    def test_the_names_are_our_own(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "", "HOME": "/home/p"}):
            self.assertEqual("/home/p/.config/willow-woods/game.txt", app.choice_file())


if __name__ == "__main__":
    unittest.main()
