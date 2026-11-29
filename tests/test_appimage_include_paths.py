"""Every third-party header a Linux build includes by its name alone is in the AppImage, and so is every third_party folder
nx2/build.py gives the compiler. test_appimage_source_headers.py follows the includes written as paths; these are found
through the build's -I folders. 2026-11-28: the first whole build from Willow Woods' AppImage stopped at host/posix/
gdi_posix.c, 'stb_truetype.h' file not found: appimage.sh left third_party/stb out, and no dry run compiles anything.

    python -I -B tests/test_appimage_include_paths.py
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_SKIP = {"windows": "the AppImage is made on Linux"}
INCLUDE = re.compile(r'^\s*#\s*include\s*["<]([^">\n]+)[">]', re.MULTILINE)
# (third_party folders of Windows builds alone: SDL2.dll and SDL3.dll, and XeSS, which Intel doesn't publish for Linux)
WINDOWS = {"sdl2", "xess"}


def parts(name):
    return Path(name).parts[1]


@unittest.skipUnless(sys.platform.startswith("linux"), "the AppImage is made on Linux")
class IncludePaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="hookshot-appimage-includes-")
        cls.addClassCleanup(temp.cleanup)
        cls.tools = Path(temp.name)
        script = (ROOT / "scripts/linux/appimage.sh").read_text(encoding="utf-8")
        part = script[script.index("# ---- the tools (the sources"):script.index("# ---- what it starts with")]
        subprocess.run(["bash", "-u", "-c", part], cwd=ROOT, env=dict(os.environ, T=str(cls.tools), VERSION="test"),
                       capture_output=True, text=True)

    def test_the_headers_included_by_name(self):
        headers = [p.relative_to(ROOT).as_posix() for p in (ROOT / "third_party").rglob("*")
                   if p.suffix in (".h", ".hpp", ".inc") and p.is_file() and parts(p.relative_to(ROOT)) not in WINDOWS]
        missing, seen = {}, 0
        for top in ("host", "gpu/vk"):
            for source in sorted((self.tools / top).rglob("*")):
                if source.suffix not in (".c", ".cpp", ".h", ".hpp"):
                    continue
                for name in INCLUDE.findall(source.read_text(encoding="utf-8", errors="replace")):
                    if name.startswith(".") or (source.parent / name).is_file():
                        continue
                    found = [h for h in headers if h.endswith("/" + name)]
                    seen += bool(found)
                    if found and not any((self.tools / h).is_file() for h in found):
                        missing[name] = source.relative_to(self.tools).as_posix()
        self.assertGreater(seen, 5, "the includes were not found")
        self.assertEqual({}, missing, "a header the AppImage lacks: what includes it")

    def test_the_folders_the_build_names(self):
        build = (ROOT / "nx2/build.py").read_text(encoding="utf-8")
        named = set(re.findall(r'"third_party", "(\w[\w-]*)"', build)) - WINDOWS - {"suyu"}   # (suyu: gpu/third_party's)
        self.assertIn("imgui", named)
        self.assertEqual([], sorted(n for n in named if not (self.tools / "third_party" / n).is_dir()))


if __name__ == "__main__":
    unittest.main()
