"""The backup made before this version of Willow Woods first changes a save, a seed, a record or a setting (willow_play.py main:
before the menu, and before Play does anything). launcher/Launcher.cs is to make the same one, in the same files.

<game folder>/backups/01, 02...: one for each STEP, never changed or taken away afterwards. While it is made it is
backups/n, which holds UNFINISHED's mark: only a folder with that mark is ever replaced. Inside, what can have long paths has
a short name (AREAS), so that no copy's path is too long for Windows where its source's isn't; the rest is under o/.
backup.txt is written last, and is the record itself: which step it was made for, and each file's SHA-256 and size. There
is no other mark that says "made", which could be true with the backup gone. It can be in a folder the player chose: then
backups/elsewhere.txt says where, and that only counts while it is there.

A whole one has every file as it was at one moment: each is read again after it is copied, and none may change, come or go
meanwhile. That says the copy is right, not that a save or seed in it is good. When neither the game's folder nor
another can hold a whole one, the player may go on with an incomplete one, which lists what is missing: it never counts as
whole, and only says that they chose so for this step. A rebuild, or going back to another version and on again, with the same STEP
makes no new one. Python's standard library."""
import collections
import errno
import glob
import hashlib
import os
import shutil
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_play as play  # noqa: E402  (same folder; python -I leaves it off the path)

STEP = 1   # (one more with each release that can change saves, seeds, records or settings in a new way. The launcher's too)
LIST, MARK, UNFINISHED = "backup.txt", "unfinished.txt", "A Willow Woods backup that isn't finished. It can be replaced."
FIRST = "willow-backup 1"
AREAS = (("s", "user/save_slots"), ("c", "user/save_copies"), ("m", "mods/rando-seed"), ("a", "user/willow_seeds_set_aside"))
# (what is made from a seed, or is one: left out of an incomplete backup when there is no room for it)
BIG = ("user/save_slots/seeds/", "user/save_slots/.n/", "user/save_slots/.o/", "user/save_slots/.g/", "user/save_slots/.d/",
       "user/willow_seeds_set_aside/", "user/willow_stage", "mods/")
TREES = ["user/" + name + end for name in ("save", "save_rando", "save_mq") for end in ("", ".old")] + \
    ["user/save_slots", "user/save_copies", "user/willow_seeds_set_aside", "mods/rando-seed", "mods/.n", "mods/.o", "mods/.d", "mods/.s"]
WRITTEN = ["hookshot_options.ini", "hookshot_cosmetics.ini", "hookshot_env.txt", "language.txt", "rando_last_settings.txt", "item_slots.txt",
           "wheel_layout.txt", "hookshot_version.txt", "user/play_mode.txt", "user/hookshot_options.ini", "user/mouse_sens.txt",
           "user/willow_switching.txt"] + \
    ["rando/%s.txt" % name for name in ("collected", "junk", "doors_seen", "boss_rooms_seen", "hints_heard", "run_stats",
                                        "my_check_rules", "launcher_played", "last_run", "last_cosmetics")]
ENDS = ("", ".part", ".new", ".back", ".hosnew", ".wnew", ".wold")   # (what a stopped write leaves)

Look = collections.namedtuple("Look", "files dirs links problems")


class Failed(Exception):
    """the backup can't be made, and why, in the player's words"""


class Meanwhile(Exception):
    """closed() stopped it: the game was opened, or an update begun"""


def root(game):
    return os.path.join(game, "backups")


def short(rel):
    """where a file of the game's folder is in a backup"""
    for name, top in AREAS:
        if rel == top or rel.startswith(top + "/"):
            return name + rel[len(top):]
    return "o/" + rel


def sync_drive(path):
    return play.sync_drive(path)


def sync_tree(top):
    if not sync_drive(top):
        play.sync_files(top)


