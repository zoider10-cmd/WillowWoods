"""A change of save, written down before it begins (willow_menu.py switch). All that has to be copied or written is made first. What is
left is only moves, each on one drive: so nothing needs room once it has begun, nor does undoing it.

user/willow_switching.txt is there from before the first move until after the last, and nothing is played or changed
meanwhile. It lists every move in order, with what is moved: a file's SHA-256, or a folder's (each file's path and SHA-256 in
it). For each point between two moves, that says what must be in every place the plan names, and what must not. When
the places are as exactly one point says, that is where it stopped: at the end it was done, else it can be undone, the last
move first. An undo that is cut short is at an earlier point of the same plan. Anything else is never guessed at:
a place that changed (the game was played in between), a plan that isn't whole, or the mark of a version before this.
launcher/Launcher.cs is to read and write the same plan. Python's standard library."""
import collections
import hashlib
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_play as play  # noqa: E402  (same folder; python -I leaves it off the path)

FIRST = "willow-switch 1"
EMPTY = "dir " + hashlib.sha256().hexdigest()
NEW, OLD = ".wnew", ".wold"   # (a file's next text, ready beside it, and its last one)
TOPS = ("user", "mods", "rando")

Plan = collections.namedtuple("Plan", "about moves")   # (about: {"from", "to"}; moves: [(source, target, what is moved)])


class NotProved(Exception):
    """the places aren't as one point of the plan says: where it stopped can't be told"""


def sha(path):
    found = hashlib.sha256()
    with open(path, "rb") as f:
        for data in iter(lambda: f.read(1 << 20), b""):
            found.update(data)
    return found.hexdigest()


def what(path):
    """what is there: None, or a file's, a folder's or a link's SHA-256 (where a link leads is never looked at: only its words)"""
    if not os.path.lexists(path):
        return None
    if os.path.islink(path):
        return "link " + hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    if os.path.isfile(path):
        return "file " + sha(path)
    files = []

    def failed(error):
        raise error
    for at, dirs, names in os.walk(path, onerror=failed):   # (it follows no link)
        files += [os.path.join(at, name) for name in names + [d for d in dirs if os.path.islink(os.path.join(at, d))]]
    found = hashlib.sha256()
    for rel, file in sorted((os.path.relpath(f, path).encode("utf-8", "surrogateescape"), f) for f in files):
        found.update(rel + b"\0" + (what(file)[5:] if os.path.islink(file) else sha(file)).encode() + b"\n")
    return "dir " + found.hexdigest()


def places(plan, point, game=None):
    """{each place the plan names: what must be there (None: nothing)} once its first `point` moves are made. None: two
    things in one place, so it is no plan"""
    found = {rel: None for move in plan.moves for rel in move[:2]}
    for n, (source, target, moved) in enumerate(plan.moves):
        rel = target if n < point else source
        if found[rel] is not None:
            return None
        found[rel] = moved
    return found


def where(game, plan):
    """how many of its moves are made, when every place is as just one point of it says. Else NotProved"""
    try:
        now = {rel: what(os.path.join(game, rel)) for rel in places(plan, 0)}
    except OSError as e:
        raise NotProved("a file can't be read: %s" % e) from e
    points = [n for n in range(len(plan.moves) + 1) if places(plan, n) == now]
    if len(points) != 1:
        raise NotProved("something was changed since")
    return points[0]


def safe(rel):
    """whether it is a place in the game's folder that a change of save can use"""
    parts = rel.split("/")
    return not set(parts) & {"", ".", ".."} and "\\" not in rel and ":" not in rel and \
        (parts[0] in TOPS and len(parts) > 1 or parts[0] in (play.OPTIONS, play.OPTIONS + NEW, play.OPTIONS + OLD) and len(parts) == 1)


def checked(plan):
    """the plan, when it is one: places of the game's alone, and no two of its points the same. Else ValueError"""
    points = [places(plan, n) for n in range(len(plan.moves) + 1)]
    if not plan.moves or not all(safe(rel) for move in plan.moves for rel in move[:2]) or None in points or \
            any(a == b for n, a in enumerate(points) for b in points[:n]) or \
            not all(moved.startswith(("file ", "dir ", "link ")) for _, _, moved in plan.moves):
        raise ValueError("it isn't a plan")
    return plan


