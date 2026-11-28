# SPDX-License-Identifier: GPL-3.0-or-later
"""The memory guard's rule (gpu/vk/mem_guard_rule.h) and its wiring (vk_mem_guard.cpp, vk_draw.cpp's make_pool).

AMD's Windows driver for an integrated GPU aborts the game inside vkCreateDescriptorPool when the memory the GPU reaches is
full (HeyListen cc778191, 51a2fd34: their laptop crashed in 8 of 10 loads before, 0 of 10 with the guard). The guard is on by
default for an integrated AMD GPU on Windows only: a separate Radeon (this PC's), NVIDIA, Intel and Linux are untouched.
RX_VK_MEM_GUARD=1 / 0 forces it on or off anywhere. A recording's own pool is always made; an extra one may be refused and its
draw left out.
    python -I -B tests/test_mem_guard_rule.py [--cxx clang++]
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))   # (python -I leaves the check's own folder off the path)
from srccut import block

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

CHECKS = r'''
#include "mem_guard_rule.h"
#include <cstdio>
static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); failures++; } } while (0)
int main() {
    using namespace mem_guard;
    const uint32_t amd = 0x1002, nv = 0x10de, intel = 0x8086;
    { const Rule r = decide(amd, true, true, -1); CHECK(r.pools && r.automatic && r.on()); }   // an AMD APU on Windows (laptop, ROG Ally)
    { const Rule r = decide(amd, false, true, -1); CHECK(!r.on()); }   // a separate Radeon (this PC's RX 9070 XT)
    { const Rule r = decide(amd, true, false, -1); CHECK(!r.on()); }   // Linux, the Steam Deck (RADV)
    { const Rule r = decide(nv, true, true, -1); CHECK(!r.on()); }
    { const Rule r = decide(intel, true, true, -1); CHECK(!r.on()); }
    { const Rule r = decide(nv, false, false, 1); CHECK(r.pools && !r.automatic); }   // RX_VK_MEM_GUARD=1 anywhere
    { const Rule r = decide(amd, true, true, 0); CHECK(!r.on() && !r.automatic); }   // RX_VK_MEM_GUARD=0 anywhere
    CHECK(env_switch(nullptr) == -1 && env_switch("") == -1 && env_switch("0") == 0 && env_switch("1") == 1);
    std::printf("mem_guard_rule: %d failures\n", failures);
    return failures ? 1 : 0;
}
'''


def need(what, text, needle):
    if needle not in text:
        raise SystemExit("FAIL: %s no longer has: %s" % (what, needle))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--cxx", default=os.environ.get("CXX") or "c++")
    a = p.parse_args()
    vk = a.source_root / "gpu" / "vk"
    guard = (vk / "vk_mem_guard.cpp").read_text(encoding="utf-8")
    for n in ('#include "mem_guard_rule.h"', "mem_guard::decide(dev.props.vendorID", "VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU",
              'getenv("RX_VK_MEM_GUARD")'):
        need("vk_mem_guard.cpp", guard, n)
    draw = (vk / "vk_draw.cpp").read_text(encoding="utf-8")
    pool = block(draw, "VkDescriptorPool make_pool(bool force = false) {")
    need("make_pool", pool, "if (!force && !mem_guard_pool_ok()) return VK_NULL_HANDLE;")
    need("vk_draw.cpp", draw, "r.pool = make_pool(true);")
    need("vk_draw.cpp", draw, "mem_guard_draw_left_out();")
    if "mem_guard" in (vk / "vk_shader.cpp").read_text(encoding="utf-8"):
        raise SystemExit("FAIL: vk_shader.cpp (in the shader stamp) reads the memory guard: every player's shaders would be prepared again")
    with tempfile.TemporaryDirectory(prefix="hookshot-mem-guard-") as tmp:
        src, exe = Path(tmp) / "rule.cpp", Path(tmp) / ("rule.exe" if os.name == "nt" else "rule")
        src.write_text(CHECKS, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(vk), str(src), "-o", str(exe)],
                       check=True, timeout=180)
        out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
        if out.returncode or " 0 failures" not in out.stdout:
            raise SystemExit("FAIL:\n" + out.stdout + out.stderr)
    print("PASS: the memory guard is on for an integrated AMD GPU on Windows alone, and make_pool asks it")


if __name__ == "__main__":
    main()
