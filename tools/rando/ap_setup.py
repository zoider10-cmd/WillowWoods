"""A player's Archipelago files, made on their own PC from their own game (rando_seed.py --ap-setup FOLDER).

Archipelago needs the Willow Woods world (archipelago/willow_woods) with its catalog: every check's name and id, which
the seed tool reads from the game's files. Nothing made from the game is in the repository or a release
(CONTRIBUTING.md), so each player makes their own world here, from the game they built:

  willow_woods.apworld   the world (its code from rando/archipelago/willow_woods), its catalog (data/catalog.json:
                         the seed tool's --ap-export with every setting that adds checks on, CATALOG_SETTINGS) and
                         data/local.json: where this PC's seed tool, Python, romfs and game folder are, so that a room
                         generated here makes each Willow Woods player's list from their settings (logic.list_from_settings)
                         and the client finds the game folder without being told
  <name>.yaml            the player's options for Archipelago: their name and their Randomizer settings, nothing of
                         the game, so it may be sent to whoever generates the room
  HOW-TO-PLAY.txt        the steps (HOW_TO_PLAY)

The .apworld holds the catalog and this PC's paths: it stays on this PC (HOW_TO_PLAY says so).
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

WORLD = "willow_woods"
APWORLD = WORLD + ".apworld"
# (the catalog's settings: every setting that adds a check at the value that adds the most; Dungeon entrances and Boss
#  shuffle stay off, as the export forces them for Archipelago. The ids are the checks' hashes, so another player's
#  catalog made from the same version names the same checks the same way)
CATALOG_SETTINGS = {
    "rando_on": 1, "rando_seed": 1, "rando_chests": 3, "rando_skulltulas": 3, "rando_quests": 1, "rando_songs": 3, "rando_ocarinas": 1,
    "rando_heart_pieces": 1, "rando_shops": 1, "rando_shop_shelves": 1, "rando_scrubs": 1, "rando_dungeon_rewards": 1, "rando_keys": 2,
    "rando_keyrings": 1, "rando_maps": 1, "rando_boss_keys": 1, "rando_major": 1, "rando_frogs": 1, "rando_light_arrows": 1,
    "rando_sword_shield": 1, "rando_master_sword": 1, "rando_open_door": 1, "rando_letter": 1, "rando_magic": 1, "rando_pots": 1,
    "rando_gerudo_card": 1, "rando_progressive": 1, "rando_triforce_hunt": 5, "rando_triforce_need": 0,
    "rando_open_forest": 1, "rando_open_deku": 1,
}
NAME_OK = re.compile(r"^[A-Za-z0-9 _\-]{1,16}$")   # (Archipelago's slot names: up to 16 letters; kept to plain ones here)


def ini_text(settings):
    """an options file of these settings (key=value lines)"""
    return "".join("%s=%s\n" % (k, settings[k]) for k in sorted(settings))


def run_export(python, seed_tool, romfs, settings, out):
    """the seed tool's --ap-export of these settings, in a folder of its own (nothing of a game folder is read or
    written but the romfs); the list, or RuntimeError with what the tool said"""
    with tempfile.TemporaryDirectory(prefix="ww-ap-") as work:
        with open(os.path.join(work, "hookshot_options.ini"), "w", encoding="utf-8", newline="\n") as f:
            f.write(ini_text(settings))
        r = subprocess.run([python, "-I", seed_tool, romfs, "--game", work, "--ap-export", out],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not os.path.isfile(out):
            raise RuntimeError(((r.stdout or "") + (r.stderr or "")).strip()[-900:] or "the seed tool ended with %d" % r.returncode)
    with open(out, encoding="utf-8") as f:
        return json.load(f)


def player_settings(ini):
    """the Randomizer's lines of an options file's text, as the YAML carries them: rando_* (numbers as numbers)"""
    out = {}
    for line in ini.splitlines():
        key, eq, value = (p.strip() for p in line.lstrip("﻿").partition("="))
        if eq and key.startswith("rando_"):
            out[key] = int(value) if re.fullmatch(r"-?\d+", value) else value
    return out


def yaml_text(name, settings):
    """the player's options file for Archipelago (JSON's strings are YAML's: names and values quoted)"""
    lines = ["# Willow Woods: %s's options for Archipelago. Made by the Willow Woods launcher from your Randomizer settings." % name,
             "# Send it to whoever generates the room (it holds nothing of the game). Keep your settings as they are",
             "# until you have played: a changed setting and the game can't build the room's seed.",
             "name: %s" % json.dumps(name), "game: Willow Woods", "Willow Woods:", "  settings:"]
    lines += ["    %s: %s" % (k, json.dumps(settings[k])) for k in sorted(settings)]
    return "\n".join(lines) + "\n"


def pack_world(world_dir, catalog, local, lists=None):
    """the .apworld's bytes: the world's files (no caches, no catalog of the folder), data/catalog.json and data/local.json"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for top, dirs, files in os.walk(world_dir):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for n in sorted(files):
                rel = os.path.relpath(os.path.join(top, n), world_dir).replace(os.sep, "/")
                if n.endswith((".pyc", ".pyo")) or rel.startswith("data/") and rel != "data/.gitignore":
                    continue
                z.write(os.path.join(top, n), WORLD + "/" + rel)
        z.writestr(WORLD + "/data/catalog.json", json.dumps(catalog, ensure_ascii=False, separators=(",", ":")))
        z.writestr(WORLD + "/data/local.json", json.dumps(local, ensure_ascii=False, indent=1))
        for key, data in sorted((lists or {}).items()):   # (a list made here, by its settings' key: logic.settings_key)
            z.writestr(WORLD + "/data/lists/%s.json" % key, json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return buf.getvalue()


HOW_TO_PLAY = """Willow Woods in Archipelago: how to play
=========================================

