"""The game itself doesn't start in a folder whose update was cut short (host/update_mark.h: .willow-update, which
nx2/make_game.py makes before it swaps the first file, the game's program), whatever opened it: an older launcher, a starter
or the player. And Restart now (host/hos_relaunch.c) on Linux keeps Play's lock, and doesn't start again in such a folder or
from a program that has been replaced.

The real header is compiled into a small program put where the game is, and the real Linux relaunch() into another that
really starts itself again, with stand-ins for the log and the message. That both of the game's starts look before they
write or open anything is read in the source. Not checked: the game, its message on the screen, and Windows' half of the
header (not compiled on Linux).

python -I -B tests/test_update_mark_game.py --cc gcc
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import between, block  # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cc}"]
RUN_ALL_SKIP = {"windows": "the Linux half (/proc, flock): Windows' is tried with a real update"}
MARK = ".willow-update"

LOOK = r'''
#include "update_mark.h"
#include <stdio.h>
int main(void) { printf("%d", hos_update_unfinished()); return 0; }
'''

RESTART = r'''
#include "hos_relaunch.h"
#include "update_mark.h"
#include <stdarg.h>
#include <sys/file.h>
typedef void *HWND;
#define MB_OK 0
#define MB_ICONERROR 0
__attribute__((unused)) static int MessageBoxA(HWND w, const char *text, const char *caption, unsigned type) {
    (void)w, (void)text, (void)caption, (void)type;
    puts("told");
    return 1;
}
static void hos_log(const char *f, ...) { (void)f; }
static void hos_log_flush(void) {}
@RELAUNCH@
/* <folder> <what happens while it runs: nothing, mark, replaced> */
int main(int argc, char **argv) {
    char lock[4096], ran[4096], other[4096], mark[4096];
    if (argc != 3) return 2;
    snprintf(lock, sizeof lock, "%s/user/willow_play.lock", argv[1]);
    snprintf(other, sizeof other, "%s/other.txt", argv[1]);
    snprintf(ran, sizeof ran, "%s/ran", argv[1]);
    snprintf(mark, sizeof mark, "%s/.willow-update", argv[1]);
    if (!access(ran, F_OK)) {   /* (started again) */
        const int fd = open(lock, O_RDWR);
        const int held = flock(fd, LOCK_EX | LOCK_NB) != 0;
        int others = 0;
        for (int i = 3; i < 64; i++) {
            char link[64], to[4096];
            snprintf(link, sizeof link, "/proc/self/fd/%d", i);
            const ssize_t n = readlink(link, to, sizeof to - 1);
            if (n > 0) to[n] = 0, others += strstr(to, "other.txt") != NULL;
        }
        printf("again, lock %s, %d other files\n", held ? "held" : "lost", others);
        return 0;
    }
    close(open(ran, O_CREAT | O_WRONLY, 0644));
    open(other, O_CREAT | O_RDWR, 0644);   /* (one of the game's own files: closed by the restart) */
    if (!strcmp(argv[2], "mark")) close(open(mark, O_CREAT | O_WRONLY, 0644));
    if (!strcmp(argv[2], "replaced")) {
        char exe[4096], copy[4200];
        const ssize_t n = readlink("/proc/self/exe", exe, sizeof exe - 1);
        if (n < 0) return 3;
        exe[n] = 0;
        snprintf(copy, sizeof copy, "%s.new", exe);
        FILE *f = fopen(copy, "wb");
        fputs("#!/bin/sh\necho the new program\n", f);
        fclose(f);
        chmod(copy, 0755);
        rename(copy, exe);
    }
    relaunch();
    puts("not started again");
    return 0;
}
'''


# (the real update_unfinished() and Linux's real MessageBoxA; FAKE_SDL stands in for the SDL beside the game, and only writes
# down what it is asked to show: no window can open)
SAY = r'''
#define _GNU_SOURCE
#include "update_mark.h"
#include <dlfcn.h>
#include <stdint.h>
#include <stdlib.h>
typedef void *HWND;
typedef const char *LPCSTR;
typedef unsigned UINT;
#define MB_OK 0
#define MB_ICONERROR 0
@MESSAGE@
@UNFINISHED@
int main(int argc, char **argv) { return update_unfinished(argc, argv) ? 1 : 0; }
'''
FAKE_SDL = r'''
#include <stdint.h>
#include <stdio.h>
int SDL_ShowSimpleMessageBox(uint32_t flags, const char *title, const char *text, void *window) {
    (void)flags, (void)window;
    printf("shown: %s: %.60s\n", title, text);
    return 0;
}
'''


def check_said(tmp, cc, failed):
    main_c = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    posix = (ROOT / "host" / "posix" / "win32_posix.c").read_text(encoding="utf-8")
    loads = "static void load_message_box(void) {"
    code = SAY.replace("@MESSAGE@", block(posix, "int MessageBoxA(HWND w, LPCSTR text, LPCSTR caption, UINT type) {"))
    code = code.replace("@UNFINISHED@", (block(main_c, loads) if loads in main_c else "") + "\n" +
                        block(main_c, "static int update_unfinished(int argc, char **argv) {"))
    program = build(cc, tmp, "say", code)
    for marked, args, env, shown in ((True, [], {}, True), (True, ["--prepare-shaders"], {}, False),
                                     (True, [], {"HOS_HEADLESS": "1"}, False), (True, [], {"HOS_HEADLESS": "0"}, True),
                                     (False, [], {}, False)):
        with tempfile.TemporaryDirectory(dir=tmp) as d:
            game = Path(d)
            exe = place(game, "bin", program)
            fake = game / "fake.c"
            fake.write_text(FAKE_SDL, encoding="utf-8")
            for name in ("libSDL3.so.0", "libSDL2-2.0.so.0"):   # (both, so that neither of this PC's own is ever loaded)
                subprocess.run([cc, "-shared", "-fPIC", "-Wl,-soname," + name, str(fake), "-o", str(game / "bin" / name)], check=True)
            if marked:
                (game / MARK).write_text("")
            clean = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "HOS_HEADLESS")}
            r = subprocess.run([str(exe)] + args, env=dict(clean, **env), capture_output=True, text=True, timeout=30)
            if (r.returncode, r.stdout.startswith("shown: Willow Woods: An update"), "didn't finish" in r.stderr) != (marked, shown, marked):
                failed.append("mark %s, %s, %s: exit %d, %r, %r" % (marked, args, env, r.returncode, r.stdout, r.stderr[:60]))


def build(cc, folder, name, code):
    src, exe = folder / (name + ".c"), folder / name
    src.write_text(code, encoding="utf-8")
    subprocess.run([cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-result", "-I", str(ROOT / "host"), str(src), "-o",
                    str(exe)], check=True)
    return exe.read_bytes()


def place(folder, where, program):
    exe = folder / where / "hookshot"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(program)
    exe.chmod(0o755)
    return exe


def check_look(tmp, program, failed):
    for where, marks_in, image, want in (
            ("bin", ".", True, 1), ("bin", ".", False, 1),    # (image.bin may be gone too: it must not be needed)
            (".", ".", True, 1), (".", ".", False, 1),        # (a folder with the game at its top)
            ("bin", None, True, 0), (".", None, True, 0),
            ("other", ".", True, 0), ("abc", ".", True, 0), ("xbin", ".", True, 0)):   # (only a "bin" is looked out of)
        for kind in ("file", "link", "folder"):
            with tempfile.TemporaryDirectory(dir=tmp) as d:
                game = Path(d) / "a game é"
                exe = place(game, where, program)
                if image:
                    (game / "image.bin").write_text("image")
                if marks_in:
                    mark = game / marks_in / MARK
                    {"file": lambda: mark.write_text(""), "link": lambda: mark.symlink_to("nowhere"), "folder": mark.mkdir}[kind]()
                got = subprocess.run([str(exe)], cwd="/", capture_output=True, text=True, timeout=30).stdout
                if got != str(want):
                    failed.append("the game in %s, mark %s (%s), image.bin %s: %r, not %d" % (where, marks_in, kind, image, got, want))


def check_restart(tmp, program, failed):
    import fcntl
    for what, want, headless in (("nothing", "again, lock held, 0 other files\n", None), ("mark", "told\nnot started again\n", "0"),
                                 ("replaced", "told\nnot started again\n", None), ("mark", "not started again\n", "1"),
                                 ("replaced", "not started again\n", "1")):   # (no window: nothing that waits for a click)
        with tempfile.TemporaryDirectory(dir=tmp) as d:
            game = Path(d)
            exe = place(game, "bin", program)
            (game / "image.bin").write_text("image")
            (game / "user").mkdir()
            fd = os.open(game / "user" / "willow_play.lock", os.O_RDWR | os.O_CREAT, 0o644)
            fcntl.flock(fd, fcntl.LOCK_EX)
            os.set_inheritable(fd, True)   # (as willow_play.py gives it to the game)
            env = {k: v for k, v in os.environ.items() if k != "HOS_HEADLESS"}
            if headless:
                env["HOS_HEADLESS"] = headless
            p = subprocess.Popen([str(exe), str(game), what], stdout=subprocess.PIPE, text=True, pass_fds=[fd], env=env)
            os.close(fd)
            got = p.communicate(timeout=30)[0]
            if got != want:
                failed.append("Restart now, %s: %r, not %r" % (what, got, want))


def check_starts(failed):
    source = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    parts = source.split("\nint main(int argc, char **argv) {")
    if len(parts) != 3:
        failed.append("hos_main.c: %d starts, not Windows' and Linux's" % (len(parts) - 1))
        return
    for system, body in zip(("Windows", "Linux"), parts[1:]):
        look, layout, helper = (body.find(s) for s in ("    if (update_unfinished(argc, argv)) return 1;", "hos_game_layout();", "hos_crash_helper_main(argc, argv)"))
        if not 0 <= helper < look < layout:
            failed.append("%s's main() doesn't look for the mark after the crash window's helper and before it writes (%d, %d, %d)" %
                          (system, helper, look, layout))
    if "HOS_HEADLESS" not in block(source, "static int update_unfinished(int argc, char **argv) {"):
        failed.append("only Linux's message heeds HOS_HEADLESS: Windows would wait for a click that never comes")
    source = (ROOT / "nx2" / "make_game.py").read_text(encoding="utf-8")
    if 'UPDATE_MARK = "%s"\n' % MARK not in source:
        failed.append("make_game.py's mark has another name")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    failed = []
    check_starts(failed)
    relaunch = between((ROOT / "host" / "hos_relaunch.c").read_text(encoding="utf-8"), "#else\n", "#endif\n\n/* Shared tail")
    relaunch = relaunch.removeprefix("#else\n")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        check_restart(tmp, build(a.cc, tmp, "restart", RESTART.replace("@RELAUNCH@", relaunch)), failed)
        check_look(tmp, build(a.cc, tmp, "look", LOOK), failed)
        check_said(tmp, a.cc, failed)
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("update mark in the game: %d checks failed" % len(failed))
    print("PASS: the game and Restart now stay shut after an update cut short")


if __name__ == "__main__":
    main()
