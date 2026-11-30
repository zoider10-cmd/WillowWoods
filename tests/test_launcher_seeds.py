"""The launcher's saves, seeds, backup and changes of save (launcher/Launcher.cs: SaveSlots, SaveBackup, SavePlan), run on made-up
files. tests/launcher_seeds holds the checks, compiled with the launcher by the .NET Framework's own compiler, as launcher/build.ps1 does. The
seeds' cases are tests/seed_cases.py's, the same as Linux's menu's. Elsewhere than Windows, only that they can be made is checked: nothing of the
launcher is compiled or run.

python -I -B tests/test_launcher_seeds.py [--full] [--write FOLDER]     --full: each stop, not some of them. --write: the files made alone"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests" / "launcher_seeds"
sys.path.insert(0, str(ROOT / "tests"))
import seed_cases  # noqa: E402
import test_willow_backup as backup  # noqa: E402  (its lists alone)

CHECKS = ("Seeds", "Backups", "Changes")


def text(t):
    return "null" if t is None else '"' + t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def texts(values):
    return "new string[] { " + ", ".join(text(v) for v in values) + " }"


def cases():
    """Cases.cs: seed_cases.py's"""
    out = ["// Made from tests/seed_cases.py by tests/test_launcher_seeds.py", "static class Cases {", "    public static readonly Case[] All = {"]
    for c in seed_cases.CASES:
        seeds = [("user/save_slots/seeds/" + n, s) for n, s in c["kept"].items()] + list(c["left"].items()) + \
            ([("mods/rando-seed", c["live"])] if c["live"] else [])
        made = ", ".join("new SeedAt { At = %s, Number = %d, Body = %s, Items = %s, Wrong = %s }" % (text(at), s[0], text(s[1]), texts(s[2]), text(s[3]))
                         for at, s in seeds)
        want = c["want"]
        out.append("        new Case { Name = %s, On = %s, Progress = %s, Options = %s, Do = %s, Tool = %s, Answers = %s, MayGo = %s," % (
            text(c["name"]), str(c["on"]).lower(), str(c["progress"]).lower(), text(c["options"]), text(c["do"]), text(c["tool"]),
            texts(c["answers"]), texts(c["may_go"])))
        out.append("            Settings = %s, Seeds = new SeedAt[] { %s }," % (texts([x for kv in c["settings"].items() for x in kv]), made))
        out.append("            Started = %s, Same = %s, HasLive = %s, Live = %s, Kept = %s, Aside = %s }," % (
            text(str(want["started"]) if "started" in want else None), str(bool(want.get("same"))).lower(), str("live" in want).lower(),
            text(want.get("live")), texts([x for kv in want.get("kept", {}).items() for x in kv]),
            texts(sorted(want["aside"])) if "aside" in want else "null"))
    return "\n".join(out + ["    };", "}", ""])


def held():
    """Held.cs: the files a backup holds, and some it doesn't"""
    return "// Made from tests/test_willow_backup.py by tests/test_launcher_seeds.py\nstatic class Held {\n" \
           "    public static readonly string[] Files = %s;\n    public static readonly string[] Not = %s;\n}\n" % (texts(backup.HELD), texts(backup.NOT_HELD))


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main(args):
    if "--write" in args:
        folder = Path(args[args.index("--write") + 1])
        (folder / "Cases.cs").write_text(cases(), encoding="utf-8")
        (folder / "Held.cs").write_text(held(), encoding="utf-8")
        return
    check(cases().count("new Case {") == len(seed_cases.CASES) > 35, "not every shared case is made for the launcher")
    check(held().count('"') == 2 * (len(backup.HELD) + len(backup.NOT_HELD)), "not every file a backup holds is")
    launcher = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
    for name in CHECKS:   # (a name the launcher no longer has would only be seen on Windows)
        for owner, used in sorted(set(re.findall(r"\b(SaveSlots|SaveBackup|SavePlan)\.(\w+)", (HERE / (name + ".cs")).read_text(encoding="utf-8")))):
            part = launcher[launcher.index("public static class %s {" % owner):]
            part = part[:part.index("\n}")]
            check(re.search(r"\n    public [^\n(=;{]*\b%s\b" % used, part), "%s.cs uses %s.%s, which the launcher doesn't have, or not for others" % (name, owner, used))
    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    if os.name != "nt" or not csc.is_file():
        print("PASS: the launcher's saves and seeds (only that their checks can be made: no .NET Framework compiler here)")
        return
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "Cases.cs").write_text(cases(), encoding="utf-8")
        (Path(tmp) / "Held.cs").write_text(held(), encoding="utf-8")
        for name in CHECKS:
            exe = Path(tmp) / (name + ".exe")
            built = subprocess.run([str(csc), "/nologo", "/target:exe", "/main:" + name, "/out:" + str(exe), "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                                    "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", "/r:Microsoft.VisualBasic.dll", "/r:System.Core.dll",
                                    str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs"), str(HERE / (name + ".cs"))] +
                                   {"Seeds": [str(Path(tmp) / "Cases.cs")], "Backups": [str(Path(tmp) / "Held.cs")]}.get(name, []), capture_output=True, text=True)
            check(built.returncode == 0, "%s doesn't compile with the launcher:\n%s%s" % (name, built.stdout, built.stderr))
            folder = Path(tmp) / "files"
            folder.mkdir(exist_ok=True)
            ran = subprocess.run([str(exe), str(folder)] + (["quick"] if name == "Changes" and "--full" not in args else []), capture_output=True, text=True)
            check(ran.returncode == 0 and "ALL RIGHT" in ran.stdout, "%s:\n%s%s" % (
                name, "\n".join(line for line in ran.stdout.splitlines() if not line.startswith("RIGHT")), ran.stderr))
            print(name + ": " + ran.stdout.strip().splitlines()[-1])
    print("PASS: the launcher's saves and seeds")


if __name__ == "__main__":
    main(sys.argv[1:])
