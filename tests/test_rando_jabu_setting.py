"""Jabu-Jabu as an adult (rando_jabu_adult, the owner's ask 2026-12-03 in play; bug 200): a setting of its own. On: the
adult's door on the fountain's ice, and inside the belly the Bow and the Hookshot do what the Boomerang does. Off:
Jabu-Jabu is the game's own. The owner's rule: the Bow and the Hookshot change NOWHERE ELSE, so only the actors Jabu-Jabu's
map alone places are changed by data: the three tentacles. Stage 1a: the rules are not changed (the checks still ask for
a child's way and the Boomerang).

Game-free: the seed's function on a made-up pack, and the seed tool's, the game's side's and the launcher's text read.
- the tentacle's file: the plain damage calculator for its own (which goes by no rates: the owner's test, 2026-12-03, with
  the rates alone changed and the packs loaded), the Boomerang's, the Bow's and the Hookshot's rates 1.0 and every other
  0.0, changed where they are, the file and the pack the same size, every other file of the pack as it was; done twice,
  nothing more;
- a pack without the rates' file, with the rates in two maps or none, with the Boomerang's not 1, or with the calculator
  not named twice stops the seed;
- only the three tentacles' packs and the Tailpasaran's are changed (not Barinade's, the jellyfish's or a switch's: other maps
  place those; the Tailpasaran is the belly's and its rematch rooms' in DreamWorld);
- the setting: read from the options file, an argument, on the stamp's second line; the door and the packs only with it;
  a file beside the seed tells the game's side, which sends an adult in only with it; seeds made before written again;
- the launcher's row, in its Experimental section and among the settings not tried yet.

    python -I -B tests/test_rando_jabu_setting.py
"""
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


def rates(pairs, calcs=(S.JABU_ADULT_OWN_CALC, S.JABU_ADULT_OWN_CALC)):
    """a made-up file with one map keyed by hashes (node 0x20): [(type's name, its rate)], and the calculators' kinds as a
    dictionary's entries (key, type 0xD3, value)"""
    body = b"".join(struct.pack("<If", S.murmur3(n.encode()), v) for n, v in pairs)
    types = bytes([0xD2] * len(pairs))
    node = bytes([0x20]) + len(pairs).to_bytes(3, "little") + body + types + b"\0" * (-len(types) % 4)
    calc = b"".join(b"\x01\x00\x00\xd3" + struct.pack("<I", kind) for kind in calcs)
    return b"YB\x07\x00" + b"\x11" * 12 + calc + node + b"\x22" * 8


def pack(files):
    return S.sarc_write(dict(files))


def rate(data, name):
    raw = S.sarc_read(data)[S.JABU_ADULT_RATES]
    at = raw.index(struct.pack("<I", S.murmur3(name.encode())))
    return struct.unpack_from("<f", raw, at + 4)[0]


