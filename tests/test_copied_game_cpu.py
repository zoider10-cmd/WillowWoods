"""A game folder copied to a PC with another CPU says so before Play, instead of crashing as it starts.

The game is built for the CPU of the PC that builds it (nx2/build.py: -march=native, issue 182; x86-64-v3 when clang can't
say). Copied to a PC whose CPU lacks one of those instructions (a friend's PC, the disk moved to a new PC), it stopped at
its first such instruction with no word of why (found in the v0.1.14 release check, 2026-12-05).

Checked here:
- nx2/host_cpu.py write_cpu_record writes the note (built_for=, cpu=) the launcher reads; build.py writes it beside each game
  it links and make_game.py places it beside the game (source).
- launcher/Launcher.cs LauncherForm.CopiedGame, compiled with the .NET Framework's own compiler (as launcher/build.ps1 does)
  and asked about made-up game folders: the same CPU or no note: nothing said; another CPU for a native build, or no AVX2
  for an x86-64-v3 build: a question. OnPlay asks it before the game starts (source). Elsewhere only the Python half runs.
- builder/setup/setup.c copied_game, cut out and compiled with a C compiler: the same answers, for the folder's own
  hookshot.exe when no builder on the PC starts the launcher; its start of the game asks copied_game_ok first (source).

python -I -B tests/test_copied_game_cpu.py"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nx2"))
sys.path.insert(0, str(ROOT / "tests"))
import host_cpu  # noqa: E402
from srccut import block  # noqa: E402

SETUP_PROGRAM = r'''
#include <stdio.h>
#include <string.h>
#include <strings.h>
#define _stricmp strcasecmp
@CUT@
static int bad;
static void want(const char *what, const char *note, const char *here, int avx2, int asks) {
    char n[2048], built[256];
    snprintf(n, sizeof n, "%s", note);
    int got = copied_game(n, here, avx2, built, sizeof built);
    printf("%s %s\n", got == asks ? "RIGHT" : "WRONG", what);
    bad += got != asks;
}
int main(void) {
    const char *native = "built_for=native\ncpu=AMD Ryzen 7 9800X3D 8-Core Processor\nnative=znver5_znver5_0123456789\n";
    want("built here", native, "AMD Ryzen 7 9800X3D 8-Core Processor", 1, 0);
    want("built here, Windows' name padded", native, "  AMD Ryzen 7 9800X3D   8-Core Processor  ", 1, 0);
    want("another CPU", native, "Intel(R) Core(TM) i5-8400 CPU @ 2.80GHz", 1, 1);
    want("this CPU's name unknown", native, "", 1, 0);
    want("Windows line ends", "built_for=native\r\ncpu=AMD Ryzen 7 9800X3D 8-Core Processor\r\n", "Intel(R) Core(TM) i5-8400", 1, 1);
    want("x86-64-v3 with AVX2", "built_for=x86-64-v3\ncpu=x\n", "y", 1, 0);
    want("x86-64-v3 without AVX2", "built_for=x86-64-v3\ncpu=x\n", "y", 0, 1);
    want("x86-64-v2", "built_for=x86-64-v2\ncpu=x\n", "y", 0, 0);
    want("an empty note", "", "y", 0, 0);
    puts(bad ? "WRONG" : "ALL RIGHT");
    return bad != 0;
}
'''


def setup_half(cc, tmp):
    """setup.c's copied_game, cut out and run; None when no C compiler"""
    src = (ROOT / "builder" / "setup" / "setup.c").read_text(encoding="utf-8")
    start = src.find("static int copied_game_ok(const wchar_t *folder) {")
    check(start >= 0 and "copied_game_ok(self)" in src[src.find("(no builder installed on this PC"):][:400],
          "the folder's hookshot.exe starts the game without asking copied_game_ok")
    cut = block(src, "static void cpu_squeeze(char *s) {", where="builder/setup/setup.c") + "\n" + \
        block(src, "static int copied_game(char *note,", where="builder/setup/setup.c")
    c, exe = Path(tmp) / "setup_cut.c", Path(tmp) / ("setup_cut" + (".exe" if os.name == "nt" else ""))
    c.write_text(SETUP_PROGRAM.replace("@CUT@", cut), encoding="utf-8")
    built = None   # (the one asked for, then clang, then llvm-mingw's beside the checkout: run_all finds no C compiler on a PC with only that)
    for one in (cc, "clang", str(ROOT / "llvm-mingw" / "bin" / "clang.exe")):
        try:
            built = subprocess.run([one, "-std=c11", "-D_DEFAULT_SOURCE", "-Wall", "-Werror", "-o", str(exe), str(c)], capture_output=True, text=True)
            break
        except OSError:
            continue
    if built is None:
        return None
    check(built.returncode == 0, "setup.c's copied_game doesn't compile:\n" + built.stdout + built.stderr)
    ran = subprocess.run([str(exe)], capture_output=True, text=True)
    print(ran.stdout.strip())
    check(ran.returncode == 0 and "ALL RIGHT" in ran.stdout, "setup.c's question about a copied game")
    return True


