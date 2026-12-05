"""The Deku Stick bundle on a shop shelf (bug 218, tools/rando/rando_seed.py): no game data.

The owner's picture, 2026-12-04, the Kokiri shop: "Three Deku Sticks" on the right cabinet's upper shelf stood tilted
across the shelf, over its price board. The stand-in model (Item_DekuStickBundle_Small) is the stick as Link holds it:
1.13 m long along its Z, sloping 0.43 m down along its Y, its origin at its upper end. With no turn of its own it
pointed at the viewer and leaned through the board, in the Kokiri shop, the Bazaar and the Goron shop alike (seen
without a window on the test copy). The Potion Shops already stood it up with a quarter turn about X.

- the stick bundle has that quarter turn on every shop's shelves (SHELF_TURN), the Potion Shops' own kept;
- stood so and at its shelf size, its foot is at the shelf (within a few cm) and it is short enough for the
  shops' lower shelves (the Bazaar's and the Kokiri shop's are about 0.75 m apart);
- FIXES_VERSION moved on, so a seed made before is written again.

    python -I -B tests/test_rando_shelf_sticks.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STICK = "Item_DekuStickBundle_Small"
# (its model's box, as the game's list of actors has it: ModelAabbMin, ModelAabbMax)
BOX = ((-0.173, -0.382, -0.310), (0.089, 0.052, 0.824))


def check(ok, why):
    if not ok:
        print("FAIL: %s" % why)
        sys.exit(1)


def main():
    sys.path.insert(0, str(ROOT / "tools" / "rando"))
    import rando_seed as R   # noqa: E402
    for shop in ("kokiri", "general", "goron", "kgeneral", "kmedicine", "medicine"):
        check(R.shelf_turn("Shop_Rando_%s_5" % shop, STICK) == (1.57, 0.0, 0.0),
              "the stick bundle is not stood up on the %s shop's shelf: it leans across it, over its price board (bug 218)" % shop)
    lift, size = R.shelf_fit(STICK, BOX)
    # (a quarter turn about X, +1.57: the model's Z goes to -Y; its lowest point is then -Z's highest, times its size)
    foot = lift - BOX[1][2] * size
    tall = (BOX[1][2] - BOX[0][2]) * size
    check(-0.06 <= foot <= 0.06, "the stood stick bundle's foot is %.2f m from its shelf, not on it (bug 218)" % foot)
    check(tall <= 0.55, "the stood stick bundle is %.2f m tall: it reaches the shelf over a lower shelf (bug 218)" % tall)
    for shop in ("kmedicine", "medicine"):
        check(R.SHELF_FIT_SHOP[shop][STICK] == (0.3, 0.4), "the Potion Shops' own fit for the stick bundle changed")
    check(R.FIXES_VERSION >= 132, "FIXES_VERSION did not move on: a seed made before keeps the leaning stick")
    print("PASS: the Deku Stick bundle stands on every shop's shelves")


if __name__ == "__main__":
    main()
