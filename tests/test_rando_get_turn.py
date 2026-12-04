"""The ocarinas turn in the "You got" scene, and a chest shows one at all (bug 203, 2026-12-04: a chest with the Fairy
Ocarina said "You were given a Fairy Ocarina!" over Link's empty hands, seen without a window).

The game has the ocarinas only as what Link plays (an accessory: no item for a scene). A character's gift already gives
an item of our own in its place (OCARINA_HELD, bug 162), which a chest now gives too (chest_shown), and that item has
the Gold Skulltula token's pose, whose pose info plays its turn by itself (Rotate_Obj): held_ocarina_pack's turn_pack,
the token's pack, gives the item's actor the token's ASRef, ASInfoRef and AnimationRef with their two files. The songs
and the Triforce Piece turn by the same pose (as pick-ups made from the token).

    python -I -B tests/test_rando_get_turn.py
"""
import collections
import inspect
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
    if "turn_pack" not in inspect.signature(S.held_ocarina_pack).parameters or not hasattr(S, "chest_shown"):
        print("FAIL: an ocarina's held item has no pose (held_ocarina_pack takes no turn_pack): it does not turn, and a chest shows none")
        return 1
    od = collections.OrderedDict
    fairy = S.OCARINA
    build = lambda d: S.byml_build(("dict", od(d)), 7)
    own_pack = S.sarc_write(od([(S.ACTOR_FILE % fairy, build([])), (S.MODEL_INFO_FILE % fairy, build([("FmdbName", ("string", fairy))])),
                                (S.OCARINA_HELD_POUCH % fairy, build([]))]))
    from_pack = S.sarc_write(od([(S.ACTOR_FILE % S.OCARINA_HELD_FROM, build([])), (S.ACTOR_FILE % S.OCARINA_HELD_PARENT, build([]))]))
    info, anim = "Component/ASInfo/Obj_Token_Gold.engine__component__ASInfo.bgyml", "Component/AnimationParam/Obj_Token_Gold.engine__component__AnimationParam.bgyml"
    token = S.sarc_write(od([(S.ACTOR_FILE % S.PICKUP_BASE, build([("Components", ("dict", od([("ASInfoRef", ("string", "?" + info)), ("ASRef", ("string", "?AS/Obj_Token_Gold.root.asb")),
                                                                                                    ("AnimationRef", ("string", "?" + anim))])))])),
                             (info, build([("AutoPlayASName", ("string", "Rotate_Obj"))])), (anim, build([]))]))
    data, parts = S.held_ocarina_pack(fairy, own_pack, from_pack, token)
    files = S.sarc_read(data)
    comps = S.byml_parse(files[S.ACTOR_FILE % S.OCARINA_HELD[fairy]])[0][1]["Components"][1]
    check(comps.get("ASRef", ("", ""))[1] == "?AS/Obj_Token_Gold.root.asb" and comps.get("ASInfoRef", ("", ""))[1] == "?" + info and
          comps.get("AnimationRef", ("", ""))[1] == "?" + anim, "the held item's actor does not name the token's pose: %r" % {k: v[1] for k, v in comps.items()})
    check(info in files and anim in files and files[info] == S.sarc_read(token)[info], "the held item's pack lacks the pose's two files")
    held_model = S.MODEL_INFO_FILE % S.OCARINA_HELD[fairy]   # (larger, in a file of its own name: the ocarina Link plays keeps its size)
    check(comps["ModelInfoRef"][1] == "?" + held_model and held_model in files and S.MODEL_INFO_FILE % fairy not in files and
          comps["ActorNameRef"][1] == S.OCARINA_HELD_NAME % fairy, "its model is not its own file, or its name for the pouch is no longer the ocarina's")
    if held_model in files:
        import struct
        info = S.byml_parse(files[held_model])[0][1]
        check(info["FmdbName"][1] == fairy and all(abs(struct.unpack("<f", info["DebugModelScale"][1][x][1])[0] - S.OCARINA_HELD_SCALE) < 1e-6 for x in "XYZ") and
              S.OCARINA_HELD_SCALE > 1, "the held ocarina's model is not the ocarina's, larger")
    plain, _ = S.held_ocarina_pack(fairy, own_pack, from_pack)
    check("ASRef" not in S.byml_parse(S.sarc_read(plain)[S.ACTOR_FILE % S.OCARINA_HELD[fairy]])[0][1]["Components"][1], "without the token's pack the item is not as before")
    try:
        S.held_ocarina_pack(fairy, own_pack, from_pack, from_pack)
        check(False, "a pack that is not the token's does not stop")
    except ValueError:
        pass
    shown = S.chest_shown({1: fairy, 2: S.OCARINA_TIME, 3: S.MASTER, 4: S.HAM})
    check(shown == {1: S.OCARINA_HELD[fairy], 2: S.OCARINA_HELD[S.OCARINA_TIME], 3: S.MASTER_PICKUP, 4: S.HAM}, "a chest is not written with the ocarina's held item: %r" % (shown,))
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    main_src = src[src.index("\ndef main("):]
    check("held_used |= set(gives.values()) & set(OCARINA_HELD)" in main_src and "held_ocarina_pack(ocarina, read_pack(ocarina), read_pack(OCARINA_HELD_FROM), read_pack(PICKUP_BASE))" in main_src,
          "main does not make the held item for a chest's ocarina, with the token's pose")
    print("FAIL" if failed else "PASS: an ocarina from a chest is shown as its held item, which turns by the token's pose")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
