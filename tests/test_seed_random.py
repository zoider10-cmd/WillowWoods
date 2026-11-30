"""Random orders of what a player does with saves and seeds on Linux's menu, with damage, errors, stops and a game opened part way: after
each one, what a player must be able to count on. Not by the code's own checks: this keeps its own account. Each order is
made from a number: a failure says it and its actions. No game, no dialog, no seed tool.

python -I -B tests/test_seed_random.py                    the orders below
python -I -B tests/test_seed_random.py FIRST COUNT STEPS   more of them (COUNT orders from number FIRST, of STEPS actions)"""
import hashlib
import os
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
RUN_ALL_SKIP = {"windows": "Linux's menu (fcntl)"}
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "builder" / "linux")]
if os.name != "nt":
    import willow_backup as backup  # noqa: E402
    import willow_menu as menu  # noqa: E402
    import willow_plan as plan  # noqa: E402
    import willow_play as play  # noqa: E402

ORDERS, STEPS = list(range(1, 13)), 80   # (and what more of them found is in seed_cases.py and test_seed_safety.py)
NAMES = ["Save 1", "Save 2", "Save 3"]
# (a question's answers that let items move, or replace the save's seed)
CONSENT = {("This save was played on another seed", "new"), ("This save's seed isn't finished", "yes"),
           ("Your items have moved", "yes"), ("The randomizer seed could not be made", "yes"), ("This save's seed will change", "yes")}


class Wrong(Exception):
    pass


