"""What each dungeon check needs inside its dungeon, worked out from the other randomizers' logic of the remake
(tools/rando/ootrr/README.md: OotrR's engine and world, MIT; ootrr's 0.8.2 dungeon files and remake pins, GPL-3.0;
copied 2026-11-21 with the owner's go-ahead).

    py -I tools/rando/dungeon_logic.py [--dungeon "Forest Temple"] [--write tools/rando/dungeon_rules.json]

The world: OotrR's (the Archipelago OoT world with its remake layer), its dungeons replaced by ootrr 0.8.2's (rewritten
for the remake's layout), each replaced region keeping the events the overworld waits on.

For every location of a dungeon: the dungeon's way in is given (to the ages that can go in), every item is held but
the ones tried, the keys and silver rupees lie where the game has them, and then:
  - an item is NEEDED when the location can't be reached without it (one sweep for each item, all locations at once);
  - the needed items are checked to be ENOUGH (with them alone, the location is reached); where they aren't (a choice
    of ways), items are taken away one at a time while it stays reachable, in several orders, which leaves each way
    that is enough: the rule is any of them.
So a rule asks for enough, never too little. A tier of a family is an item of its own: ("Progressive Hookshot", 2) is
the Longshot.

The written table ({"rules": {location: [way, ...]}, "pins": {location: {...}}}) is read by the seed tool
(rando_seed.py DUNGEON_RULES), which turns each way into its own items and ties each location to the remake's actors by
ootrr's pins.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OOTRR = os.path.join(HERE, "ootrr")
THEIRS = os.path.join(OOTRR, "ootrando")
sys.path.insert(0, OOTRR)
from oot_rando.logic.world import World  # noqa: E402
from oot_rando.logic.rules import Logic  # noqa: E402

# The dungeons, the region entered from outside, and who can go in (the remake: the Forest, Fire, Water and Shadow
# Temples, the Ice Cavern, the Training Ground and Ganon's Castle are an adult's; Jabu-Jabu, the Deku Tree and the well
# a child's).
DUNGEONS = {
    "Deku Tree": ("Deku Tree Lobby", ("child",)),
    "Dodongos Cavern": ("Dodongos Cavern Beginning", ("child", "adult")),
    "Jabu Jabus Belly": ("Jabu Jabus Belly Beginning", ("child",)),
    "Bottom of the Well": ("Bottom of the Well", ("child",)),
    "Forest Temple": ("Forest Temple Lobby", ("adult",)),
    "Fire Temple": ("Fire Temple Lower", ("adult",)),
    "Water Temple": ("Water Temple Lobby", ("adult",)),
    "Shadow Temple": ("Shadow Temple Entryway", ("adult",)),
    "Spirit Temple": ("Spirit Temple Lobby", ("child", "adult")),
    "Ice Cavern": ("Ice Cavern Beginning", ("adult",)),
    "Gerudo Training Ground": ("Gerudo Training Ground Lobby", ("adult",)),
    "Ganons Castle": ("Ganons Castle Lobby", ("adult",)),
}
FILES = ["Deku Tree", "Dodongos Cavern", "Jabu Jabus Belly", "Bottom of the Well", "Forest Temple", "Fire Temple",
         "Water Temple", "Shadow Temple", "Spirit Temple", "Ice Cavern", "Gerudo Training Ground", "Ganons Castle", "Bosses"]
# What is tried: every item a dungeon could ask for, as (name, tiers). The rest is always held.
TRIED = [("Kokiri Sword", 1), ("Master Sword", 1), ("Slingshot", 1), ("Boomerang", 1), ("Bomb Bag", 1), ("Bombchus", 1),
         ("Lens of Truth", 1), ("Bow", 1), ("Megaton Hammer", 1), ("Iron Boots", 1), ("Hover Boots", 1),
         ("Progressive Hookshot", 2), ("Progressive Strength Upgrade", 3), ("Progressive Scale", 2), ("Mirror Shield", 1),
         ("Goron Tunic", 1), ("Zora Tunic", 1), ("Magic Meter", 1), ("Dins Fire", 1), ("Farores Wind", 1), ("Nayrus Love", 1),
         ("Fire Arrows", 1), ("Ice Arrows", 1), ("Light Arrows", 1), ("Ocarina", 1), ("Bottle", 1), ("Stone of Agony", 1),
         ("Gerudo Membership Card", 1), ("Deku Shield", 1), ("Hylian Shield", 1), ("Biggoron Sword", 1),
         ("Zeldas Lullaby", 1), ("Eponas Song", 1), ("Sarias Song", 1), ("Suns Song", 1), ("Song of Time", 1),
         ("Song of Storms", 1), ("Minuet of Forest", 1), ("Bolero of Fire", 1), ("Serenade of Water", 1),
         ("Requiem of Spirit", 1), ("Nocturne of Shadow", 1), ("Prelude of Light", 1)]
NEVER = ("Small Key", "Boss Key", "Silver Rupee", "Triforce", "Heart Container", "Piece of Heart")
# (2026-12-04, the owner's yes) Bombchus: the engine's has_bombchus is the Bomb Bag and a way to have bombchus (Buy Bombchu,
# a Bombchu Drop: free_bombchu_drops off). Those were "always held" as untried items, so every rule of bombchus came out the
# Bomb Bag alone (the watchtower Gold Skulltula, in logic with bombs that don't reach it). Now they are held only with the
# tried "Bombchus": a rule that needs bombchus asks for the Bomb Bag and Bombchus (the seed tool's BC, a bombchu found).
CHU_SOURCES = ("Buy Bombchu", "Bombchu Drop", "Bombchus (")


def chu_held(counts, held):
    """counts (the items held, by name) with the engine's ways to have bombchus (CHU_SOURCES) held only when held has the
    tried "Bombchus"; the same dict, changed"""
    has = held.get("Bombchus", 0) > 0
    for item in [i for i in counts if i.startswith(CHU_SOURCES)]:
        counts[item] = 9 if has else 0
    if has:
        counts.setdefault("Buy Bombchu (10)", 9)
    return counts


def chu_fixed(fixed, held):
    """the sweep's fixed places (fixed: {location: item}) without those that give a way to have bombchus (CHU_SOURCES: the
    Market's Bombchu Bowling gives a "Bombchu Drop") unless held has the tried "Bombchus" (as chu_held)"""
    if held.get("Bombchus", 0) > 0:
        return fixed
    return {loc: item for loc, item in fixed.items() if not (item or "").startswith(CHU_SOURCES)}
