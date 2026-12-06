"""A console mod that brings a code module of its own (exefs/subsdk0..9 or sdk beside its .ips for main) has its patches left
out when the game is built, with a line saying why (nx2/exefs_patches.py collect).

Such a mod's main patch branches into its module (kuribox's Super Hero Boost: exefs/subsdk9). Willow Woods' build loads no
module of a mod (Longshot loads it at the console's place since its 72ff28c0, #3300), so applying the patch alone sends the
game into code that isn't there: Longshot 3.1.1 crashed at the start exactly so. A mod with only patch files is applied as
before. Without the game: main is a synthetic image (tests/test_exefs_patches.py's), the mods a scratch folder.

python -I -B tests/test_exefs_own_module.py
"""
import os
import struct
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "nx2"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import exefs_patches as ep  # noqa: E402
from test_exefs_patches import BID, FakeNso  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    # (collect's own imports: the kit's path, DT_RELR and the NSO reader, stood in for by the synthetic main)
    for name in ("kit", "nso2"):
        sys.modules[name] = types.ModuleType(name)
    fake = types.ModuleType("nso")
    fake.Nso = lambda path: FakeNso()
    sys.modules["nso"] = fake
    os.environ.pop("HOS_OPTIONS_FILE", None)
    os.environ.pop("HOS_MODS", None)
    ips = b"PATCH" + bytes([0, 0x02, 0x00, 0, 4]) + b"\x00\x00\x80\xd2" + b"EOF"   # (main+0x100: code)
    with tempfile.TemporaryDirectory() as tmp:
        game = os.path.join(tmp, "game")
        for mod, module in (("01 Plain", None), ("02 Boost", "subsdk9"), ("03 Sdk", "sdk")):
            d = os.path.join(game, "mods", mod, "exefs")
            os.makedirs(d)
            with open(os.path.join(d, BID.upper() + ".ips"), "wb") as f:
                f.write(ips)
            if module:
                with open(os.path.join(d, module), "wb") as f:
                    f.write(b"NSO0" + bytes(60))
        lines = []
        got = {e["mod"]: e for e in ep.collect(os.path.join(tmp, "exefs"), game, log=lines.append)}
    check(got.get("01 Plain", {}).get("kind") == "code", "a mod with only an .ips is not applied: %r" % got.get("01 Plain"))
    for mod, module in (("02 Boost", "subsdk9"), ("03 Sdk", "sdk")):
        e = got.get(mod, {})
        check(e.get("kind") not in ("code", "data") and not e.get("writes"), "%s's patch is applied without its %s: %r" % (mod, module, e))
        check(module in e.get("note", ""), "%s's note doesn't name its module %s: %r" % (mod, module, e.get("note")))
        check(any(mod in line and module in line for line in lines), "no line says why %s was left out: %r" % (mod, lines))
    print("FAIL" if failed else "PASS: a console mod with a code module of its own is left out, saying why; a patch-only mod applies")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
