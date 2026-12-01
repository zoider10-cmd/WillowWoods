"""Ruto's Letter (bug 182's seeds that can't be finished, 2026-11-30): the tables count it as held, so the Silver Scale, which
its place at Lake Hylia's bottom takes, could be put past King Zora. overworld_logic.py --letter works out, for each group of
settings, the checks that can't be reached without the letter ("letter" in overworld_rules.json). From placement 52 each of their
ways takes what the letter takes: seed.letter_takes, the one place to change when the letter is shuffled. No game files.

python -I -B tests/test_rando_letter_rule.py"""
import json
import os
import sys
import unittest

RANDO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "rando")
sys.path.insert(0, RANDO)
import rando_seed as seed  # noqa: E402


class Letter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(RANDO, "overworld_rules.json"), encoding="utf-8") as f:
            cls.table = json.load(f)["variants"]

    def test_every_group_of_settings_has_the_checks_past_king_zora(self):
        for variant, v in self.table.items():
            with self.subTest(variant):
                actors, named = seed.letter_checks(variant)
                fountain = {int(h) for h, e in v["by_actor"].items() if e["folder"] == "ZoraFountain"}
                self.assertTrue(fountain and fountain <= actors)
                self.assertIn(int("d0ee852c5e8a8bea", 16), actors, "our own rule there")
                domain = {int(h) for h, e in v["by_actor"].items() if e["names"] == ["ZR Near Freestanding PoH"]}
                self.assertFalse(domain & actors, "before King Zora")
                if variant.split(",")[2] == "0":   # (the Door of Time shut: an adult takes the three stones, and so the letter)
                    self.assertIn("GC Rolling Goron as Adult", named)

    def test_each_of_their_ways_takes_what_the_letter_takes(self):
        progression = frozenset((seed.SSC, seed.BB, seed.ZL))
        rule = seed.either([frozenset((seed.BB, seed.ZL)), frozenset((seed.SSC,))])
        got = seed.letter_rule(rule, progression)
        self.assertTrue(all(seed.SSC in way for way in got))
        self.assertEqual({seed.BB, seed.SSC, seed.ZL}, set(seed.letter_rule(frozenset((seed.BB, seed.ZL)), progression)))
        self.assertEqual(rule, seed.letter_rule(rule, frozenset((seed.BB, seed.ZL))), "the Scale isn't shuffled")
        self.assertIsNone(seed.letter_rule(None, progression))

    def test_the_rules_of_new_seeds_use_it(self):
        with open(seed.__file__, encoding="utf-8") as f:
            source = f.read()
        self.assertIn("if placement >= PLAY_RULES_FROM and (name in letter_named if name else h in letter_actors):", source)
        self.assertIn("made = letter_rule(made, PROGRESSION)", source)


if __name__ == "__main__":
    unittest.main()
