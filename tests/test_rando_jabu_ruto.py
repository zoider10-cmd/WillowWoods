"""An adult throws Ruto (the owner, 2026-12-03, in play: "pushing R2 to throw just causes him to drop her"; bug 199).

The adult's animations have no Ruto clips (the child's have Lift_Up_Ruto, Lift_Throw_Ruto, Pose_Ruto and the rest: the game
never lets an adult into Jabu-Jabu's belly), and a throw is let go by a mark in the throw's clip: with no clip she fell
behind him (seen without a window on the owner's save). Each age has its own animation graph (AS/Player_*.root.asb), which
names the clips; the seed makes the adult's graph name the bomb's clips, which he has, where it named Ruto's (the names are
of the same length: the file's size and layout stay). Seen without a window: lifted, thrown ahead, "Aim carefully!".

Game-free: the seed's function on a made-up graph, and the seed tool's own text read.
- every Ruto clip's name of ADULT_RUTO_CLIPS becomes the bomb's, the file the same size, nothing else changed;
- the child's clip names it leaves alone are not in the list (Damage_Though_Ruto: neither age has a clip of it);
- a graph without one of the names, with a name twice, or without the bomb's twin stops the seed;
- done twice changes nothing more; every seed gets it, seeds made before are written again, and it comes before the
  low-health warning's edit of the same file (which reads what is there).

    python -I -B tests/test_rando_jabu_ruto.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def graph(names):
    return b"ASB \x1b\x04\x00\x00" + b"\x07" * 24 + b"\0" + b"".join(n.encode() + b"\0" for n in names) + b"\x05" * 16


def main():
    for name in ("adult_ruto_graph", "ADULT_RUTO_CLIPS", "ADULT_RUTO_FILE"):
        if not hasattr(S, name):
            print("FAIL: the seed tool has no %s" % name)
            return 1
    clips = list(S.ADULT_RUTO_CLIPS)
    check(len(clips) == 12 and all("Ruto" in c for c in clips) and "Lift_Throw_Ruto" in clips and "Lift_Up_Ruto" in clips and
          "Pose_Ruto" in clips and not any(c.startswith("Damage_") for c in clips),
          "the clips are not the adult's twelve missing ones (the lift's nine and the three poses)")
    check(S.ADULT_RUTO_FILE == "AS/Player_Adult.root.asb.zs", "the file is not the adult's animation graph")
    twins = [c.replace("Ruto", "Bomb") for c in clips]
    others = ["Damage_Though_Ruto", "Lift_Throw_Rock", "IsCautionLife"]
    was = graph(others + clips + twins)
    now = S.adult_ruto_graph(was)
    check(len(now) == len(was), "the graph's size changed")
    check(not any(c.encode() + b"\0" in now for c in clips), "a Ruto clip's name is left")
    check(all(now.count(t.encode() + b"\0") == 2 for t in twins), "a clip's name is not the bomb's now")
    check(all(o.encode() + b"\0" in now for o in others), "another name was changed")
    diff = [i for i in range(len(was)) if was[i] != now[i]]
    check(len(diff) == 4 * len(clips), "more than the names' four letters changed (%d bytes)" % len(diff))
    check(S.adult_ruto_graph(now) == now, "done twice, it changes the graph again")
    for bad, what in ((graph(others + clips[1:] + twins), "a graph without one of the names (and not all done)"),
                      (graph(others + clips + clips[:1] + twins), "a name twice"),
                      (graph(others + clips + twins[1:]), "a graph without a bomb's twin"),
                      (b"XXXX" + was[4:], "a file that is no animation graph")):
        try:
            S.adult_ruto_graph(bad)
            check(False, "%s: the seed went on" % what)
        except ValueError:
            pass
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    at, low = seed.find("flag_files[rel] = adult_ruto_graph("), seed.find("flag_files[rel] = low_health_graph(")
    check(0 < at < low, "every seed does not swap the clips, or not before the low-health warning's edit of the same file")
    check(S.FIXES_VERSION >= 125, "seeds made before are not written again")
    print("FAIL" if failed else "PASS: an adult's Ruto clips are the bomb's")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
