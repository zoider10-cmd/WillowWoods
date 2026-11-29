"""Willow Woods in the applications menu, for the AppImage (willow_install.py's last page, willow_app.py).

The entry doesn't start the AppImage itself, which can be moved or renamed: it starts start.sh in
$XDG_DATA_HOME/willow-woods, which starts the one app.txt names, or says that it was moved and what to do. Opening the
AppImage from its new place writes that place there (refresh). An entry that isn't ours is never replaced."""
import os
import shutil

OURS = "X-WillowWoods-Starter=true"
STARTER = r"""#!/bin/sh
# Starts Willow Woods: the AppImage app.txt names (builder/linux/willow_shortcut.py)
here=$(dirname "$(readlink -f "$0")")
app=$(cat "$here/app.txt" 2>/dev/null)
if [ -f "$app" ] && [ -x "$app" ]; then
    exec "$app" "$@"
fi
text="The Willow Woods app isn't where it was:

$app

It may have been moved, renamed or deleted, or its drive may not be connected. Open the app once from where it is now, and this shortcut will work again. Your game and saves are not affected."
echo "$text" >&2
if command -v kdialog >/dev/null 2>&1; then kdialog --title "Willow Woods" --error "$text"
elif command -v zenity >/dev/null 2>&1; then zenity --error --title="Willow Woods" --no-markup --text="$text"
elif command -v notify-send >/dev/null 2>&1; then notify-send "Willow Woods" "$text"
elif command -v xmessage >/dev/null 2>&1; then xmessage "$text"
fi
exit 1
"""


class ShortcutError(Exception):
    pass


def data(environ=os.environ):
    base = environ.get("XDG_DATA_HOME") or ""
    return base if os.path.isabs(base) else os.path.expanduser("~/.local/share")


def appimage(environ=os.environ):
    """the AppImage this was opened from, None when it wasn't one"""
    path = environ.get("APPIMAGE") or ""
    return path if os.path.isabs(path) and os.path.isfile(path) and "\n" not in path else None


def write(path, text, mode=0o644):
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path + ".part", mode)
    os.replace(path + ".part", path)


def exec_argument(path):
    """One argument of a desktop entry's Exec: quoted, then escaped once more as every string of the file is"""
    for char in ("\\", '"', "`", "$"):
        path = path.replace(char, "\\" + char)
    return '"%s"' % path.replace("\\", "\\\\").replace("%", "%%")


def add(icon, environ=os.environ):
    """the entry's path; ShortcutError says why there is none"""
    app = appimage(environ)
    if not app:
        raise ShortcutError("A shortcut can only be made when Willow Woods is opened from its AppImage.")
    folder, menu = os.path.join(data(environ), "willow-woods"), os.path.join(data(environ), "applications")
    entry = os.path.join(menu, "willow-woods.desktop")
    if any(c in folder for c in "\n\r"):
        raise ShortcutError("This folder's name can't be used in a shortcut: %r" % folder)
    try:
        if os.path.lexists(entry):
            with open(entry, encoding="utf-8", errors="replace") as f:
                if OURS not in f.read(1 << 16).splitlines():
                    raise ShortcutError("There is already another shortcut at %s, so it was left as it is." % entry)
        os.makedirs(folder, exist_ok=True)
        os.makedirs(menu, exist_ok=True)
        starter, picture = os.path.join(folder, "start.sh"), os.path.join(folder, "willow-woods.png")
        write(os.path.join(folder, "app.txt"), app + "\n")
        write(starter, STARTER, 0o755)
        shutil.copyfile(icon, picture)
        write(entry, "[Desktop Entry]\nType=Application\nName=Willow Woods\n"
                     "Comment=Play Willow Woods, choose a save, and make seeds\nExec=%s\nIcon=%s\nCategories=Game;\n"
                     "Terminal=false\n%s\n" % (exec_argument(starter), picture.replace("\\", "\\\\"), OURS))
    except (OSError, UnicodeError) as e:
        raise ShortcutError("The shortcut could not be made: %s" % e) from e
    return entry


def refresh(environ=os.environ):
    """where the AppImage is now, for the shortcut there is"""
    app, folder = appimage(environ), os.path.join(data(environ), "willow-woods")
    path = os.path.join(folder, "app.txt")
    if not app or not os.path.isfile(os.path.join(folder, "start.sh")):
        return
    try:
        try:
            with open(path, encoding="utf-8") as f:
                if f.read() == app + "\n":
                    return
        except (OSError, UnicodeError):
            pass
        write(path, app + "\n")
    except (OSError, UnicodeError):
        pass   # (the starter says where it looked)
