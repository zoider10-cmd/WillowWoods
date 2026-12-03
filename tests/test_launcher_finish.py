"""The launcher and an update that was cut short (launcher/Launcher.cs: UpdateState, the Update button, Play).

nx2/make_game.py leaves .willow-update in a game folder whose update didn't finish, and the game doesn't start there. The new
launcher is the last file swapped in, so it can be the one that is there then, and its own version is already the newest: it
looks for the mark itself and offers "Finish update" whatever the version, or the player would be shut out.

The source is read on every platform: the look comes first (also where update checks are off), no small update of the graphics
part is put into such a folder, and Play and the test of the PC stop before they change a seed or start anything. On Windows the
launcher is compiled with the .NET Framework's own compiler, as launcher/build.ps1 does, and UpdateState is run on made-up folders:

- a file, a folder or nothing by the mark's name;
- which version finishes it: the newest release, when it has a builder to download or one of it is on the PC, and it isn't older
  than the launcher; else the newest builder on the PC that isn't older than the launcher; else none, which is said;
- which builder is ready: one that is there, and whose tools say they are that version.

Not checked: the window, the download, and the builder's work. No game data.

    python -I -B tests/test_launcher_finish.py
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from srccut import block  # noqa: E402

SCRIPT = r'''
$ErrorActionPreference = "Stop"
[Reflection.Assembly]::LoadFile($args[0]) | Out-Null
$dir = $args[1]
function Say($what, $value) { Write-Output ("{0}={1}" -f $what, $value) }
function Builder($name, $version) {
    $b = Join-Path $dir $name
    New-Item -ItemType Directory -Force (Join-Path $b "tools") | Out-Null
    Set-Content -Path (Join-Path $b "HookshotBuilder.exe") -Value "x"
    if ($version) { Set-Content -Path (Join-Path $b "tools\version.txt") -Value $version }
    Join-Path $b "HookshotBuilder.exe"
}
$mark = Join-Path $dir ".willow-update"
Say "none" ([UpdateState]::Unfinished($dir))
Set-Content -Path $mark -Value "{}"
Say "file" ([UpdateState]::Unfinished($dir))
(Get-Item $mark).Attributes = "Hidden, ReadOnly"
Say "hidden" ([UpdateState]::Unfinished($dir))
Remove-Item -Force $mark
New-Item -ItemType Directory $mark | Out-Null
Say "folder" ([UpdateState]::Unfinished($dir))
Remove-Item $mark
Say "nowhere" ([UpdateState]::Unfinished((Join-Path $dir "nowhere")))
$right = Builder "right" "v0.1.11"; $wrong = Builder "wrong" "v0.1.10"; $bare = Builder "bare" $null
$gone = Join-Path $dir "gone\HookshotBuilder.exe"
Say "ready" ([UpdateState]::Ready("v0.1.11", [string[]]@("", $gone, $bare, $wrong, $right)) -eq $right)
Say "notready" ([UpdateState]::Ready("v0.1.11", [string[]]@($null, $gone, $bare, $wrong)) -eq $null)
Say "noversion" ([UpdateState]::Ready("", [string[]]@($bare)) -eq $null)
$newer = Builder "newer" "v0.1.12"
Say "readyown" ([UpdateState]::ReadyVersion("v0.1.11", [string[]]@($wrong, $bare, $gone, $right)))
Say "readynewer" ([UpdateState]::ReadyVersion("v0.1.11", [string[]]@($right, $newer)))
Say "readynone" ([UpdateState]::ReadyVersion("v0.1.11", [string[]]@("", $null, $wrong, $bare, $gone)))
$test = Builder "test" "v0.1.999-test"
Say "notest" ([UpdateState]::ReadyVersion("v0.1.11", [string[]]@($right, $test)))
Say "testown" ([UpdateState]::ReadyVersion("v0.1.999-test", [string[]]@($right, $test)))
$root = Join-Path $dir "builders"
foreach ($d in @("v0.1.11", "v0.1.12.part", "v0.1.13.PART")) { New-Item -ItemType Directory -Force (Join-Path $root $d) | Out-Null }
Say "whole" (([UpdateState]::Fetched($root) | ForEach-Object { $_.Substring($root.Length + 1) }) -join ",")
Say "noroot" ([UpdateState]::Fetched((Join-Path $dir "nowhere")).Length)
$n = 0
# (online, the newest release, whether it can finish one, the launcher's version, the version of a builder that is ready)
foreach ($c in @(@($true, "v0.1.11", $true, ""), @($true, "v0.1.12", $true, "v0.1.11"), @($true, "v0.1.12", $false, "v0.1.11"),
                 @($true, "v0.1.12", $false, ""), @($true, "v0.1.10", $true, ""), @($true, "v0.1.10", $true, "v0.1.11"), @($true, "", $true, ""),
                 @($true, "", $false, "v0.1.11"), @($false, "", $false, ""), @($false, "", $false, "v0.1.12"), @($true, "v0.1.11-test", $true, ""))) {
    Say ("target" + $n) ([UpdateState]::Target($c[0], $c[1], $c[2], "v0.1.11", $c[3]))
    $n++
}
'''
WANT = {"none": "False", "file": "True", "hidden": "True", "folder": "True", "nowhere": "False", "ready": "True", "notready": "True",
        "noversion": "True", "readyown": "v0.1.11", "readynewer": "v0.1.12", "readynone": "", "notest": "v0.1.11", "testown": "v0.1.999-test", "whole": "v0.1.11\\HookshotBuilder\\HookshotBuilder.exe",
        "noroot": "0", "target0": "v0.1.11", "target1": "v0.1.12",
        "target2": "v0.1.11", "target3": "", "target4": "", "target5": "v0.1.11", "target6": "", "target7": "v0.1.11", "target8": "",
        "target9": "v0.1.12", "target10": "v0.1.11-test"}


def source(failed):
    src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8")

    def check(ok, what):
        if not ok:
            failed.append(what)

    def ordered(text, *parts):
        at = [text.find(p) for p in parts]
        return -1 not in at and at == sorted(at)
    if "static class UpdateState {" not in src:
        failed.append("the launcher doesn't look for an update that was cut short (no UpdateState)")
        return
    make_game = (ROOT / "nx2" / "make_game.py").read_text(encoding="utf-8")
    check('public const string Mark = ".willow-update";' in src and 'UPDATE_MARK = ".willow-update"\n' in make_game, "the mark has two names")
    check("if (UpdatesOn || UpdateState.Unfinished(dir)) CheckUpdate();" in src, "with update checks off, the mark isn't looked for")
    stop = "if (StopForUpdate()) return;"
    button = block(src, "void OnUpdateButton() {")
    for name, before in (("void OnChoose() {", "new PlayChoiceForm"), ("void OnNewSeed() {", "new PlayChoiceForm"),
                         ("void OpenSlots(string saveFolder) {", "new SaveSlotsForm"), ("void OpenCopies() {", "new SaveCopiesForm")):
        if name not in src:
            failed.append("there is no %s" % name)
            continue
        body = block(src, name)
        check(ordered(body, stop, before) and body.index(stop) < 80, "%s can change a save or a seed where an update was cut short" % name)
    # (one look before each whole change, never in the middle of one: a save moved without its seed would be worse. So also with a
    #  window that was open already. SeedKeep and SeedIn are parts of such changes, and look for themselves before their first step: CheckClosed)
    slots, copies = block(src, "public static class SaveSlots {"), block(src, "public static class SaveCopies {")
    for text, names in ((slots, ("SeedSet", "Free", "Move", "Add", "Rename", "Copy", "Delete", "StartOver", "Select")),
                        (copies, ("Keep", "Update", "Restore", "Delete"))):
        for name in names:
            found = [m.start() for m in re.finditer(r"\n    public static string %s\(string dir\b" % name, text)]
            check(len(found) == 1, "there are %d %s" % (len(found), name))
            for at in found:
                body = text[text.index("{", at):][:130]
                check("{\n        if (UpdateState.Unfinished(dir)) return " in body, "%s changes a save where an update was cut short" % name)
    for name in ("SeedKeep", "SeedIn"):
        at = slots.index("public static void %s(string dir" % name)
        check("UpdateState" not in slots[at:].split("\n    }\n")[0], "%s can stop in the middle of a change" % name)
    check("if (UpdateState.Unfinished(dir)) throw new NotNow(UpdateState.Says);" in block(slots, "public static void CheckClosed(string dir) {"),
          "a look before a step doesn't look for an update")
    swap = block(slots, "static void ReplaceTree(string dir, string from, string to, Action then) {")
    check(ordered(swap, "SafeCopy(from, part);", "CheckClosed(dir);", "Directory.Move(to, old);") and swap.count("CheckClosed(dir);") == 1,
          "a seed's swap doesn't look right before its first step, or can stop in the middle")
    check("if (UpdateState.Unfinished(dir)) {" in block(src, "class RandoSeedForm : Form {"), "a new seed's window writes its settings there")
    play = block(src, "void OnPlay(bool masterQuest) {")
    check(ordered(play, stop, "BackupMade()", "Recovered()", "SaveSlots.PlaySeed(dir, AskSeed,", "RunRandomizer);", "if (!start) return;", "RunCosmetics()",
                  "if (StopForUpdate()) return;   // (and once more", "Process.Start"),
          "Play changes a seed, or starts the game, after a question or a tool without looking again")
    flow = block(slots, "public static bool PlaySeed(string dir, Func<string, string, string, string> asking, Action<string> tell, Func<string> tool) {")
    check(ordered(flow, "string answer = asking(what, words, name);\n            CheckClosed(dir);", "SeedOwn(dir, name)",
                  "CheckClosed(dir);\n        string problem = tool();\n        CheckClosed(dir);", "SeedIn(dir, name)", "SeedKeep(dir, name)") and
          flow.count("asking(") == 1, "Play's steps with a seed go on after a question or the tool without looking again")
    choose = block(src, "void OnChoose() {")
    check(ordered(choose, stop, "ShowDialog(this)", "if (StopForUpdate()) return;   // (it can stay open long)", "SetPlayMode("),
          "Choose game and save changes what is played after its window without looking again")
    # (one look online at a time: none during a download, and an older one's answer is left out)
    looking = block(src, "void CheckUpdate() {")
    check(ordered(looking, "if (fetching) return;", "int mine = ++looks;", "BeginInvoke(", "if (mine != looks || fetching) return;"),
          "a look can begin during a download, or an older one's answer can replace a newer one's")
    fetch = block(src, "void StartRebuild() {")
    check(ordered(fetch, "if (fetching) return;", "fetching = true;", "new Thread(", "fetching = false;") and
          ordered(button, "fetching = true;", "InstallPatch(", "fetching = false;"), "a download doesn't keep other looks and downloads away")
    check("UpdateState.ReadyVersion(have, builders)" in looking and "string[] builders = Builders();" in looking and
          "UpdateState.Ready(tag, Builders())" in fetch and "all.AddRange(UpdateState.Fetched(FetchedRoot()));" in block(src, "string[] Builders() {"),
          "a builder that was downloaded for another version isn't found")
    state = block(src, "public static class UpdateState {")
    check('if (d.EndsWith(".part", StringComparison.OrdinalIgnoreCase)) continue;' in block(state, "public static string[] Fetched(string root) {"),
          "a builder that was only partly unpacked is taken for a whole one, every time")
    check("if (v.Contains(\"-\") && !have.Contains(\"-\")) continue;" in block(state, "public static string ReadyVersion(string have, params string[] builders) {"),
          "a test's builder on the PC can be taken for a release's")
    unfinished = flow[flow.find("        if (SeedBad(dir)) {\n"):]
    check(unfinished[:unfinished.find("\n        }\n")].endswith("return false;") and
          ordered(flow, "        if (SeedBad(dir)) {\n", "if (problem == null) return Keeping(name, ask, delegate { SeedKeep(dir, name, chosen); });") and
          "catch {" not in flow and "catch { }" not in play[:play.index("if (StopForUpdate()) return;   // (and once more")] and
          "SeedWhole(LiveFind(dir)).Length == 0" in slots[slots.index("public static bool SeedBad(string dir)"):].split("\n")[0] and
          "if (!none && !SeedOk(mod, lines)) return;" in block(slots, "public static void SeedKeep(string dir, string name, bool chosen = false) {"),
          "an unfinished seed can be played or kept, and its items moved by the next Play")
    for form in ("PlayChoiceForm(", "SaveSlotsForm(", "SaveCopiesForm("):
        ways = [n for n in src.split("new " + form)[1:]]
        check(len(ways) == {"PlayChoiceForm(": 2, "SaveSlotsForm(": 1, "SaveCopiesForm(": 1}[form], "another way to open %s) than the ones looked at" % form)
    shown = block(src, "protected override void OnShown(EventArgs e) {\n        if (!UpdateState.Unfinished(dir)) {")
    check(ordered(shown, "if (!UpdateState.Unfinished(dir)) {", "if (!BackupMade()) { Close(); return; }", "if (!Recovered()) {", "SaveSlots.SeedKeep(dir, had);", "SaveEnv();",
                  "\n        }\n        base.OnShown(e);") and src.count("SaveSlots.SeedKeep(") == 1 and "SeedKeep" not in block(src, "public LauncherForm(string dir) {"),
          "the launcher keeps a seed or writes a setting as it starts, where an update was cut short or before there is a backup")
    check("if (UpdatesOn || UpdateState.Unfinished(dir)) widgets.Add(updateButton);" in src and
          "if (!widgets.Contains(updateButton)) widgets.Add(updateButton);" in block(src, "bool StopForUpdate() {"),
          "with update checks off there is no button to finish it with")
    patch = block(src, "string InstallPatch(string url, string tag, long size) {")
    check(ordered(patch, "if (UpdateState.Unfinished(dir)) throw", "File.Move(cur, prev)") and "File.Move" not in patch[:patch.find("if (UpdateState.Unfinished(dir)) throw")],
          "a graphics update is put in a folder that got the mark while it was downloaded")
    for name, before in (("void OnPlay(bool masterQuest) {", "SaveSlots.PlaySeed("), ("void OnBench() {", "StartBench()"),
                         ("void StartBench() {", "Directory.Delete")):
        body = block(src, name)
        check(ordered(body, stop, before) and body.index(stop) < 120, "%s doesn't stop first in a folder whose update was cut short" % name)
    look = block(src, "void CheckUpdate() {")
    check("bool unfinished = UpdateState.Unfinished(dir);" in look and "string have = unfinished ? Fork.Version : Installed();" in look,
          "the check doesn't look for the mark, or compares with a graphics update's version")
    check("if (!unfinished && (tag.Length == 0 || tag == have || Older(tag, have))) status = \"current\";" in look,
          "a launcher of the newest version says it is up to date with the mark there")
    check("if (!unfinished && manifest != null && dll != null)" in look, "a small graphics update is offered with the mark there")
    check(ordered(look, "if (unfinished) {",
                  "bool can = zip != null || UpdateState.Ready(tag, builders) != null;",
                  "target = UpdateState.Target(online, tag, can, have, UpdateState.ReadyVersion(have, builders));"),
          "a release with no builder to download, and none of it on the PC, can be chosen to finish with")
    check(ordered(look, "} catch { status = \"offline\"; }", "if (unfinished) {", "UpdateState.Target(", "BeginInvoke("),
          "what finishes it isn't decided after the look online, also when that fails")
    check(ordered(button, "updateButton.Text != Finish", "if (GameRunning())", "patchDll != null && UpdateState.Unfinished(dir)", "InstallPatch("),
          "the button doesn't take Finish update, or puts a graphics update in a folder that got the mark since")
    start = block(src, "void StartRebuild() {")
    check(ordered(start, '".hookshot_exefs"', "UpdateState.Ready(tag, Builders())",
                  "if (ready != null) { RunBuilder(ready, tag); return; }", "builderZip == null", "File.Exists(builder)"),
          "a builder that is ready isn't used before anything is downloaded")
    # (the builder that made the folder is another version's once Ready() has passed it by: it would build that version's game.
    #  Seen by reading in Windows, 2026-11-30: Finish update in a folder made by v0.1.10's builder would have started that one)
    older = start[max(start.find("if (builderZip == null) {"), 0):]
    older = older[:max(older.find("\n        }\n"), 0)]
    check("File.Exists(builder)" not in start[:max(start.find("if (builderZip == null) {"), 0)] and
          "if (builder.Length > 0 && File.Exists(builder) && !UpdateState.Unfinished(dir)) { RunBuilder(builder, tag); return; }" in older and
          older.rstrip().endswith("OpenUrl(Fork.Page); return;"),
          "an older builder is started where the new one can be downloaded, or to finish an update cut short")
    # (the seed tool works for about a minute at Play. Windows called the launcher's window "not responding" all that time, and a
    #  player may close such a window by force (seen in Windows, 2026-11-30: 51 of 55 looks). It answers Windows now, and
    #  nothing in it can be pressed or closed meanwhile)
    at_play = block(src, 'string RunAtPlay(string name, string mod, bool on, string log, string args = "--if-changed", string waitLine = null) {')
    check("StandardOutput.ReadToEnd()" not in at_play and
          ordered(at_play, "Enabled = false; atPlay = true;", "p.BeginOutputReadLine();", "p.BeginErrorReadLine();",
                  "while (!p.WaitForExit(50)) {", "Application.DoEvents();", "p.WaitForExit();", "lock (output) said = output.ToString();",
                  "finally { busyLine = null; atPlay = false; Enabled = enabledBefore; Cursor = Cursors.Default; }"),
          "the launcher's window doesn't answer Windows while the seed tool works, or can be used meanwhile")
    check("FormClosing += (s, e) => { if (atPlay) e.Cancel = true; };" in block(src, "public LauncherForm(string dir) {"),
          "the launcher's window can be closed while the seed tool works")
    keeping = block(slots, "static bool Keeping(string name, Func<string, string, string> ask, Action act) {")
    check(ordered(keeping, "the seed may still be being made", "choose Retry", "the drive may be full"),
          "a seed that can't be copied because it is still being made is only called a full drive")


def main():
    failed = []
    source(failed)
    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    ran = os.name == "nt" and csc.is_file() and not failed
    if ran:
        with tempfile.TemporaryDirectory() as tmp:
            exe, folder, script = Path(tmp) / "launcher_test.exe", Path(tmp) / "a game é", Path(tmp) / "run.ps1"
            folder.mkdir()
            built = subprocess.run([str(csc), "/nologo", "/target:winexe", "/out:" + str(exe), "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                                    "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", "/r:Microsoft.VisualBasic.dll",
                                    "/r:System.Core.dll", str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs")],
                                   capture_output=True, text=True)
            if built.returncode:
                raise SystemExit("FAIL: the launcher does not compile:\n" + built.stdout + built.stderr)
            script.write_text(SCRIPT, encoding="utf-8-sig")
            done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(exe), str(folder)],
                                  capture_output=True, text=True)
            if done.returncode:
                raise SystemExit("FAIL: UpdateState could not be run:\n" + done.stdout + done.stderr)
            got = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
        failed += ["%s is %r, not %r" % (k, got.get(k), v) for k, v in WANT.items() if got.get(k) != v]
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("launcher, an update cut short: %d checks failed" % len(failed))
    print("PASS: the launcher and an update cut short" + ("" if ran else " (the source only: no .NET Framework compiler here)"))


if __name__ == "__main__":
    main()
