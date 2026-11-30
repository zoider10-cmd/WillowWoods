"""Willow Woods' first install on Linux, for the AppImage: the checks, then nx2/make_game.py on the player's own game file.
The window (willow_setup.py) is a program of its own that only shows and asks; everything is checked and done here. If it
closes or stops, so does the build.

    willow_install.py <game file> <folder> [<language>]     the same in a terminal (AppRun --install): Ctrl+C cancels

It only builds into a new or empty folder, or one whose install, by this, did not finish: MARK is in it from before the first
file until the game is whole. So it never builds over a game, a save or anything else, and a folder with MARK is never
opened as a game (unfinished()). After a failure or Cancel what was made stays there, and the next try goes on in it: nothing
of the player's is deleted. The build's own files are in WORK, in the same folder, so one drive has to have the room.

The game's shaders are left to the first Play (--no-prepare-shaders): make_game.py would start the game without the menu's
environment, so with another folder for its saves."""
import contextlib
import ctypes
import fcntl
import json
import os
import platform
import queue
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(os.path.dirname(HERE))
SYSTEM_PYTHON = "/usr/bin/python3"   # (the one with PyGObject)
MARK, WORK = ".willow-install", ".willow-build"
MARK_TEXT = '{"willow_woods_install": 1}\n'
NAME = "Willow Woods"
NEED = 60 << 30       # (bytes free while building: README.md, docs/getting-started.md. Not measured on Linux yet)
MEMORY = 15 << 30     # (a 16 GB PC says a little less)
GLIBC = (2, 35)
# (the first start took about 5 and a half minutes on a fast PC, 2026-11-28. willow_setup.py says the same)
AFTER = "Choose Play, and the menu helps you make your first randomizer seed. The first start also prepares the game's " \
        "graphics. That took about 5 minutes on a fast PC, and can take much longer on others. Leave it running."
CPU = ("avx2", "bmi1", "bmi2", "fma", "f16c", "movbe", "abm")   # (x86-64-v3, which the game is compiled for)
MAGIC = {".nup": b"NUP\x01", ".nx": b"NXAR"}
# (no Linux permissions, links or big files, or kept in memory)
BAD_DRIVES = {"vfat": "FAT", "msdos": "FAT", "exfat": "exFAT", "ntfs": "NTFS (Windows)", "ntfs3": "NTFS (Windows)",
              "fuseblk": "a Windows or removable drive's", "tmpfs": "kept in memory", "ramfs": "kept in memory",
              "cifs": "a network drive's", "smb3": "a network drive's", "nfs": "a network drive's", "nfs4": "a network drive's"}
STAGES = {"read": (0.0, 0.15), "lift": (0.15, 0.26), "compile": (0.26, 0.87), "finish": (0.87, 1.0)}   # (make_game.py STAGE_SPAN)


class InstallError(Exception):
    pass


# ---- the folder ----
def marked(folder):
    """whether MARK, written by this, is in it"""
    path = os.path.join(folder, MARK)
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return False
        with open(path, encoding="utf-8") as f:
            return f.read(1000) == MARK_TEXT
    except (OSError, UnicodeError):
        return False


def unfinished(folder):
    """an install that did not finish, or something in its MARK's place: never a game to open"""
    return os.path.lexists(os.path.join(folder, MARK))


def folder_state(folder):
    """new, empty, unfinished (by this), or other: something else is there"""
    if not os.path.lexists(folder):
        return "new"
    if not os.path.isdir(folder):
        return "other"
    if marked(folder):
        return "unfinished"
    return "other" if os.listdir(folder) else "empty"


def is_game(folder):
    """a game's folder, built or not finished (image.bin alone can be anything)"""
    def there(name):
        return os.path.lexists(os.path.join(folder, name))
    return there("hookshot_version.txt") or there(MARK) or there("image.bin") and there("romfs")


def game_around(folder):
    """the outermost game folder that this one is in, or is; None when there is none"""
    found, here = None, os.path.abspath(folder)
    while True:
        if is_game(here):
            found = here
        if os.path.dirname(here) == here:
            return found
        here = os.path.dirname(here)


