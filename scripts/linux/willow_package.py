"""What makes the Linux AppImage Willow Woods', and its checks. scripts/linux/willow_build.sh runs the first two in the
container; the last is run again on the finished AppImage's files, outside it.

    willow_package.py licences <sysroot>                  the sysroot's licences and exact packages, from this system's dpkg
    willow_package.py finish <AppDir> --tools <folder>    the project's AppDir made Willow Woods', with the build tools in it
    willow_package.py check <AppDir> [--private <text>]   everything that must not go out, or must be there

A file in the package's tree (usr/share/hookshot) is one of the commit's, with the same bytes, or one of MADE: anything
else stops it. So no note, seed, save, log or built game can come along. Nothing in here reads a game."""
import argparse
import fnmatch
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TREE = "usr/share/hookshot"
GLIBC = (2, 35)          # (Ubuntu 22.04's)
GLIBCXX = (3, 4, 30)     # (and its libstdc++)
# The build tools' places (tools.lock's dest), and the licences each must have
TOOLS = {
    "usr/lib/hookshot/emsdk": ("LLVM-LICENSE.TXT",),
    "usr/lib/hookshot/ffmpeg": ("FFmpeg-COPYING.LGPLv2.1", "FFmpeg-LICENSE.md", "dav1d-COPYING"),
    "usr/lib/hookshot/sdl2": ("LICENSE.txt",),
    "usr/lib/hookshot/sysroot": ("licenses/PACKAGES.tsv", "licenses/common/GPL-3", "licenses/common/LGPL-2.1",
                                 "licenses/libc6/copyright", "licenses/libc6-dev/copyright",
                                 "licenses/libstdc++-13-dev/copyright", "licenses/libgcc-13-dev/copyright"),
    "usr/share/hookshot/cpm": ("vulkanheaders/*/LICENSE.md", "spirv-headers/*/LICENSE", "vulkanmemoryallocator/*/LICENSE.txt"),
}
# What the package makes or adds in its tree; the rest is the commit's
MADE = ("VERSION", "licenses/*", "third_party_objects/*", "cpm/*", "third_party/zbic/zbic.so",
        "third_party/a64-kit/lift/liba64emit.so", "third_party/a64-kit/lift/liba64emit.so.sha1")
# builder/linux and scripts: these alone (the rest is the project's updater, window, launcher and release tools)
KEEP = {
    "builder/linux": ("willow_*.py", "linux_tools.py", "hookshot-folder"),
    "scripts": ("tools.py", "ngx_sdk.py", "ffx_sdk.py", "xess_sdk.py", "linux/deps.sh", "linux/ngx-sdk.sh"),
}
# (assets/saves: the project's test save, made fresh and scrubbed, but a save of the game's all the same: no build reads it.
# assets/branding: its own pictures. share: notes, some of which are in git)
LEFT_OUT = ("builder/", "assets/saves/", "assets/branding/", "share/")
NEEDED = ("LICENSE", "VERSION", "tools.lock", "nx2/make_game.py", "nx2/build.py", "gpu/vk/oot_rando.h",
          "third_party/stb/stb_truetype.h", "third_party/zbic/zbic_api.c", "licenses/imgui/LICENSE.txt", "licenses/zstd/LICENSE", "licenses/libertinus/OFL.txt",
          "licenses/fidelityfx/LICENSE.md", "licenses/fidelityfx-sdk/LICENSE.txt", "licenses/crt_shaders/PROVENANCE.md",
          "builder/linux/linux_tools.py", "builder/linux/hookshot-folder", "builder/linux/willow_app.py",
          "builder/linux/willow_menu.py", "builder/linux/willow_play.py", "builder/linux/willow_ids.py",
          "builder/linux/willow_layout.py", "builder/linux/willow_looks.py", "builder/linux/willow_settings.py",
          "builder/linux/willow_cosmetics.py", "builder/linux/willow_update.py", "builder/linux/willow_install.py",
          "builder/linux/willow_setup.py", "builder/linux/willow_shortcut.py", "builder/linux/willow_backup.py", "builder/linux/willow_plan.py",
          "builder/linux/willow_ap.py")
TOP = {"AppRun", "willow-woods.desktop", "willow-woods.png", ".DirIcon", "usr"}
GAME_FILES = re.compile(r"\.(nup|nx|nsp|nsz|xci|nca|sav|keys|dmp)$", re.I)
OTHERS = re.compile(rb"magicbean\.dev|NotRexed|Shakoquo|RecompLauncher\.com", re.I)


