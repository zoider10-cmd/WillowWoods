#!/usr/bin/env python3
"""The Deku Tree's and the Bottom of the Well's doors, for an adult (the owner, 2026-11-28: "look into a way to make bottom
of the well and deku tree accessable as an adult", with three saves and screenshots).

What stopped him was the way to the doors' triggers: vines and rocks before the Deku Tree's mouth, a closed metal door at the
well's bottom where the child crawls through. The game's side sent him through for a while (host/hos_main.c oot_adult_door).
Both are open in every seed now: the Deku Tree's mouth since fixes 110 (DEKU_MOUTH_OUT, tests/test_rando_deku_mouth.py),
the well's door since fixes 121 (WELL_DOOR_WALLS: drawn and colliding with nothing, tests/test_rando_well_wall.py; seen
without a window 2026-12-02: he walks through and the map's own trigger loads the dungeon). So he walks in and out by the
doors' own triggers, and the game's side has nothing of its own left for it.

This check reads the game's side's source and the seed tool's.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    host = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    # (oot_put_asked is back since 2026-12-03, for another door: an adult's way out of Jabu-Jabu's belly, tests/test_rando_jabu_adult.py)
    for gone in ("oot_adult_door", "oot_door_inside", "OOT_ADULT_DOOR", "HOS_OOT_ADULT_DOOR_OFF"):
        check(gone not in host, "the game's side still sends an adult through a door or puts him out (%s)" % gone)
    check(S.FIXES_VERSION >= 121, "FIXES_VERSION not past 120: seeds written before the well's door was open are not written again")
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    main_src = src[src.index("\ndef main():"):]
    at = main_src.index("changed[rel] = model_tris_hidden(well_door_hidden(")
    check(at < main_src.index("    # ---- the size table ----") and "well_wall_off(data, wall_piece, wall_kinds, [wall_place])" in main_src[at:at + 900]
          and "test_well_wall" not in src, "the well's door is not opened in every seed, before the size table")
    check(sorted(rel.split("_X3")[0].rsplit("/", 1)[1] for rel, _, _, _ in S.WELL_DOOR_WALLS) ==
          ["KakarikoVillage_Adult", "KakarikoVillage_Adult_Alternative"], "the well's door is not opened in both of the adult's villages alone")
    print("PASS: the adult walks through the Deku Tree's and the well's doors by their own triggers, nothing sent through")


if __name__ == "__main__":
    main()
