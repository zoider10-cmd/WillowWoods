"""Willow Woods' Play on Linux: what launcher/Launcher.cs does when Play is pressed, without a window of its own. Its
questions are asked with kdialog or zenity. Python's standard library; the seed tool also needs zstandard.

    python3 -I builder/linux/willow_play.py <game folder>             the seed, the colours, then the game
    python3 -I builder/linux/willow_play.py <game folder> --prepare   the seed and the colours only

In order, as the launcher does (StartGame, RunRandomizer, RunCosmetics, SaveSlots):
  1. A randomizer save with progress, last played on another seed (SaveSlots.SeedDiffers): asked which to play on, its own
     seed (offered first) or the settings now. No answer, or no way to ask: nothing is changed and the game is not started.
  2. rando/rando_seed.py --if-changed, with the randomizer on. What it said is kept in rando/last_run.txt. If it fails: asked
     whether to start the game anyway. Where a save with progress keeps its seed (all but "the settings now" in 1), the
     seed written again must have every item, door and boss where the kept one has them, or the kept one is put back with
     its settings (update_seed).
  3. The seed is kept as that save's (user/save_slots/seeds), in the same files as on Windows. Not when step 2 failed: the
     seed there may then not be the one the settings say.
  4. rando/rando_cosmetics.py --if-changed (rando/last_cosmetics.txt).
  5. The game, on the folder's own user/ and settings: HOS_OPTIONS_FILE is <game folder>/hookshot_options.ini, the file the
     seed tool reads, so a change in the game's menu reaches the next seed. (With --user alone, the game
     keeps its settings in user/, which the seed tool does not read. Started with neither, it uses the same two as here.)
"""
import contextlib
import ctypes
import errno
import fcntl
import filecmp
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_ap  # noqa: E402  (same folder; python -I leaves it off the path)
import willow_ids  # noqa: E402

NAME = "Willow Woods"
WINDOWS_NEED = "Python, PyGObject, GTK 4 and libadwaita 1.5 or newer, from your system's packages (on Ubuntu, Mint and Debian: " \
               "python3-gi, gir1.2-gtk-4.0 and gir1.2-adw-1; Ubuntu 22.04's and Debian 12's libadwaita are too old)"
HELP = "https://github.com/zoider10-cmd/WillowWoods/issues"
OPTIONS = "hookshot_options.ini"
RANDO = "save_rando"
SLOTS = "save_slots"
LOCK = None   # (main's, while it is held: the seed tool gets it too, so it stays held if this is killed while that runs)
# (a stamp's words for settings that move no item, on its first line in older seeds: tools/rando/rando_seed.py QOL_STAMP)
QOL_WORDS = re.compile(r" intro skipped| talks skipped| rupees \d+| skulltulas by day| scrubs cheap")
# (Launcher.cs SaveSlots.NoItemKeys: the settings that move no item. tests/test_willow_play.py checks the two agree)
NO_ITEM_KEYS = frozenset((
    "rando_skip_intro", "rando_skip_cutscenes", "rando_start_rupees", "rando_skulltulas_day", "rando_hints",
    "rando_water_gate", "rando_ageless", "rando_ageless_items", "rando_ageless_tunics", "rando_chest_size",
    "rando_bridge_medallions", "rando_ammo_pickups", "rando_rupee_fill", "rando_ganon_bridge", "rando_infinite_ammo",
    "rando_epona_song", "rando_castle_guards", "rando_free_scarecrow", "rando_any_fish", "rando_skull_kid_fast",
    "rando_skip_tower", "rando_archery_wins", "rando_fast_push", "rando_soil_bottle", "rando_gerudo_guards",
    "rando_house_hints", "rando_fast_crawl", "rando_low_health"))
# (two of those do move items where doors or bosses are shuffled (Launcher.cs DoorsRead, bug 165): the seed tool
#  reads them to choose what is behind each door (rando_seed.py: a.ageless & 2 and & 4 at entrance_mixed, child_pool and the
#  boss shuffle). Seen 2026-11-28 with all three on: Either age's items changed alone, 813 of the spoiler's 1,052 lines
#  changed; none did for any other of NO_ITEM_KEYS but the hints' own)
DOOR_KEYS = ("rando_entrances", "rando_entrances_mix", "rando_boss_shuffle")
DOORS_READ = frozenset(("rando_ageless_items", "rando_ageless_tunics"))
BAD_NAME_CHARS = frozenset('"<>|:*?\\/')   # (Windows' own: the names are shared with its launcher's files)


# (in a folder while it isn't a whole game: nx2/make_game.py's UPDATE_MARK, willow_install.py's MARK)
# (the way to finish has to stay true in later versions, which may have begun the update)
# (an install first: its second try can go over a program of its own first one, and make both marks)
CUT_SHORT = ((".willow-install", "install", "To finish it, open the Willow Woods app and choose to install, then that folder. If it "
                                            "opens another game's menu, \"Choose another game or install\" is there."),
             (".willow-update", "update", "To finish it, run the update again with the version of Willow Woods that started it."))


# ---- the files ----

def cut_short(game):
    """why this folder can't be opened: an update or install of it didn't finish. None when it can"""
    for mark, what, finish in CUT_SHORT:
        if os.path.lexists(os.path.join(game, mark)):
            return "The %s of the game in %s didn't finish, so it can't be opened yet: some of its files may be old and some " \
                   "new, or missing. Keep the folder as it is, with its saves.\n\nIf it is " \
                   "running now, wait until it ends. %s" % (what, game, finish)
    return None

def read_lines(path):
    """a text file's lines without their ends; [] when it is not there (any other error is the caller's)"""
    try:
        with open(path, encoding="utf-8-sig", errors="surrogateescape", newline=None) as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


