"""King Zora stays aside (bug 222): no early step of the Zora story is asked once he has moved.

Where the child's King Zora sits is the story's step (his AI asks Get_StoneOfWater_IsAfter_Step06_Exp), and the game moves
a quest back when asked for an earlier step. Ruto's Letter shown him asks for Step07; the steps before it are asked by
the Domain's first arrival by its door (Dm_SY_BancChangeArrive: Step03, Step03_Impa) and by Get_StoneOfWater's own
entries (the diving game, the lake's letter, his first talks: Step01 to Step06). tools/rando/rando_seed.py
zora_order_flow puts, in front of each such request, the question Get_StoneOfWater_IsAfter_Step06_Exp: past it, the
request is passed over (ZORA_ORDER). The edit itself is checked on the game's flows by the seed tool's write (it stops
with nothing written if a flow has another count of requests); here, by source and constants.

python -I -B tests/test_rando_zora_order.py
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
    order = getattr(seed, "ZORA_ORDER", None)
    check(order is not None and order[0] == ("Get_StoneOfWater", "Dm_SY_BancChangeArrive") and order[1] == "Get_StoneOfWater",
          "the Zora story's early requests are not guarded in its own flow and the arrivals' (the story could be moved back)")
    if order is not None:
        check(set(order[2]) == {"Step01", "Step02", "Step03", "Step03_Impa", "Step04", "Step05", "Step05_01", "Step06"}
              and "Step07" not in order[2], "the guarded steps are not the ones before the letter's (Step07 itself must still be asked)")
        check(order[3] == "Get_StoneOfWater_IsAfter_Step06_Exp", "the guard does not ask what King Zora's own AI asks")
        check(order[5] == {"Get_StoneOfWater": 9, "Dm_SY_BancChangeArrive": 2},
              "the flows' counts of early requests are not the game's (9 and 2: a flow read otherwise must stop the seed)")
    check(callable(getattr(seed, "zora_order_flow", None)), "the seed tool has no zora_order_flow")
    check(getattr(seed, "FIXES_VERSION", 0) >= 134, "FIXES_VERSION is not raised: a seed being played would keep the old flows")
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("files[rel] = zora_order_flow(was, n)" in src and "    for n in ZORA_ORDER[0]:" in src
          and src.index("files[rel] = zora_order_flow(was, n)") < src.index("    # ---- the size table ----"),
          "every seed does not guard the flows, or not before the size table is made")
    check("for value, to in ((0, t.data.nxt.v), (1, t)):" in src and "if len(targets) != counts[name]:" in src,
          "the guard's yes does not go on to what follows the request, or the requests are not counted")
    print("FAIL" if failed else "PASS: no early step of the Zora story is asked once King Zora has moved")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