# ---- what is there ----
def look(game, place):
    """every file, folder and link a backup holds, and what can't be held: {path: why}"""
    files, dirs, links, problems = {}, set(), {}, {}

    def note(rel, stat):
        if "\n" in rel or "\r" in rel:
            problems[rel.replace("\n", "?").replace("\r", "?")] = "its name has a line break"
        else:
            files[rel] = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino, stat.st_dev)

    def walk(rel):
        dirs.add(rel)
        try:
            with os.scandir(os.path.join(game, rel)) as found:
                entries = sorted(found, key=lambda e: e.name)
            for e in entries:
                at = rel + "/" + e.name
                if e.is_symlink():
                    problems[at] = "it is a link, which could lead anywhere"
                elif e.is_dir():
                    walk(at)
                elif e.is_file():
                    note(at, e.stat(follow_symlinks=False))
                else:
                    problems[at] = "it isn't a file or a folder"
        except OSError as e:
            problems[rel] = e.strerror or str(e)

    tops = TREES + [os.path.relpath(p, game) for p in sorted(glob.glob(os.path.join(glob.escape(game), "user", "willow_stage*")))] + \
        [name + end for name in WRITTEN for end in ENDS] + \
        [os.path.relpath(p, game) for p in sorted(glob.glob(os.path.join(glob.escape(game), "rando", "test_*.txt")))]
    for rel in tops:
        path, parts, good = os.path.join(game, rel), rel.split("/"), True
        for n in range(1, len(parts) + 1):   # (a link here is the player's own, such as mods/ on another drive: followed, and said)
            at = "/".join(parts[:n])
            if os.path.islink(os.path.join(game, at)):
                target = os.path.realpath(os.path.join(game, at))
                if not os.path.exists(target) or inside(place, target) or inside(target, os.path.realpath(place)) or \
                        inside(os.path.realpath(game), target):
                    problems[at], good = "it is a link that can't be followed (to %s)" % target, False
                    break
                links[at] = target
        if not good or not os.path.lexists(path):
            continue
        try:
            if os.path.isdir(path):
                walk(rel)
            elif os.path.isfile(path):
                note(rel, os.stat(path))
            else:
                problems[rel] = "it isn't a file or a folder"
        except OSError as e:
            problems[rel] = e.strerror or str(e)
    return Look(files, dirs, links, problems)


def inside(path, top):
    """whether path is top, or in it"""
    path, top = os.path.realpath(path), os.path.realpath(top)
    return path == top or path.startswith(top.rstrip("/") + "/")


