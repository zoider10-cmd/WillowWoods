"""Bugs 185 and 186: Shuffle the Master Sword. The sword the way to an adult leaves in Link's hand, and the pedestal's item.

Bug 185 (a player's report, v0.1.10): adult Link held a Master Sword he never found, none in the Equipment screen. Bug
106's drop (the sword put in the pouch and taken out after the scene) was armed only by the game's side's own request for
the trip, looked once each half second for a quiet moment and took the sword out 0.7 s later without another look. So a
trip the game answers itself was never followed, and a quiet moment between the map's load and the scene ran the drop
before the scene put the sword in his hand.

host/hos_main.c oot_sword_drop_step is the drop's state, one look at a time, with no call of the game's: compiled alone
here and walked through
- a trip that nobody asked for here (the game's own answer): followed all the same, from Link's age turning adult;
- a quiet moment before the scene: fewer quiet looks in a row than OOT_DROP_QUIET put nothing in the pouch;
- a scene that plays after the drop: the drop is made again when it is over;
- the sword his own (found before, or given by the story's drawing): nothing;
- a seed without the pedestal's check, and a child: nothing;
- the sword put in is always taken out, a scene playing or not.

An independent check of that fix (2026-12-01) walked the same state and found: the drop made again after every door or
talk for as long as one came within a minute (73 times in an hour, the sword in the pouch 1 to 3 s each time, an
autosave's chance); a pouch that could not be counted taken for one without the sword; another save's own sword taken
out when it was loaded between the put and the take; an adult's save loaded after a child's taken for a trip; and a trip
whose first adult look fell in a long load never followed. Cases 9 to 17. busy: 0 quiet, 1 a map loads, 2 a scene plays.

Bug 186 (the owner, 2026-11-30): the pedestal's item is put in the pouch with no word on the screen, and a bundle (the
owner's seed: Item_DekuStickBundle_Small) adds nothing when Link has no bag for it (seen without a window: "pouch add
Item_DekuStick x0"). oot_bundle_base names the counted item a bundle is, so the game's side can say that nothing was
carried; the notice's value (OOT_PEDESTAL_GAVE) is the check's place in the seed's file and that bit, and the menu
draws it (pedestal_notice_text, compiled alone here too).

    python -I -B tests/test_rando_sword_drop.py [--cc clang] [--cxx clang++]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from srccut import block, between   # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cc}", "--cxx", "{cxx}"]

HOST = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
@DROP@
@BASE@
static OotSwordDrop d;
static int64_t now;
static int puts_, takes;
/* looks: that many looks a quarter second apart, each with this state; the puts and takes counted */
static int near_ = 1;   /* (Link stands by the pedestal: all cases but those that say otherwise) */
static void looks(int n, int shuffled, int child, int busy, int owned) {
    for (int i = 0; i < n; i++) {
        now += OOT_DROP_LOOK_NS;
        d.beside = near_;
        const int what = oot_sword_drop_step(&d, now, shuffled, child, busy, owned);
        if (what == OOT_DROP_PUT) puts_++;
        if (what == OOT_DROP_TAKE) takes++;
    }
}
static void fresh(void) { memset(&d, 0, sizeof d); d.was_child = -1; puts_ = takes = 0; near_ = 1; }
#define NEED(ok, what) do { if (!(ok)) { printf("FAIL: %s (puts %d, takes %d, stage %d)\n", what, puts_, takes, d.stage); return 1; } } while (0)
static const char *base(const char *item) { const char *b = oot_bundle_base(item); return b ? b : "-"; }
int main(void) {
    /* 1. a trip nobody asked for here: a child, then the scene (busy) as an adult, then quiet */
    fresh();
    looks(8, 1, 1, 0, 0);
    NEED(puts_ == 0, "a child standing at the pedestal is given no sword");
    looks(40, 1, 0, 2, 0);   /* (the way's scene: an adult by now) */
    NEED(puts_ == 0, "nothing is put in the pouch while the scene plays");
    looks(OOT_DROP_QUIET - 1, 1, 0, 0, 0);
    NEED(puts_ == 0, "fewer quiet looks than OOT_DROP_QUIET put nothing in the pouch");
    looks(1, 1, 0, 0, 0);
    NEED(puts_ == 1 && takes == 0, "after the scene, the sword is put in the pouch (a trip the game answered itself)");
    looks(40, 1, 0, 0, 1);   /* (owned now: the one just put in) */
    NEED(puts_ == 1 && takes == 1, "the sword put in is taken out once");
    looks(400, 1, 0, 0, 0);
    NEED(puts_ == 1 && takes == 1, "a quiet adult afterwards is left alone");

    /* 2. a quiet moment between the map's load and the scene: the drop is not made before the scene */
    fresh();
    looks(4, 1, 1, 0, 0);
    looks(12, 1, 0, 1, 0);                    /* (the map loads) */
    looks(2, 1, 0, 0, 0);                     /* (the moment: half a second, whatever the wait is set to) */
    NEED(puts_ == 0, "half a second of quiet before the scene puts nothing in the pouch (one look did, bug 185)");
    looks(8, 1, 0, 1, 0);
    looks(OOT_DROP_QUIET - 1, 1, 0, 0, 0);    /* (and one as long as the wait, less a look) */
    looks(40, 1, 0, 2, 0);                    /* (the scene, which puts the sword in his hand) */
    NEED(puts_ == 0, "a quiet moment shorter than OOT_DROP_QUIET looks before the scene puts nothing in the pouch");
    looks(OOT_DROP_QUIET + 40, 1, 0, 0, 0);
    NEED(puts_ == 1, "the drop is made after the scene");

    /* 3. a moment as long as the wait, then the scene: the drop was too early, and is made again after the scene */
    fresh();
    looks(4, 1, 1, 0, 0);
    looks(OOT_DROP_QUIET, 1, 0, 0, 0);
    NEED(puts_ == 1, "the early drop's sword is put in");
    looks(40, 1, 0, 2, 1);                    /* (the scene begins with the sword in the pouch) */
    NEED(takes == 1, "the sword put in is taken out though a scene plays");
    looks(OOT_DROP_QUIET, 1, 0, 0, 0);        /* (no longer: the pouch then holds the sword put in, which the next looks say) */
    NEED(puts_ == 2, "a scene that played after the drop: the drop is made again when it is over");
    looks(40, 1, 0, 0, 1);
    NEED(takes == 2, "and its sword taken out again");

    /* 4. his own sword: nothing */
    fresh();
    looks(4, 1, 1, 0, 1);
    looks(40, 1, 0, 1, 1);
    looks(80, 1, 0, 0, 1);
    NEED(puts_ == 0 && takes == 0, "an adult who owns the Master Sword keeps it");

    /* 5. no pedestal's check in the seed (the sword not shuffled): nothing */
    fresh();
    looks(4, 0, 1, 0, 0);
    looks(40, 0, 0, 1, 0);
    looks(80, 0, 0, 0, 0);
    NEED(puts_ == 0 && takes == 0, "a seed without the pedestal's check is left alone");

    /* 6. the first look of a run is an adult's (a save loaded): not a trip */
    fresh();
    looks(80, 1, 0, 0, 0);
    NEED(puts_ == 0, "an adult's save loaded is not a trip through time");

    /* 7. back to a child before the quiet looks: nothing; and the age not known is no change of age */
    fresh();
    looks(4, 1, 1, 0, 0);
    looks(8, 1, 0, 1, 0);
    looks(8, 1, -1, 1, 0);
    looks(80, 1, 1, 0, 0);
    NEED(puts_ == 0 && takes == 0, "a child again before the scene's end is given no sword");

    /* 8. each trip to an adult */
    fresh();
    for (int trip = 1; trip <= 3; trip++) {
        looks(8, 1, 1, 0, 0);
        looks(40, 1, 0, 1, 0);
        looks(OOT_DROP_QUIET, 1, 0, 0, 0);
        looks(40, 1, 0, 0, 1);
        looks(120, 1, 0, 0, 0);
        NEED(puts_ == trip && takes == trip, "each trip to an adult drops the scene's sword once");
    }

    /* (an independent check of the fix, 2026-12-01; busy is 0 quiet, 1 a map loads, 2 a scene plays)
       9. an adult who goes on playing: a door or a talk at least once a minute. The drop is made again once at most */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    looks(40, 1, 0, 0, 1);
    NEED(puts_ == 1 && takes == 1, "the trip's own drop");
    for (int minute = 0; minute < 60; minute++) {
        looks(8, 1, 0, 2, 0);   /* (a talk, in the Market's shops and streets; and a door) */
        looks(8, 1, 0, 1, 0);
        looks(4, 1, 0, 0, 0);
        looks(12, 1, 0, 0, puts_ > takes);
        looks(160, 1, 0, 0, 0);
    }
    NEED(puts_ <= 2 && takes == puts_, "an hour of doors and talks after the trip: the drop is made again once at most (it was made 60 times)");

    /* 10. a map that loads after the drop is no scene: nothing is made again; and a scene away from the Market neither */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    looks(40, 1, 0, 0, 1);
    looks(20, 1, 0, 1, 0);
    looks(40, 1, 0, 0, 0);
    NEED(puts_ == 1 && takes == 1, "a map loading after the drop does not make the drop again");
    looks(60, 0, 0, 0, 0);    /* (he has left the Market) */
    looks(20, 0, 0, 2, 0);
    looks(40, 0, 0, 0, 0);
    NEED(puts_ == 1 && takes == 1, "a scene away from the Market does not make the drop again");

    /* 11. the pouch can't be counted (-1): he may own the sword, so nothing is put in until it can */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(40, 1, 0, 0, -1);
    NEED(puts_ == 0 && takes == 0, "a pouch that can't be counted is not taken for a pouch without the sword");
    looks(8, 1, 0, 0, 0);
    NEED(puts_ == 1, "and the drop is made once it can be counted");

    /* 12. a child again while the sword is in the pouch (the pedestal at once, or the Debug tab): it is not left with him */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    NEED(puts_ == 1, "the sword is put in");
    looks(4, 1, 1, 2, 1);
    NEED(takes == 1, "a child again before the sword was taken out: it is taken out of his pouch");
    looks(80, 1, 1, 0, 0);
    NEED(puts_ == 1 && takes == 1, "and nothing more");

    /* 13. a child's save somewhere, then (by the title, where nothing looks) an adult's save in the Market: no trip */
    fresh();
    near_ = 0;
    looks(8, 0, 1, 0, 0);
    near_ = 1;
    looks(80, 1, 0, 0, 0);
    NEED(puts_ == 0 && takes == 0, "an adult's save loaded after a child's that was not at the pedestal is not a trip through time");

    /* 14. the first look that sees the adult falls in a long load (no map's name, so no Market): the trip is still followed */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(60, 0, 0, 1, 0);    /* (15 s of loading with no map's name) */
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    NEED(puts_ == 1, "a trip whose first adult look had no map's name is followed once the Market is seen");
    /* (and an adult made away from the Market, by the Debug tab, is left alone) */
    fresh();
    near_ = 0;
    looks(8, 0, 1, 0, 0);
    looks(400, 0, 0, 0, 0);
    NEED(puts_ == 0, "an adult made away from the Market gets no sword put in");

    /* 15. the sword put in is gone by itself when its time is up (owned 0): nothing is taken out */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    looks(40, 1, 0, 0, 0);
    NEED(puts_ == 1 && takes == 0, "nothing is taken out of a pouch that holds no Master Sword");

    /* 16. the age not known for a moment when the sword is to be taken out: waited for, then taken out of the adult's pouch */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    looks(6, 1, -1, 0, 1);
    NEED(takes == 0, "nothing is taken out while the age is not known");
    looks(8, 1, 0, 0, 1);
    NEED(puts_ == 1 && takes == 1, "and the sword put in is taken out once the age is known again");

    /* 17. the pouch can't be counted when the sword is to be taken out: waited for, then taken out */
    fresh();
    looks(8, 1, 1, 0, 0);
    looks(40, 1, 0, 2, 0);
    looks(4, 1, 0, 0, 0);
    looks(14, 1, 0, 0, -1);
    NEED(puts_ == 1 && takes == 0, "nothing is taken out of a pouch that can't be counted");
    looks(4, 1, 0, 0, 1);
    NEED(takes == 1, "and the sword put in is taken out once it can");

    /* the bundles' counted items */
    NEED(!strcmp(base("Item_DekuStickBundle_Small"), "Item_DekuStick"), "a bundle of sticks is Deku Sticks");
    NEED(!strcmp(base("Item_DekuStick"), "Item_DekuStick"), "a Deku Stick is its own");
    NEED(!strcmp(base("TBox_DekuNutBundle"), "Item_DekuNut"), "a bundle of nuts is Deku Nuts");
    NEED(!strcmp(base("Item_BombchuBundle_Large"), "Item_Bombchu"), "a bundle of Bombchus is Bombchus, not bombs");
    NEED(!strcmp(base("Item_BombBundle_Small"), "Item_Bomb"), "a bundle of bombs is bombs");
    NEED(!strcmp(base("TBox_ArrowBundle_Medium"), "Item_Arrow_Normal"), "a bundle of arrows is arrows");
    NEED(!strcmp(base("Item_ScrubBusinessSeed"), "Item_DekuSeed"), "the scrub's seeds are Deku Seeds");
    NEED(!strcmp(base("Item_BombBag_Small"), "-"), "a Bomb Bag is no bundle");
    NEED(!strcmp(base("Item_StickBag_Small"), "-"), "a stick bag is no bundle");
    NEED(!strcmp(base("Item_Arrow_Fire"), "-"), "the Fire Arrow is no bundle");
    NEED(!strcmp(base("Item_Hammer"), "-") && !strcmp(base("Weapon_Sword_Master"), "-"), "an item of its own is no bundle");
    printf("PASS\n");
    return 0;
}
"""

