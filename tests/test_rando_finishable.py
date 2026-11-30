"""What a review of whether seeds can be finished found (2026-11-29), each checked on its own:

- Dungeon keys: Own dungeon puts each dungeon's small keys in chests of that dungeon at random. The rules know no keys, so all of
  them can lie behind its own locked doors (20 of 24 real seeds of the Standard preset). Until they are placed by logic, no
  preset uses it, the presets are the same in both launchers, and the setting's help says so.
- Dodongo's Cavern behind the Spirit Temple's door (either age): being an adult is no way to the Desert Colossus. From placement
  51; a seed made before keeps its rules, and so its items.
- Child dungeons with Songs off: the Shadow Temple's door isn't one of those that move, and the tool stopped with a KeyError.

It doesn't check that a seed can be finished.

python -I -B tests/test_rando_finishable.py
"""
import importlib.util
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = []
sys.path[:0] = [str(ROOT / "tools" / "rando"), str(ROOT / "builder" / "linux")]
import willow_layout as layout  # noqa: E402
spec = importlib.util.spec_from_file_location("rando_seed_finishable", ROOT / "tools" / "rando" / "rando_seed.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)


def main():
    failed = []

    def check(ok, what):
        if not ok:
            failed.append(what)
    launcher = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
    block = launcher[launcher.index("Dictionary<string, int>[] Presets = {"):]
    block = block[:block.index("\n    };")]
    windows = [{k: int(v) for k, v in re.findall(r'\{ "(rando_\w+)", (\d+) \}', part)} for part in block.split("new Dictionary<string, int> {")[1:]]
    linux = [dict(values) for _, values in layout.PRESETS]
    check(len(windows) == 3 and windows == linux, "the presets aren't the same in both launchers")
    for name, values in zip((p[0] for p in layout.PRESETS), windows + linux):
        check(values.get("rando_keys", 0) != 1, "a preset uses Own dungeon (%s)" % name)
    row = launcher[launcher.index('new object[] { "rando_keys", "Dungeon keys"'):][:1200]
    table = (ROOT / "gpu" / "vk" / "oot_rando.h").read_text(encoding="utf-8")
    check("may be impossible to finish" in table[table.index('"Small keys and Boss Keys.'):][:400], "Linux's help (oot_rando.h) doesn't say it")
    check("may be impossible to finish" in row, "Dungeon keys' help doesn't say what Own dungeon can do")

    adult, desert = [["being an adult"]], [["across the desert"], ["the Requiem"]]
    for door, placement, want in ((seed.SPIRIT, seed.PLACEMENT, desert), (seed.SPIRIT, 50, desert + adult), (seed.SPIRIT, 49, desert + adult),
                                  ("DekuTree", seed.PLACEMENT, desert + adult)):
        got = seed.either_ways(door, desert, adult[0], placement)
        check(got == want, "%s's door at placement %d, for either age: %s, not %s" % (door, placement, got, want))
    check(seed.PLACEMENT >= seed.SPIRIT_EITHER_FROM == 51, "a seed made before would take the new rule")
    source = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check("            ins = either_ways(door, ins, grown_way, placement)\n" in source, "main doesn't use it")
    check('if NOCTURNE not in PROGRESSION and "ShadowTemple" in door_access:' in source,
          "with Songs off, Child dungeons reads a door that doesn't move")
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("seeds that can't be finished: %d checks failed" % len(failed))
    print("PASS: what the review of unfinishable seeds found")


if __name__ == "__main__":
    main()
