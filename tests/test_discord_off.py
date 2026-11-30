"""Discord's status is not sent before the player's own choice is known (host/discord_rpc.c, host/rx_backend.c rx_option).

The status has its own thread, which begins before the renderer. The Insert menu's row (HOS_OPT_DISCORD) is the renderer's: until
it is up, rx_option() gives what it is given "otherwise". With 1 there, a status that had been turned off was shown until then:
for minutes where the first start prepares the shaders. The real rx_option() is compiled with a stand-in for the renderer, and
the thread's question to it is read in the source. Not checked: Discord itself.

python -I -B tests/test_discord_off.py --cc gcc
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import between  # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cc}"]
CODE = r'''
#include <stdio.h>
struct vk { int (*option)(int); };
static struct vk *vk;
static int choice;
static int option(int id) { return id == 7 ? choice : -1; }
@RX_OPTION@
#define HOS_OPT_DISCORD 7
static int shown(void) { return !(@ASKED@); }
int main(void) {
    struct vk up = {option}, without = {0};
    printf("%d", shown());             /* no renderer yet */
    vk = &without, printf("%d", shown());
    vk = &up, printf("%d", shown());   /* off */
    choice = 1, printf("%d", shown()); /* on */
    choice = 0, printf("%d", shown());
    return 0;
}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    discord = (ROOT / "host" / "discord_rpc.c").read_text(encoding="utf-8")
    asked = re.findall(r"if \((!rx_option\(HOS_OPT_DISCORD, \d\))\) \{[^\n]*\n[^\n]*ipc_close\(ipc\)[^\n]*\n\s*continue;", discord)
    if len(asked) != 1 or discord.count("HOS_OPT_DISCORD") != 1:
        raise SystemExit("discord_rpc.c: the row isn't asked once, before anything is sent: %r" % asked)
    rx = between((ROOT / "host" / "rx_backend.c").read_text(encoding="utf-8"), "int rx_option(int id, int otherwise) {", "\n")
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / "t.c", Path(tmp) / "t.exe"
        src.write_text(CODE.replace("@RX_OPTION@", rx).replace("@ASKED@", asked[0]), encoding="utf-8")
        subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)], check=True)
        got = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    if got != "00010":
        raise SystemExit("the status is shown (1) or not (0), before the renderer, without the option, off, on, off: %s, not 00010" % got)
    print("PASS: no Discord status before the player's choice is known")


if __name__ == "__main__":
    main()
