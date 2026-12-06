"""The builder app reads make_game.py's output as UTF-8 (builder/HookshotBuilder: every process whose output it reads sets
StandardOutputEncoding to UTF-8).

make_game.py writes UTF-8 (PYTHONIOENCODING=utf-8). Runner.cs read it as Windows' code page, so a folder with an accented
letter (a player's user folder such as C:\\Users\\José, or a game folder they named) came back garbled: "F:\\RC TÃ©st" in
the window, and the @@done line's folder, which the desktop and Start shortcuts and the Open button use, named a folder
that doesn't exist. Found by the release candidate's fresh-player build, 2026-12-05.

A source check (the builder is a .NET 8 app this check does not build): each `new ProcessStartInfo` block that redirects
standard output names StandardOutputEncoding = ...UTF8, and one that redirects standard error, StandardErrorEncoding.

python -I -B tests/test_builder_utf8_output.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from srccut import block  # noqa: E402


def main():
    bad, seen = [], 0
    for cs in sorted((ROOT / "builder" / "HookshotBuilder").glob("*.cs")):
        text = cs.read_text(encoding="utf-8-sig")
        for m in re.finditer(r"new ProcessStartInfo\([^)]*\)\s*\{", text):
            body = block(text[m.start():], m.group(0), where=cs.name, unique=False)
            if "RedirectStandardOutput = true" in body:
                seen += 1
                if not re.search(r"StandardOutputEncoding = (System\.Text\.)?Encoding\.UTF8", body):
                    bad.append("%s:%d reads a process's output without StandardOutputEncoding = UTF8"
                               % (cs.name, text.count("\n", 0, m.start()) + 1))
            if "RedirectStandardError = true" in body and not re.search(r"StandardErrorEncoding = (System\.Text\.)?Encoding\.UTF8", body):
                bad.append("%s:%d reads a process's errors without StandardErrorEncoding = UTF8" % (cs.name, text.count("\n", 0, m.start()) + 1))
    if seen < 2:
        bad.append("found %d processes whose output the builder reads (Runner.cs, MainWindow.xaml.cs): the check no longer sees them" % seen)
    for b in bad:
        print("FAIL: " + b)
    if bad:
        return 1
    print("PASS: the builder reads its processes' output as UTF-8 (%d of them)" % seen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
