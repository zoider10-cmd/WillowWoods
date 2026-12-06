"""Co-op in the release (scripts/coop_release.py): the builder's tools carry Squadala!'s module, server and puppet tool
ready-made (third_party/squadala/module, left out of git), the package takes them (scripts/release_parts.py), and the
game build puts them in the game folder (nx2/make_game.py staged_coop) with the launcher's step, the table merge and the
source; a builder without them makes a game without co-op, as before.

A made-up tools folder is checked: complete, every part lands where the launcher and the game look for it
(launcher/Launcher.cs CoopSetup: coop\\coop_server.exe, coop\\puppet_pack\\build.py; host/coop_bridge.c: hookshot_coop.dll
beside the game); a part missing, or a program needing Visual C++'s runtime, and nothing is staged. The programs here are
built with this checkout's compiler (one importing only Windows' DLLs, one importing MSVCP140.dll).

    python -I -B tests/test_coop_release.py [--cc clang]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cc", "{cc}"]
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import coop_release  # noqa: E402


def need(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def build(cc, tmp, name, lib=None):
    src = os.path.join(tmp, name + ".c")
    with open(src, "w") as f:
        f.write("int main(void) { return 0; }\n" if not lib else
                "__declspec(dllimport) int f(void);\nint main(void) { return f(); }\n")
    out = os.path.join(tmp, name)
    args = [cc, "--target=x86_64-w64-mingw32", "-o", out, src]
    if lib:   # (an import of `lib`, made from a .def: the program is only read, never run)
        d = os.path.join(tmp, "x.def")
        with open(d, "w") as f:
            f.write("LIBRARY %s\nEXPORTS\nf\n" % lib)
        imp = os.path.join(tmp, "x.lib")
        r = subprocess.run([os.path.join(os.path.dirname(cc), "llvm-dlltool"), "-m", "i386:x86-64", "-d", d, "-l", imp],
                           capture_output=True, text=True)
        need(r.returncode == 0, "llvm-dlltool: " + r.stderr)
        args.append(imp)
    r = subprocess.run(args, capture_output=True, text=True)
    need(r.returncode == 0, "the test program does not build: " + r.stderr[-2000:])
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="clang")
    a = p.parse_args()
    cc = shutil.which(a.cc) or a.cc
    with tempfile.TemporaryDirectory() as tmp:
        plain = build(cc, tmp, "plain.exe")
        msvc = build(cc, tmp, "msvc.exe", "MSVCP140.dll")
        tools = os.path.join(tmp, "tools")
        mod = os.path.join(tools, "third_party", "squadala", "module")
        for rel in ("LICENSE", "source/SOURCE.md", "source/0001-a.patch", "puppet_pack/build.py", "puppet_pack/merge_tables.py",
                    "puppet_pack/strings/a.txt"):
            os.makedirs(os.path.dirname(os.path.join(mod, rel)), exist_ok=True)
            open(os.path.join(mod, rel), "w").close()
        os.makedirs(os.path.join(mod, "puppet_pack", "__pycache__"))
        shutil.copy(plain, os.path.join(mod, "hookshot_coop.dll"))
        shutil.copy(plain, os.path.join(mod, "coop_server.exe"))
        for rel in ("tools/coop/coop_prepare.py", "tools/coop/coop_host.py", "third_party/squadala/LICENSE", "third_party/squadala/tools/puppet_pack/merge_tables.py"):
            os.makedirs(os.path.dirname(os.path.join(tools, rel)), exist_ok=True)
            open(os.path.join(tools, rel), "w").close()
        need(any("__pycache__" in x for x in coop_release.problems(mod)), "a __pycache__ in the folder is not refused")
        os.rmdir(os.path.join(mod, "puppet_pack", "__pycache__"))
        need(coop_release.problems(mod) == [], "a complete folder has problems: %s" % coop_release.problems(mod))
        game = os.path.join(tmp, "game")
        dsts = {os.path.relpath(d, game).replace(os.sep, "/") for _, d in coop_release.staged(tools, game)}
        for want in ("hookshot_coop.dll", "coop/coop_server.exe", "coop/puppet_pack/build.py", "coop/puppet_pack/strings/a.txt",
                     "coop/source/SOURCE.md", "coop/source/0001-a.patch", "coop/LICENSE.txt", "rando/coop_prepare.py", "coop/coop_host.py",
                     "coop/squadala/tools/puppet_pack/merge_tables.py", "coop/squadala/LICENSE"):
            need(want in dsts, "%s is not put in the game folder" % want)
        need(not any(d.startswith("coop/squadala/module") for d in dsts), "the module's folder is copied twice (into coop/squadala)")
        shutil.copy(msvc, os.path.join(mod, "coop_server.exe"))
        left = coop_release.problems(mod)
        need(any("msvcp140.dll" in x for x in left), "a program needing Visual C++'s runtime is not refused: %s" % left)
        need(coop_release.staged(tools, game) == [], "a folder with a problem is still staged")
        shutil.copy(plain, os.path.join(mod, "coop_server.exe"))
        os.remove(os.path.join(mod, "LICENSE"))
        need(coop_release.staged(tools, game) == [], "a folder without its licence is still staged")
        need(coop_release.staged(os.path.join(tmp, "none"), game) == [], "a builder without co-op stages something")
    make = open(os.path.join(ROOT, "nx2", "make_game.py"), encoding="utf-8").read()
    need("    staged += staged_coop(out)\n" in make and "coop_release.staged(ROOT, out)" in make,
         "the game build does not put the co-op parts in the game folder")
    parts = open(os.path.join(ROOT, "scripts", "release_parts.py"), encoding="utf-8").read()
    need('"tools/rando", "tools/coop")' in parts and 'shutil.copytree(coop, os.path.join(tools, "third_party", "squadala", "module")' in parts,
         "the release package leaves out the launcher's co-op step or the module's folder")
    ignore = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
    need("/third_party/squadala/module/" in ignore, "the built module's folder is not left out of git")
    print("ok: co-op in the release: the module's folder is checked, packaged and put in the game folder")


if __name__ == "__main__":
    main()
