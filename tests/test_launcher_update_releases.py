"""The launcher's update check (launcher/Launcher.cs: LauncherForm.NewestRelease, read by CheckUpdate) offers the newest
full release, never a test release (a pre-release or a draft).

Before this it took the first release in GitHub's list, whatever it was: a test version published as a pre-release on
GitHub was offered to every player's launcher as their update. Willow Woods' releases up to v0.1.5 were pre-releases;
since v0.1.6 they are full releases, so a pre-release is now a test (found in the v0.1.14 release check, 2026-12-05).

The answers are made here in GitHub's own order of fields (tag_name, ..., draft, ..., prerelease, ..., assets,
tarball_url). On Windows the launcher is compiled with the .NET Framework's own compiler (as launcher/build.ps1 does)
with a small program that asks NewestRelease about them. Elsewhere it is skipped.

python -I -B tests/test_launcher_update_releases.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_SKIP = {"linux": "the .NET Framework's compiler (the Linux menu has its own check: test_willow_update.py)"}

PROGRAM = r'''
using System;
using System.IO;
using System.Text.RegularExpressions;
static class ReleasesCheck {
    static int bad;
    static int Main(string[] a) {
        foreach (string file in Directory.GetFiles(a[0], "*.json")) {
            string want = File.ReadAllText(Path.ChangeExtension(file, ".want")).Trim();
            string got = LauncherForm.NewestRelease(File.ReadAllText(file));
            var m = Regex.Match(got, "\"tag_name\"\\s*:\\s*\"([^\"]+)\"");
            string tag = m.Success ? m.Groups[1].Value : "";
            // (and its own assets alone: what CheckUpdate downloads)
            bool own = want.Length == 0 || (got.Contains("/" + want + "/WillowWoodsBuilder.zip") && Regex.Matches(got, "browser_download_url").Count == 1);
            if (tag == want && own) Console.WriteLine("RIGHT " + Path.GetFileName(file));
            else { Console.WriteLine("WRONG " + Path.GetFileName(file) + ": took '" + tag + "', wanted '" + want + "'"); bad++; }
        }
        Console.WriteLine(bad == 0 ? "ALL RIGHT" : "WRONG");
        return bad == 0 ? 0 : 1;
    }
}
'''


def release(tag, prerelease=False, draft=False):
    """One release as GitHub's API lists it, its fields in GitHub's order"""
    return {"url": "https://api.github.com/repos/zoider10-cmd/WillowWoods/releases/1", "id": 1, "tag_name": tag,
            "target_commitish": "main", "name": tag, "draft": draft, "immutable": False, "prerelease": prerelease,
            "created_at": "2026-12-05T00:00:00Z",
            "assets": [{"name": "WillowWoodsBuilder.zip", "size": 1000,
                        "browser_download_url": "https://github.com/zoider10-cmd/WillowWoods/releases/download/%s/WillowWoodsBuilder.zip" % tag}],
            "tarball_url": "https://api.github.com/repos/zoider10-cmd/WillowWoods/tarball/" + tag, "body": "notes"}


CASES = {
    "full_first": ([release("v0.1.14"), release("v0.1.13")], "v0.1.14"),
    "test_release_first": ([release("v0.1.15-test", prerelease=True), release("v0.1.14"), release("v0.1.13")], "v0.1.14"),
    "two_test_releases_first": ([release("v0.1.16-rc.1", prerelease=True), release("v0.1.15-rc.2", prerelease=True),
                                 release("v0.1.14")], "v0.1.14"),
    "a_draft_first": ([release("v0.1.15", draft=True), release("v0.1.14")], "v0.1.14"),
    "only_test_releases": ([release("v0.1.15-test", prerelease=True)], ""),
    "no_releases": ([], ""),
}


def main():
    csc = Path(os.environ.get("WINDIR", "")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    if os.name != "nt" or not csc.is_file():
        print("SKIP: no .NET Framework compiler here")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        prog, exe = tmp / "ReleasesCheck.cs", tmp / "ReleasesCheck.exe"
        prog.write_text(PROGRAM, encoding="utf-8")
        built = subprocess.run([str(csc), "/nologo", "/target:exe", "/main:ReleasesCheck", "/out:" + str(exe), "/r:System.Windows.Forms.dll",
                                "/r:System.Drawing.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                                "/r:Microsoft.VisualBasic.dll", "/r:System.Core.dll",
                                str(ROOT / "launcher" / "Launcher.cs"), str(ROOT / "launcher" / "Mods.cs"), str(prog)],
                               capture_output=True, text=True)
        if built.returncode != 0:
            print("FAIL: the check doesn't compile with the launcher:\n%s%s" % (built.stdout, built.stderr))
            return 1
        answers = tmp / "answers"
        answers.mkdir()
        for name, (releases, want) in CASES.items():
            (answers / (name + ".json")).write_text(json.dumps(releases, indent=2), encoding="utf-8")
            (answers / (name + ".want")).write_text(want, encoding="utf-8")
        ran = subprocess.run([str(exe), str(answers)], capture_output=True, text=True)
        print(ran.stdout.strip())
        if ran.returncode != 0 or "ALL RIGHT" not in ran.stdout:
            print("FAIL: the update check offers a test release (a pre-release or a draft) " + ran.stderr)
            return 1
    print("PASS: the update check offers the newest full release, never a test release")
    return 0


if __name__ == "__main__":
    sys.exit(main())
