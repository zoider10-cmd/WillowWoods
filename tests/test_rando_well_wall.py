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
        for bad in ("wet 4", "dry", "dry four", "dry -1"):
            self.assertRaises(ValueError, seed.well_test_lines, bad)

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
