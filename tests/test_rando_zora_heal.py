"""A save whose Zora story fell back behind the letter is put right (bug 222's repair).

ZORA_ORDER keeps the Zora story from being moved back; a save where it already was (the diving game won after the letter,
before fixes 134) has King Zora in the passage and the letter gone. tools/rando/rando_seed.py zora_heal_flow asks for
the letter's step again, at the start of DefaultBootEvent (a save loaded) and of Dm_SY_BancChangeArrive's EntryPoint0 (a
map's plain arrival), where the letter's own scene has played (HavePlayedEvent.Get_StoneOfWater_ShowLetter) and the
story is not past Step06 (ZORA_HEAL). Not by King Zora's scene's flag: a new game starts with that one set where another
dungeon is behind Jabu-Jabu's door (JABU_MOUTH), and he must still wait for the letter there. The edit itself is checked
on the game's flows by the seed tool's write; here, by source and constants.

python -I -B tests/test_rando_zora_heal.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "rando"))
import rando_seed as seed  # noqa: E402

failed = False


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def main():
    heal = getattr(seed, "ZORA_HEAL", None)
    check(heal is not None and dict(heal[0]) == {"DefaultBootEvent": "DefaultBootEvent", "Dm_SY_BancChangeArrive": "EntryPoint0"},
          "the repair is not asked as a save is loaded and at a map's plain arrival")
    if heal is not None:
        check(heal[1] == "HavePlayedEvent.Get_StoneOfWater_ShowLetter" and heal[1] not in getattr(seed, "JABU_MOUTH", {}),
              "the repair does not go by the letter's own scene (a flag a new game may start with would open the passage for nothing)")
        check(heal[2] == "Get_StoneOfWater_IsAfter_Step06_Exp" and heal[3:5] == ("Get_StoneOfWater", "Step07"),
              "the repair does not ask for the letter's step while the story is not past Step06")
        check(heal[4] not in seed.ZORA_ORDER[2], "the step the repair asks for is one ZORA_ORDER passes over")
    check(callable(getattr(seed, "zora_heal_flow", None)), "the seed tool has no zora_heal_flow")
    check(getattr(seed, "FIXES_VERSION", 0) >= 135, "FIXES_VERSION is not raised: a seed being played would not get the repair")
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("files[rel] = zora_heal_flow(was, n)" in src and "    for n, _ in ZORA_HEAL[0]:" in src
          and src.index("files[rel] = zora_heal_flow(was, n)") < src.index("    # ---- the size table ----")
          and src.index("files[rel] = zora_order_flow(was, n)") < src.index("files[rel] = zora_heal_flow(was, n)"),
          "every seed does not write the repair, after the guard and before the size table is made")
    check('behind = ask("Behind", "EventQueryIsGameDataBoolExp", exp, old, again)' in src
          and 'got[0].main_event.v = ask("Shown", "EventQueryIsGameDataBool", played, behind, old)' in src,
          "the entry does not begin with the two questions, or a story past Step06 is asked for the step again")
    print("FAIL" if failed else "PASS: a save whose Zora story fell back behind the letter is put right")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
