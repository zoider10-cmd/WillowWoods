"""The Water Temple's Boss Key chest asks for the Longshot (placement 54; the survey of 2026-12-02, the other randomizer's
e5d8db0).

The way to the temple's north basement goes by a target above its door, about 14 m from the platform by their measure of the
map files; the Hookshot reaches 10 m, the Longshot 20. Their rule for that way is now the Longshot. Our table
(dungeon_rules_25.json) already asks two Hookshot tiers of the Gold Skulltula and the pots there (their rules are pooled with
stricter ones), but the Boss Key chest had two ways with one. From placement 54 every way of that chest asks for the Longshot
(WATER_LONG); seeds made before keep theirs. Not played here or, by their commit, there: asking for more is the safe side.
No game files.

python -I -B tests/test_rando_water_long.py"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
failed = 0
CHEST = 10378828369334876242
HOOK = "Progressive Hookshot"


def check(ok, why):
    global failed
    if not ok:
        failed += 1
        print("FAIL: %s" % why)


def tiers(entry):
    return [[w.get(HOOK) for w in part] for part in entry if part]


def main():
    check(getattr(S, "WATER_LONG_FROM", None) == 54 <= S.PLACEMENT and getattr(S, "WATER_LONG", None) == frozenset((CHEST,)),
          "the seed tool has no WATER_LONG of placement 54 with the Boss Key chest")
    with open(ROOT / "tools" / "rando" / "dungeon_rules_25.json", encoding="utf-8") as f:
        whole = json.load(f)
    for part in ("by_actor", "ms_by_actor"):
        e = whole[part][str(CHEST)]
        check(e["names"] == ["Water Temple Boss Key Chest"] and 1 in [w.get(HOOK) for w in e["ways"]],
              "%s: the table's own rule for the chest is not the one this was written for" % part)
    if not hasattr(S, "WATER_LONG"):
        print("FAIL")
        return 1
    for master in (False, True):
        S.dungeon_table_for(53, master)
        before = S.dungeon_table()[CHEST]
        check(any(1 in t for t in tiers(before)), "placement 53 (sword %s): the chest's rule changed for a seed made before" % master)
        whole_before = dict(S.dungeon_table())
        S.dungeon_table_for(54, master)
        after = S.dungeon_table()[CHEST]
        check(all(t == 2 for part in tiers(after) for t in part) and tiers(after), "placement 54 (sword %s): a way of the chest asks for less than the Longshot: %r" % (master, tiers(after)))
        check([[{k: v for k, v in w.items() if k != HOOK} for w in part] if part else part for part in after] ==
              [[{k: v for k, v in w.items() if k != HOOK} for w in part] if part else part for part in before],
              "placement 54: something besides the Hookshot's tier changed in the chest's rule")
        check({h: v for h, v in S.dungeon_table().items() if h != CHEST} == {h: v for h, v in whole_before.items() if h != CHEST},
              "placement 54: another check's rule changed")
        S.dungeon_table_for(53, master)
        check(S.dungeon_table()[CHEST] == before, "going back to placement 53 does not give its rule back (the table is not read again)")
    S.dungeon_table_for(S.PLACEMENT)
    print("FAIL" if failed else "PASS: the Water Temple's Boss Key chest asks for the Longshot")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