SETTINGS = {"open_forest": "open", "open_door_of_time": True, "open_kakariko": "open"}
WAYS_MOST = 10
# The dungeons that both ages enter by one door, worked out for each age alone and for both (AGE_MODES): the Spirit
# Temple, whose child's and adult's sides need different things and different ways in. Its door from the Colossus is
# closed in the logic here (CLOSED_DOORS), so that an age not given the way in can't walk round to it.
AGE_SPLIT = ("Spirit Temple",)
AGE_MODES = {"child": ("child",), "adult": ("adult",), "both": ("child", "adult")}
CLOSED_DOORS = (("Desert Colossus", "Spirit Temple Lobby"),)
# Partial clears (2026-11-28, the owner's ask: the logic list's item 5): the Deku Tree and the Bottom of the Well by age
# too, an adult getting through both doors in the remake (the Deku Tree's mouth opened, rando_seed.py DEKU_MOUTH_OUT; the
# well's door by the game's side, whose crawlspace is outside the dungeon: the owner, "adult can do most of the
# dungeon"). Their ages are worked out on their own (--ages-into) and merged into a table made before, whose ways
# stay as they were: the overworld's doors into them closed (AGE_CLOSED) and each age given its own way in. The well's
# first region's way to its main area is the crawl (is_child): an adult starts past it (AGE_LOBBY).
PARTIAL_SPLIT = ("Deku Tree", "Bottom of the Well")
AGE_CLOSED = (("KF Outside Deku Tree", "Deku Tree Lobby"), ("Kakariko Village", "Bottom of the Well"))
AGE_LOBBY = {("Bottom of the Well", "adult"): "Bottom of the Well Main Area"}
# A child in an adult's temple (2026-11-28, the owner's ask: the logic list's item 6). With Dungeon entrances mixing the
# groups, an adult's temple behind Jabu-Jabu's door is young Link's to do with Either age's items (and tunics). Worked
# out here (--child-temples-into) by the same engine for the child alone, the temples' doors from the overworld closed,
# with the adult's items his: can_use and the helpers that ask an age for an item (CHILD_HELPERS) take the items of
# Either age's items (rando_seed.py AGELESS_ITEMS, seen in play: the Bow, Hammer, Longshot, fire arrows, boots; the
# tunics, their own setting) for either age; where the temples write an adult's item as "is_adult and Item" it is made
# can_use(Item) (CHILD_SUBS). Every other is_adult is his body (a ledge, a block, a Song of Time block, a wall to bomb
# from a height) and stays the adult's: too much, never too little, until it is walked. The Silver and Golden Gauntlets
# stay the adult's (not in that setting).
CHILD_TEMPLES = ("Forest Temple", "Fire Temple", "Water Temple", "Shadow Temple", "Ice Cavern")
CHILD_AGELESS = ("Bow", "Megaton_Hammer", "Iron_Boots", "Hover_Boots", "Hookshot", "Longshot", "Mirror_Shield", "Master_Sword",
                 "Biggoron_Sword", "Goron_Tunic", "Zora_Tunic", "Slingshot", "Boomerang", "Kokiri_Sword", "Sticks", "Deku_Shield")
