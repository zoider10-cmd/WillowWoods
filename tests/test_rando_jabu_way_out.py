"""Game-free: an adult's first arrival in Jabu-Jabu's belly does not send him straight out (host/hos_main.c oot_jabu_adult).

The owner, 2026-12-03, in play: the first time adult Link went in by the fountain's mark he was sent out after a couple of
seconds, and could not go in again until he left the area; the second time it worked. The first time the belly's first
scene plays (Get_StoneOfWater_ArriveJabuJabuBelly), and it leaves Link at the wall behind the entrance: the way out (two
looks in a row at that wall) took him as walking out. The way out is now armed only once he has stood away from that wall
in the belly for some looks in a row, as the fountain's mark is. One look is not enough: his place is noted once a
second, during the scene too, so the first look after the scene can be an old place further in; the first fix, armed by
one look, still sent him out (the owner again, 2026-12-03 19:36, with the fix in the game).

oot_jabu_adult is cut from the source and run with stand-ins, one look a call:
- arrived at the wall (the first scene's end) and standing there: not sent out;
- walked in, then back to the wall: sent out;
- arrived at the start point (the later visits' plain arrival), walked to the wall: sent out, as before;
- on the fountain's mark: sent in with the setting (Jabu-Jabu as an adult, oot_jabu_setting), not without it.

python -I -B tests/test_rando_jabu_way_out.py
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from srccut import block  # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cc}"]

SRC = (HERE.parent / "host" / "hos_main.c").read_text(encoding="utf-8")
HEAD = "static void oot_jabu_adult(Ctx *c, uint64_t actor, const char *map) {"
JABU = SRC[SRC.index("#define OOT_JABU_FOUNTAIN"):SRC.index(HEAD)]
FN = block(SRC, HEAD)

PROGRAM = r"""
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct { int unused; } Ctx;
typedef struct { const char *child_banc, *child_start, *child_boot, *adult_banc, *adult_start, *adult_boot; } OotDestination;
#define OOT_OWN_DESTINATION 999u
static OotDestination oot_own_destination;
static float oot_link_place[3];
static int oot_link_child = 0, oot_put_asked;
static int64_t oot_jabu_out_at;
static float oot_put_place[3];
static int sent_out, sent_in, jabu_setting = 1;
static int oot_jabu_setting(void) { return jabu_setting; }
static int hos_rando_on(void) { return 1; }
static int oot_event_playing(Ctx *c) { (void)c; return 0; }
static int oot_gamedata_bool(Ctx *c, uint32_t hash, int *out) { (void)c; *out = hash == 0x543721f7u; return 1; }
static int oot_banc_in_folder(const char *banc, const char *folder) { return strncmp(banc, folder, strlen(folder)) == 0; }
static int64_t hos_now_ns(void) { return 1; }
static void hos_log(const char *f, ...) { (void)f; }
static int oot_teleport(Ctx *c, uint64_t actor, unsigned d) {
    (void)c, (void)actor, (void)d;
    if (strcmp(oot_own_destination.adult_banc, "InsideJabuJabuBelly")) sent_out++; else sent_in++;
    return 1;
}
%(JABU)s
%(FN)s
static void at(float x, float y, float z) { oot_link_place[0] = x, oot_link_place[1] = y, oot_link_place[2] = z; }
static void look(int n) { Ctx c; for (int i = 0; i < n; i++) oot_jabu_adult(&c, 1, "InsideJabuJabuBelly"); }
int main(void) {
    Ctx c;
    oot_jabu_adult(&c, 1, "ZoraFountain_Adult");   /* (from the fountain: another map) */
    at(-0.2f, 91.7f, -0.8f);   /* (Link's place is noted once a second, in the scene too: the first look after it can
                                   still see where the scene had him, further in: the owner's second report, 19:36) */
    look(1);
    at(-0.4f, 90.2f, -8.0f);   /* (the first scene's end: at the wall) */
    look(6);
    if (sent_out) { printf("FAIL: arrived at the wall by the first scene: sent out\n"); return 1; }
    at(-0.2f, 91.7f, 4.0f);    /* (walked in, and stayed some seconds) */
    look(4);
    at(-0.4f, 90.2f, -8.0f);   /* (and back to the wall) */
    look(2);
    if (sent_out != 1) { printf("FAIL: walked in and back to the wall: sent out %%d times, not once\n", sent_out); return 1; }
    sent_out = 0;
    oot_jabu_adult(&c, 1, "ZoraFountain_Adult");
    at(-0.2f, 91.7f, -0.8f);   /* (the plain arrival: the start point, some seconds there) */
    look(4);
    at(-0.4f, 90.2f, -8.0f);
    look(2);
    if (sent_out != 1) { printf("FAIL: from the start point to the wall: sent out %%d times, not once\n", sent_out); return 1; }
    /* (the way in is the setting's, Jabu-Jabu as an adult: off, an adult on the mark stays on the fountain) */
    for (jabu_setting = 0; jabu_setting < 2; jabu_setting++) {
        sent_in = 0;
        oot_jabu_adult(&c, 1, "InsideJabuJabuBelly");   /* (another map first: not armed) */
        at(20.0f, 103.25f, -24.5f);   /* (away from the mark: armed) */
        oot_jabu_adult(&c, 1, "ZoraFountain_Adult");
        at(14.0f, 103.25f, -24.5f);   /* (on the mark) */
        oot_jabu_adult(&c, 1, "ZoraFountain_Adult");
        if (sent_in != jabu_setting) { printf("FAIL: the setting %%s: an adult on the mark was sent in %%d times\n", jabu_setting ? "on" : "off", sent_in); return 1; }
    }
    printf("PASS: the belly's way out waits until Link has stood away from its wall; the way in is the setting's\n");
    return 0;
}
"""


def main():
    cc = sys.argv[sys.argv.index("--cc") + 1] if "--cc" in sys.argv else os.environ.get("CC", "gcc")
    with tempfile.TemporaryDirectory() as tmp:
        c = Path(tmp) / "jabu.c"
        exe = Path(tmp) / "jabu.exe"
        c.write_text(PROGRAM % {"JABU": JABU, "FN": FN}, encoding="utf-8")
        subprocess.run([cc, "-std=c11", "-Wall", "-Wno-unused-function", "-Wno-unused-variable", str(c), "-o", str(exe), "-lm"],
                       check=True)
        return subprocess.run([str(exe)]).returncode


if __name__ == "__main__":
    sys.exit(main())
