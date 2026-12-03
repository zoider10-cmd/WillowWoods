"""One seed tool at a time writes a game folder's seed.

Seen in Windows, 2026-11-30 (known problem 11): the launcher closed by force while it made a seed leaves the seed tool running,
and Play in a new launcher started another beside it, up to three at once on the same mods/rando-seed; the launcher then found
a seed that was still being written. The tool now holds a lock for its game folder, and a second one waits until the first has
ended (or was ended: the system lets the lock go with it), then finds the seed made. Its further goes are runs of their own,
started by the one that holds the lock: they take none.

The real one_at_a_time of tools/rando/rando_seed.py, in processes of their own. Not checked: a whole seed made twice at once.

python -I -B tests/test_rando_seed_lock.py
"""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "rando" / "rando_seed.py"
HOLD = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("rando_seed_lock", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.one_at_a_time(sys.argv[2], say=lambda text: print("SAID " + text, flush=True))
print("GOT", flush=True)
sys.stdin.read()
"""


def holder(game):
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", HOLD, str(SOURCE), str(game)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def lines_within(p, seconds, until="GOT"):
    """what p said in that time, up to the line `until` (read on a thread: a pipe has no time limit of its own)"""
    import threading
    said = []

    def read():
        for line in p.stdout:
            said.append(line.strip())
            if line.strip() == until:
                return
    t = threading.Thread(target=read, daemon=True)
    t.start()
    t.join(seconds)
    return list(said), t


class OneAtATime(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="hookshot-seedlock-")
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "game é"
        self.game.mkdir()
        self.started = []

    def start(self, game):
        p = holder(game)
        self.started.append(p)
        self.addCleanup(lambda: (p.kill(), p.wait(), p.stdout.close(), p.stdin.close()))
        return p

    def test_a_second_tool_waits_until_the_first_has_ended_also_by_force(self):
        first = self.start(self.game)
        said, _ = lines_within(first, 30)
        self.assertEqual(["GOT"], said)
        second = self.start(self.game)
        said, reading = lines_within(second, 3)
        self.assertEqual(1, len(said), said)
        self.assertTrue(said[0].startswith("SAID ") and "wait" in said[0], said)
        self.assertNotIn(str(self.game), said[0], "the player's folder isn't named in what is kept as last_run.txt")
        first.kill()   # (closed by force: nothing lets the lock go but the system)
        first.wait()
        reading.join(20)
        self.assertFalse(reading.is_alive(), "the second never went on")

    def test_another_game_folder_is_not_waited_for(self):
        other = self.game.parent / "other"
        other.mkdir()
        first = self.start(self.game)
        self.assertEqual(["GOT"], lines_within(first, 30)[0])
        second = self.start(other)
        self.assertEqual(["GOT"], lines_within(second, 30)[0])

    def test_the_same_folder_by_another_spelling_is_the_same_lock(self):
        first = self.start(self.game)
        self.assertEqual(["GOT"], lines_within(first, 30)[0])
        second = self.start(str(self.game.parent / "other" / ".." / self.game.name) + "\\" if sys.platform == "win32" else str(self.game) + "/")
        said, _ = lines_within(second, 3)
        self.assertEqual(1, len(said), said)
        self.assertTrue(said[0].startswith("SAID "), "it took a lock of its own: %r" % said)   # (["GOT"] is one line too)

    @unittest.skipIf(sys.platform == "win32", "a link to a folder needs a right most Windows accounts lack")
    def test_the_same_folder_through_a_link_is_the_same_lock(self):
        # (seen 2026-12-01: on Bazzite /home is a link to /var/home, and a menu started by each spelling took a lock of its own)
        link = self.game.parent / "link"
        link.symlink_to(self.game, target_is_directory=True)
        first = self.start(self.game)
        self.assertEqual(["GOT"], lines_within(first, 30)[0])
        second = self.start(link)
        said, _ = lines_within(second, 3)
        self.assertEqual(1, len(said), said)
        self.assertTrue(said[0].startswith("SAID "), "it took a lock of its own: %r" % said)

    def test_one_process_takes_it_once_and_a_folder_that_takes_no_lock_stops_nothing(self):
        spec = importlib.util.spec_from_file_location("rando_seed_lock_here", SOURCE)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        said = []
        began = time.time()
        m.one_at_a_time(str(self.game), say=said.append)
        m.one_at_a_time(str(self.game), say=said.append)   # (main() run twice in one process, as checks do)
        self.assertEqual(([], True), (said, time.time() - began < 5))
        real = m.os.open

        def refused(path, *a, **k):
            raise PermissionError(13, "no")
        m.os.open = refused
        try:
            m.one_at_a_time(str(self.game.parent / "elsewhere"), say=said.append)
        finally:
            m.os.open = real
        self.assertEqual([], said)

    def test_only_the_run_the_launcher_starts_takes_it(self):
        src = SOURCE.read_text(encoding="utf-8")
        main = src[src.index("\ndef main():\n"):]
        main = main[:main.index("\n    romfs = os.path.abspath(a.romfs)\n")]
        self.assertIn("    if not GO_RUN:\n        one_at_a_time(", main)
        self.assertLess(main.index("stop_if_cut_short("), main.index("one_at_a_time("), "a folder cut short is said at once, never waited in")
        after = main[main.index("one_at_a_time("):]
        self.assertIn("stop_if_cut_short(", after, "an update may have begun during the wait: looked for again before anything is read or written")
        end = src[src.index('\nif __name__ == "__main__":\n'):]
        self.assertLess(end.index("GO_RUN = True"), end.index("main()"))
        self.assertNotIn("GO_RUN = True", end[end.index("    else:\n"):])


def files_in(folder):
    return sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*"))


class WaitOnly(unittest.TestCase):
    """rando_seed.py --wait (todo T19): the launchers run it before they copy the live seed (SaveSlots.PlaySeed, willow_play
    prepare), so that a tool left running by a launcher closed by force has ended first. It takes the lock, then ends, having
    read and written nothing"""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="hookshot-seedwait-")
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "game é"
        (self.game / "romfs").mkdir(parents=True)
        (self.game / "hookshot_options.ini").write_text("rando_on=1\nrando_seed=5\n", encoding="utf-8")

    def wait_tool(self):
        p = subprocess.Popen([sys.executable, "-I", "-B", str(SOURCE), str(self.game / "romfs"), "--wait"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(lambda: (p.kill(), p.wait(), p.stdout.close()))
        return p

    def test_alone_it_ends_at_once_having_written_nothing(self):
        before = files_in(self.game)
        p = self.wait_tool()
        try:
            out, _ = p.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("--wait alone did not end")
        self.assertEqual(0, p.returncode, out)
        self.assertEqual("", out.strip())
        self.assertEqual(before, files_in(self.game), "--wait wrote in the game folder")

    def test_it_waits_for_a_tool_still_running_then_ends(self):
        first = holder(self.game)
        self.addCleanup(lambda: (first.kill(), first.wait(), first.stdout.close(), first.stdin.close()))
        self.assertEqual(["GOT"], lines_within(first, 30)[0])
        before = files_in(self.game)
        p = self.wait_tool()
        said, reading = lines_within(p, 5, until=None)
        self.assertIsNone(p.poll(), "--wait ended while another tool held the seed: %r" % said)
        self.assertEqual(1, len(said), said)
        self.assertIn("wait", said[0])
        first.kill()   # (as a launcher closed by force leaves it, then the system ends it)
        first.wait()
        try:
            p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("--wait went on waiting after the first tool had ended")
        self.assertEqual(0, p.returncode)
        self.assertEqual(before, files_in(self.game), "--wait wrote in the game folder")

    def test_the_windows_launcher_waits_before_it_touches_the_seed(self):
        src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
        play = src[src.index("    void OnPlay(bool masterQuest) {"):]
        play = play[:play.index("\n    }\n")]
        self.assertIn('"--wait"', play, "Play does not run the seed tool's --wait")
        self.assertLess(play.index('"--wait"'), play.index("SaveSlots.PlaySeed("), "the seed is copied before an earlier tool has ended")
        run = src[src.index("    string RunAtPlay("):]
        run = run[:run.index("\n    }\n")]
        self.assertIn("\" + args", run, "RunAtPlay does not pass the tool's words")
        self.assertIn("busyLine = null", run[run.index("finally"):], "the waiting line stays after the wait")


if __name__ == "__main__":
    unittest.main()