def target(chosen):
    """the game folder for a folder chosen: itself when it can be one, else a new one in it. Never one in another game's
    folder, which would go with it when that one is deleted, saves and all: then one beside that game"""
    chosen = os.path.realpath(chosen)
    try:
        if not game_around(os.path.dirname(chosen)) and folder_state(chosen) != "other":
            return chosen
        around = game_around(chosen)
        place, name, number = os.path.join(os.path.dirname(around) if around else chosen, NAME), NAME, 1
        while folder_state(place) not in ("new", "empty", "unfinished"):   # (an unfinished one: to go on with)
            number += 1
            place = os.path.join(os.path.dirname(place), "%s %d" % (name, number))
        return place
    except OSError:
        return chosen


def existing(folder):
    while not os.path.isdir(folder) and os.path.dirname(folder) != folder:
        folder = os.path.dirname(folder)
    return folder


def size_of(folder):
    """the room a folder's files take"""
    total, seen = 0, set()
    for top, _, files in os.walk(folder):
        for name in files:
            with contextlib.suppress(OSError):
                st = os.lstat(os.path.join(top, name))
                if (st.st_dev, st.st_ino) not in seen:
                    seen.add((st.st_dev, st.st_ino))
                    total += st.st_blocks * 512
    return total


def drive_type(folder, mountinfo="/proc/self/mountinfo"):
    """the file system's name of the drive a folder is on, "" when it is not known"""
    best = ("", "")
    try:
        with open(mountinfo, encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                first, _, rest = line.partition(" - ")
                place = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), first.split()[4])
                if len(place) >= len(best[0]) and (folder + "/").startswith(place.rstrip("/") + "/"):
                    best = (place, rest.split()[0])
    except (OSError, IndexError):
        return ""
    return best[1]