def write(game, about, moves):
    """the plan of these moves ([(source, target)], paths of the game's), whole and on the drive before it is used"""
    moves = [(os.path.relpath(a, game), os.path.relpath(b, game)) for a, b in moves]
    if any(c in rel for move in moves for rel in move for c in "|\r\n"):
        raise ValueError("a name can't be written in the plan")
    plan = checked(Plan(dict(about), [(a, b, str(what(os.path.join(game, a)))) for a, b in moves]))
    if where(game, plan) != 0:
        raise ValueError("it would not begin at its beginning")
    lines = [FIRST] + ["%s=%s" % pair for pair in sorted(about.items())] + ["move %s|%s|%s" % move for move in plan.moves]
    play.write_lines(play.switching(game), lines + ["end %d" % len(lines)])
    play.sync(os.path.dirname(play.switching(game)))
    return plan


def read(game):
    """the plan there is. ValueError: it isn't whole, or is an older version's mark"""
    with open(play.switching(game), encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        lines = f.read().split("\n")
    if lines[0] != FIRST or len(lines) < 3 or lines[-1] != "" or lines[-2] != "end %d" % (len(lines) - 2):
        raise ValueError("what was written down isn't whole, or an older version wrote it")
    about, moves = {}, []
    for line in lines[1:-2]:
        if line.startswith("move "):
            move = tuple(line[5:].split("|"))
            if len(move) != 3:
                raise ValueError("it isn't a plan")
            moves.append(move)
        else:
            key, _, value = line.partition("=")
            about[key] = value
    return checked(Plan(about, moves))


def move(game, source, target):
    source, target = os.path.join(game, source), os.path.join(game, target)
    if os.path.lexists(target):   # (a rename would go over a file)
        raise FileExistsError("%s is there" % target)
    os.rename(source, target)


def run(game, plan, closed):
    """its moves made. closed() is asked before each: when that raises, it stops there. Any other error too: undo it"""
    for source, target, _ in plan.moves:
        closed()
        move(game, source, target)
    finish(game, plan)


def undo(game, plan, closed):
    """its moves undone, the last first. NotProved: nothing was moved"""
    point = where(game, plan)
    for source, target, _ in reversed(plan.moves[:point]):
        closed()
        move(game, target, source)
    finish(game, plan)


def settle(game, plan, closed):
    """one whose last move was made, finished. NotProved: it wasn't"""
    if where(game, plan) != len(plan.moves):
        raise NotProved("it wasn't done")
    closed()
    finish(game, plan)


def finish(game, plan):
    """the plan taken away, once its moves are on the drive, and then what it needed"""
    for folder in sorted({os.path.dirname(os.path.join(game, rel)) for m in plan.moves for rel in m[:2]}):
        if os.path.isdir(folder):
            play.sync(folder)
    os.remove(play.switching(game))
    try:
        play.sync(os.path.dirname(play.switching(game)))
        clear(game, plan)
    except OSError:   # (it takes room, and the next change of save takes it away)
        pass


def clear(game, plan):
    """what a change that is over leaves: its copies, old texts, and the seed that was played (it was protected first)"""
    for m in plan.moves:
        for rel in m[:2]:
            path = os.path.join(game, rel)
            if rel.endswith((NEW, OLD)) and os.path.isfile(path):
                os.remove(path)
            elif rel in ("mods/.n", "mods/.s") and os.path.isdir(path):
                play.take_away(path, play.swap_names(game, play.seed_mod(game))[2])
    if os.path.isdir(play.stage(game)):
        shutil.rmtree(play.stage(game))


def said(game, why):
    return "Changing the save was cut short, so nothing is changed or started: the saves may be in the wrong places. It can't be " \
           "put right by itself: %s.\n\nKeep the game folder as it is, with all its saves, and ask for help:\n%s\n\nWhat was being " \
           "done is in:\n%s" % (why, play.HELP, play.switching(game))


def recover(game, ask, tell, closed, backup):
    """Whether the change of save that was cut short is over: one that was done is finished, and any other is undone after
    asking, when that is proved. backup(): whether there is one of things as they are, made before anything is moved"""
    try:
        plan = read(game)
        done = where(game, plan) == len(plan.moves)
        if not backup():
            return False
        if done:
            settle(game, plan, closed)
            return True
        name = plan.about.get("from", "?")
        if ask("Changing the save was cut short",
               "Changing from \"%s\" to \"%s\" was cut short. Every file was checked, and it can be undone: \"%s\" is then the save "
               "played, with its progress, Tracker record, seed and settings, as before.\n\nUntil it is undone, nothing is changed "
               "or started." % (name, plan.about.get("to", "?"), name),
               [("undo", "Undo it (recommended)"), ("no", "Don't change anything")]) != "undo":
            return False
        closed()
        undo(game, plan, closed)
        return True
    except (ValueError, NotProved) as e:
        tell(said(game, str(e)))
        return False
