"""The guest page table's lookup in 32-bit words gives the 64-bit form's answer (Longshot bfa644f7, our two windows).

gpu/vk/eden/shader_recompiler/backend/spirv/guest_page_fast32.h's fast32_lookup is compiled and compared with the 64-bit form
spirv_emit_context.cpp's guest_lookup emits without it (offset from each window's base, compared with its size, the second
window's entries after the first's), at every window's first and last pages, their edges, a step outside each and many
addresses between: whether the address is in a window, its entry and its byte in the page. And the emitter: the header
included, the windows checked equal to its own constants, both forms behind RX_VK_GP_FAST32 (=0 the 64-bit one), and the 32-bit
form made of exactly fast32_lookup's operations. No game or GPU is needed.

    python -I -B tests/test_guest_page_fast32.py [--cxx clang++]
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]
ROOT = Path(__file__).resolve().parents[1]
HEADER = ROOT / "gpu/vk/eden/shader_recompiler/backend/spirv/guest_page_fast32.h"
EMIT = ROOT / "gpu/vk/eden/shader_recompiler/backend/spirv/spirv_emit_context.cpp"

FIXTURE = r'''
#include <cstdint>
#include <cstdio>
#include "guest_page_fast32.h"
using namespace Shader::Backend::SPIRV;
constexpr uint64_t A = 0x1000000000ull, AB = 8ull << 30, B = 0x7f00000000ull, BB = 4ull << 30;
struct Ref { bool in; uint64_t index; uint32_t offset; };
static Ref ref(uint64_t addr) {   // (the 64-bit form)
    const uint64_t oa = addr - A, ob = addr - B;
    const bool in_a = oa < AB, in_b = ob < BB;
    return {in_a || in_b, in_a ? oa >> 12 : (ob >> 12) + (AB >> 12), (uint32_t)(addr & 0xfff)};
}
static int bad;
static void one(uint64_t addr) {
    const Ref r = ref(addr);
    const Fast32Lookup f = fast32_lookup((uint32_t)addr, (uint32_t)(addr >> 32));
    if (f.in_window != r.in || f.offset != r.offset || (r.in && f.index != r.index)) {
        if (bad++ < 8) std::fprintf(stderr, "FAIL %016llx: in %d/%d index %u/%llu offset %u/%u\n", (unsigned long long)addr, f.in_window,
                                    r.in, f.index, (unsigned long long)r.index, f.offset, r.offset);
    }
}
int main() {
    const uint64_t bases[2] = {A, B}, sizes[2] = {AB, BB};
    for (int w = 0; w < 2; w++) {
        const uint64_t lo = bases[w], hi = bases[w] + sizes[w];
        for (uint64_t d = 0; d < 0x3000; d += 0x7f) { one(lo + d); one(hi - 1 - d); one(lo - 1 - d); one(hi + d); }
        for (uint64_t k = 0; k < 4096; k++) one(lo + (sizes[w] / 4096) * k + (k * 2654435761u) % 0x1000);
    }
    for (uint64_t k = 0; k < 4096; k++) one(k * 0x9E3779B97F4A7C15ull);   // (anywhere)
    if (bad) return 1;
    std::puts("PASS: the 32-bit lookup gives the 64-bit form's answer");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="clang++")
    a = p.parse_args()
    fail = []
    emit = EMIT.read_text(encoding="utf-8")
    if '#include "shader_recompiler/backend/spirv/guest_page_fast32.h"' not in emit:
        fail.append("the emitter does not include guest_page_fast32.h")
    if 'static_assert(kGuestPageWindows[0].base == kGuestPagesBase' not in emit:
        fail.append("the emitter does not check the header's windows against its own constants")
    if 'static const bool fast32{!getenv("RX_VK_GP_FAST32") || atoi(getenv("RX_VK_GP_FAST32")) != 0};' not in emit:
        fail.append("RX_VK_GP_FAST32 does not choose the form, on by default")
    lookup = emit[emit.index("    const auto guest_lookup = [&](Id addr, u32 size, auto&& hit) {"):]
    lookup = lookup[:lookup.index("\n    };\n")]
    fast = lookup[lookup.index("        if (fast32) {"):lookup.index("        } else {")]
    for op in ("OpBitcast(U32[2], addr)", "OpBitwiseAnd(U32[1], hi, Const(w[0].mask))", "OpBitwiseAnd(U32[1], hi, Const(w[1].mask))",
               "OpSelect(U32[1], in_a, Const(w[0].delta), Const(w[1].delta))", "OpIAdd(U32[1], hi, delta), Const(20U)",
               "OpShiftRightLogical(U32[1], lo, Const(12U))", "OpBitwiseAnd(U32[1], lo, Const(0xfffU))"):
        if op not in fast:
            fail.append("the 32-bit form is not fast32_lookup's: %s missing" % op)
    for f in fail:
        print("FAIL: " + f)
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp) / "fast32.cpp", Path(tmp) / "fast32.exe"
        cpp.write_text(FIXTURE, encoding="utf-8")
        built = subprocess.run([a.cxx, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(HEADER.parent), str(cpp), "-o", str(exe)],
                               capture_output=True, text=True)
        if built.returncode:
            print(built.stderr[-2000:])
            return 1
        ran = subprocess.run([str(exe)], capture_output=True, text=True)
        sys.stdout.write(ran.stdout)
        sys.stderr.write(ran.stderr)
        if ran.returncode:
            fail.append("the 32-bit lookup differs from the 64-bit form")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
