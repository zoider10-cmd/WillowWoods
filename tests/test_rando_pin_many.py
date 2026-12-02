"""A test pin of an item the seed has many of (bug 191, 2026-12-02; tools/rando/rando_seed.py pin_many, pin_groups,
pin_swaps, place): no game data.

A pin was a bound group of place: "those items go to those spots only". The group is by the item's NAME, so a pinned
Piece of Heart took every Piece of Heart out of the shuffle for the one pinned spot: the Gold Skulltulas and the pieces
lying in the world were left with nothing they may hold, and every arrangement was refused ("no arrangement the logic
accepts was found", seed 5353 with `KakarikoVillage|the cucco lady|Obj_Heart_Piece`); a pinned purple rupee went through,
with the other purple rupees dropped from the shuffle. Now an item several spots hold is traded into its pinned spot
after the shuffle, as a pinned map or compass is: one copy there, the others where the shuffle put them.
"""
import collections
import importlib.util
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)


def check(ok, why):
    if not ok:
        print("FAIL: %s" % why)
        sys.exit(1)


def main():
    S = seed
    PIECE, HAMMER = "Obj_Heart_Piece", "Item_Hammer"
    # spots: hash -> [area, item, a dungeon's, why it stays, kind, position]
    spots = collections.OrderedDict((
        (1, ["KakarikoVillage", "TBox_Rupee_Red", None, None, "gift", "the cucco lady"]),
        (2, ["KakarikoVillage", PIECE, False, None, "piece", "Piece of Heart, on the roof"]),
        (3, ["HyruleField", PIECE, False, None, "piece", "Piece of Heart, by the river"]),
        (4, ["HyruleField", PIECE, False, None, "piece", "Piece of Heart, in the grotto"]),
        (5, ["Market", HAMMER, False, None, "Obj_TBox_A_02", "(1, 2, 3)"]),
        (6, ["Market", "TBox_Rupee_Blue", False, None, "Obj_TBox_A_02", "(4, 5, 6)"]),
    ))
    pins = [("KakarikoVillage", "the cucco lady", PIECE), ("Market", "(4, 5, 6)", HAMMER)]
    check(hasattr(S, "pin_many"), "the seed tool does not know an item many spots hold from one that one does (pin_many)")
    check(S.pin_many(spots, PIECE) and not S.pin_many(spots, HAMMER) and not S.pin_many(spots, "Item_Dungeon_Map@DodongoCavern"),
          "a Piece of Heart (three spots) is not many, or the Hammer (one) is")
    groups = S.pin_groups(spots, pins)
    check(groups == [(frozenset({HAMMER}), frozenset({6}))],
          "an item many spots hold is a bound group (every copy would go to its one spot), or the Hammer is not: %r" % groups)
    # the shuffle, with what the pieces' spots may hold: each piece spot a piece, the gift and the chests the rest
    holds = {2: frozenset({PIECE}), 3: frozenset({PIECE}), 4: frozenset({PIECE})}
    gives, _, _ = S.place(random.Random(1), collections.OrderedDict((h, tuple(s[:4])) for h, s in spots.items()), 3, 1,
                          bound=groups, holds=holds)
    check(sorted(gives.values()) == sorted(s[1] for s in spots.values()) and gives[6] == HAMMER and all(gives[h] == PIECE for h in (2, 3, 4)),
          "with the pin's group the shuffle loses an item or a piece spot its piece: %r" % gives)
    may = lambda o, item: o not in holds or item in holds[o]
    # the pinned spot's own item cannot go to a piece's spot: no trade, and it says so
    try:
        S.pin_swaps(spots, dict(gives), pins, may)
        check(False, "a piece's spot is given the gift's rupee, which it may not hold")
    except SystemExit as e:
        check("no spot" in str(e) and PIECE in str(e), "a pin that cannot be traded in does not say so: %s" % e)
    # with a chest that holds a piece: traded with that one, the pieces' own spots left as they are
    gives2 = dict(gives)
    gives2[5], gives2[2] = PIECE, PIECE
    before = dict(gives2)
    S.pin_swaps(spots, gives2, pins, may)
    check(gives2[1] == PIECE and gives2[5] == before[1] and all(gives2[h] == before[h] for h in (2, 3, 4, 6)),
          "a pinned Piece of Heart is not traded in with the one spot that may hold the gift's item: %r" % gives2)
    check(sorted(gives2.values()) == sorted(before.values()), "the trade lost or made an item")
    # already there: nothing moves
    again = dict(gives2)
    S.pin_swaps(spots, again, pins, may)
    check(again == gives2, "a pin whose item is in its spot already trades again")
    # its spot holding a gating item: refused, as a pinned map's is
    held = dict(before)
    held[1] = sorted(S.PROGRESSION)[0]
    try:
        S.pin_swaps(spots, held, pins, may)
        check(False, "a pinned spot holding a gating item is traded")
    except SystemExit as e:
        check("the logic placed" in str(e), "a pinned spot holding a gating item is not refused: %s" % e)
    script = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("pin_swaps(spots, gives, read_pins(), lambda o, item:" in script,
          "the seed is not written with the pins traded in by what a spot may hold")
    print("ok: an item many spots hold, pinned")


if __name__ == "__main__":
    main()
