"""builder/linux/willow_ap.py, the Archipelago game a game folder plays, for Linux's menu (the owner, 2026-12-04): the same
file and format as the seed tool's (tools/rando/rando_seed.py AP_GAME_FILE, AP_FORMAT) and the Windows launcher's bar; a
chosen file put in place whole and put back as it was; leaving sets it aside as Windows does; the seed tool's words for
changed settings are known. It has no fcntl, so this runs on Windows too; the menu's own part is in test_willow_menu.py
(Linux only). No game, no dialog: a folder made here.

    python -I -B tests/test_willow_ap.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "builder" / "linux"))
sys.path.insert(0, str(ROOT / "tools" / "rando"))
import willow_ap as ap  # noqa: E402


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    seed_src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    launcher = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8")
    check('AP_GAME_FILE = "%s"' % os.path.basename(ap.FILE) in seed_src and 'AP_FORMAT = "%s"' % ap.FORMAT in seed_src and
          ap.FILE.replace(os.sep, "/") == "rando/archipelago.apww.json", "another file or format than the seed tool's")
    check(ap.SETTINGS_CHANGED in seed_src and ap.SETTINGS_CHANGED in launcher, "the seed tool's words for changed settings are not the ones looked for")
    with tempfile.TemporaryDirectory() as tmp:
        game, away = os.path.join(tmp, "game"), os.path.join(tmp, "away")
        os.makedirs(os.path.join(game, "rando")), os.makedirs(away)

        def put(where, text):
            with open(where, "w", encoding="utf-8") as f:
                f.write(text)
            return where
        first = put(os.path.join(away, "a.apww.json"), '{"format": "%s", "slot": "Owner", "seed": "69499879281100369370"}' % ap.FORMAT)
        second = put(os.path.join(away, "b.apww.json"), '{"format": "%s", "slot": "", "seed": "12"}' % ap.FORMAT)
        check(ap.status(game) is None, "a folder without the file plays an Archipelago game")
        for bad in ('{"format": "other"}', "not json", "[1, 2]"):
            try:
                ap.use(game, put(os.path.join(away, "bad.apww.json"), bad))
                check(False, "a file that is not Archipelago's is taken: %r" % bad)
            except ValueError as e:
                check("not a Willow Woods file" in str(e), "the refusal's words: %s" % e)
        check(not os.path.exists(ap.path(game)), "a refused file left something")
        check(ap.use(game, first) is None and ap.status(game) == "Playing Owner's Archipelago game, seed 694998...",
              "the first file is not played: %r" % ap.status(game))
        before = ap.use(game, second)
        check(before and open(before, encoding="utf-8").read() == open(first, encoding="utf-8").read() and
              ap.status(game) == "Playing an Archipelago game, seed 12", "the second file, or the first kept: %r" % ap.status(game))
        ap.restore(game, before)
        check(ap.status(game).startswith("Playing Owner's") and not os.path.exists(before), "the first file is not back as it was")
        os.remove(ap.path(game))
        ap.restore(game, ap.use(game, first))
        check(not os.path.exists(ap.path(game)) and os.path.exists(first), "putting back none removed the chosen file, or kept the copy")
        ap.use(game, first)
        ap.leave(game)
        check(ap.status(game) is None and os.path.exists(ap.path(game) + ap.LEFT), "leaving does not set the file aside")
        put(ap.path(game), "{")
        check(ap.status(game) == "Playing an Archipelago game (its file can't be read now)", "a broken file is not said")
    check(ap.settings_changed("... or leave Archipelago (rando_seed.py --ap-leave: the game folder's file") and not ap.settings_changed("no zstandard")
          and not ap.settings_changed(None), "the settings' failure is not told from another")
    menu = (ROOT / "builder" / "linux" / "willow_menu.py").read_text(encoding="utf-8")
    play = (ROOT / "builder" / "linux" / "willow_play.py").read_text(encoding="utf-8")
    check('("archipelago", "Archipelago: " + playing if playing else "Archipelago…")' in menu and "if archipelago(game, ask, tool, text=text):" in menu,
          "the menu has no Archipelago entry")
    check("problem = new_save(game, name, new_lines(game, some_seed()), tool)" in menu and "ap.restore(game, before)" in menu,
          "an Archipelago game is not made in a new save, or not put back when it fails")
    check("elif willow_ap.settings_changed(problem):" in play and "tell(willow_ap.SETTINGS_WORDS)" in play, "Play does not say an Archipelago game's settings changed")
    # (Make my files: rando_seed.py --ap-setup into <game>/archipelago, the name as typed; the lock passed on as at Play)
    with tempfile.TemporaryDirectory() as tmp:
        game = os.path.join(tmp, "game")
        check(ap.setup(game, "Link") == "This game folder has no randomizer to make Archipelago files with.", "a folder without the tool is not said")
        os.makedirs(os.path.join(game, "rando")), os.makedirs(os.path.join(game, "romfs"))
        open(os.path.join(game, "rando", "rando_seed.py"), "w").close()
        ran = []

        class Done:
            def __init__(self, code, out):
                self.returncode, self.stdout = code, out

        def run(command, **kw):
            ran.append((command, kw))
            return Done(0, "made")
        check(ap.setup(game, "Link 2", run, (7,)) is None, "a tool that ended well is said to have failed")
        command, kw = ran[-1]
        check(command[1:3] == ["-I", os.path.join(game, "rando", "rando_seed.py")] and command[-4:] == ["--ap-setup", os.path.join(game, "archipelago"), "--ap-name", "Link 2"]
              and command[command.index("--game") + 1] == game and kw.get("pass_fds") == (7,) and kw.get("cwd") == game, "the tool is run as %r %r" % (command, kw))
        check(ap.setup(game, "Link", lambda c, **k: Done(1, "x" * 1000 + "the end")).endswith("the end"), "a failure's words are not kept")
    check(all(ap.NAME_OK.match(n) for n in ("Link", "a b-c_1")) and not any(ap.NAME_OK.match(n) for n in ("", "x" * 17, "a:b")), "the names allowed")
    seed_tool_setup = (ROOT / "tools" / "rando" / "ap_setup.py").read_text(encoding="utf-8")
    check(ap.NAME_OK.pattern in seed_tool_setup and "ApNameOk" in launcher, "the menu's names are not the seed tool's and the launcher's")
    check('("setup", "Make my files for Archipelago…")' in menu and "ap_setup(game, text or ask_text)" in menu, "the menu cannot make the player's files")
    print("ok: Linux's menu: the Archipelago game a folder plays, and the player's files")


if __name__ == "__main__":
    main()