CHILD_HELPERS = {
    "can_use(item)": "(_is_magic_item(item) and item and Magic_Meter) or (_ageless_item(item) and item) "
                     "or (_is_magic_arrow(item) and item and Bow and Magic_Meter) "
                     "or (_is_adult_item(item) and is_adult and item) or (_is_child_item(item) and is_child and item)",
    "_ageless_item(item)": " or ".join("item == %s" % i for i in CHILD_AGELESS),
    "can_use_projectile": "has_explosives or Bow or Hookshot or Slingshot or Boomerang",
    "has_shield": "(is_adult and Hylian_Shield) or Deku_Shield",
    "can_shield": "(is_adult and Hylian_Shield) or Mirror_Shield or Deku_Shield",
    "has_adult_sword": "not shuffle_master_sword or Master_Sword or Biggoron_Sword",
    "can_adult_attack": "has_adult_sword or can_use(Megaton_Hammer) or can_use(Hookshot) or can_use(Bow) or has_explosives or can_use(Dins_Fire)",
    "can_finish_boss": "is_adult or Kokiri_Sword or has_adult_sword",
}
CHILD_SUBS = (
    ("is_adult and Iron_Boots and (Zora_Tunic or logic_fewer_tunic_requirements)",
     "can_use(Iron_Boots) and (can_use(Zora_Tunic) or logic_fewer_tunic_requirements)"),   # (the Water Temple's dive)
    ("is_adult and has_bottle and (Hover_Boots or Hookshot)", "has_bottle and (can_use(Hover_Boots) or can_use(Hookshot))"),
    ("is_adult and (Hover_Boots or Hookshot)", "(can_use(Hover_Boots) or can_use(Hookshot))"),   # (the Fire Temple's pots by the boss)
    ("is_adult and Goron_Tunic and", "can_use(Goron_Tunic) and"),   # (the Fire Temple's elevator room)
    ("(is_adult and (Hookshot or Bow or Bombs))", "(can_use(Hookshot) or can_use(Bow) or Bombs)"),   # (the Forest Temple's first Skulltula)
)
CHILD_BOSSES = {"Forest Temple": "Forest Temple Phantom Ganon Heart", "Fire Temple": "Fire Temple Volvagia Heart",
                "Water Temple": "Water Temple Morpha Heart", "Shadow Temple": "Shadow Temple Bongo Bongo Heart"}
# And the other way (the logic list's item 7): Dodongo's Cavern behind an adult's temple's door is adult Link's to do. Its
# table ways are both ages' at once; worked out for the adult alone here, with the child's items Either age's items lends
# him and seen working for him in play (ADULT_BORROWS: Deku Sticks, the Kokiri Sword; not yet the Slingshot or the
# Boomerang), into adult_ways and "adult_dungeons". He gets all of it, King Dodongo included.
ADULT_DUNGEONS = ("Dodongos Cavern",)
ADULT_BORROWS = ("Sticks", "Kokiri_Sword")
ADULT_BOSSES = {"Dodongos Cavern": "Dodongos Cavern King Dodongo Heart"}


