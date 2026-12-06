"""Triforce Hunt's win plays when the last piece required is a Gold Skulltula's or a chest's whose check is marked late.

host/hos_main.c oot_triforce_hunt counts the pieces once a second, and asks for the win's event when a give takes the count
from below the number required to it. The count is of the Tracker's checks marked done; a Gold Skulltula's drop and a chest
whose flag isn't set yet are marked up to OOT_SKULL_WAIT_NS (3 s) after the give (oot_wait_settle). Before this fix the count
was taken once, 0.5-1.5 s after the give: a mark later than that went into `seen` on the next second with no give, the
count never crossed again, and the win was never asked for (found reading the v0.1.14 candidate, 2026-12-05).

The function is cut out of the real source and compiled with stand-ins: the count (hos_oot_triforce) is the test's, the
clock is the test's, and oot_event_request records what was asked. Checked: a piece counted at once wins; a piece marked
2.5 s late wins; a save loaded with the count already reached plays nothing; a piece found after the win plays nothing; the
event asked for once when it begins, and again every 4 s while it doesn't.

python -I -B tests/test_rando_triforce_win_late_mark.py [--cc CC]"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from srccut import block  # noqa: E402

PRELUDE = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct Ctx { int unused; } Ctx;
#define OOT_TRIFORCE_EVENT "WillowTriforceWin"
#define OOT_TRIFORCE_FOUND 1
@CONSTS@
static int oot_check_count = 100;
static volatile int64_t oot_triforce_gave;
static int t_have, t_need = 3, t_total = 10, t_event, t_loading, t_asked, t_starts = 1;   /* (t_starts: the event begins when asked) */
static int hos_oot_triforce(int *need, int *total) { *need = t_need; *total = t_total; return t_have; }
static void hos_log(const char *f, ...) { (void)f; }
void rx_option_set(int id, int value) { (void)id; (void)value; }
static int oot_gamedata_bool(Ctx *c, uint32_t hash, int *value) { (void)c; (void)hash; *value = t_loading; return 1; }
static int oot_event_playing(Ctx *c) { (void)c; return t_event; }
static int oot_event_request(Ctx *c, uint64_t actor, const char *event) { (void)c; (void)actor; if (!strcmp(event, OOT_TRIFORCE_EVENT)) t_asked++, t_event = t_starts; return 1; }
'''

MAIN = r'''
#define S 1000000000LL
static int64_t clock_ns;
static Ctx ctx;
/* the game's seconds from `from` to `to`, its function called every 100 ms as the game's loop does */
static void run(double from, double to) {
    for (int64_t t = (int64_t)(from * S); t <= (int64_t)(to * S); t += S / 10) { clock_ns = t; oot_triforce_hunt(&ctx, t, 1); }
}
static int bad;
static void want(const char *what, int got, int wanted) {
    printf("%s %s: asked %d time(s), wanted %d\n", got == wanted ? "RIGHT" : "WRONG", what, got, wanted);
    bad += got != wanted;
}
int main(int argc, char **argv) {
    const int which = argv[1][0] - '0';
    (void)argc;
    t_have = 2;
    run(1, 5);   /* (a save with 2 of the 3) */
    if (which == 0) {   /* the third piece counted at once */
        oot_triforce_gave = (int64_t)(5.2 * S); t_have = 3;
        run(5.2, 15);
        want("a piece counted at once wins", t_asked, 1);
    } else if (which == 1) {   /* a Gold Skulltula's or a chest's piece: its check marked 2.5 s after the give */
        oot_triforce_gave = (int64_t)(5.2 * S);
        run(5.2, 7.7);
        t_have = 3;
        run(7.8, 20);
        want("a piece whose check is marked 2.5 s late wins", t_asked, 1);
    } else if (which == 2) {   /* a save loaded with the count already reached, then a piece more */
        t_have = 3; run(5, 10);
        want("a save loaded with the count reached plays nothing", t_asked, 0);
        oot_triforce_gave = (int64_t)(10.2 * S); t_have = 4;
        run(10.2, 20);
        want("a piece found after the win plays nothing", t_asked, 0);
    } else if (which == 3) {   /* not begun when asked (NOT SENT, or the game said no): asked again, every 4 s */
        t_starts = 0;
        oot_triforce_gave = (int64_t)(5.2 * S); t_have = 3;
        run(5.2, 17);
        want("the win asked again while it hasn't begun (at about 8, 12 and 16 s)", t_asked, 3);
    }
    return bad != 0;
}
'''


def compilers(cc):
    return [cc, "gcc", "clang", str(ROOT / "llvm-mingw" / "bin" / "clang.exe")]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    src = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    fn = block(src, "static void oot_triforce_hunt(Ctx *c, int64_t now, uint64_t actor) {", where="host/hos_main.c")
    consts = "\n".join(l for l in src.splitlines() if l.startswith("#define OOT_SKULL_WAIT_NS"))
    if not consts:
        print("FAIL: OOT_SKULL_WAIT_NS is not defined in host/hos_main.c")
        return 1
    code = PRELUDE.replace("@CONSTS@", consts) + fn + MAIN
    with tempfile.TemporaryDirectory() as tmp:
        c, exe = Path(tmp) / "win.c", Path(tmp) / ("win" + (".exe" if os.name == "nt" else ""))
        c.write_text(code, encoding="utf-8")
        built = None
        for cc in compilers(a.cc):
            try:
                built = subprocess.run([cc, "-std=c11", "-Wall", "-Wno-unused-function", "-Wno-unused-variable", "-o", str(exe), str(c)],
                                       capture_output=True, text=True)
                break
            except OSError:
                continue
        if built is None:
            print("SKIP: no C compiler")
            return 0
        if built.returncode:
            print("FAIL: the cut doesn't compile:\n" + built.stdout + built.stderr)
            return 1
        bad = 0
        for which in "0123":
            r = subprocess.run([str(exe), which], capture_output=True, text=True)
            print(r.stdout.strip())
            bad += r.returncode != 0
    if bad:
        print("FAIL: Triforce Hunt's win is missed (or asked for when it shouldn't be)")
        return 1
    print("PASS: Triforce Hunt's win plays for a piece marked late, once, and never for a save already won")
    return 0


if __name__ == "__main__":
    sys.exit(main())
