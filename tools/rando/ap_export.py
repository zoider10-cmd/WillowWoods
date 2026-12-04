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
               id, name, area, area_name, kind, vanilla (what it holds in the game), dungeon (true, false, or null
               for a gift), shuffled (false: it keeps its own item, with why), rule (a list of ways; each way a
               list of items, all of them asked for; [] in the list: a way that asks for nothing), may_hold (null:
               anything, else the items it may be given), group (null, or the name of a group of items it shares
               only with the group's other spots: songs, rewards)
  pool         {item: how many}, the items of the shuffled checks
  fixed        [{rule, item}]: places that are not checks and keep an item the rules count (a Gold Skulltula that
               keeps its token)

Names are made here for people (area, what it is, the end of its hash); the id is what stays the same.
"""
import collections
import json

AP_EXPORT_VERSION = 1


def rule_ways(need):
    """a rule as a list of ways (each a sorted list of items): a frozenset is one way, an Either (a tuple of
    frozensets) its ways; None (a place the rules do not know) is null"""
    if need is None:
        return None
    ways = need if isinstance(need, tuple) else (need,)
    return [sorted(way) for way in ways]


def location_name(area_name, kind, words, h):
    """a check's name: "<area>: <what it is> [<the hash's last 6 digits>]" """
    what = {"skulltula": "Gold Skulltula", "piece": "Piece of Heart", "pot": "Pot", "chest": "Chest"}.get(kind, words or kind)
    if kind == "chest" and words:
        what = "Chest (%s)" % words
    return "%s: %s [%06x]" % (area_name, what, h & 0xFFFFFF)


def spot_kind(s):
    """chest, gift, scrub, song, reward, shop, skulltula, piece or pot, from a spot's fifth field (a chest's: its
    actor's file)"""
    return s[4] if s[4] in ("gift", "scrub", "song", "reward", "shop", "skulltula", "piece", "pot") else "chest"


def build(spots, needs, which, keys_mode, dungeon_items, loose, holds, groups, only, fixed_more, progression,
          counts_as, settings, area_names, item_words):
    """The export as a dict. spots: {hash: [area, item, dungeon, why it stays, kind or actor file, position or name,
    event]} (rando_seed.main), needs: {hash: rule}, which and keys_mode as place() takes them, holds {hash: items},
    groups [(name, items, hashes)], only {hash: (items, more items)}, fixed_more [(rule, item)]."""
    locations, pool = [], collections.Counter()
    group_of = {h: name for name, _, hashes in groups for h in hashes}
    names = set()
    for h, s in spots.items():
        area, item, dungeon, why = s[0], s[1], s[2], s[3]
        # (the same spots stay as place() leaves them)
        if not why and dungeon is not None and (which == 1 and dungeon or which == 2 and not dungeon):
            why = "not this Chests setting's"
        if not why and keys_mode == 0 and item in dungeon_items and item not in loose:
            why = "a dungeon's key, map or compass (Dungeon keys: Off)"
        kind = spot_kind(s)
        words = s[5] if kind != "chest" and isinstance(s[5], str) else item_words(item)
        area_name = area_names.get(area, area)
        name = location_name(area_name, kind, words, h)
        if name in names:
            raise ValueError("two checks named %s" % name)
        names.add(name)
        may = set(holds[h]) if h in holds else None
        if h in only:
            allowed = set(only[h][0]) | set(only[h][1])
            may = allowed if may is None else may & allowed
        locations.append({
            "id": "%016x" % h, "name": name, "area": area, "area_name": area_name, "kind": kind, "vanilla": item,
            "dungeon": dungeon, "shuffled": not why, "why": why or None, "rule": rule_ways(needs.get(h)),
            "may_hold": sorted(may) if may is not None else None, "group": group_of.get(h),
        })
        if not why:
            pool[item] += 1
    return {
        "version": AP_EXPORT_VERSION,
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
