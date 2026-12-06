"""The launcher runs its Python tools (the seed tool at Play, Archipelago's Set up, co-op's puppet pack) in UTF-8:
`-X utf8` on their command line, and their output and errors read as UTF-8.

Started with -I, Python ignores PYTHONIOENCODING, and its output into a pipe takes Windows' ANSI code page (cp1252 on a
Western Windows). A tool that printed a path with a letter that code page lacks - a game folder under C:\\Users\\Łukasz,
or any Cyrillic, Chinese or Japanese user name - stopped with a UnicodeEncodeError after its work: Archipelago's files
were made, then "the files could not be made" (exit 1). Found by the v0.1.14 candidate's test from F:\\Łódź テスト,
2026-12-05. -X utf8 is read even under -I.

A source check of launcher/Launcher.cs's ProcessStartInfo blocks that start `python` (the launcher is a .NET Framework
app this check doesn't build), and a run of this Python showing -X utf8 holds under -I.

python -I -B tests/test_launcher_python_utf8.py"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    text = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
    bad, seen = [], 0
    for m in re.finditer(r"new ProcessStartInfo\(python,\s*\"([^\"]*)", text):
        seen += 1
        line = text.count("\n", 0, m.start()) + 1
        body = text[m.start():text.find("};", m.start())]
        if not m.group(1).startswith("-I -X utf8 "):
            bad.append("Launcher.cs:%d starts Python without -X utf8 (its arguments begin %r)" % (line, m.group(1)[:20]))
        if "RedirectStandardOutput = true" in body and not re.search(r"StandardOutputEncoding = (System\.Text\.)?Encoding\.UTF8", body):
            bad.append("Launcher.cs:%d reads a Python tool's output without StandardOutputEncoding = UTF8" % line)
        if "RedirectStandardError = true" in body and not re.search(r"StandardErrorEncoding = (System\.Text\.)?Encoding\.UTF8", body):
            bad.append("Launcher.cs:%d reads a Python tool's errors without StandardErrorEncoding = UTF8" % line)
    if seen < 3:
        bad.append("found %d Python tools the launcher starts (seed tool, Archipelago, co-op puppets): the check no longer sees them" % seen)
    # (what the fix leans on: -X utf8 under -I makes a pipe's output UTF-8, whatever the PC's code page)
    out = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", "print('F:\\\\\\u0141\\u00f3d\\u017a \\u30c6\\u30b9\\u30c8')"],
                         capture_output=True)
    if out.returncode != 0 or out.stdout.decode("utf-8").strip() != "F:\\\u0141\u00f3d\u017a \u30c6\u30b9\u30c8":
        bad.append("python -I -X utf8 did not print a path with Ł and テ as UTF-8: %r %r" % (out.stdout, out.stderr[-300:]))
    for b in bad:
        print("FAIL: " + b)
    if bad:
        return 1
    print("PASS: the launcher's %d Python tools run and are read in UTF-8" % seen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
