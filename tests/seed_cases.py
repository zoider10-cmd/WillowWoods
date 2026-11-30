"""The shared cases of what Play and a change of save do with seeds, for Linux's menu (tests/test_seed_safety.py) and the Windows
launcher's runner: data alone, so both run the same ones.

A seed is (its number, its body, its items, what is wrong with it). Its body is in its files and is never another seed's: that
is how the checks know it, without asking the code whether a seed is whole.
  live, kept {save: seed}, left {a path: seed}: the seeds there are at the start
  settings {save: its kept settings}, options: the settings now (both without rando_on)
  do: "play" (answers: what is chosen, None once they run out; tool: what the seed tool does) or "switch" (A to B)
  want: started, live and kept (bodies; None: none), aside (the bodies set aside, whole or not), same (no file changed)
In every case, each whole seed there was at the start must still be whole somewhere. may_go: the ones the player chose to replace.
tool: "nothing"; "fails"; "other": the seed of the settings now made over the one there is, its items elsewhere; "again": the
same, its items where they were; "none": the one there is, taken away (Chests off);
"half" and "gone": it fails, with half a seed or none left."""

ON = "rando_seed=%d\nrando_chests=3\n"
X, Y = ("Bow", "Nut", "Bomb", "Key"), ("Nut", "Bow", "Key", "Bomb")


def case(name, **more):
    found = dict(name=name, on=True, progress=True, options=ON % 5, settings={}, kept={}, left={}, live=None, do="play",
                 answers=(), tool="nothing", may_go=(), want={})
    assert set(more) <= set(found), name
    found.update(more)
    return found


