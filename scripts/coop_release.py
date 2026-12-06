"""Co-op in the release: Squadala!'s co-op module, its server and its puppet tool, ready-made, with their source.

Squadala! (https://github.com/daurosk/oot-remake-multiplayer, GPL-3.0, by daurosk with DrHammer79, cirnoice9,
TheProjectNavi, snaildev99, Scrunt123, SrAjoloteuwu, bmitch87, StarAppeal, Waso2101 and randellhansenbg-ctrl) is built
with Visual Studio, which players don't have: the release carries it built. Its Willow Woods changes live in a checkout of
their own (share/design-multiplayer-research.md), a commit of Squadala! v0.13.2 unchanged with Willow Woods' commits on it.

    python -I scripts/coop_release.py gather --module <its checkout> --build <its CMake build folder> [--out <folder>]
    python -I scripts/coop_release.py check [<folder>]
    python -I scripts/coop_release.py check-zip <WillowWoodsBuilder.zip | folder holding HookshotBuilder/>

`gather` puts in <folder> (default third_party/squadala/module, which .gitignore leaves out, as renhdrum.dll is):
  hookshot_coop.dll        the module (beside the game: host/coop_bridge.c loads it when coop.ini names a server)
  coop_server.exe          the server a Host's Play starts (launcher/Launcher.cs CoopStartServer)
  puppet_pack/             the puppet tool the Co-op page's "Other players' Link" runs on the player's own game files
  source/                  the source: Willow Woods' changes as patches on Squadala! v0.13.2, and how to build it
  LICENSE                  GPL-3.0 (third_party/squadala/LICENSE)
from the checkout's commit (which must have nothing uncommitted) and the build's Release folder. The build must have Visual
C++'s runtime built in (CMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded): a DLL that needs MSVCP140.dll or VCRUNTIME140.dll is
refused, or a player without Microsoft's Visual C++ Redistributable could not start co-op.

`check` says whether a folder has every part, with programs that need nothing but Windows itself; nx2/make_game.py
(staged) puts the parts in the game folder when the builder's tools have them. `check-zip` checks a finished release the
same way (the folder under HookshotBuilder/tools, and the launcher's co-op step and the table merge beside it): run it with
scripts/check_release_zip.py --coop before publishing.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DEFAULT = os.path.join(ROOT, "third_party", "squadala", "module")
UPSTREAM = "https://github.com/daurosk/oot-remake-multiplayer"
UPSTREAM_COMMIT = "b836a2a871a16640eed23bee70e12b7f9771d590"   # (v0.13.2, third_party/squadala/PROVENANCE.md)
BASE_SUBJECT = "Squadala! v0.13.2 (%s), unchanged" % UPSTREAM_COMMIT
FILES = ("hookshot_coop.dll", "coop_server.exe", "LICENSE", "source/SOURCE.md", "puppet_pack/build.py",
         "puppet_pack/merge_tables.py")
# (Windows' own DLLs: on every Windows 10 and 11)
SYSTEM_IMPORT = re.compile(r"^(kernel32|ntdll|advapi32|bcrypt|user32|gdi32|iphlpapi|winmm|ws2_32|shell32|ole32|"
                           r"ucrtbase|api-ms-win-[a-z0-9-]+)\.dll$")


def fail(message):
    raise SystemExit("coop_release: " + message)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def pe_imports(path):
    """(machine, imported DLL names) of a PE file"""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import renhdrum
    with open(path, "rb") as f:
        machine, imports, _ = renhdrum.pe_info(f.read())
    return machine, imports


def problems(folder):
    """What the folder lacks for co-op in a release: [] when nothing"""
    out = ["%s missing" % f for f in FILES if not os.path.isfile(os.path.join(folder, *f.split("/")))]
    for exe in ("hookshot_coop.dll", "coop_server.exe"):
        path = os.path.join(folder, exe)
        if not os.path.isfile(path):
            continue
        machine, imports = pe_imports(path)
        if machine != 0x8664:
            out.append("%s: machine %#x, not x86-64" % (exe, machine))
        out += ["%s needs %s, which is not part of Windows (built without CMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded?)" % (exe, i)
                for i in imports if not SYSTEM_IMPORT.match(i)]
    src = os.path.join(folder, "source")
    if os.path.isdir(src) and not any(n.endswith(".patch") for n in os.listdir(src)):
        out.append("source/ has no patches")
    for here, dirs, names in os.walk(folder):
        if "__pycache__" in dirs:
            out.append("%s has a __pycache__ (it holds this PC's paths)" % os.path.relpath(here, folder))
            dirs.remove("__pycache__")
    return out


def staged(tools_root, out):
    """[(src, dst)] of the co-op parts for a game folder `out`, when tools_root's third_party/squadala/module has them
    all; [] otherwise (a builder without co-op makes a game without it, as before). For nx2/make_game.py's finish"""
    folder = os.path.join(tools_root, "third_party", "squadala", "module")
    if not os.path.isfile(os.path.join(folder, "hookshot_coop.dll")) or problems(folder):
        return []
    pairs = [(os.path.join(folder, "hookshot_coop.dll"), os.path.join(out, "hookshot_coop.dll")),
             (os.path.join(folder, "coop_server.exe"), os.path.join(out, "coop", "coop_server.exe")),
             (os.path.join(folder, "LICENSE"), os.path.join(out, "coop", "LICENSE.txt")),
             (os.path.join(tools_root, "tools", "coop", "coop_prepare.py"), os.path.join(out, "rando", "coop_prepare.py"))]
    # (the host's window: the server for the internet, its invite for the launcher's Copy invite. A builder from before it
    #  has none: the launcher then starts the server alone)
    host = os.path.join(tools_root, "tools", "coop", "coop_host.py")
    if os.path.isfile(host):
        pairs.append((host, os.path.join(out, "coop", "coop_host.py")))
    for sub, into in ((os.path.join(folder, "puppet_pack"), ("coop", "puppet_pack")),
                      (os.path.join(folder, "source"), ("coop", "source")),
                      (os.path.join(tools_root, "third_party", "squadala"), ("coop", "squadala"))):
        for here, dirs, names in os.walk(sub):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__" and not (sub.endswith("squadala") and here == sub and d == "module"))
            for n in sorted(names):
                if n.endswith(".pyc"):
                    continue
                full = os.path.join(here, n)
                pairs.append((full, os.path.join(out, *into, os.path.relpath(full, sub))))
    return pairs


