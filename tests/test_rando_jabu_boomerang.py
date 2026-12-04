"""Jabu-Jabu as an adult, stage 2 (bug 200; the owner, 2026-12-03, in play: Big Octo needs the Boomerang to be made
vulnerable, Barinade's first form takes only the Boomerang): in Jabu-Jabu's belly, with the seed's setting, a hit of the
Bow (damage type 6) or of the Hookshot (16) also counts as the Boomerang's (15) where the game asks whether a hit was the
Boomerang's. The owner's rule: NOWHERE ELSE (nx2/oot_patches.py patch_jabu_boomerang, host/hos_main.c
hos_oot_jabu_boomerang; share/research-jabu-stage2.md). No game data. NOT SEEN IN PLAY: this checks what the code was
read to need, not that the game's fights then go as with the Boomerang.

- the patch on a copy of the three functions' text: the host asked first in each, declared once, a second run changes
  nothing, a file with none left alone; applied by patch_file, counted, a build with one missing warns;
- the host's function, compiled alone against a made-up memory, in the belly with the setting:
  - the query of the last damage's type (which 2), asked with the Boomerang's type: the Boomerang's bit is set in the
    mask when the Bow's or the Hookshot's is; not for another type asked, not with neither there;
  - the interrupt's decider (which 0), for an actor with IsInterruptBoomerang: the Boomerang's condition is set as on and
    as begun when this frame's damage types have the Bow's or the Hookshot's; not without IsInterruptBoomerang;
  - the hit reaction's step aside (which 1), for such an actor: this frame's hit type of the Bow or the Hookshot is made
    the Boomerang's and its bit set; a sword's hit is left; not without IsInterruptBoomerang;
- nothing is changed in another map, without the seed's setting, or with HOS_OOT_JABU_BOOMERANG=0 (the game's own).

    python -I -B tests/test_rando_jabu_boomerang.py [--cc gcc]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # (tests/srccut.py: python -I leaves this folder off the path)
from srccut import block   # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = ["--cc", "{cc}"]


def check(ok, why):
    if not ok:
        print("FAIL: %s" % why)
        sys.exit(1)


BODY = "    c->x[8]=recomp_load64(c,c->x[0] + 8);\n}\n"
SOURCE = ('#include "a64.h"\n' +
          "void f_80415360(Ctx *__restrict A64_NOESC c) {\n" + BODY +
          "void f_80415370(Ctx *__restrict A64_NOESC c) {\n" + BODY +
          "void f_82d002a0(Ctx *__restrict A64_NOESC c) {\n" + BODY +
          "void f_82a35d40(Ctx *__restrict A64_NOESC c) {\n" + BODY +
          "void f_82e05290(Ctx *__restrict A64_NOESC c) {\n" + BODY)

FIXTURE = r'''#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
typedef struct { uint64_t x[32]; } Ctx;
#define BASE 0x1000000000ULL
static uint8_t mem[0x8000];
static uint8_t *at(uint64_t a, unsigned n) { CHECK(a >= BASE && a + n <= BASE + sizeof mem); return mem + (a - BASE); }
static uint64_t recomp_load64(Ctx *c, uint64_t a) { uint64_t v; (void)c; memcpy(&v, at(a, 8), 8); return v; }
static uint32_t recomp_load32(Ctx *c, uint64_t a) { uint32_t v; (void)c; memcpy(&v, at(a, 4), 4); return v; }
static uint8_t recomp_load8(Ctx *c, uint64_t a) { (void)c; return *at(a, 1); }
static void recomp_store32(Ctx *c, uint64_t a, uint32_t v) { (void)c; memcpy(at(a, 4), &v, 4); }
static void recomp_store8(Ctx *c, uint64_t a, uint8_t v) { (void)c; *at(a, 1) = v; }
static uint16_t recomp_load16(Ctx *c, uint64_t a) { uint16_t v; (void)c; memcpy(&v, at(a, 2), 2); return v; }
static void recomp_store16(Ctx *c, uint64_t a, uint64_t v) { uint16_t t = (uint16_t)v; (void)c; memcpy(at(a, 2), &t, 2); }
static long long now_ns;
static long long hos_now_ns(void) { return now_ns; }
static int logged;
static void hos_log(const char *fmt, ...) { (void)fmt; logged++; }
static const char *map_now = "InsideJabuJabuBelly";
static int setting = 1;
static int hos_oot_current_map(char *out, size_t cap) { snprintf(out, cap, "%s", map_now); return 1; }
static int oot_banc_in_folder(const char *banc, const char *folder) { return strncmp(banc, folder, strlen(folder)) == 0; }
static int oot_jabu_setting(void) { return setting; }
static int env_on(const char *name) { const char *e = getenv(name); return e && *e == '1'; }
#define OOT_JABU_BELLY "InsideJabuJabuBelly"
@FN@
static void p64(uint64_t a, uint64_t v) { memcpy(at(a, 8), &v, 8); }
static void p32(uint64_t a, uint32_t v) { memcpy(at(a, 4), &v, 4); }
enum { NODE = 0x000, OWNER = 0x100, ACTOR = 0x200, HOLDER = 0x500, PARTS = 0x900, TYPE = 0xd00, DC = 0x1000, CTX = 0x2800, COND = 0x2a00,
       PARAM = 0x2e00 };
#define A(o) (BASE + (o))
static void world(uint32_t asked, int stunned_by_boomerang) {
    memset(mem, 0, sizeof mem);
    now_ns += 1000000000LL;   /* (the map and the setting are asked again) */
    p64(A(NODE) + 8, A(OWNER)), p64(A(OWNER) + 8, A(ACTOR)), p64(A(ACTOR) + 0x1f0, A(HOLDER)), p64(A(HOLDER) + 0x270, A(PARTS));
    p64(A(PARTS) + 0x2b8, A(DC)), p64(A(NODE) + 0x20, A(TYPE) | 1), p32(A(TYPE), asked);
    p64(A(CTX), A(HOLDER)), p64(A(CTX) + 16, A(DC)), p64(A(CTX) + 40, A(COND)), p64(A(CTX) + 96, A(PARAM));
    p64(A(COND) + 24, A(HOLDER)), p64(A(HOLDER) + 624, A(PARTS)), p64(A(PARTS) + 696, A(DC));
    *at(A(PARAM) + 593, 1) = (uint8_t)stunned_by_boomerang;
}
static uint32_t last_after(uint32_t last) {   /* (which 2: the mask of the last damage's types after the query's hook) */
    Ctx c; memset(&c, 0, sizeof c);
    p32(A(DC) + 0x1320, last), c.x[0] = A(NODE);
    hos_oot_jabu_boomerang(&c, 2);
    return recomp_load32(&c, A(DC) + 0x1320);
}
static void decide(uint32_t types, uint32_t *on, uint32_t *began) {   /* (which 0: the conditions after the decider's hook) */
    Ctx c; memset(&c, 0, sizeof c);
    p32(A(DC) + 0x2c0, types), c.x[1] = A(CTX);
    hos_oot_jabu_boomerang(&c, 0);
    *on = recomp_load32(&c, A(COND) + 340), *began = recomp_load32(&c, A(COND) + 356);
}
static uint32_t react(uint8_t type, uint32_t types, uint32_t *mask) {   /* (which 1: this frame's hit type after the hook) */
    Ctx c; memset(&c, 0, sizeof c);
    *at(A(DC) + 0x2d0, 1) = type, p32(A(DC) + 0x2c0, types), c.x[0] = A(CTX);
    hos_oot_jabu_boomerang(&c, 1);
    *mask = recomp_load32(&c, A(DC) + 0x2c0);
    return recomp_load8(&c, A(DC) + 0x2d0);
}
static uint32_t attrs_after(uint16_t attrs, uint32_t types) {   /* (which 3: this frame's hit attributes after the conditions' calc's hook) */
    Ctx c; memset(&c, 0, sizeof c);
    recomp_store16(&c, A(DC) + 700, attrs), p32(A(DC) + 0x2c0, types), c.x[0] = A(COND);
    hos_oot_jabu_boomerang(&c, 3);
    return recomp_load16(&c, A(DC) + 700);
}
static void untouched(const char *why) {   /* (nothing of the four places changes) */
    uint32_t on, began, mask;
    world(15, 1);
    if (last_after(1u << 6) != (1u << 6)) { fprintf(stderr, "FAIL: %s: the query's mask changed\n", why); exit(1); }
    decide(1u << 16, &on, &began);
    if (on || began) { fprintf(stderr, "FAIL: %s: the Boomerang's condition was set\n", why); exit(1); }
    if (react(6, 1u << 6, &mask) != 6 || mask != (1u << 6)) { fprintf(stderr, "FAIL: %s: the hit's type changed\n", why); exit(1); }
    world(15, 1);
    if (attrs_after(1u << 6, 1u << 16) != (1u << 6)) { fprintf(stderr, "FAIL: %s: the hit's attributes changed\n", why); exit(1); }
}
int main(int argc, char **argv) {
    const uint32_t bow = 1u << 6, hook = 1u << 16, boomerang = 1u << 15, sword = 1u << 2;
    uint32_t on, began, mask;
    now_ns = 5000000000LL;
    if (argc > 1 && !strcmp(argv[1], "off")) {   /* (HOS_OOT_JABU_BOOMERANG=0: the game's own) */
        untouched("HOS_OOT_JABU_BOOMERANG=0");
        printf("PASS: with HOS_OOT_JABU_BOOMERANG=0 the three places are left to the game\n");
        return 0;
    }
    world(15, 1);
    CHECK(last_after(bow) == (bow | boomerang) && logged);      /* (Barinade's query, the Bow's hit) */
    CHECK(last_after(hook | sword) == (hook | sword | boomerang));
    CHECK(last_after(sword) == sword);                          /* (a sword's hit is no Boomerang's) */
    CHECK(last_after(boomerang) == boomerang);                  /* (the Boomerang's own: as it was) */
    world(16, 1);
    CHECK(last_after(bow) == bow);                              /* (a query of another type) */
    world(15, 1);
    decide(bow, &on, &began);
    CHECK(on == 0x80 && began == 0x80);                         /* (Big Octo's stun: the Boomerang's condition on and begun) */
    world(15, 1), p32(A(COND) + 340, 0x4), p32(A(COND) + 356, 0x100);
    decide(hook, &on, &began);
    CHECK(on == 0x84 && began == 0x180);                        /* (other conditions kept) */
    world(15, 1);
    decide(sword, &on, &began);
    CHECK(!on && !began);
    world(15, 0);
    decide(bow, &on, &began);
    CHECK(!on && !began);                                       /* (an actor the Boomerang does not stun) */
    world(15, 1);
    CHECK(react(6, bow, &mask) == 15 && mask == (bow | boomerang));
    CHECK(react(16, hook | sword, &mask) == 15 && mask == (hook | sword | boomerang));
    CHECK(react(2, sword, &mask) == 2 && mask == sword);        /* (a sword's hit: its own reaction) */
    CHECK(react(6, sword, &mask) == 6 && mask == sword);        /* (a type the frame's mask does not have) */
    world(15, 0);
    CHECK(react(6, bow, &mask) == 6 && mask == bow);            /* (an actor the Boomerang does not stun) */
    world(15, 1), p64(A(CTX) + 96, 0);
    decide(bow, &on, &began);                                   /* (no InterruptSeqParam: nothing read past it) */
    CHECK(!on && !began);
    world(15, 0);   /* (the conditions' calc: the swaying floors' stun, whatever the actor's interrupts say) */
    CHECK(attrs_after(0, bow) == 0x20);                         /* (an arrow has no attribute: by this frame's damage types) */
    CHECK(attrs_after(0x40, hook) == 0x60);                     /* (the Hookshot's attribute: the Boomerang's with it) */
    CHECK(attrs_after(0x40, 0) == 0x60);
    CHECK(attrs_after(0x80, sword) == 0x80);                    /* (the Hammer's, a sword's: as they were) */
    CHECK(attrs_after(0x20, 0) == 0x20);                        /* (the Boomerang's own) */
    world(15, 1), p64(A(PARTS) + 696, 0);
    { Ctx c; memset(&c, 0, sizeof c); c.x[0] = A(COND); hos_oot_jabu_boomerang(&c, 3); }   /* (no damage calculator: nothing read past it) */
    map_now = "WaterTemple";
    untouched("another map");                                  /* (the owner's rule: only in Jabu-Jabu) */
    map_now = "InsideJabuJabuBelly", setting = 0;
    untouched("without the seed's setting");
    setting = 1;
    world(15, 1);
    CHECK(last_after(bow) == (bow | boomerang));                /* (and back in the belly with it) */
    printf("PASS: in Jabu-Jabu's belly with the setting, the Bow's and the Hookshot's hits answer as the Boomerang's; nowhere else\n");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    sys.path.insert(0, str(ROOT / "nx2"))
    import oot_patches as P   # noqa: E402
    check(hasattr(P, "patch_jabu_boomerang"), "nx2/oot_patches.py has no patch_jabu_boomerang: the three places do not ask the host")
    got = P.patch_jabu_boomerang(SOURCE)
    check(got is not None and got[1] == 4, "the four functions were not all hooked")
    out = got[0]
    parts = {name: out[out.index("void %s(" % name):].split("}\n", 1)[0] for name in ("f_80415360", "f_80415370", "f_82d002a0", "f_82a35d40", "f_82e05290")}
    for name, which in (("f_80415360", 0), ("f_82d002a0", 1), ("f_82a35d40", 2), ("f_82e05290", 3)):
        check(parts[name].index("hos_oot_jabu_boomerang(c, %d);" % which) < parts[name].index("recomp_load64"),
              "%s does not ask the host first, or as another place" % name)
    check("hos_oot_jabu_boomerang" not in parts["f_80415370"], "another function was hooked")
    check(out.count("extern void hos_oot_jabu_boomerang(Ctx *c, int which);\n") == 1, "the host's function is not declared once")
    again = P.patch_jabu_boomerang(out)
    check(again is not None and again[0] == out and again[1] == 4, "a second run changed the file or lost count")
    check(P.patch_jabu_boomerang('#include "a64.h"\nvoid f_80415370(Ctx *__restrict A64_NOESC c) {\n}\n') is None, "a file with none was patched")
    made, counts, _ = P.patch_file(SOURCE, "code_003.c")
    check("hos_oot_jabu_boomerang(c, 0);" in made and counts["jabu boomerang places"] == 4, "patch_file does not apply or count it")
    src = (ROOT / "nx2" / "oot_patches.py").read_text(encoding="utf-8")
    check('total["jabu boomerang places"] < len(JABU_BOOMERANG_HEADS)' in src, "a build with a place missing does not warn")
    host = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    fn = (host[host.index("#define OOT_JABU_HITS"):host.index("static int oot_jabu_boomerang_on(void) {")] +
          block(host, "static int oot_jabu_boomerang_on(void) {") + "\n" + block(host, "void hos_oot_jabu_boomerang(Ctx *c, int which) {"))
    with tempfile.TemporaryDirectory(prefix="jabu-boomerang-") as tmp:
        c = Path(tmp) / "fixture.c"
        exe = Path(tmp) / "fixture.exe"
        c.write_text(FIXTURE.replace("@FN@", fn), encoding="utf-8")
        subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", str(c), "-o", str(exe)], check=True)
        env = {k: v for k, v in os.environ.items() if k != "HOS_OOT_JABU_BOOMERANG"}
        subprocess.run([str(exe)], check=True, env=env)
        subprocess.run([str(exe), "off"], check=True, env=dict(env, HOS_OOT_JABU_BOOMERANG="0"))


if __name__ == "__main__":
    main()
