"""Willow Woods' menu on Linux: Play, Choose save, New seed, Settings, Cosmetics, Archipelago, Paste seed ID and the save's seed ID,
asked with kdialog or zenity; the settings and the cosmetics have a window each (willow_settings.py, willow_cosmetics.py). It
also says when there is a newer Willow Woods (willow_update.py), and can open its page. Play itself is willow_play.py's.

    python3 -I builder/linux/willow_menu.py <game folder>

A new seed, pasted or not, always goes to an empty save: no save with progress is started over or written to (the Windows
launcher can start one over; this has no such choice). It is made of the settings there are now, the window's or the
ID's. For the save played, only settings that move no item can be changed: apply_settings() refuses any other, whatever
the window answers.

The saves are the Windows launcher's, in the same files (Launcher.cs SaveSlots): the save played is in user/save_rando, the
others wait in user/save_slots/save_rando/<name>, with <name>.collected.txt (the Tracker's record), and each has its seed
in user/save_slots/seeds. switch() changes all of it or none: every step has its undo, and willow_play.py's SWITCHING file is
there meanwhile. If it is still there at the next start (the power went, or an undo failed), nothing is changed or started.
"""
import contextlib
import json
import os
import random
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_ap as ap  # noqa: E402  (same folder; python -I leaves it off the path)
import willow_ids as ids  # noqa: E402
import willow_layout as layout  # noqa: E402
import willow_looks as looks  # noqa: E402
import willow_plan as plan  # noqa: E402
import willow_play as play  # noqa: E402
import willow_update as update  # noqa: E402

DEFAULTS = 10
SYSTEM_PYTHON = "/usr/bin/python3"   # (the one with PyGObject: the build's own has no window toolkit)


class SaveError(Exception):
    pass


# ---- the saves ----
def root(game):
    return os.path.join(game, "user", play.SLOTS, play.RANDO)


def list_file(game):
    return root(game) + ".txt"


def live(game):
    return os.path.join(game, "user", play.RANDO)


def same(a, b):
    return a.lower() == b.lower()


def waiting(game, name):
    """a waiting save's folder (one of that name in other letters' cases is it, as on Windows)"""
    try:
        for there in sorted(os.listdir(root(game))):
            if same(there, name) and os.path.isdir(os.path.join(root(game), there)):
                return os.path.join(root(game), there)
    except FileNotFoundError:
        pass
    return os.path.join(root(game), name)


def record(game, name):
    """a waiting save's record of the checks collected"""
    return waiting(game, name) + ".collected.txt"


def has_files(path):
    return any(files for _, _, files in os.walk(path))


def saves(game):
    """(the save played, every save in its order, {a save's name in small letters: its slot, 1 to 10}): Launcher.cs
    SaveSlots.Names and Slots"""
    lines = play.read_lines(list_file(game))
    current = (play.clean(lines[0]) if lines else "") or None
    names, slots, plain, used = [], {}, [], set()

    def add(name):
        if name and not any(same(name, n) for n in names):
            names.append(name)
            return True
        return False
    for line in lines[1:]:
        number, bar, rest = line.partition("|")
        name = play.clean(rest if bar else line)
        if not add(name):
            continue
        n = int(number) if bar and re.fullmatch(r"[0-9]{1,2}", number) else 0
        if 1 <= n <= DEFAULTS and n not in used:
            used.add(n)
            slots[name.lower()] = n
        else:
            plain.append(name)
    if not names and current is None:
        current = "Save 1"
        for n in range(1, DEFAULTS + 1):
            add("Save %d" % n)
            plain.append("Save %d" % n)
    for name in plain:
        m = re.fullmatch(r"Save ([0-9]{1,2})", name)
        n = int(m.group(1)) if m else 0
        if 1 <= n <= DEFAULTS and n not in used:
            used.add(n)
            slots[name.lower()] = n
    try:   # (a save waiting in its folder that the list forgot is still a save)
        for there in sorted(os.listdir(root(game))):
            if os.path.isdir(os.path.join(root(game), there)) and there == play.clean(there):
                add(there)
    except FileNotFoundError:
        pass
    if current is None:
        current = "Save 1"
    if not any(same(current, n) for n in names):
        names.insert(0, current)
    return current, names, slots


