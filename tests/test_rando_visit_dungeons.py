"""A dungeon's minimap after arriving another way than by its door (the owner, 2026-12-03, in play: "the minimap stopped
working" in Jabu-Jabu's belly, with Maps and compasses From the start).

An area's minimap shows once the area is visited (IsVisitLocation.<location>), which its first-visit scene sets. The
game's side marks the area Link is in as visited once a second (host/hos_main.c, the `visit` table), for the overworld
areas whose scenes Skip cutscenes passes over. The dungeons were not in the table: a save that got into the belly by a
debug teleport (Go there, a boss room) had IsVisitLocation.InsideJabuJabuBelly false, its first scene not played, and no
minimap (read from the owner's save: the flag true in the save where the minimap showed, false in the one where it did
not). Every dungeon is in the table now.

Game-free, the table read from the source:
- every row's hash is the murmur3 of "IsVisitLocation.<its location>" (a wrong hash sets nothing);
- every dungeon with a door (tools/rando/rando_seed.py DUNGEON_ENTRY) has a row; the overworld's rows are still there;
- no location twice.

    python -I -B tests/test_rando_visit_dungeons.py
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    start = host.index("static const struct { const char *location; uint32_t hash; } visit[] = {")
    table = host[start:host.index("};", start)]
    rows = re.findall(r'\{"(\w+)", 0x([0-9a-f]{8})u\}', table)
    check(len(rows) >= 20, "the table of visited locations was not read (%d rows)" % len(rows))
    names = [n for n, _ in rows]
    check(len(set(names)) == len(names), "a location is in the table twice")
    wrong = [n for n, h in rows if S.murmur3(("IsVisitLocation." + n).encode()) != int(h, 16)]
    check(not wrong, "a row's hash is not its flag's (IsVisitLocation.<location>): %s" % ", ".join(wrong))
    missing = sorted(d for d in S.DUNGEON_ENTRY if d not in names)
    check(not missing, "a dungeon is not marked visited by being in it, so no minimap after a teleport: %s" % ", ".join(missing))
    check(all(n in names for n in ("KokiriForest", "ZoraFountain", "LakeHylia", "HyruleCastle")), "an overworld location left the table")
    print("FAIL" if failed else "PASS: every dungeon and overworld area Link stands in is marked visited (its minimap)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
