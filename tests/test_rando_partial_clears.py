"""Partial clears (the owner's ask, 2026-11-28: the logic list's item 5). An adult gets through the Deku Tree's door (its
mouth opened) and the Bottom of the Well's (the game's side sends him through; the crawlspace is outside the dungeon,
and an adult needs no Song of Storms there: the owner). From placement 44 (PARTIAL_FROM) their checks have the
adult's ways too, worked out by tools/rando/dungeon_logic.py --ages-into with the overworld's doors into them closed
(AGE_CLOSED) and the adult started past the well's crawl (AGE_LOBBY), merged into dungeon_rules_25.json beside the
ways seeds made before read (unchanged). Not where Dungeon entrances put the dungeon behind Jabu-Jabu's door (an
adult does not get there). Checked on the table, by dungeon_rule and by source. No game files.

python -I -B tests/test_rando_partial_clears.py
"""
import json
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
    table = json.load(open(os.path.join(ROOT, "tools", "rando", S.DUNGEON_RULES2_FILE), encoding="utf-8"))
    check(sorted(table["ages"]) == ["Bottom of the Well", "Deku Tree", "Spirit Temple"], "the dungeons by age: %s" % sorted(table["ages"]))
    for key in ("by_actor", "ms_by_actor"):
        mine = {h: e for h, e in table[key].items() if e.get("folder") in S.PARTIAL_AREAS}
        check(len(mine) >= 30 and all("age_ways" in e for e in mine.values()), "%s: the Deku Tree's and the well's actors without their ages' ways" % key)
        check(all(e["age_ways"]["child"] == e["ways"] for e in mine.values()), "%s: a child's ways are not the ways seeds made before read" % key)
        well = [e for e in mine.values() if e["folder"] == "BottomOfTheWell"]
        check(well and all(e["age_ways"]["adult"] == e["ways"] for e in well), "%s: the well asks an adult for other items than a child (the owner: the same)" % key)
        compass = [e for e in mine.values() if any("Compass Room" in n or n == "Deku Tree Compass Chest" for n in e["names"])]
        check(compass and all(e["age_ways"]["adult"] == [] for e in compass), "%s: an adult reaches the Deku Tree's compass room (the Boomerang's)" % key)

    # (dungeon_rule: a Deku Tree Skulltula a child takes with the Boomerang, an adult with the Bow)
    S.dungeon_table_for(S.PLACEMENT)
    by_name = {e["names"][0]: int(h) for h, e in table["by_actor"].items() if e.get("folder") in S.PARTIAL_AREAS}
    h = by_name["Deku Tree GS Basement Back Room"]
    prog = S.PROGRESSION
    off = ways_of(S.dungeon_rule(h, "InsideTheDekuTree", prog, frozenset(), False, True, True, True, False, False))
    on = ways_of(S.dungeon_rule(h, "InsideTheDekuTree", prog, frozenset(), False, True, True, True, False, True))
    check(all(S.BM in w for w in off), "without partial clears a way without the Boomerang: %r" % off)
    check(any(w == S.ADULT | {S.BOW} for w in on) and any(w >= {S.BM} and S.BOW not in w for w in on),
          "with partial clears no adult's way (being one, the three stones, and the Bow) beside the child's: %r" % on)
    opened = ways_of(S.dungeon_rule(h, "InsideTheDekuTree", prog, frozenset(), True, True, True, True, False, True))
    check(any(w == frozenset((S.BOW,)) for w in opened), "with Open Door of Time an adult's way still asks to become one: %r" % opened)
    # (Gohma: an adult's Bow and Fire Arrows only where the Fire Arrows are shuffled or gate; Din's Fire as it gates)
    g = by_name["Deku Tree Queen Gohma Heart"]
    fire = "Item_Arrow_Fire"
    plain = ways_of(S.dungeon_rule(g, "InsideTheDekuTree", prog, frozenset(), True, True, True, True, False, True))
    gating = ways_of(S.dungeon_rule(g, "InsideTheDekuTree", prog | {fire}, frozenset((fire,)), True, True, True, True, False, True))
    check(not any(S.BOW in w and S.BM not in w for w in plain), "Gohma by the Bow alone, the Fire Arrows counted as held: %r" % plain)
    check(any(w == frozenset((S.BOW, fire)) for w in gating), "Gohma by the Bow and the Fire Arrows (gating) missing: %r" % gating)

    check(S.PARTIAL_FROM == 44 <= S.PLACEMENT and S.PARTIAL_AREAS == ("InsideTheDekuTree", "BottomOfTheWell"), "the placement or the dungeons")
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ('adult_in = lambda area: area not in behind.values() or [d for d, x in behind.items() if x == area][0] in ENTRANCE_ADULT_PASS + ENTRANCE_ADULT + ("DodongoCavern",)',
                 "placement >= PARTIAL_FROM and adult_in(area), who_does(area, moved_to[area]) if area in moved_to else None,\n                            placement >= CHILD_TEMPLES_FROM, placement >= ADULT_DODONGO_FROM) if dungeon_on else None",
                 "partial_well = lambda h: placement >= PARTIAL_FROM and h in ruled and where(h) == WELL and (h in spots or h[2] in (\"adult\", \"either\"))",
                 "each(song_need, n, None if partial_well(h) else moved_song(h, where(h)) if h in spots else where(h), gifts[h].key if h in gifts else None)"):
        check(line in main_src, "the main part lacks: %s" % line)
    check(main_src.index("adult_in = lambda area") < main_src.index("    def own_rule(h, area, otherwise):") < main_src.index("door_of = {dungeon: door for door"),
          "the doors are not known before the rules")
    logic = open(os.path.join(ROOT, "tools", "rando", "dungeon_logic.py"), encoding="utf-8").read()
    check('PARTIAL_SPLIT = ("Deku Tree", "Bottom of the Well")' in logic and '("KF Outside Deku Tree", "Deku Tree Lobby"), ("Kakariko Village", "Bottom of the Well")' in logic
          and 'AGE_LOBBY = {("Bottom of the Well", "adult"): "Bottom of the Well Main Area"}' in logic, "the logic tool's ages of the two dungeons")
    print("FAIL" if failed else "PASS: the Deku Tree's and the well's checks have an adult's ways, where an adult gets in")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