def load_commented(path):
    """ootrr's JSON: # comments to the line's end outside strings, strings over several lines, trailing commas"""
    text = open(path, encoding="utf-8").read()
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        ch = text[i]
        if in_str:
            if ch == "\\":
                out.append(text[i:i + 2])
                i += 2
                continue
            if ch == '"':
                in_str = False
            out.append(" " if ch in "\r\n\t" else ch)
        elif ch == '"':
            in_str = True
            out.append(ch)
        elif ch == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(ch)
        i += 1
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))


KEY_ITEMS = {"fire": "Small_Key_Fire_Temple", "water": "Small_Key_Water_Temple", "spirit": "Small_Key_Spirit_Temple"}


def keys_plain(text):
    """ootrr's fire_keys(n) and the like, with the remake's vanilla key layout written out: n - 1 keys when n > 1"""
    return re.sub(r"\b(fire|water|spirit)_keys\((\d+)\)",
                  lambda m: "(%s, %d)" % (KEY_ITEMS[m.group(1)], int(m.group(2)) - 1 if int(m.group(2)) > 1 else int(m.group(2))), text)


def world():
    """OotrR's world with ootrr 0.8.2's dungeons, their locations, items and helpers"""
    data = World()
    theirs = {name: load_commented(os.path.join(THEIRS, "World", name + ".json")) for name in FILES}
    for regions in theirs.values():
        for r in regions:
            for part in ("locations", "exits", "events"):
                if part in r:
                    r[part] = {k: keys_plain(v) for k, v in r[part].items()}
    by_name = {r["region_name"]: i for i, r in enumerate(data.regions)}
    for regions in theirs.values():
        for r in regions:
            if r["region_name"] in by_name:
                old = data.regions[by_name[r["region_name"]]]
                events = dict(old.get("events", {}))
                events.update(r.get("events", {}))
                if events:
                    r = dict(r, events=events)
                data.regions[by_name[r["region_name"]]] = r
            else:
                data.regions.append(r)
    known = {r["region_name"] for r in data.regions}
    for name, exits in (("Desert Colossus Hands", {"Desert Colossus": "True"}), ("Farores Wind Warp", {})):
        if name not in known:   # (places their dungeons lead out to that the overworld here names otherwise)
            data.regions.append({"region_name": name, "exits": exits})
    pins = json.load(open(os.path.join(THEIRS, "locations.json"), encoding="utf-8"))
    vanilla = json.load(open(os.path.join(THEIRS, "vanilla.json"), encoding="utf-8"))["locations"]
    for entry in pins["locations"] + pins["unmatched_oot"]:
        if entry["name"] not in data.location_table:
            data.location_table[entry["name"]] = {"type": entry.get("kind", "Item"), "scene": None, "vanilla": entry.get("vanilla"),
                                                  "categories": [entry.get("area", "")]}
    for regions in theirs.values():
        for r in regions:
            for name in r.get("locations", {}):
                if name not in data.location_table:
                    data.location_table[name] = {"type": "Item", "scene": None, "vanilla": vanilla.get(name),
                                                 "categories": [r.get("dungeon") or ""]}
    for item in set(vanilla.values()) | {e.get("vanilla") for e in pins["locations"] + pins["unmatched_oot"]}:
        if item and item not in data.item_table:
            data.item_table[item] = {"type": "Item", "progression": any(w in item for w in ("Silver Rupee", "Key"))}
    helpers = load_commented(os.path.join(THEIRS, "LogicHelpers.json"))
    shims = load_commented(os.path.join(THEIRS, "shims.json")).get("helpers", {})
    ours = {k.split("(")[0] for k in data.helpers}
    pool = {k: v for k, v in list(helpers.items()) + list(shims.items())
            if isinstance(v, str) and k.split("(")[0] not in ours and k.split("(")[0] not in Logic.SPECIAL_NAMES}
    by_short = {k.split("(")[0]: k for k in pool}
    todo = [rule for regions in theirs.values() for r in regions for part in ("locations", "exits", "events")
            for rule in r.get(part, {}).values()]
    wanted = set()
    while todo:   # (only the helpers their dungeons use, and the ones those use)
        for word in set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", todo.pop())):
            if word in by_short and word not in wanted:
                wanted.add(word)
                todo.append(pool[by_short[word]])
    for word in wanted:
        data.helpers[by_short[word]] = pool[by_short[word]]
    settings = dict(SETTINGS)
    for k, v in load_commented(os.path.join(THEIRS, "settings.json")).items():
        if not isinstance(v, (dict, list)):
            settings.setdefault(k, v)
    return data, settings, pins


