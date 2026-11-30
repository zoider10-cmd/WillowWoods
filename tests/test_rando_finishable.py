"""What a review of whether seeds can be finished found (2026-11-29), each checked on its own:

- Dungeon keys: Own dungeon puts each dungeon's small keys in chests of that dungeon at random. The rules know no keys, so all of
  them can lie behind its own locked doors (20 of 24 real seeds of the Standard preset). Until they are placed by logic, no
  preset uses it, the presets are the same in both launchers, and the setting's help says so.
- Dodongo's Cavern behind the Spirit Temple's door (either age): being an adult is no way to the Desert Colossus. From placement
  51; a seed made before keeps its rules, and so its items.
- Child dungeons with Songs off: the Shadow Temple's door isn't one of those that move, and the tool stopped with a KeyError.
- From placement 51 too (the songs' rules ask for the song itself, and no longer for what its own lesson asks for; the others only
  ask for more):
  - the songs that the tables' rules name gate when they are shuffled (the Sun's Song, the Minuet and the Bolero counted as
    being at their own lessons), and a Gold Skulltula is never given one. The Tracker knows their letters. The Bolero is no way
    round Zelda's Letter or to the sticks: its warp is an adult's in the tables, and young Link's way on from there isn't shown
  - with the Songs off and the Door of Time open, what needs the Song of Time asks for what the three stones ask for
  - what the story holds back until a temple is done asks for what finishing that temple takes
  - with the Door of Time shut, a way that takes the stones' items takes the Silver Scale too, for Ruto's Letter (which counted as held)
  - with the small keys anywhere, what is in Ganon's Castle asks for the other dungeons' keys: its bridge waits on temples
  - a dear shelf's wallet goes through the progressive step (the first wallet found is always the smaller one)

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
    check("            ins = either_ways(at_door, ins, grown_way, placement)\n" in source, "main doesn't use it")
    check('if NOCTURNE not in PROGRESSION and "ShadowTemple" in door_access:' in source,
          "with Songs off, Child dungeons reads a door that doesn't move")
    check(source.count("placement >= FINISH_FROM") == 4 and seed.FINISH_FROM == 51, "a seed made before would take the new rules")
    named = set()
    for name in ("overworld_rules.json", "dungeon_rules.json", "dungeon_rules_25.json"):
        text = (ROOT / "tools" / "rando" / name).read_text(encoding="utf-8")
        named |= {item for (song, _), item in seed.DUNGEON_AP_ITEMS.items() if item in seed.SONG_ITEMS and '"%s"' % song in text}
    check(named <= seed.SONG_GATES | seed.SONG_MORE and seed.SONG_MORE == {seed.SUN, seed.MINUET, seed.BOLERO},
          "the tables name a song that doesn't gate: %s" % sorted(named - seed.SONG_GATES - seed.SONG_MORE))
    check(source.count("(tuple(SONG_GATES | SONG_MORE) if a.songs else ())") == 2 and "tuple(SONG_GATES)" not in source,
          "a Gold Skulltula can be given a song")

    check("\n    bolero = False" in source and "LETTER_BOLERO in PROGRESSION" not in source, "the Bolero, gating, opens a way for young Link")
    menu = (ROOT / "gpu" / "vk" / "vk_menu.cpp").read_text(encoding="utf-8")
    items = menu[menu.index("constexpr LogicItem kLogicItems[] = {"):]
    items = dict(re.findall(r'\{"([A-Z]{2})", "([^"]+)", \{', items[:items.index("\n};")]))
    for song, said in ((seed.SUN, "Sun's Song"), (seed.MINUET, "Minuet of Forest"), (seed.BOLERO, "Bolero of Fire")):
        code = seed.CHECK_CODES.get(song)
        check(code and items.get(code) == said, "the Tracker has no letters for the %s" % said)
    check(all(song in seed.CHECK_CODES for song in seed.SONG_GATES | seed.SONG_MORE), "a song that gates has no letters")
    check(len(set(seed.CHECK_CODES.values())) == len(seed.CHECK_CODES), "two items have the same letters")

    table, progression = seed.dungeon_table(), frozenset(seed.ADULT | {seed.SSC, seed.BOW, seed.HAM})
    stones = seed.ADULT | {seed.SSC}
    song = next(h for h, e in table.items() if e[0] and all("Song of Time" in way for way in e[0]))
    free = next(h for h, e in table.items() if e[0] and not any("Song of Time" in way for way in e[0]))
    either = next(h for h, e in table.items() if e[0] and any("Song of Time" in way for way in e[0]) and
                  not all("Song of Time" in way for way in e[0])) if any(
        any("Song of Time" in way for way in e[0]) and not all("Song of Time" in way for way in e[0]) for e in table.values() if e[0]) else None
    bow = frozenset((seed.BOW,))
    for h, area, want in ((song, "ForestTemple", bow | stones), (song, "FireTemple", bow | stones), (free, "ForestTemple", bow),
                          (either, "ForestTemple", bow), (free, "ShadowTemple", bow | stones), (free, "GerudoTrainingGround", bow | stones),
                          (free, "InsideGanonCastle", bow | stones), (song, "InsideTheDekuTree", bow), (song, None, bow)):
        if h is not None:
            check(seed.time_late(h, area, bow, progression) == want, "the Song of Time, %s" % area)
    check(seed.time_late(song, "ForestTemple", bow, frozenset((seed.BM,))) == bow | {seed.BM}, "a stone's item that the seed doesn't gate is asked for")
    check(seed.time_late(song, "ForestTemple", None, progression) is None, "a check with no rule gets one")
    check(set(seed.TEMPLE_BOSSES) >= {t for temples in seed.story_waits().values() for t in temples}, "a temple that is waited for has no boss")
    check(all(seed.boss_heart(name) for name in seed.TEMPLE_BOSSES.values()), "a temple's boss isn't known")
    late = source[source.index("    if placement >= FINISH_FROM and logic:\n"):][:2300]
    check("late = not a.songs and (a.open_door or a.door_song)" in late and "for h, temples in story_waits().items():" in late and
          "*(temple_done(d) for d in temples if d in TEMPLE_BOSSES)" in late and "made = skull_door(step(made), hh, d)" in late,
          "main doesn't ask for them")
    check('nuts = gift_hash("scrub_nuts")' in late and "frozenset(way) | {BB}" in late, "the Lost Woods' nut scrub doesn't ask for his grotto's bombs")
    grown, child = frozenset((seed.BB, seed.BM, seed.BOW)), frozenset((seed.BB, seed.SL))
    made = seed.shut_door(seed.Either((grown, child)), frozenset((seed.SSC,)))
    check({frozenset(w) for w in made} == {grown | {seed.SSC}, child}, "a way of an adult asks for no Silver Scale, or a child's does")
    check(seed.shut_door(grown, frozenset()) == grown and seed.shut_door(None, frozenset((seed.SSC,))) is None,
          "the Silver Scale is asked for where it doesn't gate, or a check with no rule gets one")
    check("if not a.open_door and not a.door_song:" in late and "needs = {h: shut_door(n, PROGRESSION) for h, n in needs.items()}" in late,
          "main doesn't use shut_door")
    castle = [["an item"], seed.Either((frozenset(("one",)), frozenset(("two",))))]
    sets = {"ForestTemple": frozenset(("f1", "f2")), "SpiritTemple": frozenset(("s1",)), "InsideGanonCastle": frozenset(("g1",))}
    check(seed.castle_keys(frozenset(castle[0]), sets) == {"an item", "f1", "f2", "s1"}, "the castle doesn't ask for the temples' keys, or asks for its own")
    made = seed.castle_keys(castle[1], sets)
    check({frozenset(w) for w in made} == {frozenset(("one", "f1", "f2", "s1")), frozenset(("two", "f1", "f2", "s1"))}, "not each way of it does")
    check(seed.castle_keys(None, sets) is None, "a check of the castle with no rule gets one")
    check('if area == "InsideGanonCastle" and placement >= FINISH_FROM:\n                    needs[h] = castle_keys(needs[h], key_sets)' in source,
          "main doesn't use castle_keys")
    shelf = source[source.index("made = None if made is None else each(lambda w: w | wallet_need(shelf_prices[h]), made)"):][:420]
    check("placement >= FINISH_FROM" in shelf and "made = step(made)" in shelf, "a shelf's wallet misses the progressive step")
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("seeds that can't be finished: %d checks failed" % len(failed))
    print("PASS: what the review of unfinishable seeds found")


if __name__ == "__main__":
    main()
