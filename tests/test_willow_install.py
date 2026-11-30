"""Willow Woods' first install on Linux (builder/linux/willow_install.py, willow_shortcut.py): it builds only into a new or
empty folder, or one whose install did not finish; a failure or Cancel leaves everything else as it was, and the next try
works; Cancel stops every process; a shortcut follows the AppImage or says what is wrong. The builder is a stand-in and the
game file a few letters: no game is read or built, and no window opened.

    python -I -B tests/test_willow_install.py
"""
import contextlib
import importlib
import io
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's install (fcntl, /proc)"}
if os.name != "nt":
    sys.path.insert(0, str(ROOT / "builder" / "linux"))
    w, shortcut = (importlib.import_module(n) for n in ("willow_install", "willow_shortcut"))

# The stand-in for AppRun --cli. What it does is in the file "how" beside it
BUILDER = r'''
import os, signal, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__))
how = open(os.path.join(here, "how")).read().split()
a = sys.argv[1:]
value = lambda name: a[a.index(name) + 1]
with open(os.path.join(here, "ran"), "a") as f:
    f.write(repr(a) + "\n")
say = lambda text: print(text, flush=True)
def hang():
    code = "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('up', flush=True)\ntime.sleep(60)"
    child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
    child.stdout.readline()
    with open(os.path.join(here, "pids"), "w") as f:
        f.write("%d %d" % (os.getpid(), child.pid))
    if "ignore" in how:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    say("@@stage read Waiting")
    time.sleep(60)
open(os.path.join(value("--work"), "made-by-a-step"), "w").close()
if "--check" in a:
    if "hang-check" in how: hang()
    if "bad" in how: say("@@check bad This is build 1. Hookshot supports build 2.")
    elif "check-error" in how: say("@@error Not a NUP package. Choose it in Hookshot Builder."); sys.exit(1)
    else: say("@@check ok This is the version Hookshot supports.")
    sys.exit(0)
out = value("--out")
def make(name, data="x", mode=0o644):
    path = os.path.join(out, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(data)
    os.chmod(path, mode)
say("a line of the log é")
say("@@stage read Reading your game files")
say("@@progress 0.5")
say("@@progress nonsense")
make("romfs/a")
if "hang" in how: hang()
if "full" in how: say("@@error No space left on device"); sys.exit(1)
if "killed" in how: os.kill(os.getpid(), signal.SIGKILL)
say("@@stage compile Compiling Hookshot")
say("@@progress 1.0")
make("image.bin"); make("bin/hookshot", mode=0o755); make("hookshot_version.txt", "version=v1\n")
for name in ("rando_seed.py", "rando_cosmetics.py", "evfl/__init__.py"):
    if "no-randomizer" not in how: make("rando/" + name)
if "not-done" not in how: say("@@done " + out)
if "fails-late" in how: sys.exit(1)
if "leaves-one" in how:
    with open(os.path.join(here, "pids"), "w") as f:
        f.write("%d" % subprocess.Popen(["sleep", "60"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid)
'''


def running(pid):
    try:
        return Path("/proc/%d/stat" % pid).read_text().rpartition(")")[2].split()[0] != "Z"
    except OSError:
        return False


@unittest.skipIf(os.name == "nt", "Linux's install")
class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="willow-install-")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.source = self.dir / "my game é 100%.nup"
        self.source.write_bytes(b"NUP\x01 and nothing else")
        self.folder = self.dir / "Games é" / "Willow $Woods 100%"
        self.app = self.dir / "app"
        self.app.mkdir()
        (self.app / "builder.py").write_text(BUILDER, encoding="utf-8")
        self.events = []
        env = {"HOME": str(self.dir / "home"), "XDG_STATE_HOME": str(self.dir / "state"),
               "XDG_DATA_HOME": str(self.dir / "data"), "XDG_CONFIG_HOME": ""}
        # (/tmp is often kept in memory, which the real rule refuses: tested by itself)
        for patch in (mock.patch.dict(os.environ, env), mock.patch.object(w, "NEED", 1 << 20),
                      mock.patch.object(w, "drive_type", lambda *a: "btrfs")):
            patch.start()
            self.addCleanup(patch.stop)

    def build(self, how="", folder=None, say=None):
        (self.app / "how").write_text(how)
        (self.app / "pids").unlink(missing_ok=True)
        return w.Build(str(self.source), str(folder or self.folder), "fr", say or self.events.append, w.log_file(),
                       [sys.executable, str(self.app / "builder.py")], [])

    def ran(self):
        path = self.app / "ran"
        return path.read_text().splitlines() if path.exists() else []

    def tree(self, top=None):
        top = top or self.dir
        return {str(p.relative_to(top)): (p.read_bytes(), p.stat().st_mtime_ns) for p in top.rglob("*") if p.is_file()}

    def pids(self):
        end = time.monotonic() + 20
        while not (self.app / "pids").exists() or not (self.app / "pids").read_text():
            self.assertLess(time.monotonic(), end, "the stand-in never started")
            time.sleep(0.02)
        return [int(n) for n in (self.app / "pids").read_text().split()]


