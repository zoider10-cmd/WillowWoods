"""Shuffle the Gerudo's Card (rando_gerudo_card; bug 189's second half, the owner's choice 2026-12-02: "the card is a shortcut").

In this game the fortress goes by the quest SageOfSpirit's step, and the carpenters' rescue itself takes it to Step02
(share/design-gerudo-card.md). So the card shuffled gates nothing: the rescue still makes the Gerudo friendly, and the card,
found anywhere, does too without the rescue (host/hos_main.c oot_gerudo_card, tests/test_rando_gerudo_card_held.py). What
the setting does: the rescue's hand-over (Dm_Gerudo_0025) is a check of its own, "the carpenters' thanks", giving the seed's
item, and the card is an item of the pool. The logic does not change, so no seed can be made unbeatable by it.

Read from the seed tool: no game files, no game run.

python -I -B tests/test_rando_gerudo_card_shuffle.py
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
failed = 0


def check(ok, why):
    global failed
    if not ok:
        failed += 1
        print("FAIL: %s" % why)


def main():
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check(hasattr(S, "CARD_GIFT") and hasattr(S, "CARD"), "the seed tool has no gift for the Gerudo's Card (CARD, CARD_GIFT)")
    if not (hasattr(S, "CARD_GIFT") and hasattr(S, "CARD")):
        print("FAIL")
        return 1
    g = S.CARD_GIFT
    check(S.CARD == "Item_Token_Gerudo" and (g.key, g.flow, g.olds, g.item, g.area, g.when) ==
          ("gerudo_card", "Dm_Gerudo_0025", (S.CARD,), S.CARD, "GerudoFortress", "card"),
          "the gift is not the rescue's hand-over of the card in the fortress (%r)" % (g,))
    check(g.name == "the carpenters' thanks" and g.need == S.GROWN, "its name, or its rule where the tables have none (an adult's), changed: %r" % (g,))
    check(S.CARD not in S.PROGRESSION, "the card is a gating item: the logic was to stay as it is (the rescue still opens the fortress)")
    # where the card may be: no shop's shelf (its look and its sale are not known), no Gold Skulltula or pot (not a drop's item);
    # a Piece of Heart lying in the world may give it (the add renamed: the pouch holds the card)
    # (a shop's shelf may: seen 2026-12-02 on the Kokiri shop's, its banner, "Gerudo Pass", its words and its price)
    check(S.CARD not in S.SHELF_NEVER, "a shop's shelf may not hold the card")
    check(not S.drop_may(S.CARD, frozenset(S.PROGRESSION), False, False, 53) and S.drop_may(S.CARD, frozenset(S.PROGRESSION), False, False, 54),
          "a Gold Skulltula or a pot drops the card before placement 54, or not from it (tests/test_rando_drops_more.py)")
    check(S.piece_holds(S.CARD), "a Piece of Heart lying in the world may not give the card")
    check("gerudo_card" in S.GIFT_PLACES and S.GIFT_PLACES["gerudo_card"][0] == "A", "the Tracker has no place for the check, or not an adult's")
    # its rule: the cells' rule of the tables, without the ways that already count the card (it is what the rescue gives)
    ways = [{"Bomb Bag": 1, "Progressive Hookshot": 2}, {"Boomerang": 1, "Gerudo Membership Card": 1, "Kokiri Sword": 1},
            {"Dins Fire": 1, "Gerudo Membership Card": 1}]
    check(S.card_rescue_ways(ways) == [{"Bomb Bag": 1, "Progressive Hookshot": 2}], "a way that counts the card is kept for the rescue that gives it")
    check(S.card_rescue_ways([{"Gerudo Membership Card": 1}]) == [] and S.card_rescue_ways(None) == [], "no way left, or no table, is not an empty list")
    check(isinstance(S.CARD_CELL, int) and "card_rescue_ways(over.get(CARD_CELL))" in src, "the rule is not taken from a cell's key in the tables")
    # the setting: read from the options file, a switch of the command line, on the stamp's first line (it moves items)
    with tempfile.TemporaryDirectory(prefix="rando-card-") as tmp:
        (Path(tmp) / "hookshot_options.ini").write_text("rando_on=1\nrando_gerudo_card=1\n", encoding="utf-8")
        check(S.settings(tmp).get("rando_gerudo_card") == 1, "rando_gerudo_card is not read from the options file")
        (Path(tmp) / "hookshot_options.ini").write_text("rando_on=1\n", encoding="utf-8")
        check(S.settings(tmp).get("rando_gerudo_card") == 0, "rando_gerudo_card is not 0 where the file does not say")
    check('p.add_argument("--gerudo-card", action="store_true"' in src and 'a.gerudo_card = a.gerudo_card or ini["rando_gerudo_card"] == 1' in src,
          "the setting is not read (--gerudo-card, rando_gerudo_card)")
    check('(" gerudo card 1" if a.gerudo_card else "")' in src and " gerudo card 1" not in S.QOL_STAMP,
          "the setting is not on the stamp's first line: the same seed number with and without it would be one seed")
    check("    if a.gerudo_card:   # (Shuffle the Gerudo's Card" in src and "gifts[gift_hash(CARD_GIFT.key)] = CARD_GIFT" in src and
          'spots[gift_hash(CARD_GIFT.key)] = [CARD_GIFT.area, CARD_GIFT.item, None, None, "gift", CARD_GIFT.name, ""]' in src,
          "with the setting the gift is not a spot of the shuffle, holding the card")
    start = "    if a.gerudo_card:   # (Shuffle the Gerudo's Card"
    block = src[src.index(start):src.index("    magic_chest = None", src.index(start))] if start in src else ""
    check("PROGRESSION" not in block, "the setting makes the card a gating item")
    print("FAIL" if failed else "PASS: the Gerudo's Card shuffled, a shortcut")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