# ---- one that is made ----
def read(top):
    """a backup's list: {"step", "id", "whole"...}, its files {path: (sha, size)} and its folders. ValueError: it isn't whole"""
    with open(os.path.join(top, LIST), encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        text = f.read()
    lines = text.split("\n")
    if lines[0] != FIRST or len(lines) < 3 or lines[-1] != "" or lines[-2] != "end %d" % (len(lines) - 2):
        raise ValueError("its list isn't whole")
    about, files, dirs = {}, {}, []
    for line in lines[1:-2]:
        word, _, rest = line.partition(" ")
        if word == "file":
            sha, size, rel = rest.split(" ", 2)
            files[rel] = (sha, int(size))
        elif word == "dir":
            dirs.append(rest)
        elif word not in ("link", "missing"):
            about[word] = rest
    return about, files, dirs


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _sha(f)


def _sha(f):   # (Python 3.10)
    found = hashlib.sha256()
    for data in iter(lambda: f.read(1 << 20), b""):
        found.update(data)
    return found.hexdigest()


def check(top, full=False):
    """what its list says about it, when each listed file is there with its size (full: and its SHA-256). Else ValueError or OSError"""
    about, files, _ = read(top)
    for rel, (digest, size) in files.items():
        path = os.path.join(top, short(rel))
        if os.lstat(path).st_size != size or full and sha(path) != digest:
            raise ValueError("%s isn't as it was" % rel)
    return about


def numbered(place):
    try:
        return sorted((n for n in os.listdir(place) if n.isascii() and n.isdigit()), key=int)
    except (FileNotFoundError, NotADirectoryError):   # (a file there is told when one is made)
        return []


def elsewhere(game):
    """[(step, id, folder)] of the backups in folders the player chose"""
    if not os.path.isdir(root(game)):
        return []
    rows = [line.split("|", 2) for line in play.read_lines(os.path.join(root(game), "elsewhere.txt"))]
    return [tuple(r) for r in rows if len(r) == 3]


def found(game):
    """"whole", "incomplete" (the player chose to go on with one) or None: the backup there is for this step"""
    best = None
    for top, wanted in [(os.path.join(root(game), n), None) for n in numbered(root(game))] + \
            [(folder, i) for step, i, folder in elsewhere(game) if step == str(STEP)]:
        try:
            about = check(top)
        except (OSError, ValueError):
            continue
        if about.get("step") != str(STEP) or (wanted is not None and about.get("id") != wanted):
            continue
        if about.get("whole") == "yes":
            return "whole"
        best = "incomplete"
    return best


def earlier(game):
    """whether there was one for this step, as far as can be told: one of its step, or one that can't be read"""
    for n in numbered(root(game)):
        try:
            if read(os.path.join(root(game), n))[0].get("step") == str(STEP):
                return True
        except (OSError, ValueError):
            return True
    return any(step == str(STEP) for step, _, _ in elsewhere(game))


def put_back(top, to):
    """a backup's files in a new folder, each checked, where they were in the game's. Never over anything. (A restore by hand
    does the same: how to restore.txt)"""
    about, files, dirs = read(top)
    os.mkdir(to)
    for rel in dirs:
        os.makedirs(os.path.join(to, rel), exist_ok=True)
    for rel, (digest, _) in files.items():
        path = os.path.join(to, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copy2(os.path.join(top, short(rel)), path)
        if sha(path) != digest:
            raise ValueError("%s isn't as it was" % rel)
    return about


HOW = """How to restore this backup

Restore all of it together, never one save alone: a save, its seed, its Tracker record and its settings belong together.
Anything you did after this backup was made isn't in it. If backup.txt says "whole no", it also lists what is missing: ask for help first.

1. Close the game, its menu or launcher and the Tracker. Let your file manager show hidden files: some names below start with a dot.
2. Don't delete anything. Make a new folder called "before restore" BESIDE the game folder, never in it (what is put in its mods folder
   is loaded by the game). From the game folder, move each of these that is there into it, keeping the folders they are in (so
   user/save_rando goes to before restore/user/save_rando). A * is any letters. Move each .txt and .ini file's leftovers too: the same
   name with .part, .new, .back, .hosnew, .wnew or .wold after it.
%s
3. Copy these folders out of this backup into the game folder, each to the place and name on the right. Some may not be there:
%s
   o  ->  straight into the game folder
   For o, copy what is in it, not the folder itself. Its user, mods and rando folders join the ones that are there.
4. Keep "before restore". Start the game from its menu or launcher, as you always do.

If anything is unclear, stop, keep everything as it is, and ask for help: %s
""" % ("\n".join("    - " + rel for rel in TREES + ["user/willow_stage*"] + WRITTEN + ["rando/test_*.txt"]),
       "\n".join("   %s  ->  %s" % area for area in AREAS), play.HELP)


# ---- making one ----
def mark_of(game):
    return UNFINISHED + "\n" + os.path.realpath(game) + "\n"


def clear(game, part):
    """our own unfinished one of this game taken away, its mark last: what a stop leaves here can still be told. Anything else
    there is an error, and stays"""
    if not os.path.lexists(part):
        return
    mark = os.path.join(part, MARK)
    ours = not os.path.islink(part) and os.path.isdir(part) and not os.path.islink(mark)
    if ours:
        names = set(os.listdir(part))
        with open(mark, encoding="utf-8", errors="surrogateescape") if MARK in names else open(os.devnull) as f:
            text = f.read()
        ours = text == mark_of(game) or (names <= {MARK} and mark_of(game).startswith(text))   # (stopped as it was begun)
    if not ours:
        raise Failed("There is something else in the backup's place: %s. Move it, or choose another folder." % part)
    for name in sorted(names - {MARK}):
        path = os.path.join(part, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    if MARK in names:
        os.remove(mark)
    os.rmdir(part)


def room(seen, files, home):
    """the room the files need: each in whole blocks, a little more, and (in the game's folder) what the next Play needs"""
    size = sum((seen.files[rel][0] + 4095) // 4096 * 4096 for rel in files) + 4096 * len(seen.dirs) + 400 * len(files)
    seeds = collections.Counter()
    for rel in files:
        if rel.startswith(BIG):
            parts = rel.split("/")
            seeds["/".join(parts[:4 if parts[0] == "user" else 2])] += seen.files[rel][0]
    return size + size // 20 + (64 << 20) + (2 * max(seeds.values(), default=0) if home else 0)


class Reader:
    """a file that is hashed as it is read"""
    def __init__(self, f, name):
        self.f, self.name, self.hash = f, name, hashlib.sha256()

    def read(self, size=-1):
        data = self.f.read(size)
        self.hash.update(data)
        return data


def said(e):
    return (e.strerror or str(e)) if isinstance(e, OSError) else str(e)


def copy(game, part, rel, was):
    """the file copied, and read again: its SHA-256. None: it changed meanwhile. An error in reading it is ("unread", why)"""
    source, to = os.path.join(game, rel), os.path.join(part, short(rel))
    try:
        f = open(source, "rb")
    except OSError as e:
        return "unread", said(e)
    with f:
        def now():
            s = os.fstat(f.fileno())
            return s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino, s.st_dev
        if now() != was:
            return None
        reader = Reader(f, source)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        with open(to, "wb") as out:
            try:
                shutil.copyfileobj(reader, out, 1 << 20)
            except OSError as e:
                if e.errno in (errno.EIO, errno.EACCES, errno.EPERM):   # (the source's, most often. Either way it isn't copied)
                    out.close()
                    os.remove(to)
                    return "unread", said(e)
                raise
        if now() != was:
            return None
    os.utime(to, ns=(was[1], was[1]))
    if sha(to) != reader.hash.hexdigest():
        raise Failed("The copy of %s isn't the same when it is read again. The drive may have a fault." % rel)
    return reader.hash.hexdigest()


def make(game, place, closed, partial=False):
    """a backup made in place (its backups/ or the same in a folder the player chose): its folder and its ID. partial: what can't
    be read, and the seeds when there is no room for them, are left out and listed"""
    def asked():
        try:
            closed()
        except Exception as e:
            raise Meanwhile() from e
    part, home = os.path.join(place, "n"), os.path.realpath(place) == os.path.realpath(root(game))
    asked()
    rows, top = elsewhere(game), None
    try:
        for folder in (place, root(game)):
            if os.path.lexists(folder) and not os.path.isdir(folder):
                raise Failed("There is a file where the backups go: %s. Move or rename it, then try again." % folder)
        clear(game, part)
        for _ in range(3):
            changed = None
            seen = look(game, place)
            missing, files = dict(seen.problems), sorted(seen.files)
            if missing and not partial:
                name = sorted(missing)[0]
                raise Failed("%s can't be copied: %s.%s" % (name, missing[name], " (And %d more.)" % (len(missing) - 1) if len(missing) > 1 else ""))
            above = place
            while not os.path.isdir(above):
                above = os.path.dirname(above)
            free, need = shutil.disk_usage(above).free, room(seen, files, home)
            if free < need and partial:
                for rel in [rel for rel in files if rel.startswith(BIG)]:
                    missing[rel] = "there was no room for it"
                files = [rel for rel in files if rel not in missing]
                need = room(seen, files, False) - (60 << 20)
            if free < need:
                raise Failed("It needs about %d MB, and %s has %d MB free." % ((need >> 20) + 1, place, free >> 20))
            os.makedirs(place, exist_ok=True)
            os.mkdir(part)
            with open(os.path.join(part, MARK), "w", encoding="utf-8", errors="surrogateescape") as f:
                f.write(mark_of(game))
            # (the empty ones too: a change of save cut short can't be undone without them. Not those of seeds that are left out)
            for rel in sorted(seen.dirs) if not missing else ():
                os.makedirs(os.path.join(part, short(rel)), exist_ok=True)
            digests = {}
            for n, rel in enumerate(files):
                if n % 500 == 0:
                    asked()
                digest = copy(game, part, rel, seen.files[rel])
                if digest is None:
                    changed = rel
                    break
                if isinstance(digest, tuple):
                    if not partial:
                        raise Failed("%s can't be read: %s." % (rel, digest[1]))
                    missing[rel] = digest[1]
                else:
                    digests[rel] = digest
            if not changed:
                again = look(game, place)
                if again == seen:
                    break
                changed = next(iter(sorted(k for k in set(seen.files) | set(again.files) if seen.files.get(k) != again.files.get(k))), "a folder")
            clear(game, part)
        else:
            raise Failed("%s changed while it was copied, three times. Close the game, and any program that could be using its files." % changed)
        identity = uuid.uuid4().hex
        lines = [FIRST, "step %d" % STEP, "id " + identity, "made " + time.strftime("%Y-%m-%d %H:%M:%S"), "of " + os.path.realpath(game),
                 "whole " + ("no" if missing else "yes")]
        lines += ["state a change of save was cut short before this"] if os.path.lexists(play.switching(game)) else []
        lines += ["link %s|%s" % link for link in sorted(seen.links.items())]
        lines += ["missing %s|%s" % (rel, why.replace("\n", " ")) for rel, why in sorted(missing.items())]
        lines += ["dir " + rel for rel in sorted(seen.dirs)]
        lines += ["file %s %d %s" % (digests[rel], seen.files[rel][0], rel) for rel in sorted(digests)]
        for name, text in (("how to restore.txt", HOW), (LIST, "\n".join(lines + ["end %d" % len(lines), ""]))):
            if name == LIST:   # (all it names is on the drive before it is)
                sync_tree(part)
            with open(os.path.join(part, name), "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
        check(part)
        asked()
        top = os.path.join(place, "%02d" % (max([int(n) for n in numbered(place)], default=0) + 1))
        play.sync(part)
        if not home:   # (first: it counts only with the backup there, and one that isn't written down would be made again and again)
            os.makedirs(root(game), exist_ok=True)
            play.write_lines(os.path.join(root(game), "elsewhere.txt"),
                             ["|".join(row) for row in rows] + ["%d|%s|%s" % (STEP, identity, top)])
        os.rename(part, top)
        play.sync(place)
        try:
            os.remove(os.path.join(top, MARK))
        except OSError:
            pass
        return top, identity
    except (OSError, ValueError, shutil.Error) as e:
        undo(game, part)
        unsay(game, rows, top)
        raise Failed(said(e)) from e
    except BaseException:
        undo(game, part)
        unsay(game, rows, top)
        raise


def unsay(game, rows, top):
    """where one was to be, taken back when it isn't there"""
    try:
        if top and not os.path.lexists(top) and elsewhere(game) != rows:
            play.write_lines(os.path.join(root(game), "elsewhere.txt"), ["|".join(row) for row in rows])
    except OSError:
        pass


def undo(game, part):
    try:
        clear(game, part)
        if not os.listdir(os.path.dirname(part)):
            os.rmdir(os.path.dirname(part))
    except (OSError, Failed):
        pass


def ensure(game, ask, pick, say, closed, notice=lambda text: None, page=None):
    """Whether this version may go on to change things: there is a whole backup for its STEP (made here when there is none), or the
    player chose to go on with an incomplete one. Nothing else is changed. ask: willow_play.py choose; pick(): a folder, or None;
    say(text); closed(): raises when the game is open, and that error is this one's too. notice(text): said as it begins (the
    owner's 629 MB took 8 s), never waited for. page(): opens the page of releases, where a newer version can put right what stops the
    backup (the menu's own way to it comes after this). It changes nothing, and is no try"""
    if found(game):
        return True
    was, home = earlier(game), root(game)
    place, other, failed = home, None, set()
    try:
        notice("Making a backup of your saves, seeds, Tracker records and settings, before this version first changes them. It is made "
               "once for this version, and can take a while. The menu or game opens when it is ready.")
    except OSError:
        pass

    def made(where, partial=False):
        try:
            return make(game, where, closed, partial)
        except Meanwhile as e:
            raise e.__cause__
    while True:
        try:
            made(place)
            if was:
                say("The backup made before is gone or damaged, so a new one was made. It has everything as things are now, not as it "
                    "was then. The old one was left as it is.")
            return True
        except Failed as e:
            why = str(e)
            failed.add("home" if place == home else "other")
        while True:
            away = [folder for step, _, folder in elsewhere(game) if step == str(STEP)]
            text = "Before this version of %s first changes your saves, seeds, Tracker records or settings, it makes a backup of them. " \
                   "It couldn't, so nothing was changed and the game wasn't started:\n\n%s\n\nYou can put it right and try again, or choose " \
                   "another folder, such as one on another drive." % (play.NAME, why)
            if away:
                text += "\n\nThe one made before was in:\n%s\nIf that drive isn't connected, connect it, then choose Try again." % away[-1]
            choices = [("again", "Try again"), ("folder", "Put the backup in another folder")] + \
                ([("page", "Open the download page (a newer version may help)")] if page else [])
            if failed == {"home", "other"}:
                text += "\n\nOr go on with an incomplete backup. It holds every save, record and setting that can be read, and " \
                        "lists what is missing. What is missing from it can't be restored if something goes wrong."
                choices.append(("without", "Go on with an incomplete backup (not recommended)"))
            answer = ask("The backup could not be made", text, choices + [("close", "Close")])
            if answer == "again":
                if found(game):
                    return True
                break
            if answer == "page":
                try:
                    page()
                except OSError as e:
                    why = "The download page couldn't be opened (%s). It is at:\nhttps://github.com/zoider10-cmd/WillowWoods/releases\n\nWhat " \
                          "stopped the backup: %s" % (said(e), why)
                continue
            if answer == "folder":
                folder = pick()
                if not folder:
                    continue
                if inside(folder, game) or not os.path.isdir(folder):
                    why = "%s can't be used: choose another folder, outside the game's." % folder
                    continue
                place = other = os.path.join(folder, "Willow Woods backups")
                break
            if answer == "without":
                for where in (home, other):
                    try:
                        made(where, True)
                        return True
                    except Failed as e:
                        why = str(e)
                continue
            return False
