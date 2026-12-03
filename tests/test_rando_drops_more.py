"""More items on Gold Skulltulas and in pots (placement 54; the owner, 2026-12-02: "I want every item to be in any of the
spots, such as gerudo card in pots and on skulltulas").

A Gold Skulltula or a pot dropped only the items its lists name (skulltula_holds): its token, supplies, gating items, and the
one-of-a-kind items "of the same make". The rest was kept out, much of it only because it was never tried
(SKULLTULA_NEVER's own note: "the bottles, the scales and the wallets (never tried on one)"). Tried 2026-12-02 on the game's
own packs: the seed tool makes a pick-up, and a pot's falling pick-up, of the Gerudo's Card, Zelda's Letter, both scales,
both wallets and the three bottles (pickup_pack, pot_fall_pack: no error). From placement 54 those may be dropped (DROPS_MORE);
seeds made before keep their items. Still kept out, each for a reason of its own that this does not change: the rupees (a
rupee's get event is not run a second time: its Skulltula stayed), the Pieces of Heart, the Heart Containers, the tunics and
the ocarinas (not chests' items: no pick-up can be made of them), and the dungeons' stones and medallions (their setting's own
shuffle).

The songs (placement 55): held back until a dropped pick-up of the new kinds was seen got. The owner, 2026-12-02, on the test
copy's three pinned drops (the card and a wallet from Market pots, a bottle from a Kokiri Forest Gold Skulltula): "All three in B
worked". A song's add by name teaches it (seen from a lying piece), so from placement 55 a Gold Skulltula or a pot may drop a
song; seeds of placement 54 and before keep their items.

Read from the seed tool: no game files, no game run.

python -I -B tests/test_rando_drops_more.py
"""
import importlib.util
import sys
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
    check(getattr(S, "DROPS_MORE_FROM", None) == 54 <= S.PLACEMENT, "the placement was not raised for the new drops: seeds made before would change")
    more = getattr(S, "DROPS_MORE", frozenset())
    want = {"Item_Token_Gerudo", "Item_ZeldaLetter", "Item_Scale_Silver", "Item_Scale_Gold", "Item_Wallet_Medium", "Item_Wallet_Large",
            "Item_Bottle", "Item_Bottle_Milk", "Item_Bottle_Letter"}
    check(more == want, "the items a Gold Skulltula or a pot may newly drop are not the nine tried: %r" % sorted(set(more) ^ want))
    if not hasattr(S, "drops_more"):
        print("FAIL: the seed tool has no drops_more")
        return 1
    gating = frozenset(S.PROGRESSION)
    for item in sorted(want):
        check(S.drops_more(item, 54) and not S.drops_more(item, 53), "%s: not dropped from placement 54, or dropped before it" % item)
        check(S.drop_may(item, gating, False, False, 54) and not S.drop_may(item, gating, False, False, 53),
              "%s: drop_may does not follow the placement" % item)
    # what stays out, whatever the placement
    for item in ("TBox_Rupee_Green", "TBox_Rupee_Gold", "Obj_Heart_Piece", "Obj_Heart_Container", "Obj_Armor_Goron", "Obj_Armor_Zora",
                 "Item_Ocarina_Fairy", "Item_Ocarina_Time", "Item_Melody_SunSong", sorted(S.REWARD_ITEMS)[0], "Item_Something_Else"):
        check(not S.drops_more(item, 54) and not S.drop_may(item, gating, False, False, 54), "%s may be dropped" % item)
    # ---- the songs, from placement 55 (the owner saw the new drops got) ----
    check(getattr(S, "SONG_DROPS_FROM", None) == 55 <= S.PLACEMENT, "the placement was not raised for the songs' drops: seeds of placement 54 would change")
    for item in sorted(S.SONG_ITEMS):
        check(S.drops_more(item, 55) and not S.drops_more(item, 54), "%s: not dropped from placement 55, or dropped before it" % item)
        check(S.drop_may(item, gating, False, False, 55) and not S.drop_may(item, gating, False, False, 54), "%s: drop_may does not follow the placement" % item)
        check(not S.skulltula_holds(item, gating), "%s: skulltula_holds changed, seeds made before would change" % item)
    for item in ("TBox_Rupee_Green", "Obj_Heart_Piece", "Obj_Armor_Goron", "Item_Ocarina_Time", sorted(S.REWARD_ITEMS)[0]):
        check(not S.drops_more(item, 55), "%s may be dropped from placement 55" % item)
    # the old lists are as they were: a seed of an earlier placement asks them alone
    check(all(i in S.SKULLTULA_NEVER for i in want - {"Item_Token_Gerudo"}) and not S.skulltula_holds("Item_Token_Gerudo", gating),
          "skulltula_holds or its lists changed: seeds made before placement 54 would change")
    check("skull_may = frozenset(i for i in kinds if skulltula_holds(i, PROGRESSION) or drops_more(i, placement))" in src,
          "the Gold Skulltulas' and pots' spots are not told the new drops")
    check("return skulltula_holds(item, gating) or drops_more(item, placement) or pinned or" in src, "drop_may does not count the new drops")
    # ---- a lying Piece of Heart: the songs and Zelda's Letter (seen without a window: the song's flag and the letter's set) ----
    check(getattr(S, "PIECES_MORE_FROM", None) == 54 and hasattr(S, "pieces_more"), "the seed tool has no pieces_more of placement 54")
    if hasattr(S, "pieces_more"):
        for item in ("Item_Melody_SunSong", "Item_Melody_ZeldaLullaby", "Item_ZeldaLetter"):
            check(S.pieces_more(item, 54) and not S.pieces_more(item, 53) and not S.piece_holds(item), "%s: not a lying piece's from 54 alone" % item)
        for item in ("Obj_Armor_Goron", "Item_Ocarina_Fairy", "Obj_Heart_Container", sorted(S.REWARD_ITEMS)[0], sorted(S.DUNGEON_ITEMS)[0]):
            check(not S.pieces_more(item, 54), "%s may lie as a piece" % item)
    check("piece_may = frozenset(i for i in kinds if piece_holds(i) or pieces_more(i, placement))" in src and
          "any(not (piece_holds(i) or pieces_more(i, placement) or h in pinned_all or h in bosses" in src,
          "the lying pieces' spots are not told the new items, or the last look refuses them")
    print("FAIL" if failed else "PASS: more items on Gold Skulltulas and in pots")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