MENU = r"""
#include <cstdio>
#include <cstring>
#include <string>
#define OOT_PEDESTAL_EMPTY 0x10000
@TEXT@
int main() {
    const std::string got = pedestal_notice_text("the Megaton Hammer", false), none = pedestal_notice_text("Deku Sticks", true);
    if (got.find("the Megaton Hammer") == std::string::npos || got.find("pedestal") == std::string::npos) return printf("FAIL: the notice does not name the item: %s\n", got.c_str()), 1;
    if (none.find("Deku Sticks") == std::string::npos || none == pedestal_notice_text("Deku Sticks", false)) return printf("FAIL: the notice does not say nothing was carried: %s\n", none.c_str()), 1;
    printf("PASS\n");
    return 0;
}
"""


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def build_run(compiler, flags, text, suffix, tmp):
    src = Path(tmp) / ("t" + suffix)
    exe = Path(tmp) / ("t" + suffix.replace(".", "_") + ".exe")
    src.write_text(text, encoding="utf-8")
    made = subprocess.run([compiler, *flags, "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-o", str(exe), str(src)],
                          capture_output=True, text=True)
    need(made.returncode == 0, "the cut does not compile:\n" + made.stderr[-3000:])
    ran = subprocess.run([str(exe)], capture_output=True, text=True)
    need(ran.returncode == 0 and "PASS" in ran.stdout, (ran.stdout + ran.stderr).strip() or "the cut's run failed")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="clang")
    p.add_argument("--cxx", default="clang++")
    a = p.parse_args()
    host = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    menu = (ROOT / "gpu" / "vk" / "vk_menu.cpp").read_text(encoding="utf-8")
    items = (ROOT / "gpu" / "vk" / "oot_cheat_items.h").read_text(encoding="utf-8")
    drop = between(host, "typedef struct {   /* (the scene's sword's drop", "static int oot_sword_drop_step(") + \
        block(host, "static int oot_sword_drop_step(")
    base = block(host, "static const char *oot_bundle_base(")
    text = block(menu, "std::string pedestal_notice_text(")
    with tempfile.TemporaryDirectory() as tmp:
        build_run(a.cc, ["-std=c11"], HOST.replace("@DROP@", drop).replace("@BASE@", base), ".c", tmp)
        build_run(a.cxx, ["-std=c++17"], MENU.replace("@TEXT@", text), ".cpp", tmp)
    # (the wiring: the drop follows Link's age each look, whoever asked for the trip; the pedestal's notice is sent and drawn)
    door = block(host, "static void oot_time_door(")
    need("oot_sword_drop_step(&drop, now," in door, "oot_time_door does not run the drop's looks")
    need("drop_stage" not in host, "the old drop, armed only by the game's side's own request, is still there")
    give = block(host, "static int oot_pedestal_give(Ctx *c) {")
    need("oot_pedestal_notice" in give and "OOT_PEDESTAL_EMPTY" in give, "the pedestal's gift is not told to the menu")
    # (the pouch not ready: nothing was given, so the check stays to be given and nothing is said)
    need("if (status < 0)" in give and give.index("if (status < 0)") < give.index("oot_gamedata_keyed_set_bool(") and give.index("if (status < 0)") < give.index("oot_pedestal_notice ="),
         "a pouch that refused the pedestal's item is still marked given, or said to have got it")
    need("now - notice_since > OOT_NOTICE_KEPT_NS) oot_pedestal_notice = 0" in door, "a notice that waits is kept for the next save loaded")
    need("\n        drop.beside = market_at == now && hypotf(" in door and door.index("drop.beside =") < door.index("oot_sword_drop_step(&drop"), "the looks are not told whether Link stands by the pedestal")
    need("#define OOT_PEDESTAL_GAVE" in items and "#define OOT_PEDESTAL_EMPTY 0x10000" in items, "the notice has no id")
    need("id == OOT_PEDESTAL_GAVE" in block(menu, "void menu_option_set("), "the menu does not take the pedestal's notice")
    for record in ("void menu_record(", "void menu_record_image("):
        need("draw_pedestal_notice(c)" in block(menu, record), "%s does not draw the pedestal's notice" % record)
    print("PASS: the scene's sword is dropped after any trip to an adult, after the scene; the pedestal's item is said on the screen")


if __name__ == "__main__":
    main()