def folder_problem(folder):
    """why the game can't go there, None when it can"""
    if not os.path.isabs(folder) or re.search(r"[\x00-\x1f\x7f]", folder):
        return "Choose another folder: this one's name can't be used."
    try:
        folder.encode("utf-8")
        state = folder_state(folder)
    except UnicodeError:
        return "Choose another folder: this one's name can't be used."
    except OSError as e:
        return "The folder %s can't be read: %s." % (folder, e.strerror or e)
    around = game_around(os.path.dirname(os.path.realpath(folder)))
    if around:
        return "%s is inside another game's folder (%s). If that game were deleted, this one and its saves would go with it. " \
               "Choose a folder somewhere else. Nothing was changed." % (folder, around)
    if state == "other":
        return "%s has other files in it. Choose a new or empty folder. Nothing in it was changed." % folder
    if os.path.lexists(os.path.join(folder, WORK)) and (os.path.islink(os.path.join(folder, WORK)) or
                                                        not os.path.isdir(os.path.join(folder, WORK))):
        return "%s in %s is not a folder. Choose another game folder." % (WORK, folder)
    there = existing(folder)
    kind = drive_type(os.path.realpath(there))
    if kind in BAD_DRIVES:
        return "%s is on a drive the game can't be built on (%s: %s). Choose a folder on a Linux drive, such as your " \
               "home folder." % (folder, kind, BAD_DRIVES[kind])
    try:
        with tempfile.TemporaryDirectory(prefix=".willow-check-", dir=there) as probe:
            program = os.path.join(probe, "run")
            with open(program, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nexit 7\n")
            os.chmod(program, 0o755)
            try:
                runs = subprocess.run([program], stdin=subprocess.DEVNULL).returncode == 7
            except OSError:
                runs = False
    except OSError as e:
        return "%s can't be written to: %s. Choose a folder of your own, such as one in your home folder." \
               % (there, e.strerror or e)
    return None if runs else "Programs can't be started from %s (its drive doesn't allow it). Choose a folder on another " \
                             "drive." % there


def space_problem(folder, need=None):
    """need: the bytes a whole build takes, less what an unfinished one has there already"""
    there = existing(folder)
    try:
        free = shutil.disk_usage(there).free
    except OSError as e:
        return "The free space in %s can't be read: %s." % (there, e.strerror or e)
    have = size_of(folder) if marked(folder) else 0
    need = max(0, (NEED if need is None else need) - have)
    return None if free >= need else "There isn't enough free space: the install needs about %d GB%s, and %s has %d GB. " \
        "Free some space, or choose a folder on another drive." % ((need + (1 << 30) - 1) >> 30, " more" if have else "",
                                                                  there, free >> 30)


# ---- the game file and the PC ----
def source_problem(path):
    if not os.path.isabs(path) or re.search(r"[\x00-\x1f\x7f]", path) or os.path.splitext(path)[1].lower() not in MAGIC:
        return "Choose your own copy of the game: a .nup or .nx file."
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return "%s is not a file." % path
        with open(path, "rb") as f:
            head = f.read(4)
    except (OSError, UnicodeError) as e:
        return "The game file can't be read: %s. If it's on another drive, check that the drive is connected." \
               % (getattr(e, "strerror", None) or e)
    return None if head == MAGIC[os.path.splitext(path)[1].lower()] else \
        "%s doesn't start as a game file of its kind does. It may be damaged or incomplete, or another kind of file." % path


def pc_problems(cpuinfo="/proc/cpuinfo", meminfo="/proc/meminfo", machine=None, libc=None):
    """(what stops an install, what may be a problem)"""
    wrong, maybe = [], []
    if (machine or platform.machine()) != "x86_64":
        return ["Willow Woods needs a 64-bit Intel or AMD processor."], []
    try:
        with open(cpuinfo, encoding="utf-8", errors="replace") as f:
            flags = next((set(line.partition(":")[2].split()) for line in f if line.startswith("flags")), None)
    except OSError:
        flags = None
    if flags is None:
        maybe.append("Your processor couldn't be checked. It needs AVX2.")
    elif not flags.issuperset(CPU):
        wrong.append("This processor can't run the game: it lacks %s." % ", ".join(sorted(set(CPU) - flags)))
    try:
        with open(meminfo, encoding="utf-8") as f:
            total = next(int(line.split()[1]) << 10 for line in f if line.startswith("MemTotal:"))
        if total < MEMORY:
            maybe.append("This PC has about %d GB of memory. 16 GB is recommended, and the build may be slow or stop."
                         % round(total / (1 << 30)))
    except (OSError, StopIteration, ValueError, IndexError):
        maybe.append("This PC's memory couldn't be checked. 16 GB is recommended.")
    try:
        version = libc if libc is not None else os.confstr("CS_GNU_LIBC_VERSION") or ""
    except (OSError, ValueError):
        version = ""
    found = re.search(r"glibc (\d+)\.(\d+)", version)
    if not found:
        maybe.append("Your system's version of glibc couldn't be checked. The game needs 2.35 or newer.")
    elif (int(found[1]), int(found[2])) < GLIBC:
        wrong.append("This system is too old for the game: it has glibc %s.%s, and the game needs 2.35 or newer (Ubuntu "
                     "22.04's)." % found.groups())
    return wrong, maybe


def graphics():
    """[(name, (major, minor), whether it is a graphics card)] of the PC's Vulkan devices. Run in a program of its own (--gpu):
    a driver that crashes takes that alone"""
    vk = ctypes.CDLL("libvulkan.so.1")

    class Info(ctypes.Structure):
        _fields_ = [("type", ctypes.c_uint32), ("next", ctypes.c_void_p), ("flags", ctypes.c_uint32), ("app", ctypes.c_void_p),
                    ("layers", ctypes.c_uint32), ("layer_names", ctypes.c_void_p), ("extensions", ctypes.c_uint32),
                    ("extension_names", ctypes.c_void_p)]
    instance, count = ctypes.c_void_p(), ctypes.c_uint32()
    if vk.vkCreateInstance(ctypes.byref(Info(type=1)), None, ctypes.byref(instance)):
        raise OSError("no Vulkan")
    try:
        vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(count), None)
        devices, found = (ctypes.c_void_p * max(1, count.value))(), []
        vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(count), devices)
        for device in devices[:count.value]:
            data = (ctypes.c_uint32 * 1024)()   # (VkPhysicalDeviceProperties: 824 bytes)
            vk.vkGetPhysicalDeviceProperties(ctypes.c_void_p(device), data)
            name = bytes(data)[20:276].split(b"\0")[0].decode("utf-8", "replace")
            found.append((name, (data[0] >> 22 & 0x7f, data[0] >> 12 & 0x3ff), data[4] != 4))   # (4: the processor's)
        return found
    finally:
        vk.vkDestroyInstance(instance, None)


