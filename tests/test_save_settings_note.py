"""Choosing a save that has a seed of its own says that the settings shown are now that seed's (the owner, 2026-12-04).

A randomizer save keeps its own seed and that seed's settings: choosing it puts both in (SaveSlots.Select). The owner had
their settings on Save 3, chose Save 1, which had an older seed of its own, and found "all the chosen settings changed
back to default" with no word of why: they were Save 1's seed's settings, the newer options off because that seed was
made before them. Nothing was lost (the settings they had are kept with Save 3), but nothing said so.

SaveSlots.SettingsNote is what the launcher now tells the player after such a change: which save's settings are shown,
where the ones they had are kept, and how to play that save with others. Nothing to say (null) for the other games'
saves, for a save with no seed of its own (the settings stay), and when the settings are the same (a setting not
named is 0, and the seed's number and the randomizer's switch don't count).

On Windows the launcher is compiled as launcher/build.ps1 does and the function is run; elsewhere the source is read.

    python -I -B tests/test_save_settings_note.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r'''
$ErrorActionPreference = "Stop"
[Reflection.Assembly]::LoadFile($args[0]) | Out-Null
function Note($folder, $was, $now, $has, $before, $after) {
    $n = [SaveSlots]::SettingsNote($folder, $was, $now, $has, [string[]]$before, [string[]]$after)
    if ($n -eq $null) { "none" } else { $n -replace "`r?`n", " " }
}
$mine = @("rando_on=1", "rando_seed=1004", "rando_chests=3", "rando_pots=1", "rando_triforce_hunt=1")
$old = @("rando_on=1", "rando_seed=411324983", "rando_chests=3")
Write-Output ("changed=" + (Note "save_rando" "Save 3" "Save 1" $true $mine $old))
Write-Output ("noseed=" + (Note "save_rando" "Save 3" "Save 5" $false $mine $mine))
Write-Output ("normal=" + (Note "save" "Save 3" "Save 1" $true $mine $old))
Write-Output ("same=" + (Note "save_rando" "Save 3" "Save 1" $true $mine @("rando_seed=7", "rando_chests=3", "rando_pots=1", "rando_triforce_hunt=1", "rando_keys=0")))
Write-Output ("itself=" + (Note "save_rando" "Save 1" "save 1" $true $mine $old))
'''


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8-sig")
    check("public static string SettingsNote(" in src and "SaveSlots.SelectSaying(" in src,
          "the launcher has no SettingsNote: choosing a save with a seed of its own changes every setting shown without a word")
    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    if os.name != "nt" or not csc.is_file():
        print("PASS: a change of save says whose settings are shown (the source only: no .NET Framework compiler here)")
        return
    with tempfile.TemporaryDirectory() as tmp:
        exe, script = Path(tmp) / "launcher_test.exe", Path(tmp) / "run.ps1"
        built = subprocess.run([str(csc), "/nologo", "/target:winexe", "/out:" + str(exe), "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                                "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", "/r:Microsoft.VisualBasic.dll", "/r:System.Core.dll",
                                str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs")], capture_output=True, text=True)
        check(built.returncode == 0, "the launcher does not compile:\n" + built.stdout + built.stderr)
        script.write_text(SCRIPT, encoding="utf-8")
        ran = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(exe)], capture_output=True, text=True)
        check(ran.returncode == 0, "SettingsNote could not be run:\n" + ran.stdout + ran.stderr)
        got = dict(line.split("=", 1) for line in ran.stdout.splitlines() if "=" in line)
    said = got["changed"]
    check('"Save 1"' in said and '"Save 3"' in said and "seed of its own" in said and "New seed" in said, "a save with other settings: %r" % said)
    check(got["noseed"] == "none", "a save with no seed of its own keeps the settings shown: nothing to say, but: %r" % got["noseed"])
    check(got["normal"] == "none", "the normal game's saves have no seed: %r" % got["normal"])
    check(got["same"] == "none", "the same settings (a setting not named is 0; the seed's number does not count): %r" % got["same"])
    check(got["itself"] == "none", "the save already played: %r" % got["itself"])
    print("PASS: a change of save says whose settings are shown, and where the ones before are kept")


if __name__ == "__main__":
    main()
