"""The Windows download leaves out what a player should never run: tools/rando/install.ps1, an old way to put the fork on a Mako
game folder. Nothing starts it; it downloads and builds code from an old address without checking it (the owner, 2026-12-01:
"leave out install.ps1"). Linux's package leaves it out too (tests/test_willow_package.py).

scripts/release_parts.py package, run on a made-up publish folder with the checkout's own tracked files.

python -I -B tests/test_release_left_out.py
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LeftOut(unittest.TestCase):
    def test_the_package_has_the_randomizer_and_not_the_old_installer(self):
        if not (ROOT / ".git").exists():
            self.skipTest("the package is made of git's tracked files")
        with tempfile.TemporaryDirectory(prefix="hookshot-leftout-") as tmp:
            tmp = Path(tmp)
            (tmp / "publish").mkdir()
            (tmp / "publish" / "HookshotBuilder.exe").write_bytes(b"builder")
            (tmp / "setup.exe").write_bytes(b"setup")
            r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "scripts" / "release_parts.py"), "package", str(tmp / "out"),
                                "--publish", str(tmp / "publish"), "--setup", str(tmp / "setup.exe")],
                               cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            rando = tmp / "out" / "tools" / "tools" / "rando"
            self.assertTrue((rando / "rando_seed.py").is_file(), r.stdout[-600:])
            self.assertTrue((ROOT / "tools" / "rando" / "install.ps1").is_file(), "it is still in the source")
            self.assertEqual([], sorted(p.name for p in (tmp / "out").rglob("install.ps1")))


if __name__ == "__main__":
    unittest.main()
