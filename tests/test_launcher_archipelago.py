"""The launcher knows a game folder's Archipelago game (launcher/Launcher.cs), as the seed tool does (rando_seed.py).

Read from the source, no game: the launcher's file and format are the seed tool's (AP_GAME_FILE, AP_FORMAT); its Leave sets the
file aside as --ap-leave does (.left); Play's message for settings changed since the list is found by words the seed tool's
message ends with (RunAtPlay keeps its last 900 letters), and the game is then not started; the Randomizer page has the bar
and its two buttons, the list's view ending over it; and an Archipelago game chosen counts as a change for the next start.

    python -I -B tests/test_launcher_archipelago.py
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    cs = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8")
    tool = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    check('ApFileName = "%s", ApFormat = "%s"' % (seed.AP_GAME_FILE, seed.AP_FORMAT) in cs,
          "the launcher's Archipelago file or format is not the seed tool's (AP_GAME_FILE, AP_FORMAT)")
    check('File.Move(ApFile, ApFile + ".left")' in cs and 'os.replace(there, there + ".left")' in tool, "Leave and --ap-leave do not set the file aside alike")
    marker = "or leave Archipelago (rando_seed.py --ap-leave"
    check(marker in tool and 'words.Contains("%s")' % marker in cs, "Play's Archipelago message is not found by the end of the seed tool's")
    tail = tool[tool.index(marker):tool.index("Nothing written.", tool.index(marker))]
    check(len(tail) < 300, "the words Play looks for are too far from the message's end: RunAtPlay keeps its last 900 letters")
    body = cs[cs.index('words.Contains("%s")' % marker):]
    body = body[:body.index("\n        }\n")]
    check('return "";' in body and "The game was not started." in body, "with the settings changed the game is started anyway")
    check("new ApBar {" in cs and 'Text = "Choose game file..."' in cs and 'new Btn { Text = "Leave"' in cs and "Click = OnApChoose" in cs and "Click = OnApLeave" in cs,
          "the Randomizer page has no Archipelago bar with its two buttons")
    check("ApBarTop - 4 - RandoTop" in cs, "the settings' list goes on under the Archipelago bar")
    check('sb.Append("|ap=")' in cs, "an Archipelago game chosen does not count as a change for the next start")
    print("ok: the launcher knows a game folder's Archipelago game")


if __name__ == "__main__":
    main()
