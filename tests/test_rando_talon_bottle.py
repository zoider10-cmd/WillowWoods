"""Talon's bottle of Lon Lon Milk is a check (placement 53, the owner 2026-12-02: "making the lon lon ranch bottle
filled with milk ... shuffled", part of Quest rewards). Read in the game's flow Minigame_FindOutCucco: the first win
hands over a new bottle, filled (step 262: NpcCommon_HandOver_NpcToPlayer_NoDisplay, Item_Bottle_Milk); a later win
pours milk into an empty bottle (step 190: ..._EmptyBottle) and Talon sells milk (step 261: GetInEventInBottle), both
naming the same item in the same flow. So the gift is told apart by the sub-flow its call names, and only that call
gives the seed's item. The milk bottle is a gating item that counts as a bottle for the rules. Game-free."""
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rando_seed as S  # noqa: E402
from test_rando_scrubs import flow, given, text_file  # noqa: E402

failed = []
HAND_OVER = "NpcCommon_HandOver_NpcToPlayer_NoDisplay"
MILK = "Item_Bottle_Milk"


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def calls_named(data, names):
    """the flow with each call's (a kind 4 event's) entry name set: {event: name}, as the game's files have it at +0x20"""
    out = bytearray(data)
    chart = struct.unpack_from("<Q", out, struct.unpack_from("<Q", out, 0x28)[0])[0]
    events = struct.unpack_from("<Q", out, chart + 0x30)[0]
    for i, name in names.items():
        out += bytes(-len(out) % 8)
        at = len(out)
        out += struct.pack("<H", len(name)) + name.encode() + b"\0"
        struct.pack_into("<Q", out, events + 0x30 * i + 0x20, at)
    out += bytes(-len(out) % 8)
    struct.pack_into("<I", out, 0x1c, len(out))
    return bytes(out)


