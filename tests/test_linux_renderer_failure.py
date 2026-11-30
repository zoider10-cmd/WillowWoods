"""Linux: a game whose renderer can't start says why and ends (host/posix/display_sdl.c), as on Windows (host/display.c).

Behind a black window it played on, sound and all, and nothing on the screen said what was wrong. Now the renderer's thread only
tells the main thread, which owns SDL's windows: that one shows the message and ends the game with 1, with no crash record. The
game's first work for the GPU still waits then (hos_renderer_wait): renderer_up is set only once there is a renderer.
HOS_WINDOW_NOACTIVATE=1 (a test's run): no message, it only ends.

The real thread's function, the real end and the real start of the loop are compiled with stand-ins. The "thread" runs to its
end before the loop goes on, so this is no check of timing, nor of SDL's real message.

python -I -B tests/test_linux_renderer_failure.py --cc gcc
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
RUN_ALL_SKIP = {"windows": "Linux's window"}
PROGRAM = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hookshot_env.h"
#define WINAPI
#define MB_OK 0
#define MB_ICONERROR 0x10
typedef unsigned DWORD;
typedef void *HANDLE;
static struct { void *window; } vk_window;
static int pointer, works, in_thread, pumps, shown, clean, flushed, resized;
static volatile int renderer, renderer_failed;
static int token;
static HANDLE renderer_up = &token;
static int set_up;
static int rx_start(void *w) { (void)w; return works; }
static void rx_resize(int w, int h) { (void)w, (void)h; resized++; }
static void hos_pointer_size(int *p, int *w, int *h) { (void)p; *w = 1280, *h = 720; }
static void hos_log(const char *f, ...) { (void)f; }
static void hos_log_flush(void) { flushed++; }
static void SetEvent(HANDLE h) { if (h == renderer_up) set_up++; }
static int MessageBoxA(void *w, const char *text, const char *title, unsigned type) {
    (void)w, (void)type;
    if (in_thread) printf("SHOWN ON THE RENDERER'S THREAD ");
    if (!flushed) printf("SHOWN BEFORE THE LOG WAS WRITTEN ");
    if (strcmp(title, "Willow Woods") || !strstr(text, "Vulkan 1.3")) printf("WRONG WORDS ");
    shown++;
    return 1;
}
void hos_crash_clean_end(void) { clean++; }
static void done(const char *how) {
    printf("%s shown=%d clean=%d up=%d renderer=%d resized=%d pumps=%d", how, shown, clean, set_up, renderer, resized, pumps);
    exit(0);
}
static void ExitProcess(unsigned code) {
    if (in_thread) printf("ENDED ON THE RENDERER'S THREAD ");
    done(code == 1 ? "ended" : "ended with another code");
}
static void hos_sdl_pads_pump(void) { if (++pumps == 4) done("plays"); }
static HANDLE CreateThread(void *a, unsigned b, DWORD (*run)(void *), void *p, unsigned c, void *d) {
    (void)a, (void)b, (void)c, (void)d;
    in_thread = 1;
    run(p);
    in_thread = 0;
    return &token;
}
static void CloseHandle(HANDLE h) { (void)h; }
static DWORD GetTickCount(void) { return 0; }
static void *window;
static void hos_sdl_text_input(void *w, int on) { (void)w, (void)on; }
@CODE@
int main(int argc, char **argv) {
    works = argc > 1 && !strcmp(argv[1], "1");
@LOOP@
        (void)refresh_asked, (void)text_on;
    }
}
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    source = (ROOT / "host" / "posix" / "display_sdl.c").read_text(encoding="utf-8")
    code = block(source, "static DWORD WINAPI renderer_main(void *p) {")
    for needed in ("static void say_cannot_start(const char *text) {", "static void renderer_failed_end(void) {"):
        if needed in source:
            code = block(source, needed) + "\n" + code
    if "renderer_failed_end" in code and code.index("say_cannot_start(const char") > code.index("renderer_failed_end(void)"):
        code = block(source, "static void say_cannot_start(const char *text) {") + "\n" + code.replace(
            block(source, "static void say_cannot_start(const char *text) {"), "")
    loop = between(source, "    CloseHandle(CreateThread(NULL, 0, renderer_main", "        if (GetTickCount() - refresh_asked >= 1000)")
    cases = ((True, None, "plays shown=0 clean=0 up=1 renderer=1 resized=1 pumps=4"),
             (False, None, "ended shown=1 clean=1 up=0 renderer=0 resized=0 pumps=1"),
             (False, "0", "ended shown=1 clean=1 up=0 renderer=0 resized=0 pumps=1"),
             (False, "1", "ended shown=0 clean=1 up=0 renderer=0 resized=0 pumps=1"))
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / "t.c", Path(tmp) / "t"
        src.write_text(PROGRAM.replace("@CODE@", code).replace("@LOOP@", loop), encoding="utf-8")
        subprocess.run([a.cc, "-std=gnu11", "-w", "-I", str(ROOT / "gpu" / "vk" / "compat"), str(src), "-o", str(exe)], check=True)
        for works, quiet, want in cases:
            env = {k: v for k, v in os.environ.items() if k != "HOS_WINDOW_NOACTIVATE"}
            env.update({"HOS_WINDOW_NOACTIVATE": quiet} if quiet else {})
            got = subprocess.run([str(exe), str(int(works))], env=env, capture_output=True, text=True, timeout=30).stdout
            if got != want:
                failed.append("renderer %s, HOS_WINDOW_NOACTIVATE %s: %s, not %s" % ("starts" if works else "fails", quiet, got, want))
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("Linux's renderer failure: %d of %d cases failed" % (len(failed), len(cases)))
    print("PASS: a Linux game whose renderer can't start says so and ends (%d cases)" % len(cases))


if __name__ == "__main__":
    main()
