"""Every third_party folder that a Linux build's sources include by a relative path ("../third_party/<name>/...") is copied
into the AppImage by scripts/linux/appimage.sh.

2026-12-05, the v0.1.14 release check: host/rumble_renhdrum.c (RenHDrum's HD haptics, compiled on Linux as every host/*.c
is) includes "../third_party/renhdrum/include/renhdrum.h", and appimage.sh copied no third_party/renhdrum: every player's
build from the next AppImage would have stopped at "renhdrum.h file not found". tests/test_appimage_source_headers.py and
test_appimage_include_paths.py would have found it, but they run on Linux alone (bash, the build's -I folders), and the
AppImage's code is written on Windows. This one reads the text, and runs everywhere.

python -I -B tests/test_appimage_third_party_paths.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = re.compile(r'^\s*#\s*include\s*"((?:\.\./)+third_party/([^/"]+)/[^"]+)"', re.MULTILINE)
# (third_party folders of Windows builds alone, as test_appimage_include_paths.py's WINDOWS)
WINDOWS = {"sdl2", "xess"}
# (the folders the Linux build compiles: nx2/build.py's host/, host/posix/ and the Vulkan back end, which appimage.sh copies)
SOURCES = ("host", "host/posix", "gpu/vk", "gpu/compat")


def copied(script):
    """The third_party folders appimage.sh copies: a cp line naming third_party/<name> (whole, or its files)"""
    names = set()
    for line in script.splitlines():
        if re.match(r"\s*cp\b", line):
            names |= set(re.findall(r"(?<![\w$/])third_party/([A-Za-z0-9_.-]+)", line))
    return names


def main():
    script = (ROOT / "scripts" / "linux" / "appimage.sh").read_text(encoding="utf-8")
    have = copied(script)
    bad, seen = [], 0
    for folder in SOURCES:
        for src in sorted((ROOT / folder).glob("*")):
            if src.suffix not in (".c", ".cpp", ".h", ".hpp", ".inl"):
                continue
            for m in INCLUDE.finditer(src.read_text(encoding="utf-8", errors="replace")):
                seen += 1
                name = m.group(2)
                if name in WINDOWS or name in have:
                    continue
                bad.append("%s includes %s, and scripts/linux/appimage.sh copies no third_party/%s: a Linux player's build "
                           "stops at 'file not found'" % (src.relative_to(ROOT).as_posix(), m.group(1), name))
    if seen == 0:
        bad.append("no relative third_party include found: the check no longer sees them")
    for b in sorted(set(bad)):
        print("FAIL: " + b)
    if bad:
        return 1
    print("PASS: the AppImage carries every third_party folder the Linux build includes by a relative path (%d includes)" % seen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