def main():
    gift = next((g for g in S.GIFTS if g.key == "talon_bottle"), None)
    check(gift is not None, "Talon's bottle is not a gift of the shuffle")
    if gift:
        check(gift.flow == "Minigame_FindOutCucco" and gift.olds == (MILK,) and gift.item == MILK,
              "Talon's gift does not take his bottle of milk: %r" % (gift,))
        check(gift.entry == "call:" + HAND_OVER, "Talon's gift is not his first win's hand-over alone: %r" % (gift.entry,))
        check(gift.area == "HyruleField" and gift.when is None, "Talon's gift is not Lon Lon Ranch's (HyruleField), with Quest rewards")
        check(gift.need == S.CHILD, "Talon's gift does not ask for a child out of the forest, as Malon's lesson")
    check(getattr(S, "TALON_FROM", None) == 53 <= S.PLACEMENT and S.GIFTS_FROM.get("talon_bottle") == 53,
          "seeds before placement 53 would take Talon's gift")
    check(S.GIFT_PLACES.get("talon_bottle", ("",))[0] == "C", "Go there has no place for Talon's gift (a child's)")

    # (only the call of the hand-over is changed: the refill and the sale name the same item)
    events = [
        (4, 1, None, MILK),      # 0: the first win's hand-over
        (4, 2, None, MILK),      # 1: a later win's refill
        (4, 0xFFFF, None, MILK),  # 2: the sale
    ]
    data, pointers = flow(events, [("Finish", 0)])
    data = calls_named(data, {0: HAND_OVER, 1: "NpcCommon_HandOver_NpcToPlayer_EmptyBottle", 2: "GetInEventInBottle"})
    try:
        new, found = S.gift_items(data, {("call:" + HAND_OVER, MILK): "Item_Hammer"})
        got = [given(new, pointers[i]) for i in (0, 1, 2)] if new else None
        check(got == ["Item_Hammer", MILK, MILK], "not the hand-over's call alone gives the seed's item: %r" % (got,))
        check(found == {("call:" + HAND_OVER, MILK)}, "the swap found is not the one made: %r" % (found,))
        check(S.gift_items(data, {("call:NoSuch", MILK): "X"})[1] == set(), "a call the flow has not is said to be found")
    except (ValueError, struct.error) as e:
        check(False, "a gift told apart by its call is not taken: %s" % e)

    # (the milk bottle a gating item that counts as a bottle; the Empty Bottle still its own item in the spheres)
    check(getattr(S, "MILK", None) == MILK and getattr(S, "COUNTS_AS", {}).get(MILK) == S.BOTTLE, "the milk bottle does not count as a bottle")
    was = S.PROGRESSION
    S.PROGRESSION = frozenset(was) | {S.BOTTLE, MILK, S.HOOK}
    try:
        need = frozenset((S.BOTTLE,))
        spheres = S.collect([(S.NONE, MILK), (need, S.HOOK), (S.NONE, S.BOTTLE)])
        check(spheres == [[S.BOTTLE, MILK], [S.HOOK]], "what a bottle opens is not got with the milk bottle, or a bottle is lost: %r" % (spheres,))
        check(S.collect([(S.NONE, MILK), (need, S.HOOK)]) == [[MILK], [S.HOOK]], "the milk bottle alone opens nothing a bottle does")
        check(S.HOOK in S.reach([], [(S.NONE, MILK), (need, S.HOOK)]) and S.HOOK in S.reach([MILK], [(need, S.HOOK)]),
              "reach does not count the milk bottle as a bottle")
    finally:
        S.PROGRESSION = was
    # (his words when he gives another item: "One bottle of Lon Lon milk!" and "After ya finish your milk..." would name
    #  what he did not give. Plain words in their place, the line's first tags kept, the file never longer)
    tag = b"\x0e" + struct.pack("<HHH", 0, 3, 2) + b"\x05\x00"
    milk = tag + b"One bottle of " + tag + b"Lon " + tag + b"Lon milk!" + tag + b" Cheers!"
    after = tag + b"After ya finish your milk, bring your bottle back,\nand I'll give ya a refill for just 30 rupees."
    other = tag + b"You're welcome back anytime."
    text = text_file([("Talk_09_2", milk), ("Talk_28", after), ("Talk_16", other)])

    def line_of(file, label):
        a, b = S.msbt_text(file, label)
        return file[a:b].rstrip(b"\0\xab")
    try:
        check(set(S.TALON_LINES) == {"Talk_09_2", "Talk_28"} and S.TALON_TEXT == "EventFlowMsg/Npc_Hylia_Talon_Child.msbt",
              "Talon's lines that name the milk are not the two of his first win")
        new = text
        for label, words in S.TALON_LINES.items():
            new = S.plain_line(new, label, words) or new
        check(line_of(new, "Talk_09_2") == tag + S.TALON_LINES["Talk_09_2"].encode() and b"milk" not in line_of(new, "Talk_09_2"),
              "his hand-over line still names the milk: %r" % line_of(new, "Talk_09_2"))
        check(line_of(new, "Talk_28") == tag + S.TALON_LINES["Talk_28"].encode() and b"finish your milk" not in line_of(new, "Talk_28"),
              "his line after still says Link got milk: %r" % line_of(new, "Talk_28"))
        check(line_of(new, "Talk_16") == other and len(new) <= len(text), "another line changed, or the file grew")
        check(S.plain_line(new, "Talk_09_2", S.TALON_LINES["Talk_09_2"]) is None, "done again, the line changes")
        try:
            S.plain_line(text, "Talk_16", "x" * 200)
            check(False, "a line may grow")
        except ValueError:
            pass
    except (AttributeError, ValueError, struct.error) as e:
        check(False, "Talon's words are not changed: %s" % e)
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check('if g.key == "talon_bottle" and gives[h] != g.item' in seed, "the seed does not change Talon's words when he gives another item")
    check("any(g.item in (BOTTLE, MILK) for g in gifts.values())" in seed, "a shuffled milk bottle does not make the bottles gating items")
    print("FAIL" if failed else "PASS: Talon's bottle of milk is a check")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