def graphics_problem(run=subprocess.run):
    unknown = "Your graphics card couldn't be checked. The game needs Vulkan 1.3, so check that its driver is installed."
    try:
        done = run([sys.executable, "-I", "-B", os.path.abspath(__file__), "--gpu"], stdin=subprocess.DEVNULL,
                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=30)
        if done.returncode:
            return unknown
        cards = [(name, tuple(version)) for name, version, real in json.loads(done.stdout.strip().splitlines()[-1]) if real]
    except (OSError, subprocess.SubprocessError, ValueError, IndexError, TypeError):
        return unknown
    if not cards:
        return "No graphics card with a Vulkan driver was found. The game needs Vulkan 1.3."
    return None if any(version >= (1, 3) for _, version in cards) else \
        "The game needs Vulkan 1.3, which this driver doesn't have: %s. A newer driver may." \
        % ", ".join("%s (%d.%d)" % (name, *version) for name, version in cards)


def check(source, folder):
    """(what stops the install, what may be a problem), in words. It changes nothing but a folder of its own for a moment"""
    wrong, maybe = pc_problems()
    place = folder_problem(folder)
    wrong += [w for w in (source_problem(source), place, None if place else space_problem(folder)) if w]
    card = graphics_problem()
    return wrong, maybe + ([card] if card else [])


# ---- the build ----
def languages():
    """([(code, name)], the system's)"""
    sys.path.insert(0, os.path.join(TREE, "nx2"))
    import make_game
    return list(make_game.LANGUAGES), make_game.system_language() or "en-US"


def starter():
    """the AppImage's AppRun, which gives make_game.py the tools inside; None in a checkout"""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(TREE))), "AppRun")
    return path if os.path.isfile(path) else None


