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
        # (no program is found, so no dialog can open, and no release is looked up, whatever a test or the code does wrong)
        for patch in (mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.dir / "config"),
                                                   "XDG_DATA_HOME": str(self.dir / "data"), "PATH": str(self.dir / "none")}),
                      mock.patch.object(app.menu.update.Check, "start", lambda check: None),
                      mock.patch.object(app.subprocess, "Popen", mock.Mock(side_effect=AssertionError("a program was started"))),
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
        self.assertEqual([["/x"]] * 3, [argv for argv, _ in self.played])
        with mock.patch.object(app.menu, "opened", lambda game, others: (game, callable(others))):
            self.assertEqual(("/real/x", True), self.played[0][1]("/real/x"))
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

    def test_a_game_whose_update_did_not_finish_is_said_and_another_can_be_opened(self):
        first, second = self.game("first"), self.game("second")
        app.keep(first)
        mark = Path(first, ".willow-update")
        mark.write_text("{}")
        for args in ([], [first], ["--launch", first]):
            for answers, picks, opens in ((["close"], [], None), ([None], [], None), (["pick", "close"], [first], None),
                                          (["pick"], [second], second)):
                with self.subTest(args=args, answers=answers, picks=picks):
                    app.keep(first)
                    self.told.clear()
                    self.played.clear()
                    left, choices, offered = list(answers), list(picks), []

                    def ask(title, text, options, left=left, offered=offered):
                        offered.append((text, [tag for tag, _ in options]))
                        return left.pop(0)
                    with mock.patch.object(app.play, "choose", ask), mock.patch.object(app, "pick_folder", lambda: choices.pop(0)):
                        code = app.main(args, lambda name: True)
                    self.assertEqual(([], []), (left, choices))
                    self.assertIn("didn't finish", self.told[0])
                    self.assertIn(first, self.told[0])
                    self.assertEqual(1 + (first in picks), len(self.told), "a marked one that is picked is refused too")
                    self.assertEqual({"close", "pick", "install"}, set(offered[0][1]))
                    self.assertNotIn("open now", offered[0][0])
                    self.assertEqual([[opens]] if opens else [], [argv for argv, _ in self.played])
                    self.assertEqual((7, second) if opens else (1, first), (code, app.chosen()), "nothing else is remembered")
                    self.assertTrue(mark.is_file())

    def test_another_game_whose_update_did_not_finish_is_not_remembered(self):
        first, second = self.game("first"), self.game("second")
        Path(second, ".willow-update").write_text("{}")
        self.assertIsNone(self.find(["pick", "close"], [second]))
        self.assertIsNone(app.chosen())
        app.keep(first)
        answers = ["pick", "close"]
        self.assertIsNone(app.another(first, lambda *a: answers.pop(0), lambda: second))
        self.assertEqual(first, app.chosen())
        self.assertEqual(2, len([t for t in self.told if "didn't finish" in t and second in t]))

    def test_the_way_to_finish_that_is_said_is_there(self):
        # (no version's menu finishes an update yet; a later version that can may have started it)
        game = self.game()
        for name, words in ((".willow-update", "the version of Willow Woods that started it"), (".willow-install", "Choose another game or install")):
            with self.subTest(mark=name):
                mark = Path(game, name)
                mark.write_text("{}")
                said = app.play.cut_short(game)
                mark.unlink()
                self.assertIn(words, said)
                self.assertNotIn('"Install Willow Woods"', said, "the choice has another name once a game is remembered")
        starter = (ROOT / "builder/linux/hookshot-folder").read_text(encoding="utf-8")
        self.assertIn("the version of Willow Woods that started it", starter)
        self.assertIn("choose to install", starter)
        self.assertNotIn("Open Willow Woods to finish it", starter)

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

    def test_another_game_is_chosen_from_the_menu_opened_and_kept(self):
        first, second = self.game("first"), self.game("second")
        app.keep(first)
        opened, go = [], [second, first, None]

        def play_main(argv, before):   # (the real one opens the menu, and starts nothing when it says not to)
            opened.append(argv[0])
            return 0 if before(argv[0]) is False else 5

        def menu_opened(game, others):
            following = go.pop(0)
            if following is None:
                return True
            with mock.patch.object(app, "another", lambda current: following):
                self.assertTrue(others())
            return False
        with mock.patch.object(app.play, "main", play_main), mock.patch.object(app.menu, "opened", menu_opened):
            self.assertEqual(5, app.main([], lambda name: True))
        self.assertEqual([first, second, first], opened)

    def test_cancelling_another_game_keeps_this_one(self):
        first = self.game("first")
        app.keep(first)
        with mock.patch.object(app, "another", lambda current: None), \
                mock.patch.object(app.menu, "opened", lambda game, others: others()), \
                mock.patch.object(app.play, "main", lambda argv, before: (argv[0], before(argv[0]))):
            self.assertEqual((first, False), app.main([], lambda name: True))
        self.assertEqual(first, app.chosen())

    def test_another_offers_both_and_changes_only_what_is_remembered(self):
        first, second = self.game("first"), self.game("second")
        app.keep(first)
        asked = []

        def another(answers, picks=(), installs=()):
            answers, picks, installs = list(answers), list(picks), list(installs)

            def ask(title, text, choices):
                asked.append((text, [tag for tag, _ in choices]))
                return answers.pop(0)
            found = app.another(first, ask, lambda: picks.pop(0), lambda: installs.pop(0))
            self.assertEqual(([], [], []), (answers, picks, installs))
            return found
        before = sorted((str(p), p.read_bytes()) for p in self.dir.rglob("*") if p.is_file())
        for answers, picks, installs in ((["close"], [], []), ([None], [], []), (["pick", None], [None], []),
                                         (["install", "close"], [], [None]), (["pick", "close"], [str(self.dir)], []),
                                         (["pick"], [first], []), (["pick"], [first + "/../first"], [])):
            with self.subTest(answers=answers, picks=picks):
                self.assertIsNone(another(answers, picks, installs))
                self.assertEqual(before, sorted((str(p), p.read_bytes()) for p in self.dir.rglob("*") if p.is_file()))
        self.assertIn(first, asked[0][0])
        self.assertEqual(["close", "pick", "install"], asked[0][1], "to keep this one is the first choice")
        self.assertEqual(second, another(["pick"], [second]))
        self.assertEqual(second, app.chosen())
        self.assertEqual(first, app.another(second, lambda *a: "install", None, lambda: first))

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
