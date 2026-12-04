"""The randomizer's stress test (the owner, 2026-12-03: "stress test every setting the best you can, make 10000's of test
seeds, look for any odd or unique errors ... logic test every combination"). Seeds with random settings, many at once,
each in a scratch game folder of its own (never the owner's), each run by tools/rando_stress_one.py (the seed tool, its
placement watched and swept). Results go to <out>/results.jsonl, a line per seed: its settings, its seed number, the
seed tool's exit and stop message, a crash's trace, the sweep's findings, lines worth reading from its output, and the
time it took. tools/rando_stress_report.py groups them.

    py -I tools/rando_stress.py --romfs <the game's romfs> --out <folder> [--workers 14] [--hours 1] [--full-every 15]
                                [--seed 1] [--fixed key=value,...]

Every randomizer setting the launcher has (its rows, read from launcher/Launcher.cs) is drawn at random from its values
for each seed; rando_on is 1. --fixed holds some. A seed in --full-every is written whole (the files too: the stages
after placement); the others stop after placement (--dry-run). Stops after --hours, or with a file named STOP in <out>.
"""
import argparse
import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LINES_KEPT = re.compile(r"warning|note:|could not|couldn't|not found|nothing left|too few|tried again|no arrangement|"
                        r"isn't|is not|missing|error|fail|nothing written|refus|instead|left out|skipped", re.I)


LOCAL = threading.local()
NAMES, NAMES_LOCK = [], threading.Lock()


def launcher_settings():
    """[(key, [values])] of the launcher's randomizer rows"""
    text = open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8-sig").read()
    rows = re.findall(r'new object\[\] \{ "(rando_\w+)", "[^"]*", new\[\] \{ [^}]* \}, new\[\] \{ ([^}]*) \}', text)
    return [(k, [int(v) for v in vals.split(",")]) for k, vals in rows]


def start_codes():
    sys.path.insert(0, os.path.join(HERE, "rando"))
    import rando_seed as R   # (its START_ITEMS: the codes a new game may start with)
    return list(R.START_ITEMS)


PLAYABLE = 0.6
PROFILE = "mixed"


def draw(rng, rows, starts, fixed):
    """one seed's settings"""
    got = {}
    for key, values in rows:
        if key == "rando_on":
            got[key] = 1
        elif key == "rando_no_logic":
            got[key] = 1 if rng.random() < 0.06 else 0   # (mostly with the logic: the logic is what is tested)
        else:
            got[key] = rng.choice(values)
    if PROFILE == "max":   # (as much of the game under the logic as the settings allow, each shuffle at one of its fullest)
        got.update({"rando_chests": 3, "rando_major": 1, "rando_no_logic": 0, "rando_skulltulas": 3, "rando_quests": 1,
                    "rando_light_arrows": 1, "rando_songs": rng.choice([1, 2, 3]), "rando_heart_pieces": 1, "rando_shops": rng.choice([1, 2, 3]),
                    "rando_shop_shelves": rng.choice([0, 1]), "rando_scrubs": rng.choice([1, 2]), "rando_dungeon_rewards": rng.choice([1, 2]),
                    "rando_keys": 2, "rando_magic": 1, "rando_letter": 1, "rando_open_door": rng.choice([1, 2]), "rando_master_sword": 1,
                    "rando_ocarinas": 1, "rando_gerudo_card": 1, "rando_pots": 1, "rando_maps": 1, "rando_boss_keys": 1,
                    "rando_sword_shield": 1, "rando_entrances": rng.choice([0, 1, 2, 3]), "rando_boss_shuffle": rng.choice([0, 1])})
        got["_mix"] = "max"
    elif rng.random() < PLAYABLE:   # (a seed of the logic's: every chest and the major items in it, the rest at random)
        got.update({"rando_chests": 3, "rando_major": 1, "rando_no_logic": 0})
        got["_mix"] = "playable"
    else:
        got["_mix"] = "any"
    if rng.random() < 0.25:
        got["rando_start_items"] = ",".join(sorted(rng.sample(starts, rng.randint(1, min(6, len(starts))))))
    got.update(fixed)
    return got


def options_text(base_lines, setting):
    lines = [x for x in base_lines if not x.partition("=")[0].strip().startswith("rando_")]
    lines += ["%s=%s" % (k, v) for k, v in sorted(setting.items()) if not k.startswith("_")]
    return "\n".join(lines) + "\n"


