"""Boss shuffle works with Heart Pieces off (the owner's choice after the stress test of 2026-12-03, where a quarter of
the random settings stopped with "Boss shuffle needs Heart Pieces on").

Boss shuffle finds the way to each boss's room by the rule of that room's Heart Container. The containers were only read
with Heart Pieces on. Now they are read whenever Boss shuffle is on, as Lake Hylia's Fire Arrows are read whatever the
setting: with Heart Pieces off they are known by their rules alone (boss_seen), and stay out of the placement (not in
`pieces`, so not a spot, not in the spoiler's or the Tracker's pieces).

Game-free: boss_hearts_into, the step of main's map loop, on made-up containers.

    python -I -B tests/test_rando_boss_hearts_alone.py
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


def run(heart_pieces, boss_shuffle):
    pieces, seen, bosses = {}, {}, {}
    S.boss_hearts_into("FireTemple", [(0x1234, (1.0, 2.0, 3.0))], heart_pieces, boss_shuffle, pieces, seen, bosses)
    return pieces, seen, bosses


def main():
    if not hasattr(S, "boss_hearts_into"):
        print("FAIL: the seed tool has no boss_hearts_into: the bosses' Heart Containers are read only with Heart Pieces on, "
              "so Boss shuffle without it finds no way to a boss room")
        return 1
    pieces, seen, bosses = run(False, True)
    check(bosses == {0x1234: "FireTemple"}, "Boss shuffle alone: the container's dungeon is not known: %r" % bosses)
    check(not pieces, "Boss shuffle alone: the container became a spot of the placement: %r" % pieces)
    check(seen == {0x1234: ["FireTemple", (1.0, 2.0, 3.0)]}, "Boss shuffle alone: where the container lies is not kept for its rule: %r" % seen)
    pieces, seen, bosses = run(True, True)
    check(pieces == {0x1234: ["FireTemple", (1.0, 2.0, 3.0)]} and not seen and bosses == {0x1234: "FireTemple"},
          "Heart Pieces on: the container is a spot as before: %r %r %r" % (pieces, seen, bosses))
    pieces, seen, bosses = run(True, False)
    check(pieces == {0x1234: ["FireTemple", (1.0, 2.0, 3.0)]} and not seen and bosses == {0x1234: "FireTemple"},
          "Heart Pieces on, no Boss shuffle: as before: %r %r %r" % (pieces, seen, bosses))
    pieces, seen, bosses = run(False, False)
    check(not pieces and not seen and not bosses, "both off: nothing is read: %r %r %r" % (pieces, seen, bosses))
    stop = S.boss_hearts_stop(["FireTemple"], False)
    check("Heart Pieces on" not in stop and "FireTemple" in stop, "the stop still asks for Heart Pieces: %r" % stop)
    print("FAIL" if failed else "PASS: Boss shuffle reads the bosses' Heart Containers for their rules, Heart Pieces on or off")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
