"""Willow Woods for Archipelago: the seed tool's list (tools/rando/ap_export.py) as Archipelago's names, ids and
rules. Nothing here imports Archipelago, so tests/test_ap_world_logic.py checks it without it.

Names. An item's name is the list's words for it, with three exceptions:
  - a small key's tag (Item_Dungeon_SmallKey@<dungeon>#<n>) is "<dungeon> Small Key", or "<dungeon> Key Ring" with
    Key rings: a rule that asks for n tags asks for n of them;
  - a Boss Key's tag (Item_Dungeon_BossKey@<dungeon>) is "<dungeon> Boss Key";
  - with Progressive items, an upgrade of a family (PROGRESSIVE) is "Progressive <family>": the game gives the next
    one Link lacks whatever was found (host/hos_main.c hos_oot_pouch_add), and the seed tool's rules already ask for
    the ones under an upgrade (rando_seed.progressive_need), so a rule naming k of a family asks for k of them.
Two items with the same words keep them for the first by id; the next have their own last word after them.

Ids. A location's is its actor's hash (16 hex digits) cut to LOCATION_BITS: the same check keeps it across settings and
versions. An item's comes from its name (item_id).
"""
import collections
import hashlib
import json

GAME = "Willow Woods"
LOCATION_BITS = 52
ITEM_BASE = 1 << 50

SMALL_KEY, BOSS_KEY = "Item_Dungeon_SmallKey", "Item_Dungeon_BossKey"
TOKEN = "Item_Token_Gold"
TRIFORCE = "Item_TriforcePiece"
PROGRESSIVE = {   # (rando_seed.PROGRESSIVE_TIERS, lowest first)
    "Strength": ("Item_Gauntlet_Goron", "Item_Gauntlet_Silver", "Item_Gauntlet_Gold"),
    "Wallet": ("Item_Wallet_Medium", "Item_Wallet_Large"),
    "Scale": ("Item_Scale_Silver", "Item_Scale_Gold"),
    "Hookshot": ("Item_Hookshot", "Item_Longshot"),
}
FAMILY_OF = {item: family for family, tiers in PROGRESSIVE.items() for item in tiers}
USEFUL = {"Obj_Heart_Piece", "Obj_Heart_Container", "Item_Shield_Mirror", "TBox_Shield_Hylian", "Item_Arrow_Ice",
          "Item_NayruLove", "Item_FaroreWind", "Item_FairyBless_DefenseDouble", "Item_FairyBless_MP"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dungeon_words(lists):
    """{area folder: its name in words} from the lists' locations"""
    return {x["area"]: x["area_name"] for data in lists for x in data["locations"]}


def item_words(lists):
    """{game item: its words}, two items of the same words told apart (see above), from one or more lists"""
    words = {}
    for data in lists:
        for item, w in data["items"].items():
            words.setdefault(item.split("@")[0], w)
    out, used = {}, collections.Counter()
    for item in sorted(words):
        w = words[item]
        used[w] += 1
        out[item] = w if used[w] == 1 else "%s (%s)" % (w, item.split("_")[-1])
    return out


def item_name(item, words, dungeons, progressive=False, keyrings=False):
    """an item's Archipelago name (see above)"""
    base, _, tag = item.partition("@")
    if base == SMALL_KEY and tag:
        return "%s %s" % (dungeons.get(tag.split("#")[0], tag.split("#")[0]), "Key Ring" if keyrings else "Small Key")
    if base == BOSS_KEY and tag:
        return "%s Boss Key" % dungeons.get(tag, tag)
    if progressive and base in FAMILY_OF:
        return "Progressive " + FAMILY_OF[base]
    return words.get(base, base)


def all_item_names(catalog, words, dungeons):
    """every name an item may have under any settings: the catalog's items as they are and progressive, and each
    dungeon's keys both ways"""
    names = set()
    for item in catalog["items"]:
        for progressive in (False, True):
            for keyrings in (False, True):
                names.add(item_name(item, words, dungeons, progressive, keyrings))
    for dungeon in {x["area"] for x in catalog["locations"] if x["dungeon"]}:
        names |= {item_name("%s@%s#1" % (SMALL_KEY, dungeon), words, dungeons, keyrings=k) for k in (False, True)}
        names.add(item_name("%s@%s" % (BOSS_KEY, dungeon), words, dungeons))
    return names


def item_id(name):
    """an item's id, from its name: the same name has the same id in every version"""
    return ITEM_BASE + int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:6], "big")


def location_id(hex_id):
    return int(hex_id, 16) & ((1 << LOCATION_BITS) - 1)


def tables(catalog):
    """(item_name_to_id, location_name_to_id) of the catalog; a clash of ids is an error"""
    words, dungeons = item_words([catalog]), dungeon_words([catalog])
    items = {n: item_id(n) for n in sorted(all_item_names(catalog, words, dungeons))}
    locations = {x["name"]: location_id(x["id"]) for x in catalog["locations"]}
    for kind, t in (("item", items), ("location", locations)):
        if len(set(t.values())) != len(t):
            raise ValueError("two %ss of the catalog have one id" % kind)
    return items, locations


