"""A seed from an Archipelago game's placements (rando_seed.py --ap-placements): made-up checks, no game.

Checked on rando_seed.ap_gives with a made-up <name>.apww.json: our own items go to their checks, another player's
item gets its look of its own (AP_ITEM; a shelf a junk stand-in the check may hold) and is listed (ap_lines); a check that stays is counted as place() counts it;
with Dungeon keys: Own dungeon a key the file leaves out stays in its chest; and it stops, writing nothing, on a file
of other settings, one that is not Willow Woods', one missing a check, one with a check that doesn't take part, and a
foreign item at a check with no junk to stand in. A game folder playing an Archipelago game (--ap-use, --ap-leave,
AP_GAME_FILE) and its stamp's mark. And that the seed tool takes Archipelago's result in place of the
shuffle and skips the magic swap and the item count for it.

    python -I -B tests/test_rando_ap_placements.py
"""
import collections
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


KEY = "Item_Dungeon_SmallKey"
SPOTS = {
    0xa1: ["KokiriForest", "TBox_Rupee_Red", False, None, "Obj_TBox_A", (1, 2, 3), ""],
    0xa2: ["DekuTree", KEY, True, None, "Obj_TBox_A", (1, 2, 3), ""],
    0xa3: ["Market", "Item_DekuStickBundle_Small", None, None, "pot", (4, 5, 6), ""],
    0xa4: ["Market", "TBox_Rupee_Green", False, "a mini-game's item", "Obj_TBox_A", (1, 2, 3), ""],
    0xa5: ["Market", "Item_Range_Bow", None, None, "gift", "a prize", ""],
    0xa6: ["Market", "TBox_Rupee_Blue", None, None, "shop", "a shelf", ""],
}
HOLDS = {0xa3: frozenset({"Item_DekuStickBundle_Small", "TBox_DekuNutBundle", "Item_Range_Bow"})}
SETTINGS = "placement 61 seed 1 chests 3"


def apww(placements, settings=SETTINGS, fmt=seed.AP_FORMAT):
    return {"format": fmt, "version": 1, "seed": "1", "slot": "Owner", "settings": settings, "placements": placements}


def run(data, keys_mode=2, holds=HOLDS):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "AP_1_P1_Owner.apww.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return seed.ap_gives(path, {h: list(s) for h, s in SPOTS.items()}, {}, 3, keys_mode, frozenset(), holds, {}, SETTINGS)


def stops(data, what, **kw):
    try:
        run(data, **kw)
    except SystemExit as e:
        check("Nothing written" in str(e.code), "%s: stopped without saying nothing was written: %s" % (what, e.code))
        return
    check(False, "%s is let through" % what)


def own(item):
    return {"item": item, "name": item, "player": "Owner", "game": "Willow Woods", "progression": False}


def other(name, player="Finder", prog=True):
    return {"item": None, "name": name, "player": player, "game": "ChecksFinder", "progression": prog}


