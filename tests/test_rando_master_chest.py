"""The Master Sword from a chest is shown as an item, turning over Link, not as the weapon hanging blade down (bug 203,
the owner's picture of 2026-12-04: young Link in Mido's house, the sword still, glowing, over his face).

The game has the sword only as the weapon Link swings (Weapon_Sword_Master: no pose for the "You got" scene). The seed
tool makes an item of it for pots and Gold Skulltulas (MASTER_PICKUP, from the Biggoron's Sword's item, which has the
scene's pose and turn), but a chest was still given the weapon by name. chest_shown names what each chest is written
with: the item for the sword, every other item itself; what is placed, tracked and added to the pouch is unchanged (the
item's pouch file names the sword).

    python -I -B tests/test_rando_master_chest.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402


def main():
    if not hasattr(S, "chest_shown"):
        print("FAIL: the seed tool has no chest_shown: a chest with the Master Sword is written with the weapon, which has no pose for the scene")
        return 1
    gives = {1: S.MASTER, 2: S.HAM, 3: "TBox_Rupee_Red"}
    shown = S.chest_shown(gives)
    ok = shown == {1: S.MASTER_PICKUP, 2: S.HAM, 3: "TBox_Rupee_Red"} and gives[1] == S.MASTER
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    main_src = src[src.index("\ndef main("):]
    ok = ok and "rewrite(data, chest_shown(gives))" in main_src and "chest_kinds(new if new is not None else data, gives)" in main_src
    ok = ok and "if MASTER in gives.values():" in main_src   # (its item is made whenever a spot gives the sword, not only a pot)
    # (and every song the seed gives is made a pick-up, for the token's pose and turn: its harp hung still over Link's face)
    ok = ok and "pickups = sorted(set(pickups) | {i for i in gives.values() if i in SONG_ITEMS})" in main_src
    print("PASS: a chest with the Master Sword is written with the sword's item" if ok else "FAIL: %r, or main does not write the chests with it" % (shown,))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