def kept(game, name):
    return os.path.isfile(play.seed_find(game, name)[0])


def is_empty(game, name, current):
    return not has_files(live(game) if same(name, current) else waiting(game, name))


def free_save(game):
    """a save for a new game: the first that holds nothing, no seed and no record, else one more ("Save 11" and on)"""
    current, names, _ = saves(game)

    def unused(name):
        return not same(name, current) and not has_files(waiting(game, name)) and not kept(game, name) and \
            not os.path.lexists(play.seed_find(game, name)[1]) and not os.path.lexists(record(game, name))
    for name in names:
        if unused(name):
            return name
    n = DEFAULTS + 1
    while any(same("Save %d" % n, name) for name in names) or not unused("Save %d" % n):
        n += 1
    return "Save %d" % n


def left_stage(game, stage):
    """what an old change of save left in its folder: a seed is set aside, and any other file stays, in a folder of its own"""
    for there in sorted(os.listdir(stage)):
        path = os.path.join(stage, there)
        if there.startswith("rando-seed") and os.path.isdir(path):
            play.protect(game, path, "It was left by a change of save.", half=not there.endswith(".new"))
            play.remove_tree(path)
    if not has_files(stage):
        shutil.rmtree(stage)
        return
    n = 1
    while os.path.lexists("%s_%d" % (stage, n)):
        n += 1
    os.rename(stage, "%s_%d" % (stage, n))


