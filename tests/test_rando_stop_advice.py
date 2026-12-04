"""A seed that cannot be made says what to change in the launcher's words (found by the stress test, 2026-12-03).

Every stop of the placement ended "Try Chests: All, or --no-logic.": with Chests already All too, and `--no-logic` is a
switch of the command line a player never sees (the launcher's setting is No logic). stop_advice says only what is not
so already: Chests: All when it is not, Major items on when it is off, a new seed when both are and the logic's tries ran
out, and the launcher's No logic, with what it costs.

    python -I -B tests/test_rando_stop_advice.py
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
    if not hasattr(S, "stop_advice"):
        print("FAIL: the seed tool has no stop_advice: every stop says \"Try Chests: All, or --no-logic.\"")
        return 1
    some = S.stop_advice(1, True, True)
    check("Chests: All" in some and "--no-logic" not in some and "No logic" in some, "Chests on Overworld: %r" % some)
    full = S.stop_advice(3, True, True)
    check("Chests: All" not in full and "new seed" in full.lower() and "--no-logic" not in full, "Chests All, Major items on: %r" % full)
    nomajor = S.stop_advice(3, False, True)
    check("Major items" in nomajor and "Chests: All" not in nomajor, "Major items off: %r" % nomajor)
    nologic = S.stop_advice(3, True, False)
    check("No logic" not in nologic, "the logic already off: it says turn it off: %r" % nologic)
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("Try Chests: All, or --no-logic." not in src, "a stop still says \"Try Chests: All, or --no-logic.\"")
    print("FAIL" if failed else "PASS: a stop says what to change in the launcher's words, and only what is not so already")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
