"""The update check of Willow Woods' menu on Linux (builder/linux/willow_update.py, willow_menu.py): it asks for Willow
Woods' releases and nothing else, as the Windows launcher does, compares the game's own version, never stops Play, and
downloads and writes nothing. No network: the answers are made here, or come from a server of this PC's own."""
import ast
import http.server
import importlib
import io
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl, /proc)"}
if os.name != "nt":
    sys.path.insert(0, str(ROOT / "builder" / "linux"))
    menu, play, update = (importlib.import_module(n) for n in ("willow_menu", "willow_play", "willow_update"))


def releases(*tags, **more):
    return json.dumps([dict({"tag_name": t, "draft": False, "prerelease": False}, **more) for t in tags]).encode()


@unittest.skipIf(os.name == "nt", "Linux's menu")
class WillowWoodsAlone(unittest.TestCase):
    def test_the_addresses_are_the_windows_launchers(self):
        source = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
        for name, want in (("Api_Url", update.RELEASES), ("TagPage", update.PAGE)):
            self.assertEqual(want, re.search(r'const string %s = "([^"]+)"' % name, source).group(1))
        self.assertIn('UserAgent] = "%s"' % update.AGENT, source)

    def test_no_other_project_is_named_and_the_old_updater_is_not_used(self):
        for path in sorted((ROOT / "builder" / "linux").glob("willow_*.py")):
            text = path.read_text(encoding="utf-8")
            for link in re.findall(r"https?://[^\s\"']+", text):
                self.assertRegex(link, r"^https://(api\.github\.com/repos|github\.com)/zoider10-cmd/WillowWoods/(releases|issues$)", path.name)
            names = set()
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Import):
                    names |= {a.name for a in node.names}
                elif isinstance(node, ast.ImportFrom):
                    names.add(node.module)
            self.assertFalse(names & {"linux_update", "hookshot_builder"}, path.name)


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Versions(unittest.TestCase):
    def test_versions_are_compared_by_number(self):
        order = ["v0.1.2", "v0.1.9", "v0.1.10", "v0.1.11", "v0.2", "v0.2.1", "v1.0.0", "v10.0"]
        self.assertEqual(order, sorted(reversed(order), key=update.number))
        self.assertEqual(update.number("v0.2"), update.number("0.2.0"))

    def test_what_is_no_version(self):
        for tag in (None, 5, "", "v", "latest", "mako-4.0", "v1", "v0.1.11/../../x", "v0.1.11 --x", "v0.1.11\n", "v0.1.١", "-v0.1",
                    "v0.1.11?x=1", "v0.1.11#x", "v0.1." + "9" * 5000):
            self.assertIsNone(update.number(tag), repr(tag)[:40])

    def test_the_newest_is_the_first_that_is_out(self):
        self.assertEqual("v0.1.11", update.newest(releases("v0.1.11", "v0.1.10")))
        self.assertEqual("v0.1.11", update.newest(releases("v0.1.11", prerelease=True)))
        self.assertIsNone(update.newest(b"[]"))
        self.assertIsNone(update.newest(releases("v0.1.11", draft=True)))
        for bad in (b"", b"<html>", b"{}", b'{"message": "API rate limit exceeded"}', b"[1]", b"[{}]", releases("mako-4.2"), b"\xff"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                update.newest(bad)


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-update-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "user").mkdir()
        self.version("version=v0.1.10\nsource=796324a7\n")
        # (as in the owner's folder: the Windows renderer's version, Mako's, above every one of ours)
        (self.dir / "user" / "hookshot_vk_version.txt").write_text("version=mako-4.0\n")
        (self.dir / "hookshot_options.ini").write_text("rando_on=1\n")
        self.told, self.informed, self.asked, self.opened = [], [], [], []
        for where, name, new in ((play, "tell", self.told.append), (menu, "inform", lambda *a: self.informed.append(a)),
                                 (update, "open_page", lambda tag: self.opened.append(tag) or True)):
            patch = mock.patch.object(where, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    def version(self, text):
        (self.dir / "hookshot_version.txt").write_text(text)

    def tree(self):
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*") if p.is_file()}

    def check(self, get):
        made = update.Check(str(self.dir), get)
        with redirect_stdout(io.StringIO()):
            made.start()
            made.wait(5)
        return made

    def run_menu(self, updates, *answers):
        left = list(answers)

        def ask(title, text, choices):
            self.asked.append((title, text, dict(choices)))
            return left.pop(0)
        before = self.tree()
        with redirect_stdout(io.StringIO()):
            play_it = menu.menu(str(self.dir), ask, updates=updates)
        self.assertEqual([], left)
        self.assertEqual(before, self.tree(), "nothing is written")
        return play_it

    def test_a_newer_version_is_shown_and_its_page_opened_only_when_asked(self):
        updates = self.check(lambda: releases("v0.1.11", "v0.1.10", html_url="https://example.com/x"))
        self.assertFalse(self.run_menu(updates, "update", "back", "update", None, "update", "open", None))
        self.assertIn("Update available: v0.1.11", self.asked[0][1])
        self.assertEqual("Update available: v0.1.11", self.asked[0][2]["update"])
        self.assertEqual("play", next(iter(self.asked[0][2])), "Play is still the one marked")
        self.assertIn("This game is v0.1.10", self.asked[1][1])
        self.assertIn("nothing is downloaded or installed", self.asked[1][1])
        # (the first Linux version says this about the second: a later release can have a Linux download)
        self.assertNotIn("Windows", self.asked[1][1])
        self.assertNotIn("no Linux", self.asked[1][1])
        self.assertIn("Linux download", self.asked[1][1])
        self.assertEqual(["v0.1.11"], self.opened)
        self.assertEqual([], self.told)

    def test_a_page_that_does_not_open_is_given_as_a_link(self):
        with mock.patch.object(update, "open_page", lambda tag: False):
            self.run_menu(self.check(lambda: releases("v0.1.11")), "update", "open", None)
        self.assertIn(update.PAGE + "v0.1.11", self.told[0])

    def test_the_same_or_an_older_release_is_no_update(self):
        for tag in ("v0.1.10", "v0.1.9", "v0.1.2"):
            updates = self.check(lambda: releases(tag))
            self.asked.clear()
            self.informed.clear()
            self.run_menu(updates, "update", None)
            self.assertEqual("Check for updates", self.asked[0][2]["update"])
            self.assertNotIn("Update available", self.asked[0][1])
            self.assertEqual("Up to date", self.informed[0][0])
            self.assertIn(tag, self.informed[0][1])
        self.assertEqual(([], []), (self.told, self.opened))

    def test_no_releases(self):
        self.run_menu(self.check(lambda: b"[]"), "update", None)
        self.assertEqual("No updates", self.informed[0][0])

    def test_a_game_that_does_not_say_its_version_is_never_called_old(self):
        for text in ("", "version=\n", "version=mako-4.0\n", "source=1\n", None):
            if text is None:
                (self.dir / "hookshot_version.txt").unlink()
            else:
                self.version(text)
            self.told.clear()
            self.run_menu(self.check(lambda: releases("v0.1.11")), "update", None)
            self.assertIn("could not be read", self.told[0])
        self.assertEqual([], self.informed)

    def test_offline_or_a_bad_answer_never_stops_play(self):
        def offline():
            raise OSError("Network is unreachable")
        for get in (offline, lambda: b"<html>", lambda: b'{"message": "rate limit"}', lambda: b"[" * 200000):
            self.told.clear()
            updates = self.check(get)
            self.assertTrue(self.run_menu(updates, "play"))
            self.assertEqual([], self.told, "said only when asked")
            self.run_menu(updates, "update", None)
            self.assertIn("Could not check", self.told[0])
        self.assertEqual([], self.informed)

    def test_asking_looks_again(self):
        answers = [b"", releases("v0.1.11")]
        self.run_menu(self.check(lambda: answers.pop(0)), "update", "open", None)
        self.assertEqual(["v0.1.11"], self.opened)
        self.assertEqual("Update available: v0.1.11", self.asked[-1][2]["update"])

    def test_a_slow_answer_does_not_hold_the_menu_and_is_asked_for_once(self):
        go, calls = threading.Event(), []
        self.addCleanup(go.set)

        def slow():
            calls.append(1)
            go.wait(20)
            return releases("v0.1.11")
        shown = []
        with mock.patch.object(update, "fetch", slow), mock.patch.object(update, "START_WAIT", 0.1), \
                mock.patch.object(menu, "menu", lambda game, updates, others: shown.append(updates) or True), \
                mock.patch.object(update.Check.__init__, "__defaults__", (slow,)):
            start = time.monotonic()
            self.assertTrue(menu.opened(str(self.dir)))
            self.assertLess(time.monotonic() - start, 3)
        updates = shown[0]
        self.assertTrue(updates.thread.daemon)
        self.assertIsNone(updates.newer())
        with mock.patch.object(update, "ASKED_WAIT", 0.1):
            self.run_menu(updates, "update", None)
        self.assertIn("Could not check", self.told[0])
        self.assertEqual(1, len(calls))
        go.set()
        updates.wait(5)
        self.assertEqual("v0.1.11", updates.newer())

    def test_without_a_check_there_is_no_choice_for_it(self):
        self.run_menu(None, None)
        self.assertNotIn("update", self.asked[0][2])


class Server(http.server.BaseHTTPRequestHandler):
    seen = []

    def do_GET(self):
        self.seen.append((self.path, dict(self.headers)))
        if self.path == "/moved":
            self.send_response(301)
            self.send_header("Location", "/good")
            self.end_headers()
        elif self.path == "/limit":
            self.send_response(403)
            self.end_headers()
        elif self.path == "/stalls":
            time.sleep(1.5)
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(releases("v0.1.11") if self.path == "/good" else b" " * 5000)

    def log_message(self, *args):
        pass


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Fetching(unittest.TestCase):
    def setUp(self):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        Server.seen.clear()
        proxies = mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1"})
        proxies.start()
        self.addCleanup(proxies.stop)

    def fetch(self, path):
        with mock.patch.object(update, "RELEASES", "http://127.0.0.1:%d%s" % (self.server.server_port, path)):
            return update.fetch()

    def test_a_good_answer_and_what_is_sent(self):
        self.assertEqual("v0.1.11", update.newest(self.fetch("/good")))
        sent = {k.lower(): v for k, v in Server.seen[0][1].items()}
        self.assertEqual(update.AGENT, sent.pop("user-agent"))
        self.assertEqual({"host", "accept", "accept-encoding", "connection"}, set(sent), "nothing about the player or the PC")

    def test_a_redirect_is_not_followed(self):
        with self.assertRaises(OSError):
            self.fetch("/moved")
        self.assertEqual(["/moved"], [path for path, _ in Server.seen])

    def test_a_refusal_a_long_answer_and_a_stall(self):
        with self.assertRaises(OSError):
            self.fetch("/limit")
        with mock.patch.object(update, "LIMIT", 4000), self.assertRaises(ValueError):
            self.fetch("/long")
        with mock.patch.object(update, "TIMEOUT", 0.2), self.assertRaises(OSError):
            self.fetch("/stalls")


@unittest.skipIf(os.name == "nt", "Linux's menu")
class ThePage(unittest.TestCase):
    def test_only_a_versions_own_page_is_opened(self):
        ran = []

        class Opener:
            def __init__(self, command, code=0, **how):
                ran.append((command, how))
                self.code = code

            def poll(self):
                return self.code
        with mock.patch.dict(os.environ, {"LD_LIBRARY_PATH": "/x", "PYTHONHOME": "/x"}):
            self.assertTrue(update.open_page("v0.1.11", Opener))
        command, how = ran[0]
        self.assertEqual(["xdg-open", "https://github.com/zoider10-cmd/WillowWoods/releases/tag/v0.1.11"], command)
        self.assertTrue(how["start_new_session"])
        self.assertFalse({"LD_LIBRARY_PATH", "PYTHONHOME"} & set(how["env"]))
        self.assertFalse(update.open_page("v0.1.11", lambda c, **how: Opener(c, 3, **how)))
        self.assertFalse(update.open_page("v0.1.11", mock.Mock(side_effect=FileNotFoundError("xdg-open"))))
        ran.clear()
        for tag in (None, "", "../../../other/releases", "v0.1.11/../x", "--help"):
            self.assertFalse(update.open_page(tag, Opener))
        self.assertEqual([], ran)


if __name__ == "__main__":
    unittest.main()
