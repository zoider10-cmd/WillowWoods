"""The list for Archipelago (tools/rando/ap_export.py, rando_seed.py --ap-export): made-up checks, no game.

Checked: a rule's ways as lists (a plain rule one way, an Either its ways, a way of nothing kept as [], an unknown
rule null); a check that stays (its own reason, Chests: Overworld leaving a dungeon's, Dungeon keys: Off leaving a
key) is listed but not shuffled and its item not in the pool; the pool counts the shuffled checks' items; a check's
may_hold and group; names readable and unique: the seed tool's words for a check, else its kind's, and checks
that would share a name numbered by place (a hash's end for one with no place); the file is JSON that loads back.
And that the seed tool's option is read only: it sets --dry-run, and its hook comes before the placing; and that it
turns Dungeon entrances and Boss shuffle off (the owner's choices, 2026-12-04).

    python -I -B tests/test_rando_ap_export.py
"""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import srccut  # noqa: E402

spec = importlib.util.spec_from_file_location("ap_export", ROOT / "tools" / "rando" / "ap_export.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)


class Either(tuple):   # (as rando_seed.Either: a tuple of frozensets)
    pass


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


KEY = "Item_Dungeon_SmallKey"
SPOTS = {
    0x1111111111aaaaaa: ["KokiriForest", "Item_Rupee", False, None, "Obj_TBox_A", (1, 2, 3), ""],
    0x2222222222bbbbbb: ["DekuTree", "Item_Range_SlingShot", True, None, "Obj_TBox_B", (1, 2, 3), ""],
    0x3333333333cccccc: ["DekuTree", KEY, True, None, "Obj_TBox_A", (1, 2, 3), ""],
    0x4444444444dddddd: ["Market", "Item_Rupee", None, None, "gift", "the bombchu game's prize", ""],
    0x5555555555eeeeee: ["KokiriForest", "Item_Token_Gold", None, None, "skulltula", (4, 5, 6), ""],
    0x6666666666ffffff: ["KokiriForest", "Item_Rupee", False, "a mini-game's item", "Obj_TBox_A", (1, 2, 3), ""],
    0x7777777777000000: ["TempleOfTime", "Item_Melody_TimeSong", None, None, "song", "Song of Time", ""],
}
NEEDS = {
    0x1111111111aaaaaa: frozenset(),
    0x2222222222bbbbbb: frozenset({"Item_Sword", "Item_Shield"}),
    0x4444444444dddddd: Either((frozenset({"Item_Bomb"}), frozenset({"Item_Hookshot", "Tokens:10"}))),
    0x5555555555eeeeee: Either((frozenset(), frozenset({"Item_Bomb"}))),
}


def export(which=3, keys_mode=1):
    return ap.build(SPOTS, NEEDS, which, keys_mode, ("Item_Dungeon_SmallKey",), frozenset(),
                    {0x5555555555eeeeee: frozenset({"Item_Token_Gold", "Item_Rupee"})},
                    [("songs", frozenset({"Item_Melody_TimeSong"}), frozenset({0x7777777777000000}))],
                    {}, [(frozenset({"Item_Bomb"}), "Item_Token_Gold")], frozenset({"Item_Bomb", "Item_Hookshot"}),
                    {"Item_Bottle_Milk": "Item_Bottle"}, "placement 61 chests 3", {"KokiriForest": "Kokiri Forest"},
                    lambda item: {"Item_Rupee": "Rupees"}.get(item, item))


def main():
    e = export()
    by = {x["id"]: x for x in e["locations"]}
    check(len(by) == len(SPOTS), "not every spot is listed")
    check(by["1111111111aaaaaa"]["rule"] == [[]], "a rule of nothing is not one way of nothing: %r" % by["1111111111aaaaaa"]["rule"])
    check(by["2222222222bbbbbb"]["rule"] == [["Item_Shield", "Item_Sword"]], "a plain rule is not one sorted way")
    check(by["4444444444dddddd"]["rule"] == [["Item_Bomb"], ["Item_Hookshot", "Tokens:10"]], "an Either's ways are not listed with its tokens")
    check(by["5555555555eeeeee"]["rule"] == [[], ["Item_Bomb"]], "an Either with a way of nothing lost it")
    check(by["3333333333cccccc"]["rule"] is None, "a check the rules do not know is not null")
    check(not by["6666666666ffffff"]["shuffled"] and by["6666666666ffffff"]["why"] == "a mini-game's item", "a spot that stays is shuffled")
    check(e["pool"] == {"Item_Range_SlingShot": 1, KEY: 1, "Item_Rupee": 2, "Item_Token_Gold": 1, "Item_Melody_TimeSong": 1},
          "the pool is not the shuffled checks' items: %r" % e["pool"])
    check(by["5555555555eeeeee"]["may_hold"] == ["Item_Rupee", "Item_Token_Gold"], "a Gold Skulltula's may_hold is lost")
    check(by["7777777777000000"]["group"] == "songs" and e["groups"] == [{"name": "songs", "items": ["Item_Melody_TimeSong"]}], "the songs' group is lost")
    check(e["own_dungeon"] == [KEY], "Own dungeon's items are not listed")
    check(e["fixed"] == [{"rule": [["Item_Bomb"]], "item": "Item_Token_Gold"}], "a kept token is not listed as fixed")
    check(by["1111111111aaaaaa"]["name"] == "Kokiri Forest: Chest (Rupees) #1" and by["6666666666ffffff"]["name"] == "Kokiri Forest: Chest (Rupees) #2",
          "two chests of one name are not numbered by place: %r" % [by[h]["name"] for h in ("1111111111aaaaaa", "6666666666ffffff")])
    check(by["4444444444dddddd"]["name"] == "Market: the bombchu game's prize", "a gift's name: %r" % by["4444444444dddddd"]["name"])
    check(by["5555555555eeeeee"]["name"] == "Kokiri Forest: Gold Skulltula" and by["5555555555eeeeee"]["position"] == [4.0, 5.0, 6.0],
          "a Gold Skulltula's name or place: %r" % by["5555555555eeeeee"])
    named = ap.build(SPOTS, NEEDS, 3, 1, (), frozenset(), {}, [], {}, [], frozenset(), {}, "", {"KokiriForest": "Kokiri Forest"},
                     lambda i: i, lambda h, s: "Gold Skulltula, by the Lost Woods exit" if s[4] == "skulltula" else None)
    check({x["id"]: x["name"] for x in named["locations"]}["5555555555eeeeee"] == "Kokiri Forest: Gold Skulltula, by the Lost Woods exit",
          "the seed tool's words for a check are not its name")
    check(export(which=1)["locations"] and not {x["id"]: x for x in export(which=1)["locations"]}["2222222222bbbbbb"]["shuffled"],
          "Chests: Overworld shuffles a dungeon's chest")
    off = export(keys_mode=0)
    check(KEY not in off["pool"] and not off["own_dungeon"], "Dungeon keys: Off shuffles a key")
    check([x["name"] for x in export(which=2)["locations"]] == [x["name"] for x in e["locations"]], "a check's name changes with a setting")
    gifts = {0x9999999999aaaaaa: ["Market", "Item_Rupee", None, None, "gift", "a prize", ""],
             0x8888888888bbbbbb: ["Market", "Item_Rupee", None, None, "gift", "a prize", ""]}
    names = sorted(x["name"] for x in ap.build(gifts, {}, 3, 1, (), frozenset(), {}, [], {}, [], frozenset(), {}, "", {}, lambda i: i)["locations"])
    check(names == ["Market: a prize [aaaaaa]", "Market: a prize [bbbbbb]"], "two places without a place are not told apart by their hashes: %r" % names)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "ap.json")
        ap.write(path, e)
        check(json.load(open(path, encoding="utf-8")) == e, "the file does not load back as written")

    # ---- the seed tool's option reads only ----
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("    if a.ap_export:   # (only reads" in srccut.between(src, "    a = p.parse_args()\n", "    stop_if_cut_short(", "rando_seed.py"),
          "--ap-export does not set --dry-run right after the arguments")
    ini_part = srccut.between(src, "    a.entrances = ini[", "    a.keyrings = ", "rando_seed.py")
    check("if (a.ap_export or a.ap_placements) and a.entrances:" in ini_part and "a.entrances, a.entrance_mix = 0, False" in ini_part,
          "--ap-export does not turn Dungeon entrances off (the owner's choice: Archipelago games keep the dungeons' own doors)")
    check("if (a.ap_export or a.ap_placements) and a.boss_shuffle:" in ini_part and "a.boss_shuffle = False" in ini_part,
          "--ap-export does not turn Boss shuffle off (the owner's choice: Archipelago games keep the dungeons' own bosses)")
    hook, placing = src.index("    if a.ap_export:   # (Archipelago"), src.index("        gives, stays, spheres = ap_made or place(rng,")
    check(hook < placing and "return\n" in src[hook:placing], "the export does not stop before the placing")
    print("ok: the Archipelago list")


if __name__ == "__main__":
    main()
