"""The items placed anywhere at even odds (maps, compasses and Boss Keys on Anywhere: place's `even`) never leave a Gold
Skulltula, a Piece of Heart or a pot with nothing it may hold (found by the stress test, 2026-12-03: "a Gold Skulltula or a
Piece of Heart has nothing left that it may hold" with Chests: All, about 1 seed in 13 of Great Fairy prices without
Shops).

place() checks that the spots of `holds` can all be filled before it ends the logic's arrangement (holds_match), then
places the `even` items each in a random spot, then fills the spots of `holds`. An even item put in a chest could be the
one item a fussy spot needed: the filling found nothing for it and the seed stopped, though a way to fill them all was
there. Now an even item's spot is kept only while the spots of `holds` can still all be filled; else another. A seed
that was made before goes the same way (the new branch is only taken where the old one stopped).

Game-free: place() on made-up spots, many random seeds: a map anywhere, a chest and a Gold Skulltula that may hold only
the map, and plain items no Skulltula may hold.

    python -I -B tests/test_rando_even_holds.py
"""
import collections
import os
import random
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402


def main():
    MAP, RUPEE = "Item_Dungeon_Map@ForestTemple", "TBox_Rupee_Red"
    stopped = 0
    for seed in range(200):
        spots = collections.OrderedDict()
        spots[1] = ("KokiriForest", RUPEE, False, None)        # (a chest: may hold anything)
        spots[2] = ("KokiriForest", RUPEE, False, None)
        spots[3] = ("HyruleField", MAP, False, None)           # (a Gold Skulltula: may hold the map alone)
        holds = {3: frozenset((MAP,))}
        try:
            gives, _, _ = S.place(random.Random(seed), spots, 3, 2, None, holds=holds, loose=frozenset((MAP,)), even=frozenset((MAP,)))
        except ValueError as e:
            stopped += 1
            continue
        if gives.get(3) != MAP:
            print("FAIL: seed %d: the Gold Skulltula was given %s, which it may not hold" % (seed, gives.get(3)))
            return 1
    if stopped:
        print("FAIL: %d of 200 seeds stopped: an item placed at even odds took the one item a Gold Skulltula may hold" % stopped)
        return 1
    print("PASS: the items placed at even odds leave every fussy spot something it may hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
