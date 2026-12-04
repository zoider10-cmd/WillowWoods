"""Game-free: the randomizer's own mod folders load after every player's mod, whatever the player's mod is called
(host/mods.c mod_cmp). The seed tool and the cosmetics tool write ordinary mod folders (tools/rando: rando-seed, cosmetics,
zz-cosmetics-models), and when two mods have the same file the one that sorts last wins. Before, a player's mod whose name
sorted after "rando-seed" ("zz-...", "s-...", "Saria") replaced the seed's texts, maps and size table: seen 2026-12-03 on a
test copy, the text file Mals/USen... served from "zz-test". Numbered mods ("01 ...") already lost to it.

mod_cmp (and what it calls) is cut out of host/mods.c and compiled with a stand-in for _stricmp; a list of folder names is
sorted with it as hos_mods_init does (qsort) and the order checked: the player's mods first, by name as before (case
ignored, whole path), then cosmetics, rando-seed, zz-cosmetics-models in that order (their order today).

python -I -B tests/test_mods_own_last.py [--cc clang]
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cc", "{cc}"]
ROOT = Path(__file__).resolve().parents[1]

MODS = ["zz-test", "01 HD textures", "rando-seed", "Saria", "zz-cosmetics-models", "cosmetics", "02-music",
        "contents/0100/zz-deep", "S-mod", "Rando-Seed-extra"]
WANT = ["01 HD textures", "02-music", "contents/0100/zz-deep", "Rando-Seed-extra", "S-mod", "Saria", "zz-test",
        "cosmetics", "rando-seed", "zz-cosmetics-models"]

FIXTURE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#define MAX_PATH 260
static int ci_cmp(const char *a, const char *b) {   /* (_stricmp's stand-in: mingw declares one, Linux has none) */
    for (;; a++, b++) {
        const int x = tolower((unsigned char)*a), y = tolower((unsigned char)*b);
        if (x != y || !x) return x - y;
    }
}
#define _stricmp ci_cmp
typedef struct { char path[MAX_PATH]; char name[MAX_PATH]; } Mod;
%s
int main(int argc, char **argv) {
    Mod m[32];
    int n = argc - 1;
    for (int i = 0; i < n; i++) snprintf(m[i].name, MAX_PATH, "%%s", argv[i + 1]);
    qsort(m, (size_t)n, sizeof *m, mod_cmp);
    for (int i = 0; i < n; i++) puts(m[i].name);
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", default="clang")
    a = p.parse_args()
    src = (ROOT / "host/mods.c").read_text(encoding="utf-8").replace("\r\n", "\n")
    at = src.index("static int mod_cmp(")
    start = src.index("static int own_rank(") if "static int own_rank(" in src else at   # (what mod_cmp calls, before it)
    line = src[at:src.index("\n", at)]
    end = at + len(line) + 1 if line.rstrip().endswith("}") else src.index("\n}\n", at) + 3   # (one line, or a body)
    cut = src[start:end]
    with tempfile.TemporaryDirectory() as tmp:
        c, exe = Path(tmp) / "order.c", Path(tmp) / "order.exe"
        c.write_text(FIXTURE % cut, encoding="utf-8")
        built = subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", str(c), "-o", str(exe)], capture_output=True, text=True)
        if built.returncode:
            print(built.stderr[-2000:])
            print("FAIL: mod_cmp from host/mods.c did not compile")
            return 1
        got = subprocess.run([str(exe)] + MODS, capture_output=True, text=True).stdout.split("\n")[:-1]
    if got != WANT:
        print("FAIL: the mods' order\n  got:  %s\n  want: %s" % (got, WANT))
        return 1
    print("PASS: a player's mods load first, whatever their names; cosmetics, rando-seed, zz-cosmetics-models last")
    return 0


if __name__ == "__main__":
    sys.exit(main())
