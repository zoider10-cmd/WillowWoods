"""A Gerudo's Card that Link holds makes the fortress's Gerudo friendly (bug 189; share/design-gerudo-card.md).

The fortress never asks for the card: every Gerudo is a guard while the quest SageOfSpirit is at or before Step01, and the
rescue of the carpenters is what takes it to Step02. So a card from anywhere else (the Debug tab's, one day a chest's) did nothing: the owner, 2026-12-01, "added gerudo card doesnt seem to work".
Setting the list's step from outside does not move the guards (their test); the game's own step in an event of ours,
WillowGerudoCard, does (seen without a window with and without it, then by the owner with a window, 2026-12-02).

Now every seed has that event (tools/rando/rando_seed.py, no longer a trial's switch), and the game's side
(host/hos_main.c oot_gerudo_card) asks for it, each second, on a seed that has it, while Link holds the card and the quest is
still at Ready or Step01. Read from the sources: no game files, no game run.

python -I -B tests/test_rando_gerudo_card_held.py
"""
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import srccut   # noqa: E402

spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)
failed = 0


def check(ok, why):
    global failed
    if not ok:
        failed += 1
        print("FAIL: %s" % why)


def murmur3(text, seed_value=0):
    data = text.encode()
    h = seed_value
    for k in range(0, len(data) - 3, 4):
        w = int.from_bytes(data[k:k + 4], "little")
        w = w * 0xcc9e2d51 & 0xffffffff
        w = (w << 15 | w >> 17) & 0xffffffff
        h ^= w * 0x1b873593 & 0xffffffff
        h = (h << 13 | h >> 19) & 0xffffffff
        h = (h * 5 + 0xe6546b64) & 0xffffffff
    tail = data[len(data) & ~3:]
    if tail:
        w = int.from_bytes(tail, "little")
        w = w * 0xcc9e2d51 & 0xffffffff
        w = (w << 15 | w >> 17) & 0xffffffff
        h ^= w * 0x1b873593 & 0xffffffff
    h ^= len(data)
    h ^= h >> 16
    h = h * 0x85ebca6b & 0xffffffff
    h ^= h >> 13
    h = h * 0xc2b2ae35 & 0xffffffff
    return h ^ h >> 16


def main():
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    host = (ROOT / "host" / "hos_main.c").read_text(encoding="utf-8")
    # ---- the seed: the event in every seed, and seeds written before written again ----
    use = "gift_files[GERUDO_CARD_FLOW] = gerudo_card_flow("
    check(use in src, "the seed tool never makes the event")
    if use in src:
        block = src[src.rindex("\n    if ", 0, src.index(use)):src.index(use)]
        check("RANDO_TEST_GERUDO_CARD" not in block and "os.environ" not in block,
              "the event is still made only with the trial's switch: no seed in play has it")
    check(seed.FIXES_VERSION >= 119, "FIXES_VERSION not past 118: a seed written before has no event, and the card does nothing there")
    check(seed.GERUDO_CARD_EVENT == "WillowGerudoCard" and seed.GERUDO_CARD_FLOW == "Event/EventFlow/WillowGerudoCard.bfevfl.zs" and
          (seed.GERUDO_CARD_QUEST, seed.GERUDO_CARD_STEP) == ("SageOfSpirit", "Step02"), "the event's name, file or step changed: the game's side asks by them")
    # ---- the game's side ----
    check("static void oot_gerudo_card(Ctx *c, int64_t now, uint64_t actor) {" in host, "the game's side has no oot_gerudo_card")
    if "static void oot_gerudo_card(Ctx *c, int64_t now, uint64_t actor) {" not in host:
        print("FAIL")
        return 1
    body = srccut.block(host, "static void oot_gerudo_card(Ctx *c, int64_t now, uint64_t actor) {")
    defines = dict(re.findall(r"#define (OOT_CARD_\w+) +(0x[0-9a-f]+)u", host))
    want = {"OOT_CARD_STEP": murmur3("Step_SageOfSpirit"), "OOT_CARD_READY": murmur3("Ready"), "OOT_CARD_STEP01": murmur3("Step01"),
            "OOT_CARD_MET": murmur3("GerudoValley_Npc_Hylia_012_Adult_GarudoIntroduce")}
    for name, value in want.items():
        check(int(defines.get(name, "0"), 16) == value, "%s is %s, not %#010x (the name's hash)" % (name, defines.get(name), value))
    check((want["OOT_CARD_STEP"], want["OOT_CARD_READY"], want["OOT_CARD_STEP01"], want["OOT_CARD_MET"]) ==
          (0x19189e9d, 0x17bfaa46, 0xeb62add9, 0x8b637637), "this check's own hash is not the one the game's list was read with")
    check('#define OOT_CARD_EVENT "WillowGerudoCard"' in host and '"mods/rando-seed/romfs/Event/EventFlow/" OOT_CARD_EVENT ".bfevfl.zs"' in host,
          "the game's side does not ask for the seed's event by its name, or does not look for its file in the seed")
    check('#define OOT_CARD_ITEM "Item_Token_Gerudo"' in host and "oot_pouch_count(c, OOT_CARD_ITEM) <= 0" in body, "the card held is not what is asked")
    check("oot_check_count <= 0" in body, "it runs without a seed")
    check("step != OOT_CARD_READY && step != OOT_CARD_STEP01" in body, "it asks for the event at a step that is neither Ready nor Step01: the quest could go back")
    check("oot_event_playing(c)" in body and "0xef2b60c2u" in body, "the event is asked for during another event or a map's loading")
    check("oot_gamedata_set_bool(c, OOT_CARD_MET, 1)" in body,
          "the carpenters' boss's scene in front of the fortress is not marked done: it takes the quest to Step01 (design-gerudo-card.md)")
    check("oot_event_request(c, actor, OOT_CARD_EVENT)" in body, "the event is not asked for")
    check(re.search(r"asked_at \+ \d+LL", body) or "now - asked_at <" in body, "the event is asked for every second while it has not played yet")
    # (an ask at a save's load and one just before a map change were lost, and Link was jailed before a third: seen 2026-12-02)
    check("{ calm_since = 0; return; }" in body and "if (!calm_since) calm_since = now;" in body and "now - calm_since < 2000000000LL" in body,
          "the event is asked for without two seconds free of events and loading first: such an ask was lost")
    check("now - asked_at < 4000000000LL" in body, "a lost ask is not made again four seconds later")
    check(body.index("oot_pouch_count(c, OOT_CARD_ITEM)") < body.index("oot_event_request("), "the event is asked for before the card is looked for")
    check("oot_gerudo_card(c, now, actor);" in host[host.index("    oot_bottle_got(c, now);"):host.index("    oot_bottle_got(c, now);") + 300],
          "oot_gerudo_card is not run with the player's update, beside the bottle's repair")
    print("FAIL" if failed else "PASS: a Gerudo's Card held makes the fortress friendly")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
