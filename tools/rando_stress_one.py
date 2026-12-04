"""One seed of the stress test (tools/rando_stress.py): the seed tool's main() run in this process, with its placement
watched, then a sweep of the whole game with the seed's real placement.

    py -I tools/rando_stress_one.py <romfs> --game <a scratch game folder> [--dry-run] [the seed tool's own arguments]

The seed tool reads the scratch folder's hookshot_options.ini (written by the stress test). Its place() is wrapped: after
it returns, every spot of the seed gives its item (the shuffled one, or its own where it stays), and the sweep starts
from a new game with the starting items and collects every spot whose rule (the same rules the seed tool used) is met,
again and again, until nothing more comes. Then it says, as one line "STRESS: {json}":
  - the gating items (PROGRESSION, with the keys of Small keys: Anywhere) the seed has and the sweep never got;
  - how many spots the sweep never reached, and which items lie in them (by kind);
  - Triforce Hunt: how many pieces the sweep got, against the number required.
What the seed tool prints, and its exit, are left as they are. Nothing of the game leaves the PC: this reads the game's
files the seed tool reads, in the scratch folder the stress test made.
"""
import collections
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "rando"))
import rando_seed as R  # noqa: E402

REPORT = {"placements": 0}
START_HELD = set()


def sweep(spots, needs, gives, fixed_more):
    """(what the sweep got (a Counter of items), the spots it never reached)"""
    placed = []
    for h, s in spots.items():
        item = gives.get(h, s[1])
        need = needs.get(h) if needs else None
        placed.append((h, R.NONE if need is None else need, item))
    have = set(START_HELD)   # (the starting items: Link has them from a new game's start)
    count = collections.Counter()
    got = [False] * len(placed)
    marks = lambda: R.counted_as(have | R.token_marks(count[R.TOKEN]))
    have |= marks()
    grew = True
    while grew:
        grew = False
        current = marks()
        for k, (h, need, item) in enumerate(placed):
            if not got[k] and R.met(need, current):
                got[k] = True
                count[item] += 1
                have.add(item)
                grew = True
        for k, (need, item) in enumerate(list(fixed_more or ())):
            key = ("fixed", k)   # (by its place in the list: two kept tokens may share one rule)
            if key not in have and R.met(need, current):
                have.add(key)
                have.add(item)
                count[item] += 1
                grew = True
    never = [placed[k] for k in range(len(placed)) if not got[k]]
    final = marks()
    blockers = collections.Counter()   # (for each spot never reached: what its nearest way still lacks)
    for h, need, item in never:
        ways = list(need) if isinstance(need, R.Either) else [need]
        lack = min((frozenset(w) - final for w in ways), key=lambda m: (len(m), sorted(map(str, m))))
        blockers[" + ".join(sorted(map(str, lack))) or "(nothing: met at the end)"] += 1
    REPORT["blockers"] = dict(blockers.most_common(10))
    return count, never


def watched_place(original):
    def place(rng, spots, which, keys_mode, needs=None, *args, **kwargs):
        gives, stays, spheres = original(rng, spots, which, keys_mode, needs, *args, **kwargs)
        REPORT["placements"] += 1
        import hashlib   # (the placement's fingerprint: every spot's item, for the settings that promise to move none)
        REPORT["placement"] = hashlib.sha1(repr(sorted((str(h), str(gives.get(h, s[1]))) for h, s in spots.items())).encode()).hexdigest()[:16]
        try:
            fixed_more = kwargs.get("fixed_more") or (args[6] if len(args) > 6 else ())
            if needs is None:
                REPORT["logic"] = "off"
                return gives, stays, spheres
            in_spots = {gives.get(h, sp[1]) for h, sp in spots.items()}
            # (what the game gives where it always has, not a spot of this seed: an unshuffled lesson's song, a gift's or a
            #  dungeon ending's item, each by its own rule, when no spot of the seed gives that item)
            kept_gifts = [(g.need, g.item) for g in tuple(R.SONGS) + tuple(R.GIFTS) + tuple(R.REWARDS) if g.item not in in_spots]
            REPORT["kept_gifts"] = len(kept_gifts)
            count, never = sweep(spots, needs, gives, list(fixed_more or ()) + kept_gifts)
            progression = getattr(R, "PROGRESSION")
            in_seed = collections.Counter(gives.get(h, s[1]) for h, s in spots.items())
            missing = sorted(i for i in in_seed if i in progression and count[i] < 1)
            stuck = collections.Counter(item for h, need, item in never)
            stuck_areas = collections.Counter(spots[h][0] for h, need, item in never)
            REPORT.update({
                "logic": "on", "spots": len(spots), "shuffled": len(gives),
                "missing_gating": missing,
                "never_reached": len(never),
                "never_items": dict(stuck.most_common(12)),
                "never_gating": sorted(i for i in stuck if i in progression),
                "never_areas": dict(stuck_areas.most_common(8)),
                "triforce_got": count.get(getattr(R, "TRIFORCE_ITEM", "Item_TriforcePiece"), 0),
                "triforce_in_seed": in_seed.get(getattr(R, "TRIFORCE_ITEM", "Item_TriforcePiece"), 0),
            })
        except Exception as e:   # (the sweep's own fault: said, the seed tool goes on)
            REPORT["sweep_error"] = "%s: %s" % (type(e).__name__, e)
            REPORT["sweep_trace"] = traceback.format_exc()[-1500:]
        return gives, stays, spheres
    return place


def main():
    start = time.time()
    R.place = watched_place(R.place)
    game = sys.argv[sys.argv.index("--game") + 1] if "--game" in sys.argv else None
    if game:   # (the starting items of the options file: rando_start_items)
        START_HELD.update(R.start_held(R.start_codes(R.start_option(game))))
        REPORT["start_held"] = len(START_HELD)
    sys.argv = [os.path.join(HERE, "rando", "rando_seed.py")] + sys.argv[1:]
    code = 0
    try:
        R.main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, int) and e.code is not None:
            REPORT["exit_message"] = str(e.code)[:600]
    except BaseException as e:   # (a crash of the seed tool: the finding)
        code = 99
        REPORT["crash"] = "%s: %s" % (type(e).__name__, str(e)[:400])
        REPORT["crash_trace"] = traceback.format_exc()[-3000:]
    REPORT["exit"] = code
    REPORT["seconds"] = round(time.time() - start, 1)
    sys.stdout.flush()
    print("STRESS: " + json.dumps(REPORT, sort_keys=True))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