def switch(game, name, new_seed=None):
    """The save `name` made the one played, with its seed: the one played goes out whole, the chosen one comes in. new_seed:
    name is a save free_save gave, and these lines are its seed's settings (its files are made after, by the seed tool).
    All of it or none; SaveError or OSError says why not."""
    current, names, slots = saves(game)
    found = next((n for n in names if same(n, name)), None)
    if new_seed is None and found is None:
        raise SaveError("That save is not there any more.")
    if new_seed is not None and not same(name, free_save(game)):
        raise SaveError("\"%s\" is not an empty save any more." % name)
    name = found or name
    if same(name, current):
        return
    stage = play.stage(game)
    here, out, come = live(game), waiting(game, current), waiting(game, name)
    out_record, come_record = record(game, current), record(game, name)
    now_record = os.path.join(game, "rando", "collected.txt")
    for path in (here, out, come, root(game), play.seed_mod(game)):
        if os.path.islink(path):
            raise SaveError("%s is a link, so nothing was changed." % path)
    if has_files(here) and os.path.lexists(out):
        raise SaveError("\"%s\" has saves waiting already, so nothing was changed. Look in:\n%s" % (current, out))
    play.check_closed(game)
    none_kept, mod = not kept(game, current), play.seed_mod(game)
    # (with none kept, it would take another's later. With the randomizer off, Play can't make it: then it isn't asked for)
    if play.rando_on(game) and has_files(here) and none_kept and play.seed_bad(game):
        raise SaveError("The randomizer seed of \"%s\" isn't finished, so nothing was changed. Choose Play first, to make it again."
                        % current)
    play.live_settle(game)
    if none_kept:
        play.seed_keep(game, current)   # (as Windows: one never played from here keeps the seed there is now)
    elif has_files(here):
        play.seed_repair(game, current)   # (an older launcher's copy could stop part way)
    # (a damaged copy never stops a change of save: the seed there is, is set aside when no copy is the same)
    held, why = os.path.join(os.path.dirname(mod), ".s"), "\"%s\" was played, then another save was chosen." % current
    if new_seed is not None or kept(game, name):
        play.protect(game, mod, why, half=has_files(here) and play.seed_state(game, current) not in ("whole", "none"))
    gone = play.swap_names(game, mod)[2]
    for left in (held, play.swap_names(game, mod)[1]):   # (an old switch's or swap's: its seed is safe, or stays)
        if os.path.lexists(left) and (left == held or os.path.lexists(mod)):
            play.protect(game, left, "It was left by a change that was stopped.", half=True)
            play.take_away(left, gone)
    if os.path.lexists(gone):   # (one that was being taken away: it is safe elsewhere)
        play.remove_tree(gone)
    if os.path.isdir(stage):   # (an old switch's leavings: that one ended well, or SWITCHING would still be there)
        left_stage(game, stage)
    text, files = play.seed_settle(game, name)
    play.check_closed(game)
    # ---- all that has to be copied or written, made beside its place (willow_plan.py) ----
    moves, made, copy = [], [], play.swap_names(game, mod)[0]

    def ready(path, lines):
        """the file's next text, ready beside it, and its moves"""
        for end in (plan.NEW, plan.OLD):   # (an old switch's: that one is over)
            if os.path.lexists(path + end):
                os.remove(path + end)
        made.append(path + plan.NEW)
        play.write_lines(path + plan.NEW, lines)
        if os.path.lexists(path):
            moves.append((path, path + plan.OLD))
        moves.append((path + plan.NEW, path))
    try:
        for folder in (root(game), stage, os.path.dirname(now_record), os.path.dirname(mod), os.path.dirname(text)):
            os.makedirs(folder, exist_ok=True)
        if os.path.isdir(here):
            moves.append((here, out if has_files(here) else os.path.join(stage, "empty")))
        if os.path.isdir(come):
            moves.append((come, here))
        else:
            os.mkdir(os.path.join(stage, "new"))
            moves.append((os.path.join(stage, "new"), here))
        for source, target in ((out_record, os.path.join(stage, "old_record.txt")), (now_record, out_record), (come_record, now_record)):
            if os.path.isfile(source):
                moves.append((source, target))
        if new_seed is not None:
            ready(text, new_seed)
        if new_seed is not None or os.path.isfile(text):
            if os.path.lexists(copy):
                play.remove_tree(copy)
            if new_seed is None and os.path.isdir(files):
                made.append(copy)
                play.copy_tree(files, copy)
            if os.path.isdir(mod):
                moves.append((mod, held))   # (beside it: mods/ can be on another drive than user/)
            if copy in made:
                moves.append((copy, mod))
            lines = play.options_with(game, play.read_lines(text) if new_seed is None else new_seed)
            if new_seed is not None and not play.rando_on(game):
                lines = [line for line in lines if line.partition("=")[0].strip() != "rando_on"]
                at = next((i for i, line in enumerate(lines) if play.seed_line(line)), len(lines))
                lines[at:at] = ["rando_on=1"]
            ready(play.options_file(game), lines)
        if not found:
            names = names + [name]
        ready(list_file(game), [name] + ["%d|%s" % (slots[n.lower()], n) if n.lower() in slots else n for n in names])
        play.check_closed(game)
        whole = plan.write(game, {"from": current, "to": name}, moves)
    except BaseException:   # (nothing was moved yet)
        if not os.path.lexists(play.switching(game)):
            for path in made:
                with contextlib.suppress(OSError):
                    play.remove_tree(path) if os.path.isdir(path) else os.remove(path)
            shutil.rmtree(stage, ignore_errors=True)
        raise
    # ---- and now only moves ----
    try:
        plan.run(game, whole, lambda: play.check_closed(game))
    except play.NotNow as e:
        raise SaveError("Changing the save stopped part way: %s\n\nClose the game. The next time this menu is started, it asks to undo the "
                        "change. Don't start the game any other way before that." % e) from e
    except (OSError, shutil.Error) as e:
        try:
            if os.path.lexists(play.switching(game)):
                plan.undo(game, whole, lambda: play.check_closed(game))
        except (OSError, shutil.Error, plan.NotProved) as again:
            raise SaveError("Changing the save failed (%s), and it could not all be put back (%s).\n\nNothing more will be changed. Keep the "
                            "game folder as it is, with all its saves. The next time this menu is started, it asks to undo the change if "
                            "that is safe. If it can't, ask for help:\n%s" % (e, again, play.HELP)) from e
        raise