def tiers():
    """every tried tier, as (item, level)"""
    return [(name, k) for name, top in TRIED for k in range(1, top + 1)]


class Calc:
    def __init__(self, master_sword=False, closed=()):
        self.data, settings, self.pins = world()
        # (master_sword: Shuffle the Master Sword, the engine's shuffle_master_sword: an adult's sword is the "Master
        #  Sword" tried, asked for only where a check needs one (has_adult_sword), a boss always: rando_seed.py SWORD_FROM)
        settings = dict(settings, shuffle_master_sword=bool(master_sword))
        # (the Spirit Temple's door from the Colossus closed: its way in is given to the ages asked for, AGE_SPLIT)
        self.logic = Logic(self.data, settings, extra_exit_requirements={DOOR: ["Never Held"] for DOOR in CLOSED_DOORS + tuple(closed)})
        self.ages_now = None
        self.fixed = {loc: self.data.vanilla_item(loc) for loc in self.logic.location_names()
                      if self.data.vanilla_item(loc) and any(w in self.data.vanilla_item(loc) for w in ("Key", "Silver Rupee"))}
        self.locations = {}
        for loc in self.logic.location_names():
            areas = {a.replace("'", "") for a in self.data.location_areas(loc)}
            for dungeon in DUNGEONS:
                if dungeon in areas:
                    self.locations.setdefault(dungeon, set()).add(loc)
        tried = {name for name, _ in TRIED}
        self.always = {item: 9 for item in self.data.item_table if item not in tried and not any(item.startswith(w) for w in NEVER)}
        self.always["Time Travel"] = 1

    def reached(self, dungeon, held):
        """the dungeon's locations reached with held ({item: level}) and its way in"""
        lobby, ages = DUNGEONS[dungeon]
        ages = self.ages_now or ages
        counts = dict(self.always)
        counts.update({k: v for k, v in held.items() if v})
        chu_held(counts, held)
        state = self.logic.new_state(counts)
        for age in ("child", "adult"):
            state.reached[age].add("Root")
        for age in ages:
            state.reached[age].add(AGE_LOBBY.get((dungeon, age), lobby))
        state, _, _ = self.logic.sweep(chu_fixed(self.fixed, held), state)
        return {loc for loc in self.locations.get(dungeon, ()) if self.logic.accessible(state, loc)}

    def ways(self, dungeon, loc, full):
        """the ways that are enough for loc: items taken away one at a time while it stays reachable, in a few orders"""
        found = []
        order = [name for name, _ in TRIED]
        for start in range(0, len(order), max(1, len(order) // WAYS_MOST)):
            held = dict(full)
            for name in order[start:] + order[:start]:
                while held.get(name, 0) > 0:   # (each item down as far as it goes, a tier at a time)
                    trial = dict(held, **{name: held[name] - 1})
                    if loc not in self.reached(dungeon, trial):
                        break
                    held = trial
            way = {k: v for k, v in held.items() if v}
            if not any(all(w.get(k, 0) >= v for k, v in way.items()) and w != way for w in found):
                found = [w for w in found if not all(w.get(k, 0) >= v for k, v in way.items())] + [way]
        return found

    def rules(self, dungeon):
        """{location: [way, ...]} for the dungeon's locations ([]: not reached at all)"""
        full = {name: top for name, top in TRIED}
        everything = self.reached(dungeon, full)
        needed = {loc: {} for loc in everything}
        for name, level in tiers():
            for loc in everything - self.reached(dungeon, dict(full, **{name: level - 1})):
                needed[loc][name] = max(level, needed[loc].get(name, 0))
        out = {loc: [] for loc in self.locations.get(dungeon, set()) - everything}
        by_set = {}
        for loc, need in needed.items():
            by_set.setdefault(tuple(sorted(need.items())), []).append(loc)
        for key, locs in by_set.items():
            ok = self.reached(dungeon, dict(key))
            for loc in locs:
                out[loc] = [dict(key)] if loc in ok else self.ways(dungeon, loc, full)
        return out


def show(way):
    return ", ".join("%s%s" % (k, ":%d" % v if v > 1 else "") for k, v in sorted(way.items())) or "-"


def both(a, b, most=12):
    """ways that meet both rules (each a list of ways): every pair joined, the bigger of each tier, those over another
    dropped; at most `most`, the smallest (enough either way: each is one of a's and one of b's together)"""
    joined = []
    for x in a:
        for y in b:
            way = dict(x)
            for k, v in y.items():
                way[k] = max(v, way.get(k, 0))
            joined.append(way)
    kept = [w for w in joined if not any(o != w and all(w.get(k, 0) >= v for k, v in o.items()) for o in joined)]
    unique = []
    for w in sorted(kept, key=lambda w: (sum(w.values()), sorted(w.items()))):
        if w not in unique:
            unique.append(w)
    return unique[:most]


def by_actor(rules, pins, ages=None):
    """{a remake actor's hash (decimal, as the pins have it): {"names": [N64 locations], "conf": ..., "ways": [...]}}: a
    pinned actor takes its location's ways; one pinned only as one of a pool of equal items, or left unmatched with
    candidates, takes the ways that meet every candidate's (it may be any of them)"""
    flat = {loc: ways for locs in rules.values() for loc, ways in locs.items()}
    by_age = {}   # (location: {mode: ways}, for AGE_SPLIT's dungeons)
    for modes in (ages or {}).values():
        for mode, locs in modes.items():
            for loc, ways in locs.items():
                by_age.setdefault(loc, {})[mode] = ways
    pools = {}
    for e in pins["locations"]:
        if e.get("pool"):
            pools.setdefault(e["pool"], []).append(e["name"])
    out = {}
    entries = [(e, [e["name"]] if e.get("conf") != "pool" else pools.get(e.get("pool"), [e["name"]]), e.get("conf"))
               for e in pins["locations"]]
    entries += [(e, list(e.get("cands", [])), "unmatched") for e in pins["unmatched_remake"]]
    for e, names, conf in entries:
        names = [n for n in names if n in flat]
        if not names or any(not flat[n] for n in names):
            continue
        ways = flat[names[0]]
        for n in names[1:]:
            ways = both(ways, flat[n])
        age_ways = None
        if all(n in by_age for n in names):   # (a dungeon both ages enter: the ways of each age alone, and of both)
            age_ways = {}
            for mode in AGE_MODES:
                got = by_age[names[0]][mode]
                for n in names[1:]:
                    got = both(got, by_age[n][mode]) if got and by_age[n][mode] else []
                age_ways[mode] = got
        for ref in e.get("refs", []):
            out[ref["hash"]] = {"names": names, "conf": conf, "folder": e.get("folder"), "kind": e.get("kind"), "ways": ways}
            if age_ways:
                out[ref["hash"]]["age_ways"] = age_ways
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dungeon", action="append")
    p.add_argument("--write")
    p.add_argument("--all", action="store_true", help="list pots, hearts and the like too")
    p.add_argument("--master-sword", action="store_true", help="with the Master Sword shuffled (the engine's shuffle_master_sword)")
    p.add_argument("--child-temples-into", metavar="TABLE", help="work out CHILD_TEMPLES for a child with Either age's items and "
                   "merge them into TABLE (its actors' child_ways, and \"child_temples\": each temple's folder, whether he reaches the boss)")
    p.add_argument("--ages-into", metavar="TABLE", help="work out PARTIAL_SPLIT's dungeons by age alone and merge them into TABLE "
                   "(its \"ages\" and its actors' age_ways, both tables: by_actor and, with the sword shuffled, ms_by_actor)")
    a = p.parse_args()
    if a.ages_into:
        return ages_into(a.ages_into)
    if a.child_temples_into:
        return child_temples_into(a.child_temples_into)
    calc = Calc(a.master_sword)
    result, ages = {}, {}
    for dungeon in a.dungeon or DUNGEONS:
        result[dungeon] = calc.rules(dungeon)
        if dungeon in AGE_SPLIT:
            for mode, age in AGE_MODES.items():
                calc.ages_now = age
                ages.setdefault(dungeon, {})[mode] = calc.rules(dungeon)
            calc.ages_now = None
        for loc, ways in sorted(result[dungeon].items()):
            if not a.all and re.search(r"Pot|Recovery Heart|Fairy|Crate|Beehive|Grass|Silver Rupee|Wonderitem|Rupee \d", loc):
                continue
            print("%-52s %s" % (loc, " | ".join(show(w) for w in ways) if ways else "UNREACHED"))
    if a.write:
        with open(a.write, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"source": "tools/rando/dungeon_logic.py", "rules": result, "ages": ages, "by_actor": by_actor(result, calc.pins, ages)},
                      f, indent=1, sort_keys=True)


_PLAIN_WORLD = []


def child_world():
    """world() with a child's use of the adult's items (CHILD_HELPERS, CHILD_SUBS on CHILD_TEMPLES' regions). Stops when a
    rewrite no longer finds its text"""
    data, settings, pins = _PLAIN_WORLD[0]()
    data.helpers.update(CHILD_HELPERS)
    used = {old: 0 for old, _ in CHILD_SUBS}
    for r in data.regions:
        if r.get("dungeon") not in CHILD_TEMPLES:
            continue
        for part in ("locations", "exits", "events"):
            for k, v in list(r.get(part, {}).items()):
                flat = " ".join(str(v).split())
                for old, new in CHILD_SUBS:
                    used[old] += flat.count(old)
                    flat = flat.replace(old, new)
                r[part][k] = flat
    if not all(used.values()):
        raise SystemExit("a rewrite of an adult's item found nothing: %s" % [o for o, n in used.items() if not n])
    return data, settings, pins


def adult_world():
    """world() with adult Link's use of the child's items seen working for him (ADULT_BORROWS)"""
    data, settings, pins = _PLAIN_WORLD[0]()
    data.helpers["can_use(item)"] = CHILD_HELPERS["can_use(item)"]
    data.helpers["_ageless_item(item)"] = " or ".join("item == %s" % i for i in ADULT_BORROWS)
    return data, settings, pins


def child_temples_into(path):
    """CHILD_TEMPLES for a child with Either age's items, merged into the table at path: child_ways on their actors in
    by_actor and ms_by_actor (the sword shuffled for that one), [] where he does not get there; "child_temples": for each
    temple's folder, its boss heart's actor and whether he reaches it. The actors' other ways are not touched."""
    global world
    with open(path, encoding="utf-8") as f:
        table = json.load(f)
    plain = world
    _PLAIN_WORLD[:] = [plain]
    try:
        world = child_world
        lobbies = {DUNGEONS[t][0] for t in CHILD_TEMPLES}
        data, _, _ = plain()
        closed = [(r["region_name"], target) for r in data.regions if r.get("dungeon") is None
                  for target in r.get("exits", {}) if target in lobbies]
        info = {}
        for key, sword in (("by_actor", False), ("ms_by_actor", True)):
            if key not in table:
                continue
            calc = Calc(sword, closed)
            calc.ages_now = ("child",)
            rules = {t: calc.rules(t) for t in CHILD_TEMPLES}
            made = by_actor(rules, calc.pins)
            folders = {}
            for h, e in table[key].items():
                if any(n in rules[t] for t in CHILD_TEMPLES for n in e["names"]):
                    e["child_ways"] = made[h]["ways"] if h in made else []
                    folders.setdefault(e["folder"], set()).update(t for t in CHILD_TEMPLES if e["names"][0] in rules[t])
            if not sword:
                for t in CHILD_TEMPLES:
                    folder = [f for f, ts in folders.items() if t in ts]
                    boss = [h for h, e in table[key].items() if e["names"][0] == CHILD_BOSSES.get(t)]
                    info[folder[0]] = {"temple": t, "boss_heart": boss[0] if boss else None,
                                       "boss": bool(boss) and bool(table[key][boss[0]].get("child_ways")),
                                       "reached": sum(1 for v in rules[t].values() if v), "places": len(rules[t])}
            print("%s: child ways for %d actors of the adult's temples" % (key, sum(1 for e in table[key].values() if "child_ways" in e)))
        table["child_temples"] = info
        for folder, i in sorted(info.items()):
            print("  %-14s %3d of %3d places; boss reached: %s" % (folder, i["reached"], i["places"], i["boss"]))
        world = adult_world   # (Dodongo's Cavern for adult Link: ADULT_DUNGEONS)
        lobbies = {DUNGEONS[t][0] for t in ADULT_DUNGEONS}
        closed = [(r["region_name"], target) for r in data.regions if r.get("dungeon") is None
                  for target in r.get("exits", {}) if target in lobbies]
        grown = {}
        for key, sword in (("by_actor", False), ("ms_by_actor", True)):
            if key not in table:
                continue
            calc = Calc(sword, closed)
            calc.ages_now = ("adult",)
            rules = {t: calc.rules(t) for t in ADULT_DUNGEONS}
            made = by_actor(rules, calc.pins)
            for h, e in table[key].items():
                if any(n in rules[t] for t in ADULT_DUNGEONS for n in e["names"]):
                    e["adult_ways"] = made[h]["ways"] if h in made else []
            if not sword:
                for t in ADULT_DUNGEONS:
                    folder = {e["folder"] for e in table[key].values() if e["names"][0] in rules[t]}
                    boss = [h for h, e in table[key].items() if e["names"][0] == ADULT_BOSSES[t]]
                    grown[folder.pop()] = {"dungeon": t, "boss_heart": boss[0] if boss else None,
                                           "boss": bool(boss) and bool(table[key][boss[0]].get("adult_ways")),
                                           "reached": sum(1 for v in rules[t].values() if v), "places": len(rules[t])}
        table["adult_dungeons"] = grown
        for folder, i in sorted(grown.items()):
            print("  %-14s %3d of %3d places for adult Link; boss reached: %s" % (folder, i["reached"], i["places"], i["boss"]))
    finally:
        world = plain
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, indent=1, sort_keys=True)


