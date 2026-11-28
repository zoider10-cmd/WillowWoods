# SPDX-License-Identifier: GPL-3.0-or-later
"""A reused box light starts with the constructor's parameters (host/oot_box_light.c, nx2/oot_patches.py patch_box_light).

Box lights come from a pool; a reused one kept the previous owner's half-extents and dimming when the new owner had no
parameters of its own: dark squares with a sharp edge on Ganon's Tower's floor (the corridor and room of the two Iron
Knuckles). Reborn f0c72c3, Longshot 251b55c4. The patch puts the call after the box manager's acquire callback once, and is
the same when run again; the reset sets the parameters to the constructor's for a box light alone, and HOS_OOT_BOX_LIGHT_RESET=0
leaves it as it was. The reset is cut from its source and run on a fake guest memory.
    python -I -B tests/test_box_light_reuse.py [--cc clang]
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))   # (python -I leaves the check's own folder off the path)
sys.path.insert(0, str(ROOT / "nx2"))
from srccut import block
import oot_patches

RUN_ALL_ARGS = ["--cc", "{cc}"]

LIFTED = ('#include "a64.h"\n'
          "void f_831eaa90(Ctx *c) {\n"
          "    c->x[8]=recomp_load64(c,c->x[8] + 152);\n"
          "{ uint64_t _t = c->x[8]; c->x[30] = 0x831eab10ULL; A64_ICALL(c, _t); }\n"
          "    { uint64_t _a=c->x[20], _b=48ULL; uint64_t _r=_a+_b; c->x[0]=_r; }\n"
          "}\n")

FIXTURE = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { uint64_t x[32]; } Ctx;
static uint8_t mem[4096];
static uint64_t recomp_load64(Ctx *c, uint64_t a) { uint64_t v; (void)c; memcpy(&v, mem + a, 8); return v; }
static uint64_t recomp_load8(Ctx *c, uint64_t a) { (void)c; return mem[a]; }
static void recomp_store32(Ctx *c, uint64_t a, uint64_t v) { uint32_t t = (uint32_t)v; (void)c; memcpy(mem + a, &t, 4); }
static void recomp_store8(Ctx *c, uint64_t a, uint64_t v) { (void)c; mem[a] = (uint8_t)v; }
#define OOT_BOX_LIGHT_VTABLE 0x84baa5f8ULL
@@CODE@@
static uint32_t u32(uint64_t a) { uint32_t v; memcpy(&v, mem + a, 4); return v; }
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)
int main(int argc, char **argv) {
    const uint64_t box = 256, vt = OOT_BOX_LIGHT_VTABLE;
    memcpy(mem + box, &vt, 8);
    memset(mem + box + 580, 0x41, 52);   /* (the last owner's rotation, half-extents, blends and factor) */
    mem[box + 632] = 0x40;
    Ctx c = {{0}};
    c.x[20] = box;
    hos_oot_box_light_acquired(&c);
    if (argc > 1 && !strcmp(argv[1], "off")) {   /* (HOS_OOT_BOX_LIGHT_RESET=0) */
        CHECK(u32(box + 580) == 0x41414141u && mem[box + 632] == 0x40);
        printf("off ok\n");
        return 0;
    }
    for (unsigned off = 580; off < 632; off += 4) {
        const int one = (off >= 592 && off <= 600) || off == 628;
        CHECK(u32(box + off) == (one ? 0x3f800000u : 0u));
    }
    CHECK(mem[box + 632] == 0x41);   /* (the dirty bit set, the other bits kept) */
    const uint64_t other = 1024, vt2 = 0x84000000ULL;   /* (not a box light: untouched) */
    memcpy(mem + other, &vt2, 8);
    memset(mem + other + 580, 0x41, 52);
    c.x[20] = other;
    hos_oot_box_light_acquired(&c);
    CHECK(u32(other + 580) == 0x41414141u);
    c.x[20] = 0;
    hos_oot_box_light_acquired(&c);   /* (no box: nothing read) */
    printf("reset ok\n");
    return 0;
}
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", default=os.environ.get("CC") or "cc")
    a = p.parse_args()
    s, n = oot_patches.patch_box_light(LIFTED)
    if n != 1 or s.count("hos_oot_box_light_acquired(c);") != 1 or s.count(oot_patches.BOX_LIGHT_DECL) != 1:
        raise SystemExit("FAIL: patch_box_light did not put the call after the acquire callback once")
    if s.index("0x831eab10ULL") > s.index("hos_oot_box_light_acquired(c);"):
        raise SystemExit("FAIL: the call comes before the acquire callback")
    if oot_patches.patch_box_light(s) != (s, 1):
        raise SystemExit("FAIL: patch_box_light is not the same when run again")
    if oot_patches.patch_box_light(LIFTED.replace("0x831eab10ULL", "0x831eab14ULL"))[1] != 0:
        raise SystemExit("FAIL: patch_box_light counted a file without the acquire")
    src = (ROOT / "host" / "oot_box_light.c").read_text(encoding="utf-8")
    code = block(src, "void hos_oot_box_light_acquired(Ctx *c) {")
    with tempfile.TemporaryDirectory(prefix="hookshot-box-light-") as tmp:
        c, exe = Path(tmp) / "fixture.c", Path(tmp) / ("fixture.exe" if os.name == "nt" else "fixture")
        c.write_text(FIXTURE.replace("@@CODE@@", code), encoding="utf-8")
        r = subprocess.run([a.cc, "-std=gnu11", "-O1", str(c), "-o", str(exe)], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise SystemExit("the fixture did not build:\n" + r.stdout + r.stderr)
        for arm, val in (("on", None), ("off", "0")):
            env = {k: v for k, v in os.environ.items() if k != "HOS_OOT_BOX_LIGHT_RESET"}
            if val is not None:
                env["HOS_OOT_BOX_LIGHT_RESET"] = val
            r = subprocess.run([str(exe), arm], capture_output=True, text=True, timeout=30, env=env)
            want = "off ok" if arm == "off" else "reset ok"
            if r.returncode or want not in r.stdout:
                raise SystemExit("FAIL (%s):\n%s%s" % (arm, r.stdout, r.stderr))
    print("PASS: a reused box light starts with the constructor's parameters")


if __name__ == "__main__":
    main()