def drop_new(game, name):
    """a save new_save made, taken away again once another is the one played: its seed, and its name if it has no slot.
    Never one with files"""
    current, names, slots = saves(game)
    if same(name, current) or has_files(waiting(game, name)):
        return
    text, files = play.seed_settle(game, name)
    play.protect(game, files, "\"%s\" was a new save that could not be made." % name, play.read_lines(text))
    if os.path.isfile(text):
        os.remove(text)
    if os.path.isdir(files):
        shutil.rmtree(files)
    if os.path.isdir(waiting(game, name)):   # (empty folders at most)
        shutil.rmtree(waiting(game, name))
    names = [n for n in names if not same(n, name) or n.lower() in slots]
    play.write_lines(list_file(game), [current] + ["%d|%s" % (slots[n.lower()], n) if n.lower() in slots else n for n in names])


# ---- seeds ----
def number(text):
    return int(text) if text.isascii() and text.isdigit() else 0


def id_of(lines):
    v = play.values(lines)
    return ids.make(number(v.get("rando_seed", "0")), {k: number(v.get(k, "0")) for k, _, _ in ids.table()})


def seed_of(game, name):
    """the lines of the save's own seed, else the settings there are now"""
    return play.read_lines(play.seed_find(game, name)[0]) if kept(game, name) else play.seed_lines(game)


def new_lines(game, seed, picks=None, start=None):
    """a new seed's lines: the settings there are now with that number; picks (a seed ID's): its settings in their place.
    What no ID holds (the starting items) stays as it is, as on Windows, unless start (their codes) is given; a rando_import
    line goes: it would undo the rest"""
    drop = {"rando_seed", "rando_import"} | set(picks or ()) | ({"rando_start_items"} if start is not None else set())
    lines = [line for line in play.seed_lines(game) if line.partition("=")[0].strip() not in drop]
    return lines + ["%s=%d" % pick for pick in (picks or {}).items()] + \
        (["rando_start_items=" + ",".join(start)] if start else []) + ["rando_seed=%d" % seed]


def new_save(game, name, lines, tool=play.run_tool):
    """the new save made the one played and its seed made. None, or what went wrong: then the save played before is the one
    played again, on its own seed, and the new one is gone"""
    before = saves(game)[0]
    was_on = play.rando_on(game)
    # (with no seed kept for it, and none that can be now, this save could not come back to the one it is played on)
    if has_files(live(game)) and not kept(game, before) and play.seed_changes_unasked(game):
        return "\"%s\" has no seed of its own kept, and the randomizer seed there is now wasn't made with the settings there are now. " \
               "So if the new seed couldn't be made, that save's items could move. Choose Play first, or Choose save to change to " \
               "another save, then make the new seed." % before
    switch(game, name, lines)
    problem = tool(game, "rando_seed.py", "rando-seed", True, "last_run.txt")
    if problem is None and play.seed_bad(game):
        problem = "The seed tool didn't finish the seed."
    if problem is None and not os.path.isdir(play.seed_mod(game)):
        problem = "The seed tool made no seed. Are Chests off in these settings? In Randomizer settings, turn them on or " \
                  "choose a preset."
    if problem is None:
        play.seed_keep(game, name)
        return None
    switch(game, before)
    if not was_on:
        lines = play.read_lines(play.options_file(game))
        play.write_lines(play.options_file(game), ["rando_on=0" if line.startswith("rando_on=") else line for line in lines])
    drop_new(game, name)
    return problem


# ---- the menu ----
def ask_text(title, text, initial="", which=shutil.which, run=subprocess.run):
    """a line typed or pasted, None when cancelled or there is no way to ask"""
    if which("kdialog"):
        command = ["kdialog", "--title", title, "--inputbox", text, initial]
    elif which("zenity"):
        command = ["zenity", "--entry", "--title=" + title, "--text=" + text, "--entry-text=" + initial]
    else:
        return None
    try:
        done = run(command, stdout=subprocess.PIPE, text=True)
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def inform(title, text, which=shutil.which, run=subprocess.run):
    """something to read that is nothing wrong (play.tell is for that)"""
    try:
        if which("kdialog"):
            run(["kdialog", "--title", title, "--msgbox", text])
        elif which("zenity"):
            run(["zenity", "--info", "--title=" + title, "--no-markup", "--text=" + text])
    except OSError:
        pass


notice = play.notice


