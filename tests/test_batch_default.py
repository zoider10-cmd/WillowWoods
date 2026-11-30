"""Which graphics cards get batched submits (RX_VK_BATCH unset, or set: gpu/vk/vk_replay.cpp batch_on). With Mesa's RADV they are
held and sent together, except on GCN cards and on a discrete RDNA 4 card: on an RX 9070 XT the gaps between the batches let
the card's clock drop (Market, 2026-11-29: 54-61 fps held, 79 sent at once; Triforce and Longshot found the same). Other
drivers never batch by themselves, and RX_VK_BATCH=0 or 1 decides on any card. The card is known by its PCI ID or by the chip
in RADV's name for it ("RADV GFX1201"), never by a marketing name alone; an integrated GPU of that kind still batches.

The real function is cut out of the source and compiled with stand-ins for Vulkan; each case is a process of its own (the
answer is kept for the run). Not checked: the driver's real answers, and speed.

python -I -B tests/test_batch_default.py --cxx g++
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import block  # noqa: E402

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

HARNESS = r'''
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
enum VkStructureType { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES, VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2 };
enum VkDriverId { VK_DRIVER_ID_AMD_PROPRIETARY = 1, VK_DRIVER_ID_MESA_RADV = 3, VK_DRIVER_ID_NVIDIA_PROPRIETARY = 4 };
enum VkPhysicalDeviceType { VK_PHYSICAL_DEVICE_TYPE_OTHER, VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU, VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU };
struct VkPhysicalDeviceDriverProperties { VkStructureType sType; void* pNext = nullptr; VkDriverId driverID{}; };
struct VkPhysicalDeviceProperties { uint32_t vendorID = 0, deviceID = 0; VkPhysicalDeviceType deviceType{}; char deviceName[256] = ""; };
struct VkPhysicalDeviceProperties2 { VkStructureType sType; void* pNext = nullptr; VkPhysicalDeviceProperties properties{}; };
typedef void* VkSemaphore;
#define VK_NULL_HANDLE nullptr
struct { int* physical; uint32_t sg32_stages, subgroup_size; } dev;
VkSemaphore batch_tl = &dev;
VkDriverId driver;
VkPhysicalDeviceProperties card;
void vkGetPhysicalDeviceProperties2(int*, VkPhysicalDeviceProperties2* p) {
    p->properties = card;
    for (void* n = p->pNext; n; n = nullptr) static_cast<VkPhysicalDeviceDriverProperties*>(n)->driverID = driver;
}
char said[512];
void logf(const char* f, ...) {
    va_list a;
    va_start(a, f);
    vsnprintf(said, sizeof said, f, a);
    va_end(a);
}
@BATCH_ON@
/* driver, vendor, device, type (1 integrated, 2 discrete), GCN, name; "-": no device at all */
int main(int argc, char** argv) {
    static int there;
    if (argc != 7) return 2;
    dev.physical = argv[1][0] == '-' ? nullptr : &there;
    driver = (VkDriverId)atoi(argv[1]);
    card.vendorID = (uint32_t)strtoul(argv[2], nullptr, 16), card.deviceID = (uint32_t)strtoul(argv[3], nullptr, 16);
    card.deviceType = (VkPhysicalDeviceType)atoi(argv[4]);
    const bool gcn = atoi(argv[5]) != 0;
    dev.sg32_stages = gcn ? 0 : 0xf0, dev.subgroup_size = 64;
    snprintf(card.deviceName, sizeof card.deviceName, "%s", argv[6]);
    const bool on = batch_on();
    printf("%d %s\n", on, said);
    return on == batch_on() ? 0 : 3;
}
'''

AMD, NVIDIA = "1002", "10de"
PROPRIETARY, RADV, NV = "1", "3", "4"
WHOLE, PART = "2", "1"   # (discrete, integrated)
# (what, driver, vendor, device, type, GCN, name, RX_VK_BATCH or None, whether it batches)
CASES = (
    ("the RX 9070 XT", RADV, AMD, "7550", WHOLE, "0", "AMD Radeon RX 9070 XT (RADV GFX1201)", None, 0),
    ("the RX 9070 XT by its PCI ID alone", RADV, AMD, "7550", WHOLE, "0", "AMD Radeon Graphics", None, 0),
    ("the Radeon AI PRO R9700", RADV, AMD, "7551", WHOLE, "0", "AMD Radeon AI PRO R9700 (RADV GFX1201)", None, 0),
    ("the Radeon AI PRO R9700 by its PCI ID alone", RADV, AMD, "7551", WHOLE, "0", "AMD Radeon Graphics", None, 0),
    ("the RX 9060 XT by its PCI ID alone", RADV, AMD, "7590", WHOLE, "0", "AMD Radeon Graphics", None, 0),
    ("the RX 9060 XT", RADV, AMD, "7590", WHOLE, "0", "AMD Radeon RX 9060 XT (RADV GFX1200)", None, 0),
    ("an RDNA 4 card not in the list, by its chip", RADV, AMD, "75ff", WHOLE, "0", "AMD Radeon Something (RADV GFX1202)", None, 0),
    ("an integrated GPU with such a chip", RADV, AMD, "75fe", PART, "0", "AMD Radeon Graphics (RADV GFX1203)", None, 1),
    ("an integrated GPU with the card's ID", RADV, AMD, "7550", PART, "0", "AMD Radeon Graphics", None, 1),
    ("another card with a name that only looks like it", RADV, AMD, "1111", WHOLE, "0", "AMD Radeon RX 9999 (RADV NAVI31)", None, 1),
    ("another vendor's device with the same number", RADV, NVIDIA, "7550", WHOLE, "0", "Something", None, 1),
    ("another vendor's device with such a chip name", RADV, NVIDIA, "1234", WHOLE, "0", "Something (RADV GFX1201)", None, 1),
    ("RDNA 3", RADV, AMD, "744c", WHOLE, "0", "AMD Radeon RX 7900 XTX (RADV NAVI31)", None, 1),
    ("a discrete card whose chip RADV names GFX11xx", RADV, AMD, "7499", WHOLE, "0", "AMD Radeon Graphics (RADV GFX1102)", None, 1),
    ("a discrete card whose chip RADV names GFX10xx", RADV, AMD, "7499", WHOLE, "0", "AMD Radeon Graphics (RADV GFX1034)", None, 1),
    ("RDNA 2", RADV, AMD, "73bf", WHOLE, "0", "AMD Radeon RX 6800 (RADV NAVI21)", None, 1),
    ("the Steam Deck", RADV, AMD, "163f", PART, "0", "AMD Custom GPU 0405 (RADV VANGOGH)", None, 1),
    ("Strix Halo, where batching helped most", RADV, AMD, "1586", PART, "0", "AMD Radeon 8060S (RADV GFX1151)", None, 1),
    ("a GCN card", RADV, AMD, "67df", WHOLE, "1", "AMD Radeon RX 580 (RADV POLARIS10)", None, 0),
    ("the RX 9070 XT with AMD's own driver", PROPRIETARY, AMD, "7550", WHOLE, "0", "AMD Radeon RX 9070 XT", None, 0),
    ("an NVIDIA card", NV, NVIDIA, "2684", WHOLE, "0", "NVIDIA GeForce RTX 4090", None, 0),
    ("no device yet", "-", AMD, "7550", WHOLE, "0", "", None, 0),
    ("the RX 9070 XT, asked to batch", RADV, AMD, "7550", WHOLE, "0", "AMD Radeon RX 9070 XT (RADV GFX1201)", "1", 1),
    ("the RX 9070 XT, asked not to", RADV, AMD, "7550", WHOLE, "0", "AMD Radeon RX 9070 XT (RADV GFX1201)", "0", 0),
    ("RDNA 3, asked not to", RADV, AMD, "744c", WHOLE, "0", "AMD Radeon RX 7900 XTX (RADV NAVI31)", "0", 0),
    ("an NVIDIA card, asked to", NV, NVIDIA, "2684", WHOLE, "0", "NVIDIA GeForce RTX 4090", "1", 1),
    ("a GCN card, asked to", RADV, AMD, "67df", WHOLE, "1", "AMD Radeon RX 580 (RADV POLARIS10)", "1", 1),
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    src = (ROOT / "gpu/vk/vk_replay.cpp").read_text(encoding="utf-8")
    code = HARNESS.replace("@BATCH_ON@", block(src, "bool batch_on() {"))
    failed = []
    with tempfile.TemporaryDirectory() as d:
        cpp, exe = Path(d) / "batch.cpp", Path(d) / ("batch.exe" if os.name == "nt" else "batch")
        cpp.write_text(code, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", str(cpp), "-o", str(exe)], check=True)
        for what, driver, vendor, device, kind, gcn, name, switch, want in CASES:
            env = {k: v for k, v in os.environ.items() if k != "RX_VK_BATCH"}
            if switch is not None:
                env["RX_VK_BATCH"] = switch
            r = subprocess.run([str(exe), driver, vendor, device, kind, gcn, name], env=env, capture_output=True, text=True, timeout=30)
            got, _, log = r.stdout.strip().partition(" ")
            if r.returncode or got != str(want):
                failed.append("%s (RX_VK_BATCH %s): %s, not %d (exit %d)" % (what, switch or "unset", got or "nothing", want, r.returncode))
            elif "batched submits %s" % ("on" if want else "off") not in log:
                failed.append("%s: the log says %r" % (what, log))
            elif what == "the RX 9070 XT" and "RDNA 4" not in log:
                failed.append("%s: the log doesn't say why: %r" % (what, log))
            elif switch is not None and ("RDNA 4" in log or "GCN" in log):
                failed.append("%s: the log gives the card as the reason, not the switch: %r" % (what, log))
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("batch default: %d of %d cases failed" % (len(failed), len(CASES)))
    print("PASS: which cards get batched submits (%d cases)" % len(CASES))


if __name__ == "__main__":
    main()
