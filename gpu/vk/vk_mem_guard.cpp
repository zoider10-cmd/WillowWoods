// SPDX-License-Identifier: GPL-3.0-or-later
// (HeyListen cc778191, 51a2fd34: its vk_ram_guard.cpp, the descriptor pools' part) RX_VK_MEM_GUARD, on by default for an
// integrated AMD GPU on Windows (mem_guard_rule.h). On an integrated GPU the memory is the PC's, and AMD's Windows driver stops
// the process with a fast fail (0xc0000409) when the memory it needs for itself is not there: HeyListen's laptop (Vega 8)
// crashed inside vkCreateDescriptorPool at a load in 8 of 10 runs, with the heaps the GPU reaches at their ceiling; 0 of 10
// with the guard, the fps the same. With the guard on, a descriptor pool is not asked of the driver when the heaps would keep
// less than half the headroom free, or the PC less than twice the RAM reserve: make_pool answers none, and the draw that
// needed it is left out for that frame (mostly behind a loading screen).
//   RX_VK_MEM_GUARD_GTT_MB=<MB>  headroom under the system heaps' budget, the device heaps' use counted too (default 1024; 0: not checked)
//   RX_VK_MEM_GUARD_RAM_MB=<MB>  available physical RAM kept (default 512; 0: not checked)
#include "vk_internal.h"
#include "mem_guard_rule.h"
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdlib>
#ifdef _WIN32
#include <windows.h>
#endif

namespace mkwvk {
bool system_heap_usage(uint64_t* used, uint64_t* budget);   // (vk_vma.cpp)
bool vma_up();   // (vk_vma.cpp)

static uint64_t env_mb(const char* name, uint64_t def) {
    const char* e = getenv(name);
    return e && *e ? (uint64_t)std::max(0, atoi(e)) : def;
}
static uint64_t ram_reserve_mb() {
    static const uint64_t v = env_mb("RX_VK_MEM_GUARD_RAM_MB", 512);
    return v;
}
static uint64_t gtt_headroom_mb() {
    static const uint64_t v = env_mb("RX_VK_MEM_GUARD_GTT_MB", 1024);
    return v;
}
static uint64_t now_ms() {
    return (uint64_t)std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
static const mem_guard::Rule& rule() {
    static const mem_guard::Rule r = [] {
#ifdef _WIN32
        const bool windows = true;
#else
        const bool windows = false;
#endif
        const bool integrated = dev.props.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU;
        const mem_guard::Rule x = mem_guard::decide(dev.props.vendorID, integrated, windows, mem_guard::env_switch(getenv("RX_VK_MEM_GUARD")));
        if (x.on())
            logf("vk: memory guard on (%s): a descriptor pool is not asked of the driver when the heaps the GPU reaches would keep less "
                 "than %llu MB free, or the PC less than %llu MB of RAM",
                 x.automatic ? "by default, an integrated AMD GPU on Windows" : "RX_VK_MEM_GUARD=1",
                 (unsigned long long)(gtt_headroom_mb() / 2), (unsigned long long)(2 * ram_reserve_mb()));
        else
            logf("vk: memory guard off (vendor %#x, %s; RX_VK_MEM_GUARD=1 turns it on)", dev.props.vendorID,
                 integrated ? "integrated" : "not integrated");
        return x;
    }();
    return r;
}
static std::atomic<int64_t> st_draws_left_out{0}, st_refused_pools{0};
/// a draw left out for want of a descriptor pool the guard refused (vk_draw.cpp)
void mem_guard_draw_left_out() { st_draws_left_out.fetch_add(1, std::memory_order_relaxed); }
/// MB of physical RAM available (free and standby), read at most every 20 ms; UINT64_MAX when unknown
static uint64_t ram_avail_mb() {
#ifdef _WIN32
    static std::atomic<uint64_t> at_ms{0}, value{UINT64_MAX};
    const uint64_t now = now_ms();
    if (now - at_ms.load(std::memory_order_relaxed) >= 20) {
        MEMORYSTATUSEX m{};
        m.dwLength = sizeof m;
        if (GlobalMemoryStatusEx(&m)) value.store(m.ullAvailPhys >> 20, std::memory_order_relaxed);
        at_ms.store(now, std::memory_order_relaxed);
    }
    return value.load(std::memory_order_relaxed);
#else
    return UINT64_MAX;
#endif
}
/// the heaps the GPU reaches, MB: the device heaps' use plus the system heaps' use, and the system heaps' budget; read from
/// the driver's count at most every 50 ms
static bool heaps_mb(uint64_t* used, uint64_t* limit) {
    static std::atomic<uint64_t> at_ms{0}, u{0}, l{0};
    static std::atomic<bool> ok{false};
    if (!vma_up()) return false;   // (the allocator is not up yet)
    const uint64_t now = now_ms();
    if (now - at_ms.load(std::memory_order_relaxed) >= 50) {
        at_ms.store(now, std::memory_order_relaxed);
        uint64_t du = 0, db = 0, su = 0, sb = 0;
        const bool a = vram_usage_now(&du, &db), b = system_heap_usage(&su, &sb);
        ok.store(a && b && sb, std::memory_order_relaxed);
        u.store((du + su) >> 20, std::memory_order_relaxed), l.store(sb >> 20, std::memory_order_relaxed);
    }
    *used = u.load(std::memory_order_relaxed), *limit = l.load(std::memory_order_relaxed);
    return ok.load(std::memory_order_relaxed);
}
/// a descriptor pool may be made (false: the memory is short, the caller leaves its draw out)
bool mem_guard_pool_ok() {
    if (!rule().pools) return true;
    const char* why = nullptr;
    if (const uint64_t r = ram_reserve_mb()) {
        const uint64_t a = ram_avail_mb();
        if (a != UINT64_MAX && a < 2 * r) why = "RAM";
    }
    if (!why)
        if (const uint64_t h = gtt_headroom_mb()) {
            uint64_t used = 0, limit = 0;
            if (heaps_mb(&used, &limit) && limit && used + h / 2 > limit) why = "heaps";
        }
    if (!why) return true;
    const int64_t n = ++st_refused_pools;
    if (n <= 12 || n % 100 == 0)
        logf("vk: memory guard: a descriptor pool not made (%s short; %llu MB of RAM available) (%lld refused, %lld draws left out so far)",
             why, (unsigned long long)ram_avail_mb(), (long long)n, (long long)st_draws_left_out.load());
    return false;
}
}  // namespace mkwvk
