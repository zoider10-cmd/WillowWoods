"""Kakariko's watchtower Gold Skulltula (child, night, by the Bottom of the Well's exit, #2) is not counted reachable by bombs
(the owner, 2026-12-04, in play: "this skull shouldnt be in logic. it requires boomerang, slingshot or bombchus").

Its rule came from the other logic: the Slingshot or bombchus, the Bomb Bag standing for bombchus (no bombchu item of its
own here), with the Boomerang added from play (OVERWORLD_MORE, 2026-11-21). With the Bomb Bag alone the Tracker had it in
logic, and bombs don't reach it. From placement 60 (OVERWORLD_LESS_FROM) the ways of OVERWORLD_LESS are taken out: its
Bomb Bag way. Seeds made before keep their rule.

    python -I -B tests/test_rando_watchtower_skulltula.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

WATCHTOWER = 0xd1cef51cf294fb86


def main():
    if not hasattr(S, "overworld_found"):
        print("FAIL: the seed tool has no overworld_found: the watchtower Gold Skulltula is in logic with the Bomb Bag alone")
        return 1
    table = S.either([frozenset((S.BB,)), frozenset((S.SL,))])
    now = S.overworld_found(WATCHTOWER, table, S.PLACEMENT)
    ways = list(now) if isinstance(now, S.Either) else [now]
    ok = frozenset((S.BB,)) not in ways and frozenset((S.SL,)) in ways and frozenset((S.BM,)) in ways
    before = S.overworld_found(WATCHTOWER, table, S.OVERWORLD_LESS_FROM - 1)
    was = list(before) if isinstance(before, S.Either) else [before]
    ok = ok and frozenset((S.BB,)) in was and frozenset((S.BM,)) in was   # (a seed made before keeps its rule)
    other = S.overworld_found(0x1234, table, S.PLACEMENT)
    ok = ok and other == table
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    ok = ok and "made = overworld_found(h, made, placement)" in src
    print("PASS: the watchtower Gold Skulltula asks for the Slingshot or the Boomerang, not bombs" if ok else "FAIL: %r / %r / %r" % (ways, was, other))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
