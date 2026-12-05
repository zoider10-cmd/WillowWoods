"""A game folder gets what Archipelago needs beside the seed tool (nx2/make_game.py RANDO_FILES).

The seed tool imports ap_export.py to build an Archipelago game's seed (ap_gives) and ap_setup.py to make a player's
files (--ap-setup), from its own folder; --ap-setup packs the world from rando/archipelago/willow_woods. None of them was
copied into a game's rando folder, so a player's Play of an Archipelago game stopped at the import (the owner's game had
ap_export.py copied in by hand, 2026-12-04).

Game-free: reads the seed tool's imports and the world's files.

    python -I -B tests/test_rando_ap_shipped.py
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "nx2"))
import make_game  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    rando = os.path.join(ROOT, "tools", "rando")
    shipped = set(make_game.RANDO_FILES)
    src = open(os.path.join(rando, "rando_seed.py"), encoding="utf-8").read()
    beside = sorted({m for m in re.findall(r"^\s+import (\w+)\s*$", src, re.M) if os.path.isfile(os.path.join(rando, m + ".py"))})
    check({"ap_export", "ap_setup"} <= set(beside), "the seed tool no longer imports ap_export and ap_setup from beside itself: %r" % beside)
    for m in beside:
        check(m + ".py" in shipped, "the seed tool imports %s.py from beside itself, and a game folder doesn't get it" % m)
    world = os.path.join(rando, "archipelago", "willow_woods")
    for top, dirs, files in os.walk(world):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "data")]
        for n in files:
            if n.endswith((".py", ".json")):
                rel = os.path.relpath(os.path.join(top, n), rando).replace(os.sep, "/")
                check(rel in shipped, "the Archipelago world's %s is not in a game folder" % rel)
    check(not any(n.startswith("archipelago/willow_woods/data/") for n in shipped), "a file of the world's data (made from the game) is shipped")
    print("FAIL" if failed else "PASS: a game folder gets the Archipelago parts the seed tool needs")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
