"""The Archipelago world's logic (tools/rando/archipelago/willow_woods/logic.py) on made-up lists: no game, no Archipelago.

Checked: item names (a small key's tag by its dungeon, a key ring with Key rings, a Boss Key's tag, a progressive
family, two items of one word told apart); ids that stay the same and don't clash; the catalog's names over a
player's own; a rule's ways counted (tags, an upgrade's family, Tokens:N, an item counted as another); a rule met or
not; the goal (Triforce Hunt, Ganon); what a check may hold (a lesson's `only` spot: no other player's item); the
lessons' items chosen first; the pool and the checks that keep their items.

    python -I -B tests/test_ap_world_logic.py
"""
import collections
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ww_logic", ROOT / "tools" / "rando" / "archipelago" / "willow_woods" / "logic.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def loc(h, name, area, area_name, vanilla, rule, dungeon=False, shuffled=True, may_hold=None, group=None):
    return {"id": h, "name": name, "area": area, "area_name": area_name, "kind": "chest", "vanilla": vanilla, "position": None,
            "dungeon": dungeon, "shuffled": shuffled, "why": None if shuffled else "kept", "rule": rule, "may_hold": may_hold, "group": group}


KEY1, KEY2 = "Item_Dungeon_SmallKey@FireTemple#1", "Item_Dungeon_SmallKey@FireTemple#2"
ITEMS = {"Item_Hookshot": "Hookshot", "Item_Longshot": "Longshot", KEY1: "Small key", KEY2: "Small key",
         "Item_Dungeon_BossKey@FireTemple": "Boss key", "Item_Token_Gold": "Skulltula token", "Item_Bottle": "Bottle",
         "Item_Bottle_Milk": "Bottle Milk", "TBox_ArrowBundle_Medium": "Arrows", "TBox_ArrowBundle_Large": "Arrows",
         "TBox_Rupee_Green": "Green rupee", "Item_TriforcePiece": "Triforce Piece", "Obj_Heart_Piece": "Piece of Heart"}


def player_list(settings="placement 61", goal=None, keyrings=False, own=()):
    return {
        "version": 5, "settings": settings, "keyrings": keyrings, "goal": goal or {"kind": "ganon"},
        "progression": ["Item_Hookshot", "Item_Longshot", KEY1, KEY2, "Item_Bottle"], "counts_as": {"Item_Bottle_Milk": "Item_Bottle"},
        "own_dungeon": list(own), "groups": [], "items": ITEMS, "fixed": [],
        "locations": [
            loc("00000000000000a1", "Fire Temple: Chest (small key), room 1", "FireTemple", "Fire Temple", KEY1, [["Item_Hookshot", "Item_Longshot"]], True),
            loc("00000000000000a2", "Fire Temple: Chest (small key), room 2", "FireTemple", "Fire Temple", KEY2, [[KEY1, KEY2], ["Tokens:20"]], True),
            loc("00000000000000a3", "Market: Chest (green rupee)", "Market", "Market", "TBox_Rupee_Green", [["Item_Bottle"]], may_hold=["TBox_Rupee_Green", "Item_Token_Gold"]),
            loc("00000000000000a4", "Market: Chest (arrows)", "Market", "Market", "TBox_ArrowBundle_Medium", [[]], may_hold=["Item_Hookshot"]),
            loc("00000000000000a5", "Market: Chest (arrows) #2", "Market", "Market", "TBox_ArrowBundle_Large", [[]], shuffled=False),
        ],
        "pool": {KEY1: 1, KEY2: 1, "TBox_Rupee_Green": 1, "TBox_ArrowBundle_Medium": 1},
    }


