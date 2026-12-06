"""The Tracker works out what is in logic without Dear ImGui's frame (gpu/vk/vk_menu.cpp tracker_logic).

tracker_logic keeps each answer for a frame (bug 179) and asked Dear ImGui for the frame's number. But the Tracker reads the
seed again with no menu drawn too: every 2 s for the launcher's Tracker window (tracker_live_write), every 5 s for the
minimap's dots (minimap_shows), and each reading asks its In logic now row whether a check is in logic (tracker_load ->
tracker_row_checks -> tracker_check_now -> tracker_logic). Before the menu's first frame there is no ImGui context, and
GetFrameCount read through a null pointer: the game crashed as a randomizer save loaded, in hookshot_vk.dll's
ImGui::GetFrameCount. Found 2026-12-05 in a windowless run of the v0.1.14 candidate (every time, with no overlay on); a
player meets it where the menu cannot start at all ("vk: ui: no views of the window's images ... no menu or counter"): from
v0.1.13 on that crashed at every randomizer save instead of only having no menu. Without a context each answer is worked
out (no frame to keep it for), and nothing touches Dear ImGui's frame.

python -I -B tests/test_tracker_logic_no_menu.py [--cxx clang++]"""
import argparse
import os
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from srccut import block  # noqa: E402

FIXTURE = r'''#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
constexpr int kTrackerChecks = 8, kItems = 4;
struct TrackerCheck { int rule; };
TrackerCheck tracker_checks[kTrackerChecks];
int tracker_check_count = 6, worked = 0, frame = 1, answer = 1;
std::atomic<int> item_counts[kItems], tracker_done[kTrackerChecks], tracker_temples{-1};
unsigned tracker_loads = 0;
struct ImGuiContext { int frame; };
ImGuiContext* current = nullptr;   // (no menu drawn yet: Dear ImGui has no context)
namespace ImGui {
ImGuiContext* GetCurrentContext() { return current; }
int GetFrameCount() {   // (Dear ImGui's reads GImGui->FrameCount: a null context is a crash)
    if (!current) { fprintf(stderr, "FAIL: ImGui::GetFrameCount asked with no context: the game crashes here\n"); exit(1); }
    return current->frame;
}
}
int tracker_in_logic(const TrackerCheck&, void* = nullptr) { worked++; return answer; }
@CODE@
int main() {
    for (int state = -1; state <= 1; state++) {   // (no context: the right answer, worked out each time)
        answer = state, worked = 0;
        for (int i = 0; i < 6; i++) CHECK(tracker_logic(tracker_checks[i]) == state);
        for (int i = 0; i < 6; i++) CHECK(tracker_logic(tracker_checks[i]) == state);
        CHECK(worked == 12);
    }
    ImGuiContext ctx{5};   // (the menu's first frame: answers kept again)
    current = &ctx, answer = 1, worked = 0;
    for (int pass = 0; pass < 3; pass++)
        for (int i = 0; i < 6; i++) CHECK(tracker_logic(tracker_checks[i]) == 1);
    CHECK(worked == 6);
    printf("PASS: the Tracker works out what is in logic with no menu drawn, without Dear ImGui's frame\n");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cxx", default="clang++")
    a = p.parse_args()
    with open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8") as f:
        menu = f.read().replace("\r\n", "\n")
    code = menu[menu.index("signed char tracker_logic_kept[kTrackerChecks];"):]
    code = code[:code.index("\n")] + "\n" + block(menu, "int tracker_logic(const TrackerCheck& k) {")
    with tempfile.TemporaryDirectory() as tmp:
        source, exe = os.path.join(tmp, "t.cpp"), os.path.join(tmp, "t.exe")
        with open(source, "w", encoding="utf-8") as f:
            f.write(FIXTURE.replace("@CODE@", code))
        built = subprocess.run([a.cxx, "-std=c++20", "-O1", source, "-o", exe], capture_output=True, text=True)
        if built.returncode:
            print("FAIL: it doesn't compile:\n" + built.stderr[-1500:])
            return 1
        ran = subprocess.run([exe], capture_output=True, text=True)
        print((ran.stdout + ran.stderr).strip())
        return ran.returncode


if __name__ == "__main__":
    sys.exit(main())