Archipelago is a multiworld randomizer: your items can be in other players' games, theirs in yours.
These files were made from YOUR game on this PC. Keep {apworld} on this PC: it holds names read from
your game. {yaml} holds only your name and settings and may be sent to anyone.

1. Install Archipelago {min_ap} or newer: https://github.com/ArchipelagoMW/Archipelago/releases
2. Open {apworld} (double-click, or Archipelago's Launcher > Install APWorld). Restart Archipelago's Launcher.
3. The room is made by ONE player (the "host"), on their PC, with every player's options file:
   - If you make the room: put {yaml} and the other players' files in Archipelago's Players folder, then
     Archipelago's Launcher > Generate. The output folder gets a zip: host it (Launcher > Host, or upload it
     on archipelago.gg's "Host Game" page).
   - Another Willow Woods player can make it too, with their own {apworld} and your {yaml}.
   - A host who doesn't have Willow Woods can't make the room: let a Willow Woods player make it.
   Everyone needs the same Willow Woods version (the launcher shows it).
4. Your game's file: in the room's zip (or the host sends it) there is one file whose name ends in
   .apww.json and has your name. In the Willow Woods launcher's Randomizer page, Archipelago bar:
   Choose game file... and pick it.
5. Start Archipelago's Launcher > "Willow Woods Client" and connect to the room's address
   (such as archipelago.gg:12345). It finds your game folder by itself.
6. Press Play in the Willow Woods launcher and START A NEW GAME (an older save never sends or gets items).
   Checks you find are sent; items others find for you are given to you one at a time, with who sent them.
7. When you are done: Leave on the Archipelago bar, and Play makes plain seeds again.

Keep your Randomizer settings as they are until the room is over. Dungeon entrances and Boss shuffle
are always off in Archipelago games.
"""


def setup(python, seed_tool, romfs, game, out, name, ini_path, min_ap):
    """writes out/APWORLD, out/<name>.yaml and out/HOW-TO-PLAY.txt; a list of what was written"""
    if not NAME_OK.match(name or ""):
        raise ValueError("the player's name must be 1 to 16 letters, digits, spaces, - or _ (got %r)" % name)
    here = os.path.dirname(os.path.abspath(seed_tool))
    world_dir = os.path.join(here, "archipelago", WORLD)
    if not os.path.isfile(os.path.join(world_dir, "__init__.py")):
        raise ValueError("this game folder has no Archipelago world (%s): build the game again with this version" % world_dir)
    try:
        with open(ini_path, encoding="utf-8-sig", errors="replace") as f:
            mine = player_settings(f.read())
    except OSError as e:
        raise ValueError("the settings file could not be read (%s)" % (e.strerror or e))
    if not mine.get("rando_on"):
        raise ValueError("the Randomizer is off: turn it on and choose your settings first")
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ww-cat-") as work:
        catalog = run_export(python, seed_tool, romfs, CATALOG_SETTINGS, os.path.join(work, "catalog.json"))
        own = run_export(python, seed_tool, romfs, mine, os.path.join(work, "mine.json"))   # (the player's own settings make a list: else stop here, not at the room)
    logic = world_logic(world_dir)
    lists = {logic.settings_key(mine): own}   # (a room made with this world needs no seed tool for this player: on Linux the
    #  AppImage's Python is gone once it is closed)
    local = {"python": os.path.abspath(python), "seed_tool": os.path.abspath(seed_tool), "romfs": os.path.abspath(romfs),
             "game": os.path.abspath(game), "settings_line": catalog.get("settings")}
    written = []
    for fname, data in ((APWORLD, pack_world(world_dir, catalog, local, lists)), ("%s.yaml" % name, yaml_text(name, mine).encode("utf-8")),
                        ("HOW-TO-PLAY.txt", HOW_TO_PLAY.format(apworld=APWORLD, yaml="%s.yaml" % name, min_ap=min_ap).replace("\n", os.linesep).encode("utf-8"))):
        path = os.path.join(out, fname)
        with open(path + ".new", "wb") as f:
            f.write(data)
        os.replace(path + ".new", path)
        written.append(path)
    return written, len(catalog["locations"])


def world_logic(world_dir):
    """the world's logic.py (no Archipelago in it): its settings_key names the packed lists as the world looks them up"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("willow_woods_logic", os.path.join(world_dir, "logic.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def min_ap_version(world_dir):
    try:
        with open(os.path.join(world_dir, "archipelago.json"), encoding="utf-8") as f:
            return json.load(f).get("minimum_ap_version") or "0.6"
    except (OSError, ValueError):
        return "0.6"


if __name__ == "__main__":
    sys.exit("run it through rando_seed.py <romfs> --game <game folder> --ap-setup <folder> --ap-name <name>")