def files_of(top):
    """every file and link under top, by its path from it (a link to a folder is a link)"""
    for folder, dirs, files in os.walk(top):
        for name in files + [d for d in dirs if os.path.islink(os.path.join(folder, d))]:
            yield os.path.relpath(os.path.join(folder, name), top)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def committed(root=ROOT):
    """{path: bytes} of the commit's files"""
    data = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=root, stdout=subprocess.PIPE, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def kept(rel):
    """whether a file of the commit's belongs in the package"""
    for folder, names in KEEP.items():
        if rel.startswith(folder + "/"):
            return any(fnmatch.fnmatchcase(rel[len(folder) + 1:], n) for n in names)
    return not rel.startswith(LEFT_OUT) and rel not in ("recomplauncher.json", "tools/rando/install.ps1")


# ---- the sysroot's licences ----
def owner(path, run=subprocess.run):
    """the package that installed a file of this system; None when dpkg knows none"""
    real = os.path.realpath(path)
    names = [path, real] + [p[4:] for p in (path, real) if p.startswith("/usr/lib")]   # (dpkg may know /usr/lib as /lib)
    for name in dict.fromkeys(names):
        done = run(["dpkg-query", "-S", name], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        for line in done.stdout.splitlines():
            package, _, found = line.partition(": ")
            if found == name and not package.startswith("diversion "):
                return package.split(",")[0].strip()
    return None


def licences(sysroot, run=subprocess.run, doc="/usr/share/doc", common="/usr/share/common-licenses"):
    """sysroot/licenses: each package's copyright, the licences they name, and PACKAGES.tsv (the package, its version, its
    source and that one's version, and whether compiled code of it is in there: what scripts/linux/willow_build.sh gets the source of)"""
    out, packages, unknown = os.path.join(sysroot, "licenses"), {}, []
    shutil.rmtree(out, ignore_errors=True)
    for rel in sorted(files_of(sysroot)):
        if rel == "lib":   # (the sysroot's own link to usr/lib)
            continue
        package = owner("/" + rel, run)
        if package is None:
            unknown.append(rel)
            continue
        compiled = bool(re.search(r"\.(a|o|so)(\.|$)", os.path.basename(rel)))
        packages[package] = packages.get(package, False) or compiled
    if unknown:
        sys.exit("no package is known for %d of the sysroot's files, so neither is their licence: %s"
                 % (len(unknown), ", ".join(unknown[:20])))
    rows = []
    for package, compiled in sorted(packages.items(), key=lambda p: p[0].split(":")):
        said = run(["dpkg-query", "-W", "-f", "${Package}\t${Version}\t${source:Package}\t${source:Version}", package],
                   stdout=subprocess.PIPE, text=True, check=True).stdout
        name = said.split("\t")[0]
        os.makedirs(os.path.join(out, name), exist_ok=True)
        shutil.copyfile(os.path.join(doc, name, "copyright"), os.path.join(out, name, "copyright"))
        rows.append("%s\t%s\n" % (said, "compiled" if compiled else "headers"))
    shutil.copytree(common, os.path.join(out, "common"))   # (its links copied as files)
    with open(os.path.join(out, "PACKAGES.tsv"), "w", encoding="utf-8") as f:
        f.writelines(rows)


# ---- the AppDir ----
def finish(appdir, tools, root=ROOT):
    tree = os.path.join(appdir, TREE)
    for rel in sorted(files_of(tree)):
        if not any(fnmatch.fnmatchcase(rel, m) for m in MADE) and not kept(rel):
            os.remove(os.path.join(tree, rel))
    for folder, _, _ in os.walk(tree, topdown=False):
        if folder != tree and not os.listdir(folder):
            os.rmdir(folder)
    for name in ("hookshot-builder.desktop", "recomplauncher.json", "hookshot.png", ".DirIcon"):
        if os.path.lexists(os.path.join(appdir, name)):
            os.remove(os.path.join(appdir, name))
    shutil.rmtree(os.path.join(appdir, "usr/share/icons"), ignore_errors=True)
    for source, name in (("builder/linux/willow/AppRun", "AppRun"),
                         ("builder/linux/willow/willow-woods.desktop", "willow-woods.desktop"),
                         ("assets/willowwoods.png", "willow-woods.png")):
        shutil.copyfile(os.path.join(root, source), os.path.join(appdir, name))
    os.chmod(os.path.join(appdir, "AppRun"), 0o755)
    os.symlink("willow-woods.png", os.path.join(appdir, ".DirIcon"))
    # (unicorn, GPL code in a package that carries no licence of it: the project's instruction tests alone use it)
    packages = os.path.join(appdir, "usr/python/lib/python3.12/site-packages")
    for name in os.listdir(packages) if os.path.isdir(packages) else ():
        if re.match(r"unicorn([-.]|$)", name):
            shutil.rmtree(os.path.join(packages, name))
    for dest in TOOLS:
        shutil.copytree(os.path.join(tools, dest), os.path.join(appdir, dest), symlinks=True)
    for folder, dirs, _ in os.walk(appdir):   # (Python's own, which can hold the folder names of the system it ran on)
        if "__pycache__" in dirs:
            dirs.remove("__pycache__")
            shutil.rmtree(os.path.join(folder, "__pycache__"))


# ---- the checks ----
def versions(data, name):
    """the versions of a library's symbols that a program or library names: GLIBC_2.35 -> (2, 35)"""
    return {tuple(int(n) for n in m.split(b".")) for m in re.findall(rb"\0%s_(\d+(?:\.\d+)+)(?=\0)" % name, data)}


def check(appdir, commit, private=()):
    """[what is wrong]"""
    wrong, tree = [], os.path.join(appdir, TREE)
    there = set(files_of(appdir))
    private = [p.encode() for p in private if p]
    wrong += ["not expected at the top: " + n for n in sorted(set(os.listdir(appdir)) - TOP)]
    wrong += ["missing: " + n for n in sorted(TOP - set(os.listdir(appdir)))]
    sys.path.insert(0, os.path.join(ROOT, "nx2"))
    import make_game   # (RANDO_FILES: the randomizer a build won't start without)
    needed = NEEDED + tuple("tools/rando/" + n for n in make_game.RANDO_FILES)
    wrong += ["missing: " + n for n in needed if TREE + "/" + n not in there]
    for dest, names in TOOLS.items():
        have = [p[len(dest) + 1:] for p in there if p.startswith(dest + "/")]
        wrong += ["missing: %s/%s" % (dest, n) for n in names
                  if not any(fnmatch.fnmatchcase(p, n) and os.path.getsize(os.path.join(appdir, dest, p)) for p in have)]
    for rel in sorted(files_of(tree)):
        path = os.path.join(tree, rel)
        if any(fnmatch.fnmatchcase(rel, m) for m in MADE):
            continue
        if rel not in commit or not kept(rel):
            wrong.append("not one of the package's files: " + rel)
        elif os.path.islink(path) or read(path) != commit[rel]:
            wrong.append("not as it is in the commit: " + rel)
    for rel in sorted(there):
        path = os.path.join(appdir, rel)
        if "__pycache__" in rel.split("/") or GAME_FILES.search(rel):
            wrong.append("must not be in it: " + rel)
        if re.match(r"usr/python/lib/python[^/]*/site-packages/unicorn([-./]|$)", rel):
            wrong.append("has no licence here: " + rel)
        if os.path.islink(path):
            target = os.path.realpath(path)
            if os.path.isabs(os.readlink(path)) or not target.startswith(os.path.realpath(appdir) + os.sep) or \
                    not os.path.exists(target):
                wrong.append("a link that leads out, or nowhere: " + rel)
            continue
        data = read(path)
        wrong += ["names this PC or its user: " + rel for p in private if p in data]
        if (rel in ("AppRun", "willow-woods.desktop") or rel.startswith(TREE + "/builder/")) and OTHERS.search(data):
            wrong.append("names another project's site: " + rel)
        if data[:4] == b"\x7fELF":
            for name, most in ((b"GLIBC", GLIBC), (b"GLIBCXX", GLIBCXX)):
                newest = max(versions(data, name), default=(0,))
                if newest > most:
                    wrong.append("needs %s %s, newer than %s: %s" % (name.decode(), ".".join(map(str, newest)),
                                                                    ".".join(map(str, most)), rel))
    try:
        ini = read(os.path.join(tree, "nx2/addresses.ini")).decode("utf-8-sig")
        wrong += ["an address that reports are sent to: " + line for line in ini.splitlines()
                  if re.match(r"\s*[^#;\[\s][^=:]*[=:]\s*\S", line)]
    except (OSError, UnicodeError) as e:
        wrong.append("nx2/addresses.ini can't be read: %s" % e)
    return wrong


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("what", choices=("licences", "finish", "check"))
    p.add_argument("folder")
    p.add_argument("--tools")
    p.add_argument("--private", action="append", default=[])
    a = p.parse_args(argv)
    if a.what == "licences":
        licences(a.folder)
        return 0
    if a.what == "finish":
        if not a.tools:
            p.error("finish needs --tools")
        finish(a.folder, a.tools)
    wrong = check(a.folder, committed(), a.private)
    for line in wrong[:60]:
        print("WRONG: " + line)
    print("%d problems: this package must not be used" % len(wrong) if wrong else
          "checked: %d files, nothing wrong" % len(list(files_of(a.folder))))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
