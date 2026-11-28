# SPDX-License-Identifier: GPL-3.0-or-later
"""A region the game frees with its pages still mapped takes those pages out of the mapped count (host/hos_mem.c).

The game often frees an address region without freeing its pages first. Those pages are gone, but hos_region_free left
them in mapped_bytes, so with the used memory report on (HOS_MEMINFO_NEW=1) the game was told memory it no longer holds
is in use, and the count only grew over a session (HeyListen 5a1889b8, after Longshot da1c3f524).
HOS_REGION_FREE_KEEPS_COUNT=1 keeps them counted, as before.

pages_count_locked, pages_report_locked, region_count_out_locked and hos_used_memory are cut into a fixture.
    python -I -B tests/test_region_free_count.py [--cc clang]
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))   # (python -I leaves the check's own folder off the path)
from srccut import block

RUN_ALL_ARGS = ["--cc", "{cc}"]

FIXTURE = r"""
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define HOS_GUEST_SPACE (1ULL << 39)
#define LOCK()
#define UNLOCK()
static uint64_t hos_heap_size = 6894ULL << 20, hos_total_memory = 9809ULL << 20;
static void hos_log(const char *fmt, ...) { va_list a; va_start(a, fmt); vprintf(fmt, a); printf("\n"); va_end(a); }
static int env_on(const char *name) { const char *e = getenv(name); return e && e[0] && e[0] != '0'; }
static uint64_t mapped_bytes, mapped_peak, mapped_logged;
@@DEFINES@@
@@CODE@@
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)
int main(void) {
    const uint64_t base = 0x1100000000ULL, mb = 1ULL << 20;
    mapped_bytes += (uint64_t)pages_count_locked(base, 64 * mb, 1);
    mapped_bytes += (uint64_t)pages_count_locked(base + 32 * mb, 64 * mb, 1);   /* (an overlap counts once) */
    CHECK(mapped_bytes == 96 * mb);
    mapped_bytes -= (uint64_t)pages_count_locked(base, 16 * mb, 0);   /* (FreeMemoryPages of a part) */
    CHECK(mapped_bytes == 80 * mb);
    CHECK(region_count_out_locked(base, 512 * mb) == 80 * mb);   /* (the region freed with its pages still mapped) */
    CHECK(mapped_bytes == 0 && region_unmapped_bytes == 80 * mb);
    CHECK(region_count_out_locked(base, 512 * mb) == 0);   /* (once) */
    CHECK(hos_used_memory(32 * mb) == 32 * mb);   /* (HOS_MEMINFO_NEW unset: the program alone, as today) */
    printf("count ok\n");
    return 0;
}
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--cc", default=os.environ.get("CC") or "cc")
    a = p.parse_args()
    src = (a.source_root / "host" / "hos_mem.c").read_text(encoding="utf-8")
    free = block(src, "void hos_region_free(uint64_t addr) {")
    if "if (!region_free_keeps_count()) region_count_out_locked(regions[i].addr, regions[i].size);" not in free:
        raise SystemExit("FAIL: hos_region_free does not count a freed region's pages out")
    lines = src.splitlines()
    defines = "\n".join(l for l in lines if l.startswith("#define PAGES_LEAF_"))
    decl = next(l for l in lines if l.startswith("static uint64_t *mapped_bits["))
    code = "\n".join((decl, "static uint64_t region_unmapped_bytes;",
                      block(src, "static int64_t pages_count_locked(uint64_t a, uint64_t n, int map) {"),
                      block(src, "static void pages_report_locked(void) {"),
                      block(src, "static uint64_t region_count_out_locked(uint64_t addr, uint64_t size) {"),
                      block(src, "uint64_t hos_used_memory(uint64_t base) {")))
    with tempfile.TemporaryDirectory(prefix="hookshot-region-free-count-") as tmp:
        c, exe = Path(tmp) / "fixture.c", Path(tmp) / ("fixture.exe" if os.name == "nt" else "fixture")
        c.write_text(FIXTURE.replace("@@DEFINES@@", defines).replace("@@CODE@@", code), encoding="utf-8")
        r = subprocess.run([a.cc, "-std=gnu11", "-O1", str(c), "-o", str(exe)], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise SystemExit("the fixture did not build:\n" + r.stdout + r.stderr)
        env = {k: v for k, v in os.environ.items() if not k.startswith("HOS_MEMINFO") and k != "HOS_REGION_FREE_KEEPS_COUNT"}
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, env=env)
        if r.returncode or "count ok" not in r.stdout:
            raise SystemExit("FAIL:\n" + r.stdout + r.stderr)
    print("PASS: a freed region's pages leave the mapped count")


if __name__ == "__main__":
    main()
