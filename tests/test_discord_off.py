"""Discord's status is not sent before the player's own choice is known (host/discord_rpc.c, host/rx_backend.c rx_option).

The status has its own thread, which begins before the renderer. The Insert menu's row (HOS_OPT_DISCORD) is the renderer's: until
it is up, rx_option() gives what it is given "otherwise". With 1 there, a status that had been turned off was shown until then:
for minutes where the first start prepares the shaders. The real rx_option() is compiled with a stand-in for the renderer, and
the thread's question to it is read in the source. Then the real thread's loop and connection run with a stand-in for
Discord. A settings file that is there but can't be read leaves the status off. Not checked: Discord itself.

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
from srccut import between, block  # noqa: E402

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

# (the real thread's loop and connection: the status is turned off at each of the moments Discord is reached, and nothing at all may be
#  sent after that. A moment: 1 a pipe opened, 2 the handshake sent, 3 its answer waited for, 4 the activity sent, 5 the pause, 6 a
#  handshake that fails, before the next pipe)
THREAD = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef int Ipc;
#define IPC_NONE (-1)
#define OP_HANDSHAKE 0
#define OP_FRAME 1
#define OP_CLOSE 2
#define OP_PING 3
#define OP_PONG 4
#define ANSWER_CAP 64
#define HOS_OPT_DISCORD 7
typedef struct DiscordSettings { char app_id[8]; } DiscordSettings;
static int on = 1, off_at, opened, sent, activities, turns;
static uint64_t clock_ms;
static int rx_option(int id, int otherwise) { (void)otherwise; return id == HOS_OPT_DISCORD && on; }
static void hos_log(const char *f, ...) { (void)f; }
static uint64_t now_ms(void) { return clock_ms; }
static void at(int moment) { if (off_at == moment) on = 0; }
static void did(const char *what) { if (!on) printf("%s after it was turned off; ", what); }
static void sleep_ms(unsigned ms) {
    clock_ms += ms;
    if (++turns == 400) { printf("activities %d, open %d", activities, opened); exit(0); }
    if (turns == 3) at(5);
}
static Ipc ipc_connect(int i) { did("a pipe was opened"); opened++; at(1); return i; }
static void ipc_close(Ipc p) { (void)p; opened--; }
static int write_frame(Ipc p, uint32_t op, const char *json) { (void)p, (void)json; did(op == OP_PONG ? "a pong was sent" : "a handshake was sent"); sent++; at(2); at(6); return off_at != 6; }
static int pings;
static int read_one_frame(Ipc p, uint32_t *op, char *buf, size_t cap, uint64_t deadline) {
    (void)p, (void)buf, (void)cap, (void)deadline; at(3); *op = pings++ % 2 ? OP_FRAME : OP_PING; return 1;
}
static int send_activity(Ipc p, long long started, const DiscordSettings *s) {
    (void)p, (void)started, (void)s; did("the activity was sent"); activities++; at(4); return 1;
}
static void read_discord_settings(DiscordSettings *s) { memset(s, 0, sizeof *s); s->app_id[0] = 'x'; }
@CODE@
int main(int argc, char **argv) { off_at = argc > 1 ? atoi(argv[1]) : 0; on = off_at != 9; presence_main(); return 0; }
'''


def thread(cc, discord, tmp):
    parts = [block(discord, "static int read_frame(Ipc p, uint32_t *op, char *buf, size_t cap, unsigned ms) {"), block(discord, "static Ipc connect_client(const char *app_id) {"), block(discord, "static void presence_main(void) {")]
    if "static int status_on(void) {" in discord:
        parts.insert(0, block(discord, "static int status_on(void) {"))
    src, exe = Path(tmp) / "thread.c", Path(tmp) / "thread.exe"
    src.write_text(THREAD.replace("@CODE@", "\n".join(parts)), encoding="utf-8")
    subprocess.run([cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)], check=True)
    failed = []
    for off_at in (0, 1, 2, 3, 4, 5, 6, 9):   # (0: on all along; 9: off all along)
        got = subprocess.run([str(exe), str(off_at)], capture_output=True, text=True, timeout=30).stdout
        want = {0: "activities 4, open 1", 4: "activities 1, open 0", 5: "activities 1, open 0"}.get(off_at, "activities 0, open 0")
        if got != want:
            failed.append("turned off at moment %d: %s, not %s" % (off_at, got, want))
    return failed

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    discord = (ROOT / "host" / "discord_rpc.c").read_text(encoding="utf-8")
    asked = re.findall(r"rx_option\(HOS_OPT_DISCORD, \d\)", discord)
    if len(asked) != 1:
        raise SystemExit("discord_rpc.c: the row isn't asked in one place: %r" % asked)
    asked[0] = "!" + asked[0]
    menu = (ROOT / "gpu" / "vk" / "vk_menu.cpp").read_text(encoding="utf-8")
    start = block(menu, "void menu_init() {")
    if not re.search(r"errno != ENOENT\)\s*opts\.discord = 0;", start):
        raise SystemExit("vk_menu.cpp: with a settings file that can't be read, a status turned off in it comes on")
    rx = between((ROOT / "host" / "rx_backend.c").read_text(encoding="utf-8"), "int rx_option(int id, int otherwise) {", "\n")
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / "t.c", Path(tmp) / "t.exe"
        src.write_text(CODE.replace("@RX_OPTION@", rx).replace("@ASKED@", asked[0]), encoding="utf-8")
        subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)], check=True)
        got = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        failed = thread(a.cc, discord, tmp)
    if failed:
        raise SystemExit("\n".join(failed))
    if got != "00010":
        raise SystemExit("the status is shown (1) or not (0), before the renderer, without the option, off, on, off: %s, not 00010" % got)
    print("PASS: no Discord status before the player's choice is known")


if __name__ == "__main__":
    main()
