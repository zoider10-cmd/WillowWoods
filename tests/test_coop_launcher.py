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
    check(server.count("--upnp") == 1 and "--invite" in server and "CoopSetup.HostWindow(dir)" in server,
          "the host's server is not started for the internet (its window, UPnP and the invite code)")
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

            check(invite("WWCOOP1 192.168.0.157:27570 abcdefghjkmn 0123456789ABCDE") == "192.168.0.157:27570|abcdefghjkmn|0123456789ABCDE|",
                  "an invite is not read back as it was made")
            check(invite("hey, join us:\nWWCOOP1 192.168.0.157:27570 pw -\nthanks") == "192.168.0.157:27570|pw||",
                  "an invite inside a chat message, or one without a seed, is not read")
            # (WWCOOP2: the server's invite code, the home address, the password, the seed; Copy invite's line read back)
            code = "CKE8Z-TAZPR-DTG7D-FQP4H-A73PN-FTGG3-DFN3V-YS4ML-PPYBR-UXFDE"
            pw = "ABCDEFGHJKLMNPQRSTUV"
            made = subprocess.run([str(exe), "--coop-make-invite", code, "192.168.0.157", "27510", pw, "0123456789ABCDE"], capture_output=True, text=True).stdout.strip()
            check(made == "WWCOOP2 %s 192.168.0.157:27510 %s 0123456789ABCDE" % (code, pw), "Copy invite's line is not the WWCOOP2 one: %r" % made)
            check(invite("join: " + made) == "192.168.0.157:27510|%s|0123456789ABCDE|%s" % (pw, code), "a WWCOOP2 invite is not read back as it was made")
            made = subprocess.run([str(exe), "--coop-make-invite", "", "-", "27510", pw, ""], capture_output=True, text=True).stdout.strip()
            check(made == "WWCOOP2 - - %s -" % pw and invite(made).startswith("bad:"), "an invite with neither a code nor an address is made or taken: %r" % made)
            check(invite("WWCOOP2 %s - %s -" % (code, pw)) == "|%s||%s" % (pw, code), "an internet-only invite (no home network) is not read")
            check(invite("WWCOOP2 - 192.168.0.157:27510 %s -" % pw) == "192.168.0.157:27510|%s||" % pw, "a home-only invite (no internet address) is not read")
            check(invite("WWCOOP2 CKE8Z-TAZPR-0OIL1 - %s -" % pw).startswith("bad:"), "an invite code with letters a code never has is taken")
            check(invite("WWCOOP2 %s 192.168.0.157:27510 %s" % (code, pw)).startswith("bad:"), "a WWCOOP2 invite cut short is taken")
            check(invite("WWCOOP1 192.168.0.157 pw -").startswith("bad:"), "an invite whose address has no port is taken")
            check(invite("WWCOOP1 192.168.0.157:27570").startswith("bad:"), "an invite cut short is taken")
            check(invite("0123456789ABCDE").startswith("bad:"), "a seed ID alone is taken as an invite")

            # (coop.ini from the page: Join's server and password, the name; the module's own lines kept; Off: no server)
            g2 = tmp / "game2"
            (g2 / "coop").mkdir(parents=True)
            (g2 / "coop.ini").write_text("server = 1.2.3.4:1\nname = Old\npassword = old\nclient_id = abc\nlook_tunic = red\n", encoding="utf-8")
            (g2 / "coop" / "launcher.ini").write_text("mode=join\njoin_server=192.168.0.157:27570\njoin_password=pw1\nhost_password=hp\nport=27570\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2), "-"], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(ini[:3] == ["server = 192.168.0.157:27570", "password = pw1", "name = Old"] and "client_id = abc" in ini and "look_tunic = red" in ini
                  and sum(1 for x in ini if x.startswith("server")) == 1, "Join's coop.ini is not the page's: %r" % ini)
            # (Join by the host's invite code: no server line; last_invite and rejoin_once, which the module joins by at the start)
            (g2 / "coop.ini").write_text("server = 1.2.3.4:1\nname = Old\nlast_invite = OLDCODE\nrejoin_once = 0\nclient_id = abc\n", encoding="utf-8")
            (g2 / "coop" / "launcher.ini").write_text("mode=join\njoin_server=192.168.0.157:27510\njoin_code=%s\njoin_password=%s\n" % (code, pw), encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2), "-"], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(ini[:3] == ["last_invite = " + code, "rejoin_once = 1", "name = Old"] and "client_id = abc" in ini
                  and not any(x.startswith(("server", "password")) for x in ini) and sum(1 for x in ini if x.startswith(("last_invite", "rejoin_once"))) == 2,
                  "Join by invite code's coop.ini is not the page's: %r" % ini)
            # (the free VPN for connections that block every way in: Copy invite adds the host's Radmin VPN or Tailscale address;
            #  a guest on the same VPN joins it straight, by a server line; one on another VPN, or none, by the code as before)
            made = subprocess.run([str(exe), "--coop-make-invite", code, "192.168.0.157", "27510", pw, "-", "26.12.34.56"], capture_output=True, text=True).stdout.strip()
            check(made == "WWCOOP2 %s 192.168.0.157:27510,26.12.34.56:27510 %s -" % (code, pw), "the host's VPN address is not in the invite: %r" % made)
            check(invite(made) == "192.168.0.157:27510,26.12.34.56:27510|%s||%s" % (pw, code), "an invite with a VPN address is not read back: %r" % invite(made))
            check(invite("WWCOOP2 %s 192.168.0.157:27510,26.12.34.56 %s -" % (code, pw)).startswith("bad:"), "a VPN address without a port is taken")

            def join_ini(servers, vpn, with_code=True):
                (g2 / "coop.ini").write_text("name = Old\nclient_id = abc\n", encoding="utf-8")
                (g2 / "coop" / "launcher.ini").write_text("mode=join\njoin_server=%s\njoin_code=%s\njoin_password=%s\n" % (servers, code if with_code else "", pw), encoding="utf-8")
                subprocess.run([str(exe), "--coop-ini", str(g2), vpn], capture_output=True, text=True)
                return (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()

            both = "192.168.0.157:27510,26.12.34.56:27510"
            ini = join_ini(both, "26.99.1.2")
            check(ini[:2] == ["server = 26.12.34.56:27510", "password = " + pw] and not any(x.startswith("last_invite") for x in ini),
                  "a guest on the host's Radmin VPN does not join its VPN address: %r" % ini)
            ini = join_ini("192.168.0.157:27510,100.101.102.103:27510", "100.64.0.9")
            check(ini[0] == "server = 100.101.102.103:27510", "a guest on the host's Tailscale does not join its Tailscale address: %r" % ini)
            ini = join_ini(both, "100.64.0.9")
            check(ini[0] == "last_invite = " + code, "a guest on another VPN than the host's is sent to the VPN address: %r" % ini)
            ini = join_ini(both, "-")
            check(ini[0] == "last_invite = " + code, "a guest on no VPN does not join by the invite code: %r" % ini)
            ini = join_ini(both, "-", with_code=False)
            check(ini[0] == "server = 192.168.0.157:27510", "a guest with no code and no VPN is not given the host's home address: %r" % ini)
            ini = join_ini(both, "26.1.1.1", with_code=False)
            check(ini[0] == "server = 26.12.34.56:27510", "a guest with no code on the host's VPN is not given its VPN address: %r" % ini)
            src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8")
            check("Radmin VPN or Tailscale, and join the same network in it" in src, "Copy invite's message does not explain the free VPN")
            (g2 / "coop" / "launcher.ini").write_text("mode=host\nhost_password=%s\nport=27571\n" % pw, encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(ini[:2] == ["server = 127.0.0.1:27571", "password = " + pw] and not any(x.startswith(("last_invite", "rejoin_once")) for x in ini),
                  "Host's coop.ini does not join this PC's own server (or keeps a join by invite code): %r" % ini)
            # (a password from before, 12 letters: made again, 20 code letters; the page's first port, 27570: Squadala!'s own)
            (g2 / "coop" / "launcher.ini").write_text("mode=host\nhost_password=hp\nport=27570\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(ini[0] == "server = 127.0.0.1:27510" and len(ini[1]) == len("password = ") + 20 and all(c in "ABCDEFGHJKLMNPQRSTUVWXYZ23456789" for c in ini[1][11:]),
                  "an old short password or the first port is kept: %r" % ini[:2])
            (g2 / "coop" / "launcher.ini").write_text("mode=off\nhost_password=hp\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            (g2 / "coop.ini").write_text("name = Old\nlast_invite = " + code + "\nrejoin_once = 1\n", encoding="utf-8")
            subprocess.run([str(exe), "--coop-ini", str(g2)], capture_output=True, text=True)
            ini = (g2 / "coop.ini").read_text(encoding="utf-8").splitlines()
            check(not any(x.startswith(("server", "password", "last_invite", "rejoin_once")) for x in ini) and "name = Old" in ini,
                  "Off's coop.ini still names a server or a host to join: %r" % ini)
    if failed:
        for f in failed:
            print("FAIL: " + f)
        return 1
    print("PASS: the Co-op page's invite, coop.ini and tools")
    return 0


if __name__ == "__main__":
    sys.exit(main())