def choose_save(game, ask):
    current, names, _ = saves(game)
    others = [n for n in names if not same(n, current) and not is_empty(game, n, current)]
    if not others:
        play.tell("There is no other save with progress. New seed makes a new one.")
        return
    tags = {str(i + 1): n for i, n in enumerate(others)}
    picked = ask("Choose save", "Now: \"%s\". It is kept as it is, with its seed. Change to:" % current,
                 [(tag, n + ("" if kept(game, n) else "   (no seed of its own kept)")) for tag, n in tags.items()])
    if picked is None:
        return
    name = tags[picked]
    if not kept(game, name) and ask(
            "No seed kept for this save", "\"%s\" has no seed of its own kept here, so it would be played on the seed there "
            "is now. Its chests may not hold what they held before." % name,
            [("no", "Don't change the save (recommended)"), ("yes", "Change to it anyway")]) != "yes":
        return
    switch(game, name)


def make_new(game, ask, seed, picks, tool, start=None):
    """whether the new save is ready to be played"""
    current, _, _ = saves(game)
    name, lines = free_save(game), new_lines(game, seed, picks, start)
    about = "the settings you chose" if start is not None else "the seed ID's settings" if picks else \
        "the randomizer settings there are now"
    if start is None and any(line.startswith("rando_start_items=") and line.partition("=")[2].strip() for line in lines):
        about += " (and the starting items there are now, which a seed ID does not hold)"
    here = "\"%s\" is kept as it is, with its progress and its seed." % current if not is_empty(game, current, current) \
        else "\"%s\", played now, has no progress." % current
    if ask("New seed", "A new, empty save, \"%s\", will be made and played next, with %s.\n\nSeed ID: %s\n\n%s Choose save goes "
           "back to a save with progress.\n\nMaking the seed takes about half a minute, then the game starts."
           % (name, about, id_of(lines), here),
           [("no", "Cancel"), ("yes", "Make the seed in \"%s\" and play" % name)]) != "yes":
        return False
    notice("Making the new seed. The game starts when it is ready.")
    problem = new_save(game, name, lines, tool)
    if problem is not None:
        play.tell("The seed could not be made, so \"%s\" is the save played, as before:\n\n%s" % (current, problem))
    return problem is None


def settings_now(game):
    """({every setting: its value}, [the starting items' codes]) of the options file; one out of its range is 0, as the
    seed's ID has it"""
    v = play.values(play.seed_lines(game))
    now = {key: number(v.get(key, "0")) for key, _, c in ids.table()}
    return {key: now[key] if now[key] < len(c) else 0 for key, _, c in ids.table()}, \
        layout.start_codes(v.get("rando_start_items", ""))


def apply_settings(game, values, start):
    """the options file given these settings, for the save played. Only ones that move no item: SaveError for any other"""
    before, start_before = settings_now(game)
    different = layout.changed(before, values)
    free = play.no_item_keys(before, values, play.values(seed_of(game, saves(game)[0])))
    if start != start_before or any(key not in free for key in different):
        raise SaveError("Some of those changes move items, so they need a new seed. Nothing was changed.")
    lines = play.read_lines(play.options_file(game))
    for key in different:
        line = "%s=%d" % (key, values[key])
        at = [i for i, old in enumerate(lines) if old.partition("=")[0].strip() == key]
        if at:
            lines[at[0]] = line
            lines = [old for i, old in enumerate(lines) if i not in at[1:]]
        else:
            after = [i for i, old in enumerate(lines) if play.seed_line(old)]
            lines.insert(after[-1] + 1 if after else len(lines), line)
    if different:
        play.write_lines(play.options_file(game), lines)


def some_seed():
    return random.SystemRandom().randint(1, ids.SEED_MAX - 1)


PRESET_CHOICES = [(str(n), name + (" (a good start)" if n == 0 else "")) for n, (name, _) in enumerate(layout.PRESETS)] + \
    [("settings", "Choose each setting myself")]


def from_choice(game, ask, window, tool, picked):
    """one of PRESET_CHOICES, done: whether the new save is ready to be played"""
    if picked == "settings":
        return settings(game, ask, window, tool)
    return picked is not None and make_new(game, ask, some_seed(), layout.preset(int(picked)), tool, settings_now(game)[1])


