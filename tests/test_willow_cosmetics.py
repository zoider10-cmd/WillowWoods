"""The Cosmetics page on Linux (builder/linux/willow_looks.py, willow_menu.py): its choices are the Windows launcher's
(launcher/Launcher.cs) and the cosmetics tool's (tools/rando/rando_cosmetics.py), and saving changes the lines chosen in
hookshot_cosmetics.ini and nothing else. No window is opened: its answers are made here."""
import ast
import importlib
import json
import os
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl, /proc)"}
if os.name != "nt":
    sys.path[:0] = [str(ROOT / "builder" / "linux"), str(ROOT / "tools" / "rando")]
    looks, menu, play, tool = (importlib.import_module(n) for n in ("willow_looks", "willow_menu", "willow_play", "rando_cosmetics"))


@unittest.skipIf(os.name == "nt", "Linux's menu")
class AsOnWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig").replace("\r\n", "\n")

    def array(self, name):
        return re.findall(r'"([^"]*)"', re.search(r"string\[\] %s = \{(.*?)\};" % name, self.source, re.S).group(1))

    def words(self, name):
        text = re.search(r'const string %s = (.*?);\n' % name, self.source, re.S).group(1)
        return "".join(ast.literal_eval(part) for part in re.findall(r'"(?:[^"\\]|\\.)*"', text))

    def rows(self, name):
        """[(key, label, [(number, name)], help)] of a table of the launcher's"""
        block = self.source[self.source.index("object[][] %s = {" % name):]
        block = block[:block.index("\n    };")]
        names = {n: self.array(n) for n in ("TunicColours", "ShieldLooks", "AnyLook")}
        helps = {n: self.words(n) for n in ("ShieldHelp", "LookHelp")}
        found = []
        for one in block.split("new object[] { ")[1:]:
            m = re.match(r'"(\w+)", "([^"]*)",\s*(new\[\] \{.*?\}|\w+),\s*(new\[\] \{.*?\}|\w+),\s*(.*?) \},?\s*$', one, re.S)
            key, label, choices, numbers, about = m.groups()
            choices = names.get(choices) or re.findall(r'"([^"]*)"', choices)
            numbers = [int(n) for n in re.findall(r"\d+", numbers)] if numbers.startswith("new") else list(range(len(choices)))
            self.assertEqual(len(choices), len(numbers), key)
            about = "".join(helps[part] if part in helps else ast.literal_eval(part)
                            for part in re.findall(r'"(?:[^"\\]|\\.)*"|ShieldHelp|LookHelp', about))
            found.append((key, label, tuple(zip(numbers, choices)), about))
        return found

    def test_every_row_is_the_windows_launchers(self):
        for name, rows in (("CosmeticRows", looks.COLOUR_ROWS), ("ShieldRows", looks.SHIELD_ROWS),
                           ("CharacterRows", looks.CHARACTER_ROWS)):
            self.assertEqual(self.rows(name), list(rows))
        self.assertEqual((11, 3, 9), (len(looks.COLOUR_ROWS), len(looks.SHIELD_ROWS), len(looks.CHARACTER_ROWS)))

    def test_the_samples_are_the_windows_launchers(self):
        block = re.search(r"TunicSwatches = \{(.*?)\};", self.source, re.S).group(1)
        want = [None] + ["#%02x%02x%02x" % tuple(int(n) for n in rgb)
                         for rgb in re.findall(r"FromArgb\((\d+), (\d+), (\d+)\)", block)]
        self.assertEqual(want, list(looks.SWATCHES))
        self.assertEqual(len(looks.COLOURS), len(looks.SWATCHES))


