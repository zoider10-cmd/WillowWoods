"""Bombchu Bowling won when the Bombchus run out (the owner, 2026-12-01: "Running out of bomchus count as a win"), with
Archery games won on (rando_archery_wins: the minigames' prizes whatever the score; moves no item). The game ends such a
round at its own entry, MiniGame_BombchuBowling_BulletsNoneFinish ("Finish", the keeper woken, the talk begun, the round's
status closed, then the keeper's "try again?"); the third target's hit ends at another "Finish", then a fade that leads to
the prize (MiniGame_BombchuBowling_GetPrise). Two things are needed, and each alone was seen NOT to work in the game:

- bowling_out_flow: the first ending, once its status is closed, goes on by the winner's fade, and the winner's subflow
  steps are in its own list;
- bowling_out_rows: its row of the analyzed event table (GameAnalyzedEventInfo) names the flow files the prize's steps
  call, as the winner's row does. Without it the game never begins the ending and asks for it again and again: four
  tries in the owner's game, then found without a window (C:\\WillowWoods-visit3-test\\tools\\bowlvar.sh).

Both are tried on a small flow and a small table built here, shaped as the game's. No game files.

python -I -B tests/test_rando_bowling_out.py
"""
import collections
import io
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as seed  # noqa: E402

failed = False
OUT, WIN = "MiniGame_BombchuBowling_BulletsNoneFinish", "MiniGame_BombchuBowling_Hit3rdTarget"


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def flow_like_the_games(evfl, name="MiniGame_BombchuBowling", win_finishes=1, close=True):
    """the two endings, as flow.py shows the game's. Returns the bytes"""
    f = evfl.EventFlow()
    f.name = name
    fc = evfl.Flowchart()
    fc.name = name
    f.flowchart = fc
    actor = evfl.Actor()
    actor.identifier.name = "UISystemActor"
    for a in ("EventShowFinish", "EventEventFadeOut", "EventTalk", "EventWait", "EventTriggerAIScheduleSetAwaken",
              "EventClosePlayerStatusMiniGame"):
        actor.actions.append(evfl.common.StringHolder(a))
    fc.actors.append(actor)

    def action(n, what, nxt=None):
        e = evfl.Event()
        e.name = n
        e.data = evfl.ActionEvent()
        e.data.actor.v = actor
        e.data.actor_action.v = [a for a in actor.actions if a.v == what][0]
        e.data.nxt.v = nxt
        fc.events.append(e)
        return e

    def sub(n, flowchart, entry, nxt=None):
        e = evfl.Event()
        e.name = n
        e.data = evfl.SubFlowEvent()
        e.data.res_flowchart_name, e.data.entry_point_name = flowchart, entry
        e.data.nxt.v = nxt
        fc.events.append(e)
        return e

    prize = sub("Event8", "", "MiniGame_BombchuBowling_GetPrise")
    fade = action("Event9", "EventEventFadeOut", sub("Event282", "", "Warp_MasterFront", sub("Event142", "", "MiniGame_BombchuBowling_End", prize)))
    win = action("Event55", "EventShowFinish", fade)
    for i in range(win_finishes - 1):
        win = action("Event55_%d" % i, "EventShowFinish", win)
    third = action("Event342", "EventWait", win)
    talk = action("Event77", "EventTalk", sub("Event191", "", "GiveUp"))
    closed = action("Event205", "EventClosePlayerStatusMiniGame" if close else "EventWait", talk)
    init = sub("Event162", "InitTalk", "InitTalk_OnEvent_NoCamera", closed)
    out = action("Event161", "EventShowFinish", action("Event284", "EventTriggerAIScheduleSetAwaken", init))
    for n, e in ((WIN, third), (OUT, out)):
        p = evfl.EntryPoint(n)
        p.main_event.v = e
        fc.entry_points.append(p)
    raw = io.BytesIO()
    f.write(raw)
    f2 = evfl.EventFlow()
    f2.read(raw.getvalue())   # (the lists of subflow steps, as the game's files have them: every one the entry can come to)
    for p in f2.flowchart.entry_points:
        seen, todo = set(), [p.main_event.v]
        while todo:
            e = todo.pop()
            if e is None or id(e) in seen:
                continue
            seen.add(id(e))
            if isinstance(e.data, evfl.SubFlowEvent):
                p._sub_flow_event_indices.append(f2.flowchart.events.index(e))
            todo.append(e.data.nxt.v)
    raw = io.BytesIO()
    f2.write(raw)
    return raw.getvalue()


def read(evfl, raw):
    f = evfl.EventFlow()
    f.read(raw)
    return f.flowchart


def table(rows):
    return seed.byml_build(("array", [("dict", collections.OrderedDict(
        [("__RowId", ("string", name))] + [(k, ("array", [("string", v) for v in vs])) for k, vs in fields.items()]))
        for name, fields in rows]), 7)


