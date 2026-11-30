"""Bug 181 (the owner, 2026-11-30): with Either age's items, young Link's Hookshot pulls him up to the Forest Temple's door, but two
invisible walls that only his map has (FldObj_AirWall_Player_Unridable) keep him out. With that setting alone, the seed tool takes both
out of his maps (meadow_walls_out). Their collision stays in his meadow's static compound cell, linked by Hash, so the one
material entry that they use, and nothing else, is made to collide with nothing (meadow_walls_bodies). The adult's files aren't
touched. Checked on made-up files and by source. No game files.

python -I -B tests/test_rando_meadow_wall.py"""
import collections
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "rando"))
import rando_seed as seed  # noqa: E402

A, B, C = b"wall-A!!", b"wall-B!!", b"another!"


def actor(gyaml, at, h):
    return ("dict", collections.OrderedDict(Gyaml=("string", gyaml), Hash=(0xD5, h),
                                            Translate=("array", [(0xD2, struct.pack("<f", c)) for c in at])))


def made_up_map(*actors):
    return seed.byml_build(("dict", collections.OrderedDict(Actors=("array", list(actors)))), 7)


def cell(records, bodies, materials):
    """records: (hash, first body, last); bodies: (first material, how many); materials: (material, sub-material)"""
    acts = b"".join(struct.pack("<II8s16x", first, last, h) for h, first, last in records)
    body = b"".join(struct.pack("<IIHHII", k, 0, 0, 0, first, n) for k, (first, n) in enumerate(bodies))
    mats = b"".join(struct.pack("<IIQ", m, sub, 9) for m, sub in materials)
    filts = b"".join(struct.pack("<QQ", 0x3fffff, 0x77) for _ in materials)
    at = [0x40]
    for part in (acts, body, mats, filts):
        at.append(at[-1] + len(part))
    head = bytearray(0x40)
    head[:6] = b"Phive\0"
    for where, value in zip((0x10, 0x14, 0x1c, 0x20, 0x24, 0x28), (at[0], at[1], at[1], at[2], at[3], at[4])):
        struct.pack_into("<I", head, where, value)
    return bytes(head) + acts + body + mats + filts + b"rest"


RECORDS = [(C, 0, 0), (A, 1, 1), (B, 2, 2)]
BODIES, KINDS = [(0, 1), (1, 1), (1, 1)], [(7, 0), (27, 0)]


class Meadow(unittest.TestCase):
    def test_only_the_two_walls_go_and_their_hashes_are_given(self):
        name, (door, inner) = seed.MEADOW_WALL, seed.MEADOW_WALLS
        for at, h in ((door, A), (inner, B)):
            data = made_up_map(actor(name, (1.0, 2.0, 3.0), C), actor(name, at, h), actor("Obj_HookShotTarget_A_01", at, b"target!!"))
            out, gone = seed.meadow_walls_out(data, (at,))
            left = seed.byml_parse(out)[0][1]["Actors"][1]
            self.assertEqual(([h], [C, b"target!!"]), (gone, [a[1]["Hash"][1] for a in left]))
        for data in (made_up_map(actor(name, (1.0, 2.0, 3.0), C)), made_up_map(actor(name, door, A), actor(name, door, B))):
            self.assertRaises(ValueError, seed.meadow_walls_out, data, (door,))

    def test_their_entry_alone_collides_with_nothing(self):
        before = cell(RECORDS, BODIES, KINDS)
        after = seed.meadow_walls_bodies(before, [A, B])
        self.assertEqual(len(before), len(after))
        filters = struct.unpack_from("<I", before, 0x24)[0]
        self.assertEqual((0, 0), struct.unpack_from("<QQ", after, filters + 16))
        self.assertEqual([filters + 16 <= k < filters + 32 for k in range(len(before)) if before[k] != after[k]].count(False), 0)

    def test_nothing_else_is_ever_changed(self):
        wrong = {
            "another object uses the entry": (RECORDS, [(1, 1), (1, 1), (1, 1)], KINDS, [A, B]),
            "another object's entries reach it": (RECORDS, [(0, 2), (1, 1), (1, 1)], KINDS, [A, B]),
            "a wall isn't there": (RECORDS, BODIES, KINDS, [A, b"missing!"]),
            "a wall is there twice": (RECORDS + [(A, 1, 1)], BODIES, KINDS, [A, B]),
            "it isn't an AirWall": (RECORDS, BODIES, [(7, 0), (1, 0)], [A, B]),
            "a wall has no body": ([(C, 0, 0), (A, 0xffffffff, 0xffffffff), (B, 2, 2)], BODIES, KINDS, [A, B]),
            "only one of the two uses it": (RECORDS, [(0, 1), (1, 1), (2, 1)], KINDS + [(27, 0)], [A]),
        }
        for what, (records, bodies, kinds, hashes) in wrong.items():
            if what == "only one of the two uses it":   # (that is fine: each wall's own entry, and no other's)
                seed.meadow_walls_bodies(cell(records, bodies, kinds), hashes)
                continue
            with self.subTest(what), self.assertRaises(ValueError):
                seed.meadow_walls_bodies(cell(records, bodies, kinds), hashes)
        with self.assertRaises(ValueError):
            seed.meadow_walls_bodies(cell(RECORDS, BODIES, KINDS).replace(b"Phive", b"Nope!", 1), [A, B])

    def test_it_is_young_links_meadow_and_only_with_either_ages_items(self):
        self.assertEqual({(-6.9, 118.5, -117.6), (-8.7, 122.9, -128.8)}, set(seed.MEADOW_WALLS))
        for rel in seed.MEADOW_FILES + (seed.MEADOW_CELL,):
            self.assertIn("SacredForestMeadow_Child_", rel)
        with open(seed.__file__, encoding="utf-8") as f:
            source = f.read()
        main = source[source.index("\ndef main():"):]
        at = main.index("meadow_walls_bodies(")
        self.assertIn("if a.ageless & 2:   # (bug 181", main[:at])
        self.assertLess(main.index("if a.ageless & 2:   # (bug 181"), at)
        self.assertNotIn("\n    print(", main[main.index("if a.ageless & 2:   # (bug 181"):at])


if __name__ == "__main__":
    unittest.main()
