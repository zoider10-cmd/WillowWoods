"""The launcher's saves to play (launcher/Launcher.cs: SaveSlots, the Save button).

The game has one save folder a game and its load menu lists six saves and no more. A save of the launcher is that
whole folder under a name: the one played is in the game's folder, the others wait in user\\save_slots. The source is
read on every platform: the button is on the page for the game the Randomizer setting names and on Master Quest's
page, and a change is refused while the game runs. On Windows the launcher's source is compiled with the .NET
Framework's own compiler, as launcher/build.ps1 does, and SaveSlots is run on a made-up game folder:

- with nothing made yet there are ten saves, "Save 1" to "Save 10"; the first is the saves the player had and the
  others are empty slots without a name ("Slot 3:  empty"), named when first played: nothing is moved or written;
- a new save is empty, and choosing it moves the saves played out to their name, whole, and leaves the game's folder
  empty (a new game); choosing the first again brings its saves back and takes the other's out;
- each game's saves are apart (the normal game's, the randomizer's, Master Quest's);
- the randomizer's record of the checks collected goes with its save;
- a seed written again is told from one whose items, doors or bosses moved (ItemsMoved, bug 166), and Either age's
  items and tunics are another seed only where doors or bosses are shuffled (bug 165). builder/linux/willow_play.py has
  the same rules (tests/test_willow_play.py);
- a name is not used twice, the save played is not deleted, a save can be renamed, played or waiting, and one deleted
  is gone with what it held.

No game data.

    python -I -B tests/test_save_slots.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


SCRIPT = r'''
$ErrorActionPreference = "Stop"
[Reflection.Assembly]::LoadFile($args[0]) | Out-Null
$dir = $args[1]
function Say($what, $value) { Write-Output ("{0}={1}" -f $what, $value) }
function Slot($folder, $text) {
    $p = Join-Path $dir ("user\" + $folder + "\0001\slot_00")
    New-Item -ItemType Directory -Force $p | Out-Null
    Set-Content -Path (Join-Path $p "progress.sav") -Value $text -NoNewline
}
function Read($folder) {
    $p = Join-Path $dir ("user\" + $folder + "\0001\slot_00\progress.sav")
    if (Test-Path $p) { Get-Content -Raw $p } else { "none" }
}
function Names($folder) { (([SaveSlots]::Names($dir, $folder)) -join ",") + "|" + [SaveSlots]::Current($dir, $folder) }
Slot "save" "normal"
Slot "save_rando" "one"
New-Item -ItemType Directory -Force (Join-Path $dir "rando") | Out-Null
Set-Content -Path (Join-Path $dir "rando\collected.txt") -Value "record one" -NoNewline
Say "first" (Names "save_rando")
Say "untouched" ((Test-Path (Join-Path $dir "user\save_slots")) -eq $false)
Say "emptyfirst" ([SaveSlots]::IsEmpty($dir, "save_rando", "Save 1"))
Say "emptythird" ([SaveSlots]::IsEmpty($dir, "save_rando", "Save 3"))
Say "shown" (([SaveSlots]::Shown("Save 3", $true)) + "|" + ([SaveSlots]::Shown("Save 3", $false)) + "|" + ([SaveSlots]::Shown("Zelda", $true)))
Say "unnamed" ("" + [SaveSlots]::Unnamed("Save 12") + [SaveSlots]::Unnamed("Save one") + [SaveSlots]::Unnamed("My Save 3"))
Say "sameagain" ([SaveSlots]::Select($dir, "save_rando", "Save 1"))
Say "new" ([SaveSlots]::Add($dir, "save_rando", "Second run"))
Say "twice" ([SaveSlots]::Add($dir, "save_rando", "second RUN"))
Say "listed" (Names "save_rando")
Say "stillone" (Read "save_rando")
Say "select" ([SaveSlots]::Select($dir, "save_rando", "Second run"))
Say "empty" (Read "save_rando")
Say "waiting" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Save 1\0001\slot_00\progress.sav"))
Say "recordout" ((Test-Path (Join-Path $dir "rando\collected.txt")) -eq $false)
Say "playing" (Names "save_rando")
Slot "save_rando" "two"
Set-Content -Path (Join-Path $dir "rando\collected.txt") -Value "record two" -NoNewline
Say "deleteplayed" ([SaveSlots]::Delete($dir, "save_rando", "Second run"))
Say "back" ([SaveSlots]::Select($dir, "save_rando", "Save 1"))
Say "backnow" (Read "save_rando")
Say "recordback" (Get-Content -Raw (Join-Path $dir "rando\collected.txt"))
Say "otherwaits" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Second run\0001\slot_00\progress.sav"))
Say "gone" ([SaveSlots]::Select($dir, "save_rando", "nothing"))
Say "outside" ([SaveSlots]::Select($dir, "save_rando", "..\..\save"))
Say "normal" (Read "save")
Say "normalnames" (Names "save")
Say "mqnames" (Names "save_mq")
Say "rename" ([SaveSlots]::Rename($dir, "save_rando", "Second run", "Hard seed"))
Say "renamed" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Hard seed\0001\slot_00\progress.sav"))
Say "renameplayed" ([SaveSlots]::Rename($dir, "save_rando", "Save 1", "Main"))
Say "renametaken" ([SaveSlots]::Rename($dir, "save_rando", "Main", "hard seed"))
Say "names2" (Names "save_rando")
Say "again" ([SaveSlots]::Select($dir, "save_rando", "Hard seed"))
Say "againnow" (Read "save_rando")
Say "againrecord" (Get-Content -Raw (Join-Path $dir "rando\collected.txt"))
Say "back2" ([SaveSlots]::Select($dir, "save_rando", "Main"))
Say "delete" ([SaveSlots]::Delete($dir, "save_rando", "Hard seed"))
Say "names3" (Names "save_rando")
Say "deleted" ((Test-Path (Join-Path $dir "user\save_slots\save_rando\Hard seed")) -eq $false)
Say "end" (Read "save_rando")
# (a copy of a save: of the one played, and of one waiting; the two go their own ways)
Set-Content -Path (Join-Path $dir "rando\collected.txt") -Value "record main" -NoNewline
Say "copyempty" ([SaveSlots]::Copy($dir, "save_rando", "Save 3", "Of nothing"))
Say "copytaken" ([SaveSlots]::Copy($dir, "save_rando", "Main", "save 2"))
Say "copy" ([SaveSlots]::Copy($dir, "save_rando", "Main", "Main copy"))
Say "copied" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Main copy\0001\slot_00\progress.sav"))
Say "copyrecord" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Main copy.collected.txt"))
Say "copynames" (Names "save_rando")
Say "copyplayed" (Read "save_rando")
Say "copywaiting" ([SaveSlots]::Copy($dir, "save_rando", "Main copy", "Third"))
Say "copiedwaiting" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Third\0001\slot_00\progress.sav"))
# (the name's box left empty: one more slot without a name, and "<the save> copy", then "<the save> copy 2")
Say "newname" ([SaveSlots]::NewName($dir, "save_rando"))
Say "blanknew" ([SaveSlots]::Add($dir, "save_rando", " .. "))
Say "blankcopy" ([SaveSlots]::Copy($dir, "save_rando", "Main", " . "))
Say "blankcopied" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Main copy 2\0001\slot_00\progress.sav"))
Say "blanknames" (Names "save_rando")
# (one of the ten slots deleted is that slot, empty, again; a save made beyond them is gone from the list)
Say "slotof" ("" + [SaveSlots]::SlotOf($dir, "save_rando", "Save 4") + [SaveSlots]::SlotOf($dir, "save_rando", "Main") + [SaveSlots]::SlotOf($dir, "save_rando", "Main copy"))
Say "slotrename" ([SaveSlots]::Rename($dir, "save_rando", "Save 4", "Zelda"))
Say "slotkept" ([SaveSlots]::SlotOf($dir, "save_rando", "Zelda"))
Say "slotplay" ([SaveSlots]::Select($dir, "save_rando", "Zelda"))
Slot "save_rando" "zelda"
Say "slotleave" ([SaveSlots]::Select($dir, "save_rando", "Main"))
Say "slotheld" (Get-Content -Raw (Join-Path $dir "user\save_slots\save_rando\Zelda\0001\slot_00\progress.sav"))
Say "slotdelete" ([SaveSlots]::Delete($dir, "save_rando", "Zelda"))
Say "slotgone" ((Test-Path (Join-Path $dir "user\save_slots\save_rando\Zelda")) -eq $false)
Say "slotnames" (Names "save_rando")
Say "slotagain" ("" + [SaveSlots]::SlotOf($dir, "save_rando", "Save 4") + [SaveSlots]::IsEmpty($dir, "save_rando", "Save 4"))
Say "customdelete" ([SaveSlots]::Delete($dir, "save_rando", "Third"))
Say "customnames" (Names "save_rando")
# (the randomizer's seed of a save: its settings and the seed's files go out with it and come back with it; a save
#  without one takes the seed there is; a copy is played on its save's seed)
function Seed($n, $text) {
    Set-Content -Path (Join-Path $dir "hookshot_options.ini") -Value ("vsync=1`r`nrando_on=1`r`nrando_seed=" + $n + "`r`nrando_chests=3`r`noptions_version=2")
    New-Item -ItemType Directory -Force (Join-Path $dir "mods\rando-seed\romfs") | Out-Null
    Set-Content -Path (Join-Path $dir "mods\rando-seed\romfs\map.txt") -Value $text -NoNewline
    Set-Content -Path (Join-Path $dir "mods\rando-seed\rando_manifest.txt") -Value "romfs/map.txt"
    Set-Content -Path (Join-Path $dir "mods\rando-seed\rando_stamp.txt") -Value ("placement 51 seed " + $n + " chests 3") -NoNewline
}
function SeedNow() { ((Get-Content (Join-Path $dir "hookshot_options.ini")) -join ";") + "|" + (Get-Content -Raw (Join-Path $dir "mods\rando-seed\romfs\map.txt")) }
Seed 111 "first seed"
[SaveSlots]::SeedKeep($dir, "Main")
Say "tagmain" (([SaveSlots]::SeedTag($dir, "Main")).Replace([string][char]0xB7, "+"))
# (seen in play: a new seed made for the next save while this one is still the one in the game is not this one's)
Seed 222 "second seed"
Say "seeddiffers" ([SaveSlots]::SeedDiffers($dir, "Main"))
Say "seedto" ([SaveSlots]::Select($dir, "save_rando", "Save 5"))
Say "seedtaken" (SeedNow)
[SaveSlots]::SeedKeep($dir, "Save 5")
Say "tagfive" (([SaveSlots]::SeedTag($dir, "Save 5")).Replace([string][char]0xB7, "+"))
Say "tagnone" ([SaveSlots]::SeedTag($dir, "Save 6"))
Say "seedback" ([SaveSlots]::Select($dir, "save_rando", "Main"))
Say "seedsame" ([SaveSlots]::SeedDiffers($dir, "Main"))
Say "seedfirst" (SeedNow)
Say "seedcopy" ([SaveSlots]::Copy($dir, "save_rando", "Main", "Main on its seed"))
Say "seedagain" ([SaveSlots]::Select($dir, "save_rando", "Save 5"))
Say "seedsecond" (SeedNow)
Say "seedcopied" ([SaveSlots]::Select($dir, "save_rando", "Main on its seed"))
Say "seedofcopy" (SeedNow)
Say "seedhome" ([SaveSlots]::Select($dir, "save_rando", "Main"))
# (a file of the chosen save's seed is held by another program: nothing moves, and the seed there is as it was)
$held = [IO.File]::Open((Join-Path $dir "user\save_slots\seeds\Save 5\romfs\map.txt"), "Open", "Read", "None")
Say "heldselect" (([SaveSlots]::Select($dir, "save_rando", "Save 5")).Length -gt 0)
$held.Close()
Say "heldmark" ([string]($null -eq [SaveSlots]::Stopped($dir)))
# (nor when the list of saves can't be written, at the very end; a marker left there stops every change)
$list = Join-Path $dir "user\save_slots\save_rando.txt"
$held = [IO.File]::Open($list, "Open", "Read", "Read")
Say "heldlist" (([SaveSlots]::Select($dir, "save_rando", "Save 5")).Length -gt 0)
$held.Close()
Say "heldlistnow" ([SaveSlots]::Current($dir, "save_rando") + "|" + (SeedNow) + "|" + ($null -eq [SaveSlots]::Stopped($dir)))
$mark = Join-Path $dir "user\willow_switching.txt"
[IO.File]::WriteAllText($mark, "from=Main")
Say "marked" (([SaveSlots]::Select($dir, "save_rando", "Save 5")) -eq [SaveSlots]::Stopped($dir))
Remove-Item $mark
Say "heldnow" ([SaveSlots]::Current($dir, "save_rando") + "|" + (SeedNow))
# (nor is the kept one lost when the seed there can't be copied)
Seed 333 "third seed"
$held = [IO.File]::Open((Join-Path $dir "mods\rando-seed\romfs\map.txt"), "Open", "Read", "None")
$threw = "kept"
try { [SaveSlots]::SeedKeep($dir, "Main") } catch { $threw = "threw" }
$held.Close()
function Kept() { ((Get-Content (Join-Path $dir "user\save_slots\seeds\Main.txt")) -join ";") + "|" + (Get-Content -Raw (Join-Path $dir "user\save_slots\seeds\Main\romfs\map.txt")) }
Say "heldkeep" ($threw + "|" + (Kept))
# (nor is an unfinished seed kept)
Remove-Item (Join-Path $dir "mods\rando-seed\rando_stamp.txt")
[SaveSlots]::SeedKeep($dir, "Main")
Say "halfkeep" (Kept)
[SaveSlots]::SeedIn($dir, "Main")
Say "heldhome" (SeedNow)
Say "heldleft" (@(Get-ChildItem -Recurse $dir | Where-Object { $_.Name -match "\.(new|old|part|was)$" }).Count)
Say "seednormal" ((Test-Path (Join-Path $dir "user\save_slots\seeds\Save 1.txt")) -eq $false)
# (a new seed set for a save: one that waits has it kept for its Play; the one in the game has it set at once)
$new = New-Object 'System.Collections.Generic.List[string]'
$new.Add("rando_chests=1"); $new.Add("rando_seed=777"); $new.Add("rando_on=0"); $new.Add("vsync=9")
Say "seedsetwaiting" ([SaveSlots]::SeedSet($dir, "Save 7", $new))
Say "seedsetkept" ((Get-Content (Join-Path $dir "user\save_slots\seeds\Save 7.txt")) -join ";")
Say "seedsetlive" ((Get-Content (Join-Path $dir "hookshot_options.ini")) -join ";")
Say "seedsetnow" ([SaveSlots]::SeedSet($dir, "Main", $new))
Say "seedsetini" ((Get-Content (Join-Path $dir "hookshot_options.ini")) -join ";")
Say "seedsetmod" ((Test-Path (Join-Path $dir "mods\rando-seed")) -eq $false)
Say "seedof" (([SaveSlots]::SeedOf($dir, "Save 7")) -join ";")
# (a save for a new game: the first that holds nothing and has no seed of its own)
Say "free" ([SaveSlots]::Free($dir, "save_rando"))
# (a save moved in its list)
Say "moveup" ([SaveSlots]::Move($dir, "save_rando", "Save 3", -1))
Say "movednames" (Names "save_rando")
Say "movedown" ([SaveSlots]::Move($dir, "save_rando", "Save 3", 1))
Say "movetop" ([SaveSlots]::Move($dir, "save_rando", "Main", -5))
Say "movegone" ([SaveSlots]::Move($dir, "save_rando", "nothing", 1))
# (bug 166: the seed written again against the one kept for the save, on a folder of its own. ItemsMoved)
$dir = Join-Path $args[1] "moved"
$kept = Join-Path $dir "user\save_slots\seeds\Run"
$mod = Join-Path $dir "mods\rando-seed"
New-Item -ItemType Directory -Force $kept, $mod | Out-Null
function Put($folder, $name, $text) {
    $p = Join-Path $folder $name
    if ($text -eq $null) { if (Test-Path $p) { Remove-Item $p } } else { [IO.File]::WriteAllText($p, $text) }
}
function Moved($what, $checks, $doors, $bosses) {
    Put $mod "checks.txt" $checks; Put $mod "entrances.txt" $doors; Put $mod "boss_doors.txt" $bosses
    Say $what ([SaveSlots]::ItemsMoved($dir, "Run"))
}
$c = "# the checks`nForest|Chest|F|CA|1 2 3|-|00000000000000aa|Bow|1 2 4`nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut`nMarket|Shelf 1|M|CA|7 8 9|BM|-|Bomb`n"
$d = "Forest|Fire|The Forest|The Fire`n"
$b = "Gohma|Dodongo|a|b`n"
Moved "m_nothingkept" $c $d $b
Put $kept "checks.txt" $c; Put $kept "entrances.txt" $d; Put $kept "boss_doors.txt" $b
Moved "m_same" $c $d $b
Moved "m_crlf" $c.Replace("`n", "`r`n") $d.Replace("`n", "`r`n") $b.Replace("`n", "`r`n")
Moved "m_names" $c.Replace("Chest", "Big chest").Replace("Shelf 1", "The first shelf").Replace("|-|0", "|ZL|0") "Forest|Fire|Another word|For it`n" $b
Moved "m_onemore" ($c + "New|Check|N|CA|1 1 1|-|00000000000000cc|Boomerang`n") $d $b
Moved "m_item" $c.Replace("aa|Bow", "aa|Nut") $d $b
Moved "m_shelfitem" $c.Replace("-|Bomb", "-|Bow") $d $b
Moved "m_door" $c $d.Replace("|Fire|", "|Water|") $b
Moved "m_nodoors" $c $null $b
Moved "m_boss" $c $d $b.Replace("|Dodongo|", "|Barinade|")
Moved "m_nobosses" $c $d $null
Moved "m_nochecks" $null $d $b
Moved "m_underhalf" "# the checks`nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut`n" $d $b
Put $kept "boss_doors.txt" $null
Moved "m_bossesnow" $c $d $b
# (bug 167: the seed tool's end. Failed, or moved something: the kept seed and its settings are back, whole; else nothing is done)
function Ended($what, $failed, $checks) {
    Put $kept "checks.txt" $c; Put $kept "entrances.txt" $d; Put $kept "boss_doors.txt" $b
    Put $kept "rando_manifest.txt" "checks.txt`nentrances.txt`n"; Put $kept "rando_stamp.txt" "placement 51 seed 5 chests 3`n"
    [IO.File]::WriteAllText($kept + ".txt", "rando_seed=5`r`nrando_fast_push=1`r`n")
    [IO.File]::WriteAllText((Join-Path $dir "hookshot_options.ini"), "vsync=1`r`nrando_on=1`r`nrando_seed=5`r`nrando_fast_push=0`r`n")
    Put $mod "checks.txt" $checks; Put $mod "entrances.txt" $d; Put $mod "boss_doors.txt" $b; Put $mod "extra.txt" "left"
    $back = [SaveSlots]::SeedPutBack($dir, "Run", $failed)
    $list = Join-Path $mod "checks.txt"
    $whole = (Test-Path $list) -and ([IO.File]::ReadAllText($list) -ceq $c)
    $keeps = ([IO.File]::ReadAllText((Join-Path $kept "checks.txt")) -ceq $c) -and -not (Test-Path (Join-Path $kept "extra.txt"))
    Say $what ("" + $back + "|" + $whole + "|" + (Test-Path (Join-Path $mod "extra.txt")) + "|" + $keeps + "|" + ((Get-Content (Join-Path $dir "hookshot_options.ini")) -join ";"))
}
Ended "e_fine" $false $c
Ended "e_moved" $false $c.Replace("aa|Bow", "aa|Nut")
Ended "e_failedwhole" $true $c
Ended "e_failedhalf" $true "# the checks`nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut`n"
Ended "e_failednone" $true $null
# (a copy that isn't whole, or is another number's, never replaces the seed there is; nor is one kept over it)
foreach ($bad in "half", "empty", "number") {
    Ended "e_again" $true $null
    Put $mod "checks.txt" "the seed there is"
    if ($bad -eq "half") { Remove-Item (Join-Path $kept "entrances.txt") }
    if ($bad -eq "empty") { Put $kept "entrances.txt" "" }
    if ($bad -eq "number") { Put $kept "rando_stamp.txt" "placement 51 seed 9 chests 3`n" }
    Say ("e_" + $bad) ("" + [SaveSlots]::SeedPutBack($dir, "Run", $true) + "|" + [IO.File]::ReadAllText((Join-Path $mod "checks.txt")))
}
# (the files a stopped change left under their old name come back)
Ended "e_again" $true $null
Move-Item $kept ($kept + ".old")
Say "e_old" ("" + [SaveSlots]::SeedPutBack($dir, "Run", $true) + "|" + (Test-Path ($kept + ".old")))
# (the copy that isn't whole gets its files from the seed there is, only when that is surely the same one; its settings stay)
function Repair($stamp, $checks) {
    Ended "e_again" $true $null
    Remove-Item (Join-Path $kept "entrances.txt")
    Put $mod "checks.txt" $checks; Put $mod "entrances.txt" $d; Put $mod "boss_doors.txt" $b
    Put $mod "rando_manifest.txt" "checks.txt`nentrances.txt`n"; Put $mod "rando_stamp.txt" ($stamp + "`n")
    "" + [SaveSlots]::SeedRepair($dir, "Run") + "|" + (Test-Path (Join-Path $kept "entrances.txt")) + "|" + ((Get-Content ($kept + ".txt")) -join ";")
}
Say "r_same" (Repair "placement 51 seed 5 chests 0 keys 0" $c)
Say "r_number" (Repair "placement 51 seed 6 chests 0 keys 0" $c)
Say "r_chests" (Repair "placement 51 seed 5 chests 3 keys 0" $c)
Say "r_keys" (Repair "placement 51 seed 5 chests 0 keys 2" $c)
Say "r_items" (Repair "placement 51 seed 5 chests 0 keys 0" $c.Replace("aa|Bow", "aa|Nut"))
# (a seed that is gone is at risk, but not with Chests off)
Remove-Item -Recurse $mod
[IO.File]::WriteAllText((Join-Path $dir "hookshot_options.ini"), "rando_on=1`r`nrando_seed=5`r`nrando_chests=3`r`n")
Remove-Item (Join-Path $kept "rando_stamp.txt")
$gone = "" + [SaveSlots]::SeedAtRisk($dir, "Run")
[IO.File]::WriteAllText((Join-Path $dir "hookshot_options.ini"), "rando_on=1`r`nrando_seed=5`r`nrando_chests=0`r`n")
Say "r_gone" ($gone + "|" + [SaveSlots]::SeedAtRisk($dir, "Run"))
New-Item -ItemType Directory -Force $mod | Out-Null
Put $kept "checks.txt" $c
Remove-Item (Join-Path $kept "checks.txt")
Say "e_nolist" ([SaveSlots]::SeedPutBack($dir, "Run", $true))
# (bug 165: what of Either age's counts as another seed, with each of the door settings on one side or both)
function Differs($was, $now) {
    [IO.File]::WriteAllText($kept + ".txt", "rando_seed=5`r`n" + $was.Replace(";", "`r`n"))
    [IO.File]::WriteAllText((Join-Path $dir "hookshot_options.ini"), "rando_on=1`r`nrando_seed=5`r`n" + $now.Replace(";", "`r`n"))
    [string][SaveSlots]::SeedDiffers($dir, "Run")
}
foreach ($key in "items", "tunics") {
    $k = "rando_ageless_" + $key
    Say ("a_" + $key) (Differs ($k + "=0") ($k + "=1"))
    foreach ($door in "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle") {
        Say ("a_" + $key + "_" + $door) ((Differs ($k + "=0;" + $door + "=1") ($k + "=1;" + $door + "=1")) + (Differs ($k + "=1;" + $door + "=1") ($door + "=1")))
    }
}
Say "a_swords" ((Differs "rando_ageless=0" "rando_ageless=1") + (Differs "rando_ageless=0;rando_entrances=3" "rando_ageless=1;rando_entrances=3"))
Say "a_old" ((Differs "rando_ageless=2" "rando_ageless=1") + (Differs "rando_ageless=2;rando_entrances=3" "rando_ageless=1;rando_entrances=3") + (Differs "rando_ageless=0;rando_boss_shuffle=1" "rando_ageless=2;rando_boss_shuffle=1"))
Say "a_push" (Differs "rando_fast_push=0;rando_entrances=3" "rando_fast_push=1;rando_entrances=3")
$dir = $args[1]
Say "copyleft" ((Test-Path (Join-Path $dir "user\save_slots\save_rando\Third.part")) -or (Test-Path (Join-Path $dir "user\save_slots\save_rando\Main copy.part")))
'''


def main():
    src = (ROOT / "launcher" / "Launcher.cs").read_text(encoding="utf-8")
    # (the save played is named under the left panel's second button; the row's own Save button said the same and is gone)
    check('return PlayChoiceForm.Modes[PlayMode()] + "  ·  " + save + (tag.Length > 0 ? "  ·  seed " + tag : "");' in src and
          'string save = SaveSlots.Current(dir, SaveFolder()), tag = PlayMode() == 1 ? SaveSlots.SeedTag(dir, save) : "";' in src and
          "new SaveSlotsForm(dir, saveFolder)" in src and "Saves = SaveFolder," not in src,
          "the launcher does not name the save played under its second button, or the row's Save button is back")
    # (Master Quest's page had a button for its saves; Mako 4.1 has no such page: its saves are chosen in the window of
    #  the left panel's second button, as the others are)
    check('"save_mq"' in src and "PlayChoiceForm" in src, "Master Quest's saves are no longer chosen in the window of the second button")
    check('public const string First = "Save 1";' in src and 'return Path.Combine(dir, "user", Folder, saveFolder);' in src and
          'public const string Folder = "save_slots";' in src, "the saves that wait are not kept under the game folder's user folder, apart for each game")
    check('if (list.SelectedIndex < 0 || (string)list.SelectedItem == current || Running()) return;' in src and
          'if (Same(current, names[at])) return "That is the save being played. Choose another first.";' in src,
          "another save is chosen while the game runs, or the save played can be deleted")
    # (seen in play: the Save button lay where the Recommended tab's Apply button is, and a press on it applied the settings.
    #  Since Mako 4.0 the whole row is left out on the Recommended tab, which has Test my PC and Apply in its place;
    #  since Mako 4.1 the row is gone from every page: its buttons are on More > Files & help)
    check('Text = "Apply these", Style = Btn.Kind.Primary, R = new RectangleF(cx + 312, 612, cw - 312, 42), Page = 0,' in src and
          'HideOn2 = 0,' not in src and 'new[] { "Save copies", "Kept copies of your saves' in src and
          "bool visible = (w.Page < 0 && w.HideOn != PageNow && w.HideOn2 != PageNow) || w.Page == PageNow;" in src,
          "the Save button and the Recommended tab's Apply button are in one place again")
    # (Continue plays the game and the save played last; the button under it opens the window to choose them, then plays)
    check('playButton = new Btn { Text = "CONTINUE", Style = Btn.Kind.Play,' in src and "void OnPlay() { OnPlay(mqMode); }" in src and
          'new ChoiceBtn { Text = "CHOOSE GAME AND SAVE",' in src and "Click = OnChoose," in src,
          "the left panel has no Continue button for the game played last, or no button to choose the game and the save")
    check("SetPlayMode(f.Mode);" in src and "string error = SaveSlots.Select(dir, SaveFolder(), f.Save);" in src and
          src.index("SetPlayMode(f.Mode);") < src.index("string error = SaveSlots.Select(dir, SaveFolder(), f.Save);") and
          'if (mode != 2 && settings.ContainsKey("rando_on")) settings["rando_on"].Set(mode == 1 ? 1 : 0, true);' in src and
          "ModeStrip" not in src,
          "the game and the save chosen are not made the ones Continue plays before the game starts, or the randomizer's choice is not the Randomizer setting")
    check("AskAtPlay" not in src and "PlaySaveForm" not in src, "the question at Play, tried and left, is still there")
    # (bugs 166 and 167: the kept seed is put back before anything is asked, so No leaves nothing half written; and a seed
    #  the tool failed on is never kept as a save's)
    play = src.replace("\r\n", "\n")
    play = play[play.index("void OnPlay(bool masterQuest) {"):]
    play = play[:play.index("\n    }\n")]
    steps = ("string problem = RunRandomizer();", "back = own && SaveSlots.SeedPutBack(dir, played, problem != null);",
             'if (!Anyway(lost ? "Your items have moved" : "The randomizer seed could not be made", problem', "else if (rando && !KeepSeed(played)) return;",
             "if (!RunCosmetics()) return;")
    at = [play.find(s) for s in steps]
    select = src.replace("\r\n", "\n")
    select = select[select.index("public static string Select("):]
    select = select[:select.index("\n    }\n")]
    order = [select.find(s) for s in ("has saves waiting already", "return NotFinished(current);", "SeedKeep(dir, current);", "!SeedRepair(dir, current)", "marked = true;", "File.WriteAllLines(Switching(dir),",
                                      "MoveFolder(game, outTo, undo);", "undo.Add(delegate {   // (settings", "undo.Add(delegate { RemoveTree(mod); });",
                                      "SeedIn(dir, names[at]);", "undo.Add(delegate {   // (as it was;", "Write(dir, saveFolder, names[at], names);",
                                      "File.Delete(Switching(dir));", "UndoAll(undo)")]
    check(-1 not in order and order == sorted(order) and "catch { }" not in select[:order[12]],
          "a save moves before its seed is kept and the other's is there, or an error on the way isn't told: %r" % order)
    check(-1 not in at and at == sorted(at) and play.count("SaveSlots.SeedKeep(") == 0 and play.count("KeepSeed(played)") == 2 and
          "if (lost && !KeepSeed(played)) return;" in play and "SaveSlots.SeedRepair(dir, played);" in play[:play.index("SaveSlots.SeedIn(dir, played);")],
          "Play asks about a failed seed tool before it puts the save's kept seed back, or keeps a seed the tool failed on (bug 167): %r" % at)
    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    if os.name != "nt" or not csc.is_file():
        print("PASS: the launcher's saves to play (the source only: no .NET Framework compiler here)")
        return
    with tempfile.TemporaryDirectory() as tmp:
        exe, game, script = Path(tmp) / "launcher_test.exe", Path(tmp) / "game", Path(tmp) / "run.ps1"
        game.mkdir()
        built = subprocess.run([str(csc), "/nologo", "/target:winexe", "/out:" + str(exe), "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                                "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", "/r:Microsoft.VisualBasic.dll", "/r:System.Core.dll",
                                str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs")],   # (Mako 4.1: the Mods tab's file)
                               capture_output=True, text=True)
        check(built.returncode == 0, "the launcher does not compile:\n" + built.stdout + built.stderr)
        script.write_text(SCRIPT, encoding="utf-8")
        ran = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(exe), str(game)],
                             capture_output=True, text=True)
        check(ran.returncode == 0, "the saves to play could not be run:\n" + ran.stdout + ran.stderr)
        got = dict(line.split("=", 1) for line in ran.stdout.splitlines() if "=" in line)
    check(got["first"] == "Save 1,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10|Save 1" and got["untouched"] == "True" and got["sameagain"] == "",
          "with nothing made yet there are not ten saves with the first the saves the player had, or something is moved: %r" % got)
    check(got["emptyfirst"] == "False" and got["emptythird"] == "True" and got["shown"] == "Slot 3:  empty|Save 3|Zelda   (empty)" and
          got["unnamed"] == "TrueFalseFalse", "an empty slot is not told from one with saves, or is not shown as a slot without a name: %r" % got)
    check("if (!SaveNameForm.Ask(this, dir, saveFolder, ref n)) return;" in src and
          "if (!SaveNameForm.Ask(this, dir, SaveCopies.Folders[Mode], ref Save)) return;" in src and
          "if (!SaveSlots.Unnamed(name) || !SaveSlots.IsEmpty(dir, saveFolder, name)) return true;" in src and
          "public const int Defaults = 10;" in src,
          "an empty slot is played without being named first, or there are not ten to begin with")
    check(got["new"] == "" and got["twice"] != "" and got["listed"] == "Save 1,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10,Second run|Save 1" and got["stillone"] == "one",
          "a new save is not listed after the first, a name is used twice, or making one changes the saves played: %r" % got)
    check(got["select"] == "" and got["empty"] == "none" and got["waiting"] == "one" and got["playing"] == "Save 1,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10,Second run|Second run",
          "choosing a new save does not move the saves played out, whole, and leave a new game: %r" % got)
    check(got["recordout"] == "True" and got["recordback"] == "record one" and got["againrecord"] == "record two",
          "the randomizer's record of the checks collected does not go with its save: %r" % got)
    check(got["deleteplayed"] != "", "the save being played was deleted")
    check(got["back"] == "" and got["backnow"] == "one" and got["otherwaits"] == "two",
          "choosing the first save again does not bring its saves back and take the other's out: %r" % got)
    check(got["gone"] != "" and got["outside"] != "", "a save that is not there, or a path out of the saves, was chosen")
    check(got["normal"] == "normal" and got["normalnames"] == "Save 1,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10|Save 1" and got["mqnames"] == "Save 1,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10|Save 1",
          "the normal game's saves, or Master Quest's, are not apart from the randomizer's: %r" % got)
    check(got["rename"] == "" and got["renamed"] == "two" and got["renameplayed"] == "" and got["renametaken"] != "" and
          got["names2"] == "Main,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10,Hard seed|Main", "a save is not renamed, played or waiting, or takes another's name: %r" % got)
    check(got["again"] == "" and got["againnow"] == "two" and got["back2"] == "", "a renamed save is not played with its own saves: %r" % got)
    check(got["delete"] == "" and got["names3"] == "Main,Save 2,Save 3,Save 4,Save 5,Save 6,Save 7,Save 8,Save 9,Save 10|Main" and got["deleted"] == "True" and got["end"] == "one",
          "a deleted save is not gone with what it held, or the save played was touched: %r" % got)
    check(got["copyempty"] != "" and got["copytaken"] != "", "a copy of an empty save, or under a name there is already, was made: %r" % got)
    check(got["newname"] == "Save 11" and got["blanknew"] == "" and got["blankcopy"] == "" and got["blankcopied"] == "one" and
          "Main,Main copy 2,Main copy," in got["blanknames"] and got["blanknames"].endswith(",Save 11|Main"),
          "with no name given a new save is not one more slot, or a copy is not named after its save: %r" % got)
    check(got["copy"] == "" and got["copied"] == "one" and got["copyrecord"] == "record main" and got["copyplayed"] == "one" and
          got["copynames"].startswith("Main,Main copy,Save 2,") and got["copynames"].endswith("|Main"),
          "a copy of the save played is not that save, whole, with its record, listed after it, or the save played is touched: %r" % got)
    check(got["slotof"] == "410" and got["slotrename"] == "" and got["slotkept"] == "4" and got["slotplay"] == "" and got["slotleave"] == "" and
          got["slotheld"] == "zelda", "a slot does not keep its number under a new name, or is not played under it: %r" % got)
    check(got["slotdelete"] == "" and got["slotgone"] == "True" and ",Save 3,Save 4,Save 5," in got["slotnames"] and "Zelda" not in got["slotnames"] and
          got["slotagain"] == "4True", "one of the ten slots, deleted, is not that slot, empty and without a name, again: %r" % got)
    check(got["customdelete"] == "" and "Third" not in got["customnames"], "a save made beyond the ten, deleted, is still in the list: %r" % got)
    flat = src.replace("\r\n", "\n")
    choose = flat[flat.index("class PlayChoiceForm"):]
    choose = choose[:choose.index("\n}\n")]
    ask = '"Saves", MessageBoxButtons.OKCancel, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.OK) return;'
    check("delete.Click += (o, e) => OnDelete();" in choose and ask in choose and
          choose.index(ask) < choose.index("string moved = SaveSlots.Select(dir, folder, next);") < choose.index("string error = SaveSlots.Delete(dir, folder, n);"),
          "the window to choose has no Delete button, or it does not ask first, or deletes the save played before another takes over")
    # (2026-11-18: the save played can be deleted there too, another taking over; and "Use this save" picks one unplayed)
    check("delete.Enabled = n != null && !(empty.Contains(n)" in choose and "if (moved != null) {" in choose and "Fill(n); return; }" in choose,
          "the window to choose cannot delete the save played, or deletes it when another could not take over")
    check('Style(use, "Use this save",' in choose and "use.Click += (o, e) => OnUse();" in choose and
          "use.Enabled = n != null && n != current;" in choose and "string error = SaveSlots.Select(dir, folder, n);" in choose,
          "the window to choose has no Use this save, or it does not make the chosen save the one played")
    # (2026-11-17, the owner: the button that makes a save the one played is named for what it does, and the save played
    #  can be deleted, another made the one played first; a Select that fails deletes nothing)
    flat = src.replace("\r\n", "\n")
    check('Style(play, "Use this save",' in flat and '"Play this save"' not in flat and
          "delete.Enabled = n != null && (n != current || list.Items.Count > 1);" in flat and
          "string moved = SaveSlots.Select(dir, saveFolder, next);" in flat and
          "if (moved != null) { Say(moved, MessageBoxIcon.Warning); Fill(n); return; }" in flat and
          flat.index("string moved = SaveSlots.Select(dir, saveFolder, next);") < flat.index("string error = SaveSlots.Delete(dir, saveFolder, n);"),
          "the save played cannot be deleted, is deleted before another is chosen, or the button still says Play")
    first, second = "vsync=1;rando_on=1;rando_seed=111;rando_chests=3;options_version=2|first seed", "vsync=1;rando_on=1;rando_seed=222;rando_chests=3;options_version=2|second seed"
    check(got["seedto"] == "" and got["seedtaken"] == second and got["seeddiffers"] == "True" and got["seedsame"] == "False",
          "a save without a seed of its own does not take the seed there is, or a seed changed since a save's Play is not told: %r" % got["seedtaken"])
    check(got["tagmain"] != "" and got["tagfive"] != "" and got["tagmain"] != got["tagfive"] and got["tagmain"].count(" + ") == 2 and got["tagnone"] == "",
          "two seeds do not have two tags of three words, or a save without a seed has one: %r %r" % (got["tagmain"], got["tagfive"]))
    main = "rando_seed=111;rando_chests=3|first seed"
    check(all(got["e_" + bad] == "False|the seed there is" for bad in ("half", "empty", "number")) and got["e_old"] == "True|False",
          "a kept copy that isn't whole replaces the seed there is, or one under its old name is lost: %r" % [got["e_" + n] for n in ("half", "empty", "number", "old")])
    lines = "rando_seed=5;rando_fast_push=1"
    check(got["r_same"] == "True|True|" + lines and all(got["r_" + n] == "False|False|" + lines for n in ("number", "chests", "keys", "items")) and
          got["r_gone"] == "True|False", "a kept copy is repaired with another seed, or not with its own, or a seed that is gone isn't at risk: %r" %
          [got["r_" + n] for n in ("same", "number", "chests", "keys", "items", "gone")])
    check(got["heldselect"] == "True" and got["heldnow"] == "Main|" + first, "a seed that can't be copied moves a save or a seed: %r" % got["heldnow"])
    check(got["heldmark"] == "True" and got["heldlist"] == "True" and got["heldlistnow"] == "Main|" + first + "|True" and got["marked"] == "True",
          "a change of save that fails isn't all undone, or one cut short stops nothing: %r" % got["heldlistnow"])
    check(got["heldkeep"] == "threw|" + main, "a seed that can't be kept costs the one kept before, or isn't told: %r" % got["heldkeep"])
    check(got["halfkeep"] == main and got["heldhome"] == first and got["heldleft"] == "0",
          "an unfinished seed is kept, or something is left over: %r %r %r" % (got["halfkeep"], got["heldhome"], got["heldleft"]))
    check("SaveSlots.SeedKeep(dir, played);" in src and "SaveSlots.SeedDiffers(dir, played)" in src,
          "a save's seed is not kept at its Play, or the seed there is when another save is chosen is taken for its own")
    check(got["seedback"] == "" and got["seedfirst"] == first and got["seedagain"] == "" and got["seedsecond"] == second,
          "two of the randomizer's saves made on two seeds are not each played on its own: %r %r" % (got["seedfirst"], got["seedsecond"]))
    check(got["seedcopy"] == "" and got["seedcopied"] == "" and got["seedofcopy"] == first and got["seedhome"] == "" and got["seednormal"] == "True",
          "a copy is not played on its save's seed: %r" % got["seedofcopy"])
    check("LoadAll();   // (a randomizer's save chosen brings its own seed and settings: SaveSlots.Select)" in src,
          "the launcher does not read the settings again after a save is chosen")
    check(got["seedsetwaiting"] == "" and got["seedsetkept"] == "rando_chests=1;rando_seed=777" and "rando_seed=777" not in got["seedsetlive"] and
          got["seedof"] == "rando_chests=1;rando_seed=777",
          "a new seed for a save that waits is not kept for its Play (its settings and number, nothing else), or is set at once: %r" % got)
    check(got["seedsetnow"] == "" and "vsync=1;rando_on=1;rando_chests=1;rando_seed=777;options_version=2" == got["seedsetini"] and got["seedsetmod"] == "True",
          "a new seed for the save in the game is not set at once, the switch or another setting is touched, or the old seed's files stay: %r" % got["seedsetini"])
    check(got["free"] == "Save 2" and 'string made = SaveSlots.Free(dir, SaveCopies.Folders[Mode]);' in src and
          '"Create a new save", "Use this save")' in src and '" is empty. A name for the new game:", name, "Start")) {' in src,
          "a new seed on a save with progress does not offer a new save (the first empty one without a seed), or an empty slot's name is not offered as its own: %r" % got["free"])
    check(got["moveup"] == "" and ",Save 3,Save 2," in got["movednames"] and got["movedown"] == "" and got["movetop"] == "" and got["movegone"] != "",
          "a save is not moved in its list: %r" % got["movednames"])
    check("seed.Click += (o, e) => OnSeed();" in src and "up.Click += (o, e) => OnMove(-1);" in src and
          'lines.Add("rando_seed=" + LauncherForm.NewSeed());' in src and "LoadAll(); Invalidate();   // (a new seed made in the window" in src,
          "the window to choose has no New seed button or no way to move a save, or the launcher does not read the settings after it")
    check(got["copywaiting"] == "" and got["copiedwaiting"] == "one" and got["copyleft"] == "False",
          "a copy of a save that waits is not made, or a half-made folder is left: %r" % got)
    same = ("m_nothingkept", "m_same", "m_crlf", "m_names", "m_onemore")
    moved = ("m_item", "m_shelfitem", "m_door", "m_nodoors", "m_boss", "m_nobosses", "m_nochecks", "m_underhalf", "m_bossesnow")
    wrong = [k for k in same if got[k] != "False"] + [k for k in moved if got[k] != "True"]
    check(not wrong, "a seed written again in place is taken for one that moved, or the other way round: %r" % wrong)
    wrong = {k: got[k] for k in got if k.startswith(("a_items_", "a_tunics_")) and got[k] != "TrueTrue"}
    check(not wrong and sum(k.startswith(("a_items_", "a_tunics_")) for k in got) == 6,
          "Either age's items or tunics changed where doors or bosses are shuffled is not another seed: %r" % wrong)
    check(got["a_items"] == got["a_tunics"] == "False" and got["a_swords"] == "FalseFalse" and got["a_old"] == "FalseTrueTrue" and
          got["a_push"] == "False", "a setting that moves no item is another seed, or the old 2 of Either age's is not: %r" % got)
    back = "True|True|False|True|vsync=1;rando_on=1;rando_seed=5;rando_fast_push=1"
    wrong = {k: got[k] for k in ("e_moved", "e_failedwhole", "e_failedhalf", "e_failednone") if got[k] != back}
    check(not wrong, "after the seed tool failed or moved something, the save's kept seed and settings are not back, whole: %r" % wrong)
    check(got["e_fine"] == "False|True|True|True|vsync=1;rando_on=1;rando_seed=5;rando_fast_push=0" and got["e_nolist"] == "False",
          "a seed written again in place is put back, or one with no list kept is: %r %r" % (got["e_fine"], got["e_nolist"]))
    check("copy.Click += (o, e) => OnCopy();" in src and "SaveSlots.Copy(dir, SaveCopies.Folders[Mode], (string)list.SelectedItem, to);" in src and
          "SaveSlots.Copy(dir, saveFolder, from, to);" in src, "the windows have no button to copy a save")
    # (seen in play: Start with no name typed did nothing. The slot keeps its name then; and the window to choose has Rename)
    check("if (f.Value.Length == 0) return true;" in src and "rename.Click += (o, e) => OnRename();" in src and
          "if (!SaveRename.Ask(this, dir, SaveCopies.Folders[Mode], from, out to)) return;" in src and
          "if (!SaveRename.Ask(this, dir, saveFolder, from, out to)) return;" in src,
          "an empty slot is not played under the name it has when none is typed, or the window to choose cannot rename a save")
    print("PASS: the launcher's saves to play")


if __name__ == "__main__":
    main()
