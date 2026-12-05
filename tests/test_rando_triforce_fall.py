"""A Triforce Piece from a pot is not a long spike in the "You got" scene (bug 219, the owner 2026-12-04).

The piece is the gold relief over the Door of Time, made TRIFORCE_DEPTH times as deep as it is scaled across so it looks
solid (triforce_pack). A pot drops a falling pick-up of its own (pot_fall_pack, POT_FALL_AS), made from the item. Seen
without a window 2026-12-05 on a test copy (a piece pinned in Kokiri Forest's pot, the pot thrown and the piece touched):
held up, the falling pick-up shows its depth about 8 times as deep as a chest's piece does, a thin spike as tall as Link;
at a depth of 1 it turns flat and whole. So the piece's falling pick-up gets a ModelInfo of its own at
TRIFORCE_FALL_DEPTH, its size across the piece's; other items' falling pick-ups get none.

Game-free: pot_fall_pack on made-up packs.

    python -I -B tests/test_rando_triforce_fall.py
"""
import collections
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

od = collections.OrderedDict


def pickup(item):
    """a made-up pick-up pack of `item` as pickup_pack and triforce_pack make one: its actor naming its ModelInfo, which
    is TRIFORCE_SCALE across and TRIFORCE_DEPTH deep, and the token's set of bodies and physics"""
    info = S.MODEL_INFO_FILE % item
    actor = od((("$parent", ("string", S.ACTOR_REF % S.PICKUP_BASE)),
                ("Components", ("dict", od((("ModelInfoRef", ("string", "?" + info)),))))))
    scale = od((a, (0xD2, struct.pack("<f", S.TRIFORCE_SCALE * (S.TRIFORCE_DEPTH if a == "Z" else 1.0)))) for a in "XYZ")
    token_set, token_physics = S.POT_FALL_SET_FROM % S.PICKUP_BASE, S.POT_FALL_PHYSICS_FROM % S.PICKUP_BASE
    return S.sarc_write(od((
        (S.ACTOR_FILE % item, S.byml_build(("dict", actor), 7)),
        (info, S.byml_build(("dict", od((("DebugModelScale", ("dict", scale)), ("FmdbName", ("string", S.TRIFORCE_GOLD_FMDB))))), 7)),
        (token_set, S.byml_build(("dict", od((("RigidBodyEntityNamePathAry", ("array", [("dict", od((
            ("FilePath", ("string", "Work/Phive/RigidBodyEntityParam/Token_Gold_0.phive__RigidBodyEntityParam.gyml")),
            ("Name", ("string", "Body")))))])),))), 7)),
        (token_physics, S.byml_build(("dict", od((("ControllerSetPath", ("string", S.ref_of(token_set))),))), 7)))))


def main():
    failed = []

    def check(ok, what):
        if not ok:
            failed.append(what)
            print("FAIL: " + what)

    body = S.sarc_write(od(((S.POT_FALL_BODY_FROM, b"the body that falls"), (S.POT_FALL_DEATH, b"a dropped item's death"))))
    item = S.TRIFORCE_ITEM
    name = S.POT_FALL_AS % item
    data, own = S.pot_fall_pack(item, pickup(item), body, name)
    files = S.sarc_read(data)
    comps = S.byml_parse(files[S.ACTOR_FILE % name])[0][1]["Components"][1]
    ref = comps.get("ModelInfoRef", ("", ""))[1]
    held = S.MODEL_INFO_FILE % name
    check(ref == "?" + held and held in files and held in own,
          "the piece's falling pick-up has no ModelInfo of its own (%r): held up from a pot it is a long spike" % (ref,))
    if held in files:
        info = S.byml_parse(files[held])[0][1]
        scale = [struct.unpack("<f", info["DebugModelScale"][1][a][1])[0] for a in "XYZ"]
        piece = S.byml_parse(files[S.MODEL_INFO_FILE % item])[0][1]
        was = [struct.unpack("<f", piece["DebugModelScale"][1][a][1])[0] for a in "XYZ"]
        check(abs(scale[0] - was[0]) < 1e-6 and abs(scale[1] - was[1]) < 1e-6, "its size across is %r, not the piece's %r" % (scale[:2], was[:2]))
        check(scale[2] < was[2] / 4 and S.FIXES_VERSION >= 133, "its depth is %r, not far shallower than the piece's %r (8 times shallower makes it as a chest's)" % (scale[2], was[2]))
        check(info["FmdbName"][1] == S.TRIFORCE_GOLD_FMDB, "its model is not the piece's gold relief")
        check(abs(was[2] - S.TRIFORCE_SCALE * S.TRIFORCE_DEPTH) < 1e-6, "the piece's own ModelInfo was changed")
    # (another item's falling pick-up is as it was: the item's model, no ModelInfo of its own)
    data, own = S.pot_fall_pack("Item_X", pickup("Item_X"), body, S.POT_FALL_AS % "Item_X")
    comps = S.byml_parse(S.sarc_read(data)[S.ACTOR_FILE % "Item_X_Fall"])[0][1]["Components"][1]
    check("ModelInfoRef" not in comps and len(own) == 4, "another item's falling pick-up was given a ModelInfo: %r" % (dict(comps),))
    if failed:
        return 1
    print("PASS: a Triforce Piece's falling pick-up has a depth of %.1f, the piece %.1f" % (
        S.TRIFORCE_FALL_DEPTH, S.TRIFORCE_DEPTH))
    return 0


if __name__ == "__main__":
    sys.exit(main())