def cmd_gather(a):
    module, out = os.path.abspath(a.module), os.path.abspath(a.out)
    if git(module, "status", "--porcelain", "--untracked-files=no").strip():
        fail("%s has uncommitted changes: commit them first, so the patches are the source of what is built" % module)
    head = git(module, "rev-parse", "HEAD").strip()
    base = git(module, "log", "--format=%H", "--fixed-strings", "--grep", BASE_SUBJECT, "-1").strip()
    if not base:
        fail("no commit '%s' in %s" % (BASE_SUBJECT, module))
    release = os.path.join(os.path.abspath(a.build), "%s", "Release")
    dll = os.path.join(release % "hookshot", "hookshot_coop.dll")
    server = os.path.join(release % "server", "coop_server.exe")
    for f in (dll, server):
        if not os.path.isfile(f):
            fail("not built: %s" % f)
    for f in (dll, server):   # (the build must be of this commit: newer than its last change)
        if os.path.getmtime(f) < int(git(module, "log", "-1", "--format=%ct", "HEAD").strip()):
            fail("%s is older than the checkout's last commit: build it again" % f)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "source"))
    shutil.copy2(dll, os.path.join(out, "hookshot_coop.dll"))
    shutil.copy2(server, os.path.join(out, "coop_server.exe"))
    shutil.copy2(os.path.join(ROOT, "third_party", "squadala", "LICENSE"), os.path.join(out, "LICENSE"))
    for rel in git(module, "ls-files", "-z", "--", "tools/puppet_pack").split("\0"):
        if not rel or rel.startswith("tools/puppet_pack/tests/"):
            continue
        dst = os.path.join(out, "puppet_pack", *rel.split("/")[2:])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:   # (the commit's bytes, not the working tree's)
            f.write(subprocess.run(["git", "-C", module, "show", "HEAD:" + rel], check=True, capture_output=True).stdout)
    git(module, "format-patch", "--no-signature", "--quiet", "-o", os.path.join(out, "source"), "%s..%s" % (base, head))
    patches = sorted(n for n in os.listdir(os.path.join(out, "source")) if n.endswith(".patch"))
    for n in patches:
        text = open(os.path.join(out, "source", n), encoding="utf-8", errors="replace").read()
        home = os.path.expanduser("~")
        if home.lower() in text.lower() or os.path.basename(home).lower() in text.lower():
            fail("%s names this PC's user folder: look at it before it ships" % n)
    with open(os.path.join(out, "source", "SOURCE.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(SOURCE_MD % {"upstream": UPSTREAM, "commit": UPSTREAM_COMMIT, "count": len(patches),
                             "list": "".join("- `%s`\n" % n for n in patches)})
    left = problems(out)
    for p in left:
        print("PROBLEM: " + p)
    print("%s: co-op module %s (%d Willow Woods patches on Squadala! v0.13.2): %s" %
          (out, head[:10], len(patches), "ready" if not left else "%d problems" % len(left)))
    return 1 if left else 0


