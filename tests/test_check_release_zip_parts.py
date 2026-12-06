"""scripts/check_release_zip.py refuses a builder package without the parts the newest features and the build need:
co-op's server window (tools/coop/coop_host.py, which the launcher's Copy invite starts), and the builder's own Python with
zstandard (the seed tool, Archipelago's Set up, co-op's table merge) and lz4 (nx2/make_game.py's ExeFS read, through
a64-kit's nso.py). Without them the launcher falls back to the PC's own Python, which most players don't have.

Found in the v0.1.14 release check, 2026-12-05: neither was checked; the package had them by luck of how it was made.
A made-up package folder (empty files, the real make_game.py for RANDO_FILES) is checked whole, then without each part.

    python -I -B tests/test_check_release_zip_parts.py"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_release_zip as C  # noqa: E402

PARTS = ["tools/coop/coop_host.py", "python/python.exe", "python/Lib/site-packages/zstandard/__init__.py",
         "python/Lib/site-packages/lz4/__init__.py"]


def package(top):
    t = os.path.join(top, *C.T.rstrip("/").split("/"))
    files = ["llvm-mingw/bin/clang.exe", "llvm-mingw/bin/clang++.exe", "llvm-mingw/bin/ld.lld.exe",
             "llvm-mingw/x86_64-w64-mingw32/lib/libkernel32.a", "third_party/renhdrum/renhdrum.dll",
             "third_party/sdl2/SDL2.dll", "third_party/sdl2/SDL3.dll", "cpm/ffmpeg/9.0.2-av1-1-windows-amd64/x.h",
             "launcher/Willow Woods Launcher.exe", "tools/coop/coop_prepare.py", "third_party/squadala/LICENSE"]
    files += ["third_party/squadala/module/" + f for f in ("hookshot_coop.dll", "coop_server.exe", "LICENSE", "source/SOURCE.md",
                                                           "puppet_pack/build.py")]
    os.makedirs(os.path.join(t, "nx2"))
    shutil.copy(ROOT / "nx2" / "make_game.py", os.path.join(t, "nx2", "make_game.py"))
    with open(os.path.join(t, "version.txt"), "w") as f:
        f.write("v0.1.14\n")
    names, read = C.names_of(top)
    files += ["tools/rando/" + r for r in C.rando_files(read)]
    for rel in files + PARTS:
        path = os.path.join(t, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").close()
    return t


def quiet(path):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = C.check(path, coop=True)
    return code, out.getvalue()


def main():
    bad = []
    with tempfile.TemporaryDirectory() as top:
        t = package(top)
        code, said = quiet(top)
        if code:
            bad.append("a whole package is refused:\n" + said)
        for part in PARTS:
            path = os.path.join(t, *part.split("/"))
            if part.endswith("/__init__.py"):   # (a package: its whole folder away)
                path = os.path.dirname(path)
            os.rename(path, path + ".away")
            code, said = quiet(top)
            os.rename(path + ".away", path)
            if code == 0:
                bad.append("a package without %s passes" % part)
    for b in bad:
        print("FAIL: " + b)
    if bad:
        return 1
    print("PASS: the release check refuses a package without co-op's server window or the builder's Python and its packages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
