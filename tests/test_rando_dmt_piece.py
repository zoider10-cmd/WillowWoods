"""Bug 178 (the owner, playing, 2026-11-30: "something i dont think should be in logic, it requires adult i believe"): Death
Mountain Trail's Piece of Heart by the Dodongo's Cavern exit asked for nothing.

The tables tie it to the other randomizer's "DMT Freestanding PoH", whose rule there was "can take damage, or the Hover Boots,
or an adult with a bean planted". The other randomizer has since said the remake removed the child's jump down and the Hover
Boots way, and left an adult with a planted bean alone (its commit be315b8, read in the survey of 2026-12-02). Two sources
agree, and asking for more is the safe side: a needed item there could not be reached by a child.

From placement 54 the check has a rule of its own (tools/rando/overworld_own.json, "from": 54), worked out by
overworld_logic.py for each group of settings into overworld_rules.json's "own_from". Older placements use what they did.
No game files.

python -I -B tests/test_rando_dmt_piece.py"""
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RANDO = os.path.join(ROOT, "tools", "rando")
sys.path.insert(0, RANDO)
import rando_seed as seed  # noqa: E402

PIECE = "09ecb6a0150fee97"
RULE = "is_adult and here(can_plant_bean and (plant_beans or has_explosives or Progressive_Strength_Upgrade))"


def table():
    with open(os.path.join(RANDO, "overworld_rules.json"), encoding="utf-8") as f:
        return json.load(f)["variants"]


class ThePieceByTheCavern(unittest.TestCase):
    def test_it_has_a_rule_of_its_own_from_placement_54(self):
        with open(os.path.join(RANDO, "overworld_own.json"), encoding="utf-8") as f:
            own = json.load(f)["rules"]
        self.assertIn(PIECE, own, "overworld_own.json has no rule for the piece")
        self.assertEqual((own[PIECE].get("from"), own[PIECE].get("region"), own[PIECE].get("rule")), (54, "Death Mountain", RULE))
        self.assertIn("178", own[PIECE].get("why", ""), "the rule does not say where it comes from")
        self.assertGreaterEqual(seed.PLACEMENT, 54)

    def test_every_group_of_settings_has_it_and_none_asks_for_nothing(self):
        for variant, v in table().items():
            with self.subTest(variant=variant):
                ways = v.get("own_from", {}).get("54", {}).get(str(int(PIECE, 16)))
                self.assertTrue(ways, "no ways worked out")
                self.assertTrue(all(way for way in ways), "a way asks for nothing: %r" % ways)

    def test_older_seeds_use_exactly_what_they_did(self):
        for variant in table():
            with self.subTest(variant=variant):
                self.assertEqual(seed.overworld_own(variant, 53), {h: w for h, w in seed.overworld_own(variant, 54).items()
                                                                   if h != int(PIECE, 16) or h in seed.overworld_own(variant, 53)} |
                                 ({int(PIECE, 16): seed.overworld_own(variant, 53)[int(PIECE, 16)]}
                                  if int(PIECE, 16) in seed.overworld_own(variant, 53) else {}))
                self.assertNotIn(int(PIECE, 16), seed.overworld_own(variant, 53))
                self.assertIn(int(PIECE, 16), seed.overworld_own(variant, 54))

    def test_the_seed_tool_asks_for_an_adult_there(self):
        # (with everything open the seed tool's rule is not "nothing", and every way has what becoming an adult takes or more)
        # (with Quest rewards the Goron's Bracelet is a gating item: without them the seed tool counts it as had by its own gift)
        made = seed.overworld_rule(seed.overworld_own("open,open,1", 54)[int(PIECE, 16)], frozenset(seed.PROGRESSION | seed.QUEST_GATES))
        self.assertIsNotNone(made)
        ways = list(made) if isinstance(made, seed.Either) else [made]
        self.assertTrue(all(len(way) > 0 for way in ways), "a way of the seed's rule asks for nothing: %r" % (ways,))


if __name__ == "__main__":
    unittest.main()
