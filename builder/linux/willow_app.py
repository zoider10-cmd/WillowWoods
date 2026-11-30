"""What the Willow Woods AppImage opens (builder/linux/willow/AppRun): a game folder's menu (willow_menu.py).

    willow_app.py                                       the folder chosen before; when there is none, or it is gone, it asks:
                                                        install the game (willow_install.py), or choose a built one
    willow_app.py [--play | --launch] <game folder>     that one
    willow_app.py --install <game file> <folder> [<language>]   install it, in a terminal

A folder whose install or update did not finish is never opened as a game: after an update, another can be chosen. The choice is kept in $XDG_CONFIG_HOME/willow-woods/game.txt
(a name of our own: the project's ~/.local/share/hookshot and ~/Games/Hookshot are never used)."""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import willow_install as install  # noqa: E402  (same folder; python -I leaves it off the path)
import willow_menu as menu  # noqa: E402
import willow_play as play  # noqa: E402
import willow_shortcut as shortcut  # noqa: E402


def choice_file(environ=os.environ):
    base = environ.get("XDG_CONFIG_HOME") or ""
    return os.path.join(base if os.path.isabs(base) else os.path.expanduser("~/.config"), "willow-woods", "game.txt")


def built(folder):
    return bool(folder) and bool(play.game_exe(folder)) and os.path.isfile(os.path.join(folder, "image.bin")) and \
        not install.unfinished(folder)


def explain(text, which=shutil.which, run=subprocess.run):
    """said with whatever this PC has: the menu needs kdialog or zenity, and without them nothing else would be seen"""
    print(text, file=sys.stderr)
    for name, command in (("notify-send", ["notify-send", "--app-name=" + play.NAME, play.NAME, text]),
                          ("gdbus", ["gdbus", "call", "--session", "--dest=org.freedesktop.Notifications",
                                     "--object-path=/org/freedesktop/Notifications",
                                     "--method=org.freedesktop.Notifications.Notify", play.NAME, "0", "", play.NAME, text,
                                     "[]", "{}", "0"]),
                          ("xmessage", ["xmessage", "-center", text])):
        if which(name):
            try:
                if run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL).returncode == 0:
                    return True
            except OSError:
                pass
    return False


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


def obtain(wanted, pick, installer):
    """a built game's folder, installed or picked (wanted), and remembered; None when there is none, which is said"""
    if wanted == "install":
        try:
            folder = installer()
        except install.InstallError as e:
            play.tell(str(e))
            return None
    else:
        folder = pick()
    if not folder:
        return None
    if install.unfinished(folder):
        play.tell("The install in %s didn't finish. Choose \"Install Willow Woods\" and that folder to continue it." % folder)
        return None
    problem = play.cut_short(folder)
    if problem:
        play.tell(problem)
        return None
    if not built(folder):
        play.tell("There is no built game in %s." % folder)
        return None
    return folder


def remember(folder):
    try:
        keep(folder)
    except (OSError, UnicodeError) as e:
        play.tell("The folder is opened, but will be asked for again next time:\n\n%s" % e)


def find(ask=play.choose, pick=pick_folder, installer=install.window):
    """the game folder to open, None to close"""
    folder = chosen()
    while not folder:
        wanted = ask(play.NAME, "Install Willow Woods from your own copy of the game, or open one that is already on this PC.",
                     [("install", "Install Willow Woods"), ("pick", "Choose a game folder that is already built"),
                      ("close", "Close")])
        if wanted not in ("install", "pick"):
            return None
        folder = obtain(wanted, pick, installer)
        if folder:
            remember(folder)
    return folder


def another(current, ask=play.choose, pick=pick_folder, installer=install.window):
    """another game than the current one, to open and remember; None to stay. Nothing of any game is moved or deleted"""
    while True:
        wanted = ask("Choose another game or install", "The game open now is in:\n%s\n\nIt stays where it is, with its saves. "
                     "Opening another one doesn't move or delete anything." % current,
                     [("close", "Keep using this one"), ("pick", "Choose another game folder that is already built"),
                      ("install", "Install another copy")])
        if wanted not in ("install", "pick"):
            return None
        folder = obtain(wanted, pick, installer)
        if folder and os.path.realpath(folder) == os.path.realpath(current):
            return None
        if folder:
            remember(folder)
            return folder


def instead(current, ask, pick, installer):
    """another game than one whose update did not finish (just said), to open and remember; None to close. The current one
    stays remembered until another is chosen"""
    while True:
        wanted = ask("Choose another game or install", "The game in this folder can't be opened until its update is "
                     "finished:\n%s\n\nIt stays where it is, with its saves. Opening another one doesn't move or delete "
                     "anything." % current,
                     [("close", "Close"), ("pick", "Choose another game folder that is already built"),
                      ("install", "Install another copy")])
        if wanted not in ("install", "pick"):
            return None
        folder = obtain(wanted, pick, installer)
        if folder:
            remember(folder)
            return folder


def main(argv, which=shutil.which):
    shortcut.refresh()
    if argv and argv[0] == "--install":
        return install.terminal(argv[1:])
    if argv and argv[0] in ("--play", "--launch"):
        argv = argv[1:]
    if len(argv) > 1 or (argv and argv[0].startswith("-")):
        print(__doc__)
        return 2
    if not which("kdialog") and not which("zenity"):
        explain("Willow Woods needs kdialog or zenity to show its menu. Install one of them from your system's software app "
                "or packages, then open Willow Woods again.")
        return 1
    folder, code = argv[0] if argv else find(), 0
    while folder:
        if install.unfinished(folder):
            play.tell("The install in %s didn't finish, so it can't be played yet. Open Willow Woods by itself, choose "
                      "\"Install Willow Woods\" and that folder to continue it." % folder)
            return 1
        problem = play.cut_short(folder)
        if problem:
            play.tell(problem)
            folder, code = instead(folder, play.choose, pick_folder, install.window), 1
            continue
        following = []

        def others(current=folder, chosen_next=following):
            found = another(current)
            if found:
                chosen_next.append(found)
            return bool(found)
        code = play.main([folder], lambda game, others=others: menu.opened(game, others))
        folder = following[0] if following else None   # (this one's menu ended for it, and nothing of it was started)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