def main():
    catalog = player_list()
    catalog["locations"][2]["name"] = "Market: Chest (green rupee), the catalog's name"
    p = L.Player(player_list(), catalog)
    check(p.name(KEY1) == p.name(KEY2) == "Fire Temple Small Key", "a small key's tag is not its dungeon's key: %r" % p.name(KEY1))
    check(L.Player(player_list(keyrings=True), catalog).name(KEY1) == "Fire Temple Key Ring", "Key rings: a tag is not its dungeon's ring")
    check(p.name("Item_Dungeon_BossKey@FireTemple") == "Fire Temple Boss Key", "a Boss Key's tag is not its dungeon's")
    check(p.name("Item_Hookshot") == "Hookshot" and p.name("Item_Longshot") == "Longshot", "without Progressive items the hookshots are not their own")
    pp = L.Player(player_list("placement 61 progressive 1"), catalog)
    check(pp.name("Item_Hookshot") == pp.name("Item_Longshot") == "Progressive Hookshot", "Progressive items: the hookshots are not one family")
    check(sorted({p.name("TBox_ArrowBundle_Large"), p.name("TBox_ArrowBundle_Medium")}) == ["Arrows", "Arrows (Medium)"],
          "two items of one word are not told apart: %r" % [p.name("TBox_ArrowBundle_Large"), p.name("TBox_ArrowBundle_Medium")])
    check(L.item_id("Hookshot") == L.item_id("Hookshot") != L.item_id("Longshot") and L.item_id("Hookshot") < 1 << 53, "an item's id")
    check(L.location_id("ffffffffffffffff") == (1 << 52) - 1, "a location's id is not its hash cut to 52 bits")
    items, locations = L.tables(catalog)
    check({"Fire Temple Small Key", "Fire Temple Key Ring", "Fire Temple Boss Key", "Progressive Hookshot", "Hookshot"} <= set(items),
          "the catalog's item names miss a way of naming: %r" % sorted(items))
    check(p.location_name["00000000000000a3"] == "Market: Chest (green rupee), the catalog's name", "a check is not named by the catalog")
    missing = player_list()
    missing["locations"][0]["id"] = "00000000000000ff"
    try:
        L.Player(missing, catalog)
        check(False, "a check missing from the catalog is let through")
    except ValueError:
        pass

    # ---- rules ----
    have = collections.Counter()
    count = lambda n: have[n]
    r_hook = pp.rule([["Item_Hookshot", "Item_Longshot"]])
    check(r_hook == [[(("Progressive Hookshot",), 2)]], "Progressive items: a way naming both hookshots is not two of the family: %r" % r_hook)
    have["Progressive Hookshot"] = 1
    check(not L.met(r_hook, count), "one hookshot meets a rule of two")
    have["Progressive Hookshot"] = 2
    check(L.met(r_hook, count), "two hookshots don't meet a rule of two")
    r_keys = p.rule([[KEY1, KEY2], ["Tokens:20"]])
    check(r_keys == [[(("Fire Temple Small Key",), 2)], [(("Skulltula token",), 20)]], "keys and tokens are not counted: %r" % r_keys)
    have.clear()
    have["Fire Temple Small Key"] = 1
    have["Skulltula token"] = 19
    check(not L.met(r_keys, count), "one key and 19 tokens meet a rule of two keys or 20 tokens")
    have["Skulltula token"] = 20
    check(L.met(r_keys, count), "20 tokens don't meet a rule of 20 tokens")
    r_bottle = p.rule([["Item_Bottle"]])
    have.clear()
    have["Bottle Milk"] = 1
    check(r_bottle == [[(("Bottle", "Bottle Milk"), 1)]] and L.met(r_bottle, count), "Talon's milk doesn't count as a bottle: %r" % r_bottle)
    check(L.met(p.rule([[]]), lambda n: 0), "a way of nothing is not met with nothing")
    check(p.rule(None) == p.rule([sorted(p.progression)]), "an unknown rule doesn't ask for every gating item")
    tri = L.Player(player_list(goal={"kind": "triforce", "pieces": 20}), catalog)
    check(tri.goal() == [[(("Triforce Piece",), 20)]] and tri.classification("Item_TriforcePiece") == "progression",
          "Triforce Hunt's goal is not its pieces: %r" % tri.goal())

    # ---- items: their kinds, where they go, the pool ----
    check(p.classification(KEY1) == "progression" and p.classification("Item_Token_Gold") == "progression",
          "a key or a token a rule counts is not progression")
    check(p.classification("Obj_Heart_Piece") == "useful" and p.classification("TBox_Rupee_Green") == "filler", "useful or filler")
    by = {x["id"]: x for x in p.data["locations"]}
    check(p.may_hold(by["00000000000000a1"]) == (None, True), "a check of any item")
    check(p.may_hold(by["00000000000000a3"]) == ({"Green rupee", "Skulltula token"}, True), "a check that may hold junk: %r" % (p.may_hold(by["00000000000000a3"]),))
    check(p.may_hold(by["00000000000000a4"]) == ({"Hookshot"}, False), "a check that holds no junk takes another player's item")
    lesson = dict(by["00000000000000a4"], only=True, may_hold=["Item_Hookshot", "TBox_Rupee_Green"])
    check(p.may_hold(lesson) == ({"Hookshot", "Green rupee"}, False), "an only spot takes another player's item")
    import random
    lp = player_list()
    lp["locations"][3].update(only=True, may_hold=["TBox_ArrowBundle_Medium", "TBox_Rupee_Green"])
    lp["locations"][2].update(only=True, may_hold=["TBox_Rupee_Green"])
    pool = ["TBox_Rupee_Green", "TBox_ArrowBundle_Medium", KEY1]
    chosen = L.Player(lp, catalog).only_spots(random.Random(1), pool)
    check([(x["id"], i) for x, i in chosen] == [("00000000000000a3", "TBox_Rupee_Green"), ("00000000000000a4", "TBox_ArrowBundle_Medium")]
          and pool == [KEY1], "the only spots are not given their items, the fewest choices first: %r" % [(x["id"], i) for x, i in chosen])
    lp["locations"][2]["may_hold"] = ["Item_Hookshot"]
    try:
        L.Player(lp, catalog).only_spots(random.Random(1), ["TBox_Rupee_Green"])
        check(False, "an only spot with nothing left is let through")
    except ValueError:
        pass
    check(dict(p.pool()) == {KEY1: 1, KEY2: 1, "TBox_Rupee_Green": 1, "TBox_ArrowBundle_Medium": 1}, "the pool: %r" % p.pool())
    check([x["id"] for x, _ in p.locked()] == ["00000000000000a5"], "a check that keeps its item is not locked")
    own = L.Player(player_list(own=["Item_Dungeon_SmallKey@FireTemple#1", "Item_Dungeon_SmallKey@FireTemple#2"]), catalog)
    check(dict(own.pool()) == {"TBox_Rupee_Green": 1, "TBox_ArrowBundle_Medium": 1} and len(own.locked()) == 3,
          "Own dungeon: the keys are not kept in their own chests: %r" % own.pool())
    shuffled = [x for x in own.data["locations"] if x["shuffled"] and x["id"] not in {y["id"] for y, _ in own.locked()}]
    check(len(shuffled) == sum(n for _, n in own.pool()), "the pool is not as large as the checks left to fill")
    old = player_list()
    old["version"] = 3
    try:
        L.Player(old, catalog)
        check(False, "a list of an older seed tool is let through")
    except ValueError:
        pass
    print("ok: the Archipelago world's logic")


if __name__ == "__main__":
    main()
