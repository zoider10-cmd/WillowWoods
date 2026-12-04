"""A seed number that cannot be arranged is made by its next arrangement, not stopped (the owner's choice after the stress
test of 2026-12-03: about 1 seed number in 100 to 200 stopped with settings that usually work, "Try a new seed number",
sometimes after minutes; 10 times the logic's tries did not help, the cause is the number's own draws).

- seed_drawn(seed, k): what the seed's draws are made from. k 0, the seed's own arrangement, is the seed number itself
  (every seed made before comes out as it did); k 1.. are other numbers, the same on every PC.
- main() stops such a seed with SeedRetry (a SystemExit: every other caller sees the stop it saw before).
- make() then runs the next arrangements, each a run of its own ("--go=try" with "--try=k"), until one is made; the
  number shown, the stamp and the settings stay the seed's. A seed in the game folder written again (SEED_SAME) is never
  given another arrangement: its save's items would move.

Game-free: seed_drawn, and make() with main and go stood in for.

    python -I -B tests/test_rando_seed_tries.py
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


def made(stops, same=False):
    """make() with a main that stops for another arrangement, and goes that stop `stops` times before one is made:
    (how it ended, the arrangements asked for)"""
    asked = []

    def main():
        S.SEED_SAME = same
        raise S.SeedRetry("no arrangement the logic accepts was found. Nothing written. Try a new seed number.")

    def go(name):
        asked.append((name, S.SEED_TRY))
        if len(asked) <= stops:
            return S.RETRY_CODE, [], "no arrangement", None
        return 0, ["wrote the seed"], "", None
    keep = S.main, S.go, S.SEED_TRY, S.SEED_SAME, S.RULES_PICK
    S.main, S.go, S.SEED_TRY, S.SEED_SAME, S.RULES_PICK = main, go, 0, False, None
    try:
        S.make()
        end = "made"
    except SystemExit as e:
        end = "stopped: %s" % (e.code,)
    finally:
        S.main, S.go, S.SEED_TRY, S.SEED_SAME, S.RULES_PICK = keep
    return end, asked


def main():
    if not all(hasattr(S, n) for n in ("seed_drawn", "SeedRetry", "SEED_TRIES", "RETRY_CODE")):
        print("FAIL: the seed tool has no other arrangement of a seed number: a number that cannot be arranged stops")
        return 1
    check(all(S.seed_drawn(n, 0) == n for n in (0, 1, 5, 315687926, 2 ** 31 - 1)), "arrangement 0 is not the seed number itself: old seeds would change")
    drawn = [S.seed_drawn(315687926, k) for k in range(1, S.SEED_TRIES + 1)]
    check(len(set(drawn + [315687926])) == S.SEED_TRIES + 1 and all(isinstance(d, int) and 0 <= d < 2 ** 31 for d in drawn), "the arrangements are not numbers of their own: %r" % drawn)
    check(drawn == [S.seed_drawn(315687926, k) for k in range(1, S.SEED_TRIES + 1)], "an arrangement is not the same twice")
    check(S.seed_drawn(1, 1) != S.seed_drawn(2, 1), "two seed numbers share an arrangement")
    check(issubclass(S.SeedRetry, SystemExit), "SeedRetry is not a SystemExit: callers that catch the stop would miss it")
    end, asked = made(0)
    check(end == "made" and asked == [("try", 1)], "a seed number that cannot be arranged: its next arrangement is not made: %s %r" % (end, asked))
    end, asked = made(2)
    check(end == "made" and asked == [("try", 1), ("try", 2), ("try", 3)], "the arrangements are not tried in turn: %s %r" % (end, asked))
    end, asked = made(99)
    check(end.startswith("stopped") and "Nothing written" in end and [k for _, k in asked] == list(range(1, S.SEED_TRIES + 1)),
          "no arrangement made: not stopped after %d more, with the stop's words: %s %r" % (S.SEED_TRIES, end, asked))
    end, asked = made(0, same=True)
    check(end.startswith("stopped") and not asked, "a seed of the game folder written again was given another arrangement: %s %r" % (end, asked))
    print("FAIL" if failed else "PASS: a seed number that cannot be arranged is made by its next arrangement, the same for everyone")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