class Installs(Case):
    def test_a_whole_install(self):
        result = self.build().run()
        self.assertEqual((True, False), (result["ok"], result["cancelled"]), result)
        self.assertEqual("made", "made" if (self.folder / "bin/hookshot").exists() else "")
        self.assertFalse(w.unfinished(str(self.folder)))
        check, build = self.ran()
        self.assertEqual(repr(["--check", "--nup", str(self.source), "--work", str(self.folder / w.WORK)]), check)
        self.assertEqual(repr(["--nup", str(self.source), "--out", str(self.folder), "--work", str(self.folder / w.WORK),
                               "--language", "fr", "--no-prepare-shaders"]), build)
        shares = [e["share"] for e in self.events]
        self.assertEqual(sorted(shares), shares)
        self.assertEqual([0.0, 0.0, 0.075, 0.26, 0.87], [round(s, 3) for s in shares])
        self.assertIn("Compiling Willow Woods", [e.get("text") for e in self.events])
        self.assertIn("a line of the log é", Path(w.log_file()).read_text(encoding="utf-8"))
        self.assertEqual(b"NUP\x01 and nothing else", self.source.read_bytes())

    def test_an_nx_file(self):
        self.source = self.dir / "game.NX"
        self.source.write_bytes(b"NXAR....")
        self.assertTrue(self.build().run()["ok"])
        self.assertTrue(all("'--nx'" in line for line in self.ran()))

    def test_a_game_file_of_another_version_leaves_nothing(self):
        for how, said in (("bad", "Willow Woods supports build 2"), ("check-error", "Choose it in Willow Woods.")):
            for made in (False, True):
                if made:
                    self.folder.mkdir(parents=True)
                result = self.build(how).run()
                self.assertFalse(result["ok"])
                self.assertIn(said, result["text"])
                self.assertNotIn("Hookshot", result["text"])
                self.assertEqual(made, self.folder.exists())
                if made:
                    self.assertEqual([], os.listdir(self.folder), "an empty folder of the player's stays")
                    self.folder.rmdir()
        self.assertTrue(all("--check" in line for line in self.ran()), "no build was started")

    def test_every_failure_is_unfinished_and_the_next_try_works(self):
        for how, said in (("full", "No space left"), ("killed", "without saying why"), ("not-done", "without saying why"),
                          ("fails-late", "without saying why"), ("no-randomizer", "rando/rando_seed.py is missing")):
            with self.subTest(how=how):
                folder = self.dir / ("game " + how)
                result = self.build(how, folder).run()
                self.assertEqual((False, False), (result["ok"], result["cancelled"]))
                self.assertIn(said, result["text"])
                self.assertIn(w.log_file(), result["text"])
                self.assertIn("to continue", result["text"])
                self.assertEqual("unfinished", w.folder_state(str(folder)))
                (folder / "mine.txt").write_text("the player's")
                self.assertTrue(self.build("", folder).run()["ok"])
                self.assertEqual("the player's", (folder / "mine.txt").read_text())
                self.assertFalse(w.unfinished(str(folder)))

    def test_a_damaged_file_is_said_in_words(self):
        # (what the packaged installer said of made-up files, 2026-11-28)
        for error, detail in (("nup.py stopped (exit status 1): /a é.nup: no TOC at 0x80", "/a é.nup: no TOC at 0x80"),
                              ("nx.py stopped (exit status 1): ValueError: invalid NXMF", "ValueError: invalid NXMF")):
            said = w.words(error)
            self.assertTrue(said.startswith("Your game file couldn't be read."), said)
            self.assertTrue(said.endswith("\n\nDetails: " + detail), said)
        memory = "nup.py stopped (signal 9): the system stopped it, most likely because the PC ran out of memory"
        self.assertEqual(memory, w.words(memory), "that is not the file's fault")
        self.assertEqual("build.py stopped (exit status 1): x", w.words("build.py stopped (exit status 1): x"))

    def test_a_bad_file_on_a_second_try_takes_nothing_away(self):
        self.build("full").run()
        before = self.tree(self.folder)
        self.assertFalse(self.build("bad").run()["ok"])
        self.assertEqual(before.keys(), self.tree(self.folder).keys())
        self.assertEqual("unfinished", w.folder_state(str(self.folder)))

    def test_a_folder_with_anything_in_it_is_never_touched(self):
        for name, data in (("user/save_rando/a/progress.sav", "a save"), ("image.bin", "a game"), (".hidden", "x"),
                           (w.MARK, "not ours"), (w.WORK + "/x", "x")):
            folder = self.dir / ("there " + name.replace("/", "_"))
            (folder / name).parent.mkdir(parents=True)
            (folder / name).write_text(data)
            before = self.tree(folder)
            with self.subTest(name=name):
                result = self.build("", folder).run()
                self.assertIn("has other files in it", result["text"])
                self.assertEqual(before, self.tree(folder))
        link = self.dir / "linked"
        link.mkdir()
        (self.dir / "mark").write_text(w.MARK_TEXT)
        os.symlink(self.dir / "mark", link / w.MARK)
        self.assertFalse(self.build("", link).run()["ok"], "a link is not our mark")
        self.assertEqual([], self.ran())

    def test_a_work_folder_that_is_a_link_is_refused(self):
        self.build("full").run()
        ran, other = self.ran(), self.dir / "other"
        other.mkdir()
        (other / "keep").write_text("x")
        shutil.rmtree(self.folder / w.WORK)
        os.symlink(other, self.folder / w.WORK)
        self.assertIn("is not a folder", self.build().run()["text"])
        self.assertEqual((ran, ["keep"]), (self.ran(), os.listdir(other)))

    def test_one_install_at_a_time(self):
        with w.held():
            result = self.build().run()
        self.assertIn("already running", result["text"])
        self.assertFalse(self.folder.exists())
        self.assertTrue(self.build().run()["ok"], "the lock goes with the install that held it")

    def test_it_only_builds_from_the_appimage(self):
        build = self.build()
        build.command = None
        self.assertIn("only be installed from the Willow Woods AppImage", build.run()["text"])
        self.assertFalse(self.folder.exists())

    def test_the_end_says_that_the_menu_makes_the_first_seed(self):
        window = (ROOT / "builder/linux/willow_setup.py").read_text(encoding="utf-8")
        for text in (" ".join(w.AFTER.split()), " ".join(window.split())):
            self.assertIn("Choose Play", text)
            self.assertIn("first randomizer seed", text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(0, w.terminal([str(self.source), str(self.folder), "fr"], lambda *a: self.build(),
                                           lambda *a: ([], [])))
        self.assertIn(w.AFTER, out.getvalue())

    def test_the_last_log_is_kept(self):
        self.build("full").run()
        first = Path(w.log_file()).read_text(encoding="utf-8")
        self.build().run()
        self.assertEqual(first, Path(w.log_file()).with_name("install.1.log").read_text(encoding="utf-8"))

    def test_nothing_a_finished_build_left_running_goes_on(self):
        self.assertTrue(self.build("leaves-one").run()["ok"])
        self.assertFalse(running(self.pids()[0]))


class Cancels(Case):
    def cancelled(self, how):
        build, results = self.build(how), []
        thread = threading.Thread(target=lambda: results.append(build.run()))
        thread.start()
        pids = self.pids()
        self.assertTrue(all(map(running, pids)))
        with mock.patch.object(w.Build.stop_group, "__defaults__", (0.5,)):
            build.cancel()
            thread.join(20)
        self.assertFalse(thread.is_alive())
        self.assertEqual([], [p for p in pids if running(p)], "every process is stopped")
        self.assertEqual((False, True), (results[0]["ok"], results[0]["cancelled"]))
        return results[0]["text"]

    def test_a_build_and_what_it_started_even_when_they_do_not_want_to(self):
        for how in ("hang", "hang ignore"):
            with self.subTest(how=how):
                self.assertIn("to continue, or delete it", self.cancelled(how))
                self.assertEqual("unfinished", w.folder_state(str(self.folder)))
        self.assertTrue(self.build().run()["ok"])

    def test_while_the_version_is_checked_nothing_stays(self):
        self.assertIn("Nothing was installed", self.cancelled("hang-check ignore"))
        self.assertFalse(self.folder.exists())

    def test_before_it_starts(self):
        build = self.build()
        build.cancel()
        result = build.run()
        self.assertEqual((False, True), (result["ok"], result["cancelled"]))
        self.assertEqual([], self.ran())
        self.assertFalse(self.folder.exists())

    def test_one_that_cannot_be_stopped_is_said_and_its_files_are_left(self):
        with mock.patch.object(w.Build, "stop_group", lambda self, wait=0: False):
            result = self.build("bad").run()
        self.assertIn("Restart the PC", result["text"])
        self.assertTrue((self.folder / w.WORK / "made-by-a-step").exists())

    def test_a_terminal_that_closes_stops_it(self):
        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            with self.subTest(number=number):
                (self.app / "how").write_text("hang")
                (self.app / "pids").unlink(missing_ok=True)
                code = ("import sys; sys.path.insert(0, %r)\nimport willow_install as w\nw.NEED = 1\n"
                        "w.Build.stop_group.__defaults__ = (0.5,)\n"
                        "w.drive_type = lambda *a: 'btrfs'\n"
                        "build = lambda *a: w.Build(*a, [sys.executable, %r], [])\n"
                        "sys.exit(w.terminal([%r, %r, 'en-US'], build, lambda *a: ([], ['a warning'])))"
                        % (str(ROOT / "builder/linux"), str(self.app / "builder.py"), str(self.source), str(self.folder)))
                process = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=subprocess.PIPE, text=True)
                pids = self.pids()
                process.send_signal(number)
                said = process.communicate(timeout=40)[0]
                self.assertEqual(1, process.returncode, said)
                self.assertIn("Warning: a warning", said)
                self.assertIn("The install was cancelled", said)
                self.assertEqual([], [p for p in pids if running(p)])