def new_seed(game, ask, window, tool):
    """New seed: whether the new save is ready to be played. With no setting chosen yet (a first install has none, and no seed
    can be made of none), a preset is asked for first, or the settings' window, as the Windows launcher says to"""
    if any(settings_now(game)[0].values()):
        return make_new(game, ask, some_seed(), None, tool)
    return from_choice(game, ask, window, tool, ask(
        "New seed", "No randomizer settings have been chosen yet. Choose a preset to start with. You can change the settings "
        "for your next seed in Randomizer settings.", PRESET_CHOICES))


def play_off(game, ask, window, tool):
    """Play with the randomizer off, as it is after a first install: whether to start. A seed is offered first, in a new, empty
    save as always. The normal game is the last choice, only ever started by choosing it, and asked about again next time"""
    mine = [("mine", "Use my settings")] if any(settings_now(game)[0].values()) else []
    picked = ask("Play", "The randomizer is off. Choose how to make a randomizer seed, or play without it. A seed is made in a "
                 "new, empty save, so your other saves are kept.",
                 mine + PRESET_CHOICES + [("off", "Play without the randomizer")])
    if picked == "off":
        return True
    if picked == "mine":
        return make_new(game, ask, some_seed(), None, tool)
    return from_choice(game, ask, window, tool, picked)


SHOWN = json.dumps({"shown": True})   # (a window's first line, once it is up)


def show_window(script, what, state, run):
    """a window's answer, None when it was cancelled; SaveError when it could not be shown. what: its name, in words"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and k != "LD_LIBRARY_PATH"}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), script)
    try:
        done = run([SYSTEM_PYTHON, "-I", path], input=json.dumps(state) + "\n", stdout=subprocess.PIPE,
                   stderr=subprocess.PIPE, text=True, env=env)
    except OSError as e:
        raise SaveError("The %s window could not be opened, so nothing was changed:\n\n%s" % (what, e)) from e
    print(done.stderr, end="", file=sys.stderr)
    said = done.stdout.strip().splitlines()
    if done.returncode or SHOWN not in said:
        raise SaveError("The %s window could not be shown, or stopped, so nothing was changed. It needs %s.\n\n%s"
                        % (what, play.WINDOWS_NEED, done.stderr.strip()[-600:]))
    said = said[said.index(SHOWN) + 1:]
    return json.loads(said[-1]) if said and said[-1] != SHOWN else None


def settings_window(state, run=subprocess.run):
    return show_window("willow_settings.py", "settings", state, run)


def cosmetics_window(state, run=subprocess.run):
    return show_window("willow_cosmetics.py", "cosmetics", state, run)


def cosmetics(game, window):
    """the cosmetics chosen in the window, written: the changed lines of hookshot_cosmetics.ini alone. Play makes them"""
    path = os.path.join(game, "hookshot_cosmetics.ini")
    answer = window({"values": looks.read(play.read_lines(path))})
    if answer is None:
        return
    values, lines = looks.checked(answer), play.read_lines(path)
    new = looks.changed_lines(lines, values)
    if new != lines:
        play.write_lines(path, new)


def settings(game, ask, window, tool):
    """whether a new save was made of the settings, ready to be played"""
    values, start = settings_now(game)
    current = saves(game)[0]
    free = play.no_item_keys(values, play.values(seed_of(game, current)))
    answer = window({"values": values, "start": start, "save": current, "free": free_save(game), "fixed": sorted(free),
                     "locked": sorted(play.NO_ITEM_KEYS - free)})
    if answer is None:
        return False
    action, values, start = layout.checked(answer)
    if action == "apply":
        apply_settings(game, values, start)
        return False
    return make_new(game, ask, random.SystemRandom().randint(1, ids.SEED_MAX - 1), values, tool, start)


def ap_setup(game, text, run=None):
    """Make my files: the player's name asked, then their files for Archipelago made from this game (willow_ap.setup)"""
    name = ""
    while True:
        name = text("Archipelago", "Your name in the Archipelago room (up to 16 letters, digits, spaces, - or _):", name)
        if not name:
            return
        name = name.strip()
        if ap.NAME_OK.match(name):
            break
        play.tell("Use 1 to 16 letters, digits, spaces, - or _.")
    notice("Making your files for Archipelago. This takes about ten seconds.")
    fds = () if play.LOCK is None else (play.LOCK,)
    problem = ap.setup(game, name, run, fds) if run else ap.setup(game, name, fds=fds)
    if problem:
        play.tell("Your Archipelago files could not be made:\n\n" + problem)
    else:
        inform("Archipelago", ap.SETUP_WORDS % name + "\n\nThe folder: " + os.path.join(game, ap.SETUP_FOLDER))


