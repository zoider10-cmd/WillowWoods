"""What the Willow Woods client reads from a game folder and writes to it, without Archipelago (the client, client.py,
and the checks, tests/test_ap_mailbox.py, both use it).

Read from the game folder:
- mods/rando-seed/rando_stamp.txt: its first line is the seed's settings; a seed built from an Archipelago game ends
  it with " archipelago <seed>-<10 of the game file's sha256>" (rando_seed.py ap_mark): the room's seed it is of.
- mods/rando-seed/archipelago_checks.txt (rando_seed.py AP_CHECKS): each Tracker line's check by its Archipelago id.
- rando/collected.txt, the game's record (host/hos_main.c oot_tracker_save): "seed <the stamp's first line>", then a
  Tracker line's number for each check collected ("<n>", or "<n>:<progress>" for a pot). The record of another seed
  is not this one's: nothing counts from it.
- rando/ap_save.txt, the game's word on the save being played: "seed <the room's seed> ok" when it was begun with this
  room's seed, "... other" when not (save_ok). Nothing is sent without "ok".
- rando/ap_goal.txt, the game's word that Ganon was beaten in a save of this room: "seed <the room's seed> ganon"
  (ganon_beaten); the goal of a seed that is no Triforce Hunt.
- mods/rando-seed/triforce.txt (Triforce Hunt): "<pieces required> <pieces in the seed>"; with checks.txt, whose
  eighth field is the item a check gives, the pieces found are counted as the game counts them (hos_oot_triforce).

Written: rando/ap_inbox.txt, the mailbox: every item the room has sent this player, in the room's order, written whole
each time (a new file put in place: the game never reads half of one). The game gives the ones past the count its save
keeps, one at a time (host/hos_main.c oot_ap_mailbox):
    # <a line of words>
    seed <the room's seed> <the slot's name>
    <n>|<the game's item, or "-": none known>|<who sent it>|<its name in Archipelago>
"""
import os

STAMP = "mods/rando-seed/rando_stamp.txt"
CHECKS = "mods/rando-seed/checks.txt"
TABLE = "mods/rando-seed/archipelago_checks.txt"
TRIFORCE = "mods/rando-seed/triforce.txt"
RECORD = "rando/collected.txt"
INBOX = "rando/ap_inbox.txt"
SAVE = "rando/ap_save.txt"
GOAL = "rando/ap_goal.txt"
PIECE = "Item_TriforcePiece"
LOCATION_BITS = 52   # (logic.LOCATION_BITS: a check's id is its hash's low bits)


def _lines(game, tail):
    """a file's lines without their ends, or None when it cannot be read"""
    try:
        with open(os.path.join(game, tail), encoding="utf-8") as f:
            return f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return None


def stamp(game):
    """the seed's stamp's first line, or None"""
    lines = _lines(game, STAMP)
    return lines[0].strip() if lines else None


def room_seed(first):
    """the Archipelago room's seed a stamp's first line is of, or None for a plain seed"""
    words = (first or "").split()
    if "archipelago" not in words:
        return None
    mark = words[words.index("archipelago") + 1:]
    return mark[0].rsplit("-", 1)[0] if mark else None


def table(game):
    """{Tracker line number: the check's Archipelago id}, or None without the table (not a seed of an Archipelago game)"""
    lines = _lines(game, TABLE)
    if lines is None:
        return None
    out = {}
    for line in lines:
        if line.startswith("#") or "|" not in line:
            continue
        n, h = line.split("|", 1)
        if h.strip() != "-":
            out[int(n)] = int(h, 16) & ((1 << LOCATION_BITS) - 1)
    return out


def save_ok(game, room):
    """whether the game says the save being played was begun with this room's seed (rando/ap_save.txt, "seed <the room's
    seed> ok": host/hos_main.c oot_ap_guard). Not there, another room's or "other": False, and nothing is to be sent: a
    save of another seed has the Tracker mark what that save found, and a check sent cannot be taken back"""
    lines = _lines(game, SAVE)
    return bool(lines) and lines[0].split() == ["seed", str(room), "ok"]


def ganon_beaten(game, room):
    """whether the game says Ganon was beaten in a save of this room (rando/ap_goal.txt, "seed <the room's seed> ganon":
    host/hos_main.c oot_ap_goal, written only for a save begun with the room's seed)"""
    lines = _lines(game, GOAL)
    return bool(lines) and lines[0].split() == ["seed", str(room), "ganon"]


def collected(game, first):
    """the Tracker line numbers the record has collected, or None when the record is of another seed or not there.
    Whole lines only: the game writes the record again in place (host/hos_main.c oot_tracker_save), every line with its
    end, and a read in the middle of that saw a last line cut short ("12" of a "123"): a check sent that wasn't found"""
    try:
        with open(os.path.join(game, RECORD), encoding="utf-8", newline="") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return None
    lines = text.splitlines()
    if lines and not text.endswith(("\n", "\r")):
        lines.pop()   # (being written: read again next time)
    if not lines or lines[0].strip() != "seed " + (first or ""):
        return None
    out = set()
    for line in lines[1:]:
        n = line.split(":", 1)[0].strip()
        if n.isdigit():
            out.add(int(n))
    return out


def pieces(game, done, sent=0):
    """(the Triforce Pieces Link has, how many win) of a Triforce Hunt seed: those of the checks found (done: collected())
    and those other worlds sent (`sent`: the game gives the mailbox's and counts them too); None for another goal"""
    need = _lines(game, TRIFORCE)
    checks = _lines(game, CHECKS)
    if not need or checks is None:
        return None
    rows = [line.split("|") for line in checks if not line.startswith("#")]
    have = sum(1 for n in done if n < len(rows) and len(rows[n]) > 7 and rows[n][7] == PIECE)
    return have + sent, int(need[0].split()[0])


def inbox_lines(seed, slot, items):
    """the mailbox's lines; items: [(the game's item or None, who sent it, its name)] in the room's order"""
    clean = lambda s: str(s).replace("|", "/").replace("\n", " ")
    return (["# Items the Archipelago room sent (the Willow Woods client): <n>|<the game's item>|<who sent it>|<its name>",
             "seed %s %s" % (clean(seed), clean(slot))] +
            ["%d|%s|%s|%s" % (n, item or "-", clean(sender), clean(name)) for n, (item, sender, name) in enumerate(items)])


def write_inbox(game, seed, slot, items):
    """the mailbox written whole (a new file put in its place); 1 when it changed, 0 when it was so already"""
    text = "\n".join(inbox_lines(seed, slot, items)) + "\n"
    path = os.path.join(game, INBOX)
    if _lines(game, INBOX) == text.splitlines():
        return 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".new", path)
    return 1
