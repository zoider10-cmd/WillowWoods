"""The game's saves stay in its own folder on Linux, however it is started (host/hos_main.c, builder/linux/hookshot-folder).

A game started with nothing (from its folder's own starter when the app had moved, or bin/hookshot itself) moved everything in
user/ to ~/.local/share/hookshot, another project's folder. Play and the menu look in the game's folder, so every save, seed and
waiting save was gone from them, and a new game began. As on Windows, user/ beside the game is used where it is, with the
settings beside it (host/options_path.c), as Play gives them (willow_play.py game_env).

The part of the real start that picks the folders is compiled with stand-ins and run on a made-up game, at its top and in bin/,
with an empty home. The folder's starter never starts the game by itself: it would skip Play's lock, its seed and its checks.

python -I -B tests/test_linux_saves_stay.py --cc gcc
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import between  # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cc}"]
RUN_ALL_SKIP = {"windows": "Linux's folders"}
PROGRAM = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>
#include "hos_paths.h"
#define SEP '/'
#define SEP_S "/"
static const char *hos_romfs_dir, *hos_user_dir;
@BEFORE@
int main(int argc, char **argv) {
    const char *image = NULL;
    if (argc == 3 && !strcmp(argv[1], "--user")) hos_user_dir = argv[2];
@PICK@
    printf("%s|%s", image ? image : "none", hos_user_dir ? hos_user_dir : "none");
    return 0;
}
'''


def tree(folder):
    return {str(p.relative_to(folder)): p.read_bytes() if p.is_file() else None for p in folder.rglob("*")}


def check_game(cc, failed):
    source = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    pick = between(source, "    static char beside_image[MAX_PATH], beside_romfs[MAX_PATH], beside_user[MAX_PATH];\n", "    if (!image) {\n        fprintf(stderr, \"usage")
    if "saves_dir" in source or "saves-moved.txt" in source:
        failed.append("hos_main.c still has the code that moves the saves")
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / "t.c", Path(tmp) / "t"
        before = "static const char *saves_dir(const char *beside) { (void)beside; return \"MOVED\"; }" if "saves_dir(" in pick else ""
        src.write_text(PROGRAM.replace("@BEFORE@", before).replace("@PICK@", pick), encoding="utf-8")
        subprocess.run([cc, "-std=gnu11", "-w", "-I", str(ROOT / "host" / "posix"), "-I", str(ROOT / "host"), str(src),
                        str(ROOT / "host" / "posix" / "win32_posix.c"), "-o", str(exe), "-lpthread", "-ldl"], check=True)
        for where in ("bin", "."):
            game, home = Path(tmp) / ("game é " + where.strip(".")), Path(tmp) / ("home" + where.strip("."))
            (game / where).mkdir(parents=True, exist_ok=True)
            (game / "user" / "save_rando" / "acc").mkdir(parents=True)
            (game / "user" / "save_rando" / "acc" / "progress.sav").write_text("my save")
            (game / "image.bin").write_text("image")
            home.mkdir()
            program = game / where / "hookshot"
            shutil.copy2(exe, program)
            had = tree(game / "user")
            for data in (None, str(home / "data")):
                env = {k: v for k, v in os.environ.items() if k != "XDG_DATA_HOME"}
                env.update(HOME=str(home), **({"XDG_DATA_HOME": data} if data else {}))
                for args, want in (([], str(game / "user")), (["--user", "/elsewhere"], "/elsewhere")):
                    got = subprocess.run([str(program)] + args, cwd="/", env=env, capture_output=True, text=True, timeout=30).stdout
                    if got != "%s|%s" % (game / "image.bin", want):
                        failed.append("started in %s with %s: %r, not %s" % (where, args, got, want))
            if tree(game / "user") != had or list(home.iterdir()) or (game / "saves-moved.txt").exists():
                failed.append("started in %s, it changed user/ or made something in the player's home: %s" % (where, list(home.rglob("*"))))


def check_starter(failed):
    for dialog, screen in (("kdialog", ":test"), ("zenity", ":test"), ("notify-send", ":test"), (None, ":test"), ("kdialog", "")):
        with tempfile.TemporaryDirectory() as tmp:
            game, tools = Path(tmp) / "a game é", Path(tmp) / "tools"
            (game / "bin").mkdir(parents=True)
            tools.mkdir()
            for path, says in ((game / "bin" / "hookshot", "THE GAME"), ) + (((tools / dialog, dialog),) if dialog else ()):
                path.write_text('#!/bin/sh\necho "%s: $*" >> "%s/ran"\n' % (says, tmp), encoding="utf-8")
                path.chmod(0o755)
            for name in ("sh", "dirname", "cat", "env"):
                os.symlink(shutil.which(name), tools / name)
            (game / "hookshot_version.txt").write_text("version=v1\nbuilder=%s/moved away.AppImage\n" % tmp, encoding="utf-8")
            starter = game / "hookshot"
            shutil.copyfile(ROOT / "builder" / "linux" / "hookshot-folder", starter)
            starter.chmod(0o755)
            done = subprocess.run([str(starter)], env={"PATH": str(tools), "DISPLAY": screen}, capture_output=True, text=True, timeout=30)
            ran = (Path(tmp) / "ran").read_text() if (Path(tmp) / "ran").exists() else ""
            shown = ran if dialog and screen else done.stderr
            if ran and not screen:
                failed.append("the starter asked for a window with no screen: %r" % ran)
            if "THE GAME" in ran or not done.returncode or "Willow Woods app" not in shown or "Willow Woods app" not in done.stderr or \
                    (dialog and screen and not ran.startswith(dialog + ":")):
                failed.append("the starter with its app gone and %s: exit %d, ran %r, said %r" % (dialog, done.returncode, ran, done.stderr))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    failed = []
    check_starter(failed)
    check_game(a.cc, failed)
    for line in failed:
        print("FAIL: " + line[:400])
    if failed:
        raise SystemExit("Linux's saves: %d checks failed" % len(failed))
    print("PASS: Linux's saves stay in the game's own folder")


if __name__ == "__main__":
    main()
