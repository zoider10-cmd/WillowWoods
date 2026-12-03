"""The adult at the bottom of Kakariko's well (the owner's ask, 2026-12-02): a test hook, not a setting. The wall before the
dungeon's door is part of the well's own Land_ piece, so which of its collision's material entries are the wall's alone is
found in the game, one entry at a time: <game>\\rando\\test_well_wall.txt switches chosen entries of the well's bodies off
(well_wall_off). Only those entries' filters change; nothing else in the cell, and never an entry another body uses. Checked on
made-up files and by source. No game files.

python -I -B tests/test_rando_well_wall.py"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "rando"))
import rando_seed as seed  # noqa: E402

WELL, OTHER = b"well-A01", b"another!"
KINDS = ((7, 0), (14, 0), (27, 0), (14, 16))   # (the well's two bodies' entries, in order)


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


def model(parts, count_extra=0, meshes=1):
    """a made-up BFRES: parts (name, [(submesh offset, count)]); each part an FSHP (0x60 bytes) with its name, its mesh
    (0x38 bytes: submeshes' place, the index count at +0x2c, their number at +0x34) and its submeshes (8 bytes each)"""
    out = bytearray(b"FRES" + bytes(0xfc))
    heads = []
    for name, subs in parts:
        heads.append(len(out))
        out += bytes(0x60)
    for (name, subs), head in zip(parts, heads):
        name_at = len(out)
        out += struct.pack("<H", len(name)) + name.encode() + b"\0" * (8 - (len(name) + 2) % 8)
        mesh = len(out)
        out += bytes(0x38)
        sub_at = len(out)
        for off, n in subs:
            out += struct.pack("<II", off, n)
        struct.pack_into("<4sI", out, head, b"FSHP", 2)
        struct.pack_into("<Q", out, head + 8, name_at)
        struct.pack_into("<Q", out, head + 0x18, mesh)
        out[head + 0x5b] = meshes
        struct.pack_into("<Q", out, mesh, sub_at)
        struct.pack_into("<I", out, mesh + 0x2c, sum(n for _, n in subs) + count_extra)
        struct.pack_into("<H", out, mesh + 0x34, len(subs))
    return bytes(out)


def model_parts(data):
    """{a part's name: (its mesh's index count, [its submeshes' counts])} of a model() file"""
    out, at = {}, data.find(b"FSHP")
    while at >= 0:
        name_at, mesh = struct.unpack_from("<Q", data, at + 8)[0], struct.unpack_from("<Q", data, at + 0x18)[0]
        n = struct.unpack_from("<H", data, name_at)[0]
        subs, nsub = struct.unpack_from("<Q", data, mesh)[0], struct.unpack_from("<H", data, mesh + 0x34)[0]
        out[data[name_at + 2:name_at + 2 + n].decode()] = (struct.unpack_from("<I", data, mesh + 0x2c)[0],
                                                           [struct.unpack_from("<I", data, subs + 8 * k + 4)[0] for k in range(nsub)])
        at = data.find(b"FSHP", at + 4)
    return out


# (another actor's body 0 uses entry 0; the well's bodies 1-2: its first uses 1-3, its second 4)
RECORDS = [(OTHER, 0, 0), (WELL, 1, 2)]
BODIES = [(0, 1), (1, 3), (4, 1)]
MATERIALS = [(7, 0)] + list(KINDS)


class Well(unittest.TestCase):
    def test_only_the_chosen_entries_change(self):
        before = cell(RECORDS, BODIES, MATERIALS)
        filters = struct.unpack_from("<I", before, 0x24)[0]
        for places in ([2], [0, 1], [3], [0, 1, 2, 3]):
            after = seed.well_wall_off(before, WELL, KINDS, places)
            self.assertEqual(len(before), len(after))
            changed = {(k - filters) // 16 for k in range(len(before)) if before[k] != after[k]}
            self.assertEqual({1 + p for p in places}, changed)
            for p in places:
                self.assertEqual((0, 0), struct.unpack_from("<QQ", after, filters + 16 * (1 + p)))

    def test_nothing_is_changed_when_anything_is_not_as_known(self):
        wrong = {
            "the well isn't there": (RECORDS[:1], BODIES, MATERIALS, [2]),
            "the well is there twice": (RECORDS + [(WELL, 1, 1)], BODIES, MATERIALS, [2]),
            "its entries are other kinds": (RECORDS, BODIES, [(7, 0), (7, 0), (14, 0), (1, 0), (14, 16)], [2]),
            "it has more entries than known": (RECORDS, [(0, 1), (1, 4), (4, 1)], MATERIALS, [2]),
            "another body uses the entry": (RECORDS, [(0, 2), (1, 3), (4, 1)], MATERIALS, [0]),
            "a place outside its entries": (RECORDS, BODIES, MATERIALS, [4]),
            "another actor's body uses its second body's entry": (RECORDS, [(4, 1), (1, 3), (4, 1)], MATERIALS, [3]),
            "no place at all": (RECORDS, BODIES, MATERIALS, []),
            "it has no body": ([(OTHER, 0, 0), (WELL, 0xffffffff, 0xffffffff)], BODIES, MATERIALS, [2]),
        }
        for what, (records, bodies, materials, places) in wrong.items():
            with self.subTest(what):
                self.assertRaises(ValueError, seed.well_wall_off, cell(records, bodies, materials), WELL, KINDS, places)
        self.assertRaises(ValueError, seed.well_wall_off, b"not phive" + bytes(64), WELL, KINDS, [2])

    def test_the_test_file(self):
        self.assertEqual({"dry": [4, 0], "rainy": [1]}, seed.well_test_lines("dry 4  # the AirWall\n\nrainy 1\ndry 0\n# a note"))
        self.assertEqual({}, seed.well_test_lines("# nothing\n"))
        self.assertEqual({"door": [], "drybottom": [1]}, seed.well_test_lines("door\ndrybottom 1\n"))
        for bad in ("wet 4", "dry", "dry four", "dry -1"):
            self.assertRaises(ValueError, seed.well_test_lines, bad)

    def test_the_door_part_is_drawn_with_nothing(self):
        before = model([("Other", [(0, 6)]), ("Door", [(0, 30), (30, 12)])])
        after = seed.well_door_hidden(before, "Door")
        self.assertEqual(len(before), len(after))
        door = model_parts(after)["Door"]
        self.assertEqual((0, [0, 0]), door)
        self.assertEqual((6, [6]), model_parts(after)["Other"])   # (another part untouched)
        changed = [k for k in range(len(before)) if before[k] != after[k]]
        self.assertTrue(changed and all(k >= 0x100 for k in changed))   # (only the meshes' and submeshes' counts)

    def test_the_door_left_alone_when_not_as_known(self):
        wrong = {
            "no such part": model([("Other", [(0, 6)])]),
            "the part twice": model([("Door", [(0, 6)]), ("Door", [(0, 6)])]),
            "submeshes not adding up": model([("Door", [(0, 6)])], count_extra=1),
            "two meshes": model([("Door", [(0, 6)])], meshes=2),
        }
        for what, data in wrong.items():
            with self.subTest(what):
                self.assertRaises(ValueError, seed.well_door_hidden, data, "Door")
        self.assertRaises(ValueError, seed.well_door_hidden, b"not FRES" + bytes(256), "Door")

    def test_the_known_pieces_and_the_hook(self):
        dry, rainy = seed.WELL_PIECES["dry"], seed.WELL_PIECES["rainy"]
        self.assertIn("KakarikoVillage_Adult_X3_Z4", dry[0])
        self.assertIn("KakarikoVillage_Adult_Alternative_X3_Z4", rainy[0])
        self.assertEqual(((27, 0),), tuple(k for k in dry[2] if k[0] == seed.AIRWALL))   # (the dry well's one AirWall entry)
        self.assertFalse([k for k in rainy[2] if k[0] == seed.AIRWALL])   # (the rainy one has none)
        src = open(seed.__file__, encoding="utf-8").read()
        self.assertIn("os.path.join(game, \"rando\", WELL_TEST_FILE)", src)   # (read from the game's rando folder only)
        self.assertNotIn("_Child_", dry[0] + rainy[0])   # (the child's cells are never touched)


if __name__ == "__main__":
    unittest.main()
