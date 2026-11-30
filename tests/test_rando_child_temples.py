"""A child in an adult's temple (the owner's ask, 2026-11-28: the logic list's item 6; placement 46, CHILD_TEMPLES_FROM).

With Dungeon entrances mixing the groups, an adult's temple behind Jabu-Jabu's door (the one door no adult gets
through) is young Link's to do with Either age's items. Before, its checks asked for the adult's ways. Now
dungeon_logic.py --child-temples-into works out his own (the adult's items his where Either age's items lends them,
CHILD_HELPERS and CHILD_SUBS; his body not the adult's) into dungeon_rules_25.json's child_ways, with each temple's
summary; only a temple he finishes goes behind that door (the Water and Shadow Temples, and the Ice Cavern, which has
no boss; not the Forest or Fire Temple); there each check asks for his ways, everything where he has none, and what
stands for the temple done asks for what reaching its boss asks of him. Seeds made before keep their items.
Checked on the table, by the seed tool's functions and by source. No game files.

python -I -B tests/test_rando_child_temples.py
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
    whole = json.load(open(os.path.join(ROOT, "tools", "rando", S.DUNGEON_RULES2_FILE), encoding="utf-8"))
    info = whole.get("child_temples", {})
    check(set(info) == {"ForestTemple", "FireTemple", "WaterTemple", "ShadowTemple", "IceCavern"}, "the temples worked out: %s" % sorted(info))
    for key in ("by_actor", "ms_by_actor"):
        mine = [e for e in whole[key].values() if e.get("folder") in info]
        check(mine and all("child_ways" in e for e in mine), "%s: an adult's temple's actor without its child ways" % key)
        check(all("child_ways" not in e for e in whole[key].values() if e.get("folder") not in info), "%s: child ways outside the adult's temples" % key)
    S.dungeon_table_for(S.PLACEMENT)
    check(S.child_temples() == {"WaterTemple", "ShadowTemple", "IceCavern"}, "the temples young Link finishes: %s" % sorted(S.child_temples()))
    check(info["IceCavern"]["boss_heart"] is None and info["WaterTemple"]["boss"] and info["ShadowTemple"]["boss"]
          and not info["ForestTemple"]["boss"] and not info["FireTemple"]["boss"], "which temple's boss he reaches")
    # (the doors: only a temple he finishes behind Jabu-Jabu's door; as before without finished)
    J, fits = S.JABU, S.entrance_fits
    finished = S.child_temples() | S.adult_finished()   # (as main passes it: Dodongo's Cavern by adult Link too, ADULT_DODONGO_FROM)
    check(not fits(J, "ForestTemple", True, True, finished) and not fits(J, "FireTemple", True, True, finished)
          and fits(J, "WaterTemple", True, True, finished) and fits(J, "ShadowTemple", True, True, finished) and fits(J, "IceCavern", True, True, finished),
          "Jabu-Jabu's door: not the Water/Shadow/Ice alone of the adult's temples")
    check(fits(J, "ForestTemple", True, True) and fits(J, "FireTemple", True, True), "without finished, seeds made before changed")
    check(not fits(J, "WaterTemple", False, True, finished), "the Water Temple without Either age's tunics")
    check(all(fits(d, "ForestTemple", False, True, finished) for d in ("InsideTheDekuTree", "BottomOfTheWell")), "an adult's doors kept from the Forest Temple")
    ALL = S.ENTRANCE_ADULT + ("InsideTheDekuTree", "DodongoCavern", "BottomOfTheWell", J)
    seen = {S.entrance_mixed(s, ALL, True, True, False, True, finished)[J] for s in range(300)}
    check(not seen & {"ForestTemple", "FireTemple", "GerudoTrainingGround"} and {"WaterTemple", "ShadowTemple", "IceCavern"} <= seen,
          "over 300 seeds behind Jabu-Jabu's door: %s" % sorted(seen))
    # (the rules: his ways there, everything where he has none)
    names = {e["names"][0]: int(h) for h, e in whole["by_actor"].items() if e.get("folder") in info}
    prog = S.PROGRESSION | {S.BR}
    rule = lambda name, area, moved, on: ways_of(S.dungeon_rule(names[name], area, prog, frozenset(), True, True, True, True, False, False, moved, on))
    boss = rule("Water Temple Morpha Heart", "WaterTemple", "child", True)
    check(all(S.BR in w and S.IRON in w for w in boss), "Morpha for young Link does not ask for the Goron's Bracelet and the Iron Boots: %r" % boss)
    never = [n for n, h in names.items() if whole["by_actor"][str(h)].get("child_ways") == [] and whole["by_actor"][str(h)]["folder"] == "IceCavern"]
    check(never and rule(never[0], "IceCavern", "child", True) == [frozenset(prog)], "a place he does not get to does not ask for everything")
    check(rule("Water Temple Morpha Heart", "WaterTemple", "adult", True) == rule("Water Temple Morpha Heart", "WaterTemple", "adult", False),
          "an adult's rule changed")
    # (the main part)
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ("(child_temples() | (adult_finished() if placement >= ADULT_DODONGO_FROM else {\"DodongoCavern\"}))",
                 "placement >= CHILD_TEMPLES_FROM, placement >= ADULT_DODONGO_FROM) if dungeon_on else None",
                 "if who_does(d, at_door) == (\"child\" if d in ENTRANCE_ADULT else \"adult\") and boss:",
                 "*(child_done[t] for t in ENTRANCE_NOCTURNE_WAITS if t in child_done))",
                 "done = [child_done[d] for d in (ending_of_gift.get(h),) + tuple(waits.get(h, ())) if d in child_done]"):
        check(line in main_src, "the main part lacks: %s" % line)
    check(S.CHILD_TEMPLES_FROM == 46 <= S.PLACEMENT, "the placement")
    logic = open(os.path.join(ROOT, "tools", "rando", "dungeon_logic.py"), encoding="utf-8").read()
    check("def child_temples_into(path):" in logic and 'CHILD_TEMPLES = ("Forest Temple", "Fire Temple", "Water Temple", "Shadow Temple", "Ice Cavern")' in logic,
          "the logic tool's child temples")
    print("FAIL" if failed else "PASS: young Link does only the adult's temples he finishes, by his own ways")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
