"""Navi's middle takes her colour (bug 193; the owner chose 2026-12-03 that every fairy of her model shares it). Her white
middle is one colour setting of her model's body materials (Model/Npc_Navi.Npc_Navi.bfres, shader param NAVI_BODY_PARAM in
Mt_Body and Mt_Body_AlphaMask), not a picture: the cosmetics tool writes it there (navi_body), the wings and every other
setting left, the file the same size, and nothing changed when the file is not as known. White is white, Black dark, a
colour strong. Checked on a made-up model file. No game files.

python -I -B tests/test_rando_navi_body.py"""
import colorsys
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "rando"))
import rando_cosmetics as cos  # noqa: E402

BODY = bytes.fromhex("d8c1e8467d2747e6")
OTHER = bytes.fromhex("802228feda1b181a")
GAME_WHITE = (0.731, 0.677, 0.595)


def model(mats, params=((OTHER, 0), (BODY, 16)), count=None):
    """a made-up BFRES: materials (name, 32 bytes of param data as 8 floats), sharing one shader assign whose param list
    is `params` ((hash, offset in the data), each a four-float colour)"""
    out = bytearray(b"FRES" + bytes(0xfc))

    def put(blob):
        at = len(out)
        out.extend(blob + bytes(-len(blob) % 8))
        return at
    arr = put(b"".join(struct.pack("<Q8sHHI", 0, h, off, 15, 0) for h, off in params))
    dic = put(struct.pack("<II", 0, len(params) if count is None else count))
    assign = put(bytes(0x50))
    struct.pack_into("<QQ", out, assign + 0x20, arr, dic)
    struct.pack_into("<H", out, assign + 0x4a, len(params))
    info = put(struct.pack("<Q", assign))
    heads = [put(bytes(0xb0)) for _ in mats]
    for head, (name, floats) in zip(heads, mats):
        name_at = put(struct.pack("<H", len(name)) + name.encode() + b"\0")
        data = put(struct.pack("<8f", *floats))
        struct.pack_into("<4s", out, head, b"FMAT")
        struct.pack_into("<QQ", out, head + 8, name_at, info)
        struct.pack_into("<Q", out, head + 0x58, data)
    return bytes(out)


KNOWN = [("Mt_Body", (0.5, 0.46, 0.38, 1) + GAME_WHITE + (1,)), ("Mt_Body_AlphaMask", (0.5, 0.46, 0.38, 1) + GAME_WHITE + (1,)),
         ("Mt_Wings", (0.5, 0.46, 0.38, 1, 1, 1, 1, 1))]


def colours(data):
    """{a material's name: its 8 floats} of a model() file"""
    out, at = {}, data.find(b"FMAT")
    while at >= 0:
        name_at, data_at = struct.unpack_from("<Q", data, at + 8)[0], struct.unpack_from("<Q", data, at + 0x58)[0]
        n = struct.unpack_from("<H", data, name_at)[0]
        out[data[name_at + 2:name_at + 2 + n].decode()] = struct.unpack_from("<8f", data, data_at)
        at = data.find(b"FMAT", at + 4)
    return out


class NaviBody(unittest.TestCase):
    def test_her_middle_takes_the_colour(self):
        before = model(KNOWN)
        after = cos.navi_body(before, (1.0, 0.1, 0.1))
        self.assertEqual(len(before), len(after))
        got = colours(after)
        for mat in ("Mt_Body", "Mt_Body_AlphaMask"):
            self.assertEqual((1.0, 0.1, 0.1), tuple(round(x, 4) for x in got[mat][4:7]))
            self.assertEqual(colours(before)[mat][:4] + (1.0,), got[mat][:4] + got[mat][7:])   # (the rest as it was)
        self.assertEqual(colours(before)["Mt_Wings"], got["Mt_Wings"])   # (the wings left)
        self.assertLessEqual(sum(1 for a, b in zip(before, after) if a != b), 24)   # (two colours of three floats)

    def test_left_alone_when_not_as_known(self):
        wrong = {
            "another white": model([("Mt_Body", (0,) * 4 + (1, 1, 1, 1))] + KNOWN[1:]),
            "no body param": model(KNOWN, params=((OTHER, 0),)),
            "the param twice": model(KNOWN, params=((OTHER, 0), (BODY, 16), (BODY, 0))),
            "a count that disagrees": model(KNOWN, count=5),
            "no body material": model(KNOWN[2:]),
        }
        for what, data in wrong.items():
            with self.subTest(what):
                self.assertRaises(ValueError, cos.navi_body, data, (1.0, 0.1, 0.1))
        self.assertRaises(ValueError, cos.navi_body, b"not FRES" + bytes(256), (1.0, 0.1, 0.1))

    def test_the_colours(self):
        def of(name):
            return cos.navi_body_colour(cos.COLOURS[cos.colour_of(name)])
        self.assertIsNone(of("The game's"))
        self.assertEqual((1.0, 1.0, 1.0), of("White"))
        self.assertLess(max(of("Black")), 0.1)
        for name, hue in (("Red", 358), ("Green", 105), ("Blue", 222), ("Yellow", 50)):
            h, s, v = colorsys.rgb_to_hsv(*of(name))
            self.assertLess(abs((h * 360 - hue + 180) % 360 - 180), 2.0, name)
            self.assertGreaterEqual(s, 0.8, name)   # (NAVI_BODY_LEAST: "more noticeable", 2026-12-03)
            self.assertEqual(1.0, v, name)

    def test_the_mod_writes_it(self):
        self.assertGreaterEqual(cos.VERSION, 10)   # (a mod made before is written again at Play)
        self.assertGreaterEqual(cos.VERSION, 11)   # (her colours stronger, 2026-12-03)
        self.assertGreaterEqual(cos.STRONGER["navi"], 0.9)
        self.assertEqual("Model/Npc_Navi.Npc_Navi.bfres.zs", cos.NAVI_MODEL)
        self.assertEqual(BODY, cos.NAVI_BODY_PARAM)
        src = open(cos.__file__, encoding="utf-8").read()
        main = src[src.index("\ndef main():"):]
        self.assertIn("navi_body(", main)


if __name__ == "__main__":
    unittest.main()