CASES = [
    # ---- nothing wrong: nothing is set aside, however often it is done ----
    case("a healthy Play", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, "")}, settings={"A": ON % 5},
         want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=())),
    case("a first Play keeps the seed", live=(5, "FIVE", X, ""), want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=())),
    case("a healthy change of save", do="switch", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, ""), "B": (7, "SEVEN", X, "")},
         settings={"A": ON % 5, "B": ON % 7}, want=dict(live="SEVEN", kept={"A": "FIVE", "B": "SEVEN"}, aside=())),
    case("a seed the tool moves, put back, is never piled up", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, "")},
         settings={"A": ON % 5}, tool="other", answers=("yes",),
         want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=())),
    # ---- repair (rule 2) ----
    case("never repaired from another seed of the same number, with no list to tell", options=ON % 5 + "rando_shops=0\n",
         settings={"A": ON % 5 + "rando_shops=1\n"}, live=(5, "SHOPS OFF", X, ""), answers=("own",),
         want=dict(started=False, same=True)),
    case("never repaired with another stamp", options=ON % 5 + "rando_shops=1\n", settings={"A": ON % 5},
         kept={"A": (5, "HALF", X, "no b")}, live=(5, "SHOPS ON", X, "stamp shops 1"), answers=("own",),
         want=dict(started=False, same=True)),
    case("repaired with the same list and stamp", options=ON % 9, settings={"A": ON % 5}, kept={"A": (5, "HALF", X, "no b")},
         live=(5, "FIVE", X, ""), answers=("own",), want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=())),
    # ---- its own seed (rule 2) ----
    case("own: a damaged copy changes nothing", options=ON % 9, settings={"A": ON % 5}, kept={"A": (5, "HALF", X, "no b")},
         live=(9, "NINE", Y, ""), answers=("own",), want=dict(started=False, same=True)),
    case("own: a copy with no files, of a save with progress, changes nothing", options=ON % 9, settings={"A": ON % 5},
         live=(9, "NINE", Y, ""), answers=("own",), want=dict(started=False, same=True)),
    case("own: empty settings change nothing", options=ON % 9, settings={"A": ""}, live=(9, "NINE", Y, ""), answers=("own",),
         want=dict(started=False, same=True)),
    case("own: with Chests off there is rightly none", options=ON % 9, settings={"A": "rando_seed=5\nrando_chests=0\n"},
         live=(9, "NINE", Y, ""), answers=("own",), want=dict(started=True, live=None, kept={"A": None}, aside=("NINE",))),
    case("own: the only copy of the seed there is, is set aside", options=ON % 9, settings={"A": ON % 5},
         kept={"A": (5, "FIVE", X, "")}, live=(9, "NINE", Y, ""), answers=("own",),
         want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=("NINE",))),
    case("own: another save's seed is kept already", options=ON % 9, settings={"A": ON % 5, "B": ON % 9},
         kept={"A": (5, "FIVE", X, ""), "B": (9, "NINE", Y, "")}, live=(9, "NINE", Y, ""), answers=("own",),
         want=dict(started=True, live="FIVE", aside=())),
    # ---- changing saves (rules 1 and 5) ----
    case("switch: a damaged copy blocks nothing and costs nothing", do="switch", settings={"A": ON % 5, "B": ON % 7},
         kept={"A": (5, "HALF", X, "no b"), "B": (7, "SEVEN", X, "")}, live=(5, "FIVE", Y, ""),
         want=dict(live="SEVEN", kept={"A": "HALF", "B": "SEVEN"}, aside=("FIVE",))),
    case("switch: nor with the randomizer off", do="switch", on=False, settings={"A": ON % 5, "B": ON % 7},
         kept={"A": (5, "HALF", X, "no b"), "B": (7, "SEVEN", X, "")}, live=(5, "FIVE", Y, ""),
         want=dict(live="SEVEN", kept={"A": "HALF", "B": "SEVEN"}, aside=("FIVE",))),
    case("switch: nor from a save with no progress", do="switch", progress=False, settings={"A": ON % 5, "B": ON % 7},
         kept={"A": (5, "HALF", X, "no b"), "B": (7, "SEVEN", X, "")}, live=(5, "FIVE", Y, ""),
         want=dict(live="SEVEN", aside=("FIVE",))),
    case("switch: the only whole seed, left by a stopped change", do="switch", settings={"A": ON % 5, "B": ON % 7},
         kept={"B": (7, "SEVEN", X, "")}, left={"user/willow_stage/rando-seed.old": (5, "FIVE", X, "")},
         want=dict(live="SEVEN", aside=("FIVE",))),
    # ---- the seed tool (rules 1 and 6) ----
    case("tool: a whole seed of another number, kept nowhere, is asked about", options=ON % 9, live=(5, "FIVE", X, ""),
         tool="other", want=dict(started=False, same=True)),   # (found by test_seed_random.py: "Start anyway", then the tool works again)
    case("tool: and so is one that Chests off would take away", options="rando_seed=5\nrando_chests=0\n", live=(5, "FIVE", X, ""),
         tool="other", want=dict(started=False, same=True)),
    case("tool: agreed to, it is taken away, never kept with Chests off", options="rando_seed=5\nrando_chests=0\n", live=(5, "FIVE", X, ""),
         answers=("yes",), tool="none", want=dict(started=True, live=None, kept={"A": None}, aside=("FIVE",))),
    case("tool: and then it is copied aside", options=ON % 9, live=(5, "FIVE", X, ""), answers=("yes",),
         tool="other", want=dict(started=True, live="MADE 9", aside=("FIVE",))),
    case("tool: a new game isn't asked about it", options=ON % 9, live=(5, "FIVE", X, ""), progress=False,
         tool="other", want=dict(started=True, live="MADE 9", aside=("FIVE",))),
    case("tool: a kept copy with no list: what moves is still put back", live=(5, "FIVE", X, ""), settings={"A": ON % 5},
         kept={"A": (5, "FIVE", X, "no checks")}, tool="other", answers=("yes",),   # (the copy with no list too: nothing says it is the same)
         want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=("FIVE", "FIVE"))),
    case("tool: 'new' with a damaged copy", options=ON % 9, settings={"A": ON % 5}, kept={"A": (5, "HALF", X, "no b")},
         live=(9, "NINE", Y, ""), answers=("new",), tool="other", want=dict(started=True, live="MADE 9", aside=("NINE",))),
    case("tool: a stamp with a file missing is asked about", live=(5, "HALF", X, "no b"), tool="other",
         want=dict(started=False, same=True)),
    case("tool: and is set aside before it is made again", live=(5, "HALF", X, "no b"), tool="other", answers=("yes", "yes"),
         want=dict(started=True, live="MADE 5", aside=("HALF",))),
    case("tool: files with no stamp and no list are set aside too", live=(5, "LOOSE", X, "no stamp, no list"), tool="other",
         answers=("yes", "yes"), want=dict(started=True, live="MADE 5", aside=("LOOSE",))),
    case("tool: with no files kept, what it moves is put back, then kept", live=(5, "FIVE", X, ""), settings={"A": ON % 5},
         tool="other", answers=("yes",), want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=("FIVE",))),
    case("tool: made with other settings, it is only kept after asking", live=(5, "FIVE", X, "stamp shops 1"),
         settings={"A": ON % 5}, tool="other", want=dict(started=False, live="FIVE", kept={"A": None}, aside=("FIVE",))),
    # (found by test_seed_random.py: after a No, the one that moved stayed, and the next Play took it for the save's own, unasked)
    case("tool: and after a No, what there was is back", live=(5, "FIVE", X, "stamp shops 1"), settings={"A": ON % 5}, tool="other",
         answers=("no",), want=dict(started=False, live="FIVE", kept={"A": None}, aside=("FIVE",))),
    case("tool: after a Yes, it is the save's", live=(5, "FIVE", X, "stamp shops 1"), settings={"A": ON % 5}, tool="other",
         answers=("yes",), want=dict(started=True, live="MADE 5", kept={"A": "MADE 5"}, aside=("FIVE",))),
    case("tool: written again with its items in place, it is kept", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, "")},
         settings={"A": ON % 5}, tool="again", may_go=("FIVE",), want=dict(started=True, live="MADE 5", kept={"A": "MADE 5"}, aside=())),
    case("tool: it fails, and the save's own seed stays", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, "")}, settings={"A": ON % 5},
         tool="fails", want=dict(started=False, live="FIVE", kept={"A": "FIVE"}, aside=())),
    case("tool: it fails half way, and the save's own seed is back", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, "")},
         settings={"A": ON % 5}, tool="half", want=dict(started=False, live="FIVE", kept={"A": "FIVE"}, aside=())),
    case("tool: it fails with no seed left, and the save's own is back", live=(5, "FIVE", X, ""), kept={"A": (5, "FIVE", X, "")},
         settings={"A": ON % 5}, tool="gone", want=dict(started=False, live="FIVE", kept={"A": "FIVE"}, aside=())),
    case("tool: it fails, and half a copy never replaces the seed there is", live=(5, "FIVE", Y, ""), kept={"A": (5, "HALF", X, "no b")},
         settings={"A": ON % 5}, tool="fails", want=dict(started=False, live="FIVE", kept={"A": "HALF"})),
    case("tool: it fails, and a copy of another number never replaces it", live=(5, "FIVE", X, ""), kept={"A": (9, "NINE", Y, "")},
         settings={"A": ON % 5}, tool="fails", want=dict(started=False, live="FIVE", kept={"A": "NINE"})),
    case("tool: a seed that is gone is asked about", tool="other", want=dict(started=False, same=True)),
    case("tool: but not with Chests off", options="rando_seed=5\nrando_chests=0\n", tool="none", want=dict(started=True, live=None, aside=())),
    case("own: a copy under its old name comes back", options=ON % 9, settings={"A": ON % 5},
         left={"user/save_slots/seeds/A.old": (5, "FIVE", X, "")}, live=(9, "NINE", Y, ""), answers=("own",),
         want=dict(started=True, live="FIVE", kept={"A": "FIVE"}, aside=("NINE",))),
    # ---- a save can be named as another's copy once waited (X.old, X.new, X.gone) ----
    case("names: a save named A.old keeps its seed when A's is made", progress=False, options=ON % 9, settings={"A": ON % 9, "A.old": ON % 7},
         kept={"A.old": (7, "SEVEN", X, "")}, tool="other", want=dict(started=True, live="MADE 9", kept={"A": "MADE 9", "A.old": "SEVEN"})),
    case("names: a save named A.old keeps its seed when A's is written again", live=(5, "FIVE", X, ""), tool="again", may_go=("FIVE",),
         settings={"A": ON % 5, "A.old": ON % 7}, kept={"A": (5, "FIVE", X, ""), "A.old": (7, "SEVEN", Y, "")},
         want=dict(started=True, live="MADE 5", kept={"A": "MADE 5", "A.old": "SEVEN"})),
    case("names: a save named B.old keeps its seed when B, with none, is chosen", do="switch", live=(5, "FIVE", X, ""),
         settings={"A": ON % 5, "B.old": ON % 7}, kept={"A": (5, "FIVE", X, ""), "B.old": (7, "SEVEN", Y, "")},
         want=dict(kept={"A": "FIVE", "B": None, "B.old": "SEVEN"})),
    case("names: a save named A.new keeps its seed when A's is made", progress=False, options=ON % 9, settings={"A": ON % 9, "A.new": ON % 7},
         kept={"A.new": (7, "SEVEN", X, "")}, tool="other", want=dict(started=True, live="MADE 9", kept={"A": "MADE 9", "A.new": "SEVEN"})),
    case("names: a save named A.new keeps its seed when A's is written again", live=(5, "FIVE", X, ""), tool="again", may_go=("FIVE",),
         settings={"A": ON % 5, "A.new": ON % 7}, kept={"A": (5, "FIVE", X, ""), "A.new": (7, "SEVEN", Y, "")},
         want=dict(started=True, live="MADE 5", kept={"A": "MADE 5", "A.new": "SEVEN"})),
    case("names: a save named B.new keeps its seed when B, with none, is chosen", do="switch", live=(5, "FIVE", X, ""),
         settings={"A": ON % 5, "B.new": ON % 7}, kept={"A": (5, "FIVE", X, ""), "B.new": (7, "SEVEN", Y, "")},
         want=dict(kept={"A": "FIVE", "B": None, "B.new": "SEVEN"})),
    case("names: a save named A.gone keeps its seed when A's is made", progress=False, options=ON % 9, settings={"A": ON % 9, "A.gone": ON % 7},
         kept={"A.gone": (7, "SEVEN", X, "")}, tool="other", want=dict(started=True, live="MADE 9", kept={"A": "MADE 9", "A.gone": "SEVEN"})),
    case("names: a save named A.gone keeps its seed when A's is written again", live=(5, "FIVE", X, ""), tool="again", may_go=("FIVE",),
         settings={"A": ON % 5, "A.gone": ON % 7}, kept={"A": (5, "FIVE", X, ""), "A.gone": (7, "SEVEN", Y, "")},
         want=dict(started=True, live="MADE 5", kept={"A": "MADE 5", "A.gone": "SEVEN"})),
    case("names: a save named B.gone keeps its seed when B, with none, is chosen", do="switch", live=(5, "FIVE", X, ""),
         settings={"A": ON % 5, "B.gone": ON % 7}, kept={"A": (5, "FIVE", X, ""), "B.gone": (7, "SEVEN", Y, "")},
         want=dict(kept={"A": "FIVE", "B": None, "B.gone": "SEVEN"})),
    # ---- a whole kept seed that another takes the place of, with nothing asked (rule 1) ----
    case("keep: an empty save's whole seed is set aside before another's takes its place", progress=False, options=ON % 9,
         settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "")}, live=(5, "FIVE", X, ""), tool="other",
         want=dict(started=True, live="MADE 9", kept={"A": "MADE 9"}, aside=("FIVE",))),
    case("keep: one with no list, whose items can't be told, is set aside", settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "no checks")},
         live=(5, "FIVE", X, "no checks"), tool="other", want=dict(started=True, live="MADE 5", kept={"A": "MADE 5"}, aside=("FIVE",))),
    case("keep: what the player chose to replace isn't set aside twice", options=ON % 9, settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "")},
         live=(5, "FIVE", X, ""), tool="other", answers=("new",), may_go=("FIVE",), want=dict(started=True, live="MADE 9", kept={"A": "MADE 9"}, aside=())),
    case("an old seed that waits in mods never comes back when Chests are off", options="rando_seed=9\nrando_chests=0\n",
         settings={"A": "rando_seed=9\nrando_chests=0\n"}, left={"mods/.o": (5, "STALE", Y, "")}, live=(9, "NINE", X, ""), tool="none",
         want=dict(started=True, live=None, kept={"A": None}, aside=("NINE", "STALE"))),
    # ---- keeping (rules 1 and 2) ----
    case("keep: never half a seed over a whole one", settings={"A": ON % 5}, kept={"A": (5, "FIVE", X, "")},
         live=(5, "HALF", X, "no b"), answers=("yes", "yes"), want=dict(started=True, live="FIVE", kept={"A": "FIVE"})),
    case("keep: never over a whole one that was left beside half a copy", settings={"A": ON % 5},
         kept={"A": (5, "HALF", X, "no b")}, left={"user/save_slots/seeds/A.old": (5, "OLD", X, "")}, live=(5, "FIVE", X, ""),
         want=dict(started=True, live="FIVE")),
]
