"""The renderer's files in the game folder are named with /, which Windows takes as well as \\. On Linux a \\ is a letter of a
name: fopen of "<folder>rando\\junk.txt" is another file. 2026-11-29: with the randomizer on, the Tracker said that it was off,
as mods\\rando-seed\\tracker.txt could not be opened; the junk marks, hints, doors, bosses, Go there and the Tracker's window
had the same names. The seed's stamp and the junk marks are read and written here by the real code, in a folder made here.

    python -I -B tests/test_renderer_game_paths.py --cxx g++
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = ["--cxx", "{cxx}"]
CXX = sys.argv[sys.argv.index("--cxx") + 1] if "--cxx" in sys.argv else "g++"
MENU = (ROOT / "gpu/vk/vk_menu.cpp").read_text(encoding="utf-8")

PROGRAM = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>
static std::string folder;
static std::string game_folder_path() { return folder; }
constexpr int kTrackerChecks = 8;
bool tracker_junk[kTrackerChecks];
@CODE@
int main(int, char** argv) {
    folder = argv[1];
    const std::string stamp = tracker_seed_stamp();
    tracker_junk[2] = tracker_junk[5] = true;
    const bool wrote = tracker_junk_write(tracker_junk_path(), stamp, 8);
    tracker_junk_read(tracker_junk_path(), stamp, 8);
    printf("%s|%d|%d%d%d\n", stamp.c_str(), wrote, tracker_junk[2], tracker_junk[3], tracker_junk[5]);
}
'''


class GamePaths(unittest.TestCase):
    def test_no_path_in_the_game_folder_has_a_backslash(self):
        found, wrong = 0, []
        for path in sorted((ROOT / "gpu/vk").glob("*.[ch]*")):
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for text in re.findall(r'game_folder(?:_path)?\(\) \+ "((?:[^"\\]|\\.)*)"', line):
                    found += 1
                    if "\\" in text:
                        wrong.append("%s:%d: %s" % (path.name, number, text))
        self.assertGreaterEqual(found, 12, "the paths were not found")
        self.assertEqual([], wrong)

    def test_the_seeds_stamp_and_the_junk_marks(self):
        start = MENU.index("std::string tracker_junk_path()")
        code = MENU[start:MENU.index("// What the tab shows (the first row's Left and Right)", start)]
        with tempfile.TemporaryDirectory(prefix="renderer-paths-") as tmp:
            source, program, game = Path(tmp) / "t.cpp", Path(tmp) / "t.exe", Path(tmp) / "game"
            source.write_text(PROGRAM.replace("@CODE@", code), encoding="utf-8")
            subprocess.run([CXX, "-std=c++20", "-w", str(source), "-o", str(program)], check=True)
            (game / "mods/rando-seed").mkdir(parents=True)
            (game / "mods/rando-seed/rando_stamp.txt").write_text("seed 5 of this\nmore\n")
            done = subprocess.run([str(program), str(game) + os.sep], capture_output=True, text=True, check=True)
            self.assertEqual("seed 5 of this|1|101\n", done.stdout)
            self.assertEqual("seed seed 5 of this\n2\n5\n", (game / "rando/junk.txt").read_text())
            self.assertEqual(["mods", "rando"], sorted(os.listdir(game)))


if __name__ == "__main__":
    if "--cxx" in sys.argv:
        at = sys.argv.index("--cxx")
        del sys.argv[at:at + 2]
    unittest.main()
