"""The co-op host's window (Willow Woods): runs Squadala!'s server (coop\\coop_server.exe, https://github.com/daurosk/
oot-remake-multiplayer by daurosk and contributors, GPL-3.0) so that players anywhere can join, and says in plain words
what to do. The launcher's Co-op page starts it (Copy invite, or Play when it is not running yet); the build puts it in
the game folder as coop\\coop_host.py.

The server is started with --upnp (it asks the router to forward its UDP port while it runs, and takes it away after)
and --invite (it asks a public STUN server for this PC's internet address and prints an invite code holding that address
and the join password). This window shows the whole Willow Woods invite (the code, this PC's home-network address, the
password and the seed ID) and writes it to coop\\invite.txt for the launcher's Copy invite. A friend whose router blocks
the direct way gets an ANSWER CODE in their game: pasted here, the server punches a way through both routers.

    python -I coop_host.py --server <coop_server.exe> --port N [--lan ADDRESS:PORT] [--seed ID]
    (the join password in the environment variable COOP_PW, never on the command line)

Nothing of the game is in the invite or this window's output.
"""
import argparse
import os
import subprocess
import sys
import threading

TAG = "WWCOOP2"
INVITE_FILE = "invite.txt"
# (the server's own lines about Join.bat, Squadala!'s kit: this window says it the launcher's way instead)
HIDDEN = ("coop_server: invite code: ", "coop_server: invite: share the invite code", "coop_server: invite: if a friend's")


def invite_line(code, lan, password, seed):
    return " ".join((TAG, code or "-", lan or "-", password, seed or "-"))


def write_invite(folder, code, why):
    """coop\\invite.txt: `code=<the server's invite code, or empty>` and `why=<why there is none>`; the launcher makes the
    invite from it with the seed chosen at that moment"""
    path = os.path.join(folder, INVITE_FILE)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("code=%s\nwhy=%s\n" % (code or "", why or ""))
    os.replace(tmp, path)


def remove_invite(folder):
    try:
        os.remove(os.path.join(folder, INVITE_FILE))
    except OSError:
        pass


def say(*lines):
    for ln in lines:
        print(ln, flush=True)


def tie_to_window(server):
    """Windows: the server ends with this window however it ends (closed, killed): a job object that closes its programs
    when its last handle goes, the window's. A server left behind would hold the port and the router's forward"""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.OpenProcess.restype = wintypes.HANDLE
        job = k.CreateJobObjectW(None, None)

        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wintypes.DWORD), ("c", ctypes.c_size_t),
                        ("d", ctypes.c_size_t), ("e", wintypes.DWORD), ("f", ctypes.c_size_t), ("g", wintypes.DWORD), ("h", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("Io", ctypes.c_uint64 * 6), ("i", ctypes.c_size_t), ("j", ctypes.c_size_t),
                        ("k", ctypes.c_size_t), ("l", ctypes.c_size_t)]

        info = Extended()
        info.Basic.LimitFlags = 0x2000   # (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
        if not job or not k.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
            return None
        proc = k.OpenProcess(0x0101, False, server.pid)   # (PROCESS_SET_QUOTA | PROCESS_TERMINATE)
        if not proc or not k.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(proc)):
            return None
        k.CloseHandle(wintypes.HANDLE(proc))
        return job   # (kept open for the window's life)
    except (OSError, AttributeError, ValueError):
        return None


def forward_typing(server):
    """what is typed or pasted here (an answer code) goes to the server"""
    try:
        for line in sys.stdin:
            if server.poll() is not None:
                return
            server.stdin.write(line.encode("utf-8", "replace"))
            server.stdin.flush()
    except (OSError, ValueError):
        pass


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--server", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--lan", default="")
    p.add_argument("--seed", default="")
    p.add_argument("--no-upnp", action="store_true")
    p.add_argument("--stun", action="append", default=[])   # (tests: a STUN server of their own)
    a = p.parse_args()
    password = os.environ.get("COOP_PW", "")
    if not password:
        raise SystemExit("coop_host: no join password (COOP_PW)")
    folder = os.path.dirname(os.path.abspath(a.server))
    if os.name == "nt":
        os.system("title Willow Woods co-op server (keep this window open while you play)")
    remove_invite(folder)
    args = [a.server, "--port", str(a.port), "--password-env", "COOP_PW", "--invite"] + ([] if a.no_upnp else ["--upnp"])
    for s in a.stun:
        args += ["--stun", s]
    say("Willow Woods co-op server: keep this window open while you play. Closing it ends the co-op session.", "")
    server = subprocess.Popen(args, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    job = tie_to_window(server)  # noqa: F841 (held: its handle closing ends the server)
    threading.Thread(target=forward_typing, args=(server,), daemon=True).start()
    told = False
    try:
        for raw in server.stdout:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line.startswith("coop_server: invite code: "):
                code = line.split(": ", 2)[2].strip()
                write_invite(folder, code, "")
                say("", "Your invite (the launcher's Copy invite copies it too):", "",
                    "    " + invite_line(code, a.lan, password, a.seed), "",
                    "Send it to your players in a private message: it holds your internet address and the join password.",
                    "It works from anywhere, and for players in your home too. It stops working when this window closes.",
                    "If a player's game shows an ANSWER CODE, they send it to you: paste it here (right-click) and press Enter.", "")
                told = True
                continue
            if line.startswith("coop_server: invite: no invite code") and not told:
                write_invite(folder, "", line.split(": ", 2)[-1])
                say(line, "", "No internet invite this time: only players in your home (or on a VPN with you) can join.",
                    "The launcher's Copy invite gives them your home-network invite.", "")
                told = True
                continue
            if line.startswith(HIDDEN):
                continue
            say(line)
    except KeyboardInterrupt:
        pass
    finally:
        remove_invite(folder)
        if server.poll() is None:
            server.terminate()
        server.wait()
    return server.returncode


if __name__ == "__main__":
    sys.exit(main())
