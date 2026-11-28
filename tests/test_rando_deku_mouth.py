"""The Deku Tree's mouth open for the adult (the owner's ask, 2026-11-28, fixes 110). In the adult's Kokiri Forest the mouth
is shut by a curtain of vines (Land_Kokiri_DekuTree_A_08) with rocks, props and a stump before it; the child's map has the
open mouth (A_07) in the curtain's place. The seed tool takes the pieces out of the adult's Dynamic map and puts the
child's mouth in (deku_mouth_open), and since their collision stays in the forest's static compound cell, linked to each
actor by its Hash, it gives their bodies the curtain's own three material entries and makes those collide with nothing
(deku_mouth_bodies). Seen without a window on the owner's two saves (before and after the Forest Temple): the adult walks
in by the door's own trigger and out again, with host/hos_main.c's push through the door turned off. Checked on made-up
files and by source. No game files.

python -I -B tests/test_rando_deku_mouth.py
"""
import collections
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as seed  # noqa: E402

failed = False


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def actor(gyaml, at, h):
    return ("dict", collections.OrderedDict(Gyaml=("string", gyaml), Hash=(0xD5, struct.pack("<Q", h)),
                                            Translate=("array", [(0xD2, struct.pack("<f", c)) for c in at])))


def made_up_map():
    actors = [actor(name, at, 100 + k) for k, (name, at) in enumerate(seed.DEKU_MOUTH_OUT)]
    actors += [actor("Land_Kokiri_RockMossy_A_01", (106.9, 125.8, -7.4), 1), actor("Npc_DekuTreeChild", (83.8, 114.8, -27.1), 2)]
    adult = ("dict", collections.OrderedDict(Actors=("array", actors)))
    child = ("dict", collections.OrderedDict(Actors=("array", [actor("Land_Kokiri_DekuTree_A_08", (0, 0, 0), 3),
                                                                actor(seed.DEKU_MOUTH_IN, (103.0, 109.5, -29.6), 4)])))
    return seed.byml_build(adult, 7), seed.byml_build(child, 7)


def made_up_cell(hashes, materials=None):
    """A static compound with the tables deku_mouth_bodies reads: actors (32 bytes), bodies (20), materials (16), filters (16).
    hashes: (hash, first body, last body); materials: (material, sub-material) per entry."""
    materials = materials or [(1, 0)] * seed.DEKU_MOUTH_SPARE + list(seed.DEKU_MOUTH_SPARE_KINDS) + [(7, 0)] * 2
    count = 1 + max([last for _, first, last in hashes if first != 0xffffffff] + [0])
    acts = b"".join(struct.pack("<II8s16x", first, last, h) for h, first, last in hashes)
    bodies = b"".join(struct.pack("<IIHHII", b, 0x01000600, 0, 0, b % 3 if b < count - 1 else len(materials) - 1, 1) for b in range(count))
    mats = b"".join(struct.pack("<IIQ", m, s, 0) for m, s in materials)
    filts = struct.pack("<QQ", 0x3fffff, 0x7ffffffeeffffff) * len(materials)
    head = bytearray(b"Phive" + bytes(0x60 - 5))
    a = 0x60
    struct.pack_into("<II", head, 0x10, a, a + len(acts))
    struct.pack_into("<I", head, 0x1c, a + len(acts))
    m = a + len(acts) + len(bodies)
    struct.pack_into("<III", head, 0x20, m, m + len(mats), m + 2 * len(mats))
    return bytes(head) + acts + bodies + mats + filts + b"rest"


