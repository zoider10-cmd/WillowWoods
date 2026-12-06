"""A test pin of an item that a bound group holds (a Spiritual Stone or a Medallion with Dungeon rewards, a song with
Songs: Song spots) takes effect: the pin is a group of its own, and place takes the first group that holds an item, so
the group's own items and spots are passed to place without the pinned ones (pin_carve). Seen 2026-12-05 (bug 222's
test): the Zora Sapphire pinned to the Great Deku Tree's ending still came from the Forest Temple's.
Game-free: read from the seed tool."""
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
    carve = getattr(S, "pin_carve", None)
    check(carve is not None, "the seed tool has no pin_carve: a pinned reward stays its group's")
    if carve is not None:
        rewards = (frozenset(S.REWARD_ITEMS), frozenset(range(8)))
        songs = (frozenset(("song a", "song b")), frozenset((20, 21)))
        pinned = [(frozenset({"Item_Stone_Water"}), frozenset({0}))]
        got = carve([songs, rewards], pinned)
        check(got == [songs, (frozenset(S.REWARD_ITEMS) - {"Item_Stone_Water"}, frozenset(range(1, 8)))],
              "a pinned stone and its ending are still the rewards' group's: %r" % (got,))
        check(carve([songs, rewards], []) == [songs, rewards], "without pins the groups are not as they were")
        # (place itself: the pinned stone at its ending, the other seven among the other seven endings)
        first = lambda item: next(k for k, (items, _) in enumerate(got + pinned) if item in items)
        check(first("Item_Stone_Water") == 2 and first("Item_Stone_Fire") == 1, "place would not find the pin's own group for its item")
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("pin_carve([group for group in ((frozenset(SONG_ITEMS), frozenset(lessons)) if a.songs == 1 else None," in seed
          and "if group], pinned)\n                                      + pinned or None," in seed,
          "main does not pass place the groups without the pinned items and spots")
    print("FAIL" if failed else "PASS: a test pin of a bound group's item takes effect")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
