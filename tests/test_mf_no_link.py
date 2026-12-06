"""The game does not link mfplat.dll: host/mf_av1.c (the AV1 movies' Media Foundation fallback) loads it when a movie
first needs it, and a PC without it (Windows' N and KN editions without the Media Feature Pack) starts the game and has
no Media Foundation decoder, the movies left to dav1d.

Before, hookshot.exe imported MFPlat.DLL (nx2/build.py linked -lmfplat; mf_av1.c called MFStartup, MFTEnumEx,
MFCreateMediaType, MFCreateSample and MFCreateMemoryBuffer by name): on such a PC Windows refused to start the game
("MFPlat.DLL was not found") before anything of it ran. Found by the release audit, 2026-12-05.

Checked: nx2/build.py's link has no -lmfplat; and with a compiler for Windows (clang on Windows, or
HOOKSHOT_MINGW=<llvm-mingw> elsewhere), host/mf_av1.c is linked into a small program WITHOUT mfplat (a name it still
calls directly is an undefined symbol), its imports read for MFPlat.DLL, and, on Windows, run with HOS_MF_MISSING=1 (as
if mfplat.dll were missing): it must say so and open no decoder, not crash.

python -I -B tests/test_mf_no_link.py [--cc <llvm-mingw>/bin/x86_64-w64-mingw32-clang]"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MAIN = r'''#include <stdio.h>
#include <stdarg.h>
void hos_log(const char *f, ...) { va_list a; va_start(a, f); vprintf(f, a); va_end(a); printf("\n"); }
void *mf_av1_open(int w, int h);
int main(void) {
    void *m = mf_av1_open(1920, 1080);
    printf("open: %s\n", m ? "a decoder" : "none");
    return 0;
}
'''


def windows_cc(given):
    if given:
        return given
    if os.name == "nt":
        return shutil.which("clang")
    mingw = os.environ.get("HOOKSHOT_MINGW", "")
    cc = os.path.join(mingw, "bin", "x86_64-w64-mingw32-clang")
    return cc if mingw and os.path.exists(cc) else None


def fail(why):
    print("FAIL: " + why, file=sys.stderr)
    return 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", help="a C compiler for Windows")
    a = p.parse_args()
    build = (ROOT / "nx2" / "build.py").read_text(encoding="utf-8")
    if re.search(r'"-lmfplat"', build):
        return fail("nx2/build.py links -lmfplat: the game would not start on a PC without mfplat.dll (Windows N editions)")
    cc = windows_cc(a.cc)
    if not cc:
        print("PASS: no -lmfplat in the game's link (SKIP the link: no compiler for Windows here)")
        return 0
    target = [] if os.name == "nt" or "mingw32" in os.path.basename(cc) else ["--target=x86_64-w64-mingw32"]
    with tempfile.TemporaryDirectory(prefix="mf-") as tmp:
        t = Path(tmp)
        for made in ("a64_suyu.h", "a64_fpx.h"):   # (made by the lift in a build; mf_av1.c uses nothing of them)
            (t / made).write_text("", encoding="utf-8")
        (t / "main.c").write_text(MAIN, encoding="utf-8")
        exe = t / "mf.exe"
        r = subprocess.run([cc] + target + ["-O1", "-I", str(ROOT / "host"), "-I", str(ROOT / "gpu" / "vk" / "compat"),
                            "-I", str(ROOT / "third_party" / "a64-kit" / "rt"), "-I", tmp, str(ROOT / "host" / "mf_av1.c"),
                            str(t / "main.c"), "-o", str(exe), "-lmfuuid", "-lstrmiids", "-lole32", "-lshell32", "-luser32"],
                           capture_output=True, text=True)
        if r.returncode:
            print(r.stdout + r.stderr, end="", file=sys.stderr)
            return fail("host/mf_av1.c does not link without mfplat (a Media Foundation function called by name, not loaded)")
        objdump = shutil.which("llvm-objdump", path=str(Path(cc).parent)) or shutil.which("llvm-objdump")
        if objdump:
            imports = subprocess.run([objdump, "-p", str(exe)], capture_output=True, text=True).stdout
            if re.search(r"DLL Name: mfplat", imports, re.I):
                return fail("the program imports MFPlat.DLL")
        if os.name == "nt":
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60, env=dict(os.environ, HOS_MF_MISSING="1"))
            if ran.returncode or "open: none" not in ran.stdout or "no mfplat.dll" not in ran.stdout:
                return fail("without mfplat.dll the decoder's start did not say so and open none:\n" + ran.stdout + ran.stderr)
    print("PASS: the game links no mfplat.dll; host/mf_av1.c loads it when a movie needs it, and does without it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