def run_one(job, romfs, out, base_lines, timeout):
    if not hasattr(LOCAL, "name"):   # (each thread a scratch game folder of its own, for good)
        with NAMES_LOCK:
            LOCAL.name = "w%02d" % len(NAMES)
            NAMES.append(LOCAL.name)
    worker = LOCAL.name
    folder = os.path.join(out, "games", worker)
    # (a folder of its own, with nothing of the seed before: a seed left there (its check rules' file) is read by the next
    #  seed's first go, which then placed otherwise than in a new folder. Found 2026-12-04; the real tool's two goes come out
    #  the same either way)
    shutil.rmtree(os.path.join(folder, "mods"), ignore_errors=True)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "hookshot_options.ini"), "w", encoding="utf-8", newline="\n") as f:
        f.write(options_text(base_lines, job["settings"]))
    cmd = [sys.executable, "-I", os.path.join(HERE, "rando_stress_one.py"), romfs, "--game", folder, "--seed", str(job["seed"])]
    if not job["full"]:
        cmd.append("--dry-run")
    start = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
        text, code = p.stdout + p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        text, code = ((e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")), "timeout"
    rec = dict(job)
    rec["wall"] = round(time.time() - start, 1)
    rec["process_exit"] = code
    found = [ln for ln in text.splitlines() if ln.startswith("STRESS: ")]
    if found:
        rec.update(json.loads(found[-1][8:]))
    else:
        rec["no_report"] = True
        rec["tail"] = text[-3000:]
    kept = []
    for ln in text.splitlines():
        if LINES_KEPT.search(ln) and not ln.startswith("STRESS: ") and ln not in kept:
            kept.append(ln[:300])
    rec["lines"] = kept[:40]
    bad = rec.get("crash") or rec.get("no_report") or rec.get("sweep_error") or rec.get("missing_gating") or rec.get("never_gating") \
        or code == "timeout" or (rec.get("exit") not in (0, None))
    if bad:   # (the whole output kept for a seed worth reading)
        os.makedirs(os.path.join(out, "logs"), exist_ok=True)
        with open(os.path.join(out, "logs", "seed-%d.log" % job["n"]), "w", encoding="utf-8") as f:
            f.write(json.dumps(job["settings"], sort_keys=True) + "\n\n" + text)
    return rec


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--romfs", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=14)
    p.add_argument("--hours", type=float, default=1.0)
    p.add_argument("--full-every", type=int, default=15)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--fixed", default="")
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--limit", type=int, default=0, help="stop after so many seeds (0: by --hours)")
    p.add_argument("--profile", default="mixed", choices=("mixed", "max"), help="max: every shuffle on at one of its fullest, the rest at random")
    a = p.parse_args()
    global PROFILE
    PROFILE = a.profile
    os.makedirs(a.out, exist_ok=True)
    rows = launcher_settings()
    starts = start_codes()
    fixed = {}
    for part in filter(None, a.fixed.split(",")):
        k, _, v = part.partition("=")
        fixed[k.strip()] = int(v) if v.strip().lstrip("-").isdigit() else v.strip()
    base = os.path.join(a.out, "base_options.ini")
    base_lines = open(base, encoding="utf-8-sig").read().splitlines() if os.path.exists(base) else []
    rng = random.Random(a.seed)
    done_before = 0
    results = os.path.join(a.out, "results.jsonl")
    if os.path.exists(results):
        done_before = sum(1 for _ in open(results, encoding="utf-8"))
    end = time.time() + a.hours * 3600
    lock = threading.Lock()
    n = done_before

    def jobs():
        nonlocal n
        while time.time() < end and not os.path.exists(os.path.join(a.out, "STOP")) and (not a.limit or n - done_before < a.limit):
            n += 1
            yield {"n": n, "seed": rng.randrange(1, 2 ** 31), "settings": draw(rng, rows, starts, fixed),
                   "full": a.full_every > 0 and n % a.full_every == 0}

    print("stress: %d settings, %d workers, until %s" % (len(rows), a.workers, time.strftime("%H:%M", time.localtime(end))), flush=True)
    with concurrent.futures.ThreadPoolExecutor(a.workers) as pool, open(results, "a", encoding="utf-8") as out:
        running = set()
        it = jobs()
        for job in it:
            running.add(pool.submit(run_one, job, a.romfs, a.out, base_lines, a.timeout))
            if len(running) >= a.workers * 2:
                finished, running = concurrent.futures.wait(running, return_when=concurrent.futures.FIRST_COMPLETED)
                for f in finished:
                    with lock:
                        out.write(json.dumps(f.result(), sort_keys=True) + "\n")
                        out.flush()
        for f in concurrent.futures.as_completed(running):
            out.write(json.dumps(f.result(), sort_keys=True) + "\n")
            out.flush()
    print("stress: done, %d seeds in all" % (n), flush=True)


if __name__ == "__main__":
    main()
