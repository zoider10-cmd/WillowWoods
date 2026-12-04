"""Young Link can buy a tunic on a shop's shelf (the owner, 2026-12-04, the Goron shop: "Yeah, the Goron Tunic is still just
for adults. I'm not gonna sell it to ya.", bug 213).

The shops' flow (DisplayShop) asks, for a shelf whose item is Armor_Adult_Goron or Armor_Adult_Zora, whether Link is a child
(Player_Event.EventQueryPlayerIsChild), and refuses him; the logic asks no age of a shelf. shop_tunic_flow sends each of those
two questions' "it is the tunic" case where the child question's "not a child" goes: the tunic is sold to either age.

Reads the game's flow; skipped without the game files.

    python -I -B tests/test_rando_shop_tunic_child.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "rando-test", "scripts"))
import rando_seed as S  # noqa: E402

RUN_ALL_SKIP = None


def main():
    if not hasattr(S, "shop_tunic_flow"):
        print("FAIL: the seed tool has no shop_tunic_flow: young Link is refused a tunic on a shelf the logic gives him")
        return 1
    try:
        import romfs
        zs, dicts = romfs.zstd()
        raw = S.unpack(open(os.path.join(romfs.ROMFS, *S.SHOP_FLOW.split("/")), "rb").read(), zs, dicts)
    except Exception as e:
        print("SKIP: the game's DisplayShop is not on this PC (%s)" % e)
        return 0
    evfl = S.evfl_module()
    flow = evfl.EventFlow()
    flow.read(S.shop_tunic_flow(S.shop_bottle_flow(raw)))
    fc = flow.flowchart
    query = lambda e: e.data.actor.v.identifier.name + "." + e.data.actor_query.v.v if isinstance(e.data, evfl.SwitchEvent) else None
    tunics = [e for e in fc.events if query(e) == "GameDataActor.EventQueryIsGameDataString64" and
              e.data.params.data.get("Value") in ("Armor_Adult_Goron", "Armor_Adult_Zora")]
    bad = [e.name for e in tunics if query(e.data.cases[0].v) == "Player_Event.EventQueryPlayerIsChild"]
    if len(tunics) < 2 or bad:
        print("FAIL: %d tunic questions, %s still ask whether Link is a child" % (len(tunics), bad))
        return 1
    print("PASS: a tunic on a shelf is sold to young Link too")
    return 0


if __name__ == "__main__":
    sys.exit(main())
