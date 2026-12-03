"""The well's bottom door, open for the adult in every seed (the owner's ask, 2026-12-02; fixes 121, WELL_DOOR_WALLS). The
door is part of the adult's well-bottom piece: its collision one material entry of that piece's bodies in the adult's two
cells (well_wall_off), its picture one part of its model (well_door_hidden, the part the owner found in Switch Toolbox).
Only those bytes change, the files keep their size, and nothing changes when a file is not as known. Checked on made-up
files and by source. No game files.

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


def tri_model(name, tris, attr=b"_p0"):
    """a made-up BFRES with one part named name drawing tris (each three (x, y, z)), each corner a vertex of its own: the
    buffers' start at 0x170 of the header; the part's FVTX (its attribute `attr`, four half floats, stride 8) and mesh (u16
    indices) as model_tris_hidden reads them"""
    head = bytearray(b"FRES" + bytes(0x1fc))
    shp = len(head)
    body = bytearray(bytes(0x60))
    def put(blob):
        at = shp + len(body)
        body.extend(blob + bytes(-len(blob) % 8))
        return at
    name_at = put(struct.pack("<H", len(name)) + name.encode() + b"\0")
    attr_name = put(struct.pack("<H", len(attr)) + attr + b"\0")
    attr_at = put(struct.pack("<Q", attr_name) + b"\x05\x15\x00\x00\x00\x00\x00\x00")
    strides = put(struct.pack("<I", 8))
    vtx = put(bytes(0x58))
    mesh = put(bytes(0x38))
    base = shp + len(body)
    verts = b"".join(struct.pack("<4e", *p, 1) for t in tris for p in t)
    idx = struct.pack("<%dH" % (3 * len(tris)), *range(3 * len(tris)))
    out = head + body + verts + idx
    struct.pack_into("<I", out, 0x170, base)
    struct.pack_into("<4sI", out, shp, b"FSHP", 2)
    struct.pack_into("<QQQ", out, shp + 8, name_at, vtx, mesh)
    out[shp + 0x5b] = 1
    struct.pack_into("<Q", out, vtx + 8, attr_at)
    struct.pack_into("<Q", out, vtx + 0x38, strides)
    struct.pack_into("<I", out, vtx + 0x48, 0)   # (the vertices at the buffers' start)
    struct.pack_into("<I", out, vtx + 0x50, 3 * len(tris))   # (their count)
    struct.pack_into("<III", out, mesh + 0x20, len(verts), 0, 1)
    struct.pack_into("<II", out, mesh + 0x28, 1, 3 * len(tris))
    return bytes(out)


def tri_indices(data):
    """a tri_model()'s triangles' indices"""
    base = struct.unpack_from("<I", data, 0x170)[0]
    shp = data.find(b"FSHP")
    mesh = struct.unpack_from("<Q", data, shp + 0x18)[0]
    off, count = struct.unpack_from("<I", data, mesh + 0x20)[0], struct.unpack_from("<I", data, mesh + 0x2c)[0]
    return [struct.unpack_from("<3H", data, base + off + 6 * t) for t in range(count // 3)]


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

    def test_only_the_triangles_in_the_boxes_are_hidden(self):
        # (a plug face at z 1, a wall at z 0 and x 5 to 6, a floor's triangle at y -1: only the plug's two go)
        tris = [((-1, -1, 1), (1, -1, 1), (-1, 1, 1)), ((1, -1, 1), (1, 1, 1), (-1, 1, 1)),
                ((5, 0, 0), (6, 0, 0), (5, 1, 0)), ((-1, -1, 0), (1, -1, 0), (1, -1, 2))]
        before = tri_model("Plug", tris)
        box = (((-2, -2, 0.9), (2, 2, 1.1)),)
        after = seed.model_tris_hidden(before, "Plug", box, 2)
        self.assertEqual(len(before), len(after))
        got = tri_indices(after)
        self.assertEqual([(0, 0, 0), (3, 3, 3), (6, 7, 8), (9, 10, 11)], got)
        self.assertRaises(ValueError, seed.model_tris_hidden, before, "Plug", box, 3)   # (the part not as known)
        self.assertRaises(ValueError, seed.model_tris_hidden, before, "Other", box, 2)
        self.assertRaises(ValueError, seed.model_tris_hidden, tri_model("Plug", tris, attr=b"_n0"), "Plug", box, 2)

    def test_the_known_door(self):
        self.assertEqual(2, len(seed.WELL_DOOR_WALLS))
        for rel, piece, kinds, place in seed.WELL_DOOR_WALLS:
            self.assertIn("KakarikoVillage_Adult", rel)
            self.assertNotIn("_Child_", rel)   # (the child's cells are never touched)
            self.assertEqual((10, 0), kinds[place])   # (the door's entry: the piece's one of kind 10, the metal)
            self.assertEqual(1, sum(1 for k in kinds if k[0] == 10))
        self.assertIn("BurnedParts_A_17", seed.WELL_DOOR_MODEL)
        self.assertEqual("Mesh_37__Mt_Stone_Kakariko_WellParts_A", seed.WELL_DOOR_SHAPE)


if __name__ == "__main__":
    unittest.main()
