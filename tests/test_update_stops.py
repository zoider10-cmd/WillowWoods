"""Stops a made-up update or rebuild at EVERY file change of make_game.py's real finish, and says what could then be started.

python -I -B tests/test_update_stops.py [--root CHECKOUT] [--only TEXT] [--verbose]

The real statements of main(), from the first copy to the build's times, run on small made-up files in a temporary folder, in a
process of its own. There, at one file change (a copy, a move, a removal, or a file opened to write):
  kill    the process ends at once, just before or just after it, with no clean-up (as a power cut; but what was written stays)
  held    the first try is refused (PermissionError), as when another program has the file for a moment
  locked  the same change is refused every time;   full: the drive is full (ENOSPC) at that change
  gone    (without a change) a new program or renderer is missing from what was built
in every layout a game can have, for an update and a rebuild, with Linux's steps and Windows' steps (on this system's files).

BAD is: a program that can be started with files of another version (an OLD program never looks for the mark; a new one refuses
only with the mark); a whole old game kept shut after a failure (not a kill) with nothing swapped; a file that is neither the old
nor the new one; a player's file changed; a success that isn't whole; and an update run again that doesn't make it all new.
NOT covered: real locks, drives, power and lost writes, Windows itself, the scripts and shaders the finish starts, what main()
does before the finish, and a game or another build that is open at the same time (tests/test_update_mark.py has some)."""
import argparse, ast, builtins, collections, contextlib, errno, importlib.util, io, os, shutil, sys, tempfile
from types import SimpleNamespace as NS

RUN_ALL_SKIP = {"windows": "each stop is a process of its own, made by fork"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = "Willow Woods Launcher.exe"
PROGRAM, LIB, MARK = "hookshot", "hookshot_vk.so", ".willow-update"
KILLED, OK, FAILED, CRASHED = 77, 0, 1, 2
# (where the old game's files are: folders, "." the top; and whether the new build is the packaged one, with a starter and bin)
LAYOUTS = {"no program or image, to top": ((".",), False), "no program, to top": ((".",), False), "no program, to bin": (("bin",), True), "top": ((".",), False), "bin": (("bin",), True), "top to bin": ((".",), True), "bin to top": (("bin",), False),
           "both, to bin": ((".", "bin"), True), "both, to top": ((".", "bin"), False)}
TOOL, RULES = "rando/rando_seed.py", "rando/rules.json"   # (the seed tool: an older launcher runs it before it starts the game)
# (LINUX: what the game is built for; ON_WINDOWS: what the build runs on)
SYSTEMS = {"Linux": (True, False), "Windows' steps": (False, True), "a Windows game built on Linux": (False, False)}
PLAYERS = {"user/save.sav": "save", "hookshot_options.ini": "dlss=3", "mods/mine/a.bin": "mod", "rando/my_rules.txt": "rules"}


def load(root):
    sys.path.insert(0, root + "/nx2")
    spec = importlib.util.spec_from_file_location("make_game_stops", root + "/nx2/make_game.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with open(root + "/nx2/make_game.py", encoding="utf-8") as f:
        body = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.FunctionDef) and n.name == "main").body
    def sets(n, name):
        return isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)
    start = next(i for i, n in enumerate(body) if sets(n, "staged"))
    end = next(i for i, n in enumerate(body) if i > start and sets(n, "total_seconds"))
    return module, compile(ast.Module(body=body[start:end], type_ignores=[]), root + "/nx2/make_game.py", "exec")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return None


