"""Co-op Off is no co-op at all: the module that ships in every game folder is loaded only when coop.ini names a server
or a host's invite code to join (last_invite) (host/coop_bridge.c coop_ini_names_server, coop_wanted), and the launcher's Play runs no co-op step (launcher/Launcher.cs
RunCoop) unless the Co-op page is Host or Join.

The co-op module runs solo steps of its own when loaded with co-op off (split screen, New Game+, the story and map mends,
its save folder): once the release put it in every player's folder (2026-12-05, co-op in the next full release), a player
alone would have had them. coop_ini_names_server is cut out of the source and compiled alone; the text checks: the
module's file is looked at for the ini before it is loaded, in both platforms' ways, HOS_COOP=1 still loads it (tests),
and RunCoop returns before coop_prepare.py with the page Off.

    python -I -B tests/test_coop_off.py [--cc clang]
"""
import argparse
import os
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cc", "{cc}"]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import srccut  # noqa: E402

HARNESS = r"""
#include <stdio.h>
#include <string.h>
@TEXT@
#define WANT(text, want) do { if (coop_ini_names_server(text) != (want)) { printf("FAIL: %s -> %d\n", text, !(want)); return 1; } } while (0)
int main(void) {
    WANT("", 0);
    WANT("name = Link\npassword = x\n", 0);                    /* (Off: the launcher writes no server line) */
    WANT("server = 127.0.0.1:27570\npassword = x\n", 1);       /* (Host) */
    WANT("name = B\r\nserver = 192.168.0.157:27570\r\n", 1);    /* (Join, CRLF) */
    WANT("  server=host:1\n", 1);
    WANT("server =\nname = x\n", 0);
    WANT("server = \r\n", 0);
    WANT("server = # none\n", 0);
    WANT("servers = x\n", 0);
    WANT("# server = 1.2.3.4\n", 0);
    WANT("join_server = 1.2.3.4\n", 0);
    WANT("name = B\nlast_invite = ABCDE-FGHJK\nrejoin_once = 1\n", 2);   /* (Join over the internet: the invite code) */
    WANT("last_invite = ABCDE-FGHJK\nserver = 127.0.0.1:27510\n", 1);       /* (Host: the module's own last_invite left) */
    WANT("last_invite =\nrejoin_once = 0\n", 0);
    WANT("last_invites = x\n", 0);
    printf("PASS\n");
    return 0;
}
"""


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="clang")
    a = p.parse_args()
    bridge = open(os.path.join(ROOT, "host", "coop_bridge.c"), encoding="utf-8").read()
    launcher = open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8").read()
    text = srccut.block(bridge, "static int coop_ini_names_server(const char *text) {", "coop_bridge.c")
    load = srccut.block(bridge, "static void load(void) {", "coop_bridge.c")
    need(load.count("const int wanted = coop_wanted(") == 2 and load.count("if (!wanted) {") == 2,
         "the module is not checked against coop.ini in both platforms' ways")
    need(load.count("if (wanted == 2 && !getenv(\"HOS_COOP_MENU\"))") == 2 and 'SetEnvironmentVariableA("HOS_COOP_MENU", "1")' in load
         and 'setenv("HOS_COOP_MENU", "1", 1)' in load,
         "a join by invite code does not put the module in its menu mode (without it the module never joins by the code)")
    need(load.index("coop_wanted(_wfopen(") < load.index("LoadLibraryW(wpath)") and
         load.index('coop_wanted(fopen(') < load.index("LoadLibraryA(path)"), "coop.ini is read after the module is loaded")
    need("const int forced = e && (!strcmp(e, \"1\")" in load and load.count("if (!forced) {") == 2,
         "HOS_COOP=1 no longer loads the module whatever coop.ini says")
    run = srccut.block(launcher, "    bool RunCoop() {", "Launcher.cs")
    need('if (coop == null || coop.Mode == "off") return true;' in run and
         run.index('coop.Mode == "off"') < run.index('RunAtPlay("coop_prepare.py"'),
         "the launcher's Play runs the co-op step with the Co-op page Off")
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = os.path.join(tmp, "t.c"), os.path.join(tmp, "t.exe")
        with open(src, "w", encoding="utf-8") as f:
            f.write(HARNESS.replace("@TEXT@", text))
        made = subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-o", exe, src], capture_output=True, text=True)
        need(made.returncode == 0, "the cut does not compile:\n" + made.stderr[-3000:])
        ran = subprocess.run([exe], capture_output=True, text=True)
        need(ran.returncode == 0 and "PASS" in ran.stdout, (ran.stdout + ran.stderr).strip())
    print("ok: co-op Off: the module is not loaded and Play runs no co-op step")


if __name__ == "__main__":
    main()
