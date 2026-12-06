"""bench_drive.py: drives one bench.sh run through the game's control bridge (docs/control.md) in place of a fixed clock.

The fixed clock (bench.sh's FIXED=1) pressed A at 30, 44, 46, 49 and 60 s, teleported at 72 s and measured the last
50 s of a 180 s run: on the owner's PC Link was in play at about 63 s and the Market steady at about 77 s, so about
60 s of each run waited for nothing. Here each step waits for the game instead:

1. A is pressed every 1.5 s until Link is in control: the game's snapshot from Link's update is fresh (the title, the
   file select and loads have none), with no event (cutscene, text) and no load. A text box after the load gets A too.
2. Each GO step (bench.sh's route syntax, its delay ignored) goes once Link is in control: rando/goto_check.txt and
   "!cheat 5" through the live file, as before. Then it waits for the load (the map changes, or a load is seen) and for
   Link in control again, held for a second.
3. The other steps keep their delays from the arrival, written to the live file in order (the camera's turns).
4. After the last arrival: --settle seconds (the place streams in), --win seconds measured, --tail seconds, then quit.
   gate.py and hwinfo_clock.py read the log's last win + tail seconds without the tail.

<run>/bridge.json says how it went: "result" ("ok", or why not: never in control, the teleport never arrived, froze,
the game closed) and when each step happened in seconds from the driver's start. A run whose result isn't "ok" is not
counted by gate.py.

    py -I bench_drive.py --pipe NAME --live LIVE.txt --goto GOTO.txt --steps "72:GO x y z Map CA x y z;3:0:RRIGHT/2600" --out bridge.json
"""
import argparse
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
from hookshot_ctl import Bridge, Failed  # noqa: E402

T0 = time.monotonic()
LOG = {}


def now():
    return round(time.monotonic() - T0, 1)


def note(k, v=None):
    LOG[k] = now() if v is None else v
    print("%6.1f s  %s%s" % (now(), k, "" if v is None else ": %s" % v), flush=True)


class Lost(Exception):
    pass


def status(b):
    r = b.request("status", reply_timeout=15)
    if not r.get("ok"):
        raise Lost("status refused: %s" % r)
    return r


def in_control(r):
    """Link's update ran within the last half second (fresh), and no event or load holds him"""
    g = r.get("game") or {}
    fresh = g.get("frame") is not None and r["frame"] - g["frame"] <= 30
    return fresh and g.get("event") is False and g.get("loading") is False, g


def append(path, line):
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def wait_control(b, limit, press_a, hold=0.0, stalled_limit=20.0):
    """Until Link is in control for `hold` seconds; A every 1.5 s meanwhile when press_a. The last status"""
    end, since, last_a, stalled_at = time.monotonic() + limit, None, 0.0, None
    while time.monotonic() < end:
        r = status(b)
        if r.get("stalled"):
            stalled_at = stalled_at or time.monotonic()
            if time.monotonic() - stalled_at > stalled_limit:
                raise Lost("froze: no frame for %.0f s (state %s)" % (stalled_limit, r.get("state")))
        else:
            stalled_at = None
        ok, g = in_control(r)
        if ok:
            since = since or time.monotonic()
            if time.monotonic() - since >= hold:
                return r
        else:
            since = None
            if press_a and time.monotonic() - last_a >= 1.5:
                b.request("press", buttons="A", frames=8, wait=False)
                last_a = time.monotonic()
        time.sleep(0.25)
    raise Lost("never in control in %.0f s" % limit)


def main(a):
    p = argparse.ArgumentParser()
    p.add_argument("--pipe", required=True)
    p.add_argument("--live", required=True)
    p.add_argument("--goto", required=True)
    p.add_argument("--steps", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--settle", type=float, default=10)
    p.add_argument("--win", type=float, default=50)
    p.add_argument("--tail", type=float, default=5)
    p.add_argument("--start-limit", type=float, default=600)   # (a cold shader cache prepares for minutes first)
    o = p.parse_args(a)
    steps = [s.split(":", 1) for s in o.steps.split(";") if s.strip()]
    LOG["result"] = "running"
    b = None
    try:
        end = time.monotonic() + 60
        while b is None:   # (the pipe is there once the game has started its bridge)
            try:
                b = Bridge(o.pipe, timeout=2)
            except Failed:
                if time.monotonic() > end:
                    raise Lost("no bridge on %s after 60 s" % o.pipe)
                time.sleep(0.5)
        note("bridge")
        r = wait_control(b, o.start_limit, press_a=True, hold=1.0)
        note("in control", None); LOG["map at start"] = r.get("map")
        rest = []   # (the steps after the last GO: the camera's, run from the arrival)
        for i, (d, w) in enumerate(steps):
            if w.startswith("GO "):
                r0 = wait_control(b, 60, press_a=False)
                was = r0.get("map")
                with open(o.goto, "w", encoding="utf-8") as f:
                    f.write(w[3:] + "\n")
                append(o.live, "!cheat 5")
                note("teleport sent")
                t_end, seen_load = time.monotonic() + 90, False
                while time.monotonic() < t_end:   # (the load: a new map, or a load seen in the snapshot)
                    r = status(b)
                    g = r.get("game") or {}
                    if g.get("loading") or r.get("state") == "loading" or (r.get("map") and r.get("map") != was):
                        seen_load = True; break
                    time.sleep(0.1)
                if not seen_load:
                    raise Lost("the teleport never started (still in %s after 90 s)" % was)
                r = wait_control(b, 90, press_a=False, hold=1.0)
                note("arrived", None); LOG["map"] = r.get("map")
                rest = []
            else:
                rest.append((float(d), w))
        # (the steps after the last arrival, in their own thread, each after its delay)
        stop = threading.Event()

        def play():
            for d, w in rest:
                if stop.wait(d):
                    return
                append(o.live, w)
        th = threading.Thread(target=play, daemon=True); th.start()
        note("measuring from", round(now() + o.settle, 1))
        end = time.monotonic() + o.settle + o.win + o.tail
        while time.monotonic() < end:
            r = status(b)
            if r.get("stalled"):
                raise Lost("froze while measured")
            ok, g = in_control(r)
            if g.get("loading"):
                raise Lost("a load while measured (map %s)" % r.get("map"))
            time.sleep(min(1.0, max(0.0, end - time.monotonic())))
        stop.set()
        note("end")
        LOG["result"] = "ok"
    except Lost as e:
        LOG["result"] = str(e); print("FAILED: %s" % e, flush=True)
    except Failed as e:
        LOG["result"] = "the game closed the connection or stopped answering: %s" % e; print("FAILED: %s" % e, flush=True)
    finally:
        json.dump(LOG, open(o.out, "w", encoding="utf-8"), indent=1)
        if b is not None:
            try:
                b.request("quit", reply_timeout=10)
            except Exception:
                pass
    return 0 if LOG["result"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
