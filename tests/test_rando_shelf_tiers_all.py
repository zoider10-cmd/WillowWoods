"""Every shelf of a family shows the tier it gives, not only a map's first three (bug 184: a shelf showed and named the
Golden Scale, and the sale gave the Silver one).

A map's versions for its shelves' tiers multiply by each shelf's family (SHELF_TIER_MOST of them a map); a shelf past those
kept its shuffled item's look. The game's side also answers a shelf's actor by name each time the map is read
(host/hos_main.c hos_oot_shelf_actor, bug 69), for each shelf named on a line of shelf_tiers.txt, three a line at most, and
only a line naming a real map is given versions. So the seed names the shelves past the versions on lines of their own
(shelf_tier_lines), each line's first field a name no map has; with SHELF_TIER_MOST or fewer the file is as it was.
Checked: what shelf_tier_lines writes, read as the game's side reads it, and that main keeps the shelves past the versions
for it. No game files.

    python -I -B tests/test_rando_shelf_tiers_all.py
"""
import os
import sys
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools", "rando"))
import rando_seed as seed  # noqa: E402
from srccut import between  # noqa: E402

SRC = open(seed.__file__, encoding="utf-8").read()
MARKET = "Banc/Market/Market_Child.bcett.byml.zs"


def read_as_the_game(text):
    """host/hos_main.c hos_oot_shelf_map's reading: {a shelf's actor: its item} registered (oot_tier_shelf_add, the first
    three of a line), and the lines a map's versions are asked by (their first field), with a line named twice dropped"""
    shelves, maps = {}, []
    for line in text.splitlines():
        if "|" not in line:
            continue
        rel, rest = line.split("|", 1)
        items, _, actors = rest.partition("|")
        items = [i for i in items.split(",") if i][:3]
        for actor, item in zip([a for a in actors.split(",") if a], items):
            shelves.setdefault(actor, item)
        if rel in [m for m, _ in maps]:
            maps = [(m, n) for m, n in maps if m != rel]
        elif items:
            maps.append((rel, len(items)))
    return shelves, dict(maps)


class ShelfTiersAll(unittest.TestCase):
    def test_every_shelf_named(self):
        held = ["Shop_Rando_bazaar_%d" % k for k in range(5)] + ["Shop_Rando_bombchu_1", "Shop_Rando_bombchu_6"]
        items = dict(zip(held, ["Item_Scale_Gold", "Item_Quiver_Large", "Item_Gauntlet_Gold", "Item_Longshot",
                                "Item_Wallet_Large", "Item_NutBag_Large", "Item_BombBag_Large"]))
        kokiri = ["Shop_Rando_kokiri_0", "Shop_Rando_kokiri_3"]
        items.update(zip(kokiri, ["Item_Scale_Gold", "Item_StickBag_Medium"]))
        most = seed.SHELF_TIER_MOST
        tier_maps = {MARKET: held[:most], "Banc/Kokiri/Kokiri_Shop.bcett.byml.zs": kokiri}
        more = {MARKET: held[most:], "Banc/Kokiri/Kokiri_Shop.bcett.byml.zs": []}
        text = seed.shelf_tier_lines(tier_maps, more, items)
        shelves, maps = read_as_the_game(text)
        self.assertEqual(items, shelves)   # (every shelf of a family named, with its item)
        self.assertEqual({MARKET: most, "Banc/Kokiri/Kokiri_Shop.bcett.byml.zs": 2},
                         {m: n for m, n in maps.items() if m.endswith(".zs")})   # (the versions asked as before)
        for line in text.splitlines():
            rel, items_field, actors_field = line.split("|")
            self.assertLessEqual(len(items_field.split(",")), 3)
            self.assertEqual(len(items_field.split(",")), len(actors_field.split(",")))
            if not rel.endswith(".zs"):
                self.assertNotIn(rel, maps.keys() & {MARKET})
        self.assertEqual(len(text.splitlines()), len(set(l.split("|")[0] for l in text.splitlines())))   # (no name twice)

    def test_as_before_with_few(self):
        tier_maps = {MARKET: ["Shop_Rando_bazaar_0", "Shop_Rando_bazaar_2"]}
        items = {"Shop_Rando_bazaar_0": "Item_Scale_Gold", "Shop_Rando_bazaar_2": "Item_Longshot"}
        self.assertEqual("%s|Item_Scale_Gold,Item_Longshot|Shop_Rando_bazaar_0,Shop_Rando_bazaar_2\n" % MARKET,
                         seed.shelf_tier_lines(tier_maps, {}, items))

    def test_main_keeps_the_rest(self):
        """main's versions loop: the shelves past SHELF_TIER_MOST kept for the list, the versions made for the first"""
        cut = between(SRC, "    # ---- the shelves of a family's maps", "    if a.quests:")
        made = []
        names = {"tier_maps": {MARKET: ["s%d" % k for k in range(5)], "Banc/Empty.bcett.byml.zs": []},
                 "SHELF_TIER_MOST": seed.SHELF_TIER_MOST, "changed": {MARKET: b""}, "tiers": {}, "lifts": {},
                 "scales": {}, "turns": {}, "tier_files": {}, "sizes": {},
                 "shelf_tier_maps": lambda data, held, *rest: made.append(list(held)) or {}}
        exec(textwrap.dedent(cut), names)
        self.assertEqual([["s0", "s1", "s2"]], made)
        self.assertEqual(["s3", "s4"], names["tier_more"][MARKET])
        self.assertNotIn("Banc/Empty.bcett.byml.zs", names["tier_maps"])
        self.assertIn("shelf_tier_lines(tier_maps, tier_more", SRC[SRC.index("\ndef main("):])

    def test_seeds_written_again(self):
        self.assertGreaterEqual(seed.FIXES_VERSION, 123)   # (a seed's shelf_tiers.txt written again at Play)


if __name__ == "__main__":
    unittest.main()