SOURCE_MD = """# The source of Willow Woods' co-op (Squadala!)

`hookshot_coop.dll`, `coop_server.exe` and `puppet_pack/` are Squadala!, the co-op for the remake, by **daurosk**, with
DrHammer79, cirnoice9, TheProjectNavi, snaildev99 (Snail), Scrunt123, SrAjoloteuwu, bmitch87, StarAppeal, Waso2101 and
randellhansenbg-ctrl: %(upstream)s, licensed under the GNU General Public License version 3 (`LICENSE.txt`), with
Willow Woods' changes, under the same licence.

Their source is Squadala!'s release v0.13.2, commit `%(commit)s` (%(upstream)s/tree/%(commit)s), with the %(count)d
patches in this folder applied in order (`git am *.patch` in a clone of that commit):

%(list)s
To build it: Visual Studio 2022 (C++), CMake 3.24 or newer, then in the patched clone

    cmake -S . -B build -G "Visual Studio 17 2022" -A x64 -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded -DCOOP_BUILD_HOOKSHOT=ON -DCOOP_BUILD_PROGRAMS=ON -DCOOP_ENEMY_FORMS_BUILT=ON
    cmake --build build --config Release --target hookshot_coop coop_server

(`build/hookshot/Release/hookshot_coop.dll`, `build/server/Release/coop_server.exe`); `tools/puppet_pack` is the puppet
tool. The rest of Willow Woods' source, the game side of co-op included, is Willow Woods' own repository.
"""


def cmd_check_zip(a):
    import tempfile
    import zipfile
    t = "HookshotBuilder/tools/"
    inside = "third_party/squadala/module/"
    with tempfile.TemporaryDirectory() as tmp:
        if os.path.isdir(a.path):
            names = set()
            for here, dirs, files in os.walk(a.path):
                names.update(os.path.relpath(os.path.join(here, f), a.path).replace(os.sep, "/") for f in files)
            src = lambda n: os.path.join(a.path, *n.split("/"))
        else:
            z = zipfile.ZipFile(a.path)
            names = set(z.namelist())
            src = None
        left = ["%s missing" % (t + n) for n in ("tools/coop/coop_prepare.py", "tools/coop/coop_host.py", "third_party/squadala/tools/puppet_pack/merge_tables.py",
                                                  "third_party/squadala/LICENSE") if t + n not in names]
        module = os.path.join(tmp, "module")
        for n in sorted(names):
            if n.startswith(t + inside) and not n.endswith("/"):
                dst = os.path.join(module, *n[len(t + inside):].split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if src:
                    shutil.copyfile(src(n), dst)
                else:
                    with z.open(n) as f, open(dst, "wb") as g:
                        shutil.copyfileobj(f, g)
        left += problems(module) if os.path.isdir(module) else ["%s missing (scripts/coop_release.py gather)" % (t + inside)]
    for p in left:
        print("PROBLEM: " + p)
    print("%s: %s" % (a.path, "co-op parts there" if not left else "%d co-op problems" % len(left)))
    return 1 if left else 0


def cmd_check(a):
    left = problems(os.path.abspath(a.folder))
    for p in left:
        print("PROBLEM: " + p)
    print("%s: %s" % (a.folder, "co-op parts ready" if not left else "%d problems" % len(left)))
    return 1 if left else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gather")
    g.add_argument("--module", required=True)
    g.add_argument("--build", required=True)
    g.add_argument("--out", default=DEFAULT)
    c = sub.add_parser("check")
    c.add_argument("folder", nargs="?", default=DEFAULT)
    z = sub.add_parser("check-zip")
    z.add_argument("path")
    a = p.parse_args(argv)
    return {"gather": cmd_gather, "check": cmd_check, "check-zip": cmd_check_zip}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