def main():
    src = open(seed.__file__, encoding="utf-8").read()
    flow_fn, rows_fn = getattr(seed, "bowling_out_flow", None), getattr(seed, "bowling_out_rows", None)
    check(flow_fn is not None, "the seed tool has no bowling_out_flow")
    check(rows_fn is not None, "the seed tool has no bowling_out_rows (the game never begins the ending without its table row)")
    if flow_fn is not None:
        evfl = seed.evfl_module()
        raw = flow_like_the_games(evfl)
        was = read(evfl, raw)
        fc = read(evfl, flow_fn(raw))
        by = {e.name: e for e in fc.events}
        entries = {p.name: p for p in fc.entry_points}
        check(entries[OUT].main_event.v is by["Event161"],
              "running out of Bombchus no longer starts at its own Finish")
        check(by["Event161"].data.nxt.v is by["Event284"] and by["Event284"].data.nxt.v is by["Event162"] and
              by["Event162"].data.nxt.v is by["Event205"],
              "the ending's own first steps (the keeper woken, the talk begun, the status closed) were changed")
        check(by["Event205"].data.nxt.v is by["Event9"], "after the round's status is closed the ending does not go on by the winner's fade")
        check(entries[WIN].main_event.v is by["Event342"], "the third target's own entry was moved")
        check(len(fc.events) == len(was.events), "events were added or taken away")
        want = sorted(fc.events.index(by[n]) for n in ("Event162", "Event282", "Event142", "Event8"))
        check(sorted(entries[OUT]._sub_flow_event_indices) == want,
              "the ending's own list of subflow steps is not exactly the ones it can come to now: %s, not %s" % (
                  sorted(entries[OUT]._sub_flow_event_indices), want))
        for label, bad in (("another flow", flow_like_the_games(evfl, name="MiniGame_HitTarget")),
                           ("a flow changed already", flow_fn(raw)),
                           ("two Finishes on the winner's way", flow_like_the_games(evfl, win_finishes=2)),
                           ("an ending that does not close the round's status", flow_like_the_games(evfl, close=False))):
            try:
                flow_fn(bad)
                check(False, "%s is not refused" % label)
            except ValueError:
                pass
    if rows_fn is not None:
        before = table([("AnotherEvent", {"SubFlowList": ["NpcCommon"]}),
                        (OUT, {"SubFlowList": ["InitTalk", "NaviEventCommon", "NpcCommon"]}),
                        (WIN, {"BgmNameList": ["BGM_ItemGet_Medium"],
                               "SubFlowList": ["ActionGuide", "Dm_SY_Get", "Dm_SY_GetInEvent", "GetPouchContent", "NaviEventCommon", "NpcCommon"]})])
        tree, _ = seed.byml_parse(rows_fn(before))
        rows = {r[1]["__RowId"][1]: r[1] for r in tree[1]}
        names = lambda row, field: [k[1] for k in row[field][1]] if field in row else None
        check(names(rows[OUT], "SubFlowList") == ["ActionGuide", "Dm_SY_Get", "Dm_SY_GetInEvent", "GetPouchContent", "InitTalk",
                                                   "NaviEventCommon", "NpcCommon"],
              "the ending's row does not name its own flow files and the winner's: %s" % names(rows[OUT], "SubFlowList"))
        check(names(rows[OUT], "BgmNameList") == ["BGM_ItemGet_Medium"], "the ending's row has not the prize's music")
        check(names(rows[WIN], "SubFlowList") == ["ActionGuide", "Dm_SY_Get", "Dm_SY_GetInEvent", "GetPouchContent", "NaviEventCommon", "NpcCommon"]
              and names(rows["AnotherEvent"], "SubFlowList") == ["NpcCommon"], "another row was changed")
        try:
            rows_fn(table([("AnotherEvent", {"SubFlowList": ["NpcCommon"]})]))
            check(False, "a table without the two rows is not refused")
        except ValueError:
            pass
    check('(a.archery_wins, " archery won")' in src, "the setting's word is not on the stamp")
    use = "gift_files[BOWLING_FLOW] = bowling_out_flow("
    check(use in src, "the seed tool never makes the change")
    if use in src:
        block = src[src.rindex("\n    if a.archery_wins", 0, src.index(use)):src.index(use)]
        check(len(block) < 700, "the change is not made with Archery games won on, and only then")
        check(src.index("gift_files[BOWLING_FLOW] = bowling_order_flow(") < src.index(use),
              "the change is made before the prizes' order, which reads the flow as the game has it")
        check(src.index(use) < src.index("    # ---- the size table ----"), "the flow is not written before the size table")
        after_use = src[src.index(use):src.index(use) + 900]
        check("gift_sizes[BOWLING_FLOW[:-3]]" in after_use, "the changed flow's size is not written to the size table")
        check("gift_files[rel] = bowling_out_rows(" in after_use and "rel = EVENT_TABLES[1]" in after_use and "gift_sizes[rel[:-3]]" in after_use,
              "the analyzed event table's row is not written with the flow (the game then never begins the ending)")
    check(getattr(seed, "FIXES_VERSION", 0) >= 112, "FIXES_VERSION is not raised: a seed made before keeps the old flow at its next Play")
    launcher = open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8").read()
    row = launcher[launcher.index('"rando_archery_wins", "Archery games won"'):]
    check("Bombchu" in row[:row.index("new object[]")], "the launcher's words for the setting do not say Bombchu Bowling")
    header = open(os.path.join(ROOT, "gpu", "vk", "oot_rando.h"), encoding="utf-8").read()
    words = header[header.index('X(ARCHERY_WINS, "Archery games won"'):]
    check("Bombchu" in words[:words.index('"Off", "On")')], "the game's own table of the settings does not say Bombchu Bowling")
    print("FAIL" if failed else "PASS: Bombchu Bowling is won when the Bombchus run out")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
