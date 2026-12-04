"""Boss shuffle with Heart Pieces off says plainly what to change (found by the stress test, 2026-12-03: about a quarter of
the random settings stopped with "Boss shuffle: no Heart Container's rule for ... (Heart Containers and Pieces of Heart
take part?)", which does not name a setting). Boss shuffle finds the way to each boss's room by the bosses' Heart
Containers, which take part with Heart Pieces: boss_hearts_stop names Heart Pieces when it is off.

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
    ok = "Heart Pieces on" in off and "Nothing written" in off and "Heart Pieces on" not in on and "FireTemple" in on
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    ok = ok and "sys.exit(boss_hearts_stop(missing, a.heart_pieces))" in src
    print("PASS: Boss shuffle without Heart Pieces says to turn Heart Pieces on" if ok else "FAIL: %r / %r" % (off, on))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
