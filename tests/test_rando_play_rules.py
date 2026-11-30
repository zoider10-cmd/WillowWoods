"""Bugs 175 and 176 (the owner, playing, 2026-11-30): checks whose rule was another place's, or their area's easiest one.
From placement 52 each has a rule of its own, in the owner's words (tools/rando/overworld_own.json, "from": 52), worked out by
overworld_logic.py for each group of settings into overworld_rules.json's "own_from". Older placements use what they did. No
game files.

python -I -B tests/test_rando_play_rules.py"""
import hashlib
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RANDO = os.path.join(ROOT, "tools", "rando")
sys.path.insert(0, RANDO)
import rando_seed as seed  # noqa: E402

BOMBS, LULLABY, STORMS = {"Bomb Bag"}, {"Ocarina", "Zeldas Lullaby"}, {"Ocarina", "Song of Storms"}
BRACELET = {"Progressive Strength Upgrade"}
# {an actor's hash: (its check, its ways with the forest, the gate and the Door of Time open, as item names)}
WANT = {
    "53f785f5fb342fa0": ("Hyrule Castle Pot #5", [BOMBS | STORMS]),
    "454abd719a4419d6": ("Hyrule Castle Pot #6", [BOMBS | STORMS]),
    "69e1cb97319bdc36": ("Hyrule Field Pot #8", [BOMBS]),
    "3402f3c6ed4ed974": ("Hyrule Field Pot #9", [BOMBS]),
    "48ac6ea5f7ecb229": ("Hyrule Field Pot #10", [BOMBS]),
    "0dedcb2381194e4c": ("Hyrule Field Pot #11", [BOMBS]),
    "81f54651e44c00b4": ("Goron City Pot #2", [set()]),
    "5721af9bb3c4fabb": ("Goron City Pot #4", [set()]),
    "64624a06ede811cd": ("Goron City Pot #7", [set()]),
    "eb4b316000a26034": ("Goron City Pot #8", [set()]),
    "8f48717b5bdcac43": ("Goron City Pot #5", [LULLABY]),
    "dbe2df96a63dee50": ("Goron City Pot #10", [LULLABY]),
    "49d90141ceaf30d5": ("Goron City Pot #11", [LULLABY]),
    "45a78b80847f72ae": ("Goron City Pot #13", [BOMBS, BRACELET]),
}
OLDER = "cf021dc8e87919434fd96c6142ff993378917f8078c565a3aa7cc37ab522cf96"


def table():
    with open(os.path.join(RANDO, "overworld_rules.json"), encoding="utf-8") as f:
        return json.load(f)["variants"]


class PlayRules(unittest.TestCase):
    def ways(self, variant, h):
        return [set(w) for w in table()[variant]["own_from"]["52"][str(int(h, 16))]]

    def test_each_asks_for_what_the_owner_said_with_all_open(self):
        for h, (name, want) in WANT.items():
            with self.subTest(name):
                got = self.ways("open,open,1", h)
                self.assertEqual(sorted(map(sorted, want)), sorted(map(sorted, got)))

    def test_every_group_of_settings_has_each_rule_and_never_less(self):
        for variant, v in table().items():
            for h, (name, want) in WANT.items():
                with self.subTest(variant=variant, check=name):
                    got = v["own_from"]["52"][str(int(h, 16))]
                    self.assertTrue(got, "it can never be reached")
                    for way in got:
                        self.assertTrue(any(w <= set(way) for w in want), way)

    def test_older_seeds_use_exactly_what_they_did(self):
        parts = {k: {p: v[p] for p in ("by_actor", "named", "own")} for k, v in table().items()}
        self.assertEqual(OLDER, hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest())
        for variant in table():
            older = seed.overworld_own(variant, 51)
            newer = seed.overworld_own(variant, 52)
            self.assertEqual(seed.overworld_table(variant)[2], older)
            self.assertEqual({int(h, 16) for h in WANT}, set(newer) - set(older))
            self.assertEqual(older, {h: newer[h] for h in older})

    def test_new_seeds_use_them(self):
        self.assertGreaterEqual(seed.PLACEMENT, 52)
        self.assertEqual(52, seed.PLAY_RULES_FROM)
        with open(seed.__file__, encoding="utf-8") as f:
            source = f.read()
        self.assertIn("over_own = overworld_own(", source)

    def test_the_seed_tool_keeps_each_item_they_name(self):
        # (it leaves out one that no seed asks for, such as the Fire Arrows: a rule that names one is easier than it says)
        items = {name: seed.DUNGEON_AP_ITEMS[(name, 1)] for name in BOMBS | LULLABY | STORMS | BRACELET}
        for h, (name, want) in WANT.items():
            with self.subTest(name):
                made = seed.overworld_rule(seed.overworld_own("open,open,1", 52)[int(h, 16)], frozenset(items.values()))
                got = list(made) if isinstance(made, seed.Either) else [made]
                self.assertEqual({frozenset(items[i] for i in way) for way in want}, set(got))
                for item in (i for way in got for i in way):
                    self.assertIn(item, seed.CHECK_CODES, "the Tracker can't say it")

    def test_each_rule_says_where_it_comes_from(self):
        with open(os.path.join(RANDO, "overworld_own.json"), encoding="utf-8") as f:
            own = json.load(f)["rules"]
        self.assertEqual(set(WANT), {h for h, e in own.items() if e.get("from") == 52})
        for h in WANT:
            self.assertIn("owner 2026-11-30", own[h]["why"])


if __name__ == "__main__":
    unittest.main()
