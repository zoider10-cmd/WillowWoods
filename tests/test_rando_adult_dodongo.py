"""Adult Link in Dodongo's Cavern (the owner's ask, 2026-11-28: the logic list's item 7; placement 47, ADULT_DODONGO_FROM).

With Dungeon entrances mixing the groups, Dodongo's Cavern behind an adult's temple's door is adult Link's to do. Its
table ways are both ages' at once, so they let him use young Link's Slingshot and Boomerang, never seen working for him.
dungeon_logic.py (with --child-temples-into) works it out for the adult alone, lending him only Deku Sticks and the
Kokiri Sword (ADULT_BORROWS, seen in play), into dungeon_rules_25.json's adult_ways: he gets all of it, King Dodongo
included. There its checks ask for his ways, and what stands for it done asks for what reaching King Dodongo asks of
him. Checked on the table, by dungeon_rule and by source. No game files.

python -I -B tests/test_rando_adult_dodongo.py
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
    info = whole.get("adult_dungeons", {})
    check(set(info) == {"DodongoCavern"} and info["DodongoCavern"]["boss"] and info["DodongoCavern"]["reached"] == info["DodongoCavern"]["places"],
          "Dodongo's Cavern for adult Link: %r" % info)
    for key in ("by_actor", "ms_by_actor"):
        mine = [e for e in whole[key].values() if e.get("folder") == "DodongoCavern"]
        check(mine and all("adult_ways" in e for e in mine), "%s: a Dodongo's Cavern actor without its adult ways" % key)
        check(all("Slingshot" not in w and "Boomerang" not in w for e in mine for w in e["adult_ways"]),
              "%s: an adult's way with the Slingshot or the Boomerang (not seen working for him)" % key)
    S.dungeon_table_for(S.PLACEMENT)
    check(S.adult_finished() == {"DodongoCavern"}, "adult Link does not finish Dodongo's Cavern")
    fits = S.entrance_fits
    check(fits("ForestTemple", "DodongoCavern", True, True, {"DodongoCavern"}) and not fits("ForestTemple", "DodongoCavern", True, True, frozenset())
          and fits("ForestTemple", "DodongoCavern", True, True), "Dodongo's Cavern behind an adult's door: not by whether he finishes it")
    check(fits("InsideJabuJabuBelly", "DodongoCavern", True, True, frozenset()), "Dodongo's Cavern kept from a child's door")
    names = {e["names"][0]: int(h) for h, e in whole["by_actor"].items() if e.get("folder") == "DodongoCavern"}
    h = names["Dodongos Cavern King Dodongo Heart"]
    rule = lambda moved, on: ways_of(S.dungeon_rule(h, "DodongoCavern", S.PROGRESSION, frozenset(), True, True, True, True, False, False, moved, True, on))
    check(any(S.SL in w for w in rule("adult", False)) and not any(S.SL in w or S.BM in w for w in rule("adult", True)),
          "King Dodongo for adult Link: still by the Slingshot, or was not before: %r" % rule("adult", True))
    check(rule("child", True) == rule("child", False) and rule("either", True) == rule("either", False), "a child's, or either age's, rule changed")
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ("placement >= CHILD_TEMPLES_FROM, placement >= ADULT_DODONGO_FROM) if dungeon_on else None",
                 '_ADULT_DUNGEONS[0].get(d, {}).get("boss_heart") if placement >= ADULT_DODONGO_FROM else None)'):
        check(line in main_src, "the main part lacks: %s" % line)
    check(S.ADULT_DODONGO_FROM == 47 <= S.PLACEMENT, "the placement")
    logic = open(os.path.join(ROOT, "tools", "rando", "dungeon_logic.py"), encoding="utf-8").read()
    check('ADULT_BORROWS = ("Sticks", "Kokiri_Sword")' in logic and 'ADULT_DUNGEONS = ("Dodongos Cavern",)' in logic, "the logic tool's adult Dodongo's Cavern")
    print("FAIL" if failed else "PASS: adult Link's own ways in Dodongo's Cavern behind an adult's door")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