class World:
    def __init__(self, folder, number):
        self.dir, self.random, self.log = Path(folder), random.Random(number), []
        self.game, self.tokens, self.number = str(self.dir), 0, number
        self.progress, self.record = {}, {}   # (each save's last, as the game wrote them)
        self.unused = set()                   # (seeds the tool made that were never used)
        self.played = {}                      # (the seed each save was last played on; no entry: none, or its player agreed to another)
        self.put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=3\nrando_shops=0\npad_a=1\n")
        self.put("user/save_slots/save_rando.txt", "Save 1\n" + "".join("%d|%s\n" % (i + 1, n) for i, n in enumerate(NAMES)))
        (self.dir / "user/save_rando").mkdir(parents=True)
        (self.dir / "rando").mkdir()
        (self.dir / "mods").mkdir()
        assert backup.ensure(self.game, None, None, None, lambda: None)
        self.backup = self.files("backups")

    # ---- what is there, by this check's own look ----
    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def files(self, top="."):
        return {str(p.relative_to(self.dir)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.dir / top).rglob("*") if p.is_file()}

    def mine(self):
        return {k: v for k, v in self.files().items() if not k.startswith("backups/") and not k.endswith("willow_play.lock")}

    def seed(self, at, number, shops, items, made):
        for name in ("a", "b"):
            self.put("%s/romfs/%s.bin" % (at, name), "%d %d %s" % (number, shops, items))
        self.put(at + "/checks.txt", "".join("F|C%d|F|CA|1 2 3|-|%016x|%s %d\n" % (i, i, items, i) for i in range(4)))
        self.put(at + "/rando_manifest.txt", "romfs/a.bin\nromfs/b.bin\n")
        self.put(at + "/rando_stamp.txt", "placement 51 seed %d chests 3 keys 0 shops %d\nfixes %d\n" % (number, shops, made))

    def id_of(self, at):
        """"<number> <shops> <items>" of the whole seed there, None when there is none"""
        at = self.dir / at
        try:
            a, b = (at / "romfs/a.bin").read_text(), (at / "romfs/b.bin").read_text()
            stamp = (at / "rando_stamp.txt").read_text()
            checks = (at / "checks.txt").read_text()
            if a and a == b and (at / "rando_manifest.txt").read_text() and stamp and checks.count("\n") == 4:
                return a
        except OSError:
            pass
        return None

    def body(self, at):
        """the items the game gives there, by its own files; None when they aren't all there (a list of them says nothing of that)"""
        try:
            a, b = ((self.dir / at / "romfs" / name).read_text() for name in ("a.bin", "b.bin"))
            return a if a == b else None
        except OSError:
            return None

    def waiting(self):
        """the whole seeds that are only where one waits to be taken away: what the tool made and wasn't used, after a stop"""
        used = {self.id_of("mods/rando-seed")} | {self.id_of(p.relative_to(self.dir)) for top in ("user/save_slots/seeds", "user/willow_seeds_set_aside")
                                                  for p in (self.dir / top).glob("**/") if (p / "romfs").is_dir()}
        return self.whole() - used

    def whole(self):
        # (never one that is being made, or taken away: no copy to count on)
        tops = {p.parent.parent for p in self.dir.rglob("romfs/a.bin") if not {"backups", ".n", ".d"} & set(p.relative_to(self.dir).parts)}
        return {self.id_of(t.relative_to(self.dir)) for t in tops} - {None}

    def options(self):
        return dict(line.split("=", 1) for line in (self.dir / "hookshot_options.ini").read_text().splitlines() if "=" in line)

    def locked(self):
        return (self.dir / "user/willow_switching.txt").exists()

    def current(self):
        return (self.dir / "user/save_slots/save_rando.txt").read_text().splitlines()[0]

    def names(self):
        return [line.split("|")[-1] for line in (self.dir / "user/save_slots/save_rando.txt").read_text().splitlines()[1:]]

    def kept(self, name):
        return "user/save_slots/seeds/" + name

    # ---- the seed tool ----
    def tool(self, does):
        def ran(game, script, mod, on, log):
            if script != "rando_seed.py" or does == "nothing":
                return None
            if does == "fails":
                return "no zstandard"
            o, live = self.options(), "mods/rando-seed"
            number, shops, had = int(o["rando_seed"]), int(o.get("rando_shops", "0")), self.id_of(live)
            if o.get("rando_chests", "0") == "0" or does == "none":
                shutil.rmtree(self.dir / live, ignore_errors=True)
                return None
            same = had and had.startswith("%d %d " % (number, shops))
            if does == "ok" and same:
                return None   # (--if-changed: there is nothing to do)
            # (written again by a newer version, its items where they were; or of other settings: the same ones each time)
            items = had.split(" ", 2)[2] if same and does == "newer" else "base%d%d" % (number, shops) if does in ("ok", "newer") \
                else "moved%d" % self.token()
            shutil.rmtree(self.dir / live, ignore_errors=True)
            self.seed(live, number, shops, items, self.token())
            if does == "half":
                (self.dir / live / "rando_stamp.txt").unlink()
                (self.dir / live / "romfs/b.bin").unlink()
                return "it was killed"
            return None
        return ran

    def token(self):
        self.tokens += 1
        return self.tokens

    # ---- what a player does ----
    def answers(self, consent, said):
        """answers questions at random: with consent False, never one that lets items move. said gets each (title, answer)"""
        def ask(title, text, choices):
            tags = [tag for tag, _ in choices if consent or (title, tag) not in CONSENT]
            answer = self.random.choice(tags + [None])
            if answer == "again" and sum(a == "again" for _, a in said) > 2:
                answer = None
            said.append((title, answer))
            return answer
        return ask

    def guarded(self, act):
        """act(), an error told to the player taken as its end"""
        try:
            return act()
        except (OSError, menu.SaveError, shutil.Error, ValueError, plan.NotProved) as e:
            return e

    def play_it(self, how, kill=0, opened=0):
        consent, said = self.random.random() < 0.4, []
        name, before = self.current(), self.mine()
        had_progress, was_on = name in self.progress, self.options().get("rando_on") == "1"
        kept, live, old = self.id_of(self.kept(name)), self.id_of("mods/rando-seed"), self.id_of(self.kept(name) + ".old")
        ran = []
        tool = self.tool(how)

        def noted(game, script, *rest):
            ran.append(script)
            return tool(game, script, *rest)

        def act():
            return play.prepare(self.game, self.answers(consent, said), noted)
        if kill:
            stopped = self.stopped(act, kill)
            self.log.append("play tool=%s consent=%s killed=%s" % (how, consent, stopped))
            # (which answer it had isn't known: either can be. And known, and left: a save whose copy is damaged, stopped just
            #  after the tool made its seed again. What the tool made is then the only one in use: the one before is set aside)
            if consent or kept is None:
                self.played.pop(name, None)
            return {kept, live, old} if consent or not had_progress else set()
        count = [0]

        def running(exe):
            count[0] += 1
            return bool(opened) and count[0] >= opened
        with mock.patch.object(play, "game_exe", lambda game: "/there/hookshot"), mock.patch.object(play, "running", running):
            started = self.guarded(act)
        agreed = any(pair in CONSENT for pair in said)
        self.log.append("play tool=%s opened=%s asked=%s -> %s" % (how, opened, said, started if not isinstance(started, Exception) else type(started).__name__))
        if said and said[0][1] is None and not ran and [t for t, _ in said] == ["This save was played on another seed"] and before != self.mine():
            raise Wrong("no answer changed something")
        if agreed:
            self.played.pop(name, None)
        if started is True and was_on:
            now = self.body("mods/rando-seed")
            if had_progress and not agreed and name in self.played and now != self.played[name] and how != "none":
                raise Wrong("items moved with nobody asked: %s was played on %s, and now on %s" % (name, self.played[name], now))
            if self.random.random() < 0.8:   # (the game: it writes its save and its record)
                token = "%s %d" % (name, self.token())
                self.put("user/save_rando/x/p.sav", "progress " + token)
                self.put("rando/collected.txt", "record " + token)
                self.progress[name], self.record[name] = "progress " + token, "record " + token
                self.played[name] = now
                # (known, and left: a new game's Play was stopped after its tool, and then it was begun with no tool run, on that
                #  seed: the one kept for it is another, and is the one that comes back)
                if now is None or how in ("nothing", "fails") and kept and now != kept:
                    self.played.pop(name)
        # (its player agreed to another seed for it, or it has no progress to be bound to one)
        return {kept, live, old} if agreed or not had_progress else set()

    def switch_it(self, kill=0, opened=0, fail=0):
        name = self.random.choice(self.names())
        if name != self.current() and not any((self.dir / (self.kept(name) + end)).exists() for end in (".txt", ".txt.was")):
            self.played.pop(name, None)   # (the menu asks before it changes to one with no seed of its own: choose_save)

        def act():
            menu.switch(self.game, name)
        if kill:
            self.log.append("switch to %s killed=%s" % (name, self.stopped(act, kill)))
            return set()
        real, count, moves = os.rename, [0], [0]

        def rename(a, b):
            moves[0] += 1
            if moves[0] == fail:
                raise OSError(28, "No space left on device")
            return real(a, b)

        def running(exe):
            count[0] += 1
            return bool(opened) and count[0] >= opened
        with mock.patch.object(play, "game_exe", lambda game: "/there/hookshot"), mock.patch.object(play, "running", running), \
                mock.patch.object(os, "rename", rename):
            got = self.guarded(act)
        self.log.append("switch to %s opened=%s fail=%s -> %s" % (name, opened, fail, type(got).__name__ if got else "done"))
        if got is None and not opened and not fail and self.current() != name:
            raise Wrong("it said that the save was changed")
        return set()

    def new_it(self, kill=0):
        how, number = self.random.choice(["ok", "ok", "fails", "half", "none"]), self.random.choice([5, 7, 9])
        before = self.current()

        def act():
            return menu.new_save(self.game, menu.free_save(self.game), menu.new_lines(self.game, number), self.tool(how))
        if len(self.names()) > 6:
            return set()
        if kill:
            self.log.append("new seed %d tool=%s killed=%s" % (number, how, self.stopped(act, kill)))
        else:
            got = self.guarded(act)
            self.log.append("new seed %d tool=%s from %s -> %s" % (number, how, before, got))
        return set()

    def settings_it(self):
        key, value = self.random.choice([("rando_seed", self.random.choice("579")), ("rando_shops", self.random.choice("01")),
                                         ("rando_chests", self.random.choice("3330")), ("rando_on", self.random.choice("1110")),
                                         ("rando_hints", self.random.choice("01"))])
        lines = [line for line in (self.dir / "hookshot_options.ini").read_text().splitlines() if not line.startswith(key + "=")]
        at = 1 + (key != "rando_on")
        self.put("hookshot_options.ini", "\n".join(lines[:at] + ["%s=%s" % (key, value)] + lines[at:]) + "\n")
        self.log.append("%s=%s" % (key, value))
        return set()

    def damage_it(self):
        """one seed damaged, as v0.1.10's copies could be, or a drive's fault"""
        # (known, and left: stopped between the two renames that put a save's own seed back, and then that copy damaged too.
        #  The seed that waits, whose items had moved, is then the only one there, and nothing says that it isn't the save's)
        if (self.dir / "mods/.o").exists():
            return set()
        tops = [p for p in [self.dir / "mods/rando-seed"] + [self.dir / self.kept(n) for n in self.names()] if (p / "romfs").is_dir()]
        if not tops:
            return set()
        top = self.random.choice(tops)
        lost = self.id_of(top.relative_to(self.dir))
        # (known, and left: with no list of its items (checks.txt) in a save's copy nor in the seed there is, nothing can say that a
        #  new one moves them. Only the one in its copy gone: seed_cases.py)
        what = self.random.choice(["romfs/b.bin", "rando_stamp.txt", "rando_manifest.txt", "all"])
        if what == "all":
            shutil.rmtree(top)
        elif (top / what).exists():
            (top / what).unlink()
        self.log.append("damage %s: %s" % (top.relative_to(self.dir), what))
        return {lost}

    def stopped(self, act, at):
        """act in a process of its own that ends for good before its at-th file step: whether it was"""
        pid = os.fork()
        if not pid:
            left = [at]

            def step(real):
                def run(*args, **more):
                    left[0] -= 1
                    if not left[0]:
                        os._exit(9)
                    return real(*args, **more)
                return run
            for name in ("rename", "replace", "mkdir", "remove", "rmdir", "unlink"):
                setattr(os, name, step(getattr(os, name)))
            try:
                act()
            except BaseException:
                os._exit(1)
            os._exit(0)
        self.tokens += 50   # (the child's aren't used again)
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 9

    def start_again(self, answer):
        """the menu started, when a change of save was cut short: its question answered"""
        told, asked = [], []
        over = self.guarded(lambda: plan.recover(self.game, lambda title, text, choices: asked.append(title) or answer, told.append,
                                                 lambda: None, lambda: True))
        self.log.append("start again, answer=%s -> %s%s" % (answer, over, " told " + told[0][-60:] if told else ""))
        if told:
            raise Wrong("a change cut short can't be put right, and nothing else changed: " + told[0])
        return over

    # ---- what a player counts on ----
    def check(self, before, allowed):
        everything = [p.read_text(errors="replace") for p in self.dir.rglob("*") if p.is_file() and "backups" not in p.relative_to(self.dir).parts]
        for kind in (self.progress, self.record):
            for name, text in kind.items():
                if everything.count(text) != 1:
                    raise Wrong("%r is there %d times" % (text, everything.count(text)))
        self.unused |= self.waiting() - before
        lost = before - self.whole() - allowed - self.unused
        if lost:
            raise Wrong("whole seeds were lost: %s" % sorted(lost))
        if self.files("backups") != self.backup:
            raise Wrong("the backup was changed")
        if self.locked():
            return
        now = self.current()
        for name, text in self.progress.items():
            at = "user/save_rando" if name == now else "user/save_slots/save_rando/" + name
            if (self.dir / at / "x/p.sav").read_text() != text:
                raise Wrong("%s hasn't its own progress" % name)
            at = "rando/collected.txt" if name == now else "user/save_slots/save_rando/%s.collected.txt" % name
            if (self.dir / at).read_text() != self.record[name]:
                raise Wrong("%s hasn't its own record" % name)
        if now not in self.progress and any((self.dir / "user/save_rando").rglob("p.sav")):
            raise Wrong("%s has another's progress" % now)
        for name in self.names():
            got, text = self.id_of(self.kept(name)), self.dir / (self.kept(name) + ".txt")
            if got and text.exists():
                o = dict(line.split("=", 1) for line in text.read_text().splitlines() if "=" in line)
                if got.split()[0] != o.get("rando_seed"):
                    raise Wrong("%s: the seed %s is kept with the settings %s" % (name, got, o))
        extra = [n for n in os.listdir(self.dir / "mods") if not n.startswith(".") and n != "rando-seed"]
        if extra:
            raise Wrong("the game would load %s as a mod" % extra)

    def way_on(self):
        """on a copy, with nothing in the way any more: the game can be played, and each other save chosen"""
        copy = self.dir.with_name("copy")
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(self.dir, copy)
        real, log = (self.dir, self.game), list(self.log)
        self.dir, self.game = copy, str(copy)
        try:
            if self.locked() and self.start_again("undo") is not True:
                raise Wrong("it stays locked")
            yes = {"This save was played on another seed": "new"}
            for name in [self.current()] + [n for n in self.names() if n != self.current()]:
                if name != self.current():
                    for _ in range(2):   # ("Choose Play first")
                        got = self.guarded(lambda: menu.switch(self.game, name))
                        if got is None:
                            break
                        self.guarded(lambda: play.prepare(self.game, lambda t, x, c: yes.get(t, "yes"), self.tool("ok")))
                    if self.current() != name:
                        raise Wrong("%s can't be chosen: %s" % (name, got))
                for _ in range(2):
                    got = self.guarded(lambda: play.prepare(self.game, lambda t, x, c: yes.get(t, "yes"), self.tool("ok")))
                    if got is True:
                        break
                if got is not True:
                    raise Wrong("%s can't be played: %s" % (name, got))
        finally:
            self.dir, self.game = real
            self.log = log
            shutil.rmtree(copy)

    def state(self):
        """what there is, in a line for the log"""
        if self.locked():
            return "LOCKED"
        o, name = self.options(), self.current()
        text = self.dir / (self.kept(name) + ".txt")
        k = dict(line.split("=", 1) for line in text.read_text().splitlines() if "=" in line) if text.exists() else None
        return "%s%s | settings %s %s chests %s on %s | live %s | kept %s with %s | played %s" % (
            name, "" if name in self.progress else " (empty)", o.get("rando_seed"), o.get("rando_shops"), o.get("rando_chests"), o.get("rando_on"),
            self.id_of("mods/rando-seed") or ("half" if (self.dir / "mods/rando-seed").exists() else None),
            self.id_of(self.kept(name)) or ("half" if (self.dir / self.kept(name)).exists() else None),
            k and "%s %s chests %s" % (k.get("rando_seed"), k.get("rando_shops"), k.get("rando_chests")), self.played.get(name))

    def step(self):
        if self.locked():
            self.start_again(self.random.choice(["undo", "undo", "no", None]))
            if self.locked():
                return set()
            return set()
        r = self.random
        tool = r.choice(["ok", "ok", "ok", "newer", "other", "fails", "half", "none", "nothing"])
        kill = r.choice([0, 0, 0, r.randint(1, 60)])
        opened = 0 if kill else r.choice([0, 0, 0, r.randint(1, 25)])
        pick = r.choices(["play", "switch", "new", "settings", "damage"], [8, 7, 1, 4, 1])[0]
        if pick == "play":
            return self.play_it(tool, kill, opened)
        if pick == "switch":
            return self.switch_it(kill, opened, 0 if kill or opened else r.choice([0, 0, r.randint(1, 14)]))
        if pick == "new":
            return self.new_it(kill)
        return self.settings_it() if pick == "settings" else self.damage_it()