class Player:
    """One player's list, read against the catalog: names, the pool, each location's rule and what it may hold."""

    def __init__(self, data, catalog):
        if data.get("version", 0) < 4:
            raise ValueError("the list is from an older seed tool (version %s): make it again with --ap-export" % data.get("version"))
        self.data = data
        self.progressive = " progressive 1" in " " + data["settings"]
        self.keyrings = bool(data.get("keyrings"))
        self.words = item_words([catalog, data])
        self.dungeons = dungeon_words([catalog, data])
        by_id = {x["id"]: x for x in catalog["locations"]}
        missing = [x["name"] for x in data["locations"] if x["id"] not in by_id]
        if missing:
            raise ValueError("%d checks of the list are not in the world's catalog (%s...): make the catalog again" % (len(missing), missing[0]))
        self.location_name = {x["id"]: by_id[x["id"]]["name"] for x in data["locations"]}
        self.progression = set(data["progression"])
        self.token_name = self.name(TOKEN)
        self.counts_as = {self.name(k): self.name(v) for k, v in data["counts_as"].items()}
        ruled = {i for x in data["locations"] for way in x["rule"] or () for i in way if not i.startswith("Tokens:")}
        self.gating = {self.name(i) for i in self.progression | ruled}
        if any(i.startswith("Tokens:") for x in data["locations"] for way in x["rule"] or () for i in way):
            self.gating.add(self.token_name)
        if data["goal"]["kind"] == "triforce":
            self.gating.add(self.name(TRIFORCE))

    def name(self, item):
        return item_name(item, self.words, self.dungeons, self.progressive, self.keyrings)

    def classification(self, item):
        """"progression", "useful" or "filler" of a game item"""
        name = self.name(item)
        return "progression" if name in self.gating else "useful" if item.split("@")[0] in USEFUL else "filler"

    def way(self, way):
        """one way of a rule as [(names any of which count, how many)]: a tag or an upgrade counted per item, Tokens:N
        as N tokens, an item another counts as (counts_as) either of them"""
        need = collections.Counter()
        tokens = 0
        for item in way:
            if item.startswith("Tokens:"):
                tokens = max(tokens, int(item.split(":")[1]))
            else:
                need[self.name(item)] += 1
        if tokens:
            need[self.token_name] = max(need[self.token_name], tokens)
        out = []
        for name, n in sorted(need.items()):
            alts = (name,) + tuple(sorted(k for k, v in self.counts_as.items() if v == name))
            out.append((alts, n))
        return out

    def rule(self, ways):
        """a location's rule as ways of way(); None (a rule the seed tool does not know) asks for every gating item"""
        if ways is None:
            ways = [sorted(self.progression)]
        return [self.way(w) for w in ways]

    def goal(self):
        """the goal's rule: Triforce Hunt's pieces, else every gating item (Ganon's Castle's rule: rando_seed RULES)"""
        g = self.data["goal"]
        if g["kind"] == "triforce":
            return [[((self.name(TRIFORCE),), int(g["pieces"]))]]
        return self.rule([sorted(self.progression)])

    def may_hold(self, x):
        """(the names of this player's items it may hold, or None for any; whether another player's item may go there):
        another's item goes where a filler item of this world may, never to an `only` spot (a lesson: one of its own
        few items, filled first: only_spots)"""
        if x["may_hold"] is None:
            return None, True
        own = {self.name(i) for i in x["may_hold"]}
        return own, not x.get("only") and any(self.classification(i) == "filler" for i in x["may_hold"])

    def never(self, x):
        """the names of this player's items a check may not hold whatever may_hold says (the doubled magic on a shelf)"""
        return {self.name(i) for i in x.get("never") or ()}

    def only_spots(self, rng, pool):
        """[(location, game item)] for the `only` spots, each given one of the pool's items it may hold (pool: game
        items, one per copy; those taken are removed from it), the spot with the fewest choices first, the item at
        random. The world places them with Archipelago's fill first; a spot with nothing left is an error."""
        spots = [x for x in self.data["locations"] if x.get("only") and x["shuffled"] and x["vanilla"] not in set(self.data.get("own_dungeon") or ())]
        out = []
        while spots:
            spots.sort(key=lambda x: (sum(1 for i in pool if i in x["may_hold"]), x["id"]))
            x = spots.pop(0)
            choices = sorted(i for i in set(pool) if i in x["may_hold"])
            if not choices:
                raise ValueError("%s: nothing left in the pool that it may hold" % x["name"])
            item = rng.choice(choices)
            pool.remove(item)
            out.append((x, item))
        return out

    def pool(self):
        """[(game item, how many)] of the shuffled checks, the own-dungeon ones left to locked()"""
        own = set(self.data.get("own_dungeon") or ())
        locked = collections.Counter(x["vanilla"] for x in self.data["locations"] if x["shuffled"] and x["vanilla"] in own)
        return [(item, n - locked[item]) for item, n in sorted(self.data["pool"].items()) if n - locked[item] > 0]

    def locked(self):
        """[(location, its game item)] that keep their item: the checks that are not shuffled, and with Dungeon keys:
        Own dungeon the dungeon items in their own chests (an Archipelago world does not yet place them in their own
        dungeon: kept as they are)"""
        own = set(self.data.get("own_dungeon") or ())
        return [(x, x["vanilla"]) for x in self.data["locations"] if not x["shuffled"] or x["vanilla"] in own]


def met(rule, count):
    """whether a rule (Player.rule) is met, count(name) being how many of that item the player has"""
    return any(all(sum(count(a) for a in alts) >= n for alts, n in way) for way in rule)
