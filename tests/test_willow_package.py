"""Willow Woods' Linux package (scripts/linux/willow_package.py, willow_build.sh, willow_container.sh): made from the
project's own copy steps (appimage.sh), it opens Willow Woods, has its build tools with their licences, and has no other file
than the commit's and what the package makes. Each thing that must not go out, or must be there, stops it. The container is
given no folder of this PC, and none of its protections is off. No container, no network, no game: stand-ins for the tools.

    python -I -B tests/test_willow_package.py
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_SKIP = {"windows": "the AppImage is made on Linux"}
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
import willow_package as package  # noqa: E402


def script(name):
    return (ROOT / "scripts/linux" / name).read_text(encoding="utf-8")


def code(name):
    """a script without its comments"""
    return "\n".join(line for line in script(name).splitlines() if not line.lstrip().startswith("#"))


@unittest.skipIf(os.name == "nt", "the AppImage is made on Linux")
class ThePackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="willow-package-")
        cls.addClassCleanup(temp.cleanup)
        cls.top = Path(temp.name)
        # (the commit's files are the ones git has, as they are here: what is being changed is tested before it is committed)
        names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", ".",
                                ":!share/**"],
                               cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
        cls.commit = {n: (ROOT / n).read_bytes() for n in names if n and (ROOT / n).is_file()}
        source = cls.top / "source"
        for name, data in cls.commit.items():
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            (source / name).write_bytes(data)
        subprocess.run("git init -q . && git add -A -f", shell=True, cwd=source, check=True)
        cls.made = cls.top / "AppDir"
        tree = cls.made / package.TREE
        tree.mkdir(parents=True)
        text = script("appimage.sh")
        for start, end in (("# ---- the tools (the sources", "# ---- what it starts with"),
                           ("# ---- the licences of the third-party", "# ---- end of the licences"),
                           ("# ---- the AppDir's own files", "# (no update information")):
            part = text[text.index(start):text.index(end)]
            subprocess.run(["bash", "-u", "-c", part], cwd=source, capture_output=True,
                           env=dict(os.environ, T=str(tree), APPDIR=str(cls.made), VERSION="v9.9.9-test.1"))
        site = cls.made / "usr/python/lib/python3.12/site-packages"
        for name in ("unicorn/__init__.py", "unicorn-2.1.4.dist-info/METADATA", "numpy/__init__.py",
                     "numpy/__pycache__/x.pyc"):
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            (site / name).write_text("x")
        cls.tools = cls.top / "tools"
        for dest, needed in package.TOOLS.items():
            for name in needed:
                path = cls.tools / dest / name.replace("*", "v1")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("a licence")
        (cls.tools / "usr/lib/hookshot/sysroot/usr/lib").mkdir(parents=True)
        os.symlink("usr/lib", cls.tools / "usr/lib/hookshot/sysroot/lib")
        package.finish(str(cls.made), str(cls.tools), str(source))

    def setUp(self):
        self.app = self.top / "copy"
        shutil.copytree(self.made, self.app, symlinks=True)
        self.addCleanup(shutil.rmtree, self.app)
        self.tree = self.app / package.TREE

    def wrong(self, *private):
        return package.check(str(self.app), self.commit, private)

    def test_the_package_is_right(self):
        self.assertEqual([], self.wrong("no-such-user-name"))

    def test_the_projects_own_updater_window_and_launcher_are_left_out(self):
        there = set(package.files_of(str(self.tree)))
        self.assertEqual({n for n in there if n.startswith("builder/")},
                         {n for n in package.NEEDED if n.startswith("builder/")})
        self.assertEqual({n[8:] for n in there if n.startswith("scripts/")}, set(package.KEEP["scripts"]))
        self.assertEqual(package.TOP, set(os.listdir(self.app)))
        self.assertFalse((self.tree / "recomplauncher.json").exists())
        self.assertIn("assets/saves/kokiri-start/slot_00/progress.sav", self.commit)
        self.assertFalse((self.tree / "assets/saves").exists(), "no save, not even the project's own")
        self.assertIn("tools/rando/install.ps1", self.commit)
        self.assertFalse((self.tree / "tools/rando/install.ps1").exists(), "an old way to install: it downloads another copy")
        self.assertTrue((self.tree / "tools/rando/rando_seed.py").exists())
        self.assertFalse((self.tree / "assets/branding").exists())
        self.assertTrue((self.tree / "assets/pipeline_states").is_dir())
        self.assertEqual(["numpy"], os.listdir(self.app / "usr/python/lib/python3.12/site-packages"))

    def test_the_menu_entry_is_willow_woods(self):
        entry = (self.app / "willow-woods.desktop").read_text()
        self.assertIn("\nName=Willow Woods\n", entry)
        self.assertIn("\nIcon=willow-woods\n", entry)
        self.assertEqual((ROOT / "assets/willowwoods.png").read_bytes(), (self.app / ".DirIcon").read_bytes())

    def test_everything_needed_is_missed(self):
        import make_game
        names = [package.TREE + "/" + n for n in package.NEEDED + tuple("tools/rando/" + n for n in make_game.RANDO_FILES)]
        names += [d + "/" + n.replace("*", "v1") for d, licences in package.TOOLS.items() for n in licences]
        for name in names + ["AppRun", "willow-woods.desktop"]:
            path, aside = self.app / name, self.top / "aside"
            path.rename(aside)
            with self.subTest(name=name):
                self.assertTrue(any(w.startswith("missing: ") for w in self.wrong()), name)
            aside.rename(path)
        licence = self.app / "usr/lib/hookshot/emsdk/LLVM-LICENSE.TXT"
        licence.write_text("")
        self.assertIn("missing: usr/lib/hookshot/emsdk/LLVM-LICENSE.TXT", self.wrong(), "an empty one is none")

    def test_anything_else_stops_it(self):
        for name in ("share/bugs.md", "work/hot_funcs.txt", "tools/rando/test_pins.txt", "user/save_rando/a", "image.bin", "assets/saves/README.md",
                     "builder/linux/linux_update.py", "builder/linux/hookshot_builder.py", "builder/linux/hookshot-launch",
                     "scripts/release.py", "tools/rando/install.ps1", "recomplauncher.json", "nx2/notes.txt"):
            with self.subTest(name=name):
                path = self.tree / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x")
                self.assertIn("not one of the package's files: " + name, self.wrong())
                path.unlink()
        (self.tree / "share").mkdir(exist_ok=True)
        (self.tree / "share/in-git.md").write_text("x")
        with_note = dict(self.commit, **{"share/in-git.md": b"x"})
        self.assertIn("not one of the package's files: share/in-git.md", package.check(str(self.app), with_note))
        (self.app / "notes.txt").write_text("x")
        self.assertIn("not expected at the top: notes.txt", self.wrong())

    def test_a_changed_file_stops_it(self):
        with open(self.tree / "nx2/make_game.py", "a") as f:
            f.write("\n")
        self.assertEqual(["not as it is in the commit: nx2/make_game.py"], self.wrong())

    def test_game_files_caches_and_unicorn_stop_it_wherever_they_are(self):
        for name in ("usr/lib/a.nup", "usr/lib/hookshot/ffmpeg/b.XCI", "usr/python/progress.sav", "usr/python/prod.keys",
                     package.TREE + "/licenses/c.nsp", "usr/python/__pycache__/d.pyc",
                     "usr/python/lib/python3.12/site-packages/unicorn/lib/libunicorn.so.2"):
            with self.subTest(name=name):
                path = self.app / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x")
                self.assertTrue(any(w.endswith(": " + name) for w in self.wrong()))
                path.unlink()

    def test_the_users_name_stops_it_even_in_a_program(self):
        (self.app / "usr/lib/hookshot/ffmpeg/lib.a").write_bytes(b"\0\1/home/somebody-here/build\0")
        self.assertEqual([], self.wrong())
        self.assertEqual(["names this PC or its user: usr/lib/hookshot/ffmpeg/lib.a"], self.wrong("somebody-here"))

    def test_another_projects_site_stops_it(self):
        for name, text in (("AppRun", "https://hookshot.magicbean.dev/download"),
                           ("willow-woods.desktop", "https://github.com/NotRexed/Hookshot")):
            with self.subTest(name=name):
                old = (self.app / name).read_text()
                (self.app / name).write_text(old + "# " + text + "\n")
                self.assertIn("names another project's site: " + name, self.wrong())
                (self.app / name).write_text(old)

    def test_an_address_for_reports_stops_it(self):
        ini = self.tree / "nx2/addresses.ini"
        for line in ("perf_reports = https://example.com/x", "crash_reports=https://example.com/x", "new: somewhere"):
            with self.subTest(line=line):
                old = ini.read_text()
                ini.write_text(old + line + "\n")
                self.assertIn("an address that reports are sent to: " + line, self.wrong())
                ini.write_text(old)

    def test_a_program_for_newer_systems_stops_it(self):
        path = self.app / "usr/lib/hookshot/sdl2/lib.so"
        for names, bad in ((b"GLIBC_2.35\0GLIBC_2.4\0GLIBCXX_3.4.30", None), (b"GLIBC_2.4\0GLIBC_2.36", "GLIBC 2.36"),
                           (b"GLIBC_2.2.5\0GLIBC_3.0", "GLIBC 3.0"), (b"GLIBCXX_3.4.31", "GLIBCXX 3.4.31")):
            path.write_bytes(b"\x7fELF\0" + names + b"\0")
            self.assertEqual([bad] if bad else [], [re.search(r"GLIBC\w* [\d.]+", w).group() for w in self.wrong()])
        path.write_bytes(b"text\0GLIBC_2.99\0")
        self.assertEqual([], self.wrong())

    def test_a_link_out_or_to_nothing_stops_it(self):
        for target in ("/etc/passwd", "../../../../../../../../etc/passwd", "nothing-here"):
            link = self.app / "usr/lib/link"
            os.symlink(target, link)
            self.assertIn("a link that leads out, or nowhere: usr/lib/link", self.wrong())
            link.unlink()


@unittest.skipIf(os.name == "nt", "the AppImage is made on Linux")
class TheStarter(unittest.TestCase):
    """builder/linux/willow/AppRun in a stand-in image"""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="willow-apprun-")
        self.addCleanup(temp.cleanup)
        self.app = Path(temp.name).resolve() / "App Dir"   # (AppRun's readlink -f: /home can be a link to /var/home)
        tree = self.app / package.TREE
        for name in ("builder/linux/linux_tools.py", "scripts/tools.py"):
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, tree / name)
        shutil.copy2(ROOT / "builder/linux/willow/AppRun", self.app / "AppRun")
        (self.app / "usr/python/bin").mkdir(parents=True)
        os.symlink(sys.executable, self.app / "usr/python/bin/python3")
        (tree / "nx2").mkdir()
        (tree / "nx2/make_game.py").write_text("import os, sys\nprint('built', sys.argv[1:], os.environ.get('EMSDK'))\n")
        (tree / "builder/linux/willow_app.py").write_text("import sys\nprint('opened', sys.argv[1:])\n")
        (tree / "VERSION").write_text("v1\n")
        (tree / "tools.lock").write_text("tool emsdk 1 linux-x64 %s 5 usr/lib/hookshot/emsdk emsdk https://127.0.0.1:9/e.zip\n"
                                         % ("a" * 64))
        self.home = Path(temp.name) / "home"
        self.home.mkdir()

    def run_app(self, *args):
        return subprocess.run([str(self.app / "AppRun"), *args], capture_output=True, text=True, timeout=60,
                              env={"PATH": "/usr/bin:/bin", "HOME": str(self.home), "LANG": "C.UTF-8"})

    def test_it_opens_willow_woods(self):
        for args in ([], ["/a game/folder"], ["--play", "/x"], ["--launch", "/x"]):
            self.assertEqual("opened %s\n" % args, self.run_app(*args).stdout)

    def test_a_build_uses_the_tools_inside_and_never_downloads_one(self):
        done = self.run_app("--cli", "--check")
        self.assertEqual((1, ""), (done.returncode, done.stdout))
        self.assertIn("Missing build tools: emsdk", done.stderr)
        self.assertNotIn("Downloading", done.stderr)
        (self.app / "usr/lib/hookshot/emsdk").mkdir(parents=True)
        self.assertEqual("built ['--check'] %s\n" % (self.app / "usr/lib/hookshot/emsdk"), self.run_app("--cli", "--check").stdout)
        self.assertEqual([], list(self.home.iterdir()), "nothing is written")


@unittest.skipIf(os.name == "nt", "the AppImage is made on Linux")
class TheSysrootsLicences(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="willow-licences-")
        self.addCleanup(temp.cleanup)
        self.top = Path(temp.name)
        self.sysroot = self.top / "sysroot"
        for name in ("usr/include/stdio.h", "usr/include/zlib.h", "usr/lib/x86_64-linux-gnu/libc.so.6"):
            (self.sysroot / name).parent.mkdir(parents=True, exist_ok=True)
            (self.sysroot / name).write_text("x")
        os.symlink("usr/lib", self.sysroot / "lib")
        for name in ("libc6", "libc6-dev", "zlib1g-dev"):
            (self.top / "doc" / name).mkdir(parents=True)
            (self.top / "doc" / name / "copyright").write_text("the copyright of " + name)
        (self.top / "common").mkdir()
        (self.top / "common/GPL-3").write_text("the GPL")
        os.symlink("GPL-3", self.top / "common/GPL")
        self.owners = {"/usr/include/stdio.h": "libc6-dev:amd64", "/usr/include/zlib.h": "zlib1g-dev:amd64",
                       "/lib/x86_64-linux-gnu/libc.so.6": "libc6:amd64"}

    def dpkg(self, command, **how):
        if command[1] == "-S":
            found = self.owners.get(command[2])
            return SimpleNamespace(stdout="%s: %s\n" % (found, command[2]) if found else "")
        name = command[-1].split(":")[0]
        return SimpleNamespace(stdout="%s\t1.2\t%s\t1.2-src" % (name, "glibc" if "libc6" in name else "zlib"))

    def make(self):
        package.licences(str(self.sysroot), self.dpkg, str(self.top / "doc"), str(self.top / "common"))

    def test_each_package_its_copyright_and_its_source(self):
        self.make()
        self.make()   # (made again: not one of its own files)
        out = self.sysroot / "licenses"
        self.assertEqual("libc6\t1.2\tglibc\t1.2-src\tcompiled\nlibc6-dev\t1.2\tglibc\t1.2-src\theaders\n"
                         "zlib1g-dev\t1.2\tzlib\t1.2-src\theaders\n", (out / "PACKAGES.tsv").read_text())
        for name in ("libc6", "libc6-dev", "zlib1g-dev"):
            self.assertEqual("the copyright of " + name, (out / name / "copyright").read_text())
        self.assertEqual("the GPL", (out / "common/GPL").read_text())
        self.assertFalse((out / "common/GPL").is_symlink())

    def test_a_file_of_no_known_package_or_no_licence_stops_it(self):
        del self.owners["/usr/include/zlib.h"]
        with self.assertRaisesRegex(SystemExit, "usr/include/zlib.h"):
            self.make()
        self.owners["/usr/include/zlib.h"] = "zlib1g-dev:amd64"
        (self.top / "doc/zlib1g-dev/copyright").unlink()
        with self.assertRaises(OSError):
            self.make()


class TheContainer(unittest.TestCase):
    def test_no_folder_is_shared_and_no_protection_is_off(self):
        text = code("willow_container.sh")
        for bad in (r"\s-v\b", r"--volume", r"--mount", r"label[=:]", r"unconfined", r"--privileged", r"--cap-add", r"--device",
                    r"--userns", r"--network", r"--net\b", r"\bsudo\b", r"docker\.sh", r"GH_TOKEN", r"--env-host", r"podman push",
                    r"--build-context", r"--secret", r"--ssh"):
            self.assertIsNone(re.search(bad, text), bad)
        create = text[text.index("podman create"):text.index("tar -C")]
        self.assertIn("--cap-drop=all", create)
        self.assertIn("--security-opt=no-new-privileges", create)
        self.assertEqual(["--security-opt=no-new-privileges"], re.findall(r"--security-opt\S*", text))
        self.assertEqual(2, text.count("podman build "))
        for line in text.splitlines():
            if line.startswith("podman build "):
                self.assertTrue(line.endswith('"$TMP/context"'), line)
        self.assertEqual(1, text.count("podman create"))
        self.assertNotIn("podman run", text)

    def test_the_build_needs_no_capability(self):
        # (2026-11-28, the first run: "mkdir: cannot create directory '/out': Permission denied")
        self.assertIn("\nRUN mkdir /out\n", script("Dockerfile.willow"))
        text = code("willow_build.sh")
        self.assertLess(text.index("export TAR_OPTIONS=--no-same-owner"), text.index("scripts/linux/deps.sh sysroot"))
        self.assertIn("apt-get -o APT::Sandbox::User=root source", text)

    def test_what_goes_in_is_the_commit_alone(self):
        text = code("willow_container.sh")
        self.assertIn('git clone -q --depth 1 --no-tags "file://$PWD" "$TMP/src"', text)
        self.assertLess(text.index('rm -rf "$TMP/src/.git" "$TMP/src/share" "$TMP/src/assets/saves"'), text.index("git -C \"$TMP/src\" init"))
        self.assertLess(text.index("exit 0"), text.index("podman build "), "a look makes no container")
        self.assertEqual(['tar -C "$TMP/src" --owner=0 --group=0 --numeric-owner -cf - . | podman cp - "$NAME:/src"',
                          'podman cp "$NAME:/out/." "$OUT"'], [n for n in text.splitlines() if "podman cp" in n])

    @unittest.skipIf(os.name == "nt", "the container script is Linux's")
    def test_the_copy_has_no_note_save_play_data_or_history(self):
        """the script itself, in a made-up project, up to the first container (WILLOW_LOOK). Its podman says rootless, and
        fails if it is asked for anything else"""
        with tempfile.TemporaryDirectory(prefix="willow-copy-") as tmp:
            repo, programs = Path(tmp) / "project", Path(tmp) / "bin"
            for name, data in (("VERSION", "v1\n"), ("nx2/a.py", "a"), ("share/public-note.md", "a note in git"),
                               ("assets/saves/x/progress.sav", "a save in git"), ("kept.ignored", "in git, though ignored")):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text(data)
            (repo / "scripts/linux").mkdir(parents=True)
            shutil.copy2(ROOT / "scripts/linux/willow_container.sh", repo / "scripts/linux")
            (repo / ".gitignore").write_text("work\n*.ignored\n")
            subprocess.run("git init -q . && git add -A -f && git -c user.name=t -c user.email=t@t commit -qm t", shell=True,
                           cwd=repo, check=True)
            for name in ("share/private.md", "work/hot_funcs.txt", "note.txt", "other.ignored"):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text("not in git")
            programs.mkdir()
            (programs / "podman").write_text('#!/bin/sh\n[ "$1" = info ] && echo true && exit 0\n[ "$1" = rm ] && exit 0\n'
                                             'echo "ASKED FOR $*"\nexit 9\n')
            (programs / "podman").chmod(0o755)

            def run(**more):
                return subprocess.run(["bash", "scripts/linux/willow_container.sh", tmp + "/out"], cwd=repo, text=True,
                                      capture_output=True, env=dict({"PATH": "%s:%s" % (programs, os.environ["PATH"]),
                                                                     "HOME": tmp}, **more))
            done = run(WILLOW_LOOK="1")
            self.assertEqual(0, done.returncode, done.stderr)
            self.assertNotIn("ASKED FOR", done.stdout)
            self.assertEqual([".gitignore", "VERSION", "kept.ignored", "nx2/a.py", "scripts/linux/willow_container.sh"],
                             done.stdout.splitlines()[1:])
            self.assertEqual([], list((Path(tmp) / ".cache").iterdir()), "the copy is removed")
            # the version it gives: a test's name, with the commit, unless WILLOW_RELEASE=1 asks for the release's own (v0.1.12)
            short = subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=repo, text=True, capture_output=True).stdout.strip()
            self.assertIn(" as v1-test.%s, " % short, done.stdout.splitlines()[0])
            for other in ("0", "yes", "true", " 1"):
                self.assertIn(" as v1-test.%s, " % short, run(WILLOW_LOOK="1", WILLOW_RELEASE=other).stdout.splitlines()[0], other)
            self.assertIn(" as v1, ", run(WILLOW_LOOK="1", WILLOW_RELEASE="1").stdout.splitlines()[0])
            (repo / "nx2/a.py").write_text("changed")
            self.assertIn("not in a commit", run(WILLOW_LOOK="1").stdout)

    def test_a_dirty_copy_or_play_data_stops_the_build(self):
        with tempfile.TemporaryDirectory(prefix="willow-build-") as tmp:
            for name in ("scripts/linux/willow_build.sh", ".gitignore"):
                (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / name, Path(tmp) / name)

            def run():
                return subprocess.run(["bash", "scripts/linux/willow_build.sh"], cwd=tmp, capture_output=True, text=True,
                                      env={"PATH": os.environ["PATH"], "OUT": tmp + "/out", "HOME": tmp,
                                           "WILLOW_COMMIT": "c"})
            subprocess.run("git init -q . && git add -A && git -c user.name=t -c user.email=t@t commit -qm t", shell=True,
                           cwd=tmp, check=True)
            self.assertIn("the version to give it", run().stderr, "a clean one goes on")
            (Path(tmp) / "note.txt").write_text("x")
            self.assertIn("not a clean copy", run().stdout)
            (Path(tmp) / "note.txt").unlink()
            (Path(tmp) / "work").mkdir()
            (Path(tmp) / "work/hot_funcs.txt").write_text("x")   # (ignored by git: not seen by the check before)
            self.assertIn("work/ must not be here", run().stdout)

    def test_the_sysroot_is_our_own_and_the_package_is_checked_before_and_after_it_is_packed(self):
        text = code("willow_build.sh")
        self.assertIn("--only emsdk ffmpeg sdl2 cpm\n", text)
        order = [text.index(s) for s in ("deps.sh sysroot", "willow_package.py licences", "apt-get -o", "appimage.sh\n",
                                         "BUNDLED=1 scripts/linux/check_player_build.sh")]
        self.assertEqual(sorted(order), order)
        packing = script("appimage.sh")
        self.assertLess(packing.index('"$APPDIR_FINISH" finish'), packing.index('"$DEPS/appimagetool"'))


if __name__ == "__main__":
    unittest.main()