class ChecksFirst(Case):
    def test_the_game_file(self):
        self.assertIsNone(w.source_problem(str(self.source)))
        for name, data, said in (("a.zip", b"NUP\x01", "a .nup or .nx file"), ("a.nup", b"NXAR", "doesn't start as"),
                                 ("b.nx", b"NUP\x01", "doesn't start as"), ("c.nup", b"", "doesn't start as")):
            (self.dir / name).write_bytes(data)
            self.assertIn(said, w.source_problem(str(self.dir / name)))
        (self.dir / "folder.nup").mkdir()
        os.mkfifo(self.dir / "pipe.nup")
        for name, said in (("folder.nup", "is not a file"), ("pipe.nup", "is not a file"), ("gone.nup", "can't be read")):
            self.assertIn(said, w.source_problem(str(self.dir / name)))
        for path in ("relative.nup", "/a\nb.nup", "/a\0b.nup", ""):
            self.assertIn("a .nup or .nx file", w.source_problem(path))

    def test_never_inside_another_game(self):
        # (one in another's folder goes with it, saves and all, when that one is deleted)
        for name, what in (("finished", ("hookshot_version.txt",)), ("older", ("image.bin", "romfs/x")), ("unfinished", (w.MARK,))):
            games = self.dir / name
            first = games / "Willow Woods"
            with self.subTest(what=name):
                for n in what:
                    (first / n).parent.mkdir(parents=True, exist_ok=True)
                    (first / n).write_text(w.MARK_TEXT if n == w.MARK else "x")
                (first / "user" / "deep").mkdir(parents=True)
                beside = str(games / "Willow Woods 2")
                for chosen in (first / "user" / "deep", first / "new", first / "user"):
                    # (in an unfinished one: that one, to go on with)
                    self.assertEqual(str(first) if name == "unfinished" else beside, w.target(str(chosen)), chosen)
                    self.assertIn("inside another game", w.folder_problem(str(chosen)) or "", chosen)
                if name == "unfinished":   # (its own folder, or the one it was offered in: to go on with)
                    (games / "other.txt").write_text("x")
                    self.assertEqual(str(first), w.target(str(games)))
                    self.assertEqual(str(first), w.target(str(first)))
                    self.assertIsNone(w.folder_problem(str(first)))
                else:
                    self.assertEqual(beside, w.target(str(first)))
                    self.assertEqual(beside, w.target(str(games)), "its usual name is taken")
                (games / "Willow Woods 2").mkdir()
                (games / "Willow Woods 2" / "x").write_text("x")
                if name != "unfinished":
                    self.assertEqual(str(games / "Willow Woods 3"), w.target(str(first / "user")))
        outer, inner = self.dir / "two" / "Outer", self.dir / "two" / "Outer" / "Inner"
        inner.mkdir(parents=True)
        for game in (outer, inner):   # (one made inside another by an older version)
            (game / "hookshot_version.txt").write_text("x")
        self.assertEqual(str(self.dir / "two" / "Willow Woods"), w.target(str(inner / "new")))
        (self.dir / "image.bin").write_text("a picture of the player's, no game")
        self.assertEqual(str(self.dir / "new"), w.target(str(self.dir / "new")))

    def test_without_its_window_the_command_it_gives_works(self):
        import shlex
        with mock.patch.dict(os.environ, {"APPIMAGE": "/home/a/My Games/Willow's Woods.AppImage"}), \
                self.assertRaises(w.InstallError) as failed:
            w.window(popen=mock.Mock(side_effect=OSError("no Python")))
        said = str(failed.exception)
        command = next(line for line in said.splitlines() if "--install" in line)
        self.assertEqual(["/home/a/My Games/Willow's Woods.AppImage", "--install", "game file", "new folder"], shlex.split(command))
        for part in ("libadwaita 1.5 or newer", "python3-gi", "gir1.2-gtk-4.0", "gir1.2-adw-1"):
            self.assertIn(part, said)

    def test_a_full_drive_is_not_called_a_damaged_file(self):
        for why in ("[Errno 28] No space left on device", "[Errno 122] Disk quota exceeded"):
            said = w.words("nup.py stopped (exit code 1): OSError: %s" % why)
            self.assertIn("full", said)
            self.assertNotIn("damaged", said)
            self.assertNotIn("copying it again", said)
        self.assertIn("damaged", w.words("nup.py stopped (exit code 1): ValueError: bad header"))

    def test_where_it_goes(self):
        home = self.dir / "home"
        home.mkdir()
        (home / "x").write_text("x")
        self.assertEqual(str(home / "Willow Woods"), w.target(str(home)))
        empty = self.dir / "empty"
        empty.mkdir()
        self.assertEqual(str(empty), w.target(str(empty)))
        (empty / w.MARK).write_text(w.MARK_TEXT)
        self.assertEqual(str(empty), w.target(str(empty)), "one to continue")
        self.assertIsNone(w.folder_problem(str(empty)))
        for path in ("relative", "/a\nb", "/a\x7fb", "/bad\udcff"):
            self.assertIn("name can't be used", w.folder_problem(path))
        self.assertIn("other files", w.folder_problem(str(home)))
        self.assertIn("other files", w.folder_problem(str(home / "x")))

    def test_a_folder_that_cannot_be_written_to(self):
        locked = self.dir / "locked"
        locked.mkdir()
        locked.chmod(0o500)
        self.addCleanup(locked.chmod, 0o700)
        if not os.access(locked, os.W_OK):   # (root can write to it)
            self.assertIn("can't be written to", w.folder_problem(str(locked / "new")))
        with mock.patch.object(w.subprocess, "run", side_effect=PermissionError("noexec")):
            self.assertIn("Programs can't be started", w.folder_problem(str(self.folder)))
        self.assertEqual([], [p.name for p in self.dir.rglob(".willow-check-*")])

    def test_the_drive(self):
        table = self.dir / "mountinfo"
        table.write_text("1 0 0:1 / / rw - btrfs /dev/a rw\n2 1 0:2 / /run/media/me/My\\040Drive rw shared:1 - ntfs3 /dev/b rw\n"
                         "3 1 0:3 / /run/media/me/My rw - ext4 /dev/c rw\n")
        real = importlib.util.spec_from_file_location("fresh_install", w.__file__)
        fresh = importlib.util.module_from_spec(real)
        real.loader.exec_module(fresh)
        for path, kind in (("/home/me", "btrfs"), ("/run/media/me/My Drive/Games", "ntfs3"), ("/run/media/me/My Drive", "ntfs3"),
                           ("/run/media/me/My/x", "ext4"), ("/run/media/me/My Drives", "btrfs")):
            self.assertEqual(kind, fresh.drive_type(path, str(table)), path)
        self.assertEqual("", fresh.drive_type("/x", str(self.dir / "none")))
        for kind in ("ntfs3", "exfat", "vfat", "tmpfs", "fuseblk", "nfs4"):
            with mock.patch.object(w, "drive_type", lambda *a: kind):
                self.assertIn("on a drive the game can't be built on", w.folder_problem(str(self.folder)))

    def test_the_space_counts_what_an_unfinished_install_has(self):
        usage = SimpleNamespace(free=50 << 30)
        with mock.patch.object(w.shutil, "disk_usage", lambda path: usage):
            self.assertIn("about 60 GB, and %s has 50 GB" % self.dir, w.space_problem(str(self.folder), 60 << 30))
            self.assertIsNone(w.space_problem(str(self.folder), 50 << 30))
            self.folder.mkdir(parents=True)
            (self.folder / w.MARK).write_text(w.MARK_TEXT)
            with mock.patch.object(w, "size_of", lambda folder: 5 << 30):
                self.assertIn("about 55 GB more", w.space_problem(str(self.folder), 60 << 30))
            with mock.patch.object(w, "size_of", lambda folder: 12 << 30):
                self.assertIsNone(w.space_problem(str(self.folder), 60 << 30))
        with mock.patch.object(w.shutil, "disk_usage", side_effect=OSError(5, "Input/output error")):
            self.assertIn("can't be read", w.space_problem(str(self.folder)))
        self.assertEqual(60 << 30, 60 * 1024 ** 3)
        self.assertRegex(Path(w.__file__).read_text(encoding="utf-8"), r"\nNEED = 60 << 30 ")

    def test_too_little_space_starts_nothing(self):
        with mock.patch.object(w, "NEED", 1 << 60):
            self.assertIn("isn't enough free space", self.build().run()["text"])
        self.assertEqual([], self.ran())
        self.assertFalse(self.folder.exists())

    def test_a_linked_file_is_counted_once(self):
        (self.dir / "big").write_bytes(b"x" * 100000)
        before = w.size_of(str(self.dir))
        os.link(self.dir / "big", self.dir / "same")
        os.symlink("/", self.dir / "everything")
        self.assertEqual(before, w.size_of(str(self.dir)))

    def test_the_pc(self):
        cpu, memory = self.dir / "cpu", self.dir / "memory"
        cpu.write_text("flags\t\t: fpu sse2 %s\n" % " ".join(w.CPU))
        memory.write_text("MemTotal:       16000000 kB\n")

        def pc(machine="x86_64", libc="glibc 2.35"):
            return w.pc_problems(str(cpu), str(memory), machine, libc)
        self.assertEqual(([], []), pc())
        self.assertEqual(([], []), pc(libc="glibc 3.0"))
        self.assertIn("64-bit", pc("aarch64")[0][0])
        self.assertIn("too old", pc(libc="glibc 2.34")[0][0])
        self.assertIn("couldn't be checked", pc(libc="musl")[1][0])
        memory.write_text("MemTotal:       8000000 kB\n")
        self.assertEqual([], pc()[0], "a warning alone")
        self.assertIn("about 8 GB", pc()[1][0])
        cpu.write_text("flags : sse2 avx\n")
        self.assertIn("avx2", pc()[0][0])
        cpu.unlink()
        memory.unlink()
        self.assertEqual((0, 2), tuple(map(len, pc())))

    def test_the_graphics_card_is_only_ever_a_warning(self):
        def said(output, code=0):
            return w.graphics_problem(lambda *a, **k: SimpleNamespace(returncode=code, stdout=output))
        self.assertIsNone(said('a driver\'s line\n[["RX", [1, 4], true], ["llvmpipe", [1, 4], false]]\n'))
        self.assertIn("Old (1.2)", said('[["Old", [1, 2], true], ["llvmpipe", [1, 4], false]]'))
        self.assertIn("No graphics card", said('[["llvmpipe", [1, 4], false]]'))
        for output, code in (("", 0), ("nonsense", 0), ("[]", -11), ("[1]", 0), ("{}", 1)):
            self.assertIn("couldn't be checked", said(output, code))
        for error in (OSError("x"), subprocess.TimeoutExpired("x", 30)):
            self.assertIn("couldn't be checked", w.graphics_problem(mock.Mock(side_effect=error)))
        with mock.patch.object(w, "graphics_problem", lambda: "a card"), mock.patch.object(w, "pc_problems", lambda: ([], [])):
            self.assertEqual(([], ["a card"]), w.check(str(self.source), str(self.folder)))
        self.assertFalse(self.folder.exists(), "the checks make nothing")

    def test_a_pc_that_cannot_be_kept_awake_still_builds(self):
        self.assertEqual("systemd-inhibit", w.awake(lambda *a, **k: SimpleNamespace(returncode=0))[0])
        self.assertEqual([], w.awake(lambda *a, **k: SimpleNamespace(returncode=1)))
        self.assertEqual([], w.awake(mock.Mock(side_effect=FileNotFoundError)))

    def test_the_stages_are_make_games(self):
        sys.path.insert(0, str(ROOT / "nx2"))
        import make_game
        self.assertEqual(make_game.STAGE_SPAN, w.STAGES)
        known, language = w.languages()
        self.assertEqual(make_game.LANGUAGES, known)
        self.assertIn(language, dict(known))

    def test_the_terminal_stops_at_a_problem(self):
        out, never = io.StringIO(), mock.Mock(side_effect=AssertionError("nothing is built"))
        with contextlib.redirect_stdout(out):
            self.assertEqual(1, w.terminal([str(self.source), str(self.folder)], never, lambda *a: (["too old"], [])))
            self.assertEqual(2, w.terminal([str(self.source)], never))
            self.assertEqual(2, w.terminal([str(self.source), str(self.folder), "xx"], never))
        self.assertIn("- too old", out.getvalue())