@unittest.skipIf(os.name == "nt", "Linux's menu")
class AsTheTool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.OWN = {row[1]: {i for i, look in enumerate(tool.LOOKS) if look[1] in [m[1] for m in row[4]]}
                   for row in tool.CHARACTERS}

    def used(self, game):
        """what the tool uses of a folder's file, by its lines' keys. Link's own look by its number, which the page leaves
        out, is the game's own to the tool too (main(): "its own model, chosen by name")"""
        keys = {row[0]: row[1] for table in (tool.COSMETICS, tool.SHIELDS, tool.CHARACTERS) for row in table}
        return {keys[name]: 0 if n not in looks.ALLOWED[keys[name]] and n in self.OWN.get(keys[name], ()) else n
                for name, n in tool.settings(game).items()}

    def test_the_numbers_mean_what_the_tool_takes_them_for(self):
        self.assertEqual([c[0] for c in tool.COLOURS], list(looks.COLOURS))
        self.assertEqual([m[0] for m in tool.SHIELD_MODELS], list(looks.SHIELD_LOOKS))
        self.assertEqual([k[0] for k in tool.LOOKS], list(looks.LOOKS))
        self.assertEqual([(c[1], c[2]) for c in tool.COSMETICS], [(r[0], r[1]) for r in looks.COLOUR_ROWS])
        self.assertEqual([s[1] for s in tool.SHIELDS], [r[0] for r in looks.SHIELD_ROWS])
        self.assertEqual([(c[1], tuple(n for n in tool.looks_for(c[3]) if not (c[3] and n in self.OWN[c[1]])))
                          for c in tool.CHARACTERS], [(r[0], looks.ALLOWED[r[0]]) for r in looks.CHARACTER_ROWS])
        self.assertEqual(({1}, {2}), (self.OWN[looks.MODEL + "young_link"], self.OWN[looks.MODEL + "adult_link"]))
        self.assertIn("if LOOKS[chosen[name]][1] in [m[1] for m in models]:",
                      (ROOT / "tools/rando/rando_cosmetics.py").read_text(encoding="utf-8"))
        for key, _, choices, _ in looks.CHARACTER_ROWS:
            self.assertEqual([looks.LOOKS[n] for n, _ in choices], [name for _, name in choices], key)

    def test_the_file_is_read_as_the_tool_reads_it(self):
        rng = random.Random(20261128)
        with tempfile.TemporaryDirectory(prefix="willow-cosmetics-") as tmp:
            path = Path(tmp) / "hookshot_cosmetics.ini"
            self.assertEqual(looks.read(play.read_lines(str(path))), self.used(tmp))
            for _ in range(300):
                keys = rng.choices(list(looks.ALLOWED) + ["other_line"], k=rng.randrange(30))
                text = rng.choice(("\n", "\r\n")).join(
                    rng.choice(("%s=%s", " %s = %s ", "%s=%s", "# %s=%s")) %
                    (key, rng.choice(("0", "1", "3", "4", "6", "9", "10", "11", "-1", "x", "", " 2", "1=2"))) for key in keys)
                path.write_bytes(text.encode())
                got = looks.read(play.read_lines(str(path)))
                self.assertEqual(got, self.used(tmp), text)
                # (and what is saved is what the tool then reads, whatever was there)
                values = {key: rng.choice(numbers) for key, numbers in looks.ALLOWED.items()}
                play.write_lines(str(path), looks.changed_lines(play.read_lines(str(path)), values))
                self.assertEqual(values, self.used(tmp), text)


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Cosmetics(unittest.TestCase):
    FILE = "# mine\ncosmetic_hearts=9\ncosmetic_new_one=5\ncosmetic_model_young_link=4\ncosmetic_magic = 2\ncosmetic_magic=8\n"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-cosmetics-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "game"
        for name, text in (("hookshot_cosmetics.ini", self.FILE), ("hookshot_options.ini", "rando_on=1\nrando_seed=5\n"),
                           ("user/save_rando/a/progress.sav", "run"), ("mods/rando-seed/a.bin", "seed"),
                           ("mods/cosmetics/cosmetics_stamp.txt", "made")):
            path = self.dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.told, self.state = [], None
        told = mock.patch.object(play, "tell", self.told.append)
        told.start()
        self.addCleanup(told.stop)

    def tree(self):
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*") if p.is_file()}

    def run_menu(self, answer):
        left = ["cosmetics", None]

        def window(state):
            self.state = json.loads(json.dumps(state))
            return answer(json.loads(json.dumps(state)))
        never = mock.Mock(side_effect=AssertionError("no seed and no game is made from here"))
        self.assertFalse(menu.menu(str(self.dir), lambda *a: left.pop(0), never, never, never, window))

    @staticmethod
    def changed(**changes):
        def made(state):
            state["values"].update(changes)
            return state
        return made

    def test_the_window_is_shown_what_the_tool_would_take(self):
        before = self.tree()
        self.run_menu(lambda state: None)
        self.assertEqual(before, self.tree())
        v = self.state["values"]
        self.assertEqual(set(looks.ALLOWED), set(v))
        self.assertEqual((9, 8, 0, 0), tuple(v["cosmetic_" + k] for k in ("hearts", "magic", "model_young_link", "tunic_goron")))

    def test_only_what_changed_is_written(self):
        before = self.tree()
        self.run_menu(self.changed(cosmetic_magic=1, cosmetic_tunic_goron=3, cosmetic_model_adult_link=7))
        after = self.tree()
        self.assertEqual("# mine\ncosmetic_hearts=9\ncosmetic_new_one=5\ncosmetic_model_young_link=4\ncosmetic_magic=1\n"
                         "cosmetic_magic=1\ncosmetic_tunic_goron=3\ncosmetic_model_adult_link=7\n",
                         after.pop("hookshot_cosmetics.ini").decode())
        before.pop("hookshot_cosmetics.ini")
        self.assertEqual(before, after, "no seed, save, setting or mod")
        self.assertEqual([], self.told)

    def test_saved_with_nothing_changed_writes_nothing(self):
        (self.dir / "hookshot_cosmetics.ini").write_bytes(self.FILE.replace("\n", "\r\n").encode())
        before = self.tree()
        self.run_menu(self.changed())
        self.assertEqual(before, self.tree())

    def test_no_file_yet(self):
        (self.dir / "hookshot_cosmetics.ini").unlink()
        self.run_menu(self.changed(cosmetic_hearts=3))
        self.assertEqual("cosmetic_hearts=3\n", (self.dir / "hookshot_cosmetics.ini").read_text())

    def test_everything_back_to_the_games_own(self):
        self.run_menu(lambda state: {"values": {key: 0 for key in state["values"]}})
        self.assertFalse(play.cosmetics_on(str(self.dir)) and
                         any(looks.read(play.read_lines(str(self.dir / "hookshot_cosmetics.ini"))).values()))

    def test_an_answer_that_is_not_one_changes_nothing(self):
        before = self.tree()

        def without(state):
            del state["values"]["cosmetic_hearts"]
            return state
        for answer in (lambda s: [], lambda s: {}, lambda s: {"values": []}, without, lambda s: dict(s, more=1),
                       self.changed(cosmetic_hearts=11), self.changed(cosmetic_hearts=-1), self.changed(cosmetic_hearts="3"),
                       self.changed(cosmetic_hearts=True), self.changed(cosmetic_hearts=1.0), self.changed(rando_seed=1),
                       self.changed(cosmetic_model_young_link=1), self.changed(cosmetic_model_adult_link=3),
                       self.changed(cosmetic_shield_deku=5)):
            self.told.clear()
            self.run_menu(answer)
            self.assertEqual(1, len(self.told))
            self.assertEqual(before, self.tree())

    def test_a_write_that_fails_leaves_the_file(self):
        before = self.tree()
        with mock.patch.object(os, "replace", side_effect=OSError("No space left on device")):
            self.run_menu(self.changed(cosmetic_hearts=3))
        after = self.tree()
        after.pop("hookshot_cosmetics.ini.part", None)
        self.assertEqual(before, after)
        self.assertIn("No space left", self.told[0])

    def test_randomize_all_leaves_the_characters_and_never_the_games_own(self):
        values = dict({key: 0 for key in looks.ALLOWED}, cosmetic_model_talon=5)
        seen = {key: set() for key in values}
        for _ in range(400):
            made = looks.randomized(values, random.choice)
            self.assertEqual(made, looks.checked({"values": made}))
            for key, value in made.items():
                seen[key].add(value)
        for key, numbers in looks.ALLOWED.items():
            self.assertEqual({values[key]} if key.startswith(looks.MODEL) else set(numbers[1:]), seen[key], key)

    def test_the_window_that_stops_is_told_about_and_writes_no_file(self):
        with mock.patch("sys.stderr"), self.assertRaisesRegex(menu.SaveError, "cosmetics window could not be shown, or stopped"):
            menu.cosmetics_window({}, lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="no gi"))
        names = {n.id for n in ast.walk(ast.parse((ROOT / "builder/linux/willow_cosmetics.py").read_text(encoding="utf-8")))
                 if isinstance(n, ast.Name)}
        self.assertFalse(names & {"open", "subprocess", "shutil", "menu", "play"})


if __name__ == "__main__":
    unittest.main()
