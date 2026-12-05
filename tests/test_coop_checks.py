"""Co-op: the checks another player collected that the save cannot show are marked in the Tracker (host/hos_main.c
oot_coop_checks_apply, oot_coop_checks; asked 2026-12-05, "fix pots").

A pot's check is collected only in the game whose Link picked its item up: the others see the pot broken, and their
Tracker left it open. The co-op module (Squadala!'s port, lichii/hook/coop_willow_checks.cpp) writes the other players'
records to rando/coop_checks.txt ("seed <stamp>", "time <seconds>", then a check's number a line), again every 20 s while
connected. oot_coop_checks_apply is cut out of the source and compiled alone: a pot and a check with no mark of its own
are marked; a check the save marks (a key, a shelf) is left to the save; a pot kept already, another seed's file, a file
older than 90 s (an earlier session's) and numbers out of range mark nothing. The text checks: it runs each second before
oot_pot_progress (which then gives the pot the progress of now, so it stays), and a new game reads the file again.

    python -I -B tests/test_coop_checks.py [--cc clang]
"""
import argparse
import os
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cc", "{cc}"]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import srccut  # noqa: E402

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct check { signed char pot, pot_kept; unsigned long long key; unsigned shelf; int done; };
static struct check oot_checks[8];
static int oot_check_count = 8;
static char oot_checks_seed[1024] = "placement 61 seed 1675675971 pots 1";
@TEXT@
static void reset(void) {
    memset(oot_checks, 0, sizeof oot_checks);
    oot_checks[0].pot = 1;                        /* a pot, not collected here */
    oot_checks[1].pot = 1, oot_checks[1].pot_kept = 1, oot_checks[1].done = 1;   /* a pot collected here */
    oot_checks[2].key = 0x1234;                   /* a chest: the save's */
    oot_checks[3].shelf = 0x55;                   /* a shelf: the save's */
    /* 4: a check with no mark of its own */
    oot_checks[5].pot = 1;                        /* a pot nobody collected */
}
#define FAIL(...) do { printf("FAIL: " __VA_ARGS__); printf("\n"); return 1; } while (0)
int main(void) {
    const long long now = 1765000000;
    reset();
    int m = oot_coop_checks_apply("seed placement 61 seed 1675675971 pots 1\ntime 1765000010\n0\n1\n2\n3\n4\n99\n-1\nx\n", now);
    if (m != 2) FAIL("%d marks, not 2 (the pot and the check with no mark)", m);
    if (oot_checks[0].done != 1 || oot_checks[4].done != 1) FAIL("the pot or the unmarked check was not marked");
    if (oot_checks[2].done || oot_checks[3].done) FAIL("a check the save marks was marked from another game");
    if (oot_checks[5].done) FAIL("a pot not in the file was marked");
    reset();
    if (oot_coop_checks_apply("seed another seed\ntime 1765000000\n0\n4\n", now) || oot_checks[0].done)
        FAIL("another seed's file marked checks");
    if (oot_coop_checks_apply("seed placement 61 seed 1675675971 pots 1\ntime 1764999800\n0\n4\n", now) || oot_checks[0].done)
        FAIL("a file 200 s old (an earlier session's) marked checks");
    if (oot_coop_checks_apply("seed placement 61 seed 1675675971 pots 1\n0\n4\n", now) || oot_checks[0].done)
        FAIL("a file with no time marked checks");
    if (oot_coop_checks_apply("seed placement 61 seed 1675675971 pots 1 more\ntime 1765000000\n0\n", now))
        FAIL("a longer stamp was taken as this seed's");
    if (oot_coop_checks_apply("seed placement 61 seed 1675675971 pots 1\r\ntime 1765000000\r\n0\r\n4\r\n", now) != 0)
        FAIL("a stamp with a CR was taken");   /* (the module writes \n only) */
    printf("PASS\n");
    return 0;
}
"""


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="clang")
    a = p.parse_args()
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    text = srccut.block(host, "static int oot_coop_checks_apply(const char *text, long long now) {", "hos_main.c")
    shelf = srccut.block(host, "static int oot_shelf_flags(Ctx *c) {", "hos_main.c")
    need(shelf.count("marks += oot_coop_checks();") == 1 and
         shelf.index("marks += oot_coop_checks();") < shelf.index("marks += oot_pot_progress(c);"),
         "the other players' checks are not read each second before oot_pot_progress (a pot would not take the progress of now)")
    prog = srccut.block(host, "static int oot_pot_progress(Ctx *c) {", "hos_main.c")
    need("oot_coop_checks_sum = 0;" in prog, "a new game does not read the other players' checks again (their pots dropped for good)")
    reader = srccut.block(host, "static int oot_coop_checks(void) {", "hos_main.c")
    need('"rando/coop_checks.txt"' in reader and "time(NULL)" in reader, "the Tracker reads another file than the module writes, or no time")
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = os.path.join(tmp, "t.c"), os.path.join(tmp, "t.exe")
        with open(src, "w", encoding="utf-8") as f:
            f.write(HARNESS.replace("@TEXT@", text))
        made = subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-o", exe, src], capture_output=True, text=True)
        need(made.returncode == 0, "the cut does not compile:\n" + made.stderr[-3000:])
        ran = subprocess.run([exe], capture_output=True, text=True)
        need(ran.returncode == 0 and "PASS" in ran.stdout, (ran.stdout + ran.stderr).strip())
    print("ok: co-op: the checks another player collected that the save cannot show are marked in the Tracker")


if __name__ == "__main__":
    main()
