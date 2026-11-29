"""What the Willow Woods AppImage opens (builder/linux/willow/AppRun): a game folder's menu (willow_menu.py).

    willow_app.py                                       the folder chosen before; asked for when there is none, or it is gone
    willow_app.py [--play | --launch] <game folder>     that one

It can't install the game yet: the folder must be a built one. The choice is kept in $XDG_CONFIG_HOME/willow-woods/game.txt
(a name of our own: the project's ~/.local/share/hookshot and ~/Games/Hookshot are never used)."""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_menu as menu  # noqa: E402  (same folder; python -I leaves it off the path)
import willow_play as play  # noqa: E402


def choice_file(environ=os.environ):
    base = environ.get("XDG_CONFIG_HOME") or ""
    return os.path.join(base if os.path.isabs(base) else os.path.expanduser("~/.config"), "willow-woods", "game.txt")


def built(folder):
    return bool(folder) and bool(play.game_exe(folder)) and os.path.isfile(os.path.join(folder, "image.bin"))


def chosen():
    """the folder chosen before, None when there is none or it isn't a built game (a drive that is away, say)"""
    try:
        with open(choice_file(), encoding="utf-8") as f:
            folder = f.read().rstrip("\n")
    except (OSError, UnicodeError):
        return None
    return folder if os.path.isabs(folder) and built(folder) else None


def keep(folder):
    path = choice_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(folder + "\n")
    os.replace(path + ".part", path)


def pick_folder(which=shutil.which, run=subprocess.run):
    """a folder picked in a window, None when cancelled or there is no way to ask"""
    title = "Choose your Willow Woods game folder"
    if which("kdialog"):
        command = ["kdialog", "--title", title, "--getexistingdirectory", os.path.expanduser("~")]
    elif which("zenity"):
        command = ["zenity", "--file-selection", "--directory", "--title=" + title]
    else:
        return None
    try:
        done = run(command, stdout=subprocess.PIPE, text=True)
    except OSError:
        return None
    folder = done.stdout.rstrip("\n")
    return folder if done.returncode == 0 and os.path.isabs(folder) else None


def find(ask=play.choose, pick=pick_folder):
    """the game folder to open, None to close"""
    folder = chosen()
    while not folder:
        if ask(play.NAME, "This test version can't install the game yet. It can open a Willow Woods game folder that is "
               "already built on this PC.", [("pick", "Choose a game folder"), ("close", "Close")]) != "pick":
            return None
        picked = pick()
        if picked and built(picked):
            folder = picked
            try:
                keep(folder)
            except (OSError, UnicodeError) as e:
                play.tell("The folder is opened, but will be asked for again next time:\n\n%s" % e)
        elif picked:
            play.tell("There is no built game in %s." % picked)
    return folder


def main(argv):
    if argv and argv[0] in ("--play", "--launch"):
        argv = argv[1:]
    if len(argv) > 1 or (argv and argv[0].startswith("-")):
        print(__doc__)
        return 2
    folder = argv[0] if argv else find()
    return play.main([folder], menu.opened) if folder else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
