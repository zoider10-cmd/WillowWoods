"""A rule that needs bombchus asks for Bombchus found, not the Bomb Bag alone (bug 209, the owner's yes 2026-12-04).

The engine's has_bombchus is the Bomb Bag and a way to have bombchus: a shop's Buy Bombchu, or a "Bombchu Drop", which
the Market's Bombchu Bowling gives as an event. Those were held without asking, so the Kakariko watchtower's Gold
Skulltula (Slingshot or bombchus) came out in logic with the Bomb Bag alone. chu_held holds the shops' ways only with the
tried "Bombchus"; chu_fixed leaves the Bowling's drop out of the sweep's fixed places the same way.

Game-free: the two helpers on made-up counts and places.

    python -I -B tests/test_rando_bombchu_rules.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import dungeon_logic as D  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    if not hasattr(D, "chu_held") or not hasattr(D, "chu_fixed"):
        print("FAIL: the logic holds the engine's ways to have bombchus always: a bombchu rule is the Bomb Bag alone")
        return 1
    check(("Bombchus", 1) in D.TRIED, "Bombchus is not an item the rules try")
    always = {"Buy Bombchu (5)": 9, "Buy Bombchu (20)": 9, "Bombchus (10)": 9, "Buy Deku Nut (5)": 9}
    bag = D.chu_held(dict(always, **{"Bomb Bag": 1}), {"Bomb Bag": 1})
    check(not any(v for k, v in bag.items() if k.startswith(D.CHU_SOURCES)) and bag["Buy Deku Nut (5)"] == 9 and bag["Bomb Bag"] == 1,
          "with the Bomb Bag alone a way to have bombchus is held: %r" % bag)
    chus = D.chu_held(dict(always, **{"Bomb Bag": 1, "Bombchus": 1}), {"Bomb Bag": 1, "Bombchus": 1})
    check(chus["Buy Bombchu (5)"] and chus["Bombchus (10)"], "with Bombchus found no way to have them is held: %r" % chus)
    fixed = {"Market Bombchu Bowling Bombchus": "Bombchu Drop", "Forest Temple Key": "Small Key (Forest Temple)", "Nothing": None}
    check(D.chu_fixed(fixed, {"Bomb Bag": 1}) == {"Forest Temple Key": "Small Key (Forest Temple)", "Nothing": None},
          "the Bowling's Bombchu Drop is swept without Bombchus found")
    check(D.chu_fixed(fixed, {"Bombchus": 1}) == fixed, "with Bombchus found a fixed place is left out")
    print("FAIL" if failed else "PASS: a bombchu rule asks for Bombchus found, not the Bomb Bag alone")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
