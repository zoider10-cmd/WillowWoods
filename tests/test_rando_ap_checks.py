"""The Archipelago client's table and the list's checks no one can open: rando_seed.py, ap_export.py, no game.

check_lines gives each line of the checks file its spot's own hash, in the file's order (the Tracker's numbers, which
rando/collected.txt names): a chest's and a pot's its actor's hash, a gift's its spot's, not the gift key the line
shows, and a shelf's its spot's, the line showing none; ap_check_lines writes them as AP_CHECKS. The list leaves out of
the shuffle the child's copy of the Gerudo Valley chest no child reaches (AGE_NEVER, off the Tracker: ap_away), and a
check there only for a while (the rainy Kakariko's) takes no other player's item anyone needs ("passing").

    python -I -B tests/test_rando_ap_checks.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import ap_export  # noqa: E402
import rando_seed as S  # noqa: E402


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    rule = frozenset()
    chest, skull, gift, shelf = 0x1111, 0x2222, 0x3333, 0x4444
    ids = []
    lines = S.check_lines([("Kakariko", (1.0, 2.0, 3.0), "CA", rule, "Chest", chest, "TBox_Rupee_Red")],
                          [("Kakariko", (4.0, 5.0, 6.0), "CA", rule, "Gold Skulltula", skull, "Item_Token_Gold")],
                          [("Kakariko", (7.0, 8.0, 9.0), "CA", rule, "a gift", 0xABCD, "Item_Bottle", None, gift),
                           ("Kakariko", (0.0, 0.0, 0.0), "CA", rule, "a shelf", None, "Item_Bottle", None, shelf)], ids=ids)
    body = [l for l in lines if not l.startswith("#")]
    check(len(ids) == len(body) == 4, "a line has no id, or an id no line: %r %r" % (ids, body))
    for line, h in zip(body, ids):
        want = {"Chest": chest, "Gold Skulltula": skull, "A gift": gift, "A shelf": shelf}[line.split("|")[1]]
        check(h == want, "the line %r has the id %r, not its spot's %x" % (line, h, want))
    check("|000000000000abcd|" in body[[l.split("|")[1] for l in body].index("A gift")], "the gift's line no longer shows its gift key")
    out = S.ap_check_lines(ids + [None])
    check(out[0].startswith("#") and out[1:] == ["%d|%016x" % (i, h) for i, h in enumerate(ids)] + ["4|-"], "AP_CHECKS' lines: %r" % out)
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("GIFT_STAND.get(g.key), h)" in src and "gifts[h].name, None, gives[h], None, h)" in src, "a gift's or a shelf's line is not given its spot's hash")
    check("ids=line_ids)" in src and "ap_check_lines(line_ids)" in src, "AP_CHECKS is not written beside the checks file")

    never = 0x561cbe4b374f3739
    check(never in S.AGE_NEVER and not S.check_listed(never, S.PLACEMENT), "the child's Gerudo Valley chest is on the Tracker again")
    spots = {never: ["GerudoValley", "TBox_Rupee_Red", False, None, "Obj_TBox_A", (1.0, 2.0, 3.0)],
             S.RAINY_ONLY[0]: ["Kakariko", "TBox_Rupee_Red", False, None, "Obj_TBox_A", (4.0, 5.0, 6.0)],
             0x99: ["Kakariko", "TBox_Rupee_Blue", False, None, "Obj_TBox_A", (7.0, 8.0, 9.0)]}
    away, passing = S.ap_away(spots, S.PLACEMENT)
    check(set(away) == {never} and passing == {S.RAINY_ONLY[0]}, "away %r, passing %r" % (away, passing))
    export = ap_export.build(spots, {}, 3, 2, (), frozenset(), {}, [], {}, [], frozenset(), {}, "s", {}, lambda i: i, away=away, passing=passing)
    by = {int(x["id"], 16): x for x in export["locations"]}
    check(not by[never]["shuffled"] and by[never]["why"] and export["pool"] == {"TBox_Rupee_Red": 1, "TBox_Rupee_Blue": 1},
          "the chest no one opens is in the shuffle: %r %r" % (by[never], export["pool"]))
    check(by[S.RAINY_ONLY[0]]["passing"] and not by[0x99]["passing"], "the rainy chest is not marked as there only for a while")
    check(ap_export.AP_EXPORT_VERSION >= 5, "the list's version was not raised: an older list keeps the chest")
    check("ap_settings_line, placement)" in src and "away=ap_away(spots, placement)[0]" in src, "a seed built from Archipelago leaves the chest otherwise than the list")
    world = open(os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods", "__init__.py"), encoding="utf-8").read()
    check("not (passing and (item.advancement or item.useful))" in world, "the world puts any other player's item where a check is there only for a while")
    print("ok: the client's table, and the checks no one can open or only for a while")


if __name__ == "__main__":
    main()
