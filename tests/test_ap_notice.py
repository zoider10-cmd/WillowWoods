"""Archipelago: who sent an item, said on the screen (gpu/vk/vk_menu.cpp ap_notice_text, ap_inbox_line, draw_ap_notice).

The two functions that make the words are cut out of the menu's source and compiled alone with a made-up game folder: the
mailbox's line of the item's number gives its sender and its name in Archipelago, as the client writes them
(tools/rando/archipelago/willow_woods/mailbox.py inbox_lines); a missing line or file gives nothing and the words still read. The game
side tells the menu the item's number as its scene begins (host/hos_main.c, OOT_AP_GAVE), and the line is drawn with the other
notices, not while the menu is open.

    python -I -B tests/test_ap_notice.py [--cxx clang++]
"""
import argparse
import os
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cxx", "{cxx}"]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods"))
import mailbox  # noqa: E402
import srccut  # noqa: E402

HARNESS = r"""
#include <cstdio>
#include <string>
#include <utility>
static std::string folder;
std::string game_folder_path() { return folder; }
@TEXT@
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    folder = argv[1];
    const auto one = ap_inbox_line(1), ten = ap_inbox_line(10), none = ap_inbox_line(7);
    if (one.first != "Finder" || one.second != "Small Key Ring (Fire Temple)") return printf("FAIL: line 1: %s / %s\n", one.first.c_str(), one.second.c_str()), 1;
    if (ten.first != "Some One" || ten.second != "Hookshot") return printf("FAIL: line 10 (not line 1's ten): %s / %s\n", ten.first.c_str(), ten.second.c_str()), 1;
    if (!none.first.empty() || !none.second.empty()) return printf("FAIL: a line not there gave %s\n", none.first.c_str()), 1;
    if (ap_notice_text("Finder", "Hookshot") != "Finder sent you Hookshot") return printf("FAIL: %s\n", ap_notice_text("Finder", "Hookshot").c_str()), 1;
    if (ap_notice_text("", "") != "You were sent an item") return printf("FAIL: %s\n", ap_notice_text("", "").c_str()), 1;
    folder = argv[1] + std::string("/nowhere/");
    if (!ap_inbox_line(1).first.empty()) return printf("FAIL: no mailbox gave a sender\n"), 1;
    printf("PASS\n");
    return 0;
}
"""


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cxx", default="clang++")
    a = p.parse_args()
    menu = open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8").read()
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    text = srccut.block(menu, "std::string ap_notice_text(", "vk_menu.cpp") + "\n" + srccut.block(menu, "std::pair<std::string, std::string> ap_inbox_line(", "vk_menu.cpp")
    begins = srccut.between(host, "        if (state == 1) {", "            return;", "hos_main.c")
    need("rx_option_set(OOT_AP_GAVE, oot_ap_index);" in begins and host.count("rx_option_set(OOT_AP_GAVE") == 1,
         "the game side does not tell the menu which item, as its scene begins (said at the add, the last one's line stayed up)")
    need(menu.count("draw_triforce_notice(c), draw_ap_notice(c);") == 2 and menu.count("triforce_notice_shows() || ap_notice_shows()") == 2,
         "the line is not drawn with the other notices in both of the menu's ways to draw")
    need('"rando/ap_inbox.txt"' in menu and mailbox.INBOX == "rando/ap_inbox.txt", "the menu reads another mailbox than the client writes")
    with tempfile.TemporaryDirectory() as tmp:
        lines = mailbox.inbox_lines("363", "Owner", [("Item_Hookshot", "Finder", "Hookshot"),
                                                     ("Item_Dungeon_SmallKey@FireTemple", "Finder", "Small Key Ring (Fire Temple)")] +
                                    [(None, "x", "y")] * 5 + [] + [("Item_Bottle", "Fin", "Bottle")] * 3 + [("Item_Hookshot", "Some One", "Hookshot")])
        lines = [l for l in lines if not l.startswith("7|")]
        os.makedirs(os.path.join(tmp, "rando"))
        with open(os.path.join(tmp, "rando", "ap_inbox.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        src, exe = os.path.join(tmp, "t.cpp"), os.path.join(tmp, "t.exe")
        with open(src, "w", encoding="utf-8") as f:
            f.write(HARNESS.replace("@TEXT@", text))
        made = subprocess.run([a.cxx, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-o", exe, src], capture_output=True, text=True)
        need(made.returncode == 0, "the cut does not compile:\n" + made.stderr[-3000:])
        ran = subprocess.run([exe, tmp + "/"], capture_output=True, text=True)
        need(ran.returncode == 0 and "PASS" in ran.stdout, (ran.stdout + ran.stderr).strip())
    print("ok: Archipelago: who sent an item, said on the screen")


if __name__ == "__main__":
    main()