def main():
    check([n for n, _ in seed.DEKU_MOUTH_OUT].count("Land_Kokiri_DekuTree_A_08") == 1 and seed.DEKU_MOUTH_IN == "Land_Kokiri_DekuTree_A_07",
          "the curtain is not taken out once, or the child's open mouth is not what is put in")
    check(len(seed.DEKU_MOUTH_FILES) == 2 and "KokiriForest_Adult_Dynamic" in seed.DEKU_MOUTH_FILES[0] and "KokiriForest_Child_Dynamic" in seed.DEKU_MOUTH_FILES[1]
          and "KokiriForest_Adult_X2_Z1." in seed.DEKU_MOUTH_CELL, "not the adult's forest map from the child's, or not the adult's cell by the mouth")
    adult, child = made_up_map()
    try:
        out, hashes = seed.deku_mouth_open(adult, child)
        tree, _ = seed.byml_parse(out)
        left = [(a[1]["Gyaml"][1], struct.unpack("<Q", a[1]["Hash"][1])[0]) for a in tree[1]["Actors"][1]]
        check(left == [("Land_Kokiri_RockMossy_A_01", 1), ("Npc_DekuTreeChild", 2), (seed.DEKU_MOUTH_IN, 4)],
              "the pieces alone are not taken out, and the child's open mouth put in: %s" % left)
        check(hashes == [struct.pack("<Q", 100 + k) for k in range(len(seed.DEKU_MOUTH_OUT))], "the pieces' Hashes are not handed on")
    except (ValueError, struct.error, KeyError) as e:
        check(False, "a made-up map: %s" % e)
    short = seed.byml_parse(adult)[0]
    short[1]["Actors"] = ("array", short[1]["Actors"][1][1:])
    try:
        seed.deku_mouth_open(seed.byml_build(short, 7), child)
        check(False, "a map without the curtain was changed")
    except ValueError:
        pass
    # (the cell: two pieces with bodies 0-1 and 2, one with none, another actor with body 3)
    mine = [struct.pack("<Q", h) for h in (100, 101, 102)]
    cell = made_up_cell([(mine[0], 0, 1), (b"other!!!", 3, 3), (mine[1], 2, 2), (mine[2], 0xffffffff, 0xffffffff)])
    try:
        got = seed.deku_mouth_bodies(cell, mine)
        u32 = lambda d, at: struct.unpack_from("<I", d, at)[0]
        bodies, mats, filts = u32(cell, 0x1c), u32(cell, 0x20), u32(cell, 0x24)
        firsts = [u32(got, bodies + 20 * b + 12) for b in range(4)]
        check(len(got) == len(cell) and got[-4:] == b"rest", "the cell's size changed")
        check(firsts[:3] == [seed.DEKU_MOUTH_SPARE] * 3 and firsts[3] == u32(cell, bodies + 20 * 3 + 12),
              "the pieces' bodies alone are not given the spare entries: %s" % firsts)
        spare = range(seed.DEKU_MOUTH_SPARE, seed.DEKU_MOUTH_SPARE + 3)
        check(all(struct.unpack_from("<QQ", got, filts + 16 * m) == (0, 0) for m in spare)
              and all(struct.unpack_from("<QQ", got, filts + 16 * m) == struct.unpack_from("<QQ", cell, filts + 16 * m)
                      for m in range((filts - mats) // 16) if m not in spare)
              and got[mats:filts] == cell[mats:filts], "the spare entries alone do not collide with nothing, or a material changed")
    except (ValueError, struct.error) as e:
        check(False, "a made-up cell: %s" % e)
    for what, bad, hs in (
            ("no Phive file", cell.replace(b"Phive", b"Nope!", 1), mine),
            ("an actor not in it", cell, mine + [b"missing!"]),
            ("the spare entries not a Wood and two AirWalls", made_up_cell([(mine[0], 0, 1), (mine[1], 2, 2), (mine[2], 0xffffffff, 0xffffffff)],
                                                                            [(1, 0)] * (seed.DEKU_MOUTH_SPARE + 3) + [(7, 0)] * 2), mine)):
        try:
            seed.deku_mouth_bodies(bad, hs)
            check(False, "a cell with %s was changed" % what)
        except ValueError:
            pass
    # (another body using the spare entries: the last body of a cell whose last material is a spare one)
    used = made_up_cell([(mine[0], 0, 1), (b"other!!!", 2, 2)], [(1, 0)] * seed.DEKU_MOUTH_SPARE + list(seed.DEKU_MOUTH_SPARE_KINDS))
    try:
        seed.deku_mouth_bodies(used, mine[:1])
        check(False, "a cell whose spare entries another body uses was changed")
    except ValueError:
        pass
    src = open(seed.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    at = main_src.index("changed[rel], hashes = deku_mouth_open(data, child)")
    check(at < main_src.index("    # ---- the size table ----") and "changed[rel] = deku_mouth_bodies(" in main_src[at:at + 600]
          and main_src[at:at + 600].count("sizes[rel[:-3]] = len(changed[rel])") == 2 and "RANDO_TEST_DEKU" not in src,
          "the map and the cell are not both written, every seed, before the size table, with their sizes")
    check(seed.FIXES_VERSION >= 110, "FIXES_VERSION not past 109")
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    doors = host[host.index("} oot_adult_doors[] = {"):]
    check('{"InsideTheDekuTree", "KokiriForest"' not in doors[:doors.index("};")] and "HOS_OOT_TEST_NO_DEKU_DOOR" not in host,
          "the game's side still pushes the adult through the Deku Tree's door")
    print("FAIL" if failed else "PASS: the Deku Tree's mouth is open for the adult, its pieces' collision colliding with nothing")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
