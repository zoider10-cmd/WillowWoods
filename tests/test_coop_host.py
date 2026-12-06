"""The co-op host's window (tools/coop/coop_host.py, the launcher's Copy invite and Play start it): it starts Squadala!'s
server (https://github.com/daurosk/oot-remake-multiplayer, daurosk and contributors, GPL-3.0) for the internet, --upnp and
--invite, writes the server's invite code to coop/invite.txt for Copy invite, shows the whole Willow Woods invite, and
passes what is pasted into it (a player's answer code) to the server. Without an internet address it says so, and the
invite file says why. The file goes when the window ends.

A made-up server is built with the checkout's compiler: it prints its arguments and the server's invite lines, reads one
line and says it got it. No game, no network.

    python -I -B tests/test_coop_host.py [--cc clang]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cc", "{cc}"]
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CODE = "CKE8Z-TAZPR-DTG7D-FQP4H-A73PN-FTGG3-DFN3V-YS4ML-PPYBR-UXFDE"

FAKE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc, char **argv) {
    printf("coop_server: args:");
    for (int i = 1; i < argc; i++) printf(" %s", argv[i]);
    printf("\ncoop_server: password %s\n", getenv("COOP_PW") && !strcmp(getenv("COOP_PW"), "ABCDEFGHJKLMNPQRSTUV") ? "given" : "missing");
    if (getenv("FAKE_NO_STUN")) printf("coop_server: invite: no invite code: no STUN server answered\n");
    else printf("coop_server: invite code: @CODE@\n");
    printf("coop_server: invite: share the invite code in DMs only. Your friends paste it into Join.bat.\n");
    printf("coop_server: invite: if a friend's Join.bat window shows an ANSWER CODE, paste it here\n");
    fflush(stdout);
    char line[256];
    if (fgets(line, sizeof line, stdin)) printf("coop_server: got: %s", line);
    fflush(stdout);
    return 0;
}
"""


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def run(server, env_extra, typed):
    env = dict(os.environ, COOP_PW="ABCDEFGHJKLMNPQRSTUV", **env_extra)
    r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "coop", "coop_host.py"), "--server", server, "--port", "27510",
                        "--lan", "192.168.0.157:27510", "--seed", "0123456789ABCDE"],
                       input=typed, capture_output=True, text=True, env=env, timeout=60)
    return r


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="clang")
    a = p.parse_args()
    cc = shutil.which(a.cc) or a.cc
    with tempfile.TemporaryDirectory() as tmp:
        coop = os.path.join(tmp, "coop")
        os.makedirs(coop)
        src = os.path.join(tmp, "fake.c")
        with open(src, "w") as f:
            f.write(FAKE.replace("@CODE@", CODE))
        server = os.path.join(coop, "coop_server.exe")
        made = subprocess.run([cc, "-o", server, src] + (["--target=x86_64-w64-mingw32"] if os.name == "nt" else []), capture_output=True, text=True)
        need(made.returncode == 0, "the made-up server does not build: " + made.stderr[-2000:])

        # (the invite file while the window runs: the fake server waits for the typed line, so it is read before that)
        env = dict(os.environ, COOP_PW="ABCDEFGHJKLMNPQRSTUV")
        w = subprocess.Popen([sys.executable, "-I", os.path.join(ROOT, "tools", "coop", "coop_host.py"), "--server", server, "--port", "27510",
                              "--lan", "192.168.0.157:27510", "--seed", "0123456789ABCDE"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        seen = []
        for line in w.stdout:
            seen.append(line)
            if "WWCOOP2" in line:
                break
        inv = os.path.join(coop, "invite.txt")
        need(os.path.isfile(inv), "the window wrote no coop/invite.txt for Copy invite")
        with open(inv, encoding="utf-8") as f:
            need(f.read() == "code=%s\nwhy=\n" % CODE, "coop/invite.txt is not the server's code")
        w.stdin.write("ANSWR-CODE1\n")
        w.stdin.close()
        rest = w.stdout.read()
        w.wait(timeout=30)
        out = "".join(seen) + rest
        need("WWCOOP2 %s 192.168.0.157:27510 ABCDEFGHJKLMNPQRSTUV 0123456789ABCDE" % CODE in out, "the window does not show the whole invite:\n" + out)
        need("args: --port 27510 --password-env COOP_PW --invite --upnp" in out, "the server is not started for the internet (--invite, --upnp):\n" + out)
        need("password given" in out and "ABCDEFGHJKLMNPQRSTUV" not in out.split("args:")[1].split("\n")[0], "the join password is not in the server's environment, or is on its command line")
        need("coop_server: got: ANSWR-CODE1" in out, "a line pasted into the window (an answer code) does not reach the server:\n" + out)
        need("Join.bat" not in out and "invite code: " not in out, "the server's own Join.bat lines, or its bare code, are shown:\n" + out)
        need(not os.path.exists(inv), "coop/invite.txt is left after the window ended")

        r = run(server, {"FAKE_NO_STUN": "1"}, "\n")
        need("only players in your home" in r.stdout and "WWCOOP2" not in r.stdout, "no internet address is not said plainly:\n" + r.stdout)
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "coop", "coop_host.py"), "--server", server, "--port", "1"],
                           capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "COOP_PW"}, timeout=30)
        need(r.returncode != 0 and "COOP_PW" in r.stdout + r.stderr, "the window starts a server without a join password")
    print("ok: the co-op host's window: the server for the internet, its invite for Copy invite, answer codes passed on")


if __name__ == "__main__":
    main()
