"""A Triforce Piece looks like the game's own Triforce, not like a Gold Skulltula's token (asked by the owner, 2026-12-04).

The piece is an item of our own made from the token's pack (custom_pack), so it had the token's model. The game has a
Triforce model of its own, the gold relief over the Door of Time (Obj_TimeTemple_TriforceRelief_A_01, seen in play:
share/triforce-game-models.png). triforce_pack gives the piece a ModelInfo of its own naming that model, at the size of
an item (TRIFORCE_SCALE), and its actor names that file; triforce_look_fields gives its row of the list of actors the
relief's model, box and the larger of the heaps.

Game-free: the two functions on a made-up token's pack and list.

    python -I -B tests/test_rando_triforce_look.py
"""
import collections
import os
import struct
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
    if not all(hasattr(S, n) for n in ("triforce_pack", "triforce_look_fields", "TRIFORCE_LOOK", "TRIFORCE_SCALE")):
        print("FAIL: the seed tool gives the Triforce Piece no look of its own: it is the Gold Skulltula's token's model")
        return 1
    od = collections.OrderedDict
    token_info = S.MODEL_INFO_FILE % "Obj_Token_Gold"
    one = (0xD2, struct.pack("<f", 1.0))
    pack = S.sarc_write(od([
        (S.ACTOR_FILE % S.TRIFORCE_PARENT, S.byml_build(("dict", od([("Components", ("dict", od([("ModelInfoRef", ("string", "?" + token_info))])))])), 7)),
        (token_info, S.byml_build(("dict", od([("DebugModelScale", ("dict", od((a, one) for a in "XYZ"))), ("FmdbName", ("string", "Obj_Token_Gold")),
                                               ("ModelProjectName", ("string", "Obj_Token_Gold"))])), 7))]))
    new, parts = S.triforce_pack(pack)
    files = S.sarc_read(new)
    own = S.MODEL_INFO_FILE % S.TRIFORCE_ITEM
    check(own in files and own in parts and S.ACTOR_FILE % S.TRIFORCE_ITEM in parts, "the piece's pack has no ModelInfo of its own listed as its own file: %r" % (parts,))
    if own in files:
        info = S.byml_parse(files[own])[0][1]
        check((info["FmdbName"][1], info["ModelProjectName"][1]) == (S.TRIFORCE_GOLD_FMDB, S.TRIFORCE_LOOK[1]),
              "the piece's model is %s of %s, not the relief's gold copy" % (info["FmdbName"][1], info["ModelProjectName"][1]))
        scale = [struct.unpack("<f", info["DebugModelScale"][1][a][1])[0] for a in "XYZ"]
        want = [S.TRIFORCE_SCALE, S.TRIFORCE_SCALE, S.TRIFORCE_SCALE * S.TRIFORCE_DEPTH]   # (the owner, 2026-12-04: thicker)
        check(all(abs(v - w) < 1e-6 for v, w in zip(scale, want)) and S.TRIFORCE_DEPTH > 1, "the piece's size is %r, not %r" % (scale, want))
    check(len(S.TRIFORCE_GOLD_FMDB) == len(S.TRIFORCE_LOOK[0]) and len(S.TRIFORCE_TEX_TO) == len(S.TRIFORCE_TEX_FROM), "the gold copy's names are not as long as the relief's")
    gold = S.triforce_gold((200, 200, 200))
    check(gold[0] > gold[1] > gold[2] and abs(max(gold) - 200) < 1, "a grey is not turned gold of its brightness: %r" % (gold,))
    # (a made-up BC4 texture: a BNTX with one BRTI, its name and its three blocks)
    bntx = bytearray(0x140)
    bntx[0:4], bntx[0x20:0x24] = b"BNTX", b"BRTI"
    struct.pack_into("<IIii", bntx, 0x20 + 0x1c, 0x1d01, 0, 4, 12)
    struct.pack_into("<I", bntx, 0x20 + 0x50, 24)
    struct.pack_into("<Q", bntx, 0x20 + 0x60, 0x100)
    struct.pack_into("<Q", bntx, 0x20 + 0x70, 0x110)
    struct.pack_into("<H5s", bntx, 0x100, 5, b"t_Rgh")
    struct.pack_into("<Q", bntx, 0x110, 0x120)
    bntx[0x120:0x138] = bytes([200, 40] + [0x5a] * 6 + [40, 200] + [0xa5] * 6 + [254, 253] + [1] * 6)
    rough = S.triforce_rough(bytes(bntx))
    blocks = [rough[0x120 + 8 * k:0x128 + 8 * k] for k in range(3)]
    check(all(b[0] >= a and b[1] >= c for b, a, c in zip(blocks, (200, 40, 254), (40, 200, 253))) and blocks[0][1] > 40 and
          (blocks[0][0] > blocks[0][1]) and (blocks[1][0] <= blocks[1][1]) and blocks[2][0] > blocks[2][1] and
          all(b[2:] == bntx[0x122 + 8 * k:0x128 + 8 * k] for k, b in enumerate(blocks)) and rough[:0x120] == bytes(bntx[:0x120]),
          "the roughness is not raised with each block's kind and picks kept: %r" % (blocks,))
    actor = S.byml_parse(files[S.ACTOR_FILE % S.TRIFORCE_ITEM])[0][1]
    check(actor["$parent"][1] == S.ACTOR_REF % S.TRIFORCE_PARENT and actor["Components"][1]["ModelInfoRef"][1] == "?" + own,
          "the piece's actor does not name its own ModelInfo over its parent's")
    token = S.byml_parse(files[token_info])[0][1]
    check(token["FmdbName"][1] == "Obj_Token_Gold", "the token's own ModelInfo was changed: a Gold Skulltula's token would look like the Triforce")

    def row(name, model, heap):
        return ("dict", od([("FmdbName", ("string", model)), ("InstanceHeapSize", (0xD1, struct.pack("<I", heap))), ("ModelAabbMax", ("string", model + " max")),
                            ("ModelProjectName", ("string", model)), ("__RowId", ("string", name))]))
    table = S.byml_build(("array", [row(S.TRIFORCE_PARENT, "Obj_Token_Gold", 5000), row(S.TRIFORCE_LOOK[0], "Relief", 9000)]), 7)
    fields = S.triforce_look_fields(table)
    check(fields.get("FmdbName") == ("string", S.TRIFORCE_GOLD_FMDB) and fields.get("ModelAabbMax") == ("string", "Relief max") and
          struct.unpack("<I", fields["InstanceHeapSize"][1])[0] == 9000, "the row's fields are not the relief's model, box and the larger heap: %r" % (fields,))
    try:
        S.triforce_look_fields(S.byml_build(("array", [row(S.TRIFORCE_PARENT, "Obj_Token_Gold", 5000)]), 7))
        check(False, "a list without the relief's row does not stop")
    except ValueError:
        pass
    print("FAIL" if failed else "PASS: a Triforce Piece has the game's own Triforce as its look")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
