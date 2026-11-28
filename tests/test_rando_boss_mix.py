"""Boss shuffle with Twinrova, and the child's and adult's bosses mixed (the owner's logic list, item 12, 2026-11-28;
placement 50, BOSS_MIX_FROM).

Twinrova joins the adult's bosses: her room's request (SageOfSpirit_BossStart) sends Link on, and sent to her he arrives
at StartPos_SageOfSpirit with her fight booted (her temple's entry scene marked played, as the Fire and Water Temples').
With Either age's items the two groups mix: a boss is fought by whoever reaches the room, with the lent items; Twinrova
is never fought from a room young Link reaches (his Mirror Shield not seen working), nor Volvagia without Either age's
tunics. Barinade stays (his door's shutter starts the fight; his warp needs Ruto). Seen without a window (a test's
switch): adult Link from Phantom Ganon's room into Twinrova's fight and back the other way; adult Link into King
Dodongo's; young Link into Gohma's and into Morpha's (her water arm caught him). NOT SEEN: a blue warp after young Link
beats an adult's boss. Checked by the shuffle, the table and by source. No game files.

python -I -B tests/test_rando_boss_mix.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = False


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def main():
    SP, FIRE = S.BOSS_SPIRIT, "FireTemple"
    check(S.BOSS_MIX_FROM == 50 <= S.PLACEMENT and S.BOSS_NO_CHILD == (SP,) and S.BOSS_TUNIC == (FIRE,), "the placement or the bosses kept from young Link")
    check(S.BOSS_ROOMS[SP] == ("SageOfSpirit_BossStart", "StartPos_SageOfSpirit", "HavePlayedEvent.Goto_SpritTemple") and "InsideJabuJabuBelly" not in S.BOSS_ROOMS,
          "Twinrova's room, or Barinade's there")
    check(all(S.boss_shuffle(s) == S.boss_shuffle(s, True, True, None) for s in range(40)), "seeds made before: the bosses' rooms moved")
    plain = [S.boss_shuffle(s, True, True, None, True) for s in range(300)]
    check(all(set(f) == set(S.BOSS_CHILD + S.BOSS_ADULT + (SP,)) and {f[r] for r in S.BOSS_CHILD} == set(S.BOSS_CHILD) for f in plain)
          and {f[SP] for f in plain} == set(S.BOSS_ADULT + (SP,)), "Twinrova among the adult's, the groups apart")
    for tunics in (False, True):
        mixed = [S.boss_shuffle(s, True, True, None, True, True, tunics) for s in range(400)]
        young = {f[r] for f in mixed for r in S.BOSS_CHILD}
        check(SP not in young and (FIRE in young) == tunics and {"ForestTemple", "WaterTemple", "ShadowTemple"} <= young,
              "mixed (tunics %s), the bosses fought from young Link's rooms: %s" % (tunics, sorted(young)))
        check(any(f[r] in S.BOSS_CHILD for f in mixed for r in S.BOSS_ADULT + (SP,)), "mixed: a child's boss never fought from an adult's room")
    # (young Link's rooms: the child's, unless Dungeon entrances gave one to adult Link)
    only = [S.boss_shuffle(s, True, True, None, True, True, False, ("DodongoCavern",)) for s in range(300)]
    check(any(f["InsideTheDekuTree"] == SP for f in only) and not any(f["DodongoCavern"] == SP for f in only), "the rooms young Link reaches are not taken as given")
    src = open(S.__file__, encoding="utf-8").read()
    main_src = src[src.index("\ndef main():"):]
    for line in ("boss_mix = placement >= BOSS_MIX_FROM and not a.no_logic",
                 'child_rooms = tuple(room for room in BOSS_CHILD if room not in moved_to or who_does(room, moved_to[room]) != "adult")',
                 "boss_mix, boss_mix and bool((a.ageless or 0) & 2), bool((a.ageless or 0) & 4), child_rooms) if a.boss_shuffle else {}"):
        check(line in main_src, "the main part lacks: %s" % line)
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    check('{"SpiritTemple", "CA", {0.0f, 135.0f, -121.3f}, "SageOfSpirit_BossStart", 0x5ef2693au},' in host and S.murmur3(b"HavePlayedEvent.Goto_SpritTemple") == 0x5ef2693a,
          "the Debug tab's Twinrova does not mark the temple's entry scene played, as Boss shuffle's way there does")
    print("FAIL" if failed else "PASS: Twinrova in Boss shuffle, and the child's and adult's bosses mixed with Either age's items")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
