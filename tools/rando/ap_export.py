"""The list an Archipelago world needs from a seed's settings: every check, what its rules ask for, and the items
that go into the shuffle (share/design-archipelago-research.md). Written by rando_seed.py --ap-export FILE, from
the same spots and rules it places a seed with, just before it places one; nothing of the game is written.

No game file and nothing read from one goes in this repository: the list names the game's items and places, so a
written one stays on the PC like the spoiler (rando_inventory.txt and rando_locations.txt are kept out the same way).

The file is JSON:
  version      AP_EXPORT_VERSION
  settings     the seed's settings line (the stamp's first line)
  progression  the items the rules can ask for; "Tokens:N" in a rule asks for N Gold Skulltula tokens (TOKEN)
  counts_as    {item: item it also counts as for the rules} (Talon's milk is a bottle)
  own_dungeon  with Dungeon keys: Own dungeon, the items that stay among their dungeon's own checks
  groups       [{name, items}]: items that go only to their group's spots (a location's group)
  locations    one per check, by the game's hash of its actor (16 hex digits, stable across seeds):
               id, name, area, area_name, kind, vanilla (what it holds in the game), position ([x, y, z],
               or null for a gift), dungeon (true, false, or null
               for a gift), shuffled (false: it keeps its own item, with why), rule (a list of ways; each way a
               list of items, all of them asked for; [] in the list: a way that asks for nothing), may_hold (null:
               anything, else the items it may be given), only (true: a spot of place()'s `only`, a lesson that
               holds one of its few items and no junk: filled first), never (items it may not hold, whatever
               may_hold says: the doubled magic on a shelf), group (null, or the name of a group of items it shares
               only with the group's other spots: songs, rewards), passing (true: a check there only for a while,
               the rainy Kakariko's: another player's item there is filler only, as ours is junk only, so that
               nothing anyone needs is lost with it)
  pool         {item: how many}, the items of the shuffled checks
  fixed        [{rule, item}]: places that are not checks and keep an item the rules count (a Gold Skulltula that
               keeps its token)
  items        {item: its name in words} for every item the list names (a key's tag by its key: key_word)
  goal         {"kind": "ganon"} (Ganon's Castle asks for every gating item: progression), or {"kind": "triforce",
               "pieces": how many Triforce Pieces win}
  keyrings     a dungeon's small keys are one item (a key's tag #1 is its ring)

Names are for people: "<area>: <what it is>", what it is said as the Tracker says it (rando_seed.check_name: the
room, the part of the area with a name of its own, or the exit it is by), given by the seed tool's `namer`. Checks
that would share a name are numbered after it, " #1", " #2"..., by their place (x, then z, then y), as the Tracker
numbers its rows; one with no place has the end of its hash instead, " [a1b2c3]". A number counts the checks of the
list, so another setting that takes more or fewer of them part may number them otherwise: the id is what stays the
same.
"""
import collections
import json

AP_EXPORT_VERSION = 5   # (2: items, goal, keyrings; 3: only; 4: never; 5: away, passing)


def rule_ways(need):
    """a rule as a list of ways (each a sorted list of items): a frozenset is one way, an Either (a tuple of
    frozensets) its ways; None (a place the rules do not know) is null"""
    if need is None:
        return None
    ways = need if isinstance(need, tuple) else (need,)
    return [sorted(way) for way in ways]


def location_name(area_name, kind, words):
    """a check's name, "<area>: <what it is>": words, else the kind's ("Chest (<item>)" with a chest's item's words)"""
    what = {"skulltula": "Gold Skulltula", "piece": "Piece of Heart", "pot": "Pot", "chest": "Chest"}.get(kind, kind)
    return "%s: %s" % (area_name, words or what)


def hash_end(h):
    """what a name shared by two checks has after it when one has no place: the end of the check's hash"""
    return " [%06x]" % (h & 0xFFFFFF)


def place_of(s):
    """a spot's place (x, y, z) as a list, or None (a gift's sixth field is its name)"""
    pos = s[5]
    return [round(float(v), 1) for v in pos] if isinstance(pos, (tuple, list)) and len(pos) == 3 else None


def spot_kind(s):
    """chest, gift, scrub, song, reward, shop, skulltula, piece or pot, from a spot's fifth field (a chest's: its
    actor's file)"""
    return s[4] if s[4] in ("gift", "scrub", "song", "reward", "shop", "skulltula", "piece", "pot") else "chest"