def awake(run=subprocess.run):
    """what to start a build with so that the PC doesn't sleep in it; nothing where that doesn't work"""
    command = ["systemd-inhibit", "--what=idle:sleep", "--who=" + NAME, "--why=Building the game", "--mode=block"]
    try:
        works = run(command + ["true"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        works = False
    return command if works else []


def words(error):
    """make_game.py's error without what is the project's own builder's"""
    if re.search(r"No space left on device|Disk quota exceeded", error):
        return "The drive is full, so the game couldn't be built. Free some space on it, then choose the same folder to " \
               "continue.\n\nDetails: " + error[:400].replace("Hookshot", NAME)
    read = re.match(r"(?:nup|nx)\.py stopped \([^)]*\): (.*)", error, re.S)
    if read and "the system stopped it" not in error:
        error = "Your game file couldn't be read. It may be damaged, incomplete or of another kind, or its drive may have a " \
                "problem. Try copying it again.\n\nDetails: " + read[1]
    error = re.sub(r" ?Please send the text under Show details to the Willow Woods issues page[^.]*\.", "", error)
    return error.replace("In Hookshot Builder, choose", "Choose").replace("in Hookshot Builder", "in " + NAME) \
        .replace("Hookshot Builder", NAME).replace("Hookshot", NAME)


class Build:
    """one install: run() does it, and says how it goes; cancel(), from another thread, stops all of it"""

    def __init__(self, source, folder, language, say, log, command=None, prefix=None):
        self.source, self.folder, self.language, self.say, self.log = source, folder, language, say, log
        self.command, self.prefix = command, prefix
        self.lock, self.process, self.cancelled, self.stuck = threading.Lock(), None, False, False

    # -- its steps' processes --
    def alive(self, group):
        self.process.poll()
        try:
            os.killpg(group, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True

    def stop_group(self, wait=10):
        """every process of the step (each is in its group), asked first; False when one is still there"""
        group = self.process.pid
        for sig in (signal.SIGTERM, signal.SIGKILL):
            if not self.alive(group):
                return True
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(group, sig)
            end = time.monotonic() + wait
            while self.alive(group) and time.monotonic() < end:
                time.sleep(0.05)
        return not self.alive(group)

    def cancel(self):
        with self.lock:
            self.cancelled = True
            if self.process:
                self.stop_group()

    def step(self, arguments, out):
        """(its exit status, its last @@ line of each kind) of one make_game.py"""
        said = {}
        with self.lock:
            if self.cancelled:
                return None, said
            self.process = subprocess.Popen(self.prefix + self.command + arguments, stdin=subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                            errors="replace", start_new_session=True)
        process, span = self.process, (0.0, 1.0)
        try:
            for line in process.stdout:
                try:
                    out.write(line)
                    out.flush()
                except OSError:
                    pass   # (a full drive: the build says it itself)
                if not line.startswith("@@"):
                    continue
                kind, _, rest = line[2:].rstrip("\n").partition(" ")
                said[kind] = rest
                if kind == "stage":
                    name, _, text = rest.partition(" ")
                    span = STAGES.get(name, span)
                    self.say({"event": "progress", "share": span[0], "text": words(text)})
                elif kind == "progress":
                    with contextlib.suppress(ValueError):
                        part = min(1.0, max(0.0, float(rest)))
                        self.say({"event": "progress", "share": span[0] + (span[1] - span[0]) * part})
            code = process.wait()
        finally:
            with self.lock:
                stopped = self.stop_group()
                process.stdout.close()
                self.process = None
        if not stopped:
            self.stuck = True
            raise InstallError("Part of the build is still running and couldn't be stopped. Restart the PC before you try again.")
        return code, said

    # -- the install --
    def run(self):
        """{"ok": whether the game is whole, "cancelled", "text"}; it never raises"""
        try:
            with held():
                text = self.install()
            return {"ok": True, "cancelled": False, "text": text}
        except InstallError as e:
            return {"ok": False, "cancelled": self.cancelled, "text": str(e)}
        except (OSError, ValueError, ImportError) as e:
            return {"ok": False, "cancelled": self.cancelled, "text": "The install stopped: %s" % e}

    def install(self):
        if self.command is None:
            app = starter()
            if not app:
                raise InstallError("The game can only be installed from the Willow Woods AppImage.")
            self.command = [app, "--cli"]
        if self.prefix is None:
            self.prefix = awake()
        wrong = [w for w in (source_problem(self.source), folder_problem(self.folder)) if w]
        wrong += [w for w in (None if wrong else space_problem(self.folder),) if w]
        if wrong:
            raise InstallError("\n\n".join(wrong))
        first = folder_state(self.folder)
        os.makedirs(os.path.dirname(self.log), exist_ok=True)
        if os.path.exists(self.log):
            os.replace(self.log, os.path.splitext(self.log)[0] + ".1.log")
        if first != "unfinished":
            os.makedirs(self.folder, exist_ok=True)
            if os.listdir(self.folder):
                raise InstallError("%s has other files in it now. Nothing in it was changed." % self.folder)
            with open(os.path.join(self.folder, MARK), "x", encoding="utf-8") as f:
                f.write(MARK_TEXT)
                f.flush()
                os.fsync(f.fileno())
        work, passed = os.path.join(self.folder, WORK), False
        kind = "--nx" if self.source.lower().endswith(".nx") else "--nup"
        try:
            os.makedirs(work, exist_ok=True)
            with open(self.log, "w", encoding="utf-8") as out:
                self.say({"event": "progress", "share": 0.0, "text": "Checking your game's version"})
                code, said = self.step(["--check", kind, self.source, "--work", work], out)
                self.stop_if_cancelled(False)
                if code or not said.get("check", "").startswith("ok "):
                    raise InstallError(words(said.get("error") or said.get("check", "").partition(" ")[2] or
                                             "The game file's version couldn't be checked.") + self.more())
                passed = True
                code, said = self.step([kind, self.source, "--out", self.folder, "--work", work, "--language", self.language,
                                        "--no-prepare-shaders"], out)
            self.stop_if_cancelled(True)
            if code or "done" not in said:
                raise InstallError(words(said.get("error") or "The build stopped without saying why.") + self.more(True))
            missing = self.missing()
            if missing:
                raise InstallError("The build ended, but the game isn't complete: %s is missing.%s" % (missing, self.more(True)))
            os.remove(os.path.join(self.folder, MARK))
        finally:
            if not passed and first != "unfinished":
                self.tidy(first == "new")
        return "Willow Woods is installed in %s." % self.folder

    def stop_if_cancelled(self, kept):
        if self.cancelled:
            raise InstallError("The install was cancelled.%s" % (self.kept() if kept else " Nothing was installed."))

    def kept(self):
        return "\n\nWhat was made so far is in %s. Choose that folder again to continue, or delete it to free the space." \
            % self.folder

    def more(self, kept=False):
        return "%s\n\nThe log is %s. It can contain your user name and folder names, so read it before you share it." \
            % (self.kept() if kept else "", self.log)

    def missing(self):
        """what a whole game folder has and this one doesn't; None when it has it all"""
        sys.path.insert(0, HERE)
        import willow_play
        if not willow_play.game_exe(self.folder):
            return "the game"
        return next((n for n in ("image.bin", "romfs", "hookshot_version.txt", "rando/rando_seed.py", "rando/rando_cosmetics.py",
                                 "rando/evfl/__init__.py") if not os.path.exists(os.path.join(self.folder, n))), None)

    def tidy(self, made):
        """the game file was not one to build from: this install's own two things go, and the folder if this made it"""
        work, mark = os.path.join(self.folder, WORK), os.path.join(self.folder, MARK)
        if self.stuck or set(os.listdir(self.folder)) - {WORK, MARK}:
            return
        with contextlib.suppress(OSError):
            if os.path.isdir(work) and not os.path.islink(work):
                shutil.rmtree(work)
            if marked(self.folder):
                os.remove(mark)
            if made:
                os.rmdir(self.folder)


def state_home(environ=os.environ):
    base = environ.get("XDG_STATE_HOME") or ""
    return os.path.join(base if os.path.isabs(base) else os.path.expanduser("~/.local/state"), "willow-woods")


def log_file():
    return os.path.join(state_home(), "install.log")


@contextlib.contextmanager
def held():
    """one install at a time"""
    os.makedirs(state_home(), exist_ok=True)
    with open(os.path.join(state_home(), "install.lock"), "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise InstallError("Another Willow Woods install is already running.") from None
        yield


@contextlib.contextmanager
def ended_by_signals():
    """a closed terminal or session ends this as Ctrl+C does, so what it started is stopped"""
    def stop(_number, _frame):
        raise KeyboardInterrupt
    before = {n: signal.signal(n, stop) for n in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


# ---- the window ----
class Session:
    """what the window asks for, done: handle() for each of its lines. send(event) shows one"""

    def __init__(self, send, build=Build, checks=check, shortcut=None):
        self.send, self.make, self.checks, self.shortcut = send, build, checks, shortcut
        self.build = self.thread = self.installed = None
        self.passed = set()   # (the choices whose checks found nothing that stops them)

    def busy(self):
        return self.thread is not None and self.thread.is_alive()

    def handle(self, message):
        do = message.get("do") if isinstance(message, dict) else None
        texts = {k: v for k, v in message.items() if isinstance(v, str)} if do else {}
        if do == "target" and "folder" in texts:
            self.send({"event": "target", "folder": target(texts["folder"])})
        elif do in ("check", "install") and {"source", "folder", "language"} <= set(texts) and not self.busy():
            choice = texts["source"], texts["folder"], texts["language"]
            if do == "check":
                self.start(self.do_check, choice)
            elif choice in self.passed and choice[2] in dict(languages()[0]):
                self.passed.clear()
                self.build = self.make(*choice, self.send, log_file())
                self.start(self.do_install, choice)
        elif do == "cancel" and self.build:
            threading.Thread(target=self.build.cancel, daemon=True).start()
        elif do == "shortcut" and self.installed and self.shortcut:
            ok, text = self.shortcut()
            self.send({"event": "shortcut", "ok": ok, "text": text})

    def start(self, what, choice):
        self.thread = threading.Thread(target=what, args=(choice,))
        self.thread.start()

    def do_check(self, choice):
        try:
            wrong, maybe = self.checks(*choice[:2])
        except Exception as e:   # (said, not a window that waits for ever)
            wrong, maybe = ["The checks stopped: %s" % e], []
        if not wrong:
            self.passed.add(choice)
        self.send({"event": "checked", "wrong": wrong, "maybe": maybe})

    def do_install(self, choice):
        try:
            result = self.build.run()
        except Exception as e:
            result = {"ok": False, "cancelled": False, "text": "The install stopped: %s: %s" % (type(e).__name__, e)}
        if result["ok"]:
            self.installed = choice[1]
        self.send(dict(result, event="ended"))

    def close(self):
        """the window is gone: a build still going is stopped, and waited for"""
        if self.build and self.busy():
            self.build.cancel()
        if self.thread:
            self.thread.join()


def add_shortcut():
    sys.path.insert(0, HERE)
    import willow_shortcut
    try:
        willow_shortcut.add(os.path.join(os.path.dirname(starter() or HERE), "willow-woods.png"))
    except willow_shortcut.ShortcutError as e:
        return False, str(e)
    return True, "Willow Woods is in your applications menu."


def window(popen=subprocess.Popen, session=Session):
    """the folder installed, None when none was; InstallError when the window can't be shown"""
    sys.path.insert(0, HERE)
    import willow_play as play
    known, language = languages()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != "LD_LIBRARY_PATH"}
    no_window = "The install window can't be shown. It needs %s.\n\nYou can also install from a terminal, with your own game " \
                "file and folder between the quotes:\n\n%s --install 'game file' 'new folder'" \
                % (play.WINDOWS_NEED, shlex.quote(os.environ.get("APPIMAGE") or "./WillowWoods-Linux-x86_64.AppImage"))
    try:
        process = popen([SYSTEM_PYTHON, "-I", "-B", os.path.join(HERE, "willow_setup.py")], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env)
    except OSError as e:
        raise InstallError("%s\n\n%s" % (no_window, e)) from e
    lock = threading.Lock()

    def send(event):
        with lock, contextlib.suppress(OSError, ValueError):   # (the window can be gone)
            process.stdin.write(json.dumps(event) + "\n")
            process.stdin.flush()
    shown, at_work = False, session(send, shortcut=add_shortcut)
    with ended_by_signals():
        try:
            send({"event": "start", "languages": known, "language": language,
                  "folder": target(os.path.join(os.path.expanduser("~/Games"), NAME))})
            for line in process.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                shown = shown or message == {"do": "shown"}
                at_work.handle(message)
        finally:
            at_work.close()
            with contextlib.suppress(OSError, ValueError):
                process.stdin.close()
            process.stdout.close()
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(5)
    if not shown:
        raise InstallError(no_window)
    return at_work.installed


# ---- the terminal ----
def terminal(argv, build=Build, checks=check):
    if not 2 <= len(argv) <= 3:
        print(__doc__)
        return 2
    source, folder = os.path.abspath(argv[0]), os.path.realpath(argv[1])
    known, language = languages()
    language = argv[2] if len(argv) == 3 else language
    if language not in dict(known):
        print("The languages are: %s" % ", ".join("%s (%s)" % pair for pair in known))
        return 2
    wrong, maybe = checks(source, folder)
    for text in maybe:
        print("Warning: " + text)
    if wrong:
        print("\n".join(["", "Willow Woods can't be installed:"] + ["- " + text for text in wrong]))
        return 1
    print("Installing Willow Woods in %s. Press Ctrl+C to cancel." % folder, flush=True)
    last, done = [None, -1], queue.Queue()

    def say(event):
        percent = int(event["share"] * 100)
        if event.get("text", last[0]) != last[0] or percent >= last[1] + 5:
            last[:] = [event.get("text", last[0]), percent]
            print("%3d%%  %s" % (percent, last[0] or ""), flush=True)
    work = build(source, folder, language, say, log_file())
    thread = threading.Thread(target=lambda: done.put(work.run()))
    with ended_by_signals():
        try:
            thread.start()
            while thread.is_alive():
                thread.join(0.5)
        except KeyboardInterrupt:
            print("\nStopping...", flush=True)
            work.cancel()
            thread.join()
    result = done.get()
    print(result["text"])
    if result["ok"]:
        print("Open Willow Woods and choose this folder.\n" + AFTER)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--gpu"]:
        print(json.dumps(graphics()))
        sys.exit(0)
    sys.exit(terminal(sys.argv[1:]))
