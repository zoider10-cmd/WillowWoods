"""The stress test's results grouped (tools/rando_stress.py's results.jsonl): how the seeds ended, each kind of stop and
crash by its message (numbers and names of places made general, so one kind is one line), the sweep's findings, the slow
seeds, and for each kind which settings it comes with more than the seeds at large (the settings most tied to it).

    py -I tools/rando_stress_report.py <out folder> [--examples 3]
"""
import argparse
import collections
import json
import os
import re
import sys


def kind(text):
    """a message made general: numbers, hashes and lists of names made one word"""
    t = re.sub(r"0x[0-9a-f]+|\b[0-9a-f]{16}\b", "H", text or "")
    t = re.sub(r"\d+(\.\d+)?", "N", t)
    t = re.sub(r"\b[A-Z][a-zA-Z]+(Temple|Cavern|Belly|Tree|Well|Ground|Castle)\b", "DUNGEON", t)
    t = re.sub(r"(DUNGEON, )+DUNGEON", "DUNGEONS", t)
    return t.strip()[:220]


def outcome(r):
    if r.get("process_exit") == "timeout":
        return "TIMEOUT", "over the time limit"
    if r.get("no_report"):
        return "NO REPORT", kind((r.get("tail") or "")[-300:])
    if r.get("crash"):
        return "CRASH", kind(r["crash"])
    if r.get("sweep_error"):
        return "SWEEP ERROR", kind(r["sweep_error"])
    if r.get("exit") not in (0, None):
        return "STOPPED", kind(r.get("exit_message") or "(exit %s, no message)" % r.get("exit"))
    if r.get("missing_gating") or r.get("never_gating"):
        return "LOGIC: GATING ITEM NOT REACHED", kind(" ".join(r.get("missing_gating") or []) + " | " + " ".join(r.get("never_gating") or []))
    if r.get("triforce_in_seed") and r.get("triforce_got", 0) < needed_pieces(r):
        return "LOGIC: TOO FEW TRIFORCE PIECES", "%s of %s reached" % (r.get("triforce_got"), needed_pieces(r))
    if r.get("never_reached"):
        return "LOGIC: SPOTS NEVER REACHED", kind(" ; ".join(sorted(r.get("blockers") or {})))
    if not r.get("placements"):
        return "OK, NOTHING PLACED", "(no placement: " + ("Chests Off" if r["settings"].get("rando_chests") == 0 else "?") + ")"
    return "OK", r.get("logic") == "on" and "logic on" or "logic off"


def needed_pieces(r):
    s = r["settings"]
    pieces = {1: 10, 2: 20, 3: 30, 4: 40, 5: 50}.get(s.get("rando_triforce_hunt", 0), 0)
    need = {0: pieces}.get(s.get("rando_triforce_need", 0), 5 * s.get("rando_triforce_need", 0))
    return min(need, pieces)


def tied(rows, everyone, top=6):
    """the setting values more common among rows than among everyone (lift), each with its share"""
    if not rows:
        return []
    out = []
    keys = sorted({k for r in everyone for k in r["settings"] if not k.startswith("_")})
    for k in keys:
        base = collections.Counter(str(r["settings"].get(k, 0)) for r in everyone)
        mine = collections.Counter(str(r["settings"].get(k, 0)) for r in rows)
        for v, c in mine.items():
            share, base_share = c / len(rows), base[v] / len(everyone)
            if share >= 0.8 and share > base_share * 1.3:
                out.append((share - base_share, "%s=%s (%d%% of these, %d%% of all)" % (k, v, 100 * share, 100 * base_share)))
    return [t for _, t in sorted(out, reverse=True)[:top]]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--examples", type=int, default=3)
    a = p.parse_args()
    rows = [json.loads(line) for line in open(os.path.join(a.out, "results.jsonl"), encoding="utf-8") if line.strip()]
    print("%d seeds: %d stopped after placement (dry run), %d written whole" % (len(rows), sum(not r["full"] for r in rows), sum(r["full"] for r in rows)))
    groups = collections.defaultdict(list)
    for r in rows:
        groups[outcome(r)].append(r)
    by_outcome = collections.Counter()
    for (o, _), rs in groups.items():
        by_outcome[o] += len(rs)
    for o, n in by_outcome.most_common():
        print("  %-34s %6d  (%.1f%%)" % (o, n, 100.0 * n / len(rows)))
    for mix in ("playable", "any", "max"):
        mine = [r for r in rows if r["settings"].get("_mix") == mix]
        if mine:
            ok = sum(1 for r in mine if outcome(r)[0].startswith("OK"))
            print("  %s settings: %d seeds, %d made (%.1f%%)" % (mix, len(mine), ok, 100.0 * ok / len(mine)))
    print()
    for (o, k), rs in sorted(groups.items(), key=lambda kv: (kv[0][0].startswith("OK"), -len(kv[1]))):
        print("== %s (%d): %s" % (o, len(rs), k))
        for t in tied(rs, rows):
            print("     with " + t)
        for r in rs[:a.examples]:
            print("     e.g. seed #%d (seed number %d, %s, %ss)%s" % (r["n"], r["seed"], "whole" if r["full"] else "dry", r.get("wall"),
                                                                  "  log: logs/seed-%d.log" % r["n"] if os.path.exists(os.path.join(a.out, "logs", "seed-%d.log" % r["n"])) else ""))
            if r.get("crash_trace") and o == "CRASH":
                print("       " + r["crash_trace"].strip().splitlines()[-3].strip()[:200])
    swept = [r for r in rows if outcome(r)[0] == "OK" and r.get("logic") == "on"]
    if swept:   # (every pair of two settings' values: in how many of the possible pairs did a seed get made and swept)
        import itertools
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, here)
        import rando_stress as RS
        settings = [(k, v) for k, v in RS.launcher_settings() if k not in ("rando_on", "rando_frogs")]
        possible = sum(len(a[1]) * len(b[1]) for a, b in itertools.combinations(settings, 2))
        seen = set()
        for r in swept:
            vals = [(k, r["settings"].get(k, 0)) for k, _ in settings]
            seen.update(itertools.combinations(vals, 2))
        print("\npairs of two settings' values in a seed made and swept with the logic: %d of %d (%.1f%%), over %d seeds" % (
            len(seen), possible, 100.0 * len(seen) / possible, len(swept)))
    walls = sorted((r.get("wall") or 0, r["n"]) for r in rows)
    if walls:
        print("\ntime per seed: median %.0fs, 95%% %.0fs, longest %.0fs (#%d)" % (walls[len(walls) // 2][0], walls[int(len(walls) * 0.95)][0], walls[-1][0], walls[-1][1]))
    lines = collections.Counter()
    for r in rows:
        for ln in set(kind(x) for x in r.get("lines") or []):
            lines[ln] += 1
    print("\nlines worth reading from the seed tool's output (by how many seeds said them):")
    for ln, n in lines.most_common(60):
        print("  %6d  %s" % (n, ln))


if __name__ == "__main__":
    main()