class TheWindowsRequests(Case):
    def session(self, how="", checks=lambda *a: ([], [])):
        (self.app / "how").write_text(how)

        def build(*given):
            return w.Build(*given, [sys.executable, str(self.app / "builder.py")], [])
        return w.Session(self.events.append, build, checks, lambda: (True, "made"))

    def ask(self, session, do, **more):
        session.handle(dict({"do": do, "source": str(self.source), "folder": str(self.folder), "language": "fr"}, **more))
        if session.thread and do != "cancel":
            session.thread.join(30)

    def named(self, event):
        return [e for e in self.events if e["event"] == event]

    def test_checked_then_installed_then_a_shortcut(self):
        session = self.session()
        self.ask(session, "shortcut")
        self.assertEqual([], self.events, "there is nothing to make a shortcut of")
        self.ask(session, "check")
        self.ask(session, "install")
        self.ask(session, "shortcut")
        self.assertTrue(self.named("ended")[0]["ok"], self.events)
        self.assertEqual(str(self.folder), session.installed)
        self.assertEqual([{"event": "shortcut", "ok": True, "text": "made"}], self.named("shortcut"))

    def test_only_what_was_checked_and_found_right_is_installed(self):
        session = self.session()
        self.ask(session, "install")
        self.ask(session, "check")
        self.ask(session, "install", folder=str(self.dir / "another"))
        self.ask(session, "install", source="/etc/passwd")
        self.assertEqual([], self.named("ended"))
        refused = self.session(checks=lambda *a: (["no"], []))
        self.ask(refused, "check")
        self.ask(refused, "install")
        self.assertEqual(["no"], self.named("checked")[-1]["wrong"])
        self.assertEqual(([], []), (self.named("ended"), self.ran()))

    def test_nonsense_does_nothing_and_a_check_that_breaks_is_said(self):
        session = self.session(checks=mock.Mock(side_effect=RuntimeError("broken")))
        for message in (None, [], 5, {}, {"do": 5}, {"do": "install"}, {"do": "target", "folder": 5}, {"do": "cancel"},
                        {"do": "check", "source": 1, "folder": 2, "language": 3}):
            session.handle(message)
        self.assertEqual([], self.events)
        self.ask(session, "check")
        self.assertIn("broken", self.events[0]["wrong"][0])
        self.ask(session, "install")
        self.assertEqual([], self.ran())

    def test_a_window_that_goes_away_stops_its_build(self):
        session = self.session("hang")
        self.ask(session, "check")
        with mock.patch.object(w.Build.stop_group, "__defaults__", (0.5,)):
            session.handle({"do": "install", "source": str(self.source), "folder": str(self.folder), "language": "fr"})
            pids = self.pids()
            session.close()
        self.assertEqual([], [p for p in pids if running(p)])
        self.assertIsNone(session.installed)
        self.assertEqual("unfinished", w.folder_state(str(self.folder)))

    def test_a_window_that_cannot_be_shown_says_what_is_needed(self):
        for code in ("import sys; sys.exit(1)", "print('nonsense')"):
            def popen(command, **how):
                return subprocess.Popen([sys.executable, "-c", code], **how)
            with self.assertRaisesRegex(w.InstallError, "GTK 4 and libadwaita 1.5"):
                w.window(popen)
        with self.assertRaisesRegex(w.InstallError, "--install 'game file'"):
            w.window(mock.Mock(side_effect=FileNotFoundError("no python3")))

    def test_a_window_that_is_only_closed_is_no_error(self):
        def popen(command, **how):
            return subprocess.Popen([sys.executable, "-c", "print('{\"do\": \"shown\"}')"], **how)
        self.assertIsNone(w.window(popen))

    def test_the_window_opens_no_file_and_starts_nothing(self):
        import ast
        source = (ROOT / "builder/linux/willow_setup.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.assertFalse(names & {"open", "subprocess", "shutil", "play", "install"})
        self.assertEqual({"_exit"}, {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and
                                     isinstance(n.value, ast.Name) and n.value.id == "os"})


class Shortcuts(Case):
    def setUp(self):
        super().setUp()
        self.image = self.dir / "My Apps 100%" / "Willow $Woods`.AppImage"
        self.image.parent.mkdir()
        self.image.write_text('#!/bin/sh\necho "started $0 $*"\n')
        self.image.chmod(0o755)
        self.icon = self.dir / "icon.png"
        self.icon.write_bytes(b"a picture")
        self.home = self.dir / 'da"ta 100% $x'
        self.env = {"XDG_DATA_HOME": str(self.home), "APPIMAGE": str(self.image), "PATH": "/usr/bin:/bin"}
        self.starter = self.home / "willow-woods/start.sh"

    def start(self):
        programs = self.dir / "programs"
        if not programs.exists():   # (no real dialog: a kdialog that writes what it is asked to show)
            programs.mkdir()
            for name in ("sh", "cat", "readlink", "dirname"):
                os.symlink(shutil.which(name), programs / name)
            (programs / "kdialog").write_text('#!/bin/sh\necho "SHOWN $*"\n')
            (programs / "kdialog").chmod(0o755)
        return subprocess.run([str(self.starter), "an argument"], capture_output=True, text=True, env={"PATH": str(programs)})

    def test_it_starts_the_app_follows_it_and_says_when_it_is_gone(self):
        entry = Path(shortcut.add(str(self.icon), self.env))
        text = entry.read_text()
        self.assertIn("\nName=Willow Woods\n", text)
        self.assertEqual(b"a picture", (self.home / "willow-woods/willow-woods.png").read_bytes())
        self.assertEqual("started %s an argument\n" % self.image, self.start().stdout)
        moved = self.dir / "moved.AppImage"
        self.image.rename(moved)
        done = self.start()
        self.assertEqual(1, done.returncode)
        self.assertIn("SHOWN --title Willow Woods --error", done.stdout)
        self.assertIn(str(self.image), done.stdout)
        shortcut.refresh(dict(self.env, APPIMAGE=str(moved)))
        self.assertEqual("started %s an argument\n" % moved, self.start().stdout)
        if shutil.which("desktop-file-validate"):
            done = subprocess.run(["desktop-file-validate", str(entry)], capture_output=True, text=True)
            self.assertEqual(0, done.returncode, done.stdout)

    def test_the_path_is_escaped_for_the_entry(self):
        self.assertEqual('"/a b"', shortcut.exec_argument("/a b"))
        self.assertEqual(r'"/100%%/\\$x\\`\\"\\\\"', shortcut.exec_argument('/100%/$x`"\\'))

    def test_another_shortcut_is_never_replaced_and_ours_is(self):
        entry = self.home / "applications/willow-woods.desktop"
        entry.parent.mkdir(parents=True)
        entry.write_text("[Desktop Entry]\nName=Mine\n")
        with self.assertRaisesRegex(shortcut.ShortcutError, "already another shortcut"):
            shortcut.add(str(self.icon), self.env)
        self.assertEqual("[Desktop Entry]\nName=Mine\n", entry.read_text())
        self.assertFalse(self.starter.exists())
        entry.unlink()
        shortcut.add(str(self.icon), self.env)
        shortcut.add(str(self.icon), self.env)
        self.assertEqual(["willow-woods.desktop"], os.listdir(entry.parent))

    def test_without_an_appimage_or_a_shortcut_nothing_is_made(self):
        for value in ("", "relative", str(self.dir / "gone")):
            env = dict(self.env, APPIMAGE=value)
            with self.assertRaisesRegex(shortcut.ShortcutError, "opened from its AppImage"):
                shortcut.add(str(self.icon), env)
            shortcut.refresh(env)
        shortcut.refresh(self.env)
        self.assertFalse(self.home.exists())

    def test_a_failed_write_is_said(self):
        with mock.patch.object(os, "replace", side_effect=OSError("No space left on device")):
            with self.assertRaisesRegex(shortcut.ShortcutError, "No space left"):
                shortcut.add(str(self.icon), self.env)
        self.assertFalse((self.home / "applications/willow-woods.desktop").exists())


if __name__ == "__main__":
    unittest.main()
