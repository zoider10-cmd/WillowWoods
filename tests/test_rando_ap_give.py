"""Archipelago: the game gives the items another world sends (tools/rando/rando_seed.py AP_GET, host/hos_main.c
oot_ap_mailbox), the parts that need no game.

The count of the items given is a whole number of our own added to the game's list of flags (gamedata_add_int), tried
here on a made-up list of the same shape (big-endian BYML: Data.Int of {DefaultValue, Hash, ResetTypeValue,
SaveFileIndex}, MetaData with the save's sizes): the new number is found by its name, the old ones keep their values,
the save's four sizes grow by its 8 bytes, a second add is refused. The items that get an event are the room's without a
key's dungeon, with every tier of a family; each event's rows in the two event tables are Pierre's with the settings'
list of an event that hands an item over and EVERY flow file the call can reach (seen without a window 2026-12-04: with
the plain list, or without NaviEventCommon, the event began and gave nothing). The game's side reads the files by the
names the seed tool and the client write them under, marks no check for such an item and raises the count at its add.

    python -I -B tests/test_rando_ap_give.py
"""
import collections
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
sys.path.insert(0, os.path.join(ROOT, "tools", "rando", "archipelago", "willow_woods"))
import mailbox  # noqa: E402
import rando_seed as S  # noqa: E402


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def flag_list(ints, sizes=(64, 16), offsets=(32, 96), all_size=80, all_offset=112):
    """a big-endian BYML {Data: {Int: [{DefaultValue, Hash, ResetTypeValue, SaveFileIndex}, ...]}, MetaData: {...}}:
    ints [(hash, default, reset, save file)]"""
    keys = sorted(["Data", "Int", "DefaultValue", "Hash", "ResetTypeValue", "SaveFileIndex", "MetaData", "AllDataSaveOffset",
                   "AllDataSaveSize", "SaveDataOffsetPos", "SaveDataSize"])
    ki = {k: i for i, k in enumerate(keys)}
    out = bytearray(16)
    key_at = len(out)
    strings, offs = b"", []
    for k in keys:
        offs.append(4 + 4 * (len(keys) + 1) + len(strings))
        strings += k.encode() + b"\0"
    out += bytes((0xC2,)) + len(keys).to_bytes(3, "big") + b"".join(struct.pack(">I", o) for o in offs) + struct.pack(">I", offs[-1]) + strings

    def put(node):
        nonlocal out
        out += bytes(-len(out) & 3)
        at = len(out)
        out += node
        return at

    def dict_node(entries):
        entries = sorted(entries, key=lambda e: ki[e[0]])
        return bytes((0xC1,)) + len(entries).to_bytes(3, "big") + b"".join(ki[k].to_bytes(3, "big") + bytes((t,)) + struct.pack(">I", v) for k, t, v in entries)

    def array_node(entries):
        n = len(entries)
        return bytes((0xC0,)) + n.to_bytes(3, "big") + bytes(t for t, _ in entries) + bytes(-n & 3) + b"".join(struct.pack(">I", v) for _, v in entries)

    nodes = [put(dict_node([("DefaultValue", 0xD1, d), ("Hash", 0xD3, h), ("ResetTypeValue", 0xD1, r), ("SaveFileIndex", 0xD1, f)]))
             for h, d, r, f in ints]
    int_at = put(array_node([(0xC1, n) for n in nodes]))
    data_at = put(dict_node([("Int", 0xC0, int_at)]))
    size_at = put(array_node([(0xD1, v) for v in sizes]))
    offset_at = put(array_node([(0xD1, v) for v in offsets]))
    meta_at = put(dict_node([("AllDataSaveOffset", 0xD1, all_offset), ("AllDataSaveSize", 0xD1, all_size), ("SaveDataOffsetPos", 0xC0, offset_at),
                             ("SaveDataSize", 0xC0, size_at)]))
    root = put(dict_node([("Data", 0xC1, data_at), ("MetaData", 0xC1, meta_at)]))
    struct.pack_into(">2sHIII", out, 0, b"BY", 7, key_at, 0, root)
    return bytes(out)


def meta(data):
    """the made-up list's sizes: (AllDataSaveOffset, AllDataSaveSize, SaveDataOffsetPos, SaveDataSize)"""
    key_at, _, root = struct.unpack_from(">III", data, 4)
    count = lambda at: int.from_bytes(data[at + 1:at + 4], "big")
    u32 = lambda at: struct.unpack_from(">I", data, at)[0]
    keys = []
    for k in range(count(key_at)):
        at = key_at + u32(key_at + 4 + 4 * k)
        keys.append(data[at:data.index(b"\0", at)].decode())
    fields = lambda at: {keys[int.from_bytes(data[e:e + 3], "big")]: u32(e + 4) for e in (at + 4 + 8 * k for k in range(count(at)))}
    m = fields(fields(root)["MetaData"])
    array = lambda at: [u32(at + 4 + (count(at) + 3 & ~3) + 4 * k) for k in range(count(at))]
    return m["AllDataSaveOffset"], m["AllDataSaveSize"], array(m["SaveDataOffsetPos"]), array(m["SaveDataSize"])


