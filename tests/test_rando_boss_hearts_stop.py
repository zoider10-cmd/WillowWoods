"""Boss shuffle's stop when a boss room has no Heart Container to find its way by names the rooms (boss_hearts_stop).

Found by the stress test, 2026-12-03: with Heart Pieces off, a quarter of the random settings stopped here. Since
2026-12-04 the containers are read for Boss shuffle whatever that setting (tests/test_rando_boss_hearts_alone.py), so the
stop is only for a map file that could not be read, and never asks for Heart Pieces.

    python -I -B tests/test_rando_boss_hearts_stop.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402


def main():
    if not hasattr(S, "boss_hearts_stop"):
        print("FAIL: the seed tool has no boss_hearts_stop: the stop does not name Heart Pieces")
        return 1
    off = S.boss_hearts_stop(["FireTemple", "WaterTemple"], False)
    on = S.boss_hearts_stop(["FireTemple"], True)
    ok = all("Heart Pieces on" not in m and "Nothing written" in m and "FireTemple" in m for m in (off, on))
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    ok = ok and "sys.exit(boss_hearts_stop(missing, a.heart_pieces))" in src
    print("PASS: Boss shuffle's stop names the boss rooms with no Heart Container read" if ok else "FAIL: %r / %r" % (off, on))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