def ages_into(path):
    """PARTIAL_SPLIT's dungeons by age, merged into the table at path: its "ages" for them, and age_ways on their actors in
    by_actor and ms_by_actor (worked out with the sword shuffled for that one). The actors' ways are not touched.
    Stops when a dungeon's child ways are not its ways as the table has them (the child's door was its only way)."""
    with open(path, encoding="utf-8") as f:
        table = json.load(f)
    for key, sword in (("by_actor", False), ("ms_by_actor", True)):
        if key not in table:
            continue
        calc = Calc(sword, AGE_CLOSED)
        rules, ages = {}, {}
        for dungeon in PARTIAL_SPLIT:
            rules[dungeon] = calc.rules(dungeon)
            for mode, age in AGE_MODES.items():
                calc.ages_now = age
                ages.setdefault(dungeon, {})[mode] = calc.rules(dungeon)
            calc.ages_now = None
        made = by_actor(rules, calc.pins, ages)
        for h, e in made.items():
            if h not in table[key]:
                raise SystemExit("%s: actor %s (%s) is not in the table" % (key, h, e["names"]))
            if not sword and e["age_ways"]["child"] != table[key][h]["ways"]:
                raise SystemExit("%s: %s's child ways are not its ways: %r / %r" % (key, e["names"], e["age_ways"]["child"], table[key][h]["ways"]))
            table[key][h]["age_ways"] = e["age_ways"]
        if not sword:
            table.setdefault("ages", {}).update(ages)
        print("%s: %d actors of %s given their ages' ways" % (key, len(made), ", ".join(PARTIAL_SPLIT)))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
