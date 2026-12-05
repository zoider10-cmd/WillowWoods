"""Willow Woods (the randomizer for the Ocarina of Time remake, this repository) as an Archipelago world.

Each player's checks, rules and items come from the seed tool: `rando_seed.py <romfs> --ap-export <file>` with that
player's launcher settings (tools/rando/ap_export.py). The player's options name that file (list_file). The names
and ids every player shares come from the catalog, data/catalog.json beside this file: the same export made with
every setting that adds checks turned on (tools/rando/archipelago/README.md). Both are made from the game's files on the PC
that has the game, and stay there: neither is in the repository.

The rules, the names and the ids: logic.py. What generation writes for the game: generate_output.
"""
import json
import os
import pkgutil
from dataclasses import dataclass

from BaseClasses import Item, ItemClassification, Location, Region
from Fill import fill_restrictive
from Options import FreeText, OptionDict, PerGameCommonOptions
from worlds.AutoWorld import World

from worlds.LauncherComponents import Component, Type, components, launch as launch_component

from . import logic


def launch_client(*args: str):
    """Archipelago's Launcher's "Willow Woods Client": client.py"""
    from .client import launch
    launch_component(launch, name="WillowWoodsClient", args=args)


components.append(Component("Willow Woods Client", func=launch_client, component_type=Type.CLIENT))


def read_catalog():
    """the catalog, or None when this world has none (a checkout without data/catalog.json)"""
    try:
        raw = pkgutil.get_data(__name__, "data/catalog.json")
    except (OSError, ValueError):
        raw = None
    return json.loads(raw.decode("utf-8")) if raw else None


def read_local():
    """data/local.json: the PC that made this world (ap_setup.py): its seed tool, Python, romfs and game folder; {} without"""
    try:
        raw = pkgutil.get_data(__name__, "data/local.json")
    except (OSError, ValueError):
        raw = None
    try:
        return json.loads(raw.decode("utf-8")) if raw else {}
    except ValueError:
        return {}


def kept_list(key):
    """data/lists/<key>.json: a list made with the world (ap_setup.py packs its player's own), or None"""
    try:
        raw = pkgutil.get_data(__name__, "data/lists/%s.json" % key)
    except (OSError, ValueError):
        raw = None
    try:
        return json.loads(raw.decode("utf-8")) if raw else None
    except ValueError:
        return None


CATALOG = read_catalog()
LOCAL = read_local()
ITEM_IDS, LOCATION_IDS = logic.tables(CATALOG) if CATALOG else ({}, {})
CLASSES = {"progression": ItemClassification.progression, "useful": ItemClassification.useful,
           "filler": ItemClassification.filler}


class ListFile(FreeText):
    """The file the seed tool wrote for this player with --ap-export: their checks, rules and items."""
    display_name = "List file"
    default = ""


class Settings(OptionDict):
    """The player's Randomizer settings (the launcher writes them in their options file): the room's generator makes
    their list from them with its own Willow Woods."""
    display_name = "Settings"
    default = {}


@dataclass
class WillowWoodsOptions(PerGameCommonOptions):
    list_file: ListFile
    settings: Settings


class WillowWoodsItem(Item):
    game = logic.GAME
    game_item = None   # (the game's own item this is: what the seed tool puts in its check)


class WillowWoodsLocation(Location):
    game = logic.GAME
    check = None   # (the list's location: its id is the actor's hash)


