"""gate.py <name> <variant A> <variant B> [--win 50]: the A/B's verdict from bench.sh's runs.

Per run, over the last --win seconds: mean fps, the 1% low (fps of the 99th-percentile frame time) and the worst
frame. FAIL when the median mean-fps or 1% low drops more than 2% and B loses
nearly every pair of runs (Mann-Whitney, U <= 16% of pairs), or drops more than 5% at all; PASS when one rises more
than 2% and B wins nearly every pair. A same-build A/A on this PC spread 67-73 fps: use 5 reps a side. Prints a table and PASS, FAIL or NOISE (no clear change either way, which also passes the gate:
'no worse'). A run with fewer than 500 frames (crashed, did not load) makes it FAIL. A run with a frame over
LOAD_MS in its window walked out of the scene (the Market's circling drifts out to the drawbridge now and then, and a
scene load is ~0.3 s): it is listed but not counted."""
import sys, os, glob, json, re, statistics as st

P = "F:/Games/perf-ab/runs"
LOAD_MS = 150.0   # (a scene load; the Market's worst frames in the window are 20-35 ms)
TAIL = 5.0   # (bench_drive.py --tail: the seconds between its window and its quit)
STOPPED_S = 120.0   # (a 180 s run logs about 170 s of frames; one that stops before this froze)


def one(path, win):
    rows = [l.split(",") for l in open(path) if l[:1].isdigit()]
    t = [(float(r[1]), float(r[2])) for r in rows]
    if not t:
        return None
    # (a run bench_drive.py drove ends when it quits the game, TAIL seconds after its window: its bridge.json says
    # whether it got there, and the window is the log's last win + TAIL seconds without the TAIL)
    drove = os.path.join(os.path.dirname(path), "bridge.json")
    if os.path.exists(drove):
        res = json.load(open(drove, encoding="utf-8")).get("result")
        if res != "ok":
            return {"drive": res}
        t = [x for x in t if x[0] <= t[-1][0] - TAIL]
    # (a frame log that ends long before the run's cutoff: the game stopped drawing, a freeze, while the process ran on
    # to the timeout. Its window would slide back over the start's loads and read as "left the scene": rtpin_pin_2,
    # 2026-12-05, froze in the teleport's load at 72 s of a 180 s run, its log ending at 74.5 s)
    if not os.path.exists(drove) and t[-1][0] < STOPPED_S:
        return {"stopped": t[-1][0]}
    w = sorted(ms for s, ms in t if s >= t[-1][0] - win)
    if len(w) < 500:
        return None
    if w[-1] > LOAD_MS:
        return {"left": next(s for s, ms in t if s >= t[-1][0] - win and ms > LOAD_MS), "worst": w[-1]}
    return {"fps": 1000 / st.mean(w), "low1": 1000 / w[int(len(w) * .99)], "worst": w[-1], "n": len(w)}


def main(a):
    win = 50.0
    if "--win" in a:
        i = a.index("--win"); win = float(a[i + 1]); del a[i:i + 2]
    name, A, B = a
    res, counted = {}, set()
    for v in (A, B):
        res[v] = []
        for d in sorted(glob.glob(os.path.join(P, "%s_%s_*" % (name, v)))):
            run = os.path.basename(d)
            f = os.path.join(d, "frames.csv")
            if not os.path.exists(f):   # (the game never drew a frame of play: still preparing shaders at the cutoff)
                print("%-40s no frame log: it never reached play (shaders still preparing at the cutoff?): not counted" % run)
                continue
            r = one(f, win)
            if r is not None and "drive" in r:
                print("%-40s the drive stopped: %s: not counted" % (run, r["drive"]))
                continue
            if r is not None and "stopped" in r:
                print("%-40s FROZE: no frame drawn after %.0f s of its log (look at its last shots): not counted" % (run, r["stopped"]))
                continue
            if r is not None and "left" in r:
                print("%-40s a %.0f ms frame at %.0f s in its window (a scene load: walked out, or a late load): not counted" % (run, r["worst"], r["left"]))
                continue
            counted.add(run)
            print("%-40s %s" % (run, "no good run" if r is None else "%.1f fps, 1%% low %.1f, worst %.1f ms (%d frames)" % (r["fps"], r["low1"], r["worst"], r["n"])))
            res[v].append(r)
    def upscaler(v):   # (what each side's runs actually used, from their logs: two sides set up differently are not comparable)
        out = set()
        for f in glob.glob(os.path.join(P, "%s_%s_*" % (name, v), "stdout.txt")):
            if os.path.basename(os.path.dirname(f)) not in counted:   # (a run left out above: its log may stop before its setup)
                continue
            t = open(f, encoding="utf-8", errors="replace").read()
            up = "no FSR 4" if "this build has no FSR 4" in t else "FSR 4" if "AMD FSR 4" in t else "?"
            res = re.search(r"output resolution (\d+x\d+)", t)
            draw = re.search(r"draws OoT's upscale: (\d+x\d+) -> (\d+x\d+)", t)
            fg = "framegen" if re.search(r"frame generation (on|is on|: on)", t, re.I) else "no framegen"
            out.add("%s, output %s, scene %s, %s" % (up, res.group(1) if res else "?", draw.group(1) if draw else "?", fg))
        return out
    ua, ub = upscaler(A), upscaler(B)
    print("ran: %s %s | %s %s" % (A, sorted(ua), B, sorted(ub)))
    if ua != ub:
        print("FAIL: not comparable: %s ran %s, %s ran %s (build both the same way: HOOKSHOT_FSR=1)" % (A, sorted(ua), B, sorted(ub))); return 1
    if not res[A] or not res[B] or None in res[A] + res[B]:
        print("FAIL: a run is missing or did not play"); return 1
    verdict = "NOISE"
    for k in ("fps", "low1"):
        a = [r[k] for r in res[A]]; b = [r[k] for r in res[B]]
        ma, mb = st.median(a), st.median(b)
        ch = (mb - ma) / ma
        # (Mann-Whitney U: of every pair of runs, how many B wins; ties count half. 5 runs a side: U <= 4 or >= 21
        # is a one-sided p of about 0.075, which one outlier run cannot reach alone)
        u = sum((y > x) + 0.5 * (y == x) for x in a for y in b); n = len(a) * len(b)
        lo, hi = 0.16 * n, 0.84 * n
        print("%-5s A %.1f  B %.1f  change %+.1f%%  B wins %.1f of %d pairs" % (k, ma, mb, ch * 100, u, n))
        if (ch < -0.02 and u <= lo) or ch < -0.05:
            verdict = "FAIL"
        elif ch > 0.02 and u >= hi and verdict != "FAIL":
            verdict = "PASS"
    print(verdict)
    return 0 if verdict != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
