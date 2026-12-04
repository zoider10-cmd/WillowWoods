"""With the Door of Time opened by the Song of Time, an adult's check asks for the song, not the three stones (bug 210).

The seed's "With the Song of Time" door opens on any ocarina. The rules' variant for it ("s") changed the Temple of Time's
exit, but the remake's own rule of the Master Sword's pedestal (remake.json: the door open from the start, or the stones
and Zelda met) still held time travel back to the stones: the Graveyard's Piece of Heart and the Market's adult pots asked
for the Kokiri Sword, the Slingshot, the Boomerang and the Bomb Bag. Over sets the pedestal free for the song door while
its logic is built, and puts the engine's table back after.

Game-free: the vendored logic, one variant of each door.

    python -I -B tests/test_rando_song_door_rules.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import overworld_logic as O  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    import oot_rando.logic.rules as R
    pedestal = R.REMAKE_LOCATION_RULES.get("Master Sword Pedestal")
    full = {n: t for n, t in O.TRIED}
    loc = "Graveyard Freestanding PoH"
    stones = {"Slingshot", "Bomb Bag", "Boomerang"}   # (the three stones' dungeons' items)
    song = O.Over("open", "open", "song", False).ways("overworld", loc, full)
    check(song and any(not stones <= set(w) for w in song) and all("Song of Time" in w and "Ocarina" in w for w in song),
          "the song door's Piece of Heart asks for the stones or not for the song: %r" % song)
    check(R.REMAKE_LOCATION_RULES.get("Master Sword Pedestal") == pedestal, "the engine's pedestal rule was not put back")
    shut = O.Over("open", "open", False, False).ways("overworld", loc, full)
    check(shut and all(stones <= set(w) for w in shut), "the shut door's Piece of Heart no longer asks for the stones: %r" % shut)
    check(O.variant_key("open", "open", "song") == "open,open,s" and O.door_of("s") == "song" and O.door_of("1") is True and O.door_of("0") is False,
          "the song door's key is not \"s\"")
    print("FAIL" if failed else "PASS: the song door's checks ask for the Song of Time, not the stones")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
