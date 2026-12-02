"""Ruto's Letter is an item of the shuffle and its place at the bottom of Lake Hylia a check (placement 53, the owner
2026-12-02: part of Quest rewards; "Rutos bottle should count" as a bottle, with what reaching King Zora takes, since
the bottle only empties when he takes the letter).
- The lake's object (Obj_Bottle_Letter of the child's Hyrule Field map) takes part as Lake Hylia's Fire Arrows do: a
  lying spot whose own item is the letter, asking for a child and the Silver Scale (the dive).
- Where the rules asked for the Silver Scale in the letter's place (an adult's three stones, the Door of Time shut,
  the checks behind King Zora), they ask for the letter itself.
- A shop's shelf holds neither filled bottle (the shops sell a bottle's contents into an empty bottle), nor does a
  Gold Skulltula or a pot drop one (as the Empty Bottle).
Game-free: read from the seed tool."""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = []
RUTO = "Item_Bottle_Letter"


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    check(getattr(S, "RUTO", None) == RUTO and getattr(S, "RUTO_FROM", None) == 53 <= S.PLACEMENT, "Ruto's Letter is no item of placement 53")
    check(getattr(S, "RUTO_SPOT", None) == 0x69478be843d2c62 and getattr(S, "RUTO_ACTOR", None) == "Obj_Bottle_Letter"
          and getattr(S, "RUTO_FOLDER", None) == "HyruleField", "the lake's letter is not the child's Hyrule Field map's object")
    check(getattr(S, "RUTO_NEED", None) == S.CHILD | {S.SSC}, "the lake's spot does not ask for a child and the Silver Scale")
    check(str(getattr(S, "RUTO_NAME", "")).startswith("Ruto's Letter, "), "the lake's check has no name of its own (the game's side reads its start)")
    check(S.CHECK_CODES.get(RUTO) == "RL", "the letter has no Tracker letters")
    menu = open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8").read()
    check('{"RL", "Ruto\'s Letter", {' in menu, "the Tracker tab does not know RL")
    check(RUTO in S.SKULLTULA_NEVER and "Item_Bottle_Milk" in S.SKULLTULA_NEVER, "a Gold Skulltula or a pot may drop a filled bottle")
    check(S.piece_holds(RUTO) and S.piece_holds("Item_Bottle_Milk"), "a lying spot may not hold a filled bottle")
    check(getattr(S, "SHELF_NEVER", None) == frozenset((RUTO, "Item_Bottle_Milk", "Item_Token_Gerudo")),   # (and the Gerudo's Card: tests/test_rando_gerudo_card_shuffle.py)
          "a shop's shelf may hold a filled bottle")
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("gyaml == RUTO_ACTOR" in seed, "a map's marks do not take the letter's object")
    check('KING_ZORA[0] = needs.get(gift_hash("diving")) if rutos else None' in seed, "King Zora's way is not the diving game's rule")
    check("holds[h] = (holds[h] if h in holds else every) - SHELF_NEVER" in seed, "the shelves are not kept from the filled bottles")

    # (what the letter takes: itself where it is shuffled; the Silver Scale as before where it is not)
    both = frozenset((S.SSC, RUTO, S.BB))
    check(S.letter_takes(both) == frozenset((RUTO,)), "a check behind King Zora does not ask for the shuffled letter")
    check(S.letter_takes(frozenset((S.SSC, S.BB))) == frozenset((S.SSC,)) and S.letter_takes(frozenset((S.BB,))) == frozenset(),
          "without the letter shuffled the rule is not placement 52's")
    was_as, was_progression, was_king = getattr(S, "LETTER_AS", None), S.PROGRESSION, getattr(S, "KING_ZORA", [None])[0]
    check(was_as == S.SSC, "the letter's stand-in is not the Silver Scale from the start")
    try:
        check(S.SSC in S.quest_need(S.ADULT, "ForestTemple") and RUTO not in S.quest_need(S.ADULT, "ForestTemple"),
              "an adult's rule is not the Silver Scale's without the letter shuffled")
        S.LETTER_AS = RUTO
        S.PROGRESSION = frozenset(was_progression) | both | {S.BOTTLE, S.HOOK}
        adult = S.quest_need(S.ADULT, "ForestTemple")
        check(RUTO in adult and S.SSC not in adult, "an adult's rule (the three stones) does not ask for the letter itself: %r" % (sorted(adult),))
        shut = S.shut_door(frozenset((S.BB, S.BM)), S.PROGRESSION)
        check(RUTO in shut and S.SSC not in shut, "the Door of Time shut does not ask for the letter itself: %r" % (sorted(shut),))
        check(S.shut_door(frozenset((S.BB,)), S.PROGRESSION) == frozenset((S.BB,)), "a way without the stones' items takes the letter")
        opened = S.door_need(S.ADULT | {RUTO, S.HOOK}, True)
        check(RUTO not in opened and S.HOOK in opened, "the Door of Time open still asks an adult for the letter: %r" % (sorted(opened),))
        # (the letter's bottle counts as a bottle with what reaching King Zora takes)
        S.KING_ZORA[0] = frozenset((S.BB,))
        need = frozenset((S.BOTTLE,))
        check(S.collect([(S.NONE, RUTO), (S.NONE, S.BB), (need, S.HOOK)]) == [[S.BB, RUTO], [S.HOOK]],
              "the letter's bottle is no bottle once King Zora can be reached")
        check(S.collect([(S.NONE, RUTO), (need, S.HOOK)]) == [[RUTO]], "the letter's bottle is a bottle before King Zora can be reached")
        check(S.HOOK in S.reach([RUTO, S.BB], [(need, S.HOOK)]) and S.HOOK not in S.reach([RUTO], [(need, S.HOOK)]),
              "reach does not count the letter's bottle with King Zora's way")
        S.KING_ZORA[0] = None
        check(S.collect([(S.NONE, RUTO), (S.NONE, S.BB), (need, S.HOOK)]) == [[S.BB, RUTO]], "the letter's bottle counts with no way to King Zora known")
    except (AttributeError, TypeError) as e:
        check(False, "the letter's rules are not made: %s" % e)
    finally:
        S.PROGRESSION = was_progression
        if was_as is not None:
            S.LETTER_AS = was_as
        if hasattr(S, "KING_ZORA"):
            S.KING_ZORA[0] = was_king
    # (the game's side: the lake's object picked up gives the seed's item, as the lake's Fire Arrows do; only at its own
    #  check, so that a letter from a chest near a lying Piece of Heart is not made that piece's item)
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    want = re.search(r'#define OOT_RUTO_CHECK "([^"]+)"', host)
    check(want is not None and getattr(S, "RUTO_NAME", "").startswith(want.group(1)), "the game's side does not know the lake's check by its name")
    check("#define OOT_RUTO_SPOT 0x%xULL" % 0x69478be843d2c62 in host, "the game's side does not know the lake's spot")
    check("!strncmp(kind, OOT_RUTO_CHECK, sizeof OOT_RUTO_CHECK - 1))" in host, "the lake's check is not read as a lying one")
    check("} else if (oot_is_ruto(name) && c->x[30] != 0x828d50acULL && oot_ruto_gives(gives, sizeof gives)) {" in host,
          "the lake's letter picked up does not give the seed's item")
    check("oot_checks[oot_piece_chosen].piece == OOT_RUTO_SPOT" in host and 'strcmp(out, "Item_Bottle_Letter")' in host,
          "the letter is renamed away from the lake's own check, or when the spot holds the letter itself")
    check("if (oot_is_ruto(name) ? !oot_ruto_gives(gives, sizeof gives) : !oot_piece_gives(gives, sizeof gives, oot_is_container(name))) return;" in host,
          "the get window at the lake does not name the seed's item")
    # (the Tracker: the letter is held from when it was got, also after King Zora took it: the save's IsGet flag, which
    #  the game's side sets at the letter's add whatever way it came)
    items = open(os.path.join(ROOT, "gpu", "vk", "oot_cheat_items.h"), encoding="utf-8").read()
    check('OOT_ITEM("Ruto\'s Letter", "Item_Bottle_Letter", 0)' in items, "the inventory has no row for Ruto's Letter")
    check("#define OOT_RUTO_GOT 0x170b5df2u" in host and 'if (!strcmp(name, "Item_Bottle_Letter")) {   /* (held once got' in host,
          "the letter is not counted as held by its IsGet flag")
    check('if (!strcmp(name, "Item_Bottle_Letter") && oot_gamedata_set_bool(c, OOT_RUTO_GOT, 1))' in host,
          "the letter's add does not set its IsGet flag")
    print("FAIL" if failed else "PASS: Ruto's Letter is an item of the shuffle")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
