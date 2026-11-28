// SPDX-License-Identifier: GPL-3.0-or-later
// (HeyListen cc778191, 51a2fd34) Where the memory guard (vk_mem_guard.cpp) is on: nothing of Vulkan here
// (tests/test_mem_guard_rule.py).
//
// The guard keeps descriptor pools from being asked of the driver when the heaps the GPU reaches are at their ceiling: AMD's
// Windows driver (amdvlk64.dll 31.0.21925.1001) aborts the process (0xc0000409) inside vkCreateDescriptorPool then. It is a
// Windows driver's bug on a GPU whose memory is the PC's RAM, so by default it is on for an integrated AMD GPU on Windows only.
// "Integrated" is the driver's own word: VkPhysicalDeviceType INTEGRATED_GPU (the Ryzen APUs, the Steam Deck's and the ROG
// Ally's report it). A Radeon card with its own memory reports DISCRETE_GPU and is not matched.
//   RX_VK_MEM_GUARD   1: on, anywhere   0: off, anywhere   unset: the rule above
// (HeyListen's memory-block part, RX_VK_MEM_GUARD_BLOCKS, off by default there too, is not ported.)
#pragma once
#include <cstdint>
#include <cstdlib>

namespace mem_guard {

constexpr uint32_t kVendorAmd = 0x1002;

/// an environment switch: -1 unset (or empty), else 0 or 1
inline int env_switch(const char* v) { return !v || !*v ? -1 : (std::atoi(v) != 0 ? 1 : 0); }

/// the rule's own choice for this GPU, with no switch set
inline bool automatic(uint32_t vendor_id, bool integrated, bool windows) { return windows && integrated && vendor_id == kVendorAmd; }

struct Rule {
    bool pools = false;       // descriptor pools not made at the ceiling
    bool automatic = false;   // the rule turned it on (no switch did)
    bool on() const { return pools; }
};

/// master: env_switch of RX_VK_MEM_GUARD
inline Rule decide(uint32_t vendor_id, bool integrated, bool windows, int master) {
    Rule r;
    const bool rule = automatic(vendor_id, integrated, windows);
    r.pools = master == 1 ? true : master == 0 ? false : rule;
    r.automatic = r.pools && master < 0;
    return r;
}

}  // namespace mem_guard
