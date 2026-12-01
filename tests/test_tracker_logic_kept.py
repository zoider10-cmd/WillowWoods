"""Bug 179 (the owner, 2026-11-30): the Tracker tab dropped to 20 to 37 fps. Whether a check is in logic was worked out for every
check, for several rows, each frame (5 to 7 ms for the 926 checks once, by the menu's own note). Now tracker_logic keeps each
answer, and works it out again only when what it depends on changed: the items, the checks done, the temples done, or the
checks read again (with their rules, keys and temples). That is looked at once a frame. The two functions are compiled here alone.

python -I -B tests/test_tracker_logic_kept.py [--cxx clang++]"""
import argparse
import os
import re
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
namespace ImGui { int GetFrameCount() { return frame; } }
int tracker_in_logic(const TrackerCheck&, void* = nullptr) { worked++; return answer; }
@CODE@
int main() {
    for (int state = -1; state <= 1; state++) {   // (each answer is kept as it is)
        answer = state, tracker_loads++, frame++, worked = 0;
        for (int pass = 0; pass < 5; pass++)
            for (int i = 0; i < 6; i++) CHECK(tracker_logic(tracker_checks[i]) == state);
        CHECK(worked == 6);
        frame++;
        for (int i = 0; i < 6; i++) CHECK(tracker_logic(tracker_checks[i]) == state);
        CHECK(worked == 6);   // (another frame, and nothing changed)
    }
    auto again = [&] { worked = 0, frame++; for (int i = 0; i < 6; i++) tracker_logic(tracker_checks[i]); return worked == 6; };
    item_counts[3] = 1; CHECK(again()); CHECK(!again());
    item_counts[0] = -1; CHECK(again()); CHECK(!again());
    tracker_done[5] = 1; CHECK(again()); CHECK(!again());
    tracker_done[5] = 0, tracker_done[4] = 1; CHECK(again()); CHECK(!again());   // (as many as before, but others)
    tracker_temples = 3; CHECK(again()); CHECK(!again());
    tracker_loads++; CHECK(again()); CHECK(!again());
    TrackerCheck other{};   // (one that isn't in the list is worked out each time)
    worked = 0; tracker_logic(other); tracker_logic(other); CHECK(worked == 2);
    printf("PASS: what is in logic is worked out only when it can have changed\n");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cxx", default="clang++")
    a = p.parse_args()
    with open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8") as f:
        menu = f.read().replace("\r\n", "\n")
    if "int tracker_logic(const TrackerCheck& k) {" not in menu:
        print("FAIL: the menu keeps no answer (no tracker_logic)")
        return 1
    # (no caller that wants the answer alone works it out itself; those that want the words too still do)
    calls = [line.strip() for line in menu.split("\n") if re.search(r"\btracker_in_logic\((?!const)[^;]*\)", line.split("//")[0]) and "&missing" not in line]
    if [c for c in calls if not c.startswith("return tracker_in_logic(k)") and "tracker_logic_kept[i] =" not in c]:
        print("FAIL: worked out each time: %s" % calls)
        return 1
    load = menu[menu.index("\nvoid tracker_load(bool shown) {"):]
    if "TrackerLoaded" not in load[:200]:
        print("FAIL: the checks read again don't clear what was kept")
        return 1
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
