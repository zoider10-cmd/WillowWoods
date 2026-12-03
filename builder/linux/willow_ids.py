"""The randomizer's settings table and its seed IDs, for Willow Woods' menu on Linux. The table is read from
gpu/vk/oot_rando.h itself (so there is no third copy to keep in step); the IDs are made and read as its oot_rando_id and
oot_rando_from_id do (launcher/Launcher.cs RandoId is the same in C#). tests/test_willow_menu.py compares them with the
header compiled. Python's standard library only."""
import os
import re

HEADER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "gpu", "vk", "oot_rando.h")
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CHECK = 8
SEED_MAX = 0x7fffffff
# (an ID's forms, the shortest first: its bits, the settings it holds, its version)
FORMS = ((75, 16, 1), (100, 28, 2), (125, 41, 3), (150, 53, 4), (175, 66, 5))
LENGTHS = "15, 20, 25, 30 or 35 characters"
_rows = None


class BadID(ValueError):
    pass


def read_rows(text):
    """[(key, label, what it does, [choices])] of OOT_RANDO_SETTINGS, in its order (a setting's place is its place in an ID)"""
    start = text.index("#define OOT_RANDO_SETTINGS(X)")
    lines = []
    for line in text[start:].split("\n"):   # (the macro: its first line and each one after a line that ends in \\)
        lines.append(line.rstrip().rstrip("\\"))
        if not line.rstrip().endswith("\\"):
            break
    body = "\n".join(lines[1:])
    rows, args, depth = [], None, 0
    for token in re.finditer(r'"(?:[^"\\]|\\.)*"|/\*.*?\*/|\bX\(|[(),]', body, re.S):
        t = token.group()
        if t == "X(" and args is None:
            args, depth = [""], 1
        elif args is None or t.startswith("/*"):
            continue
        elif t.startswith('"'):   # (two strings side by side are one)
            args[-1] += t[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        elif t == "," and depth == 1:
            args.append("")
        elif t in ("(", "X("):
            depth += 1
        elif t == ")":
            depth -= 1
            if not depth:
                _name, label, key, about = args[:4]
                rows.append((key, label, about, args[4:]))
                args = None
    if not rows or any(not re.fullmatch(r"rando_\w+", k) or not 2 <= len(c) <= 16 or not all(c) for k, _, _, c in rows):
        raise ValueError("the settings' table in oot_rando.h could not be read")
    return rows


def all_rows():
    global _rows
    if _rows is None:
        with open(HEADER, encoding="utf-8") as f:
            _rows = read_rows(f.read())
    return _rows


def table():
    """[(key, label, [choices])]"""
    return [(key, label, choices) for key, label, _, choices in all_rows()]


def helps():
    """{key: what the setting does}"""
    return {key: about for key, _, about, _ in all_rows()}


def _sum(bits):
    h = 0x811c9dc5
    for bit in bits:
        h = (h ^ bit) * 0x01000193 & 0xffffffff
    return (h ^ h >> 8 ^ h >> 16 ^ h >> 24) & ((1 << CHECK) - 1)


def _put(value, width):
    return [value >> i & 1 for i in range(width)]


def _get(bits, at, width):
    return sum(bits[at + i] << i for i in range(width))


def _width(choices):
    """the slots of 2 bits a setting takes in an ID: two with more than 4 choices, its low bits in the first
    (gpu/vk/oot_rando.h oot_rando_width: Triforce Hunt's two, 2026-12-03)"""
    return 2 if len(choices) > 4 else 1


def make(seed, picks):
    """the seed ID of a seed's number and its settings' choices ({key: value}; one out of its range is the game's own)"""
    rows = table()
    values = [v if 0 < v < len(choices) else 0 for v, choices in ((picks.get(k, 0), c) for k, _, c in rows)]
    values = [v >> 2 * k & 3 for v, (_, _, choices) in zip(values, rows) for k in range(_width(choices))]   # (the slots)
    last = max((i + 1 for i, v in enumerate(values) if v), default=0)
    total, slots, version = next(form for form in FORMS if last <= form[1])
    bits = _put(version, 4) + _put(seed & SEED_MAX, 31)
    for i in range(slots):
        bits += _put(values[i] if i < len(values) else 0, 2)
    bits += [0] * (total - CHECK - len(bits))
    bits += _put(_sum(bits), CHECK)
    text = "".join(ALPHABET[_get(bits, at, 5)] for at in range(0, total, 5))
    return "-".join(text[i:i + 5] for i in range(0, len(text), 5))


def read(text):
    """(seed, {key: choice} of every setting) of a seed ID as typed or pasted; BadID says what is wrong with it"""
    bits = []
    for ch in text:
        if ch in "- \t\r\n":
            continue
        at = ALPHABET.find({"O": "0", "I": "1", "L": "1"}.get(ch.upper(), ch.upper())) if ch.isascii() else -1
        if at < 0:
            raise BadID("it has a character no seed ID has")
        bits += _put(at, 5)
        if len(bits) > FORMS[-1][0]:
            raise BadID("it is too long (a seed ID has %s)" % LENGTHS)
    form = next((f for f in FORMS if f[0] == len(bits)), None)
    if form is None:
        raise BadID("it is not as long as a seed ID is (%s)" % LENGTHS)
    total, slots, version = form
    if _get(bits, total - CHECK, CHECK) != _sum(bits[:total - CHECK]):
        raise BadID("a typo? Its checksum does not match")
    if _get(bits, 0, 4) != version:
        raise BadID("it is from another version of the randomizer")
    rows, picks = table(), {}
    slot = [_get(bits, 35 + 2 * i, 2) for i in range(slots)]
    at = 0
    for key, _, choices in rows:   # (a setting's slots this form has not: 0)
        v = sum(slot[at + k] << 2 * k for k in range(_width(choices)) if at + k < slots)
        if v >= len(choices):
            raise BadID("it has a setting this version does not have")
        picks[key] = v
        at += _width(choices)
    if any(slot[at:]):   # (a slot no setting of the table has)
        raise BadID("it has a setting this version does not have")
    if any(bits[35 + 2 * slots:total - CHECK]):
        raise BadID("it has a setting this version does not have")
    for key, _, _ in rows:
        picks.setdefault(key, 0)
    return _get(bits, 4, 31), picks


def words(key, value):
    """(a setting's name, its choice in words); what is not in the table as it stands"""
    for k, label, choices in table():
        if k == key:
            return label, choices[int(value)] if value.isascii() and value.isdigit() and int(value) < len(choices) else value
    name = key[len("rando_"):].replace("_", " ")
    return ("Seed number" if key == "rando_seed" else name[:1].upper() + name[1:]), value
