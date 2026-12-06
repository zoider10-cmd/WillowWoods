"""The Deku Tree's and the Bottom of the Well's checks count adult Link's ways only when Dungeon entrances shuffles that
dungeon (the owner, 2026-12-06: "i want logic to only expect adult when dungeon shuffle is on ... Without dungeon shuffle
logic still expects those to be child only"). From placement 62 (PARTIAL_SHUFFLED_FROM): partial_adult is False for a
dungeon at no shuffled door; behind a door an adult gets through (its own or another), True as before; behind
Jabu-Jabu's, False as before. Seeds made before keep their rules (the placement before). No game files.

python -I -B tests/test_rando_partial_adult_shuffled.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = False


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def adult(area, behind, placement=None):
    placement = S.PLACEMENT if placement is None else placement
    try:
        return S.partial_adult(area, behind, placement)
    except TypeError:   # (before the fix: no placement)
        return S.partial_adult(area, behind)


def main():
    for area in S.PARTIAL_AREAS:
        check(not adult(area, {}), "%s with Dungeon entrances off: an adult's ways count" % area)
        adults_only = {d: d for d in S.ENTRANCE_ADULT}
        check(not adult(area, adults_only), "%s with only the adult dungeons shuffled: an adult's ways count" % area)
        check(adult(area, {area: area}), "%s shuffled, back at its own door: an adult's ways missing" % area)
    check(adult("BottomOfTheWell", {"InsideTheDekuTree": "BottomOfTheWell", "BottomOfTheWell": "InsideTheDekuTree"}),
          "the well behind the Deku Tree's door: an adult's ways missing")
    check(not adult("InsideTheDekuTree", {S.JABU: "InsideTheDekuTree", "InsideTheDekuTree": S.JABU}),
          "the Deku Tree behind Jabu-Jabu's door: an adult's ways count (he never gets there)")
    check(S.PLACEMENT >= 62, "the placement was not moved on for the new rule: %d" % S.PLACEMENT)
    if S.PLACEMENT >= 62:
        check(adult("InsideTheDekuTree", {}, 61), "a seed made at placement 61 lost its adult's ways")
    print("FAIL" if failed else "PASS: an adult's ways in the Deku Tree and the well only where Dungeon entrances shuffles them")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
