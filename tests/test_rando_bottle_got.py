"""A bottle got filled counts as a bottle got (bug 187, a player's report 2026-11-30: Soil Skulltulas without bugs did
nothing with Talon's bottle of milk; host/hos_main.c oot_bottle_got): no game data.

The setting makes each bean-soil Gold Skulltula wait for the save's IsGet.Item_Bottle (tools/rando/rando_seed.py
SOIL_BOTTLE), and the game sets that flag only when the Empty Bottle itself is got. Talon's prize is handed over as
Item_Bottle_Milk (Minigame_FindOutCucco: GetInEventInBottle) and Ruto's Letter as Item_Bottle_Letter: neither sets it
(the save copy "Child King Zora with Ruto's Letter": the letter's flag 1, IsGet.Item_Bottle 0). So with such a bottle
alone the Skulltulas stayed away, bugs did nothing (the map no longer waits for them) and the Tracker, which counts
the bottles Link holds (bug 156), had them in logic.

- oot_bottle_got, cut from the source and compiled with stand-ins: on a seed, with a bottle held (whatever is in it)
  and the flag not set, it sets IsGet.Item_Bottle; not without a seed, with no bottle, while the pouch cannot be read,
  or when the flag is set already; it looks once a second;
- the flag's number is the name's, and the game's every-frame step calls it.

    python -I -B tests/test_rando_bottle_got.py [--cc clang]
"""
import argparse
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from srccut import block   # noqa: E402

MARK = "static void oot_bottle_got(Ctx *c, int64_t now) {"


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


MAIN = r"""
#include <stdint.h>
#include <stdio.h>
typedef struct Ctx { int unused; } Ctx;
static int oot_check_count = -1;
static int flag_known = 1, flag = 0, bottles = 0, asked = 0, sets = 0;
static uint32_t set_hash;
static int oot_gamedata_bool(Ctx *c, uint32_t hash, int *value) { (void)c; if (hash != 0x1106b082u || !flag_known) return 0; *value = flag; return 1; }
static int oot_gamedata_set_bool(Ctx *c, uint32_t hash, int value) { (void)c; set_hash = hash; flag = value; sets++; return 1; }
int hos_oot_bottles(Ctx *c) { (void)c; asked++; return bottles; }
static void hos_log(const char *text, ...) { (void)text; }
@DEFINE@
@GOT@
#define SECOND 1000000000LL
int main(void) {
    Ctx c = {0};
    int64_t now = 5 * SECOND;
    bottles = 1;
    oot_bottle_got(&c, now);
    if (sets || asked) return puts("without a seed (the normal game) the flag is touched"), 1;
    oot_check_count = 700;
    bottles = 0;
    oot_bottle_got(&c, now += SECOND);
    if (sets) return puts("the flag is set with no bottle held"), 1;
    bottles = -1;
    oot_bottle_got(&c, now += SECOND);
    if (sets) return puts("the flag is set while the pouch cannot be read"), 1;
    bottles = 1; flag_known = 0;
    oot_bottle_got(&c, now += SECOND);
    if (sets) return puts("the flag is set while the save's flags cannot be read"), 1;
    flag_known = 1;
    oot_bottle_got(&c, now += SECOND);
    if (sets != 1 || set_hash != 0x1106b082u || flag != 1)
        return puts("a bottle held (Talon's milk, Ruto's Letter) with IsGet.Item_Bottle not set: the flag is not set"), 1;
    asked = 0;
    oot_bottle_got(&c, now += SECOND);
    if (sets != 1 || asked) return puts("the flag set already: the pouch is walked or the flag written again"), 1;
    flag = 0;
    oot_bottle_got(&c, now + SECOND / 2);
    if (sets != 1) return puts("it looks more than once a second"), 1;
    oot_bottle_got(&c, now + SECOND);
    if (sets != 2) return puts("a second later it does not look again"), 1;
    return 0;
}
"""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--cc", default="cc")
    a = p.parse_args()
    host = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    need(MARK in host, "a bottle got filled (Talon's milk, Ruto's Letter) never sets IsGet.Item_Bottle, which Soil Skulltulas "
                       "without bugs waits for: host/hos_main.c has no oot_bottle_got")
    define = "#define OOT_BOTTLE_GOT 0x1106b082u"
    need(define in host, "the flag's number is not IsGet.Item_Bottle's")
    with tempfile.TemporaryDirectory() as d:
        c, exe = Path(d) / "g.c", Path(d) / "g.exe"
        c.write_text(MAIN.replace("@DEFINE@", define).replace("@GOT@", block(host, MARK)), encoding="utf-8")
        subprocess.run([a.cc, "-std=gnu11", "-Wall", "-Werror", str(c), "-o", str(exe)], check=True)
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        need(r.returncode == 0, "oot_bottle_got: " + r.stdout.strip())
    spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    need(seed.flag_hash(seed.SOIL_BOTTLE) == 0x1106b082, "the flag set is not the one the soil Skulltulas wait for (SOIL_BOTTLE)")
    need("    oot_bottle_got(c, now);" in host, "the game's every-frame step does not call oot_bottle_got")
    print("PASS: a bottle got filled counts as a bottle got")


if __name__ == "__main__":
    main()