class WillowWoodsWorld(World):
    """The Ocarina of Time remake's randomizer, Willow Woods."""
    game = logic.GAME
    options_dataclass = WillowWoodsOptions
    options: WillowWoodsOptions
    topology_present = False
    item_name_to_id = ITEM_IDS
    location_name_to_id = LOCATION_IDS

    def generate_early(self):
        if not CATALOG:
            raise Exception("%s: this world has no catalog (data/catalog.json): see tools/rando/archipelago/README.md" % self.game)
        path = str(self.options.list_file.value or "")
        settings = dict(self.options.settings.value or {})
        if path:
            if not os.path.isfile(path):
                raise Exception("%s, player %s: list_file names no file (%r): write it with rando_seed.py --ap-export" % (
                    self.game, self.player_name, path))
            data = logic.load(path)
        elif settings:
            try:
                data = logic.list_from_settings(LOCAL, settings, self.player_name, kept_list)
            except ValueError as e:
                raise Exception("%s, player %s: %s" % (self.game, self.player_name, e))
        else:
            raise Exception("%s, player %s: the options name no settings: make the options file with the Willow Woods launcher "
                            "(Randomizer page, Archipelago bar, Set up)" % (self.game, self.player_name))
        try:
            self.list = logic.Player(data, CATALOG)
        except ValueError as e:
            raise Exception("%s, player %s: %s" % (self.game, self.player_name, e))
        unknown = sorted({self.list.name(i) for i, _ in self.list.pool()} - set(ITEM_IDS))
        if unknown:
            raise Exception("%s: items not in the world's catalog (%s): make the catalog again" % (self.game, ", ".join(unknown[:5])))

    def make_item(self, game_item):
        name = self.list.name(game_item)
        item = WillowWoodsItem(name, CLASSES[self.list.classification(game_item)], ITEM_IDS.get(name), self.player)
        item.game_item = game_item
        return item

    def create_item(self, name):
        """an item by its Archipelago name (start inventory, plando): the first game item of that name"""
        game_item = next((i for i in sorted(self.list.data["items"]) if self.list.name(i) == name), None)
        if game_item is None:
            raise KeyError("%s has no item %r" % (self.game, name))
        return self.make_item(game_item)

    def get_filler_item_name(self):
        return self.list.name("TBox_Rupee_Green")

    def create_regions(self):
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)
        locked = {x["id"]: item for x, item in self.list.locked()}
        for x in self.list.data["locations"]:
            name = self.list.location_name[x["id"]]
            if x["id"] in locked:   # (a check that keeps its item: an event, counted by the rules, sent by no one)
                loc = WillowWoodsLocation(self.player, name, None, menu)
                loc.place_locked_item(self.make_item(locked[x["id"]]))
            else:
                loc = WillowWoodsLocation(self.player, name, LOCATION_IDS[name], menu)
            loc.check = x
            menu.locations.append(loc)
        for k, fixed in enumerate(self.list.data["fixed"]):   # (a Gold Skulltula that keeps its token: an event too)
            loc = WillowWoodsLocation(self.player, "Kept %s #%d" % (self.list.name(fixed["item"]), k + 1), None, menu)
            loc.check = {"rule": fixed["rule"], "may_hold": None, "group": None}
            loc.place_locked_item(self.make_item(fixed["item"]))
            menu.locations.append(loc)

    def create_items(self):
        for game_item, n in self.list.pool():
            self.multiworld.itempool += [self.make_item(game_item) for _ in range(n)]

    def pre_fill(self):
        """the lessons' `only` spots first, as the seed tool fills them (place(): fill_only): each one of the few items
        it may hold, placed by Archipelago's fill so the rules still hold"""
        mine = [it for it in self.multiworld.itempool if it.player == self.player]
        chosen = self.list.only_spots(self.random, [it.game_item for it in mine])
        if not chosen:
            return
        items = []
        for _, game_item in chosen:
            items.append(next(it for it in mine if it.game_item == game_item and all(it is not x for x in items)))
        for it in items:
            self.multiworld.itempool.remove(it)
        spots = [self.multiworld.get_location(self.list.location_name[x["id"]], self.player) for x, _ in chosen]
        state = self.multiworld.get_all_state(False)
        fill_restrictive(self.multiworld, state, spots, items, single_player_placement=True, lock=True, allow_partial=False,
                         name="Willow Woods lessons")

    def set_rules(self):
        player = self.player
        group_items = {}   # (an item of a group goes to its group's checks only: the songs, the rewards)
        for g in self.list.data["groups"]:
            for i in g["items"]:
                group_items[self.list.name(i)] = g["name"]
        for loc in self.multiworld.get_locations(player):
            rule = self.list.rule(loc.check["rule"])
            loc.access_rule = lambda state, rule=rule: logic.met(rule, lambda n: state.count(n, player))
            if loc.address is None:
                continue
            own, foreign = self.list.may_hold(loc.check)
            never = self.list.never(loc.check)
            group = loc.check["group"]
            passing = loc.check.get("passing")   # (there only for a while: nothing anyone needs, ap_export)

            def fits(item, own=own, foreign=foreign, group=group, never=never, passing=passing):
                if item.player != player:
                    return foreign and group is None and not (passing and (item.advancement or item.useful))
                if group_items.get(item.name) != group:
                    return False
                return item.name not in never and (own is None or item.name in own)
            loc.item_rule = fits
        goal = self.list.goal()
        self.multiworld.completion_condition[player] = lambda state: logic.met(goal, lambda n: state.count(n, player))

    def fill_slot_data(self):
        return {"settings": self.list.data["settings"], "goal": self.list.data["goal"], "list_version": self.list.data["version"]}

    def generate_output(self, output_directory):
        """<out name>.apww.json: what the seed tool puts in each of this player's checks. For each check (its actor's
        hash): the game item when it is this player's own, else the Archipelago item, its player and how it counts
        (the game shows it as another player's item)."""
        placements = {}
        for loc in self.multiworld.get_locations(self.player):
            if loc.address is None or loc.item is None:
                continue
            item = loc.item
            own = item.player == self.player
            placements[loc.check["id"]] = {
                "item": item.game_item if own else None,
                "name": item.name,
                "player": self.multiworld.get_player_name(item.player),
                "game": item.game,
                "progression": bool(item.classification & ItemClassification.progression),
            }
        out = {"format": "willow-woods-archipelago", "version": 1, "seed": self.multiworld.seed_name, "slot": self.player_name,
               "settings": self.list.data["settings"], "placements": placements,
               "receive": {name: next((i for i in sorted(self.list.data["items"]) if self.list.name(i) == name), None)
                           for name in sorted({self.list.name(i) for i in self.list.data["items"] if i})}}   # (every item it may be sent: starting items too)
        path = os.path.join(output_directory, "%s.apww.json" % self.multiworld.get_out_file_name_base(self.player))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1, ensure_ascii=False)
