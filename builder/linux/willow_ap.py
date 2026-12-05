"""Willow Woods' menu on Linux: the Archipelago game a game folder plays (the owner, 2026-12-04), as the Windows launcher's
Archipelago bar does (launcher/Launcher.cs OnApChoose, OnApLeave).

A game folder plays an Archipelago game while <game>/rando/archipelago.apww.json is there (tools/rando/rando_seed.py
AP_GAME_FILE): the seed tool then builds every seed from it, its items where Archipelago put them. The menu's "Archipelago"
entry (willow_menu.py archipelago) puts a file Archipelago made in its place, or sets it aside as <name>.left to leave the
game. Unlike Windows it then makes the seed in a new, empty save at once: an Archipelago game is played from a NEW game of
its seed (an older save sends and receives nothing: host/hos_main.c oot_ap_guard).

Python's standard library only, and no fcntl: its checks run on Windows too (tests/test_willow_ap.py).
"""
import json
import os
import re
import shutil
import subprocess
import sys

FILE = os.path.join("rando", "archipelago.apww.json")   # (rando_seed.py AP_GAME_FILE, in the game's rando folder)
FORMAT = "willow-woods-archipelago"                       # (rando_seed.py AP_FORMAT)
LEFT = ".left"
# (the end of the seed tool's message when the settings are not the ones the Archipelago list was made with:
#  rando_seed.py ap_gives; Launcher.cs looks for the same words)
SETTINGS_CHANGED = "or leave Archipelago (rando_seed.py --ap-leave"


def path(game):
    return os.path.join(game, FILE)


def read(file):
    """the game file's fields (a dict). ValueError: not a Willow Woods file from Archipelago, or not readable"""
    try:
        with open(file, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError("The file could not be read: %s" % e)
    except ValueError:
        data = None
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("This is not a Willow Woods file from Archipelago. Archipelago writes one for each Willow Woods player "
                         "when it makes a game: its name ends in .apww.json (in the game's zip).")
    return data


def status(game):
    """what the folder plays: None (no Archipelago game), else its words, as the Windows bar says them"""
    if not os.path.isfile(path(game)):
        return None
    try:
        data = read(path(game))
    except ValueError:
        return "Playing an Archipelago game (its file can't be read now)"
    slot, seed = str(data.get("slot") or ""), str(data.get("seed") or "")
    return "Playing %s Archipelago game%s" % (slot + "'s" if slot else "an",
                                               (", seed " + (seed[:6] + "..." if len(seed) > 6 else seed)) if seed else "")


def use(game, chosen):
    """the chosen file put in the folder's place, whole or not at all. Returns where the file played before was kept
    (put it back with restore), or None when there was none. ValueError: not such a file; OSError: not put in place"""
    read(chosen)
    target = path(game)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    before = None
    if os.path.isfile(target):
        if os.path.samefile(chosen, target):
            return None
        before = target + ".before"
        shutil.copyfile(target, before)
    shutil.copyfile(chosen, target + ".new")
    os.replace(target + ".new", target)
    return before


def restore(game, before):
    """the folder plays what it played before use(): that file back, or none"""
    target = path(game)
    if before:
        os.replace(before, target)
    elif os.path.isfile(target):
        os.remove(target)   # (the copy use() made: the chosen file itself is where it was)


def drop_before(before):
    if before and os.path.isfile(before):
        os.remove(before)


def leave(game):
    """the game file set aside (<name>.left beside it, the one left before replaced): the next seed is shuffled again"""
    target = path(game)
    if os.path.isfile(target):
        os.replace(target, target + LEFT)


def settings_changed(problem):
    """whether the seed tool's failure is the Archipelago game's settings not being the ones set now"""
    return bool(problem) and SETTINGS_CHANGED in problem


SETTINGS_WORDS = ("Your Archipelago game was made with other Randomizer settings than the ones set now, so its seed can't be "
                  "built.\n\nPut the settings back as they were when your list for Archipelago was made, or choose Archipelago "
                  "in the menu and leave the game to play without it.\n\nThe game was not started.")


NAME_OK = re.compile(r"^[A-Za-z0-9 _\-]{1,16}$")   # (tools/rando/ap_setup.py NAME_OK, Launcher.cs ApNameOk)
SETUP_FOLDER = "archipelago"   # (the player's files, in the game folder: Launcher.cs OnApSetup)


def setup(game, name, run=subprocess.run, fds=()):
    """the player's files for Archipelago made from this game (rando_seed.py --ap-setup, tools/rando/ap_setup.py) in
    <game>/archipelago: None when made, else what went wrong (its last 900 letters)"""
    tool, romfs = os.path.join(game, "rando", "rando_seed.py"), os.path.join(game, "romfs")
    if not os.path.isfile(tool) or not os.path.isdir(romfs):
        return "This game folder has no randomizer to make Archipelago files with."
    try:
        done = run([sys.executable, "-I", tool, romfs, "--game", game, "--ap-setup", os.path.join(game, SETUP_FOLDER), "--ap-name", name],
                   cwd=game, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", pass_fds=fds)
    except OSError as e:
        return str(e)
    return None if done.returncode == 0 else (done.stdout or "").strip()[-900:] or "it stopped without saying why"


SETUP_WORDS = ("Done! Your Archipelago files are ready. They are in the \"archipelago\" folder inside your game folder.\n\n"
               "• willow_woods.apworld: open this with Archipelago once, so it knows Willow Woods. Don't share it: it is made "
               "from your copy of the game.\n\n"
               "• %s.yaml: your entry for a room, just your name and settings. Send it to whoever makes the room (they need "
               "Willow Woods too), or keep it if you make the room yourself.\n\n"
               "• HOW-TO-PLAY.txt: all the steps, in order.\n\n"
               "Don't change your Randomizer settings until you have finished playing the room: it is made from the settings you "
               "have now.")   # (Launcher.cs ApSetupWords says the same)


def pick_file(which=shutil.which, run=subprocess.run):
    """a .apww.json file the player chose, or None"""
    title = "Choose your Archipelago game's file"
    home = os.path.expanduser("~")
    if which("kdialog"):
        command = ["kdialog", "--title", title, "--getopenfilename", home, "Willow Woods' file from Archipelago (*.apww.json)"]
    elif which("zenity"):
        command = ["zenity", "--file-selection", "--title=" + title, "--file-filter=Willow Woods' file from Archipelago | *.apww.json",
                   "--file-filter=All files | *"]
    else:
        return None
    try:
        done = run(command, stdout=subprocess.PIPE, text=True, errors="surrogateescape")
    except OSError:
        return None
    chosen = done.stdout.rstrip("\n")
    return chosen if done.returncode == 0 and os.path.isabs(chosen) and os.path.isfile(chosen) else None
