"""The crash watcher (host/hos_crash_dialog.c) stays off unless HOS_CRASH_WATCH is set to on: it is another project's crash window,
which can make a report of the player's log. Willow Woods' problems are reported by the player, by hand.

The start of the real hos_crash_watch_start, up to its first step after the switch, is compiled and run with each setting.

python -I -B tests/test_crash_watch_off.py --cc gcc
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import between  # noqa: E402

RUN_ALL_ARGS = ["--cc", "{cc}"]
PROGRAM = r'''
#include <stdio.h>
#include <stdlib.h>
#include "hookshot_env.h"
static const char *hos_crash_record_run(void) { return "run"; }
static const char *hos_crash_record_dir(void) { return "dir"; }
static const char *hos_crash_record_log(void) { return "log"; }
@START@
    (void)run, (void)dir, (void)log, (void)pgo, (void)off;
    puts("on");
}
int main(int argc, char **argv) { hos_crash_watch_start(argc, argv); return 0; }
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    source = (ROOT / "host" / "hos_crash_dialog.c").read_text(encoding="utf-8")
    start = between(source, "void hos_crash_watch_start(int argc, char **argv) {", "    const int gamescope = hos_crash_under_gamescope(")
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / "t.c", Path(tmp) / ("t.exe" if os.name == "nt" else "t")
        src.write_text(PROGRAM.replace("@START@", start), encoding="utf-8")
        subprocess.run([a.cc, "-std=gnu11", "-I", str(ROOT / "gpu" / "vk" / "compat"), str(src), "-o", str(exe)], check=True)
        for value, want in ((None, ""), ("", ""), ("0", ""), ("1", "on")):
            env = {k: v for k, v in os.environ.items() if k != "HOS_CRASH_WATCH"}
            env.update({} if value is None else {"HOS_CRASH_WATCH": value})
            got = subprocess.run([str(exe)], env=env, capture_output=True, text=True, timeout=30).stdout.strip()
            if got != want:
                failed.append("HOS_CRASH_WATCH %s: %r, not %r" % ("unset" if value is None else repr(value), got, want))
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("the crash watcher: %d of 4 cases failed" % len(failed))
    print("PASS: the crash watcher is off unless it is asked for (4 cases)")


if __name__ == "__main__":
    main()