def write_lines(path, lines):
    """the file written whole beside itself, then put in its place"""
    part = path + ".part"
    with open(part, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        f.writelines(line + "\n" for line in lines)
        f.flush()
        os.fsync(f.fileno())
    os.replace(part, path)


class NotNow(OSError):
    """nothing more is changed: the game is open, or an update of it has begun"""


def check_closed(game):
    """NotNow when the game is open or can't be changed now. Asked after each question and right before each change. One
    opened between this and the change isn't seen"""
    exe, problem = game_exe(game), cut_short(game)
    if problem:
        raise NotNow(problem)
    if exe and running(exe):
        raise NotNow("%s is open, so nothing more was changed. Close it, then try again." % NAME)


def stage(game):
    """where a change of save keeps what it needs to undo it (never a seed: it can be on another drive than mods/)"""
    return os.path.join(game, "user", "willow_stage")


def switching(game):
    """there only while willow_menu.py changes the save played"""
    return os.path.join(game, "user", "willow_switching.txt")


def remove_tree(path):
    """a folder taken away; a link to one, the link alone"""
    if os.path.islink(path):
        os.remove(path)
    else:
        shutil.rmtree(path)


def same_tree(a, b):
    """whether two folders hold the same files, each with the same bytes"""
    def files(top):
        return {os.path.relpath(os.path.join(at, name), top) for at, _, names in os.walk(top) for name in names}
    try:
        names = files(a)
        return names == files(b) and all(filecmp.cmp(os.path.join(a, n), os.path.join(b, n), shallow=False) for n in sorted(names))
    except OSError:
        return False


def sync(path):
    """a file or a folder put on the drive. Some drives can't do that to a folder, which is no error (rando_seed.py's sync_folder)"""
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError as e:
        if not os.path.isdir(path) or e.errno not in (errno.EINVAL, errno.ENOTSUP, errno.EBADF):
            raise
    finally:
        os.close(fd)


def sync_drive(path):
    """everything written to that path's drive, put on it. False: it can't be done so here (it isn't Linux's C library's)"""
    try:
        call = ctypes.CDLL(None, use_errno=True).syncfs
    except (OSError, AttributeError):
        return False
    fd = os.open(path, os.O_RDONLY)
    try:
        if call(fd) == 0:
            return True
        error = ctypes.get_errno()
    finally:
        os.close(fd)
    if error in (errno.ENOSYS, errno.EINVAL, errno.EPERM):
        return False
    raise OSError(error, os.strerror(error), path)


def sync_tree(top):
    """a folder put on the drive. Not file by file where that can be helped: a real seed's 343 files took 3 to 6 s so, and
    0.1 s at once"""
    if not sync_drive(top):
        sync_files(top)


def sync_files(top):
    for at, _, names in os.walk(top):
        for path in [os.path.join(at, name) for name in names] + [at]:
            sync(path)


def copy_tree(source, new):
    """new made a copy of source, read again to check it, and safely on the drive"""
    shutil.copytree(source, new)
    if not same_tree(source, new):
        raise OSError("The copy of %s isn't the same as it, so it isn't used." % source)
    sync_tree(new)


def take_away(path, gone):
    """a seed's folder that is safe elsewhere taken away, under a name that says so first: half of one is never set aside"""
    if os.path.lexists(gone):
        remove_tree(gone)
    os.rename(path, gone)
    remove_tree(gone)


def swap_names(game, target):
    """where target's new copy is made, where the old one waits, and where that is then taken away: on target's own drive, in
    places no save's name can be (until 2026-11-30 a kept one waited as X.old, which can be a save's own name). In mods/, they start with a dot: the game loads every other folder there as a mod (host/mods.c)"""
    folder = os.path.dirname(target)
    if target == seed_mod(game):
        return tuple(os.path.join(folder, name) for name in (".n", ".o", ".d"))
    slots = os.path.join(game, "user", SLOTS)
    return os.path.join(slots, ".n"), os.path.join(slots, ".o", os.path.basename(target)), os.path.join(slots, ".d")


def is_save(game, name):
    """whether anything says that there is a save of that name: the list, its saves that wait, or its seed's settings"""
    slots = os.path.join(game, "user", SLOTS)
    names = [line.split("|")[-1].strip() for line in read_lines(os.path.join(slots, RANDO + ".txt"))]
    for folder, ends in (("seeds", (".txt", ".txt.was")), (RANDO, ("", ".collected.txt"))):
        at = os.path.join(slots, folder)
        there = {n.lower() for n in os.listdir(at)} if os.path.isdir(at) else ()
        if any((name + end).lower() in there for end in ends):
            return True
    return name.lower() in [n.lower() for n in names]


def new_seeds_old(game, files):
    """where the launcher's New seed lets a save's old kept files wait while it writes the new settings. A stop or a held file
    can leave them there beside settings that aren't theirs, so they are the save's only when they fit those (seed_find)"""
    return os.path.join(game, "user", SLOTS, ".g", os.path.basename(files))


def old_left(game, target):
    """where an old one that a stop left can be: where it waits now, and for a kept one, X.old, when that is no save's"""
    old = swap_names(game, target)[1]
    if target != seed_mod(game) and not is_save(game, os.path.basename(target) + ".old"):
        return [old, target + ".old"]
    return [old]


def replace_tree(game, source, target, then=None):
    """target made a copy of source (None: taken away). The copy is whole before the old one goes. then() is run with the new
    one in place; when that or anything before it fails, the old one comes back. An old one that a stop left is never lost"""
    (new, old, gone), lefts = swap_names(game, target), old_left(game, target)
    for left in lefts:
        if not os.path.lexists(target) and os.path.isdir(left):   # (a run stopped between the two renames below)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.rename(left, target)
        if os.path.lexists(left):
            protect(game, left, "It was left by a change that was stopped.", half=True)
    for left in (new, gone):   # (ours: a copy that isn't finished, and one that was replaced or is kept elsewhere)
        if os.path.lexists(left):
            remove_tree(left)
    for left in lefts:
        if os.path.lexists(left):
            take_away(left, gone)
    had = placed = False
    try:
        if source is not None:
            for folder in (os.path.dirname(target), os.path.dirname(new)):
                os.makedirs(folder, exist_ok=True)
            copy_tree(source, new)
        os.makedirs(os.path.dirname(old), exist_ok=True)
        check_closed(game)
        if os.path.isdir(target):
            os.rename(target, old)
            had = True
        if source is not None:
            os.rename(new, target)
            placed = True
        if then:
            then()
    except BaseException:
        if placed:
            os.rename(target, new)
        if had:
            os.rename(old, target)
        shutil.rmtree(new, ignore_errors=True)   # (it takes room, on a drive that may be full)
        raise
    if had:
        with contextlib.suppress(OSError):
            sync(os.path.dirname(target))
            os.rename(old, gone)
            remove_tree(gone)


# ---- seeds set aside ----
def aside_root(game):
    """the seeds set aside, numbered: each with its settings and why. Nothing here ever takes one away"""
    return os.path.join(game, "user", "willow_seeds_set_aside")


def kept_copies(game):
    """every seed kept for a save, and every one set aside"""
    for root in (os.path.join(game, "user", SLOTS, "seeds"), aside_root(game)):
        for name in sorted(os.listdir(root)) if os.path.isdir(root) else ():
            if root == aside_root(game):
                if name.isdigit():
                    yield os.path.join(root, name, "seed")
            elif os.path.isfile(os.path.join(root, name + ".txt")):
                yield os.path.join(root, name)


def must_read(files):
    """an error when a seed's list or stamp is there but can't be read: it may be whole (seed_whole says not, then)"""
    for name in ("rando_manifest.txt", "rando_stamp.txt"):
        path = os.path.join(files, name)
        if not os.path.isdir(path):
            with contextlib.suppress(FileNotFoundError, NotADirectoryError), open(path, "rb") as f:
                f.read()


def protect(game, files, why, lines=None, half=False):
    """The seed in files copied aside, when it is whole (half: whatever is there) and no kept or set aside one is the very
    same. The folder that holds such a copy, None when there is nothing to protect. An error: it isn't safe, so it must stay"""
    if not half and not seed_whole(files):
        must_read(files)
        if not seed_whole(files):   # (again: it may be that it couldn't be read the first time alone)
            return None
    if half and not any(names for _, _, names in os.walk(files)):
        must_read(files)   # (os.walk finds nothing in a folder that can't be opened)
        return None
    for copy in kept_copies(game):
        if os.path.realpath(copy) != os.path.realpath(files) and same_tree(files, copy):
            return copy
    root = aside_root(game)
    check_closed(game)
    os.makedirs(root, exist_ok=True)
    part = os.path.join(root, ".n")
    if os.path.lexists(part):   # (ours, from a run that was stopped: never finished)
        remove_tree(part)
    try:
        copy_tree(files, os.path.join(part, "seed"))
        write_lines(os.path.join(part, "settings.txt"), seed_lines(game) if lines is None else lines)
        write_lines(os.path.join(part, "why.txt"), [why, "It was in: " + os.path.relpath(files, game)])
        there = os.path.join(root, "%04d" % (max([int(n) for n in os.listdir(root) if n.isdigit()], default=0) + 1))
        os.rename(part, there)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    sync(root)
    return os.path.join(there, "seed")


# ---- the settings ----
def options_file(game):
    return os.path.join(game, OPTIONS)


def seed_line(line):
    return line.startswith("rando_") and not line.startswith("rando_on=")


def seed_lines(game):
    return [line.strip() for line in read_lines(options_file(game)) if seed_line(line)]


def rando_on(game):
    on = False
    for line in read_lines(options_file(game)):
        key, eq, value = line.partition("=")
        if eq and key.strip() == "rando_on":
            on = value.strip() not in ("", "0")
    return on


def cosmetics_on(game):
    for line in read_lines(os.path.join(game, "hookshot_cosmetics.ini")):
        key, eq, value = line.partition("=")
        if eq and key.strip().startswith("cosmetic_") and value.strip() not in ("", "0"):
            return True
    return False


# ---- the saves and their seeds (Launcher.cs SaveSlots) ----
def clean(name):
    n = "".join(c for c in name if c >= " " and c not in BAD_NAME_CHARS).strip().rstrip(". ")
    return n[:80].rstrip(". ")


def current_save(game):
    """the save being played: the list's first line, "Save 1" with no list"""
    lines = read_lines(os.path.join(game, "user", SLOTS, RANDO + ".txt"))
    return (clean(lines[0]) if lines else "") or "Save 1"


def save_is_empty(game):
    """whether the save being played holds nothing: no file in user/save_rando"""
    return not any(files for _, _, files in os.walk(os.path.join(game, "user", RANDO)))


def save_waits(game, name):
    """the folder where the save being played also waits with files, as one that isn't; None: there is none. v0.1.10's change
    of save could be cut short so, with no mark"""
    root = os.path.join(game, "user", SLOTS, RANDO)
    for there in sorted(os.listdir(root)) if os.path.isdir(root) else ():
        if there.lower() == name.lower() and any(files for _, _, files in os.walk(os.path.join(root, there))):
            return os.path.join(root, there)
    return None


def seed_kept(game, name):
    """where the save's kept seed goes: its settings' file and its files' folder, <name>.txt and <name>. A file of the same
    name in other letters' cases is that one, as on Windows"""
    root = os.path.join(game, "user", SLOTS, "seeds")
    try:
        for there in sorted(os.listdir(root)):
            if there.lower() == (name + ".txt").lower():
                name = there[:-4]
                break
    except FileNotFoundError:
        pass
    return os.path.join(root, name + ".txt"), os.path.join(root, name)


def seed_find(game, name):
    """where the two are now. A stopped change can have left them under another name: the files (replace_tree), and the
    settings beside files that are still theirs (seed_keep). Nothing is moved: only looking never changes a file"""
    text, files = seed_kept(game, name)
    if not os.path.lexists(files):
        files = next((left for left in old_left(game, files) if os.path.isdir(left)), files)
    waits = new_seeds_old(game, files)
    if not os.path.lexists(files) and os.path.isfile(text) and seed_ok(waits, read_lines(text)):
        files = waits
    if not os.path.lexists(text) and os.path.isfile(text + ".was") and seed_ok(files, read_lines(text + ".was")):
        text += ".was"
    return text, files


def seed_settle(game, name):
    """the two put back under their own names, before they are changed or used"""
    now, (text, files) = seed_find(game, name), seed_kept(game, name)
    if now != (text, files):
        check_closed(game)
    if now[1] != files:
        os.makedirs(os.path.dirname(files), exist_ok=True)
        os.rename(now[1], files)
    if now[0] != text:
        os.replace(now[0], text)
    return text, files


def live_find(game):
    """where the seed there is, is now: a swap that was stopped can have left it under the name it waits in (replace_tree)"""
    mod = seed_mod(game)
    old = swap_names(game, mod)[1]
    return old if not os.path.lexists(mod) and os.path.isdir(old) else mod


def live_settle(game):
    """it put back under its own name, before it is changed or used"""
    now, mod = live_find(game), seed_mod(game)
    if now != mod:
        check_closed(game)
        os.rename(now, mod)
    return mod


def chests_on(lines):
    return values(lines).get("rando_chests", "0") != "0"


def rightly_none(files, lines):
    """whether there is rightly no seed: the settings were read, and say that Chests are off"""
    return values(lines).get("rando_chests") == "0" and not os.path.lexists(files)


def seed_state(game, name):
    """the save's kept seed: "whole", "none" (rightly), "not made" (a new save's) or "damaged" (all else)"""
    text, files = seed_find(game, name)
    lines = read_lines(text)
    if os.path.isfile(text) and seed_ok(files, lines):
        return "whole"
    if rightly_none(files, lines):
        return "none"
    if values(lines) and chests_on(lines) and not os.path.lexists(files) and \
            current_save(game).lower() == name.lower() and save_is_empty(game):
        return "not made"
    return "damaged"


def seed_changes_unasked(game):
    """whether the seed there is, is whole but not the settings' own: made again, its items move. It can be what the save was
    played on ("Start the game anyway", once the tool had failed)"""
    lines = seed_lines(game)
    return bool(seed_whole(live_find(game))) and not (seed_ok(live_find(game), lines) and chests_on(lines))


def seed_bad(game):
    """whether the seed there is, isn't whole: a file is missing or empty, or its tool didn't finish it. False with none"""
    return os.path.isdir(live_find(game)) and not seed_whole(live_find(game))


def seed_whole(files):
    """the first line of a seed's stamp when its files are all there (its stamp, its list, and each file on that), else \"\" """
    try:
        listed = [line for line in read_lines(os.path.join(files, "rando_manifest.txt")) if line.strip()]
        if not listed or not all(os.path.getsize(os.path.join(files, rel.strip())) for rel in listed):
            return ""
        return "".join(read_lines(os.path.join(files, "rando_stamp.txt"))[:1])
    except (OSError, ValueError):
        return ""


def stamp_says(stamp, word, default=None):
    found = re.search(r"\b%s (-?\d+)\b" % word, stamp)
    return int(found.group(1)) if found else default


def stamp_settings(stamp):
    """a stamp's first line without its placement and the settings that move no item"""
    return re.sub(r"^placement \d+ ", "", QOL_WORDS.sub("", stamp)).strip()


def seed_ok(files, lines):
    """whether a seed is whole, and is the one of these settings: its number and its Chests (with those off, there is none). An
    older launcher's copies could stop part way, or have another seed's settings"""
    stamp, was = seed_whole(files), values(lines)
    try:
        chests = int(was.get("rando_chests", "0"))
        return stamp_says(stamp, "seed") == int(was.get("rando_seed", "0")) and stamp_says(stamp, "chests", chests) == chests
    except ValueError:
        return False


def seed_repair(game, name):
    """Whether the save's kept seed is whole, its files taken from the seed there is when they aren't and that is surely the same
    one: its number, Chests and Dungeon keys are the kept settings', the stamp is the same when the copy still has one, and the
    copy's own list is there, with no item, door or boss elsewhere. With no list it can't be told. The kept settings stay"""
    text, files = seed_find(game, name)
    lines, mod = read_lines(text), live_find(game)
    if seed_ok(files, lines):
        return True
    stamp, was = seed_whole(mod), values(lines)
    try:
        same = seed_ok(mod, lines) and all(stamp_says(stamp, word, int(was.get(key, "0"))) == int(was.get(key, "0"))
                                           for word, key in (("chests", "rando_chests"), ("keys", "rando_keys")))
        own = "".join(read_lines(os.path.join(files, "rando_stamp.txt"))[:1])
    except (OSError, ValueError):
        return False
    if not os.path.isfile(text) or not same or (own.strip() and QOL_WORDS.sub("", own).strip() != QOL_WORDS.sub("", stamp).strip()) or \
            items_of(files) is None or items_moved(files, mod):
        return False
    replace_tree(game, live_settle(game), seed_settle(game, name)[1])
    return True


def seed_mod(game):
    return os.path.join(game, "mods", "rando-seed")


def values(lines):
    found = {}
    for line in lines:
        line = line.strip()
        key, eq, value = line.partition("=")
        if eq and seed_line(line):
            found[key.strip()] = value.strip()
    return found


def no_item_keys(*settings):
    """the settings that move no item, with each of these settings ({key: its value}: a seed's, and what it would become)"""
    doors = any(str(v.get(key, "0")) != "0" for v in settings for key in DOOR_KEYS)
    if not doors:
        return NO_ITEM_KEYS
    # (Either age's swords move none, but an old file's 2 there is the items too)
    old = any(str(v.get("rando_ageless", "0")) == "2" for v in settings)
    return NO_ITEM_KEYS - DOORS_READ - ({"rando_ageless"} if old else set())


def seed_changes(game, name):
    """what differs between the save's seed and the settings now, [(key, was, now)]; settings that move no item left out.
    A line one side leaves out is 0, as the seed tool reads it"""
    was, now = values(read_lines(seed_find(game, name)[0])), values(seed_lines(game))
    free = no_item_keys(was, now)
    return [(key, was.get(key, "0"), now.get(key, "0")) for key in sorted(set(was) | set(now))
            if key not in free and was.get(key, "0") != now.get(key, "0")]


def seed_differs(game, name):
    return os.path.isfile(seed_find(game, name)[0]) and bool(seed_changes(game, name))


def seed_keep(game, name, chosen=False):
    """the seed there is now kept as that save's: it is the one it is played on from now. Only a whole one of these settings,
    or rightly none. A whole one whose place it takes is set aside first, unless the player chose that (chosen) or its items
    are where they were. Its files and its settings are two steps: other settings wait under another name meanwhile, so one cut
    short between them leaves a save with no seed of its own, which takes the one there is (update_seed), never one with
    another's settings"""
    mod, lines = live_settle(game), seed_lines(game)
    none = rightly_none(mod, lines)
    if not none and not seed_ok(mod, lines):
        return
    check_closed(game)
    text, files = seed_settle(game, name)
    os.makedirs(os.path.dirname(text), exist_ok=True)
    aside = text + ".was"
    if os.path.isfile(text) and (not os.path.lexists(files) if none else same_tree(mod, files)):
        if read_lines(text) != lines:   # (its files are the very same: the settings alone, which are written whole)
            write_lines(text, lines)
        return
    if none:   # (nothing takes its place, so a whole one is safe first)
        protect(game, files, "Chests were turned off for \"%s\"." % name, read_lines(text))
    elif not chosen and (items_of(files) is None or items_moved(files, mod)):
        protect(game, files, "Another seed was made for \"%s\"." % name, read_lines(text))
    if os.path.isfile(text) and read_lines(text) != lines:
        os.replace(text, aside)
        try:
            replace_tree(game, None if none else mod, files)
        except (OSError, shutil.Error):   # (the files are as they were: so are the settings)
            os.replace(aside, text)
            raise
    else:
        replace_tree(game, None if none else mod, files)
    write_lines(text, lines)
    if os.path.isfile(aside):
        os.remove(aside)


def seed_in(game, name):
    """that save's seed made the one there is: its files in mods/rando-seed, its settings in the options file. Both or
    neither. The seed there was, is the caller's to protect first"""
    text, files = seed_settle(game, name)
    lines = options_with(game, read_lines(text))
    replace_tree(game, files if os.path.isdir(files) else None, seed_mod(game), lambda: write_lines(options_file(game), lines))


def options_with(game, kept):
    """the options file's lines, with a seed's settings in place of the ones there"""
    kept = [line.strip() for line in kept if line.strip()]
    lines = read_lines(options_file(game))
    at = next((i for i, line in enumerate(lines) if seed_line(line)), None)
    lines = [line for line in lines if not seed_line(line)]
    if at is None or at > len(lines):
        at = next((i for i, line in enumerate(lines) if line.startswith(("options_version=", "pad_"))), len(lines))
    return lines[:at] + kept + lines[at:]


def seed_own(game, name):
    """The save's own seed put back, as its player chose. None, or why not: then nothing was changed"""
    if seed_state(game, name) not in ("whole", "none") and not seed_repair(game, name):
        return "The copy kept of the seed of \"%s\" is damaged or missing, and the seed there is now can't be used to repair it. So " \
               "nothing was changed or started.\n\nYour progress is safe. To try making its own seed again, use Choose save to change " \
               "to another save (with no other, New seed makes one), then back to this one with Choose save, and choose Play. " \
               "It asks before it makes the seed again, as items can still move. If you aren't sure, keep the game folder as it is and ask for help:\n%s" % (name, HELP)
    protect(game, live_settle(game), "The own seed of \"%s\" was put back in its place." % name)
    seed_in(game, name)
    return None


def say_change(key, was, now):
    """a changed setting in the Randomizer page's words; its number when the table can't be read"""
    try:
        (label, before), (_, after) = willow_ids.words(key, was), willow_ids.words(key, now)
    except (OSError, ValueError):
        label, before, after = key, was, now
    return "- %s: %s -> %s" % (label, before, after)


def items_of(files):
    """what each check of a seed gives, {the check: its item}, by its checks.txt: a check is its actor's hash, else its area,
    name and place. Not the spoiler's words, which a newer version may say otherwise. None with no such list"""
    found = {}
    for line in read_lines(os.path.join(files, "checks.txt")):
        f = line.split("|")
        if not line.startswith("#") and len(f) >= 8:
            found[f[6] if f[6] not in ("", "-") else "|".join((f[2], f[1], f[4]))] = f[7]
    return found or None


def doors_of(files, name):
    """what is behind each door (entrances.txt), or which boss is in each room (boss_doors.txt)"""
    return {tuple(line.split("|")[:2]) for line in read_lines(os.path.join(files, name)) if line.strip()}


def items_moved(before, after):
    """whether a seed's items, doors or bosses are not where another's are. A check only one of them lists says nothing (a
    newer version's list is longer), but with fewer than half of before's in both, they can't be the same seed"""
    was, now = items_of(before), items_of(after)
    if was is None:   # (nothing to compare with: as before there was this check)
        return False
    both = set(was) & set(now or {})
    return len(both) * 2 < len(was) or any(was[check] != now[check] for check in both) or \
        any(doors_of(before, name) != doors_of(after, name) for name in ("entrances.txt", "boss_doors.txt"))


def guard_seed(game, name, own):
    """Before the seed tool, which takes the seed there is away before it writes the new one: that seed kept as the save's
    (own), when it has none, or copied aside. The folder of a whole copy of it, else None. An error: the tool must not run"""
    mod, (text, files) = live_settle(game), seed_settle(game, name)
    (_, old, gone) = swap_names(game, mod)
    if os.path.lexists(old):   # (beside the one there is: once the tool takes that away, it would be taken for it)
        protect(game, old, "It was left by a change that was stopped.", half=True)
        check_closed(game)
        take_away(old, gone)
    ok = os.path.isfile(text) and seed_ok(files, read_lines(text))
    if own and not ok and seed_ok(mod, seed_lines(game)):
        if not os.path.isfile(text) or (items_of(files) is not None and not items_moved(files, mod)):
            if os.path.isfile(text) and not seed_repair(game, name):
                return protect(game, mod, "It was about to be made again, for \"%s\"." % name)
            seed_keep(game, name)
    # (half a seed has the last list of its items. With no stamp or no list it can be a player's, or a whole old one)
    loose = any(not os.path.isfile(os.path.join(mod, n)) for n in ("rando_stamp.txt", "rando_manifest.txt"))
    return protect(game, mod, "It was about to be made again, for \"%s\"." % name, half=seed_bad(game) and (loose or not ok))


def update_seed(game, name, tool, before):
    """(what went wrong with the seed tool or None, whether the save's own seed was put back, or None when its items moved and
    there was no whole one to put back): its seed written again by the tool, kept only with everything where it was. The tool keeps it so itself since 2026-11-28 (rando_seed.py make, bug
    166); this is for what it does not know of. launcher/Launcher.cs ItemsMoved is the same. before: what guard_seed gave. What
    the tool made and isn't used isn't set aside: some seeds are made and put back at each Play"""
    mine = seed_ok(seed_mod(game), seed_lines(game))   # (guard_seed put it under its own name)
    text, files = seed_kept(game, name)
    stamp = seed_whole(seed_mod(game))
    check_closed(game)
    problem = tool(game, "rando_seed.py", "rando-seed", True, "last_run.txt")
    check_closed(game)
    bad = not seed_whole(seed_mod(game)) and chests_on(seed_lines(game))
    moved = "Making the seed of \"%s\" again moved its items. The copy kept for this save isn't whole, so it can't be put back." % name
    # (no settings: keeping it was cut short, and the seed there is, is the save's: seed_keep)
    if not os.path.isfile(text):
        return problem, False
    if seed_ok(files, read_lines(text)):
        listed = items_of(files) is not None
        if bad or (listed and (problem or items_moved(files, seed_mod(game)))):
            seed_in(game, name)
            return problem, True
        # (a copy with no list can't say whether its items moved: the seed there was before the tool can, and comes back)
        if listed or not (mine and before and items_of(before) is not None and (problem or items_moved(before, seed_mod(game)))):
            return problem, False
    # (half a seed, or another's, never replaces the one there is. But the one there was before the tool can come back)
    if mine and before and (bad or problem or items_moved(before, seed_mod(game))):
        if not bad and problem is None and stamp_settings(stamp) != stamp_settings(seed_whole(seed_mod(game))):
            return moved, None   # (it was made with other settings, so it isn't surely this save's)
        again = problem is None and not bad
        replace_tree(game, before, seed_mod(game))
        if again:   # (the tool made the very same settings' seed: surely this save's, so it is kept, and not put back each time)
            seed_keep(game, name)
        return problem, True
    if problem is None and not bad and items_of(files) is not None and items_moved(files, seed_mod(game)):
        return moved, None
    return problem, False


# ---- questions ----
def choose(title, text, choices, which=shutil.which, run=subprocess.run):
    """the tag of the choice made, of [(tag, words)], the first marked; None: closed, cancelled, or no way to ask. The answer
    is what the dialog prints, never its exit code alone: one that fails to open can exit as a button does"""
    if which("kdialog"):
        command = ["kdialog", "--title", title, "--default", choices[0][1], "--menu", text, "--"]
        for tag, words in choices:
            command += [tag, words]
    elif which("zenity"):
        # (a list's text is read as markup after C's escapes, whatever --no-markup says: one & or < made all of it blank)
        for letter, shown in (("\\", "\\\\"), ("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
            text = text.replace(letter, shown)
        command = ["zenity", "--list", "--title=" + title, "--text=" + text, "--hide-header", "--width=620",
                   "--height=420", "--column=tag", "--column=words", "--hide-column=1", "--print-column=1", "--"]
        for tag, words in choices:
            command += [tag, words]
    else:
        print("%s: %s\n(neither kdialog nor zenity is here to ask with)" % (title, text), file=sys.stderr)
        return None
    try:
        done = run(command, stdout=subprocess.PIPE, text=True)
    except OSError as e:
        print("%s: the question could not be asked: %s" % (title, e), file=sys.stderr)
        return None
    answer = done.stdout.strip()
    return answer if done.returncode == 0 and answer in [tag for tag, _ in choices] else None


def notice(text):
    """a notice that waits for nothing"""
    try:
        if shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "--app-name=" + NAME, NAME, text],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def choose_folder(which=shutil.which, run=subprocess.run):
    """a folder the player chose, or None"""
    title = "A folder for the backup"
    if which("kdialog"):
        command = ["kdialog", "--title", title, "--getexistingdirectory", os.path.expanduser("~")]
    elif which("zenity"):
        command = ["zenity", "--file-selection", "--directory", "--title=" + title]
    else:
        return None
    try:
        done = run(command, stdout=subprocess.PIPE, text=True, errors="surrogateescape")
    except OSError as e:
        print("%s: it could not be asked: %s" % (title, e), file=sys.stderr)
        return None
    folder = done.stdout.rstrip("\n")
    return folder if done.returncode == 0 and os.path.isabs(folder) else None


def open_releases():
    """Willow Woods' own page of releases, in the browser. OSError: it could not be opened"""
    import willow_update
    if not willow_update.open_all():
        raise OSError("the browser could not be opened")


def tell(text, which=shutil.which, run=subprocess.run):
    print(text, file=sys.stderr)
    try:
        if which("kdialog"):
            run(["kdialog", "--title", NAME, "--error", text])
        elif which("zenity"):
            run(["zenity", "--error", "--title=" + NAME, "--no-markup", "--text=" + text])
    except OSError:
        pass


def ask_seed(name, changes, ask=choose):
    """"own", "new" or None (cancelled)"""
    shown = [say_change(*change) for change in changes[:15]]
    if len(changes) > 15:
        shown.append("- and %d more" % (len(changes) - 15))
    return ask("This save was played on another seed",
               '"%s" was last played with other randomizer settings. These changes move items, so its chests and rewards '
               "would not hold what they held when you played it (before -> now):\n\n%s\n\n"
               "Its own seed: the save plays exactly as before, and the randomizer settings go back to that save's.\n"
               "The new settings: the save keeps its progress, but items move, and places you already checked may now hold "
               "something else. The new seed then replaces the one kept for this save." % (name, "\n".join(shown)),
               [("own", "Play on its own seed (recommended)"), ("new", "Play with the new settings")])


# ---- the seed and the colours ----
def run_tool(game, script, mod, on, log, run=subprocess.run):
    """Launcher.cs RunAtPlay: None when the tool did its work or has none, else what went wrong"""
    path, romfs = os.path.join(game, "rando", script), os.path.join(game, "romfs")
    if not os.path.isfile(path) or not os.path.isdir(romfs):
        return None
    if not on and not os.path.isdir(os.path.join(game, "mods", mod)):
        return None
    try:
        done = run([sys.executable, "-I", path, romfs, "--if-changed"], cwd=game, stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", pass_fds=() if LOCK is None else (LOCK,))
        said, failed = done.stdout, done.returncode != 0
    except OSError as e:
        said, failed = str(e), True
    try:
        with open(os.path.join(game, "rando", log), "w", encoding="utf-8") as f:
            f.write(said)
    except OSError as e:
        print("%s was not written: %s" % (log, e), file=sys.stderr)
    return (said.strip()[-900:] or "it stopped without saying why") if failed else None


def wait_tool(game, run=subprocess.run):
    """rando_seed.py --wait: a seed tool still running (a menu closed by force leaves it) has ended before Play copies the seed
    there is. It reads and writes nothing; what it says or a failure changes nothing here, as before there was a wait"""
    path, romfs = os.path.join(game, "rando", "rando_seed.py"), os.path.join(game, "romfs")
    if not os.path.isfile(path) or not os.path.isdir(romfs):
        return
    try:
        run([sys.executable, "-I", path, romfs, "--wait"], cwd=game, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", pass_fds=() if LOCK is None else (LOCK,))
    except OSError:
        pass


def anyway(title, problem, ask):
    return ask(title, problem + "\n\nStart the game anyway?",
               [("no", "Don't start the game (recommended)"), ("yes", "Start the game anyway")]) == "yes"


def keeping(name, act, ask):
    """(whether act() could copy the save's seed, what it gave), tried again as often as the player wants. Not: the game is not
    to be started"""
    while True:
        try:
            return True, act()
        except NotNow:
            raise
        except (OSError, shutil.Error) as e:
            if ask("The seed could not be kept",
                   "The seed of \"%s\" could not be copied to keep it safe, so the game was not started:\n%s\n\nThe drive may be full. "
                   "Make some room on it, then try again." % (name, e),
                   [("again", "Try again"), ("no", "Don't start the game")]) != "again":
                return False, None


def prepare(game, ask=choose, tool=run_tool, wait=wait_tool):
    """the seed and the colours, as Play makes them. False: the game is not to be started"""
    asked = ask

    def ask(*question):   # (a question can stay open long)
        answer = asked(*question)
        check_closed(game)
        return answer
    if rando_on(game):
        wait(game)   # (before the seed is looked at or copied: an earlier tool may still be writing it)
        name, own, chosen = current_save(game), not save_is_empty(game), False
        twice = save_waits(game, name)
        if twice:
            tell("Saves named \"%s\" are in two places, so nothing was changed or started. Changing the save was probably cut short "
                 "in an older version, and the files can't say which belong together:\n\n%s\n%s\n\nKeep both folders, and the rest of the "
                 "game folder, as they are, and ask for help:\n%s" % (name, twice, os.path.join(game, "user", RANDO), HELP))
            return False
        if own and seed_differs(game, name):
            answer = ask_seed(name, seed_changes(game, name), ask)
            if answer == "own":
                problem = seed_own(game, name)
                if problem:
                    tell(problem)
                    return False
            elif answer != "new":
                return False
            own, chosen = answer == "own", answer == "new"
        none = not os.path.isdir(live_find(game)) and chests_on(seed_lines(game))
        if own and (none or seed_bad(game)) and seed_state(game, name) not in ("whole", "none"):
            if ask("This save's seed isn't finished",
                   "The randomizer seed of \"%s\" was cut short or damaged, or is gone, and there is no whole copy of it. It has to be made "
                   "again. Its items can move: places you already checked may hold something else. What is left of it is set "
                   "aside first." % name,
                   [("no", "Don't change it or start the game"), ("yes", "Make the seed again")]) != "yes":
                return False
        elif own and seed_changes_unasked(game) and seed_state(game, name) not in ("whole", "none"):
            if ask("This save's seed will change",
                   "The randomizer seed there is now wasn't made with the settings there are now, and \"%s\" has no whole copy of its own. "
                   "Making the seed for these settings can move its items: places you already checked may hold something "
                   "else. The seed there is now is set aside first." % name,
                   [("no", "Don't change it or start the game"), ("yes", "Make the seed for these settings")]) != "yes":
                return False
        safe, before = keeping(name, lambda: guard_seed(game, name, own), ask)
        if not safe:
            return False
        if own:
            problem, put_back = update_seed(game, name, tool, before)
        else:
            check_closed(game)
            problem, put_back = tool(game, "rando_seed.py", "rando-seed", True, "last_run.txt"), False
            check_closed(game)
        if problem is None and put_back:
            if ask("The save's own seed was put back",
                   "The seed of \"%s\" was made again, but it wasn't whole or its items would have moved, so it was not kept. The "
                   "save's own seed and settings were put back, as they were when you last played it. Any randomizer setting "
                   "changed since is undone." % name,
                   [("yes", "Play with the save's own seed and settings"), ("no", "Don't start the game")]) != "yes":
                return False
        elif seed_bad(game):   # (also when the tool says all is well)
            tell("The randomizer seed could not be made, and the one there is not finished, so the game was not started: your "
                 "items would be moved when it is made again. Choose Play to try again.\n\n" + (problem or ""))
            return False
        elif problem is None:
            if not keeping(name, lambda: seed_keep(game, name, chosen), ask)[0]:
                return False
        elif put_back is None:
            if not anyway("Your items have moved", problem, ask):
                if before and seed_whole(before):   # (what there was before: else the next Play takes the one that moved for its own)
                    replace_tree(game, before, seed_mod(game))
                return False
            # (kept, as it is what it is played on from now: else this is asked each time, and another save's takes its place)
            if not keeping(name, lambda: seed_keep(game, name), ask)[0]:
                return False
        elif willow_ap.settings_changed(problem):   # (an Archipelago game's settings changed: it can't be played so; Launcher.cs says the same)
            tell(willow_ap.SETTINGS_WORDS)
            return False
        elif not anyway("The randomizer seed could not be made", problem, ask):
            return False
    check_closed(game)
    problem = tool(game, "rando_cosmetics.py", "cosmetics", cosmetics_on(game), "last_cosmetics.txt")
    return problem is None or anyway("The cosmetic colours could not be written", problem, ask)


# ---- the game ----
def game_exe(game):
    for path in (os.path.join(game, "bin", "hookshot"), os.path.join(game, "hookshot")):
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def running(exe, proc="/proc"):
    """whether that game runs already (a build that replaced its file leaves the old one's name with " (deleted)")"""
    real = os.path.realpath(exe)
    for pid in os.listdir(proc):
        if pid.isdigit():
            try:
                if os.readlink(os.path.join(proc, pid, "exe")) in (real, real + " (deleted)"):
                    return True
            except OSError:
                pass
    return False


def game_env(game, environ):
    """builder/linux/hookshot-launch's environment, with this folder's settings and the game's own update check off"""
    env = {k: v for k, v in environ.items()
           if not k.startswith(("HOOKSHOT_", "PYTHON")) and k not in ("APPDIR", "APPIMAGE", "ARGV0", "OWD", "LD_LIBRARY_PATH")}
    env.update(HOOKSHOT_NO_UPDATE_CHECK="1", HOS_MASTER_QUEST="0", HOS_OPTIONS_FILE=options_file(game))
    return env


def main(argv, before=None):
    """before(game): asked first (willow_menu.py's menu), False not to start"""
    import willow_backup, willow_plan   # noqa: E401  (they use this file's)
    args = [a for a in argv if a != "--prepare"]
    if len(args) != 1:
        print(__doc__)
        return 2
    game = os.path.realpath(args[0])
    problem = cut_short(game)   # (first: nothing is made or changed in such a folder)
    if problem:
        tell(problem)
        return 1
    exe = game_exe(game)
    if not exe or not os.path.isfile(os.path.join(game, "image.bin")):
        tell("No built game to start in %s." % game)
        return 1
    global LOCK
    lock = None
    try:
        os.makedirs(os.path.join(game, "user"), exist_ok=True)
        # (held until the game ends, which inherits it: a second Play never writes a seed under a game or another Play)
        lock = os.open(os.path.join(game, "user", "willow_play.lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o644)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            tell("%s is already running or getting ready to start, or this game is being built or updated. Wait until that ends." % NAME)
            return 1
        LOCK = lock
        problem = cut_short(game)   # (a build may have been stopped just before the lock was this one's)
        if problem:
            tell(problem)
            return 1
        if running(exe):
            tell("%s is already running." % NAME)
            return 1

        def closed():
            check_closed(game)

        def backup():   # (before anything is changed, the menu's own changes too)
            return willow_backup.ensure(game, choose, choose_folder, tell, closed, notice, open_releases)
        if os.path.lexists(switching(game)) and not willow_plan.recover(game, choose, tell, closed, backup):
            return 1
        if not backup():
            return 1
        if before and not before(game):
            return 0
        if not prepare(game):
            return 1
        if "--prepare" in argv:
            return 0
        problem = cut_short(game)   # (an update may have begun since)
        if problem:
            tell(problem)
            return 1
        os.set_inheritable(lock, True)
        os.chdir(game)
        sys.stdout.flush()
        sys.stderr.flush()
        os.execve(exe, [exe, "--user", os.path.join(game, "user")], game_env(game, os.environ))
    except (OSError, shutil.Error, UnicodeError) as e:
        tell("%s could not start:\n\n%s" % (NAME, e))
    finally:   # (not started: the folder can be opened again, also by this process. A start never comes here)
        LOCK = None
        if lock is not None:
            os.close(lock)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
