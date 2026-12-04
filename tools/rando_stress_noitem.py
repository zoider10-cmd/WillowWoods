"""The stress test's "moves no item" check: every setting the launcher says moves no item (NoItemKeys in
launcher/Launcher.cs: changed on a save being played, the seed written again as it was) is changed alone on seeds of
random settings, and the placement must be the same, spot by spot (rando_stress_one.py's fingerprint). The launcher's
own exception (bug 165): Either age's swords and items do move items where Dungeon entrances or Boss shuffle is on
(DoorKeys); those seeds are counted apart.

    py -I tools/rando_stress_noitem.py --romfs <the game's romfs> --out <folder> [--bases 20] [--workers 4]

Writes <out>/noitem.jsonl (a line per pair) and prints each setting's result.
"""
import argparse
import concurrent.futures
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rando_stress as RS  # noqa: E402


def no_item_keys():
    text = open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8-sig").read()
    block = text[text.index("NoItemKeys = new HashSet<string> {"):]
    block = block[:block.index("};")]
    doors = text[text.index("DoorKeys = {"):]
    doors = doors[:doors.index("};")]
    # (and Jabu-Jabu as an adult, which the seed tool too puts on the stamp's second line: moves no item)
    return re.findall(r'"(rando_\w+)"', block) + ["rando_jabu_adult"], re.findall(r'"(rando_\w+)"', doors)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--romfs", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--bases", type=int, default=20)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--seed", type=int, default=5)
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    keys, door_keys = no_item_keys()
    rows = dict(RS.launcher_settings())
    rng = random.Random(a.seed)
    starts = RS.start_codes()
    base_lines = open(os.path.join(a.out, "base_options.ini"), encoding="utf-8-sig").read().splitlines()
    RS.PLAYABLE = 1.0
    jobs = []
    for b in range(a.bases):
        settings = RS.draw(rng, list(rows.items()), starts, {"rando_heart_pieces": 1})   # (Boss shuffle needs the hearts: a base that is made)
        seed = rng.randrange(1, 2 ** 31)
        jobs.append({"n": 100000 + b * 100, "seed": seed, "settings": settings, "full": False, "base": b, "key": None})
        for k, key in enumerate(keys):
            if key not in rows:
                continue
            other = [v for v in rows[key] if v != settings.get(key, 0)]
            changed = dict(settings)
            changed[key] = rng.choice(other)
            jobs.append({"n": 100000 + b * 100 + k + 1, "seed": seed, "settings": changed, "full": False, "base": b, "key": key,
                         "was": settings.get(key, 0), "now": changed[key]})
    print("no-item check: %d settings, %d bases, %d seeds" % (len(keys), a.bases, len(jobs)), flush=True)
    results = {}
    with concurrent.futures.ThreadPoolExecutor(a.workers) as pool, open(os.path.join(a.out, "noitem.jsonl"), "a", encoding="utf-8") as out:
        for rec in pool.map(lambda j: RS.run_one(j, a.romfs, a.out, base_lines, 900), jobs):
            out.write(json.dumps(rec, sort_keys=True) + "\n")
            out.flush()
            results[rec["n"]] = rec
    by_key = {}
    for rec in results.values():
        if rec.get("key") is None:
            continue
        base = results.get(100000 + rec["base"] * 100)
        if not base or not base.get("placement") or not rec.get("placement"):
            verdict = "not compared (a seed not made)"
        elif base["placement"] == rec["placement"]:
            verdict = "same"
        else:
            doors = any(rec["settings"].get(d) for d in door_keys)
            verdict = "MOVED (doors or bosses shuffled: the launcher's known exception)" if doors and rec["key"] in ("rando_ageless", "rando_ageless_items") else "MOVED"
        by_key.setdefault(rec["key"], []).append((verdict, rec["was"], rec["now"], rec["base"]))
    for key in sorted(by_key):
        counts = {}
        for v, *_ in by_key[key]:
            counts[v] = counts.get(v, 0) + 1
        flag = "  <-- " if any(v == "MOVED" for v, *_ in by_key[key]) else ""
        print("%-28s %s%s" % (key, ", ".join("%s %d" % kv for kv in sorted(counts.items())), flag))
        for v, was, now, b in by_key[key]:
            if v == "MOVED":
                print("    base %d: %s -> %s moved items" % (b, was, now))


if __name__ == "__main__":
    main()
