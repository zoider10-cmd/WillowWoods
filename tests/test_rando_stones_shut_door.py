"""The child's dungeons with the Door of Time shut (the owner's ask, 2026-11-28: the logic list's item 10; placement 48,
STONES_FROM).

Shut, being an adult is the three Spiritual Stones, which the rules stand for by what each stone's dungeon takes (ADULT),
true only while each is behind its own door; so the child's dungeons did not move with it shut. From STONES_FROM they do
(the groups apart): every way of a rule that asks for being an adult also asks for each moved stone's dungeon's new
door's way and what reaching its boss asks (with_stones in main). Checked by the pool and by source. No game files.

python -I -B tests/test_rando_stones_shut_door.py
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


def main():
    check(S.STONES_FROM == 48 <= S.PLACEMENT and S.STONE_DUNGEONS == ("InsideTheDekuTree", "DodongoCavern", "InsideJabuJabuBelly"), "the placement or the stones' dungeons")
    check(all(S.boss_heart(n) for n in S.STONE_BOSSES.values()), "a stone's boss's heart not in the table: %r" % {d: S.boss_heart(n) for d, n in S.STONE_BOSSES.items()})
    check(S.entrance_child_pool(False, True, True, True, True) == () and len(S.entrance_child_pool(True, True, True, True, True)) == 4,
          "the pool itself: shut is no pool (main passes it open from STONES_FROM)")
    check(S.ADULT == frozenset((S.S, S.SL, S.BB, S.BM)) and S.progressive_need(S.ADULT, S.PROGRESSION) >= S.ADULT and S.forest_open(S.ADULT) == S.ADULT,
          "a step takes an item of ADULT out: a way that asks for an adult would no longer be known by it")
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ("child_pool = lambda items, shut=False:",
                 "bool(door_rules) or shut, bool(a.open_forest), items, with_jabu, adult_doors, with_spirit and not (shut and not door_rules))",
                 "group = child_pool(bool((a.ageless or 0) & 2), placement >= STONES_FROM)",
                 "doors = ENTRANCE_ADULT + child_pool(True)",
                 "stones = [d for d in STONE_DUNGEONS if d in door_of] if placement >= STONES_FROM and not door_rules else []",
                 "made = and_rules(w, stone_need) if w >= ADULT else w",
                 "needs = {h: with_stones(n) for h, n in needs.items()}",
                 "skull_asks = lambda h, at=None: with_stones(stone_skull(h, at))",
                 "heart_asks = lambda h: with_stones(stone_heart(h))"):
        check(line in main_src, "the main part lacks: %s" % line)
    at = main_src.index("needs = {h: with_stones(n) for h, n in needs.items()}")
    check(main_src.index("needs = {h: behind_door(h, spots[h][0] if h in spots else None, n) for h, n in needs.items()}") < at
          < main_src.index("    # ---- the size table ----"), "the stones are not asked for after the doors, before the size table")
    print("FAIL" if failed else "PASS: the child's dungeons move with the Door of Time shut, being an adult asking for the moved stones")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