def archipelago(game, ask, tool, pick=None, text=None):
    """The Archipelago entry (willow_ap.py): make the player's files; with a game played, leave it or choose another file;
    without, choose one. A file chosen is put in place and its seed made in a new, empty save, played next: an Archipelago
    game is a new game of its seed. Whether that save is ready to be played"""
    playing = ap.status(game)
    setup = [("setup", "Make my files for Archipelago…")]
    if playing:
        picked = ask("Archipelago", playing + ".\n\nIts seed is built from the game's file Archipelago made for you, in the save "
                     "made when it was chosen. Items other players send come in through the Willow Woods client.",
                     [("back", "Back"), ("leave", "Leave the Archipelago game"), ("other", "Choose another game file…")] + setup)
    else:
        picked = ask("Archipelago", "Archipelago: a game shared with other players, each in their own game.\n\nMake your files "
                     "first (HOW-TO-PLAY.txt there says the rest), then choose the game file the room made for you.",
                     [("back", "Back"), ("other", "Choose game file…")] + setup)
    if picked == "setup":
        ap_setup(game, text or ask_text)
        return False
    if playing:
        if picked == "leave":
            if ask("Leave Archipelago", "Leave the Archipelago game?\n\nThe next seed is shuffled from your settings again. The "
                   "game's file is kept beside it, as %s in the rando folder." % (os.path.basename(ap.FILE) + ap.LEFT),
                   [("no", "Cancel"), ("yes", "Leave the Archipelago game")]) == "yes":
                ap.leave(game)
                inform("Archipelago", "You left the Archipelago game. Choose save goes back to a save of another seed; New seed "
                       "makes one.")
            return False
        if picked != "other":
            return False
    elif picked != "other":
        return False
    chosen = (pick or ap.pick_file)()
    if chosen is None:
        return False
    try:
        ap.read(chosen)
    except ValueError as e:
        play.tell(str(e))
        return False
    current, _, _ = saves(game)
    name = free_save(game)
    if ask("Archipelago", "A new, empty save, \"%s\", will be made and played next, with the Archipelago game in this file:\n\n%s"
           "\n\nIts items are where Archipelago put them. Keep the Randomizer settings as they were when your list for "
           "Archipelago was made. \"%s\" is kept as it is.\n\nMaking the seed takes about half a minute, then the game starts."
           % (name, chosen, current), [("no", "Cancel"), ("yes", "Make the seed in \"%s\" and play" % name)]) != "yes":
        return False
    before = ap.use(game, chosen)
    notice("Making the Archipelago seed. The game starts when it is ready.")
    try:
        problem = new_save(game, name, new_lines(game, some_seed()), tool)
    except BaseException:
        ap.restore(game, before)
        raise
    if problem is not None:
        ap.restore(game, before)
        play.tell((ap.SETTINGS_WORDS.replace("The game was not started.", "") if ap.settings_changed(problem) else
                   "The Archipelago seed could not be made:\n\n" + problem) +
                  "\n\n\"%s\" is the save played, as before, with the game it played." % current)
        return False
    ap.drop_before(before)
    return True