def build(spots, needs, which, keys_mode, dungeon_items, loose, holds, groups, only, fixed_more, progression,
          counts_as, settings, area_names, item_words, namer=None, item_title=None, goal=None, keyrings=False, never=None,
          away=None, passing=frozenset()):
    """The export as a dict. spots: {hash: [area, item, dungeon, why it stays, kind or actor file, position or name,
    event]} (rando_seed.main), needs: {hash: rule}, which and keys_mode as place() takes them, holds {hash: items},
    groups [(name, items, hashes)], only {hash: (items, more items)}, fixed_more [(rule, item)]. namer: None, or
    (hash, spot) -> what the check is in words, or None for the plain words (a gift's own name, "Chest (<item>)").
    item_title: item -> its name in words for the items table (default item_words); goal: the goal's dict (default
    Ganon); keyrings: Key rings is on. away: {hash: why}, spots of the shuffle that are no checks in the game (the
    child's copy of a chest a child never reaches, rando_seed.AGE_NEVER): they keep their item there, as nothing can
    be found at them. passing: the hashes of checks there only for a while (rando_seed.RAINY_ONLY)."""
    locations, pool = [], collections.Counter()
    group_of = {h: name for name, _, hashes in groups for h in hashes}
    for h, s in spots.items():
        area, item, dungeon, why = s[0], s[1], s[2], s[3]
        # (the same spots stay as place() leaves them)
        if not why and dungeon is not None and (which == 1 and dungeon or which == 2 and not dungeon):
            why = "not this Chests setting's"
        if not why and keys_mode == 0 and item in dungeon_items and item not in loose:
            why = "a dungeon's key, map or compass (Dungeon keys: Off)"
        if not why and h in (away or {}):
            why = away[h]
        kind = spot_kind(s)
        words = namer(h, s) if namer else None
        if not words:
            words = s[5] if kind != "chest" and isinstance(s[5], str) else "Chest (%s)" % item_words(item) if kind == "chest" and item_words(item) else None
        area_name = area_names.get(area, area)
        name = location_name(area_name, kind, words)
        may = set(holds[h]) if h in holds else None
        if h in only:
            allowed = set(only[h][0]) | set(only[h][1])
            may = allowed if may is None else may & allowed
        locations.append({
            "id": "%016x" % h, "name": name, "area": area, "area_name": area_name, "kind": kind, "vanilla": item,
            "position": place_of(s), "dungeon": dungeon, "shuffled": not why, "why": why or None, "rule": rule_ways(needs.get(h)),
            "may_hold": sorted(may) if may is not None else None, "never": sorted((never or {}).get(h, ())), "only": h in only, "group": group_of.get(h),
            "passing": h in passing,
        })
        if not why:
            pool[item] += 1
    by_name = collections.defaultdict(list)
    for x in locations:
        by_name[x["name"]].append(x)
    for same in by_name.values():
        if len(same) < 2:
            continue
        if all(x["position"] for x in same):
            for k, x in enumerate(sorted(same, key=lambda x: (x["position"][0], x["position"][2], x["position"][1], x["id"])), 1):
                x["name"] += " #%d" % k
        else:
            for x in same:
                x["name"] += hash_end(int(x["id"], 16))
    twice = [n for n, k in collections.Counter(x["name"] for x in locations).items() if k > 1]
    if twice:
        raise ValueError("two checks named %s" % twice[0])
    title = item_title or item_words
    named = set(pool) | set(progression) | set(counts_as) | set(counts_as.values()) | {x["vanilla"] for x in locations}
    named |= {i for x in locations for i in x["may_hold"] or ()} | {item for _, item in fixed_more}
    named |= {i for _, items, _ in groups for i in items}
    return {
        "version": AP_EXPORT_VERSION,
        "goal": goal or {"kind": "ganon"},
        "keyrings": bool(keyrings),
        "items": {i: title(i.split("@")[0]) for i in sorted(named) if i},
        "settings": settings,
        "progression": sorted(progression),
        "counts_as": dict(sorted(counts_as.items())),
        "own_dungeon": sorted(dungeon_items) if keys_mode == 1 else [],
        "groups": [{"name": name, "items": sorted(items)} for name, items, _ in groups],
        "locations": locations,
        "pool": dict(sorted(pool.items())),
        "fixed": [{"rule": rule_ways(need), "item": item} for need, item in fixed_more],
    }


def write(path, export):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(export, f, indent=1, ensure_ascii=False)
        f.write("\n")
