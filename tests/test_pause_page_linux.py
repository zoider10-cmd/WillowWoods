"""The pause menu's page on Linux (host/oot_menu.c hos_oot_menu_focus, hos_oot_pause_page; bug 173). Item buttons put the item
under the cursor on L or R only on the Items page (host/oot_wheel.c slots_input). Windows reads the page from the pane that
gets the focus, with the rest of its menus' mouse; Linux, which has the same hook but not that mouse, always answered -1, so
nothing could be put on L or R. The Linux part is cut out of the source and compiled over made-up guest memory: the four
pages, a pane that names its page another way, a screen that isn't one of them, and broken panes (not mapped, or a name cut
off by the end of the mapped memory) that must not be read past it. Not checked: the game itself, and its threads.

python -I -B tests/test_pause_page_linux.py --cc gcc
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

RUN_ALL_ARGS = ["--cc", "{cc}"]

CODE = r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct { int unused; } Ctx;
static int clears, ticks_seen;
void hos_input_clear_toggles(void) { clears++; }
int hos_wheel_menu_tick(Ctx *c, uint64_t screen) { (void)c, (void)screen; return ticks_seen++; }
/* guest memory: BASE to BASE + SIZE is mapped, and nothing else is */
#define BASE 0x200000ULL
#define SIZE 0x1000ULL
static uint8_t memory[SIZE];
static int bad_reads;
#define GP(a) ((a) >= BASE && (a) < BASE + SIZE ? (void *)(memory + ((a) - BASE)) : (bad_reads++, (void *)memory))
int hos_mem_region(uint64_t a, uint64_t n) { return a >= BASE && n <= SIZE && a - BASE <= SIZE - n; }
@LINUX@
static void put(uint64_t at, uint64_t v) { memcpy(memory + (at - BASE), &v, 8); }
static void text(uint64_t at, const char *s) { memcpy(memory + (at - BASE), s, strlen(s) + 1); }
/* a pane whose page is named so (the same chain as Windows reads): far: its page is reached through a pointer (flag 0x20) */
static uint64_t pane(const char *name, int far) {
    const uint64_t p = BASE + 0x100, obj = BASE + 0x300, a = BASE + 0x500, b = BASE + 0x700, s = BASE + 0x900, mid = BASE + 0xa00;
    memset(memory, 0, sizeof memory);
    if (far) memory[p - BASE + 65] = 0x20, put(p + 32, mid), put(mid + 48, obj);
    else put(p + 32, obj);
    put(obj + 128, a), put(a + 248, b), put(b + 24, s);
    text(s, name);
    return p;
}
static int failures;
static void check(const char *what, int got, int want) {
    if (got != want) printf("FAIL: %s: page %d, not %d\n", what, got, want), failures++;
}
static int at(uint64_t p) { hos_oot_menu_focus(0, BASE, p, 0); return hos_oot_pause_page(); }
int main(void) {
    static const char *const names[] = {"PaCollectMenu_00", "PaEquipmentMenu_00", "PaItemMenu_00", "PaSystemMenu_00"};
    check("before any focus", hos_oot_pause_page(), -1);
    for (int far = 0; far < 2; far++)
        for (int i = 0; i < 4; i++) check(names[i], at(pane(names[i], far)), i);
    at(pane("PaItemMenu_00", 0));
    check("a pane of something else keeps the page, as on Windows", at(pane("PaMapMenu_00", 0)), 2);
    check("a name that only starts the same", at(pane("PaCollectMenu_001", 0)), 2);
    check("a name cut short", at(pane("PaSystemMenu", 0)), 2);
    check("an empty name", at(pane("", 0)), 2);
    /* broken panes: none may be read outside the mapped memory, and the page stays */
    check("no pane", at(0), 2);
    check("a pane that isn't mapped", at(0xdead0000ULL), 2);
    check("a pane at the end of the mapped memory", at(BASE + SIZE - 40), 2);
    check("a pane at the top of the address space", at(~0ULL - 8), 2);
    static const uint64_t wild[] = {0, 8, 0xdead0000ULL, BASE + SIZE - 4, ~0ULL - 4};
    for (unsigned i = 0; i < sizeof wild / sizeof *wild; i++) {
        uint64_t p = pane("PaSystemMenu_00", 0);
        put(p + 32, wild[i]);
        check("a page object that isn't mapped", at(p), 2);
        p = pane("PaSystemMenu_00", 1), put(p + 32, wild[i]);
        check("a pointer to the page that isn't mapped", at(p), 2);
        p = pane("PaSystemMenu_00", 0), put(BASE + 0x500 + 248, wild[i]);
        check("a link in the middle that isn't mapped", at(p), 2);
        p = pane("PaSystemMenu_00", 0), put(BASE + 0x700 + 24, wild[i]);
        check("a name that isn't mapped", at(p), 2);
    }
    uint64_t p = pane("PaSystemMenu_00", 0);
    memcpy(memory + SIZE - 10, "PaSystemMe", 10), put(BASE + 0x700 + 24, BASE + SIZE - 10);
    check("a name cut off by the end of the mapped memory", at(p), 2);
    p = pane("PaCollectMenu_00", 0);   /* (its name's last byte is the last mapped one) */
    memcpy(memory + SIZE - 17, "PaCollectMenu_00", 17), put(BASE + 0x700 + 24, BASE + SIZE - 17);
    check("a whole name that ends where the mapped memory does", at(p), 0);
    check("the pages again after all that", at(pane("PaEquipmentMenu_00", 0)), 1);
    if (bad_reads) printf("FAIL: %d reads outside the mapped memory\n", bad_reads), failures++;
    const int before = clears;
    at(pane("PaItemMenu_00", 0));
    if (clears != before + 1) printf("FAIL: a focus change must still let go of the toggled buttons\n"), failures++;
    if (hos_oot_menu_open() != 0) printf("FAIL: hos_oot_menu_open\n"), failures++;
    hos_oot_menu_tick(0, 0), hos_oot_menu_tick(0, BASE);
    if (ticks_seen != 1) printf("FAIL: the wheel's update\n"), failures++;
    return failures ? 1 : 0;
}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    menu = (ROOT / "host" / "oot_menu.c").read_text(encoding="utf-8")
    linux = menu[menu.rindex("#else") + len("#else"):menu.rindex("#endif")]
    with tempfile.TemporaryDirectory() as d:
        c, exe = Path(d) / "page.c", Path(d) / "page.exe"
        c.write_text(CODE.replace("@LINUX@", linux), encoding="utf-8")
        subprocess.run([a.cc, "-std=gnu11", "-O1", "-Wall", "-Wextra", "-Werror", str(c), "-o", str(exe)], check=True)
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise SystemExit(r.stdout.strip() or "exit %d" % r.returncode)
    print("PASS: the pause menu's page on Linux")


if __name__ == "__main__":
    main()
