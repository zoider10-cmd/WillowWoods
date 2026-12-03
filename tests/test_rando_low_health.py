"""Low-health warning (rando_low_health, asked 2026-12-03): a Quality of life setting, off by default, that moves no item.
On, the whole low-health warning is gone, ported from REALAZK's OOTRR (qol/low_health.rs, OOTRR 8146930, d2c288b):
  - low_health_graph: in an age's animation graph (AS/Player_*.root.asb) the six IsCautionLife selectors' "yes" branch
    made their "no" (the tired pose and face);
  - low_health_hud: in the HUD's layout archive the heart gauges' Pinch curves held at 0 and HeartNoticeLoop at 1, four
    copies of each gauge (the hearts' flashing);
  - low_health_silence and low_health_bank: the beep's stream and its start in the player's sound bank silent, the CRC32
    made the silence's;
  - low_health_pulse: PlayerGameParam's DamageColorCurve all 0 in a player's pack (the red pulse).
Each changes only what it should, keeps the file's size, and refuses (ValueError) a file not as known, the one it made
among them. The files are made up here, in the shapes OOTRR reads (no game files). The setting's wiring (the options
file, the stamp, the seed's step, the launcher, the game's menu and the Linux lists) is checked by source.

python -I -B tests/test_rando_low_health.py
"""
import os
import re
import struct
import sys
import zlib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as seed  # noqa: E402

