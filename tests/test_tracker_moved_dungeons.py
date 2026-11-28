"""The Tracker's "In logic now" with Dungeon entrances (the owner's logic list, item 15, 2026-11-28).

The row lists the checks in logic nearest first: the area Link is in, then the others by how many steps away on the map
(tracker_area_steps over kWorldEdges, a dungeon one step from the area it is reached from). Before, a dungeon was always
one step from its own door's area, even when the seed put it behind another door. Now (tracker_dungeon_parent) it is one
step from the area of the door it is behind, once that door has been found (the Doors and bosses row's own record): an
unfound door says nothing, as the rest of the Tracker. The Tracker window takes its order from the game's file.
Checked by compiling the three functions of gpu/vk/vk_menu.cpp with a small map. No game files.

    python -I -B tests/test_tracker_moved_dungeons.py [--cxx g++]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]   # (tests/run_all.py: the compiler it found)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))   # (tests/srccut.py: python -I leaves this folder off the path)
from srccut import block   # noqa: E402

FIXTURE = r'''
#include <cstdio>
#include <cstring>
#define CHECK(x) do { if (!(x)) { std::printf("FAIL line %d: %s\n", __LINE__, #x); return 1; } } while (0)
struct WorldBox { const char* area; const char* label; float x, y; int dungeon; const char* parent; };
constexpr WorldBox kWorldMap[] = {
    {"Kokiri Forest", "", 0, 0, 0, nullptr}, {"Lost Woods", "", 0, 0, 0, nullptr}, {"Hyrule Field", "", 0, 0, 0, nullptr},
    {"Kakariko Village", "", 0, 0, 0, nullptr}, {"Death Mountain Trail", "", 0, 0, 0, nullptr},
    {"Inside the Deku Tree", "", 0, 0, 1, "Kokiri Forest"}, {"Dodongo's Cavern", "", 0, 0, 1, "Death Mountain Trail"},
    {"Bottom of the Well", "", 0, 0, 1, "Kakariko Village"},
};
constexpr const char* kWorldEdges[][2] = {{"Kokiri Forest", "Lost Woods"}, {"Lost Woods", "Hyrule Field"}, {"Hyrule Field", "Kakariko Village"},
                                          {"Kakariko Village", "Death Mountain Trail"}};
constexpr int kDoorRows = 16;
char tracker_door_key[kDoorRows][48], tracker_door_from[kDoorRows][48], tracker_door_to[kDoorRows][48];
bool tracker_door_seen[kDoorRows];
int tracker_door_count = 0;
// AREAS
// PARENT
// STEPS
int main() {
    int steps[kWorldAreas];
    const int deku = tracker_world_area("Inside the Deku Tree"), dc = tracker_world_area("Dodongo's Cavern"), well = tracker_world_area("Bottom of the Well");
    CHECK(tracker_area_steps("Kokiri Forest", steps));
    CHECK(steps[deku] == 1 && steps[dc] == 5 && steps[well] == 4);   // (no doors: each beside its own door's area)
    // (the Deku Tree's door leads to Dodongo's Cavern, and Dodongo's Cavern's to the Deku Tree: not found yet)
    std::snprintf(tracker_door_from[0], 48, "Inside the Deku Tree"); std::snprintf(tracker_door_to[0], 48, "Dodongo's Cavern");
    std::snprintf(tracker_door_from[1], 48, "Dodongo's Cavern"); std::snprintf(tracker_door_to[1], 48, "Inside the Deku Tree");
    tracker_door_count = 2;
    CHECK(tracker_area_steps("Kokiri Forest", steps));
    CHECK(steps[deku] == 1 && steps[dc] == 5);   // (unfound: nothing told)
    tracker_door_seen[0] = true;   // (Link went through the Deku Tree's door: Dodongo's Cavern is in the forest now)
    CHECK(tracker_area_steps("Kokiri Forest", steps));
    CHECK(steps[dc] == 1 && steps[deku] == 1);
    tracker_door_seen[1] = true;   // (and through Dodongo's Cavern's: the Deku Tree is up the mountain)
    CHECK(tracker_area_steps("Kokiri Forest", steps));
    CHECK(steps[dc] == 1 && steps[deku] == 5 && steps[well] == 4);
    CHECK(tracker_dungeon_parent(tracker_world_area("Hyrule Field")) == nullptr);
    std::printf("PASS: a found door's dungeon is beside that door's area\n");
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="g++")
    a = p.parse_args()
    menu = (ROOT / "gpu/vk/vk_menu.cpp").read_text(encoding="utf-8")
    areas = "constexpr int kWorldAreas = sizeof kWorldMap / sizeof kWorldMap[0];\n" + block(menu, "int tracker_world_area(const char* area) {")
    fixture = (FIXTURE.replace("// AREAS", areas).replace("// PARENT", block(menu, "const char* tracker_dungeon_parent(int i) {"))
               .replace("// STEPS", block(menu, "bool tracker_area_steps(const char* from, int steps[kWorldAreas]) {")))
    if "join(i, tracker_world_area(tracker_dungeon_parent(i)));" not in menu:
        raise SystemExit("FAIL: tracker_area_steps does not take a dungeon's parent from tracker_dungeon_parent")
    with tempfile.TemporaryDirectory(prefix="tracker-moved-") as tmp:
        cpp, exe = Path(tmp) / "fixture.cpp", Path(tmp) / "fixture"
        cpp.write_text(fixture, encoding="utf-8")
        subprocess.run([a.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
