"""The launcher's Co-op page (Launcher.cs CoopSetup, asked 2026-12-05): the invite a host copies and a guest pastes, the
coop.ini that Play writes from the page (the co-op module, Squadala!'s hookshot_coop.dll by daurosk and contributors,
GPL-3.0, https://github.com/daurosk/oot-remake-multiplayer, reads it: coop_settings.cpp), and scripts/coop_install.py
putting the puppet tool and the server where the page looks for them. No game is involved."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))   # (python -I leaves the check's own folder off the path)
from srccut import block  # noqa: E402

ROOT = HERE.parent
failed = []


def check(ok, why):
    if not ok:
        failed.append(why)


def main():
    src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8")
    play = block(src, "    void OnPlay(bool masterQuest) {")
    # (the order at Play: coop.ini and the puppet pack, then the co-op step that merges the pack's rows, then the server)
    at = [play.find(x) for x in ("CoopBeforePlay()", "RunCoop()", "CoopStartServer()", "Process.Start(psi)")]
    check(-1 not in at and at == sorted(at), "Play does not write coop.ini and the puppet pack before the co-op step, and start the server before the game")
    server = block(src, "    bool CoopStartServer() {")
    check('psi.EnvironmentVariables["COOP_PW"]' in server and "--password-env COOP_PW" in server and "HostPassword +" not in server.split("ProcessStartInfo(")[1].split(")")[0],
          "the host's join password is not handed to the server in its environment (or is on its command line)")
    check('if (CoopHere) {   // (Willow Woods co-op: before More)' in src, "the Co-op tab is not there only with the co-op module")

    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # (scripts/coop_install.py: the puppet tool mirrored into coop/puppet_pack, the server into coop/)
        kit, game = tmp / "puppet_pack", tmp / "game"
        (kit / "sub").mkdir(parents=True)
        (kit / "build.py").write_text("print('x')\n", encoding="utf-8")
        (kit / "sub" / "part.py").write_text("x = 1\n", encoding="utf-8")
        (tmp / "coop_server.exe").write_bytes(b"MZ")
        (game / "rando").mkdir(parents=True)
        (game / "coop" / "puppet_pack").mkdir(parents=True)
        (game / "coop" / "puppet_pack" / "gone.py").write_text("old\n", encoding="utf-8")
        run = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "coop_install.py"), str(game), "--puppet-pack", str(kit),
                              "--server", str(tmp / "coop_server.exe")], capture_output=True, text=True)
        check(run.returncode == 0, "coop_install.py --puppet-pack failed:\n" + run.stdout + run.stderr)
        check((game / "coop" / "puppet_pack" / "build.py").is_file() and (game / "coop" / "puppet_pack" / "sub" / "part.py").is_file()
              and (game / "coop" / "coop_server.exe").is_file(), "coop_install.py did not put the puppet tool or the server where the launcher looks")
        check(not (game / "coop" / "puppet_pack" / "gone.py").exists(), "coop_install.py left an older tool's file in coop/puppet_pack")

        if os.name != "nt" or not csc.is_file():
            print("PASS: the Co-op page (the source and coop_install.py only: no .NET Framework compiler here)" if not failed else "")
        else:
            exe = tmp / "launcher_test.exe"
            built = subprocess.run([str(csc), "/nologo", "/target:winexe", "/out:" + str(exe), "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                                    "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", "/r:Microsoft.VisualBasic.dll",
                                    "/r:System.Core.dll", str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs")],
                                   capture_output=True, text=True)
            check(built.returncode == 0, "the launcher does not compile:\n" + built.stdout + built.stderr)

            def invite(text):
                return subprocess.run([str(exe), "--coop-invite", text], capture_output=True, text=True).stdout.strip()

            check(invite("WWCOOP1 192.168.0.157:27570 abcdefghjkmn 0123456789ABCDE") == "192.168.0.157:27570|abcdefghjkmn|0123456789ABCDE",
                  "an invite is not read back as it was made")
            check(invite("hey, join us:\nWWCOOP1 192.168.0.157:27570 pw -\nthanks") == "192.168.0.157:27570|pw|",
                  "an invite inside a chat message, or one without a seed, is not read")
            check(invite("WWCOOP1 192.168.0.157 pw -").startswith("bad:"), "an invite whose address has no port is taken")
            check(invite("WWCOOP1 192.168.0.157:27570").startswith("bad:"), "an invite cut short is taken")
            check(invite("0123456789ABCDE").startswith("bad:"), "a seed ID alone is taken as an invite")

            # (coop.ini from the page: Join's server and password, the name; the module's own lines kept; Off: no server)
            g2 = tmp / "game2"
            (g2 / "coop").mkdir(parents=True)
            (g2 / "coop.ini").write_text("server = 1.2.3.4:1\nname = Old\npassword = old\nclient_id = abc\nlook_tunic = red\n", encoding="utf-8")
            (g2 / "coop" / "launcher.ini").write_text("mode=join\njoin_server=192.168.0.157:27570\njoin_password=pw1\nhost_password=hp\nport=27570\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(ini[:3] == ["server = 192.168.0.157:27570", "password = pw1", "name = Old"] and "client_id = abc" in ini and "look_tunic = red" in ini
                  and sum(1 for x in ini if x.startswith("server")) == 1, "Join's coop.ini is not the page's: %r" % ini)
            (g2 / "coop" / "launcher.ini").write_text("mode=host\nhost_password=hp\nport=27571\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(ini[:2] == ["server = 127.0.0.1:27571", "password = hp"], "Host's coop.ini does not join this PC's own server: %r" % ini)
            (g2 / "coop" / "launcher.ini").write_text("mode=off\nhost_password=hp\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(not any(x.startswith(("server", "password")) for x in ini) and "name = Old" in ini, "Off's coop.ini still names a server: %r" % ini)
    if failed:
        for f in failed:
            print("FAIL: " + f)
        return 1
    print("PASS: the Co-op page's invite, coop.ini and tools")
    return 0


if __name__ == "__main__":
    sys.exit(main())