def main():
    for name in ("jabu_adult_rates", "JABU_ADULT_PACKS", "JABU_ADULT_RATES", "JABU_ADULT_FLAG", "JABU_ADULT_TYPES"):
        if not hasattr(S, name):
            print("FAIL: the seed tool has no %s" % name)
            return 1
    game = [("Body", 1.0), ("Boomerang", 1.0), ("Arrow", 0.0), ("Hammer", 0.0), ("Hookshot", 0.0), ("Bomb", 1.0)]
    other = ("AI/Enemy_Tentacle.action.BasicAttack.module.ainb", b"AIB " + b"\x33" * 60)
    was = pack([(S.JABU_ADULT_RATES, rates(game)), other])
    now = S.jabu_adult_rates(was)
    check(len(now) == len(was), "the pack's size changed")
    check(rate(now, "Arrow") == 1.0 and rate(now, "Hookshot") == 1.0, "the Bow's or the Hookshot's rate is not the Boomerang's")
    check([rate(now, n) for n in ("Body", "Boomerang", "Hammer", "Bomb")] == [0.0, 1.0, 0.0, 0.0],
          "a rate other than the Boomerang's, the Bow's and the Hookshot's is not 0 (their own calculator let a sword's 1.0 do nothing)")
    plain = bytes((0xD3,)) + struct.pack("<I", S.murmur3(S.JABU_ADULT_PLAIN_CALC.encode()))
    own = bytes((0xD3,)) + struct.pack("<I", S.JABU_ADULT_OWN_CALC)
    made = S.sarc_read(now)[S.JABU_ADULT_RATES]
    check(made.count(plain) == 2 and made.count(own) == 0, "the tentacle keeps a damage calculator of its own (it goes by no rates: the owner's test)")
    a, b = S.sarc_read(was), S.sarc_read(now)
    check(a[other[0]] == b[other[0]] and set(a) == set(b), "another file of the pack was changed")
    changed = [i for i in range(len(a[S.JABU_ADULT_RATES])) if a[S.JABU_ADULT_RATES][i] != b[S.JABU_ADULT_RATES][i]]
    check(0 < len(changed) <= 6 * 4, "more than the rates and the two calculators changed (%d bytes)" % len(changed))
    check(S.jabu_adult_rates(now) == now, "done twice, it changes the pack again")
    for bad, what in ((pack([other]), "a pack without the rates' file"),
                      (pack([(S.JABU_ADULT_RATES, rates(game) + rates(game)[16:])]), "the rates in two maps"),
                      (pack([(S.JABU_ADULT_RATES, rates([("Body", 1.0), ("Bomb", 1.0)]))]), "no map with the three types"),
                      (pack([(S.JABU_ADULT_RATES, rates([("Boomerang", 0.5), ("Arrow", 0.0), ("Hookshot", 0.0)]))]), "the Boomerang's rate not 1"),
                      (pack([(S.JABU_ADULT_RATES, rates(game, calcs=(S.JABU_ADULT_OWN_CALC,)))]), "the calculator's kind named once, not twice")):
        try:
            S.jabu_adult_rates(bad)
            check(False, "%s: the seed went on" % what)
        except ValueError:
            pass
    check(tuple(S.JABU_ADULT_PACKS) == tuple("Pack/Actor/Enemy_Tentacle_%s.pack.zs" % c for c in ("Red", "Blue", "Green")) + ("Pack/Actor/Enemy_Tailpasaran.pack.zs",) and
          tuple(S.JABU_ADULT_TYPES) == ("Arrow", "Hookshot"),
          "more than the three tentacles and the Tailpasaran is changed by data, or other weapons than the Bow and the Hookshot (only Jabu-Jabu's map and its rematch rooms place them)")
    tail = pack([(S.JABU_ADULT_TAIL_RATES, rates([("Body", 1.0), ("Boomerang", 1.0), ("Arrow", 1.0), ("Hookshot", 1.0), ("SmallWeapon", 1.0)],
                                              calcs=(S.JABU_ADULT_TAIL_CALC, S.JABU_ADULT_TAIL_CALC))), other])
    made = S.sarc_read(S.jabu_adult_rates(tail, *S.JABU_ADULT_FILES["Pack/Actor/Enemy_Tailpasaran.pack.zs"]))[S.JABU_ADULT_TAIL_RATES]
    tail_own = bytes((0xD3,)) + struct.pack("<I", S.JABU_ADULT_TAIL_CALC)
    check(made.count(plain) == 2 and made.count(tail_own) == 0, "the Tailpasaran keeps a calculator of its own (the worm that bars the way on 2F: the owner's test)")
    at = made.index(struct.pack("<I", S.murmur3(b"SmallWeapon")))
    check(struct.unpack_from("<f", made, at + 4)[0] == 0.0, "a sword hurts the Tailpasaran with the plain calculator")
    try:
        S.jabu_adult_rates(tail)
        check(False, "the Tailpasaran's pack taken for a tentacle's: the seed went on")
    except ValueError:
        pass
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check('"rando_jabu_adult": 0' in seed and 'a.jabu_adult = a.jabu_adult or ini["rando_jabu_adult"] != 0' in seed and '"--jabu-adult"' in seed,
          "the setting is not read from the options file, or has no argument")
    check('(a.jabu_adult, " jabu adult")' in seed, "the setting is not on the stamp's second line (it moves no item yet)")
    door, packs = seed.find("changed[rel] = jabu_adult_door("), seed.find("pack_files[rel] = jabu_adult_rates(was, *JABU_ADULT_FILES[rel])")
    check(door > 0 and "if a.jabu_adult:" in seed[door - 400:door] and packs > 0 and "if a.jabu_adult:" in seed[packs - 400:packs],
          "the door or the tentacles' rates are made without the setting")
    check("jabu_flag = os.path.join(mod, JABU_ADULT_FLAG)" in seed and "elif os.path.exists(jabu_flag):" in seed,
          "the seed does not tell the game's side (its file written with the setting, removed without)")
    check(S.FIXES_VERSION >= 128, "seeds made before are not written again")
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    fn = host[host.index("static void oot_jabu_adult(Ctx *c, uint64_t actor, const char *map) {"):]
    fn = fn[:fn.index("\n}\n")]
    check('"mods/rando-seed/%s"' % S.JABU_ADULT_FLAG in host and "if (!oot_jabu_setting()) return;" in fn and
          fn.index("if (!oot_jabu_setting()) return;") < fn.index("oot_teleport(c, actor, OOT_OWN_DESTINATION)"),
          "the game's side sends an adult into the belly without the seed's file")
    launcher = open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8-sig").read()
    check('new object[] { "rando_jabu_adult", "Jabu-Jabu as an adult", new[] { "Off", "On" }, new[] { 0, 1 },' in launcher,
          "the launcher has no row for it")
    check('"rando_boss_shuffle", "rando_jabu_adult", "rando_no_logic" } },' in launcher, "the row is not in the Experimental section")
    not_yet = launcher[launcher.index("NotYetKeys = {"):]
    check('"rando_jabu_adult"' in not_yet[:not_yet.index("}")], "the row is not among the settings not tried yet")
    print("FAIL" if failed else "PASS: Jabu-Jabu as an adult, a setting: the door and the tentacles' rates with it, nothing without")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
