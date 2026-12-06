"""The launcher's tools (the seed tool, cosmetics, Archipelago's Set up, co-op's puppet tool) run on the builder's own Python
first (launcher/Launcher.cs: LauncherForm.Pythons), then the PC's python and py, and Windows' Store shortcut for python
(it starts, says to install Python from the Store, exits 9009) is passed over, not taken as the tool's answer.

Before this, every tool ran on the PC's own Python: a player who never installed Python (with the zstandard package, and
numpy for co-op's puppet tool) got "Python was not found" or "the zstandard package is missing", and no seed; and on a
PC whose "python" is the Store shortcut, the py launcher was never tried. The builder's tools\\python has every package.

On Windows the launcher is compiled with the .NET Framework's own compiler (as launcher/build.ps1 does) with a small
program that asks LauncherForm.Pythons about made-up builder folders. Elsewhere only the source is read.

python -I -B tests/test_launcher_python.py"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from srccut import block  # noqa: E402

PROGRAM = r'''
using System;
using System.IO;
static class PythonsCheck {
    static int bad;
    static void Want(string what, string got, string want) {
        if (got == want) Console.WriteLine("RIGHT " + what);
        else { Console.WriteLine("WRONG " + what + ": " + got + ", wanted " + want); bad++; }
    }
    static int Main(string[] a) {
        string root = a[0];
        string builder = Path.Combine(root, "HookshotBuilder", "HookshotBuilder.exe");
        string py = Path.Combine(root, "HookshotBuilder", "tools", "python", "python.exe");
        Directory.CreateDirectory(Path.GetDirectoryName(py));
        File.WriteAllText(builder, "x"); File.WriteAllText(py, "x");
        Want("the builder's Python first", string.Join("|", LauncherForm.Pythons(builder)), py + "|python|py");
        Want("no builder named: the PC's", string.Join("|", LauncherForm.Pythons("")), "python|py");
        Want("null: the PC's", string.Join("|", LauncherForm.Pythons(null)), "python|py");
        Want("a builder folder deleted since: the PC's", string.Join("|", LauncherForm.Pythons(Path.Combine(root, "gone", "HookshotBuilder.exe"))), "python|py");
        File.Delete(py);
        Want("a builder without its Python: the PC's", string.Join("|", LauncherForm.Pythons(builder)), "python|py");
        Console.WriteLine(bad == 0 ? "ALL RIGHT" : "WRONG");
        return bad == 0 ? 0 : 1;
    }
}
'''


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
    # (every tool's Python loop: the list, and the Store shortcut passed over before its exit is taken as the answer)
    check('new[] { "python", "py" }' not in src, "a tool still runs only on the PC's own python and py, not the builder's Python")
    loops = [m.start() for m in re.finditer(r"foreach \(string python in Pythons\(\)\) \{", src)]
    check(len(loops) >= 3, "fewer than the three tools' loops (seed tool, Archipelago's Set up, co-op's puppet tool) use Pythons(): %d" % len(loops))
    for at in loops:
        body = block(src[at:], "foreach (string python in Pythons())", where="launcher/Launcher.cs", unique=False)
        stub, took = body.find("p.ExitCode == StorePython"), body.find("break;")
        check(0 <= stub < took, "a tool's loop takes Windows' Store shortcut's exit as its answer (no StorePython test before its break), at %d" % at)
    check(re.search(r"const int StorePython = 9009;", src), "StorePython is not the Store shortcut's exit code, 9009")
    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    if os.name != "nt" or not csc.is_file():
        print("PASS: the launcher's tools' Python (the source only: no .NET Framework compiler here)")
        return
    with tempfile.TemporaryDirectory() as tmp:
        prog, exe = Path(tmp) / "PythonsCheck.cs", Path(tmp) / "PythonsCheck.exe"
        prog.write_text(PROGRAM, encoding="utf-8")
        built = subprocess.run([str(csc), "/nologo", "/target:exe", "/main:PythonsCheck", "/out:" + str(exe), "/r:System.Windows.Forms.dll",
                                "/r:System.Drawing.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                                "/r:Microsoft.VisualBasic.dll", "/r:System.Core.dll",
                                str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs"), str(prog)], capture_output=True, text=True)
        check(built.returncode == 0, "the check doesn't compile with the launcher:\n%s%s" % (built.stdout, built.stderr))
        files = Path(tmp) / "files"
        files.mkdir()
        ran = subprocess.run([str(exe), str(files)], capture_output=True, text=True)
        check(ran.returncode == 0 and "ALL RIGHT" in ran.stdout, ran.stdout + ran.stderr)
    print("PASS: the launcher's tools run on the builder's Python first, and pass over Windows' Store shortcut")


if __name__ == "__main__":
    main()
