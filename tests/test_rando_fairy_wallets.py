"""A Great Fairy whose offering asks for a wallet makes the wallets gating items, with Shops off too (found by the stress
test, 2026-12-03: tools/rando_stress.py, seed 471230405 with Great Fairy prices on Low prices and Shops off).

The fairies' offerings ask for the wallet that holds their price (wallet_need), with Shops or with the Great Fairy prices
setting alone. The wallets were gating items (SHOP_GATES) only with Shops: so the logic did not place them, and the Large
Wallet went to the Desert Colossus fairy whose price asked for it, never to be had; the castle's fairy, which asked for it
too, kept its item for good. From placement FAIRY_WALLETS_FROM the wallets are gating items whenever a fairy of the
shuffle asks for one (fairy_wallet_gates); seeds made before keep their items.

    python -I -B tests/test_rando_fairy_wallets.py
"""
import os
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
    if not hasattr(S, "fairy_wallet_gates") or not hasattr(S, "FAIRY_WALLETS_FROM"):
        print("FAIL: the seed tool has no fairy_wallet_gates: a fairy's price asks for a wallet the logic does not place")
        return 1
    now = S.FAIRY_WALLETS_FROM
    check(S.fairy_wallet_gates([25, 50, 100, 200], 0, now) == frozenset(), "prices the child's wallet holds made the wallets gating items")
    check(S.fairy_wallet_gates([25, 300], 0, now) == S.SHOP_GATES, "a price past the child's wallet, Shops off: the wallets are not gating items")
    check(S.fairy_wallet_gates([600], 0, now) == S.SHOP_GATES, "a price past the Adult's Wallet, Shops off: the wallets are not gating items")
    check(S.fairy_wallet_gates([600], 1, now) == frozenset(), "with Shops the wallets are gating items already: nothing more")
    check(S.fairy_wallet_gates([600], 0, now - 1) == frozenset(), "a seed made before moves its items")
    check(S.PLACEMENT >= now, "new seeds do not get it (PLACEMENT)")
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    at = src.find("fairy_wallet_gates(")
    later = src.find("PROGRESSION = PROGRESSION | ", src.find("wallets_more = fairy_wallet_gates("))
    check(src.find("wallets_more = fairy_wallet_gates(") > src.find("fairy_cost = fairy_prices(draw, fairy_mode)") > 0 and later > 0 and at > 0,
          "the seed does not ask for it after the fairies' prices are rolled")
    print("FAIL" if failed else "PASS: a fairy's offering past the child's wallet makes the wallets gating items")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