def check_update(ask, updates):
    """Check for updates, or the newer version there is: what is known, and its page if they want it"""
    if not updates.newer():   # (asked for: looked at again, and waited for)
        updates.start()
        updates.wait(update.ASKED_WAIT)
    tag = updates.newer()
    if tag:
        if ask("Update available", "Willow Woods %s is out. This game is %s.\n\nIts page says what is new, and whether it has a "
               "Linux download. From here, nothing is downloaded or installed."
               % (tag, updates.have), [("open", "Open its page"), ("back", "Back")]) == "open" and not update.open_page(tag):
            play.tell("The page could not be opened. It is at:\n%s" % (update.PAGE + tag))
    elif not updates.done:
        play.tell("Could not check for updates. Are you offline? Everything else works without it.")
    elif updates.latest is None:
        inform("No updates", "Willow Woods has no releases to compare with.")
    elif updates.have is None:
        play.tell("The newest Willow Woods is %s, but this game's version could not be read, so they can't be compared."
                  % updates.latest)
    else:
        inform("Up to date", "There is no newer Willow Woods.\n\nThis game: %s\nNewest release: %s"
               % (updates.have, updates.latest))


def menu(game, ask=play.choose, text=ask_text, tool=play.run_tool, window=settings_window,
         cosmetics_page=cosmetics_window, updates=None, others=None):
    """True: play the save there is now. updates: willow_update.py's Check, already started; None: nothing is looked up.
    others(): another game or the install, chosen (willow_app.py): True when this menu is to end for it; None: not offered"""
    while True:
        try:
            current, _, _ = saves(game)
            on = play.rando_on(game)
            about = ("Save: \"%s\"%s" % (current, "   (empty: a new game)" if is_empty(game, current, current) else "")) if on \
                else "The randomizer is off. Play helps you make a randomizer seed."
            tag = updates.newer() if updates else None
            playing = ap.status(game)
            if playing and on:
                about += "\n%s" % playing
            if tag:
                about += "\n\nUpdate available: %s" % tag
            other = [("other", "Choose another game or install…")] if others else []
            look = [("update", "Update available: %s" % tag if tag else "Check for updates")] if updates else []
            picked = ask(play.NAME, about, [("play", "Play"), ("save", "Choose save"), ("new", "New seed (with the settings there are now)"),
                                            ("settings", "Randomizer settings"), ("cosmetics", "Cosmetics"),
                                            ("archipelago", "Archipelago: " + playing if playing else "Archipelago…"),
                                            ("paste", "Paste seed ID"), ("id", "Show this save's seed ID")] + other + look)
            if picked is None:
                return False
            if picked == "play":
                if on or play_off(game, ask, window, tool):
                    return True
                continue
            if picked in ("new", "paste") and playing:   # (the seed tool would build the Archipelago game's seed all the same)
                play.tell("This folder plays an Archipelago game: its seed comes from the game's file, not from a seed's number "
                          "or ID. Choose Archipelago and leave it first.")
                continue
            if picked == "save":
                choose_save(game, ask)
            elif picked == "new":
                if new_seed(game, ask, window, tool):
                    return True
            elif picked == "settings":
                if settings(game, ask, window, tool):
                    return True
            elif picked == "cosmetics":
                cosmetics(game, cosmetics_page)
            elif picked == "archipelago":
                if archipelago(game, ask, tool, text=text):
                    return True
            elif picked == "other":
                if others():
                    return False
            elif picked == "update":
                check_update(ask, updates)
            elif picked == "paste":
                pasted = text("Paste seed ID", "Paste the seed ID here (Ctrl+V). It goes to a new, empty save.")
                if pasted:
                    seed, picks = ids.read(pasted)
                    if make_new(game, ask, seed, picks, tool):
                        return True
            else:
                text("Seed ID", "The seed ID of \"%s\", to copy (Ctrl+C):" % current, id_of(seed_of(game, current)))
        except ids.BadID as e:
            play.tell("That is not a seed ID: %s." % e)
        except (SaveError, OSError, shutil.Error, ValueError) as e:
            play.tell(str(e))
            if os.path.lexists(play.switching(game)):
                return False


def opened(game, others=None):
    """the menu as the player opens it: with the look for a newer version, which it waits for a moment at most"""
    updates = update.Check(game)
    updates.start()
    updates.wait(update.START_WAIT)
    return menu(game, updates=updates, others=others)


if __name__ == "__main__":
    sys.exit(play.main(sys.argv[1:], opened))