def main():
    good = {"00000000000000a1": own("Item_Range_Bow"), "00000000000000a2": own(KEY + "@DekuTree#1"),
            "00000000000000a3": other("Map Width"), "00000000000000a5": other("Bomb Bag", "Second", False),
            "00000000000000a6": other("Cheese", "Finder")}
    gives, stays, foreign = run(apww(good))
    check(gives[0xa1] == "Item_Range_Bow" and gives[0xa2] == KEY + "@DekuTree#1", "our own items are not in their checks: %r" % gives)
    check(gives[0xa3] == gives[0xa5] == seed.AP_ITEM, "another player's item has not its look of its own: %r" % gives)
    check(gives[0xa6] == "TBox_Rupee_Green", "a shelf's other player's item has no junk stand-in it may sell: %r" % gives)
    check(foreign == {0xa3: ("Map Width", "Finder", seed.AP_ITEM, True, "Market"),
                      0xa5: ("Bomb Bag", "Second", seed.AP_ITEM, False, "Market"),
                      0xa6: ("Cheese", "Finder", "TBox_Rupee_Green", True, "Market")}, "the foreign items are not listed: %r" % foreign)
    os.environ["RANDO_TEST_AP_LOOK"] = "0"
    try:
        gives, _, _ = run(apww(good))
    finally:
        del os.environ["RANDO_TEST_AP_LOOK"]
    check(gives[0xa3] == "Item_DekuStickBundle_Small" and gives[0xa5] == "TBox_Rupee_Green",
          "RANDO_TEST_AP_LOOK=0: another player's item has no stand-in the check may hold: %r" % gives)
    check(seed.drops_more(seed.AP_ITEM, 0), "a pot or a Gold Skulltula may not drop another player's item")
    check(stays == collections.Counter({"a mini-game's item": 1}) and 0xa4 not in gives, "a check that stays is not counted as place() counts it")
    lines = seed.ap_lines(foreign)
    check(lines[0].startswith("#") and lines[1:] == ["00000000000000a3|Market|Map Width|Finder|1|" + seed.AP_ITEM,
                                                    "00000000000000a5|Market|Bomb Bag|Second|0|" + seed.AP_ITEM,
                                                    "00000000000000a6|Market|Cheese|Finder|1|TBox_Rupee_Green"], "ap_lines: %r" % lines)
    check(seed.ap_lines({1: ("A|B", "C|D", "TBox_Rupee_Green", False, "X")})[1] == "0000000000000001|X|A/B|C/D|0|TBox_Rupee_Green",
          "a | in a name is not taken out of the line")
    kept = dict(good)
    del kept["00000000000000a2"]
    gives, _, _ = run(apww(kept), keys_mode=1)
    check(gives[0xa2] == KEY, "Own dungeon: a key the file leaves out does not stay in its chest")
    stops(apww(kept), "a file missing a check")
    stops(apww(good, settings="placement 61 seed 2 chests 3"), "a file of other settings")
    stops(apww(good, fmt="something else"), "a file that is not Willow Woods'")
    stops(apww(dict(good, **{"00000000000000a4": own("Item_Range_Bow")})), "a file with a check that doesn't take part")
    stops(apww(good), "a foreign item at a check with no junk it may hold", holds={0xa3: frozenset({"Item_Range_Bow"})})
    check(seed.ap_stand_in(None, frozenset()) == "TBox_Rupee_Green", "a check of anything: not a green rupee")
    check(seed.ap_stand_in({"Item_Range_Bow", "Obj_Heart_Piece"}, frozenset({"Item_Range_Bow"})) == "Obj_Heart_Piece",
          "a check with no usual junk: not its first item the rules don't count")

    # ---- a game folder playing an Archipelago game: AP_GAME_FILE, its mark on the stamp ----
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "AP_1_P1_Owner.apww.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump(apww(good), f)
        mark = seed.ap_mark(src)
        check(mark.startswith("1-") and len(mark) == 12 and mark == seed.ap_mark(src), "an Archipelago game's mark: %r" % mark)
        with open(src, "a", encoding="utf-8") as f:
            f.write(" ")
        check(seed.ap_mark(src) != mark, "another placement file of the same seed has the same mark")
        game = os.path.join(d, "game")
        os.makedirs(game)
        check(seed.ap_use(game, src) == seed.ap_mark(src) and os.path.isfile(os.path.join(game, "rando", seed.AP_GAME_FILE)),
              "--ap-use does not put the game's file in the game folder")
        check(seed.ap_leave(game) and not os.path.exists(os.path.join(game, "rando", seed.AP_GAME_FILE))
              and os.path.isfile(os.path.join(game, "rando", seed.AP_GAME_FILE + ".left")), "--ap-leave does not set the file aside")
        check(not seed.ap_leave(game), "--ap-leave with no game says it left one")
        bad = os.path.join(d, "other.json")
        with open(bad, "w", encoding="utf-8") as f:
            json.dump({"format": "something else"}, f)
        try:
            seed.ap_mark(bad)
            check(False, "a file that is not Willow Woods' is given a mark")
        except ValueError:
            pass

    # ---- the seed tool's main takes it ----
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("gives, stays, spheres = ap_made or place(rng," in src, "the seed tool does not take Archipelago's result in place of the shuffle")
    check("if a.magic and not a.ap_placements:" in src, "the magic swap would move one of Archipelago's items")
    check("and not a.ap_placements:   # (Archipelago: our items may be in other worlds" in src, "the item count would stop an Archipelago seed")
    check("never = {h: [MAGIC_DOUBLE] for h in shelves} if a.magic else {}" in src, "the list does not keep the doubled magic off the shelves")
    check("if not a.ap_placements and not a.ap_export and os.path.isfile(ap_game):" in src, "a game folder's Archipelago game is not built from at each run")
    check('stamp = first + " archipelago " + ap_mark(a.ap_placements)' in src, "an Archipelago seed's stamp has not its mark: Play would take it for the plain seed")
    check(src.count("ap_settings_line, placement)") >= 1 and "kept_tokens, PROGRESSION, {k: v for k, v in COUNTS_AS.items() if k in PROGRESSION}, ap_settings_line," in src,
          "the list or the placements are compared with a stamp that has the mark")
    print("ok: a seed from Archipelago's placements")


if __name__ == "__main__":
    main()
