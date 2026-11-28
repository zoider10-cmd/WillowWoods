"""The Spirit Temple among the doors (the owner's ask, 2026-11-28: the logic list's item 11; placement 49, SPIRIT_FROM).

Both ages do it through one door, and its two hand chests (Colossus places) are reached from inside. So it goes only
behind a door both ages get through (its own, Dodongo's Cavern's, the Deku Tree's, the well's), as one of the child's
group and of the mixed doors; behind its Colossus door any dungeon goes, each age taking its own way there
(dungeon_age_entry). Moved, its checks keep their ages' ways, each asking for being that age and for the new door's way;
the hand chests ask for its door too; and a moved dungeon's own checks no longer ask for its old door's song
(moved_song). Seen without a window (a test's switch, the Deku Tree's door and the Spirit Temple's swapped): adult Link
through the Deku Tree's mouth into the Spirit Temple, its first scene, and out again at the Deku Tree; young Link the
same way in; young Link through the Colossus door into the Deku Tree, its first scenes. Ganon's Castle stays (its way in
asks for every gating item). Checked by the pool, the fits, dungeon_rule and by source. No game files.

python -I -B tests/test_rando_spirit_door.py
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


def ways_of(rule):
    return list(rule) if isinstance(rule, S.Either) else [rule]


def main():
    SP, J = S.SPIRIT, S.JABU
    check(S.SPIRIT_FROM == 49 <= S.PLACEMENT and SP == "SpiritTemple" and SP in S.DUNGEON_DOORS, "the placement, or the Spirit Temple's door")
    check(all(S.boss_heart(n) for n in S.SPIRIT_HANDS), "a hand chest not in the table")
    pool = S.entrance_child_pool(True, True, False, True, True, True)
    check(pool == ("InsideTheDekuTree", "DodongoCavern", "BottomOfTheWell", J, SP) and S.entrance_child_pool(True, True, False, True, True) == pool[:-1],
          "the child's pool with the Spirit Temple: %r" % (pool,))
    both = ("InsideTheDekuTree", "DodongoCavern", "BottomOfTheWell", SP)
    check(all(S.entrance_spirit_fits(d, SP) for d in both) and not S.entrance_spirit_fits(J, SP) and not any(S.entrance_spirit_fits(d, SP) for d in S.ENTRANCE_ADULT)
          and not S.entrance_spirit_fits("InsideTheDekuTree", SP, False), "the Spirit Temple behind a door one age alone gets through")
    check(all(S.entrance_fits(SP, d, True, True) for d in S.ENTRANCE_ADULT + ("InsideTheDekuTree", "DodongoCavern", "BottomOfTheWell", J)),
          "a dungeon kept from the Spirit Temple's door")
    fits = lambda door, d: S.entrance_spirit_fits(door, d) and S.entrance_child_fits(door, d)
    many = [S.entrance_shuffle(s, pool, True, "-child", fits) for s in range(400)]
    check({k for b in many for k, v in b.items() if v == SP} == set(both) and {b[SP] for b in many} == set(pool), "over 400 seeds: where it went, or what went behind its door")
    # (dungeon_rule: moved, each age's ways ask for being that age alone; not moved, its own way in as before)
    S.dungeon_table_for(S.PLACEMENT)
    h = [k for k, (w, ages, *_) in S.dungeon_table().items() if ages and ages.get("child") and ages.get("adult")][0]
    rule = lambda moved: ways_of(S.dungeon_rule(h, SP, S.PROGRESSION | {S.REQUIEM}, frozenset(), True, True, True, True, False, False, moved))
    check(any(S.REQUIEM in w for w in rule(None)) and not any(S.REQUIEM in w for w in rule("child")), "moved, a Spirit Temple check still asks for its door's Requiem")
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ("with_spirit = placement >= SPIRIT_FROM",
                 "kept_from = (lambda door, d, also=kept_from: entrance_spirit_fits(door, d, adult_doors) and (also is None or also(door, d)))",
                 'adult_through = lambda door: door in ENTRANCE_ADULT or door in ("DodongoCavern", SPIRIT) or (adult_doors and door in ENTRANCE_ADULT_PASS)',
                 'ins = by_age["child"] if age == "child" else by_age["adult"] if age == "adult" else by_age["child"] + by_age["adult"]',
                 "hands = {boss_heart(n) for n in SPIRIT_HANDS} if placement >= SPIRIT_FROM else set()",
                 "area = SPIRIT if h in hands else area",
                 "moved_song = lambda h, area: area if placement < SPIRIT_FROM or h not in ruled or area not in moved_to else None"):
        check(line in main_src, "the main part lacks: %s" % line)
    print("FAIL" if failed else "PASS: the Spirit Temple behind a door both ages get through, any dungeon behind its own")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
