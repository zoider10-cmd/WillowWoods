"""The update tracks (release, release candidate, nightly): which track a version is on and the version order, the same in
the setup (builder/setup/setup.c, compiled here from its own text) and the Linux updater (builder/linux/linux_update.py).
Updater.cs has the same rules and is checked by the Windows CI build.

The game's own update check (host/hos_update.c) is this fork's (Willow Woods): it has no tracks, asks for Willow Woods' newest
release and offers it only when its numbers are newer than the folder's (not_newer, compiled here from its own text)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RUN_ALL_ARGS = ["--cc", "gcc"]

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "builder" / "linux"))
import linux_update  # noqa: E402

CC = "gcc"

# (version, track)
TRACKS = [
    ("v2.0.7", "release"), ("v2.1.0", "release"),
    ("v2.1.0-rc.1", "rc"), ("v2.1.0-rc.12", "rc"),
    ("v2.1.0-rc.1-3-g1a2b3c4", "nightly"), ("v2.1.0-rc.1-0-g1a2b3c4", "nightly"), ("v2.0.14-12-gabcdef01", "nightly"),
    ("v2.0.5-3-g1a2b3c4-dirty", "nightly"),
]
# (the game's update check, not_newer: newer, older by their numbers; a version with more numbers after the same ones is newer)
GAME_ORDER = [
    ("v0.1.14", "v0.1.13"), ("v0.1.10", "v0.1.9"), ("v0.2", "v0.1.14"), ("v1.0.0", "v0.9.9"), ("v0.1.1", "v0.1"),
    ("mako-3.5-mq-test", "mako-3.4.1"),
]
# newer, older (semver: a release candidate before its release, rc.N by number)
ORDER = [
    ("v2.1.0-rc.2", "v2.1.0-rc.1"), ("v2.1.0-rc.10", "v2.1.0-rc.9"), ("v2.1.0", "v2.1.0-rc.2"), ("v2.1.0-rc.1", "v2.0.14"),
    ("v2.0.10", "v2.0.9"), ("v3.0.0-rc.1", "v2.9.9"),
]

# (the rolling releases, nightly and rc, and the parts releases are not versions: every track's list leaves them out)
LIST = """[{"tag_name":"nightly","draft":false},{"tag_name":"rc","draft":false,"prerelease":true},
{"tag_name":"v2.1.0-rc.2","draft":false},{"tag_name":"linux-parts"},
{"tag_name":"v2.1.0-rc.10","draft":false},{"tag_name":"v2.0.14","draft":false},{"tag_name":"v2.1.0-rc.9"}]"""

FIXTURE = r"""
#include <stdio.h>
/* GAME */
/* SETUP */
int main(int argc, char **argv) {
    if (argc == 3 && argv[1][0] == 'n') return printf("%d\n", nightly_tag(argv[2])), 0;
    if (argc == 4 && argv[1][0] == 'g') return printf("%d\n", not_newer(argv[2], argv[3])), 0;
    return 2;
}
"""


def game_part(source):
    start = source.index("static int not_newer(")
    return source[start:source.index("\n}\n", start) + 3]


def setup_part(source):
    start = source.index("static int nightly_tag(")
    return source[start:source.index("\n}\n", start) + 3]


class Tracks(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="hookshot-tracks-")
        folder = Path(cls.tmp.name)
        code = FIXTURE.replace("/* GAME */", "#include <ctype.h>\n#include <stdlib.h>\n#include <string.h>\n" +
                               game_part((ROOT / "host/hos_update.c").read_text(encoding="utf-8")))
        code = code.replace("/* SETUP */", setup_part((ROOT / "builder/setup/setup.c").read_text(encoding="utf-8")))
        (folder / "t.c").write_text(code, encoding="utf-8")
        cls.exe = str(folder / "t")
        subprocess.run([CC, "-std=c11", "-Wall", "-Wextra", "-Werror", str(folder / "t.c"), "-o", cls.exe], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def c(self, *args):
        return subprocess.run([self.exe, *args], capture_output=True, text=True, check=True).stdout.split()

    def test_the_track_of_a_version(self):
        for version, track in TRACKS + [("nightly", "release"), ("rc", "release"), ("dev", "release")]:
            self.assertEqual(linux_update.track_of(version), track, version)
            self.assertEqual(self.c("n", version), ["1" if track == "nightly" else "0"], version)

    def test_semver_order(self):
        for newer, older in ORDER:
            self.assertGreater(linux_update.release_key(newer), linux_update.release_key(older), (newer, older))

    def test_the_game_offers_only_a_newer_release(self):
        for newer, older in GAME_ORDER:
            self.assertEqual(self.c("g", newer, older), ["0"], (newer, older))   # (newer: offered)
            self.assertEqual(self.c("g", older, newer), ["1"], (older, newer))   # (older: never offered)
            self.assertEqual(self.c("g", newer, newer), ["1"], newer)
        self.assertEqual(self.c("g", "nightly", "v0.1.14"), ["0"])   # (no numbers: not ruled out by them)

    def test_the_newest_release_candidate_or_release(self):
        self.assertIsNone(linux_update.release_key("rc"))
        self.assertEqual(linux_update.newest_release(["rc", "nightly"]), None)
        get = lambda url: LIST.encode() if url == linux_update.RELEASES_API else b"{}"   # noqa: E731
        self.assertEqual(linux_update.latest_tag(get, "rc"), "v2.1.0-rc.10")
        # (its version's release ships: the release is the newest)
        released = LIST.replace("v2.0.14", "v2.1.0")
        self.assertEqual(linux_update.latest_tag(lambda url: released.encode(), "rc"), "v2.1.0")

    def test_each_track_asks_its_own_release(self):
        asked = []

        def get(url):
            asked.append(url)
            if url == linux_update.RELEASES_API:
                raise OSError("rate limited")
            if url == linux_update.LATEST_API:
                return b'{"tag_name": "v2.0.14"}'
            if url.endswith("/releases/download/nightly/hookshot-linux.txt"):
                return ("tag v2.1.0-rc.1-3-g1a2b3c4\npart %s 10 usr/share/hookshot https://example.invalid/a.zip\nfile x\n"
                        % ("a" * 64)).encode()
            raise OSError(url)
        self.assertEqual(linux_update.latest_tag(get), "v2.0.14")
        self.assertEqual(asked, [linux_update.LATEST_API])   # (a release: as before, the latest release only)
        self.assertEqual(linux_update.latest_tag(get, "rc"), "v2.0.14")   # (no API answer: the latest release)
        self.assertEqual(linux_update.latest_tag(get, "nightly"), "v2.1.0-rc.1-3-g1a2b3c4")
        self.assertEqual(linux_update.list_url("v2.1.0-rc.1-3-g1a2b3c4"),
                         "https://github.com/NotRexed/Hookshot/releases/download/nightly/hookshot-linux.txt")
        self.assertEqual(linux_update.list_url("v2.1.0-rc.2"),
                         "https://github.com/NotRexed/Hookshot/releases/download/v2.1.0-rc.2/hookshot-linux.txt")
        self.assertEqual(linux_update.list_url(None), linux_update.LATEST_LIST)

    def test_what_each_track_updates_to(self):
        target = linux_update.update_target
        # a release candidate is never taken back to an older release, and is offered the next one and its release
        self.assertEqual(target("v2.0.14", "v2.1.0-rc.1"), "v2.1.0-rc.1")
        self.assertEqual(target("v2.1.0-rc.2", "v2.1.0-rc.1"), "v2.1.0-rc.2")
        self.assertEqual(target("v2.1.0", "v2.1.0-rc.2"), "v2.1.0")
        # a nightly takes the nightly's build whenever it is another one
        self.assertEqual(target("v2.1.0-rc.1-5-gbbbbbbb", "v2.1.0-rc.1-3-gaaaaaaa"), "v2.1.0-rc.1-5-gbbbbbbb")
        # a switch of track takes its newest, an older version too
        self.assertEqual(target("v2.0.14", "v2.1.0-rc.1", switch=True), "v2.0.14")
        self.assertEqual(target("v2.0.14", "v2.1.0-rc.1-3-gaaaaaaa", switch=True), "v2.0.14")
        self.assertEqual(linux_update.choose_mode(None, "v2.1.0-rc.1", "v2.0.14", False, False), "build")
        self.assertEqual(linux_update.choose_mode(None, "v2.1.0-rc.1", "v2.0.14", False, False, True), "update-builder")
        self.assertEqual(linux_update.choose_mode("v2.1.0-rc.1", "v2.1.0-rc.1", "v2.1.0-rc.2", False, True), "update-game")

    def test_the_game_asks_willow_woods_and_skips_what_is_not_newer(self):
        source = (ROOT / "host/hos_update.c").read_text(encoding="utf-8")
        # (Windows and Linux: the same release, a skipped one, or one not newer than the folder's is offered nothing)
        self.assertEqual(source.count("!strcmp(tag, have) || !strcmp(tag, skipped) || not_newer(tag, have)"), 2)
        self.assertIn('#define UPDATE_PATH L"/repos/zoider10-cmd/WillowWoods/releases?per_page=1"', source)


if __name__ == "__main__":
    if "--cc" in sys.argv:
        i = sys.argv.index("--cc")
        CC = sys.argv[i + 1]
        del sys.argv[i:i + 2]
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    unittest.main()
