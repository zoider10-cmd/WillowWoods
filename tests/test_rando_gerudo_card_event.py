"""A TRIAL (share/design-gerudo-card.md, 2026-12-02): an event of our own, WillowGerudoCard, whose one step takes the quest
SageOfSpirit to Step02 by the game's own ChallengeSystemActor.EventExecuteProgressChallengeStep. The fortress never asks
for the Gerudo's Card: every Gerudo is a guard while that quest is at or before Step01. Setting the list's enum from
outside did not make them friendly (the owner's test, 2026-12-01); this event did (seen without a window with and
without it, then by the owner with a window, 2026-12-02). A trial's at first (RANDO_TEST_GERUDO_CARD=1); now in every
seed, asked for by the game's side while Link holds the card (tests/test_rando_gerudo_card_held.py). Tried here on a small flow and a small table shaped as the game's. No game files.

python -I -B tests/test_rando_gerudo_card_event.py
"""
import collections
import io
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as seed  # noqa: E402

failed = False


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def song_like_the_games(evfl, name="Dm_SY_Ocarina_EponaSong", with_data=True):
    """a flow with the members gerudo_card_flow copies from: Epona's Song's name and a GameDataActor"""
    f = evfl.EventFlow()
    f.name = name
    fc = evfl.Flowchart()
    fc.name = name
    f.flowchart = fc
    actor = evfl.Actor()
    actor.identifier = evfl.ActorIdentifier("GameDataActor" if with_data else "UISystemActor")
    actor.params = evfl.Container()
    actor.params.data.update(EventMemberCreateMethod=2, IsUseStarterPos=False)
    act = evfl.common.StringHolder("EventTriggerSetGameDataBool")
    actor.actions.append(act)
    fc.actors.append(actor)
    e = evfl.Event()
    e.name = "Event0"
    e.data = evfl.ActionEvent()
    e.data.actor.v, e.data.actor_action.v = actor, act
    fc.events.append(e)
    p = evfl.EntryPoint("Dm_SY_Ocarina_EponaSong")
    p.main_event.v = e
    fc.entry_points.append(p)
    raw = io.BytesIO()
    f.write(raw)
    return raw.getvalue()


def table(rows):
    return seed.byml_build(("array", [("dict", collections.OrderedDict(
        [("__RowId", ("string", name))] + [(k, v) for k, v in fields.items()])) for name, fields in rows]), 7)


def main():
    src = open(seed.__file__, encoding="utf-8").read()
    flow_fn, rows_fn = getattr(seed, "gerudo_card_flow", None), getattr(seed, "own_event_rows", None)
    check(flow_fn is not None and rows_fn is not None, "the seed tool has no gerudo_card_flow or own_event_rows")
    name = getattr(seed, "GERUDO_CARD_EVENT", "")
    check(name == "WillowGerudoCard", "the event's name")
    if flow_fn is not None:
        evfl = seed.evfl_module()
        f = evfl.EventFlow()
        f.read(flow_fn(song_like_the_games(evfl)))
        fc = f.flowchart
        check(fc.name == name and [p.name for p in fc.entry_points] == [name], "the flow and its one entry are not named %s" % name)
        check(len(fc.events) == 1 and fc.entry_points[0].main_event.v is fc.events[0], "the event is not one step")
        step = fc.events[0].data
        check(isinstance(step, evfl.ActionEvent) and step.actor.v.identifier.name == "ChallengeSystemActor" and
              step.actor_action.v.v == "EventExecuteProgressChallengeStep", "the step is not the game's own way to move a quest")
        d = step.params.data
        check(d.get("ChallengeName") == "SageOfSpirit" and d.get("StepName") == "Step02",
              "the step does not take SageOfSpirit to Step02: %r" % dict(d))
        check(d.get("IsIgnoreChallengeProgressUI") is True and d.get("IsWaitEnd") is True, "the step shows the quest's progress window, or does not wait")
        check(step.nxt.v is None and [a.identifier.name for a in fc.actors] == ["ChallengeSystemActor"], "more than the one member and step")
        check(fc.actors[0].params.data.get("EventMemberCreateMethod") == 0, "the member is made by the event (it is the game's own system)")
        for label, bad in (("another flow", song_like_the_games(evfl, name="MiniGame_HitTarget")),
                           ("a flow without a GameDataActor to copy", song_like_the_games(evfl, with_data=False))):
            try:
                flow_fn(bad)
                check(False, "%s is not refused" % label)
            except ValueError:
                pass
    if rows_fn is not None:
        template = getattr(seed, "EPONA_TEMPLATE", "")
        setting = table([("Dm_SY_Ocarina", {"EventBaseSetting": ("string", "AtLink.gyml")}),
                         (template, {"EntryPointName": ("string", template), "EventBaseSetting": ("string", "StarterPos.gyml"),
                                     "FlowchartFileName": ("string", "Work/Event/EventFlow/%s.evfc" % template)})])
        tree, _ = seed.byml_parse(rows_fn(setting, False, name))
        rows = {r[1]["__RowId"][1]: r[1] for r in tree[1]}
        check(name in rows and rows[name]["EntryPointName"][1] == name and
              rows[name]["FlowchartFileName"][1] == "Work/Event/EventFlow/%s.evfc" % name and rows[name]["EventBaseSetting"][1] == "AtLink.gyml",
              "the settings table's new row does not name the event's own flow and entry, at Link")
        check(rows[template]["EntryPointName"][1] == template, "the row copied from was changed")
        check([r[1]["__RowId"][1] for r in tree[1]] == sorted(rows), "the rows are not in their names' order")
        analyzed = table([(template, {"SubFlowList": ("array", [("string", "NpcCommon")])})])
        tree, _ = seed.byml_parse(rows_fn(analyzed, True, name))
        rows = {r[1]["__RowId"][1]: r[1] for r in tree[1]}
        check(name in rows and rows[name]["SubFlowList"][1] == [], "the analyzed table's new row names flow files the event does not call")
        try:
            rows_fn(rows_fn(setting, False, name), False, name)
            check(False, "a table that has the row already is not refused")
        except ValueError:
            pass
    use = "gift_files[GERUDO_CARD_FLOW] = gerudo_card_flow("
    check(use in src, "the seed tool never makes the event")
    if use in src:
        # (the trial's switch is gone: every seed has the event, tests/test_rando_gerudo_card_held.py)
        check('RANDO_TEST_GERUDO_CARD' not in src[src.index(use) - 600:src.index(use)], "the event is still made only with the trial's switch")
        after_use = src[src.index(use):src.index(use) + 900]
        check("gift_new.add(GERUDO_CARD_FLOW[:-3])" in after_use and "own_event_rows(was, analyzed, GERUDO_CARD_EVENT)" in after_use and
              "gift_sizes[rel[:-3]]" in after_use, "the new file is not listed as new, its rows are not made, or the sizes are not written")
        check(src.index(use) < src.index("    # ---- the size table ----"), "the event is not written before the size table")
    print("FAIL" if failed else "PASS: the event that takes the Spirit quest to Step02")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
