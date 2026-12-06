"""Triforce Hunt (the owner, 2026-12-03; share/design-triforce-hunt.md): 10 to 50 Triforce Pieces in the shuffle, the seed won
by finding the number required. Game-free: the seed tool's own functions on made-up spots.
- the two settings give the pieces in the seed and the pieces required (never more than there are);
- the pieces take the places of junk that takes part, the smallest rupees first, and say so when there is too little;
- place(), with the logic, puts every piece where Link can come with everything, never where a rule can't be met, and never
  on a spot that can't hold one yet (a shelf, a scrub's sale); a Gold Skulltula, a pot and a lying Piece of Heart can;
- the settings are in the stamp (another count, another seed) and the game's side is told the two numbers.

    python -I -B tests/test_rando_triforce_hunt.py
"""
import os
import random
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    for name in ("TRIFORCE_ITEM", "TRIFORCE_COUNTS", "triforce_numbers", "triforce_take", "triforce_holds", "TRIFORCE_FILE"):
        if not hasattr(S, name):
            print("FAIL: the seed tool has no %s" % name)
            return 1
    P = S.TRIFORCE_ITEM
    check(len(P) < 25, "the piece's name is 25 letters or more: the item get stops")
    check(S.TRIFORCE_COUNTS == (0, 10, 20, 30, 40, 50), "the counts are not Off, 10, 20, 30, 40, 50")
    for hunt, need, want in ((0, 0, (0, 0)), (0, 3, (0, 0)), (2, 0, (20, 20)), (2, 3, (20, 15)), (2, 4, (20, 20)), (2, 9, (20, 20)),
                             (1, 1, (10, 5)), (5, 0, (50, 50)), (5, 9, (50, 45)), (9, 0, (0, 0)), (-1, 0, (0, 0))):
        check(S.triforce_numbers(hunt, need) == want, "settings %d, %d give %r, not %r" % (hunt, need, S.triforce_numbers(hunt, need), want))
    check(not S.junk_holds(P), "a piece counts as junk: a check there only for a while could hold one")

    # ---- the junk the pieces take the places of ----
    spots = {
        1: ["Field", "TBox_Rupee_Red", False, None, "Obj_TBox", (0, 0, 0), ""],
        2: ["Field", "TBox_Rupee_Green", False, None, "Obj_TBox", (0, 0, 0), ""],
        3: ["Field", "TBox_Rupee_Blue", False, "an event's chest", "Obj_TBox", (0, 0, 0), ""],   # (stays: not taken)
        4: ["Temple", "TBox_Rupee_Green", True, None, "Obj_TBox", (0, 0, 0), ""],                # (a dungeon's)
        5: ["Field", "Item_Bottle", False, None, "Obj_TBox", (0, 0, 0), ""],                     # (no junk)
        6: ["Field", "TBox_ArrowBundle_Medium", False, None, "Obj_TBox", (0, 0, 0), ""],
        7: ["Field", "TBox_Rupee_Blue", None, None, "gift", (0, 0, 0), ""],                      # (a gift: skipped when asked)
    }
    check(S.triforce_take(spots, 3, 3) == [2, 4, 7], "three pieces don't take the two green rupees and the blue: %r" % S.triforce_take(spots, 3, 3))
    check(S.triforce_take(spots, 3, 3, skip=(7,)) == [2, 4, 1], "a spot to skip was taken")
    check(S.triforce_take(spots, 2, 1) == [2, 7], "Chests: Overworld took a dungeon chest's junk: %r" % S.triforce_take(spots, 2, 1))
    check(S.triforce_take(spots, 5, 3) == [2, 4, 7, 1, 6], "ammo is not taken last")
    try:
        S.triforce_take(spots, 6, 3)
        check(False, "six pieces fit five junk items")
    except ValueError as e:
        check("5" in str(e), "too little junk is not said with how much there is: %s" % e)

    # ---- what may hold a piece ----
    kinds = {10: "skulltula", 11: "pot", 12: "shop", 13: "scrub", 14: "piece", 15: "Obj_TBox", 16: "gift"}
    many = {h: ["Field", "TBox_Rupee_Green", None, None, kind, (0, 0, 0), ""] for h, kind in kinds.items()}
    many[17] = ["Field", P, None, None, "Obj_TBox", (0, 0, 0), ""]
    was = {10: frozenset(("TBox_Rupee_Green",)), 14: frozenset(("TBox_Rupee_Green",))}
    holds = S.triforce_holds(many, was)
    for h in (12, 13):   # (not yet: a shelf's and a scrub's sale are made from the item's pack and its shelf words)
        check(h in holds and P not in holds[h], "a %s may hold a piece" % kinds[h])
    check(P in holds[10] and "TBox_Rupee_Green" in holds[10], "a Gold Skulltula may not drop a piece (it is a pick-up since stage C)")
    check(11 not in holds, "a pot with no list of its own got one")
    check(12 in holds and "TBox_Rupee_Green" in holds[12], "a shelf that held anything holds nothing now")
    check(P in holds[14], "a lying Piece of Heart may not hold a piece")
    check(15 not in holds and 16 not in holds, "a chest or a gift got a list of what it may hold")
    check(was == {10: frozenset(("TBox_Rupee_Green",)), 14: frozenset(("TBox_Rupee_Green",))}, "the lists given were changed in place")

    # ---- place(): every piece where the logic reaches, on a spot that may hold it ----
    gating = sorted(S.PROGRESSION)[:6]
    spots, needs, kind_of = {}, {}, {}
    k = 0

    def spot(item, need=frozenset(), kind="Obj_TBox"):
        nonlocal k
        k += 1
        spots[0x2000 + k] = ("Field", item, None, None)
        needs[0x2000 + k] = need
        kind_of[0x2000 + k] = kind
        return 0x2000 + k
    for item in gating:
        spot(item)
    never = frozenset(("Item_NoSuchThing",))                      # (a rule nothing meets: a place Link never comes to)
    lost = [spot("TBox_Rupee_Red", never) for _ in range(4)]
    behind = [spot("TBox_Rupee_Red", frozenset(gating[:2])) for _ in range(4)]   # (reached with two gating items)
    shelves = [spot("TBox_Rupee_Red", kind="shop") for _ in range(4)]
    for _ in range(8):
        spot("TBox_Rupee_Red")
    for _ in range(10):
        spot(P)
    full = {h: [s[0], s[1], s[2], s[3], kind_of[h], (0, 0, 0), ""] for h, s in spots.items()}
    holds = S.triforce_holds(full, None)
    seen_behind = False
    for n in range(40):
        gives, _, _ = S.place(random.Random(n), spots, 3, 1, needs=needs, holds=holds)
        where = [h for h, item in gives.items() if item == P]
        check(len(where) == 10, "seed %d: %d pieces placed of 10" % (n, len(where)))
        check(not set(where) & set(lost), "seed %d: a piece where Link never comes" % n)
        check(not set(where) & set(shelves), "seed %d: a piece on a shelf" % n)
        seen_behind |= bool(set(where) & set(behind))
    check(seen_behind, "no piece ever went behind a gating item: the pieces are not placed with everything in hand")
    # (and without the logic: anywhere it may be held)
    gives, _, _ = S.place(random.Random(1), spots, 3, 1, needs=None, holds=holds)
    check(sum(1 for item in gives.values() if item == P) == 10 and not any(gives[h] == P for h in shelves), "No logic: pieces lost, or one on a shelf")

    # ---- the settings, the stamp and the game's side's file, in the source ----
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check('"rando_triforce_hunt": 0' in seed and '"rando_triforce_need": 0' in seed, "the two settings have no default of 0 (off, all)")
    check('" triforce %d of %d"' in seed, "the stamp does not name the pieces required and the pieces in the seed")
    check("os.path.join(mod, TRIFORCE_FILE)" in seed and "os.remove(os.path.join(mod, TRIFORCE_FILE))" in seed,
          "the game's side's file is not written with the mode on, or stays with it off")
    # ---- the game's side and the menu: the count, the win, the line on the screen (their text; seen in the game 2026-12-03) ----
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    menu = open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8").read()
    ids = open(os.path.join(ROOT, "gpu", "vk", "oot_cheat_items.h"), encoding="utf-8").read()
    check('#define OOT_TRIFORCE_ITEM "%s"' % P in host and '"mods/rando-seed/%s"' % S.TRIFORCE_FILE in host,
          "the game's side does not count the seed's own piece, or reads another file than the seed writes")
    check('#define OOT_TRIFORCE_EVENT "%s"' % S.TRIFORCE_WIN_EVENT in host and "if (before >= 0 && before < need && have >= need) winning = 1" in host,
          "the win is not asked for when a piece given takes the count to the number required, by the seed's event")
    check('"Dm_Ending"' in host[host.index("static int oot_cutscene_kept"):][:600], "Skip cutscenes skips the ending: Link lay dead after it")
    check("#define OOT_TRIFORCE_FOUND" in ids and "rx_option_set(OOT_TRIFORCE_FOUND, (have & 0xff) | (need & 0xff) << 8)" in host and
          "if (id == OOT_TRIFORCE_FOUND)" in menu and '{"%s", "Triforce Piece"}' % P in menu,
          "a piece found is not said on the screen with its count, or the Tracker has no name for it")
    print("FAIL" if failed else "PASS: Triforce Hunt's pieces, their places and their settings")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
