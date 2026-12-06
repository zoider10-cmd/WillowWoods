"""hwinfo_clock.py <name> [--win 50]: each bench.sh run's GPU clock, power and load over its measured window.

bench.sh with HWINFO=1 logs HWiNFO64's readings each half second into <run>/hwinfo.csv (hwinfo_log.py), from the run's
start for its length. The measured window is the frame log's last --win seconds, which end a few seconds before the
run's cutoff: here the log's last --win + 5 seconds without its last 5. Medians, per run. A side whose clock sits far
below another's is the driver's choice, not the build's (Longshot d1ce3f3f: an RX 9070 XT in borderless fullscreen at
about 1,600 MHz in place of 3,060).

    py -I hwinfo_clock.py fsclock
"""
import csv
import glob
import os
import statistics as st
import sys

P = "F:/Games/perf-ab/runs"
WANT = (("GPU Clock", "MHz"), ("GPU Memory Clock", "MHz"), ("Total Board Power", "W"), ("GPU ASIC Power", "W"),
        ("GPU Core Load", "%"), ("GPU Utilization", "%"), ("GPU Hot Spot", "C"))


def main(a):
    win = 50.0
    if "--win" in a:
        i = a.index("--win"); win = float(a[i + 1]); del a[i:i + 2]
    name = a[0]
    found = False
    for d in sorted(glob.glob(os.path.join(P, name + "_*"))):
        f = os.path.join(d, "hwinfo.csv")
        if not os.path.exists(f):
            continue
        found = True
        rows = list(csv.reader(open(f, encoding="utf-8")))
        head, body = rows[0], [r for r in rows[1:] if len(r) == len(rows[0])]
        if not body:
            print("%-28s no readings" % os.path.basename(d)); continue
        end = float(body[-1][0])
        part = [r for r in body if end - win - 5 <= float(r[0]) <= end - 5]
        out = []
        for label, unit in WANT:
            cols = [i for i, h in enumerate(head) if label.lower() in h.lower()]
            if cols:   # (the first sensor that has it: the graphics card's own before a summary's)
                v = [float(r[cols[0]]) for r in part]
                out.append("%s %.0f %s" % (label.replace("GPU ", ""), st.median(v), unit))
        print("%-28s %s (%d readings)" % (os.path.basename(d), ", ".join(out), len(part)))
    if not found:
        print("no hwinfo.csv in %s/%s_*: run bench.sh with HWINFO=1 and HWiNFO64 sharing its memory" % (P, name))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
