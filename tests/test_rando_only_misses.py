"""A key item that cannot go to a fussy spot is made up for by a song (found 2026-12-04, from the stress test's stops).

The lessons and the Great Fairies (place's `only`) may hold only what the game can ask about by name: items of a short
list (their first kind), or a song (their second, with Songs: Anywhere). place() counted on every gating item of the
first kind landing in such a spot, and sent there only as many songs as the count then left wanting. But a gating item
may have nowhere to go among them: with the forest shut and the Kokiri Sword shuffled, the sword must stay in the forest.
One spot was then left with nothing it may hold, on every one of the logic's 400 tries: with the forest shut, Sword and
shield, Progressive items, Quest rewards and Magic, 13 seeds of 36 stopped ("Try a new seed number", and another number
did no better).

Now each such item that finds no fussy spot open is made up for by one more song sent there (only_misses, placement 59:
ONLY_MISS_FROM; seeds made before go as they did).

Game-free: place() on made-up spots. Two fussy spots that both ask for the Hammer, the one gating item of their first
kind: the Hammer cannot be in either.

    python -I -B tests/test_rando_only_misses.py
"""
import collections
import inspect
import os
import random
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

RUPEE = "TBox_Rupee_Red"


def made(seed, misses):
    spots = collections.OrderedDict()
    spots[1] = ("KokiriForest", S.HAM, False, None)
    spots[2] = ("KokiriForest", S.BOW, False, None)
    spots[3] = ("KokiriForest", S.LENS, False, None)
    spots[4] = ("HyruleField", RUPEE, False, None)     # (the two fussy spots)
    spots[5] = ("HyruleField", RUPEE, False, None)
    none = frozenset()
    needs = {1: none, 2: none, 3: none, 4: frozenset((S.HAM,)), 5: frozenset((S.HAM,))}
    only = {4: (frozenset((S.HAM,)), frozenset((S.BOW, S.LENS))), 5: (frozenset((S.HAM,)), frozenset((S.BOW, S.LENS)))}
    kw = {"only_misses": True} if misses else {}
    return S.place(random.Random(seed), spots, 3, 2, needs, only=only, **kw)[0]


def main():
    if "only_misses" not in inspect.signature(S.place).parameters:
        try:
            made(0, False)
            print("FAIL: place has no only_misses, and yet filled two fussy spots whose one key item cannot be in them")
        except ValueError as e:
            print("FAIL: a key item that cannot go to a fussy spot is not made up for: %s" % e)
        return 1
    stopped = 0
    for seed in range(60):
        try:
            gives = made(seed, True)
        except ValueError:
            stopped += 1
            continue
        if not {gives.get(4), gives.get(5)} <= {S.BOW, S.LENS} or gives.get(4) == gives.get(5):
            print("FAIL: seed %d: the fussy spots hold %s and %s" % (seed, gives.get(4), gives.get(5)))
            return 1
    if stopped:
        print("FAIL: %d of 60 seeds stopped though both fussy spots can hold a song" % stopped)
        return 1
    try:   # (without it, as seeds made before: the stop stays, so they go as they did)
        made(0, False)
        print("FAIL: without only_misses the old placement changed")
        return 1
    except ValueError:
        pass
    print("PASS: a key item that cannot go to a fussy spot is made up for by a song")
    return 0


if __name__ == "__main__":
    sys.exit(main())
