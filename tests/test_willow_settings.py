"""The randomizer's settings on Linux (builder/linux/willow_layout.py, willow_menu.py): shown as the Windows launcher shows
them (launcher/Launcher.cs), and a save being played never gets a change that moves an item, whatever the window
answers. No window is opened: its answers are made here."""
import ast
import importlib
import json
import os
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
    sys.path.insert(0, str(ROOT / "builder" / "linux"))
    ids, layout, menu, play = (importlib.import_module(n) for n in ("willow_ids", "willow_layout", "willow_menu", "willow_play"))


def between(text, start, end):
    at = text.index(start) + len(start)
    return text[at:text.index(end, at)]


@unittest.skipIf(os.name == "nt", "Linux's menu")
class AsOnWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")

    def keys(self, start, end="};"):
        return re.findall(r'"(rando_\w+)"', between(self.source, start, end))

    def duos(self):
        found = {}
        block = between(self.source, "public static readonly RandoDuo[] Duos = {", "\n    };")
        for one in block.split("new RandoDuo {")[1:]:
            when = re.search(r"BWhen = new\[\] \{([^}]*)\}", one)
            a, b = re.findall(r'Key = "(rando_\w+)"', one)
            found["+" + re.search(r'Id = "(\w+)"', one).group(1)] = (
                a, b, tuple(int(n) for n in when.group(1).split(",")) if when else None)
        return found

    def test_the_sections_are_the_same_in_the_same_order(self):
        duos, want = self.duos(), []
        block = between(self.source, "public static readonly RandoSection[] Sections = {", "\n    };")
        for title, rows in re.findall(r'Title = "([^"]+)".*?Rows = new\[\] \{(.*?)\}', block, re.S):
            keys = []
            for entry in re.findall(r'"([^"]+)"', rows):   # (a "-Words" entry is a group's name on the Windows page: no setting)
                keys += duos[entry][:2] if entry.startswith("+") else [entry] if entry != "rando_on" and not entry.startswith("-") else []
            want.append((title.casefold(), tuple(keys)))
        self.assertEqual(want, [(title.casefold(), keys) for title, _, keys in layout.SECTIONS])

    def test_every_setting_is_shown_once_but_the_hidden(self):
        shown = [key for _, _, keys in layout.sections() for key in keys]
        self.assertEqual(sorted(shown), sorted(key for key, _, _ in ids.table() if key not in layout.HIDDEN))
        self.assertEqual(set(self.keys("RandoHidden = new HashSet<string> {")), set(layout.HIDDEN))
        self.assertTrue(all(ids.helps()[key] for key in shown))

    def test_what_a_setting_needs_is_the_pairs(self):
        counts = {key: len(c) for key, _, c in ids.table()}
        want = {b: (a, when) for a, b, when in self.duos().values() if when is None or set(when) != set(range(counts[a]))}
        self.assertEqual(want, layout.NEEDS)

    def test_the_choices_offered_and_how_far_each_is_tested(self):
        block = between(self.source, "RandoNotYet = new Dictionary<string, int> {", "};")
        self.assertEqual({k: int(n) for k, n in re.findall(r'"(rando_\w+)", (\d+)', block)}, layout.OFFERED)
        self.assertEqual(set(self.keys("ShouldWorkKeys = {")), set(layout.SHOULD_WORK))
        self.assertEqual(set(self.keys("NotYetKeys = {")), set(layout.EXPERIMENTAL))

    def test_the_presets(self):
        names = ast.literal_eval("[" + between(self.source, "PresetNames = {", "}") + "]")
        block = between(self.source, "Dictionary<string, int>[] Presets = {", "\n    };")
        want = [{k: int(v) for k, v in re.findall(r'\{ "(rando_\w+)", (\d+) \}', one)}
                for one in block.split("new Dictionary<string, int> {")[1:]]
        self.assertEqual(list(zip(names[1:], want)), list(layout.PRESETS))
        rows = {key: len(c) for key, _, c in ids.table()}
        for number, (_, named) in enumerate(layout.PRESETS):
            values = layout.preset(number)
            self.assertEqual(set(rows), set(values))
            for key, value in values.items():
                self.assertEqual(min(named.get(key, 0), layout.OFFERED.get(key, rows[key]) - 1), value)

    def test_the_starting_items_are_windows_and_the_seed_tools(self):
        block = between(self.source, "internal static readonly string[][] Items = {", "};")
        self.assertEqual(re.findall(r'new\[\] \{ "(\w\w)", "([^"]+)" \}', block), list(layout.START_ITEMS))
        tool = between((ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8"), "\nSTART_ITEMS = {", "\n}\n")
        self.assertEqual(set(re.findall(r'"([A-Z]{2})": \(', tool)), {code for code, _ in layout.START_ITEMS})


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Settings(unittest.TestCase):
    OPTIONS = "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\nrando_songs=3\nrando_frogs=1\nrando_hints=1\n" \
              "rando_hints=0\nrando_start_items=SL,KS\npad_a=1\n"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="willow-settings-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "game"
        self.game = str(self.dir)
        self.put("hookshot_options.ini", self.OPTIONS)
        self.put("user/save_slots/save_rando.txt", "Save 3\n3|Save 3\n4|Save 4\n")
        self.put("user/save_rando/acc/progress.sav", "three")
        self.put("mods/rando-seed/a.bin", "seed five")
        self.put("mods/rando-seed/rando_manifest.txt", "a.bin\n")
        self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed 5 chests 3\n")   # (what the seed tool writes last)
        play.seed_keep(self.game, "Save 3")
        self.told, self.state = [], None
        for patch in (mock.patch.object(play, "tell", self.told.append), mock.patch.object(menu, "notice", lambda text: None)):
            patch.start()
            self.addCleanup(patch.stop)

    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.dir / name).read_text(encoding="utf-8")

    def tree(self):
        return {str(p.relative_to(self.dir)): p.read_bytes() for p in self.dir.rglob("*") if p.is_file()}

    def run_menu(self, answer, *asked):
        """the menu's Settings with the window's answer (a function of what it was shown), then asked's answers"""
        left = ["settings", *asked]

        def window(state):
            self.state = json.loads(json.dumps(state))
            return answer(json.loads(json.dumps(state))) if answer else None

        def tool(*args):
            self.put("mods/rando-seed/a.bin", "a new seed")
            now = play.values(play.seed_lines(self.game))
            self.put("mods/rando-seed/rando_manifest.txt", "a.bin\n")
            self.put("mods/rando-seed/rando_stamp.txt", "placement 50 seed %s chests %s\n" % (now["rando_seed"], now["rando_chests"]))
        return menu.menu(self.game, lambda *a: left.pop(0), None, tool, window)

    @staticmethod
    def answer(action, start=None, **changes):
        def made(state):
            state["values"].update(changes)
            return {"action": action, "values": state["values"], "start": state["start"] if start is None else start}
        return made

    def test_the_window_is_shown_what_there_is(self):
        before = self.tree()
        self.assertFalse(self.run_menu(None, None))
        self.assertEqual(before, self.tree())
        self.assertEqual(("Save 3", "Save 4", ["KS", "SL"]), (self.state["save"], self.state["free"], self.state["start"]))
        self.assertEqual({key for key, _, _ in ids.table()}, set(self.state["values"]))
        self.assertEqual((3, 3, 0), tuple(self.state["values"][k] for k in ("rando_chests", "rando_songs", "rando_quests")))
        self.assertEqual(set(play.NO_ITEM_KEYS), set(self.state["fixed"]))

    def test_a_choice_no_longer_offered_is_kept_while_it_is_set(self):
        self.assertEqual(4, len(layout.choices("rando_songs", 3)))
        self.assertEqual(3, len(layout.choices("rando_songs", 2)))
        self.assertEqual(2, len(layout.choices("rando_dungeon_rewards", 0)))

    def test_a_setting_that_moves_no_item_is_saved_and_nothing_else_is_touched(self):
        before = self.tree()
        self.assertFalse(self.run_menu(self.answer("apply", rando_fast_crawl=1, rando_hints=1), None))
        after = self.tree()
        self.assertEqual("dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\nrando_songs=3\nrando_frogs=1\nrando_hints=1\n"
                         "rando_start_items=SL,KS\nrando_fast_crawl=1\npad_a=1\n", self.read("hookshot_options.ini"))
        before.pop("hookshot_options.ini"), after.pop("hookshot_options.ini")
        self.assertEqual(before, after)
        self.assertFalse(play.seed_differs(self.game, "Save 3"), "Play does not ask about another seed")
        self.assertEqual([], self.told)

    def test_no_setting_that_moves_an_item_is_ever_saved_for_the_save_played(self):
        before = self.tree()
        for key, _, choices in ids.table():
            if key not in play.NO_ITEM_KEYS:
                with self.subTest(key=key):
                    self.told.clear()
                    self.assertFalse(self.run_menu(
                        lambda s, k=key, n=len(choices): self.answer("apply", rando_fast_crawl=1, **{k: (s["values"][k] + 1) % n})(s),
                        None))
                    self.assertEqual(before, self.tree())
                    self.assertIn("need a new seed", self.told[0])
        self.told.clear()
        self.assertFalse(self.run_menu(self.answer("apply", start=["KS"]), None))
        self.assertEqual(before, self.tree())
        self.assertIn("need a new seed", self.told[0])

    def test_what_shuffled_doors_and_bosses_read_moves_items(self):
        for door in play.DOOR_KEYS:
            for key in ("rando_ageless_items", "rando_ageless_tunics"):
                with self.subTest(door=door, key=key):
                    self.put("hookshot_options.ini", self.OPTIONS + door + "=1\n")
                    play.seed_keep(self.game, "Save 3")
                    self.told.clear()
                    before = self.tree()
                    self.assertFalse(self.run_menu(self.answer("apply", **{key: 1}), None))
                    self.assertEqual(before, self.tree())
                    self.assertIn("need a new seed", self.told[0])
                    self.assertIn(key, self.state["locked"])
                    self.assertNotIn(key, self.state["fixed"])
                    # (changed any other way: Play asks before it makes the seed again)
                    self.put("hookshot_options.ini", self.OPTIONS + door + "=1\n" + key + "=1\n")
                    self.assertEqual([(key, "0", "1")], play.seed_changes(self.game, "Save 3"))
        # (the settings there are now have no doors shuffled, but the save's own seed has)
        self.put("hookshot_options.ini", self.OPTIONS)
        self.told.clear()
        self.assertFalse(self.run_menu(self.answer("apply", rando_ageless_items=1), None))
        self.assertIn("need a new seed", self.told[0])

    def test_either_ages_swords_move_none_but_the_old_2_that_was_the_items_too(self):
        doors = {"rando_boss_shuffle": "1"}
        self.assertIn("rando_ageless", play.no_item_keys(doors, {"rando_ageless": "1"}))
        self.assertNotIn("rando_ageless", play.no_item_keys(doors, {"rando_ageless": "2"}))
        self.assertEqual(play.NO_ITEM_KEYS, play.no_item_keys({"rando_ageless": "2"}, {}))

    def test_without_them_they_move_none(self):
        self.assertFalse(self.run_menu(self.answer("apply", rando_ageless_items=1), None))
        self.assertIn("rando_ageless_items=1\n", self.read("hookshot_options.ini"))
        self.assertEqual([], self.state["locked"])
        self.assertFalse(play.seed_differs(self.game, "Save 3"))

    def test_an_answer_that_is_not_one_changes_nothing(self):
        before = self.tree()

        def without(state):
            made = self.answer("new")(state)
            del made["values"]["rando_chests"]
            return made
        for answer in (lambda s: [], lambda s: {"action": "new"}, self.answer("delete"), without,
                       self.answer("new", rando_chests=4), self.answer("new", rando_chests=-1),
                       self.answer("new", rando_chests="3"), self.answer("new", rando_chests=True),
                       self.answer("new", rando_seed=1), self.answer("new", start=["XX"]),
                       self.answer("new", start=["SL", "KS"]), self.answer("new", start=["KS", "KS"]),
                       self.answer("new", start="KS"), self.answer("new", start=["KS\nrando_on=0"])):
            self.told.clear()
            self.assertFalse(self.run_menu(answer, None))
            self.assertEqual(1, len(self.told))
            self.assertEqual(before, self.tree())

    def test_a_new_seed_has_the_windows_settings_in_an_empty_save(self):
        kept = self.read("user/save_slots/seeds/Save 3.txt")
        self.assertTrue(self.run_menu(self.answer("new", start=["BW", "ZL"], rando_chests=1, rando_no_logic=1), "yes"))
        self.assertEqual("Save 4", menu.saves(self.game)[0])
        values, start = menu.settings_now(self.game)
        self.assertEqual((1, 1, 1, ["BW", "ZL"]),
                         (values["rando_chests"], values["rando_no_logic"], values["rando_frogs"], start))
        self.assertEqual(1, self.read("hookshot_options.ini").count("rando_start_items="))
        self.assertEqual(kept, self.read("user/save_slots/seeds/Save 3.txt"))
        self.assertEqual("three", self.read("user/save_slots/save_rando/Save 3/acc/progress.sav"))
        self.assertEqual("seed five", self.read("user/save_slots/seeds/Save 3/a.bin"))

    def test_no_starting_items_leaves_no_line(self):
        self.assertTrue(self.run_menu(self.answer("new", start=[]), "yes"))
        self.assertNotIn("rando_start_items", self.read("hookshot_options.ini"))

    def test_a_new_seed_not_confirmed_changes_nothing(self):
        before = self.tree()
        for answer in ("no", None):
            self.assertFalse(self.run_menu(self.answer("new", rando_chests=1), answer, None))
            self.assertEqual(before, self.tree())

    def test_a_window_that_stops_or_cannot_open_is_told_about(self):
        def ran(code, out, err=""):
            return lambda *a, **k: SimpleNamespace(returncode=code, stdout=out, stderr=err)

        def missing(*a, **k):
            raise FileNotFoundError("no python")
        up = '{"shown": true}\n'
        self.assertIsNone(menu.settings_window({}, ran(0, up)), "cancelled")
        self.assertEqual({"a": 1}, menu.settings_window({}, ran(0, "a word of GTK's\n" + up + '{"a": 1}\n')))
        # (GTK prints an error in a window's start and ends as if all were well: never taken for Cancel)
        for out in ("", "a word of GTK's\n", '{"a": 1}\n'):
            with self.assertRaises(menu.SaveError) as failed:
                menu.settings_window({}, ran(0, out, "AttributeError: ToolbarView"))
            self.assertIn("libadwaita 1.5 or newer", str(failed.exception))
            self.assertIn("ToolbarView", str(failed.exception))
        for run in (ran(1, "", "no gi"), ran(-11, up + '{"a": 1}\n'), ran(1, up), missing):
            with mock.patch("sys.stderr"), self.assertRaises(menu.SaveError):
                menu.settings_window({}, run)
        with self.assertRaises(ValueError):
            menu.settings_window({}, ran(0, up + "not JSON"))

    def test_the_window_writes_no_file(self):
        source = (ROOT / "builder" / "linux" / "willow_settings.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.assertFalse(names & {"open", "subprocess", "shutil", "willow_menu", "willow_play"})



@unittest.skipIf(os.name == "nt", "Linux's windows")
class TheirStart(unittest.TestCase):
    """each window's program, with stand-ins for GTK: no window can open"""

    def start(self, script, version, fails=False):
        """(what it exits with, what it prints) of its main(), its window a stand-in that can fail as it is made"""
        import contextlib
        import io
        import runpy
        import types
        from unittest import mock
        said = []

        class App:
            def __init__(self, **how):
                self.start = None

            def connect(self, _signal, start):
                self.start = start

            def get_active_window(self):
                return None

            def run(self, _args):   # (as PyGObject does: the error is printed, and the program ends with 0)
                try:
                    self.start(self)
                except AttributeError as e:
                    said.append(str(e))
                return 0

        adw, gtk = mock.MagicMock(), mock.MagicMock()
        adw.get_major_version.return_value, adw.get_minor_version.return_value = version
        adw.Application, adw.ApplicationWindow = App, object
        gi = types.ModuleType("gi")
        gi.require_version = lambda *a: None
        gi.repository = types.ModuleType("gi.repository")
        for name, value in (("Adw", adw), ("Gtk", gtk), ("Gdk", mock.MagicMock()), ("Gio", mock.MagicMock()), ("GLib", mock.MagicMock())):
            setattr(gi.repository, name, value)
        out, code = io.StringIO(), None
        with mock.patch.dict(sys.modules, {"gi": gi, "gi.repository": gi.repository}), contextlib.redirect_stdout(out), \
                mock.patch.object(sys, "stdin", io.StringIO("{}\n")), \
                mock.patch.object(os, "_exit", sys.exit):   # (the install window's end: not this check's)
            try:
                module = runpy.run_path(str(ROOT / "builder" / "linux" / script), run_name="window")

                class Window:
                    def __init__(self, *a):
                        if fails:
                            raise AttributeError("ToolbarView")

                    def present(self):
                        said.append("presented")
                module["main"].__globals__["Window"] = Window
                code = module["main"]()
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), said

    def test_an_older_libadwaita_is_said_before_there_is_a_window(self):
        for script in ("willow_settings.py", "willow_cosmetics.py", "willow_setup.py"):
            for version in ((1, 1), (1, 4)):
                with self.subTest(script=script, version=version):
                    code, out, said = self.start(script, version)
                    self.assertIn("1.5 or newer", str(code))
                    self.assertIn("%d.%d" % version, str(code))
                    self.assertEqual(("", []), (out, said))

    def test_shown_is_said_only_once_it_is(self):
        for script in ("willow_settings.py", "willow_cosmetics.py"):
            for version in ((1, 5), (1, 10), (2, 0)):
                with self.subTest(script=script, version=version):
                    self.assertEqual((0, '{"shown": true}\n', ["presented"]), self.start(script, version))
            self.assertEqual((0, "", ["ToolbarView"]), self.start(script, (1, 5), fails=True))


if __name__ == "__main__":
    unittest.main()