class Case:
    def __init__(self, module, code, top, layout, update, system, marked):
        self.mg, self.code, self.top, self.update, self.marked = module, code, top, update, marked
        self.linux, self.on_windows = SYSTEMS[system]
        self.no_program, self.no_image = layout.startswith("no program"), "no program or image" in layout
        self.folders, self.packaged = LAYOUTS[layout]
        self.out, self.work, self.tools = top + "/game", top + "/work", top + "/tools"

    def prepare(self):
        for d in (self.out, self.work, self.tools):
            shutil.rmtree(d, ignore_errors=True)
        for f in self.folders:
            if not self.no_program:   # (gone: an antivirus took it, say, and the player builds it again)
                write("%s/%s/%s" % (self.out, f, PROGRAM), "old program")
            write("%s/%s/%s" % (self.out, f, LIB), "old lib")
        if self.packaged and "." not in self.folders:
            write(self.out + "/" + PROGRAM, "old starter")
        if not self.no_image:
            write(self.out + "/image.bin", "old image")
        for n, what in ((TOOL, "tool"), (RULES, "rules")):
            write(self.out + "/" + n, "old " + what)
            write(self.tools + "/tools/" + n, "new " + what)
        write(self.out + "/" + LAUNCHER, "old launcher")
        write(self.tools + "/launcher/" + LAUNCHER, "new launcher")
        write(self.out + "/language.txt", "# words\n\nfr\n")
        write(self.out + "/hookshot_version.txt", "version=v1\n")
        for n, text in PLAYERS.items():
            write(self.out + "/" + n, text)
        if self.marked:
            write(self.out + "/" + MARK, self.mg.UPDATE_MARK_TEXT if hasattr(self.mg, "UPDATE_MARK_TEXT") else "{}")
        write(self.tools + "/builder/linux/hookshot-folder", "new starter")
        write(self.tools + "/VERSION", "v2\n")
        write(self.top + "/HookshotBuilder-Setup.exe", "new starter")
        if not self.packaged:
            os.remove(self.top + "/HookshotBuilder-Setup.exe")

    def built(self, gone=None):
        for n, d, text in ((PROGRAM, "build", "new program"), (LIB, "build", "new lib"), ("image.bin", "image", "new image")):
            write("%s/sa/%s/%s" % (self.work, d, n), text)
        if gone:
            os.remove("%s/sa/build/%s" % (self.work, gone))

    def run(self, fault=None, gone=None):
        """(how it ended, the changes it came to) of one run in a process of its own. fault: (kind, the number of the change)"""
        self.built(gone)
        self.faulty = bool(fault)
        r, w = os.pipe()
        pid = os.fork()
        if not pid:
            code = CRASHED
            try:
                os.close(r)
                code = self.child(fault, w)
            finally:
                os._exit(code)
        os.close(w)
        with os.fdopen(r) as f:
            seen = f.read().splitlines()
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), seen

    def child(self, fault, w):
        mg, out, count, held = self.mg, self.out, [0], []
        mg.LINUX, mg.ROOT, mg.ON_WINDOWS = self.linux, self.tools, self.on_windows
        mg.RANDO_FILES = (RULES[6:], TOOL[6:])   # (the tool last here: what is first is for the finish to choose)
        mg.lock_file = lambda f: None
        mg.time = NS(sleep=lambda s: None, time=mg.time.time)
        mg.running_games = lambda folders: []
        kind, at = fault or (None, 0)

        def change(name, real, target):
            def does(*a, **k):
                path = target(a, k)
                if not isinstance(path, (str, os.PathLike)) or not os.path.abspath(os.fspath(path)).startswith(out + "/"):
                    return real(*a, **k)
                key = (name, os.path.relpath(os.path.abspath(os.fspath(path)), out))
                if kind == "locked" and key in held:
                    raise PermissionError(errno.EACCES, "locked")
                count[0] += 1
                mine = count[0]   # (a copy opens its file: that is a change of its own)
                os.write(w, ("%d %s %s\n" % ((count[0],) + key)).encode())
                if mine == at:
                    if kind == "before":
                        os._exit(KILLED)
                    if kind in ("held", "locked"):
                        held.append(key)
                        raise PermissionError(errno.EACCES, kind)
                    if kind == "full":
                        raise OSError(errno.ENOSPC, "full")
                done = real(*a, **k)
                if mine == at and kind == "after" or kind == "first move" and name == "move" and \
                        os.path.basename(key[1]) in (PROGRAM, LIB, "image.bin", TOOL[6:], RULES[6:]):
                    os._exit(KILLED)
                return done
            return does
        first, second = (lambda a, k: a[0]), (lambda a, k: a[1])
        os.replace, os.rename = change("move", os.replace, second), change("move", os.rename, second)
        os.remove, os.unlink = change("remove", os.remove, first), change("remove", os.unlink, first)
        shutil.copy2, shutil.copyfile = change("copy", shutil.copy2, second), change("copy", shutil.copyfile, second)
        real_open = builtins.open
        opened = change("open", real_open, first)
        builtins.open = lambda *a, **k: (opened if set(str(k.get("mode", a[1] if len(a) > 1 else "r"))) & set("wxa+") else real_open)(*a, **k)
        os.environ.pop("HOOKSHOT_TOOLS", None)
        if self.packaged:
            os.environ["HOOKSHOT_TOOLS"] = "x"
        a = NS(fsr=False, no_fsr=False, update=out if self.update else None, language="fr", fetch_fsr_runtime=False, fetch_xess_runtime=False)
        names = dict(mg.__dict__, built=self.work + "/sa/build", out=out, work=self.work, romfs=out + "/romfs", exefs=self.work + "/exefs",
                     key="key", env={}, ROOT=self.tools, LINUX=self.linux, PHASES=NS(part=lambda *a: None), run=lambda *a, **k: 0,
                     BESIDE=[PROGRAM, LIB], a=a, end_stale_games=lambda dirs: [],
                     place_ngx_runtime=lambda out: None, shader_list_current=lambda *a: True, seed_pipelines=lambda out: None,
                     ship_state_list=lambda out: None, game_title=NS(write_png=lambda *a: True), prune_object_cache=lambda work: 0,
                     keep_translation=lambda *a: None, _object_store=NS(prune=lambda: (0, 0)))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                exec(self.code, names)
            except SystemExit:
                return FAILED
            except OSError:
                return FAILED   # (an error that isn't explained: still a failure)
        return OK

    # -- what is there after it --
    def started(self):
        """what is wrong with starting any program there is"""
        marked, image = os.path.lexists(self.out + "/" + MARK), read(self.out + "/image.bin")
        tool, rules = (read(self.out + "/" + TOOL) or "").split(" ")[0], (read(self.out + "/" + RULES) or "").split(" ")[0]
        if tool == "new" and not marked and rules == "old" or tool == "old" and ("new" in (rules, (image or "").split(" ")[0])):
            return "MAKES A MIXED SEED: the seed tool is %s, with %s rules and %s%s" % (tool, rules, image, ", mark there" if marked else "")
        for folder in (".", "bin"):
            program, lib = read("%s/%s/%s" % (self.out, folder, PROGRAM)), read("%s/%s/%s" % (self.out, folder, LIB))
            if program in ("old program", "new program"):
                version = program.split()[0]
                others = {x.split()[0] for x in (lib, image) if x}
                if others - {version} and not (version == "new" and marked):
                    return "STARTS A MIX: %s/%s is %s, with %s and %s%s" % (folder, PROGRAM, version, lib, image, ", mark there" if marked else "")
        return None

    def wrong(self, ended):
        said = self.started()
        if said:
            return said
        for folder, _, names in os.walk(self.out):
            for n in names:
                rel, text = os.path.relpath(os.path.join(folder, n), self.out), read(os.path.join(folder, n))
                if n in (PROGRAM, LIB, "image.bin", LAUNCHER) and text.split(" ")[0] not in ("old", "new"):
                    return "NOT WHOLE: %s is %r" % (rel, text[:30])
        for n, text in PLAYERS.items():
            if read(self.out + "/" + n) != text:
                return "PLAYER'S FILE: %s is %r" % (n, read(self.out + "/" + n))
        if "\nfr\n" not in (read(self.out + "/language.txt") or ""):
            return "PLAYER'S LANGUAGE LOST: language.txt is %r" % read(self.out + "/language.txt")
        marked = os.path.lexists(self.out + "/" + MARK)
        if read(self.out + "/" + LAUNCHER) == "new launcher" and "v2" not in (read(self.out + "/hookshot_version.txt") or ""):
            return "LAUNCHER TOO EARLY: the new one is in before the last files"
        if ended == OK:
            return self.whole(self.faulty)
        if ended == FAILED and not self.marked and marked and not self.swapped():
            return "SHUT FOR NOTHING: it failed with nothing swapped, and left the mark"
        if self.marked and not marked and self.whole():   # (killed just after a whole one took it away: as it should be)
            return "EARLIER MARK GONE: it did not finish, and took away a mark that was there"
        return None

    def swapped(self):
        return any(read(os.path.join(d, n)) and read(os.path.join(d, n)).startswith("new") for d, _, names in os.walk(self.out)
                   for n in names if n in (PROGRAM, LIB, "image.bin", TOOL[6:], RULES[6:]))

    def whole(self, faulty=False):
        """faulty: something was refused in this run. The launcher alone may then be the old one: it offers the update again"""
        game = self.out + ("/bin" if self.packaged else "")
        got = [read(game + "/" + n) for n in (PROGRAM, LIB)] + [read(self.out + "/" + n) for n in ("image.bin", TOOL, RULES, LAUNCHER)]
        got += ["version=v2" in (read(self.out + "/hookshot_version.txt") or ""), "\nfr\n" in (read(self.out + "/language.txt") or ""),
                os.path.lexists(self.out + "/" + MARK)]
        want = ["new " + x for x in ("program", "lib", "image", "tool", "rules", "launcher")] + [True, True, False]
        if faulty and got[5] == "old launcher":
            got[5] = "new launcher"
        return None if got == want else "NOT ALL NEW: program, renderer, image, seed tool, rules, launcher, version, language, mark: %r" % (got,)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", default=ROOT)
    p.add_argument("--only", default="", help="only the cases with this in their name")
    p.add_argument("--verbose", action="store_true", help="every BAD stop, not one of each kind")
    a = p.parse_args()
    module, code = load(os.path.realpath(a.root))
    bad, runs, shown = collections.Counter(), 0, set()
    with tempfile.TemporaryDirectory(prefix="ww-stops-") as top:
        top = os.path.realpath(top)

        def judge(name, case, what, ended, want=None):
            problem = case.wrong(ended) or want
            if ended not in (KILLED, OK, FAILED):
                problem = "THE TEST ITSELF BROKE (exit %s)" % ended
            if problem is None and what.startswith(("before", "after")) and ended != KILLED:
                problem = "THE STOP WASN'T REACHED (exit %s)" % ended
            if problem is None and what.startswith("after") and " move " in what:   # (stopped a second time, in what may be a mix)
                second, _ = case.run(("first move", 0))
                problem = case.wrong(second) and "TWICE: " + case.wrong(second)
                ended = second
            if problem is None and ended != OK:
                again, _ = case.run()
                problem = ("AGAIN FAILS (exit %d)" % again) if again != OK else case.whole() and "AGAIN: " + case.whole()
                problem = problem or case.started() and "AGAIN: " + case.started()
            if problem:
                kind = problem.split(":")[0]
                bad[(kind, name)] += 1
                if a.verbose or (kind, name) not in shown:
                    shown.add((kind, name))
                    print("BAD  %s | %s\n       %s" % (name, what, problem))
        for layout in LAYOUTS:
            for update in (True, False):
                for system in SYSTEMS:
                    for marked in (False, True):
                        name = "%s, %s, %s%s" % (layout, "update" if update else "rebuild", system, ", marked before" if marked else "")
                        if a.only not in name:
                            continue
                        case = Case(module, code, top, layout, update, system, marked)
                        case.prepare()
                        ended, changes = case.run()
                        runs += 1
                        judge(name, case, "nothing stops it", ended, None if ended == OK else "IT DOESN'T FINISH (exit %s)" % ended)
                        if not changes:
                            sys.exit("NO RESULT: no file change was seen")
                        for number, line in enumerate(changes, 1):
                            for kind in ("before", "after", "held", "locked", "full"):
                                if kind == "held" and (not case.on_windows or line.split(" ")[1] not in ("move", "remove")):
                                    continue   # (a moment's hold is Windows' way, and matters for a swap and the mark)
                                case.prepare()
                                ended, seen = case.run((kind, number))
                                runs += 1
                                if len(seen) < number:
                                    judge(name, case, line, ended, "THE STOP WASN'T REACHED")
                                    continue
                                judge(name, case, "%s: change %s" % (kind, seen[number - 1]), ended,
                                      "A MOMENT'S HOLD STOPS IT" if kind == "held" and ended != OK else None)
                        for gone in (PROGRAM, LIB):
                            case.prepare()
                            ended, _ = case.run(gone=gone)
                            runs += 1
                            judge(name, case, "gone: the built %s" % gone, ended, "IT SUCCEEDS WITHOUT ITS NEW %s" % gone if ended == OK else None)
    print("\n%d runs" % runs)
    if not runs:
        sys.exit("NO RESULT: no case ran")
    kinds = collections.Counter()
    for (kind, _), n in bad.items():
        kinds[kind] += n
    for kind, n in kinds.most_common():
        print("%5d  %s (%d cases)" % (n, kind, sum(k == kind for k, _ in bad)))
    print("NOTHING BAD" if not bad else "%d BAD" % sum(bad.values()))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
