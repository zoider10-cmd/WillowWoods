"""How the randomizer's settings are shown on Linux, and which of them may change on a save being played: the Windows
launcher's Randomizer page and New seed window (launcher/Launcher.cs RandoLayout, RandoSeedForm, StartItemsForm).
tests/test_willow_settings.py checks this against it. The settings themselves are gpu/vk/oot_rando.h's (willow_ids.py).
Plain data and functions, no window: willow_settings.py shows them, willow_menu.py checks what it answers."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_ids as ids  # noqa: E402  (same folder; python -I leaves it off the path)

# (a pair of the Windows page is its two settings here, one after the other)
SECTIONS = (
    ("What's shuffled", "Where items can be", (
        "rando_chests", "rando_heart_pieces", "rando_scrubs", "rando_pots", "rando_skulltulas", "rando_skulltulas_day",
        "rando_quests", "rando_light_arrows", "rando_songs", "rando_ocarinas", "rando_shops", "rando_shop_shelves",
        "rando_fairy_prices", "rando_major", "rando_sword_shield", "rando_master_sword", "rando_gerudo_card", "rando_magic", "rando_keys",
        "rando_keyrings", "rando_boss_keys", "rando_maps", "rando_dungeon_rewards")),
    ("Open world", "What's open from a new game's start", (
        "rando_open_deku", "rando_open_forest", "rando_open_door", "rando_letter", "rando_ganon_bridge",
        "rando_bridge_medallions", "rando_water_gate")),
    ("Items", "How items work", (
        "rando_progressive", "rando_ageless", "rando_ageless_items", "rando_ageless_tunics")),
    ("Goal", "How the seed is won", (
        "rando_triforce_hunt", "rando_triforce_need")),
    ("Quality of life", "Moves no item", (
        "rando_skip_intro", "rando_skip_cutscenes", "rando_fast_push", "rando_fast_crawl", "rando_skull_kid_fast",
        "rando_skip_tower", "rando_any_fish", "rando_archery_wins", "rando_hints", "rando_house_hints", "rando_chest_size",
        "rando_start_rupees", "rando_rupee_fill", "rando_ammo_pickups", "rando_infinite_ammo", "rando_epona_song",
        "rando_free_scarecrow", "rando_castle_guards", "rando_gerudo_guards", "rando_soil_bottle", "rando_low_health")),
    ("Experimental", "Not finished: a seed may break or not be beatable", (
        "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle", "rando_jabu_adult", "rando_no_logic")),
)
# (a setting that means something only with one of these values of another: RandoDuo.BWhen, None any but 0)
NEEDS = {"rando_light_arrows": ("rando_quests", None), "rando_ocarinas": ("rando_songs", None),
         "rando_shop_shelves": ("rando_shops", None), "rando_bridge_medallions": ("rando_ganon_bridge", (2,)),
         "rando_triforce_need": ("rando_triforce_hunt", (1, 2, 3, 4, 5))}
HIDDEN = frozenset(("rando_frogs",))                          # (RandoHidden)
OFFERED = {"rando_dungeon_rewards": 2, "rando_songs": 3}      # (RandoNotYet: the first choices alone are offered)
SHOULD_WORK = frozenset((                                     # (the yellow dot)
    "rando_triforce_hunt", "rando_triforce_need",   # (moved from EXPERIMENTAL: the owner, 2026-12-06)
    "rando_ganon_bridge", "rando_bridge_medallions", "rando_hints", "rando_water_gate", "rando_magic", "rando_ageless_items",
    "rando_ageless_tunics", "rando_chest_size", "rando_master_sword", "rando_infinite_ammo", "rando_epona_song",
    "rando_ocarinas", "rando_any_fish", "rando_skull_kid_fast", "rando_skip_tower", "rando_fairy_prices",
    "rando_archery_wins", "rando_fast_push", "rando_maps", "rando_boss_keys", "rando_fast_crawl", "rando_pots",
    "rando_gerudo_card"))   # (rando_low_health: tested, the owner 2026-12-03)
EXPERIMENTAL = frozenset((                                    # (the red one: NotYetKeys)
    "rando_keys", "rando_dungeon_rewards", "rando_keyrings", "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle", "rando_jabu_adult",
    "rando_no_logic"))
# (a setting a preset does not name is its first choice)
PRESETS = (
    ("Beginner", {
        "rando_chests": 3, "rando_quests": 1, "rando_shops": 3, "rando_major": 1, "rando_progressive": 1,
        "rando_open_deku": 1, "rando_open_forest": 1, "rando_open_door": 1, "rando_ganon_bridge": 2, "rando_skip_intro": 1,
        "rando_skip_cutscenes": 1, "rando_start_rupees": 1, "rando_ammo_pickups": 2, "rando_rupee_fill": 1,
        "rando_skulltulas_day": 1}),
    ("Standard", {
        "rando_chests": 3, "rando_skulltulas": 3, "rando_heart_pieces": 1, "rando_quests": 1, "rando_light_arrows": 1,
        "rando_songs": 1, "rando_shops": 1, "rando_scrubs": 1, "rando_major": 1, "rando_sword_shield": 1,
        "rando_progressive": 1, "rando_open_forest": 1, "rando_open_door": 1, "rando_skip_intro": 1,
        "rando_skip_cutscenes": 1, "rando_ammo_pickups": 1, "rando_skulltulas_day": 1}),
    ("Everything shuffled", {
        "rando_chests": 3, "rando_skulltulas": 3, "rando_heart_pieces": 1, "rando_quests": 1, "rando_light_arrows": 1,
        "rando_songs": 2, "rando_shops": 2, "rando_shop_shelves": 1, "rando_scrubs": 1, "rando_dungeon_rewards": 2,
        "rando_keys": 2, "rando_major": 1, "rando_sword_shield": 1, "rando_progressive": 1, "rando_open_forest": 1,
        "rando_open_door": 1, "rando_skip_intro": 1, "rando_skip_cutscenes": 1, "rando_ammo_pickups": 1,
        "rando_skulltulas_day": 1}),
)
START_ITEMS = (
    ("KS", "Kokiri Sword"), ("DS", "Deku Shield"), ("DK", "Deku Sticks"), ("DN", "Deku Nuts"), ("HY", "Hylian Shield"),
    ("SL", "Fairy Slingshot"), ("BM", "Boomerang"), ("BB", "Bomb Bag"), ("BW", "Fairy Bow"), ("HS", "Hookshot"),
    ("LS", "Longshot"), ("HM", "Megaton Hammer"), ("LT", "Lens of Truth"), ("IB", "Iron Boots"), ("HB", "Hover Boots"),
    ("GB", "Goron's Bracelet"), ("SS", "Silver Scale"), ("FO", "Fairy Ocarina"), ("AW", "Adult's Wallet"),
    ("DF", "Din's Fire"), ("ZL", "Zelda's Lullaby"), ("EP", "Epona's Song"), ("SR", "Saria's Song"), ("SU", "Sun's Song"),
    ("ST", "Song of Time"), ("SO", "Song of Storms"), ("MI", "Minuet of Forest"), ("BF", "Bolero of Fire"),
    ("SE", "Serenade of Water"), ("NC", "Nocturne of Shadow"), ("RQ", "Requiem of Spirit"), ("PR", "Prelude of Light"))


def sections():
    """SECTIONS, and a last one of any setting in none (a new one is shown before anyone places it)"""
    placed = {key for _, _, keys in SECTIONS for key in keys} | HIDDEN
    other = tuple(key for key, _, _ in ids.table() if key not in placed)
    return SECTIONS + ((("Other", "", other),) if other else ())


def choices(key, now):
    """the choices offered for a setting, by their number: those made, and up to the one set now (an older one is kept and
    shown, never changed without a word)"""
    every = next(c for k, _, c in ids.table() if k == key)
    return every[:max(min(OFFERED.get(key, len(every)), len(every)), now + 1)]


def counts(key, values):
    """whether a setting means something with the others as they are"""
    if key not in NEEDS:
        return True
    other, wanted = NEEDS[key]
    return values[other] != 0 if wanted is None else values[other] in wanted


def preset(number):
    """every setting's value with a preset, as far as each is offered"""
    named = PRESETS[number][1]
    return {key: min(named.get(key, 0), min(OFFERED.get(key, len(c)), len(c)) - 1) for key, _, c in ids.table()}


def start_codes(text):
    """the starting items' codes of a rando_start_items value, the known ones, in START_ITEMS' order"""
    want = {code.strip().upper() for code in text.split(",")}
    return [code for code, _ in START_ITEMS if code in want]


def changed(before, after):
    return [key for key, _, _ in ids.table() if before[key] != after[key]]


def checked(answer):
    """(action, {every setting: its value}, [starting items' codes]) of the window's answer; ValueError when it is not one"""
    if not isinstance(answer, dict) or set(answer) != {"action", "values", "start"} or answer["action"] not in ("new", "apply"):
        raise ValueError("the settings window's answer could not be read")
    values, start = answer["values"], answer["start"]
    rows = {key: len(c) for key, _, c in ids.table()}
    if not isinstance(values, dict) or set(values) != set(rows) or \
            any(type(v) is not int or not 0 <= v < rows[key] for key, v in values.items()):
        raise ValueError("the settings window answered with a setting this version does not have")
    if not isinstance(start, list) or start != [code for code, _ in START_ITEMS if code in start]:
        raise ValueError("the settings window answered with a starting item this version does not have")
    return answer["action"], values, start