def rows(table):
    tree, _ = S.byml_parse(table)
    return collections.OrderedDict((r[1]["__RowId"][1], r[1]) for r in tree[1])


def main():
    # ---- the saved count ----
    rupees, life = S.murmur3(b"PlayerStatus.CurrentRupee"), S.murmur3(b"PlayerStatus.MaxLife")
    data = flag_list([(0x1111, 7, 2, 1), (rupees, 0, 8, 0), (life, 12, 8, 0)])
    new = S.gamedata_add_int(data, S.AP_RECEIVED)
    check(new[:2] == b"BY" and len(new) > len(data), "the list with the count is not a larger list")
    check(S.flag_defaults(new, {S.AP_RECEIVED: 0}, "Int") is None, "the count is not found by its name, starting at 0")
    check(S.flag_defaults(new, {S.AP_RECEIVED: 3}, "Int") is not None, "the count's value cannot be set")
    check(S.flag_defaults(new, {"PlayerStatus.CurrentRupee": 0, "PlayerStatus.MaxLife": 12}, "Int") is None, "the list's own numbers moved")
    was, now = meta(data), meta(new)
    check(now == (was[0] + 8, was[1] + 8, [was[2][0] + 8] + was[2][1:], [was[3][0] + 8] + was[3][1:]),
          "the save's sizes are not raised by the count's 8 bytes: %r, were %r" % (now, was))
    for bad, why in ((new, "added twice"), (flag_list([(0x1111, 7, 2, 1)]), "with no saved number to copy"), (b"YB" + data[2:], "not the list")):
        try:
            S.gamedata_add_int(bad, S.AP_RECEIVED)
            check(False, "a list %s is taken" % why)
        except ValueError:
            pass
    # ---- the items that get an event ----
    hook, long_ = [f for f in S.AP_FAMILIES if "Item_Hookshot" in f][0][:2]
    items = S.ap_get_items({"Small Key (Fire Temple)": "Item_Dungeon_SmallKey@FireTemple", "Small Key (Water Temple)": "Item_Dungeon_SmallKey@WaterTemple",
                            "Longshot": long_, "Nothing": None, "Theirs": S.AP_ITEM, "Red Rupee": "TBox_Rupee_Red"})
    check(items == sorted({"Item_Dungeon_SmallKey", hook, long_, "TBox_Rupee_Red"} | set([f for f in S.AP_FAMILIES if long_ in f][0])),
          "the items given an event: %r" % items)
    try:
        S.ap_get_flow(b"", [], b"")
        check(False, "a flow for no item is made")
    except ValueError:
        pass
    events = {"Item_Hookshot": S.AP_GET + "001", "Item_Bottle": S.AP_GET + "000"}
    check(1 <= S.ap_room_value("363-abc") <= 0x7fffffff and S.ap_room_value("363-abc") != S.ap_room_value("364-abc") and
          S.ap_event_lines(events, 77)[1:3] == ["count " + S.AP_RECEIVED, "room %s 77" % S.AP_ROOM], "the room's mark, or its line for the game's side")
    two = S.gamedata_add_int(new, S.AP_ROOM)   # (the save's mark of its room: a second number, starting at 0, never at the mark)
    check(S.flag_defaults(two, {S.AP_ROOM: 0, S.AP_RECEIVED: 0}, "Int") is None and meta(two)[1] == was[1] + 16, "the room's mark is not a second saved number at 0")
    check(S.ap_event_lines(events)[1:] == ["count " + S.AP_RECEIVED, "Item_Bottle|%s000" % S.AP_GET, "Item_Hookshot|%s001" % S.AP_GET],
          "the game's list of events: %r" % S.ap_event_lines(events))
    # ---- the events' rows ----
    row = lambda name, **more: ("dict", collections.OrderedDict([("__RowId", ("string", name))] + [(k, v) for k, v in more.items()]))
    text = lambda s: ("string", s)
    settings = S.byml_build(("array", [
        row(S.EPONA_TEMPLATE, EntryPointName=text("Pierre"), EventBaseSetting=text("StarterPos"), EventSettingComponentList=text("FlowchartEvent"),
            FlowchartFileName=text("Work/Event/EventFlow/Pierre.evfc")),
        row("Dm_SY_Ocarina", EventBaseSetting=text("PlayerPos"), EventSettingComponentList=text("Other")),
        row(S.AP_GET_SETTING_FROM, EventBaseSetting=text("StarterPos"), EventSettingComponentList=text("FlowchartEvent_WithSmallObject")),
        row("Zz")]), 7)
    analyzed = S.byml_build(("array", [row(S.EPONA_TEMPLATE, SubFlowList=("array", [text("Dm_SY_Ocarina")])), row("Zz")]), 7)
    got = rows(S.ap_get_rows(settings, False, events))
    check(list(got) == sorted(got) and set(events.values()) <= set(got), "the settings' rows are not in order with the events': %r" % list(got))
    mine = got[S.AP_GET + "001"]
    check(mine["FlowchartFileName"] == text("Work/Event/EventFlow/%s.evfc" % S.AP_GET) and mine["EntryPointName"] == text(S.AP_GET + "001"),
          "an event's row names another file or entry")
    check(mine["EventSettingComponentList"] == text("FlowchartEvent_WithSmallObject") and mine["EventBaseSetting"] == text("PlayerPos"),
          "an event's row has not the settings of an event that hands an item over, at Link")
    check(got[S.EPONA_TEMPLATE]["EventSettingComponentList"] == text("FlowchartEvent"), "Pierre's own row was changed")
    got = rows(S.ap_get_rows(analyzed, True, events))
    check(got[S.AP_GET + "000"]["SubFlowList"] == ("array", [text(s) for s in S.AP_GET_SUBFLOWS]) and
          got[S.EPONA_TEMPLATE]["SubFlowList"] == ("array", [text("Dm_SY_Ocarina")]), "the analyzed rows' flow files")
    check({"ActionGuide", "Dm_SY_Get", "Dm_SY_GetInEvent", "GetPouchContent", "NaviEventCommon"} <= set(S.AP_GET_SUBFLOWS),
          "a flow file the get scene reaches is not listed (the event then gives nothing)")
    for table, analyzed_ in ((S.ap_get_rows(settings, False, events), False), (S.byml_build(("array", [row("Zz")]), 7), False)):
        try:
            S.ap_get_rows(table, analyzed_, events)
            check(False, "rows added twice, or to a table without Pierre's")
        except ValueError:
            pass
    # ---- the source: the seed tool, the client and the game's side agree ----
    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    check("entry._sub_flow_event_indices.append(k)" in src and "ActorName=OCARINA_HELD.get(item, item)" in src,
          "an entry does not list its call, or an ocarina is held up as itself (bug 162)")
    check("new = gamedata_add_int(new, AP_RECEIVED)" in src and "held_used |= set(ap_events) & set(OCARINA_HELD)" in src,
          "the count is not added to the list, or a sent ocarina's held item is not made")
    check('#define OOT_AP_EVENT_HEAD "%s"' % S.AP_GET in host and '"mods/rando-seed/%s"' % S.AP_EVENTS in host and '"%s"' % mailbox.INBOX in host,
          "the game's side reads other files or events than the seed tool and the client write")
    check('strstr(oot_checks_seed, " archipelago ")' in host and '" archipelago " + ap_mark(' in src, "the room's seed is not read from the stamp's mark")
    check("oot_triforce_hunt(c, now, actor);\n    oot_ap_mailbox(c, now, actor);" in host, "the mailbox is not looked at with Link's update")
    check("new = gamedata_add_int(new, AP_ROOM)   #" in src, "the room's mark starts a save at another value than 0 (an old save would read as this room's)")
    check('"%s"' % mailbox.SAVE in host and "oot_ap_guard(c);   /* (before the Tracker reads the save's marks) */\n    oot_tracker_refresh(c, now, actor);" in host,
          "the game's word on the save is not written before the Tracker reads the save's marks")
    check("if (oot_ap.room_hash && !__atomic_load_n(&oot_ap_save_ok, __ATOMIC_ACQUIRE)) return;" in host and
          '__atomic_store_n(&oot_ap_new_game, 1, __ATOMIC_RELEASE);' in host and 'static const char opening[] = "Opening_Introduction";' in host,
          "another seed's save is given items, or a new game's save is not marked")
    goal = host[host.index("static void oot_ap_goal(Ctx *c) {"):host.index("static void oot_ap_goal(Ctx *c) {") + 1200]
    check('"%s"' % mailbox.GOAL in goal and "oot_ap_save_ok" in goal and "OOT_STEP_DEFEAT_GANON" in goal and
          "#define OOT_AP_GANON_DONE %du" % S.murmur3(b"Complete") in host and "    oot_ap_goal(c);" in host,
          "Ganon's goal is not written from the quest's Complete step, for a save of this room, each second")
    check("if (!oot_holder_giving && !ap) {" in host, "an item another world sent marks a check on the Tracker")
    check("return have + __atomic_load_n(&oot_ap_pieces, __ATOMIC_ACQUIRE);" in host, "a Triforce Piece sent is not counted with those found")
    hook = host[host.index("    int ap = 0;"):host.index("    int ap = 0;") + 1800]
    check("oot_gamedata_int(c, oot_ap.count_hash, &given, 1)" in hook and "strcmp(playing, oot_ap_event)" in hook and "return 1;" in hook,
          "the count is not raised at the add, or an event not asked for adds its item")
    print("ok: Archipelago: the items another world sends (the seed's and the game's parts without the game)")


if __name__ == "__main__":
    main()