PROGRAM = r'''
using System;
using System.IO;
static class CopiedCheck {
    static int bad;
    static void Want(string what, string got, bool asks) {
        if ((got != null) == asks) Console.WriteLine("RIGHT " + what);
        else { Console.WriteLine("WRONG " + what + ": " + (got ?? "(nothing said)")); bad++; }
    }
    static int Main(string[] a) {
        string games = a[0];
        string mine = "AMD Ryzen 7 9800X3D 8-Core Processor", other = "Intel(R) Core(TM) i5-8400 CPU @ 2.80GHz";
        Want("built here (bin\\)", LauncherForm.CopiedGame(Path.Combine(games, "native_bin"), mine, true), false);
        Want("built here, Windows' name with extra spaces", LauncherForm.CopiedGame(Path.Combine(games, "native_bin"), "AMD Ryzen 7 9800X3D 8-Core Processor   ", true), false);
        Want("built on another CPU (bin\\)", LauncherForm.CopiedGame(Path.Combine(games, "native_bin"), other, true), true);
        Want("built on another CPU (a folder without bin\\)", LauncherForm.CopiedGame(Path.Combine(games, "native_top"), other, true), true);
        Want("this CPU's name unknown: nothing said", LauncherForm.CopiedGame(Path.Combine(games, "native_bin"), "", true), false);
        Want("built before the note", LauncherForm.CopiedGame(Path.Combine(games, "no_note"), other, true), false);
        Want("x86-64-v3, this CPU has AVX2", LauncherForm.CopiedGame(Path.Combine(games, "v3"), other, true), false);
        Want("x86-64-v3, this CPU has no AVX2", LauncherForm.CopiedGame(Path.Combine(games, "v3"), other, false), true);
        Want("x86-64-v2 runs anywhere this launcher does", LauncherForm.CopiedGame(Path.Combine(games, "v2"), other, false), false);
        string said = LauncherForm.CopiedGame(Path.Combine(games, "native_bin"), other, true);
        Want("it names both CPUs and the Builder", said != null && said.Contains(mine) && said.Contains(other) && said.Contains("Builder") ? said : null, true);
        Console.WriteLine(bad == 0 ? "ALL RIGHT" : "WRONG");
        return bad == 0 ? 0 : 1;
    }
}
'''


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def notes(games):
    """Made-up game folders, their notes written by the build's own write_cpu_record"""
    mine = "AMD Ryzen 7 9800X3D 8-Core Processor"
    for name, sub, march, native in (("native_bin", "bin", "native", "znver5_znver5_0123456789"), ("native_top", "", "native", "znver5_znver5_0123456789"),
                                     ("v3", "bin", "x86-64-v3", None), ("v2", "bin", "x86-64-v2", None)):
        d = games / name / sub
        d.mkdir(parents=True)
        host_cpu.write_cpu_record(str(d), march, native, name=mine)
    (games / "no_note" / "bin").mkdir(parents=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        if setup_half(args.cc, tmp) is None:
            print("(setup.c's half not run: no C compiler %s)" % args.cc)
        games = Path(tmp) / "games"
        notes(games)
        text = (games / "native_bin" / "bin" / host_cpu.CPU_RECORD).read_text(encoding="utf-8")
        check(text.startswith("built_for=native\ncpu=AMD Ryzen 7 9800X3D 8-Core Processor\n"), "the note reads %r" % text)
        check(host_cpu.CPU_RECORD == "hookshot_cpu.txt", "the note's name is not the launcher's hookshot_cpu.txt")
        check(isinstance(host_cpu.cpu_name(), str) and "  " not in host_cpu.cpu_name(), "cpu_name() keeps doubled spaces")

        build = (ROOT / "nx2" / "build.py").read_text(encoding="utf-8")
        check(len(re.findall(r"write_cpu_record\(out, MARCH, _native\)", build)) == 2,
              "nx2/build.py doesn't write the note beside both games it links (Windows, Linux)")
        make = (ROOT / "nx2" / "make_game.py").read_text(encoding="utf-8")
        check(re.search(r"staged\.append\(\(os\.path\.join\(built, CPU_RECORD\), os\.path\.join\(game_dir, CPU_RECORD\)\)\)", make),
              "nx2/make_game.py doesn't place the note beside the game")
        src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
        play = block(src, "void OnPlay(bool masterQuest) {", where="launcher/Launcher.cs")
        asked, started = play.find("CopiedGame(dir, ThisCpu(), HasAvx2())"), play.find("Process.Start(psi)")
        check(0 <= asked < started, "OnPlay doesn't ask CopiedGame before the game starts")

        csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
        if os.name != "nt" or not csc.is_file():
            print("PASS: the build's note of its CPU (the launcher's half needs the .NET Framework compiler: not here)")
            return 0
        prog, exe = Path(tmp) / "CopiedCheck.cs", Path(tmp) / "CopiedCheck.exe"
        prog.write_text(PROGRAM, encoding="utf-8")
        built = subprocess.run([str(csc), "/nologo", "/target:exe", "/main:CopiedCheck", "/out:" + str(exe), "/r:System.Windows.Forms.dll",
                                "/r:System.Drawing.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                                "/r:Microsoft.VisualBasic.dll", "/r:System.Core.dll",
                                str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs"), str(prog)],
                               capture_output=True, text=True)
        check(built.returncode == 0, "the check doesn't compile with the launcher:\n%s%s" % (built.stdout, built.stderr))
        ran = subprocess.run([str(exe), str(games)], capture_output=True, text=True)
        print(ran.stdout.strip())
        check(ran.returncode == 0 and "ALL RIGHT" in ran.stdout, "the launcher's question about a copied game " + ran.stderr)
    print("PASS: a game folder on another CPU than it was built for asks before Play; the same CPU, or no note, plays as before")
    return 0


if __name__ == "__main__":
    sys.exit(main())
