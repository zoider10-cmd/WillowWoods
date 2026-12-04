"""The Tracker says every way a check can be got, not only the first (the owner, 2026-12-04, in play).

A Gold Skulltula in a tree in Hyrule Field asks for any one way to kill it: its rule is "BB/BM/SS/KS/..." (the Bomb Bag,
or the Boomerang, or the Slingshot, or the Kokiri Sword...). With none of them the Tracker said "Not in logic. Still
asked for: Bomb Bag." - the first way alone - which reads as the Bomb Bag being needed: "this is wrong, it's a gold skull
in a tree, only requires a way to kill it". The rule was right; its words were not.

tracker_missing_words makes the words from what each of the nearest ways (the ones missing the fewest) still lacks: one
way, its items; several ways of one item each, "one of A, B or C"; several ways of more, each apart by "; or ".
tracker_in_logic gathers those ways and says them by it.

    python -I -B tests/test_tracker_missing_words.py [--cxx clang++]
"""
import argparse
import os
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # (tests/srccut.py: python -I leaves this folder off the path)
from srccut import block  # noqa: E402

FIXTURE = r'''#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <algorithm>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
@WORDS@
int main() {
    CHECK(tracker_missing_words({}) == "");
    CHECK(tracker_missing_words({"Bomb Bag"}) == "Bomb Bag");
    CHECK(tracker_missing_words({"Bomb Bag, Hookshot"}) == "Bomb Bag, Hookshot");
    CHECK(tracker_missing_words({"Bomb Bag", "Boomerang"}) == "one of Bomb Bag or Boomerang");
    CHECK(tracker_missing_words({"Bomb Bag", "Boomerang", "Slingshot", "Kokiri Sword"}) == "one of Bomb Bag, Boomerang, Slingshot or Kokiri Sword");
    CHECK(tracker_missing_words({"Bomb Bag", "Boomerang", "Bomb Bag"}) == "one of Bomb Bag or Boomerang");   // (a way named once)
    CHECK(tracker_missing_words({"Bomb Bag", "Bomb Bag"}) == "Bomb Bag");
    CHECK(tracker_missing_words({"Magic, Din's Fire", "Hookshot, Bow"}) == "Magic, Din's Fire; or Hookshot, Bow");
    CHECK(tracker_missing_words({"A", "B", "C", "D", "E", "F", "G", "H"}) == "one of A, B, C, D, E, F or 2 others");
    printf("PASS: the Tracker names every nearest way\n");
    return 0;
}
'''


def fail(what):
    print("FAIL: " + what)
    sys.exit(1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx", default="clang++")
    a = p.parse_args()
    menu = open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8").read()
    if "std::string tracker_missing_words(const std::vector<std::string>& ways) {" not in menu:
        fail("the Tracker has no tracker_missing_words: a check with several ways says only the first (\"Still asked for: Bomb Bag\")")
    logic = block(menu, "int tracker_in_logic(const TrackerCheck& k, std::string* missing) {")
    if "if (missing) *missing = tracker_missing_words(nearest);" not in logic:
        fail("tracker_in_logic does not say the nearest ways by tracker_missing_words")
    words = block(menu, "std::string tracker_missing_words(const std::vector<std::string>& ways) {")
    with tempfile.TemporaryDirectory(prefix="missing-words-") as tmp:
        src, exe = os.path.join(tmp, "t.cpp"), os.path.join(tmp, "t.exe")
        open(src, "w", encoding="utf-8").write(FIXTURE.replace("@WORDS@", words))
        r = subprocess.run([a.cxx, "-std=c++17", "-Wall", "-Werror", src, "-o", exe], capture_output=True, text=True)
        if r.returncode:
            fail("tracker_missing_words does not compile alone:\n" + r.stdout + r.stderr)
        r = subprocess.run([exe], capture_output=True, text=True)
        if r.returncode:
            fail(r.stderr.strip())
    print("PASS: the Tracker says every nearest way a check can be got")
    return 0


if __name__ == "__main__":
    sys.exit(main())