def order(number, steps):
    """None, or what went wrong in that order and its actions"""
    with tempfile.TemporaryDirectory(prefix="willow-random-") as tmp, mock.patch.object(play, "tell", lambda text: None), \
            mock.patch.object(menu, "notice", lambda text: None):
        world = World(os.path.join(os.path.realpath(tmp), "game"), number)
        for n in range(steps):
            before, at = world.whole(), len(world.log)
            try:
                allowed = world.step()
                if len(world.log) > at:
                    world.log[-1] += "\n      = " + world.state()
                world.check(before, allowed)
                if n % 6 == 5:
                    world.way_on()
            except Wrong as e:
                return "order %d, action %d: %s\n  %s" % (number, n + 1, e, "\n  ".join(world.log[-14:]))
    return None


@unittest.skipIf(os.name == "nt", "Linux's menu")
class Orders(unittest.TestCase):
    def test_whatever_the_order(self):
        with mock.patch.dict(os.environ, {"PATH": "/nonexistent"}):
            for number in ORDERS:
                with self.subTest(order=number):
                    wrong = order(number, STEPS)
                    if wrong:
                        self.fail(wrong)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1].isdigit():
        os.environ["PATH"] = "/nonexistent"
        first, count, steps = map(int, sys.argv[1:])
        bad = 0
        for one in range(first, first + count):
            said = order(one, steps)
            if said:
                bad += 1
                print(said, flush=True)
        print("%d orders of %d actions from %d: %d wrong" % (count, steps, first, bad))
        sys.exit(bool(bad))
    unittest.main()
