"""A moved dungeon's way in (the owner's ask, 2026-11-28: the logic list's items 8 and 9; placement 45, DOORS_FROM).

Before, with Dungeon entrances a check of a dungeon behind another door asked for its old door's way in as well as the
new door's (item 8), and the new door's way was the fewest-item ways of that door's own dungeon's chests (item 9), which
counted items found deeper in (the Water Temple's Bow, the Shadow Temple's Hover Boots and Lens). Now:
- dungeon_rule(moved=...): a moved dungeon's own check asks of its own door only for being whoever does it: an adult
  (ADULT, the same marker the unmoved adult temples have, so the later steps, the Door of Time's and the hot rooms'
  tunic, go by it as before) or nothing (a child, or Dodongo's Cavern behind a door either age gets through);
- main puts a stand-in rule for each moved dungeon's door through every step a check of that place takes
  (dungeon_entries of the door's dungeon; an adult through the Deku Tree's or the well's door: ADULT), and that is the
  door's way (door_needs, door_access);
- seeds made before keep their items (the owner's placement-42 seed rewritten the same, compared).
Checked by dungeon_rule and by source. No game files.

python -I -B tests/test_rando_entrance_doors_exact.py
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
    check(S.DOORS_FROM == 45 <= S.PLACEMENT, "the placement")
    S.dungeon_table_for(S.PLACEMENT)
    table = json.load(open(os.path.join(ROOT, "tools", "rando", S.DUNGEON_RULES2_FILE), encoding="utf-8"))["by_actor"]
    first = lambda name: int([h for h, e in table.items() if e["names"][0] == name][0])
    prog = S.PROGRESSION | {S.NOCTURNE}
    # (dungeon_entries: the entries dungeon_rule always had)
    for area in ("ForestTemple", "WaterTemple", "ShadowTemple", "InsideTheDekuTree", "DodongoCavern", "BottomOfTheWell"):
        got, _ = S.dungeon_entries(area, prog)
        want = S.DUNGEON_ENTRY_SONGS.get(area, S.DUNGEON_ENTRY[area])
        check(got[0] == want, "%s's way in is not DUNGEON_ENTRY's: %r" % (area, got))
    # (the Forest Temple's first chest, nothing inside: its own door's way in, or being who does it)
    h = first("Forest Temple First Room Chest")
    rule = lambda moved: ways_of(S.dungeon_rule(h, "ForestTemple", prog, frozenset(), False, True, True, True, False, False, moved))
    check(rule(None) == [S.ADULT], "unmoved: not its door's way in: %r" % rule(None))
    check(rule("adult") == [S.ADULT] and rule("child") == [S.NONE] and rule("either") == [S.NONE], "moved: not the age alone: %r %r" % (rule("adult"), rule("child")))
    # (the Shadow Temple's: the three temples' items, MEDALS3, its old way in without the songs, gone once moved)
    s = first("Shadow Temple Map Chest")
    shut = S.PROGRESSION
    old = ways_of(S.dungeon_rule(s, "ShadowTemple", shut, frozenset(), False, True, True, True, False, False, None))
    new = ways_of(S.dungeon_rule(s, "ShadowTemple", shut, frozenset(), False, True, True, True, False, False, "adult"))
    check(all(w >= S.MEDALS3 for w in old) and not any(w >= {S.HAM, S.IRON} - set().union(*[]) and S.HAM in w and S.IRON in w for w in new),
          "moved, the Shadow Temple still asks for the three temples' items: %r" % new)
    check(all(w >= S.ADULT for w in new), "moved, the Shadow Temple's check does not ask to be an adult: %r" % new)
    # (the main part)
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ("doors_exact = placement >= DOORS_FROM and not a.no_logic",
                 "moved_to = {dungeon: door for door, dungeon in behind.items() if door != dungeon} if doors_exact else {}",
                 "door_keys[at_door] = key = (\"door\", at_door, age)",
                 "ins = dungeon_entries(at_door, PROGRESSION, placement >= WELL_FROM, placement >= BOTTLE_ENTRY_FROM)[0]",
                 "needs[key] = either(ins)",
                 "where = lambda h: spots[h][0] if h in spots else h[1]",
                 "door_needs = {door: needs.pop(key) for door, key in door_keys.items()}",
                 "door_access = {door: door_needs[door] if door in door_needs else entrance_access(needs, spots, door) for door in behind}"):
        check(line in main_src, "the main part lacks: %s" % line)
    pop = main_src.index("door_needs = {door: needs.pop(key)")
    check(main_src.index("needs = {h: gate(n, where(h)) for h, n in needs.items()}") < pop < main_src.index("for h, s in spots.items():", pop),
          "the doors' stand-ins are not taken out after the steps, before the checks are gone through")
    check(main_src[main_src.index("door_keys = {}"):pop].count("spots[h][0]") == 1, "a step between the stand-ins and their taking out reads spots[h][0] (where alone may)")
    print("FAIL" if failed else "PASS: a moved dungeon asks for its new door's own way in, and not its old door's")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
