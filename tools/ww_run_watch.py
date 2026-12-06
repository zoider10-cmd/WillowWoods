"""Watch one play of the game: the game's log with the clock's time on every line, the owner's screenshots as marks,
and a summary when the game closes (the owner's ask, 2026-12-03: something running during their 10 to 20 minute test runs
that helps find things like the Ruto problem).

Reads only: the game's log (logs/hookshot_log.txt, which has no times of its own) and the names of new files in the
screenshots folder. Writes share/run-logs/run-<start>.log (every line, timed) and run-<start>-summary.txt. What it writes
is made from the game's log: it stays on this PC (share/ is never committed).

    py -I tools/ww_run_watch.py [--game <folder>] [--shots <folder>] [--out <folder>] [--wait <minutes>]

Waits for hookshot.exe (up to --wait minutes), follows the log until the game has closed, then writes the summary, and
waits for the next play (--once: one play only).
A screenshot taken during the run is a mark: "something odd here". Its line in the timed log says its file's name.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys
import time

GAME = r"F:\Games\OOT Remake Rando"
SHOTS = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")   # (Windows' own screenshot folder)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "share", "run-logs")
NOTABLE = re.compile(r"rando:|cheats:|map: |WARNING|\berror\b|\bfail|crash|abort|exception|fatal|refused|NOT SENT|not found|missing", re.I)
QUIET = re.compile(r"mods: .* <- |\[debug\]|vk: mirror syncs|vk:   read live|vk: imports:|pipeline cache|vk: [0-9]+ presents|program census|small textures the GPU|go-to trace")   # (the log's bulk)
MAP = re.compile(r"\bmap: (\S+) \((\w+)\)")


def game_runs():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq hookshot.exe", "/NH"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return True   # (not known: go on following)
    return "hookshot.exe" in out.lower()


def now():
    return datetime.datetime.now().strftime("%H:%M:%S")


def watch_one(a):
    log = os.path.join(a.game, "logs", "hookshot_log.txt")
    os.makedirs(a.out, exist_ok=True)
    until = time.time() + a.wait * 60
    while not game_runs():
        if time.time() > until:
            print("the game was not started in %.0f minutes: nothing watched" % a.wait)
            return 1
        time.sleep(3)
    start = datetime.datetime.now()
    name = os.path.join(a.out, "run-" + start.strftime("%Y%m%d-%H%M%S"))
    seen_shots = set(os.listdir(a.shots)) if os.path.isdir(a.shots) else set()
    maps, notable, marks, counts = [], [], [], {"lines": 0}
    at, rest, gone = 0, b"", 0
    with open(name + ".log", "w", encoding="utf-8") as out:
        out.write("%s the game is running: %s\n" % (now(), log))
        while True:
            try:
                size = os.path.getsize(log)
                if size < at:   # (a new log: the game starts one each run)
                    at, rest = 0, b""
                if size > at:
                    with open(log, "rb") as f:
                        f.seek(at)
                        data = f.read()
                    at += len(data)
                    lines = (rest + data).split(b"\n")
                    rest = lines.pop()
                    t = now()
                    for raw in lines:
                        line = raw.decode("utf-8", "replace").rstrip("\r")
                        counts["lines"] += 1
                        out.write("%s %s\n" % (t, line))
                        m = MAP.search(line)
                        if m:
                            maps.append("%s %s (%s)" % (t, m.group(1), m.group(2)))
                        if NOTABLE.search(line) and not QUIET.search(line):
                            notable.append("%s %s" % (t, line[:300]))
            except OSError:
                pass
            if os.path.isdir(a.shots):
                for new in sorted(set(os.listdir(a.shots)) - seen_shots):
                    seen_shots.add(new)
                    mark = "%s MARK: a screenshot, %s (in %s)" % (now(), new, maps[-1].split(" ", 1)[1] if maps else "no map yet")
                    marks.append(mark)
                    out.write(mark + "\n")
            out.flush()
            if game_runs():
                gone = 0
            else:
                gone += 1
                if gone >= 3:   # (closed for some seconds: the log's end is read)
                    break
            time.sleep(1)
        out.write("%s the game has closed\n" % now())
    end = datetime.datetime.now()
    with open(name + "-summary.txt", "w", encoding="utf-8") as s:
        s.write("A play of %s to %s (%d minutes), %d log lines\n" % (start.strftime("%Y-%m-%d %H:%M:%S"), end.strftime("%H:%M:%S"),
                                                                    round((end - start).total_seconds() / 60), counts["lines"]))
        s.write("\nMarks (screenshots taken): %d\n" % len(marks))
        s.writelines(m + "\n" for m in marks)
        s.write("\nMaps: %d\n" % len(maps))
        s.writelines(m + "\n" for m in maps)
        s.write("\nNotable lines: %d\n" % len(notable))
        s.writelines(n + "\n" for n in notable)
    print("watched: %s.log, %s-summary.txt (%d marks, %d maps, %d notable lines)" % (name, name, len(marks), len(maps), len(notable)))
    return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--game", default=GAME)
    p.add_argument("--shots", default=SHOTS)
    p.add_argument("--out", default=OUT)
    p.add_argument("--wait", type=float, default=30.0, help="minutes to wait for the game to start, the first time and after each play")
    p.add_argument("--once", action="store_true", help="one play only (without it: every play, until none starts in --wait minutes)")
    a = p.parse_args()
    done = 0
    while watch_one(a) == 0:
        done += 1
        if a.once:
            break
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
