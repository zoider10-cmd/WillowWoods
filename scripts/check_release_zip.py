"""Checks a finished WillowWoodsBuilder.zip (or its unpacked folder) has every part a player's build needs, before it is published.

    python -I scripts/check_release_zip.py <WillowWoodsBuilder.zip | folder holding HookshotBuilder/> [--coop]

The zip is put together by hand (memory: willow-woods-release), so a part added since the last release is easy to leave out,
and a build without some of them still works, quietly worse (no haptics, movies needing Microsoft's AV1 extension). It checks:
- the builder's own compiler, tools/llvm-mingw (without it the builder needs Visual Studio and the Windows SDK: a player's
  "The Windows SDK was not found", 2026-12-05);
- RenHDrum, tools/third_party/renhdrum/renhdrum.dll (gitignored, so the package leaves it out; without it no DualSense HD
  haptics or Xbox trigger rumble);
- FFmpeg: only the AV1 build in tools/cpm/ffmpeg (nx2/build.py takes the first folder by name);
- SDL2.dll and SDL3.dll, the launcher, version.txt;
- every file of the randomizer make_game.py copies (its own RANDO_FILES, Archipelago's world included);
- the builder's own Python, with zstandard and lz4;
- no __pycache__ (they hold this PC's paths and user name);
- with --coop, the co-op parts too (rando/coop_prepare.py's source, coop_host.py, Squadala!'s table merge and its licence).
It reads names only; nothing in the zip is run. Exit 1 when something is missing.
"""
import argparse
import ast
import os
import sys
import zipfile

TOP = "HookshotBuilder/"
T = TOP + "tools/"


def names_of(path):
    """(set of file names with forward slashes, function reading one file's text)"""
    if os.path.isdir(path):
        out = set()
        for here, dirs, files in os.walk(path):
            for d in dirs:   # (a __pycache__ folder counts even when empty)
                out.add(os.path.relpath(os.path.join(here, d), path).replace(os.sep, "/") + "/")
            for f in files:
                out.add(os.path.relpath(os.path.join(here, f), path).replace(os.sep, "/"))
        return out, lambda n: open(os.path.join(path, *n.split("/")), encoding="utf-8").read()
    z = zipfile.ZipFile(path)
    return set(z.namelist()), lambda n: z.read(n).decode("utf-8")


def rando_files(read):
    """make_game.py's RANDO_FILES, read from the zip's own copy (so the check follows the code that ships)"""
    tree = ast.parse(read(T + "nx2/make_game.py"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "RANDO_FILES" for t in node.targets):
            return list(eval(compile(ast.Expression(node.value), "RANDO_FILES", "eval"), {"tuple": tuple}))
    raise SystemExit("make_game.py has no RANDO_FILES: this check needs updating")


def check(path, coop=False):
    names, read = names_of(path)
    problems = []

    def need(name, why):
        if name not in names:
            problems.append("%s missing: %s" % (name, why))

    for exe in ("clang.exe", "clang++.exe", "ld.lld.exe"):
        need(T + "llvm-mingw/bin/" + exe, "the builder's own compiler (without it players need Visual Studio + the Windows SDK)")
    if not any(n.startswith(T + "llvm-mingw/x86_64-w64-mingw32/lib/") for n in names):
        problems.append(T + "llvm-mingw/x86_64-w64-mingw32/lib/ missing: the compiler's Windows libraries")
    need(T + "third_party/renhdrum/renhdrum.dll", "RenHDrum (DualSense HD haptics, Xbox trigger rumble); build it with "
         "scripts/renhdrum.py build, it is gitignored")
    for dll in ("SDL2.dll", "SDL3.dll"):
        need(T + "third_party/sdl2/" + dll, "the game's window and pads")
    ffmpeg = sorted({n[len(T + "cpm/ffmpeg/"):].split("/")[0] for n in names if n.startswith(T + "cpm/ffmpeg/")} - {""})
    if ffmpeg != ["9.0.2-av1-1-windows-amd64"]:
        problems.append("tools/cpm/ffmpeg holds %s: it must hold only 9.0.2-av1-1-windows-amd64 (memory: builder-av1-ffmpeg)"
                        % (ffmpeg or "nothing"))
    if not any(n.startswith(T + "launcher/") and n.endswith("Launcher.exe") for n in names):
        problems.append(T + "launcher/<...>Launcher.exe missing: the launcher")
    need(T + "version.txt", "the Update button's version (must equal the tag)")
    # (the builder's own Python, which the launcher runs its tools on first (LauncherForm.Pythons): zstandard for the seed tool,
    # Archipelago's Set up and co-op's table merge, lz4 for make_game.py's ExeFS read (a64-kit's nso.py). Without them the
    # PC's own Python is tried, which most players don't have: v0.1.14's check)
    need(T + "python/python.exe", "the builder's own Python")
    for package in ("zstandard", "lz4"):
        if not any(n.startswith(T + "python/Lib/site-packages/%s/" % package) for n in names):
            problems.append(T + "python/Lib/site-packages/%s/ missing: the builder's Python needs it" % package)
    for f in rando_files(read):
        need(T + "tools/rando/" + f, "the randomizer (make_game.py RANDO_FILES)")
    caches = sorted({n.split("__pycache__")[0] for n in names if "__pycache__" in n})
    if caches:
        problems.append("__pycache__ in %d folders (e.g. %s): delete them, they hold this PC's paths" % (len(caches), caches[0]))
    if coop:
        need(T + "tools/coop/coop_prepare.py", "co-op's step the launcher runs at Play")
        need(T + "tools/coop/coop_host.py", "co-op's server window, which the launcher's Copy invite starts")
        if not any(n.startswith(T + "third_party/squadala/") for n in names):
            problems.append(T + "third_party/squadala/ missing: Squadala!'s table merge and its GPL licence")
        # (the module itself, git-ignored and gathered by scripts/coop_release.py gather: without it the package and the
        # game have no co-op at all, while the tracked licence and puppet files alone made the line above pass)
        for f in ("hookshot_coop.dll", "coop_server.exe", "LICENSE", "source/SOURCE.md", "puppet_pack/build.py"):
            need(T + "third_party/squadala/module/" + f, "co-op's module (scripts/coop_release.py gather; it is gitignored)")

    if T + "version.txt" in names:
        print("version.txt: %s" % read(T + "version.txt").strip())
    for p in problems:
        print("MISSING: " + p)
    print("%s: %s" % (path, "all parts there" if not problems else "%d problems" % len(problems)))
    return 1 if problems else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("path")
    p.add_argument("--coop", action="store_true", help="the release carries co-op: check its parts too")
    a = p.parse_args()
    return check(a.path, a.coop)


if __name__ == "__main__":
    sys.exit(main())
