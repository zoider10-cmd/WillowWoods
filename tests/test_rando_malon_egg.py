"""Malon gives the Weird Egg whatever was done before (the survey of 2026-12-02: the other randomizer's fb3afc8; seen in our
game the same day).

Malon's schedule (Component/AIScheduleParam/Npc_Hylia_Malon_Child) has five conditions, and she takes the LAST one that holds.
The second, "the castle's story is before Step03_02" (ConditionFlag Goto_HyruleCastle_IsAfter_Step03_02_Exp, reversed), is
her talk at the castle that gives the egg; the third and fourth are her invitation to the ranch (IsMalonAppear_HyruleCastle
SecondTime, IsMalonAppear_Market). Those two flags are set as a stone's dungeon ends (Dm_SY_BancChange_EscapeDungeon's
GetEponaSong_StepCheck) once a child has been to Lon Lon Ranch before Talon is awake (Entry_LonLonRanch sets
IsArrived_LonLonRanch_AfterMalonAppear). In the game's own order that never comes before the egg; in a seed it does (the
ranch has checks, and Kakariko's gate can be open): the invitation then takes the egg talk's place, Talon is never woken,
and the way past him to Zelda stays shut. Seen without a window: with IsMalonAppear_HyruleCastleSecondTime set, her talk at the
castle is Npc_Hylia_Malon_Child_C2_T (the invitation) each time; without it, _C1_T.

So every seed (FIXES_VERSION 120) has her schedule with the egg talk's condition moved to the end: while the egg is still to
be given it is the last that holds, whatever the other flags say; once the story is past that step it holds no more and the
others are as they were. It also mends a save already in that state. Tried here on a schedule shaped as the game's. No game
files.

python -I -B tests/test_rando_malon_egg.py"""
import collections
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
failed = 0
STEP = "Goto_HyruleCastle_IsAfter_Step03_02_Exp"


def check(ok, why):
    global failed
    if not ok:
        failed += 1
        print("FAIL: %s" % why)


def condition(flag, talk, reverse=False):
    d = collections.OrderedDict()
    d["ActionSchedule"] = ("array", [("dict", collections.OrderedDict([("StartTime", (0xD3, bytes(4)))]))])
    if flag:
        d["ConditionFlag"] = ("string", flag)
    d["EventEntry"] = ("array", [("dict", collections.OrderedDict([("EventName", ("string", "Work/Event/EventSetting/%s.gyml" % talk))]))])
    if reverse:
        d["IsReverseCondition"] = (0xD0, b"\x01\0\0\0")   # (a true/false of the file: its kind and four bytes)
    return ("dict", d)


def schedule(order):
    rows = {"ranch": condition(STEP, "C0_T"), "egg": condition(STEP, "C1_T", True), "second": condition("IsMalonAppear_HyruleCastleSecondTime", "C2_T"),
            "market": condition("IsMalonAppear_Market", "C3_T"), "near": condition("IsMalonAppear_And_NearLonLon", "C4_T")}
    return S.byml_build(("dict", collections.OrderedDict([("ConditionalSchedule", ("array", [rows[k] for k in order]))])), 7)


def talks(data):
    tree, _ = S.byml_parse(data)
    return [row[1]["EventEntry"][1][0][1]["EventName"][1].split("/")[-1].split(".")[0] for row in tree[1]["ConditionalSchedule"][1]]


def main():
    check(hasattr(S, "malon_egg_schedule") and getattr(S, "MALON_SCHEDULE", "") ==
          "Component/AIScheduleParam/Npc_Hylia_Malon_Child.game__component__AIScheduleParam.bgyml", "the seed tool has no malon_egg_schedule for her schedule's file")
    if not hasattr(S, "malon_egg_schedule"):
        print("FAIL")
        return 1
    game = schedule(("ranch", "egg", "second", "market", "near"))
    check(talks(game) == ["C0_T", "C1_T", "C2_T", "C3_T", "C4_T"], "this check's own schedule is not shaped as the game's")
    made = S.malon_egg_schedule(game)
    check(talks(made) == ["C0_T", "C2_T", "C3_T", "C4_T", "C1_T"], "the egg talk's condition is not moved to the end, the others kept in their order: %r" % talks(made))
    tree, _ = S.byml_parse(made)
    last = tree[1]["ConditionalSchedule"][1][-1][1]
    check(last["ConditionFlag"] == ("string", STEP) and last.get("IsReverseCondition") == (0xD0, b"\x01\0\0\0"), "the row moved is not the reversed one of that step")
    check(len(made) == len(game), "the file changed size (%d, %d): its size table entry would need raising" % (len(game), len(made)))
    check(S.malon_egg_schedule(made) == made, "a schedule already in that order is changed again")
    for bad, why in ((schedule(("ranch", "second", "market", "near")), "no egg talk"),
                     (schedule(("ranch", "egg", "egg", "second")), "two egg talks")):
        try:
            S.malon_egg_schedule(bad)
            check(False, "a schedule with %s is not refused" % why)
        except ValueError:
            pass
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("gift_files[MALON_SCHEDULE] = malon_egg_schedule(" in src and "song_parts.add(MALON_SCHEDULE)" in src, "the seed is not written with her schedule, or its size is not looked after")
    use = src.index("gift_files[MALON_SCHEDULE] = malon_egg_schedule(") if "gift_files[MALON_SCHEDULE] = malon_egg_schedule(" in src else 0
    check("os.environ" not in src[use - 400:use] and "if a." not in src[use - 250:use], "her schedule is written only with a setting or a switch: every seed needs it")
    check(S.FIXES_VERSION >= 120, "FIXES_VERSION not past 119: a seed written before keeps the game's schedule")
    print("FAIL" if failed else "PASS: Malon gives the egg whatever was done before")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