failed = False
NAMES = ("low_health_graph", "low_health_hud", "low_health_silence", "low_health_bank", "low_health_pulse")


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def refused(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def u32(b, at):
    return struct.unpack_from("<I", b, at)[0]


# ---- an animation graph: 19 condition names (the 19th IsCautionLife), the six selectors of LOW_HEALTH_SELECTORS ----
SELECTORS = ((907, 908, 1396), (13682, 13683, 13680), (13717, 13718, 13708), (13728, 13729, 13719),
             (13885, 13886, 13891), (13920, 13921, 13922))
NODES = 0x800
NODE_COUNT = 13923


def graph(caution_at=18, kind=21):
    out = bytearray(NODES + NODE_COUNT * 0x24)
    out[0:8] = b"ASB " + struct.pack("<I", 0x41B)
    struct.pack_into("<II", out, 0x14, NODE_COUNT, NODES)
    bb, pool = 0x40, 0x100
    struct.pack_into("<II", out, 0x38, bb, pool)
    struct.pack_into("<HH", out, bb + 32, 19, 0)
    names = bytearray()
    for i in range(19):
        struct.pack_into("<I", out, bb + 0x38 + 4 * i, 0x5000000 | len(names))
        names += (b"IsCautionLife" if i == caution_at else b"Condition%d" % i) + b"\0"
    out[pool:pool + len(names)] = names
    for k, (index, yes, no) in enumerate(SELECTORS):
        param = 0x400 + k * 0x40
        node = NODES + index * 0x24
        struct.pack_into("<HHI", out, node, kind, 0, 0)
        struct.pack_into("<I", out, node + 8, param)
        struct.pack_into("<I", out, param, 0x80000012)
        table = param + 0x14
        out[table + 4:table + 6] = b"\x02\x00"
        struct.pack_into("<II", out, table + 12, param + 0x30, param + 0x34)
        struct.pack_into("<II", out, param + 0x30, yes, no)
    return bytes(out)


def check_graph():
    raw = graph()
    new = seed.low_health_graph(raw)
    check(len(new) == len(raw), "the graph's size changed")
    differ = [i for i in range(len(raw)) if raw[i] != new[i]]
    want = set()
    for k, (index, yes, no) in enumerate(SELECTORS):
        param = 0x400 + k * 0x40
        check(u32(new, param + 0x30) == no and u32(new, param + 0x34) == no, "selector %d does not take its no branch for yes" % index)
        want |= {b for b in range(param + 0x30, param + 0x34) if raw[b] != new[b]}
    check(set(differ) == want, "the graph changed past the selectors' yes branches")
    check(refused(seed.low_health_graph, new), "a graph already changed is taken again")
    check(refused(seed.low_health_graph, graph(caution_at=17)), "a graph whose IsCautionLife is another condition is taken")
    check(refused(seed.low_health_graph, graph(kind=20)), "a selector of another node type is taken")
    check(refused(seed.low_health_graph, b"ASB " + raw[4:0x40]), "a cut graph is taken")
    check(refused(seed.low_health_graph, b"BSA " + raw[4:]), "a file that is no graph is taken")


# ---- the HUD's layout archive: four copies of each heart gauge, their Pinch and HeartNoticeLoop animations ----
def curve_record(b, record, name, curves, middle, value, at):
    """an animation record at `record` of `curves` curves of three keys [value, middle, value], its parts from `at`"""
    name_at = at
    b[name_at:name_at + len(name) + 1] = name.encode() + b"\0"
    table = name_at + 0x20
    struct.pack_into("<QQQ", b, record, name_at, 0, 0)
    struct.pack_into("<QII", b, record + 0x18, table, curves, 8)
    for i in range(curves):
        curve = table + 0x20 + i * 0x80
        values, data = curve + 0x20, curve + 0x40
        struct.pack_into("<Q", b, table + 8 * i, curve)
        struct.pack_into("<Q", b, curve + 8, values)
        struct.pack_into("<QII", b, values + 8, data, 6, 4)
        struct.pack_into("<6f", b, data, value, 0.0, middle, 0.0, value, 0.0)


def layout(gauge, pinch_middle=0.85):
    b = bytearray(0x4400)
    b[0:4] = b"BFFH"
    struct.pack_into("<I", b, 8, len(b))
    pinch, count, notice = (0x2E48, 1, 0x34E8) if gauge else (0x2CE0, 4, 0x32D0)
    curve_record(b, pinch, "Pinch", count, pinch_middle, 0.0, 0x3600)
    curve_record(b, notice, "HeartNoticeLoop", 1, 0.2, 1.0, 0x3A00)
    return bytes(b)


def sarc(files):
    """a SARC archive of [(name, bytes)] in this order, names that may repeat (the HUD's do)"""
    names, nodes, blob = bytearray(), [], bytearray()
    for k, (name, data) in enumerate(files):
        blob += b"\0" * (-len(blob) % 0x80)
        nodes.append((k, 0x01000000 | len(names) // 4, len(blob), len(blob) + len(data)))
        blob += data
        names += name.encode() + b"\0"
        names += b"\0" * (-len(names) % 4)
    head = 0x14 + 12 + 16 * len(nodes) + 8 + len(names)
    data_at = head + (-head % 0x80)
    out = bytearray(b"SARC" + struct.pack("<HHIIHH", 0x14, 0xFEFF, data_at + len(blob), data_at, 0x0100, 0))
    out += b"SFAT" + struct.pack("<HHI", 12, len(nodes), 0x65)
    for node in nodes:
        out += struct.pack("<IIII", *node)
    out += b"SFNT" + struct.pack("<HH", 8, 0) + names
    out += b"\0" * (data_at - len(out)) + blob
    return bytes(out)


NO_GAUGE, GAUGE = "PaHeartGaugeChildNoGauge_00.buil", "PaHeartGaugeChildGauge_00.buil"


def hud(copies=4, middle=0.85):
    other = layout(False)   # (another file of the archive, alike but not a heart gauge's: left as it is)
    return sarc([("PaHeartGauge_00.buil", other)] + [(NO_GAUGE, layout(False, middle))] * copies + [(GAUGE, layout(True))] * 4)


def floats(b, at, n=6):
    return list(struct.unpack_from("<%df" % n, b, at))


def check_hud():
    raw = hud()
    new = seed.low_health_hud(raw)
    check(len(new) == len(raw), "the HUD's archive changed size")
    got = seed.sarc_read(new)   # (the names repeat: read each file by its place instead)
    data_at = u32(new, 12)
    n = struct.unpack_from("<H", new, 0x14 + 6)[0]
    for i in range(n):
        start, end = struct.unpack_from("<II", new, 0x14 + 12 + 16 * i + 8)
        was, now = raw[data_at + start:data_at + end], new[data_at + start:data_at + end]
        if i == 0:
            check(was == now, "a file that is not a heart gauge changed")
            continue
        gauge = i > 4
        pinch, count, notice = (0x2E48, 1, 0x34E8) if gauge else (0x2CE0, 4, 0x32D0)
        for c in range(count):
            data = 0x3600 + 0x20 + 0x20 + c * 0x80 + 0x40
            check(floats(now, data) == [0.0] * 6, "a Pinch curve is not held at 0 (%s)" % floats(now, data))
        check(floats(now, 0x3A00 + 0x80) == [1.0, 0.0, 1.0, 0.0, 1.0, 0.0], "HeartNoticeLoop is not held at 1")
        check(sum(x != y for x, y in zip(was, now)) <= 4 * (count + 1), "a heart gauge changed past its curves' middle keys")
    check(len(got) == 3, "the archive's names are not as they were")
    check(refused(seed.low_health_hud, new), "an archive already changed is taken again")
    check(refused(seed.low_health_hud, hud(copies=3)), "an archive with three copies of a gauge is taken")
    check(refused(seed.low_health_hud, hud(middle=0.5)), "a Pinch curve of another middle key is taken")


# ---- the beep: its stream and the start of it the player's sound bank holds ----
def bwav(samples, prefetch=False, count=None):
    """a one-channel 48 kHz ADPCM BWAV of `samples` (bytes, 8 to 14 samples), its CRC32 its samples'"""
    count = count if count is not None else len(samples) // 8 * 14
    b = bytearray(0x60)
    b[0:8] = b"BWAV\xff\xfe\x01\x00"
    struct.pack_into("<I", b, 8, zlib.crc32(samples) & 0xFFFFFFFF)
    struct.pack_into("<HH", b, 12, int(prefetch), 1)
    struct.pack_into("<HH", b, 16, 1, 0)
    struct.pack_into("<I", b, 20, 48000)
    struct.pack_into("<I", b, 0x1C, count)
    struct.pack_into("<I", b, 0x44, 0x60)
    struct.pack_into("<I", b, 0x4C, 0xFFFFFFFF)
    b[0x54:0x5A] = b"\x11\x22\x33\x44\x55\x66"   # (the decoder's start: predictor and scale, history)
    return bytes(b) + samples


BEEP = bytes(range(1, 33))   # (32 bytes: 56 samples)
OTHER = bytes(range(100, 116))


def bank(beep_twice=False, two_beeps=False):
    """a BARS of two sounds: another and SE_Sys_HeartAlert, the beep's first 16 bytes its prefetch copy (beep_twice: the
    other's row points at the beep's place; two_beeps: both rows are SE_Sys_HeartAlert's, at its place)"""
    n = 2
    hashes = [zlib.crc32(b"SE_Sys_HeartAlert" if two_beeps else b"SE_Player_Other") & 0xFFFFFFFF, zlib.crc32(b"SE_Sys_HeartAlert") & 0xFFFFFFFF]
    other, beep = bwav(OTHER, True), bytearray(bwav(BEEP[:16], True))
    struct.pack_into("<I", beep, 8, zlib.crc32(BEEP) & 0xFFFFFFFF)   # (the prefetch copy names the whole stream's CRC32)
    pairs = 0x10 + 4 * n
    at_other = pairs + 8 * n + 0x20
    at_beep = at_other + len(other) + 0x20
    out = bytearray(b"BARS" + bytes(at_beep + len(beep) - 4))
    struct.pack_into("<I", out, 12, n)
    struct.pack_into("<2I", out, 0x10, *hashes)
    struct.pack_into("<II", out, pairs, 0, at_beep if beep_twice or two_beeps else at_other)
    struct.pack_into("<II", out, pairs + 8, 0, at_beep)
    out[at_other:at_other + len(other)] = other
    out[at_beep:at_beep + len(beep)] = beep
    return bytes(out), at_other, at_beep


def check_sound():
    stream = bwav(BEEP)
    silent, crc = seed.low_health_silence(stream)
    check(len(silent) == len(stream) and silent[0x60:] == bytes(len(BEEP)), "the stream is not silent, or changed size")
    check(crc == zlib.crc32(bytes(len(BEEP))) & 0xFFFFFFFF and u32(silent, 8) == crc, "the stream's CRC32 is not the silence's")
    check(silent[0x54:0x5A] == bytes(6) and silent[:0x54] == stream[:8] + silent[8:12] + stream[12:0x54], "the stream's header changed past its CRC32 and start")
    bad = bytearray(stream)
    bad[0x70] ^= 1
    check(refused(seed.low_health_silence, bytes(bad)), "a stream whose CRC32 is not its samples' is taken")
    check(refused(seed.low_health_silence, bwav(BEEP, prefetch=True)), "a prefetch copy is taken as the stream")
    raw, at_other, at_beep = bank()
    new = seed.low_health_bank(raw, stream, crc)
    check(len(new) == len(raw), "the bank changed size")
    check(new[at_beep + 0x60:at_beep + 0x70] == bytes(16) and u32(new, at_beep + 8) == crc and new[at_beep + 0x54:at_beep + 0x5A] == bytes(6),
          "the bank's beep is not silent, with the silence's CRC32")
    check(new[:at_beep] == raw[:at_beep], "the bank changed before the beep (the other sound, the tables)")
    check(refused(seed.low_health_bank, new, stream, crc), "a bank already changed is taken again")
    check(refused(seed.low_health_bank, bank(beep_twice=True)[0], stream, crc), "a bank whose beep's place another sound shares is taken")
    check(refused(seed.low_health_bank, bank(two_beeps=True)[0], stream, crc), "a bank with two SE_Sys_HeartAlert rows is taken")
    check(refused(seed.low_health_bank, raw, bwav(BEEP[::-1]), crc), "a bank whose beep is not the stream's start is taken")


# ---- the red pulse: PlayerGameParam's DamageColorCurve in a player's pack ----
PARAM = "Player/PlayerGameParam/Player.game__player__PlayerGameParam.bgyml"
F = lambda v: (0xD2, struct.pack("<f", v))   # noqa: E731
CURVE = [0.0, 0.0, 0.6, 0.0, 1.0, 0.0, 0.6, 0.0, 0.2, 0.0, 0.1, 0.0, 0.05, -0.5]


def pack(data=CURVE, kind="Hermit", max_x=1.0):
    param = seed.byml_build(("dict", {"DamageColorCurve": ("dict", {"Data": ("array", [F(v) for v in data]), "MaxX": F(max_x),
                                                                      "Type": ("string", kind)}),
                                      "DamageSpeed": F(2.5), "Name": ("string", "Player")}), 7)
    return seed.sarc_write({PARAM: param, "Component/Other.bgyml": b"other file"})


def check_pulse():
    raw = pack()
    new = seed.low_health_pulse(raw)
    was, now = seed.sarc_read(raw), seed.sarc_read(new)
    check(len(new) == len(raw) and len(now[PARAM]) == len(was[PARAM]), "the pack or its PlayerGameParam changed size")
    tree, _ = seed.byml_parse(now[PARAM])
    curve = tree[1]["DamageColorCurve"][1]
    check([struct.unpack("<f", n[1])[0] for n in curve["Data"][1]] == [0.0] * 14, "the red pulse's curve is not all 0")
    check(curve["Type"] == ("string", "Hermit") and curve["MaxX"] == F(1.0) and tree[1]["DamageSpeed"] == F(2.5),
          "the rest of PlayerGameParam changed")
    check(now["Component/Other.bgyml"] == b"other file", "another file of the pack changed")
    check(refused(seed.low_health_pulse, new), "a curve already all 0 is taken again")
    check(refused(seed.low_health_pulse, pack(data=CURVE[:13])), "a curve of 13 floats is taken")
    check(refused(seed.low_health_pulse, pack(kind="Linear")), "a curve that is not Hermit is taken")
    check(refused(seed.low_health_pulse, pack(max_x=2.0)), "a curve whose MaxX is not 1 is taken")
    check(refused(seed.low_health_pulse, seed.sarc_write({"Component/Other.bgyml": b"x"})), "a pack without PlayerGameParam is taken")


def check_wiring():
    src = open(seed.__file__, encoding="utf-8").read()
    check('"rando_low_health": 0' in src and 'a.low_health = ini["rando_low_health"] != 0' in src, "the setting is not read, off by default")
    check('(a.low_health, " low health quiet")' in src, "it is not on the stamp's second line (moves no item)")
    body = src[src.index("    if a.low_health:"):]
    body = body[:body.index("\n    # ----")]
    for fn in NAMES + ("pack_sizes[rel[:-3]]", "Nothing written"):
        check(fn in body, "the seed's step does not use %s" % fn)
    header = open(os.path.join(ROOT, "gpu", "vk", "oot_rando.h"), encoding="utf-8").read()
    order = re.findall(r"^    X\(([A-Z_]+),", header, re.M)
    # (the last when it was made; Triforce Hunt's two rows came after it, 2026-12-03: a row's place never changes)
    check("LOW_HEALTH" in order and order[order.index("LOW_HEALTH") - 1:][:4] == ["GERUDO_CARD", "LOW_HEALTH", "TRIFORCE_HUNT", "TRIFORCE_NEED"]
          and 'X(LOW_HEALTH, "No low-health warning", "rando_low_health",' in header,
          "the game's menu has no row for it after the Gerudo's Card's (a seed ID's settings keep their places)")
    launcher = open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8-sig").read()
    check('new object[] { "rando_low_health", "No low-health warning", new[] { "Off", "On" }, new[] { 0, 1 },' in launcher,
          "the launcher has no Off / On row for it")
    rows = launcher[launcher.index("RandoRows = {"):]
    rows = re.findall(r'new object\[\] \{ "(rando_[a-z_]+)"', rows[:rows.index("\n    };")])
    check("rando_low_health" in rows and rows[rows.index("rando_low_health") - 1:][:4] ==
          ["rando_gerudo_card", "rando_low_health", "rando_triforce_hunt", "rando_triforce_need"],
          "the launcher's row is not where the game's menu has it")
    no_item = launcher[launcher.index("NoItemKeys = new HashSet<string>"):launcher.index("static bool MovesNoItem")]
    qol = launcher[launcher.index('Title = "QUALITY OF LIFE"'):]
    check('"rando_low_health"' in no_item and '"rando_low_health"' in qol[:qol.index("} },")],
          "the launcher does not count it as moving no item, or it is not in Quality of life")
    linux = open(os.path.join(ROOT, "builder", "linux", "willow_layout.py"), encoding="utf-8").read()
    life = linux[linux.index('("Quality of life"'):]
    check('"rando_low_health"' in life[:life.index("))")], "the Linux menu has it out of Quality of life")
    play = open(os.path.join(ROOT, "builder", "linux", "willow_play.py"), encoding="utf-8").read()
    keys = play[play.index("NO_ITEM_KEYS = frozenset(("):]
    check('"rando_low_health"' in keys[:keys.index("))")], "the Linux launcher counts it as moving items")


def main():
    missing = [n for n in NAMES if not hasattr(seed, n)]
    if missing:
        print("FAIL: no %s in rando_seed.py" % ", ".join(missing))
        return 1
    check_graph()
    check_hud()
    check_sound()
    check_pulse()
    check_wiring()
    print("FAIL" if failed else "PASS: Low-health warning")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
