"""Game-free: a mod's code patch that takes away a place the randomizer changes stops the build (nx2/oot_patches.py report).

A mod's ExeFS (code) patches are written into the game's code before it is translated (nx2/exefs_patches.py, from Longshot
3653c9c5), and the randomizer's changes (oot_patches.py) are made to the translated code by finding their places in it. A
patch that rewrote one of those functions left the change undone with only a warning in the build's log: a game whose
randomizer half works. With patches in the lift (OOT_EXEFS_PATCHES set, as make_game.py sets it only for code or data
patches) a warning stops the build and names the clash; without them a warning stays a warning, as before.

The counts of one change's place not found (the driven body's target: patch_file on a file without it, as
tests/test_drive_target.py does) go through report three ways: no patches (a warning, no stop), patches (a stop that names the
missed change and the patches' list), patches and every place found (no stop, nothing said).

python -I -B tests/test_exefs_randomizer_guard.py
"""
import contextlib
import io
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nx2"))
import oot_patches  # noqa: E402


def run(env, counts):
    """report's output and its stop (the message, or None)"""
    said = io.StringIO()
    old = os.environ.pop("OOT_EXEFS_PATCHES", None)
    if env:
        os.environ["OOT_EXEFS_PATCHES"] = env
    try:
        with contextlib.redirect_stdout(said):
            oot_patches.report([Path("code_hot_4.c")], [counts])
        stop = None
    except SystemExit as e:
        stop = str(e)
    finally:
        os.environ.pop("OOT_EXEFS_PATCHES", None)
        if old is not None:
            os.environ["OOT_EXEFS_PATCHES"] = old
    return said.getvalue(), stop


def main():
    _, missing, _ = oot_patches.patch_file('#include "a64.h"\nvoid f(void) {}\n', "code_hot_4.c")
    said, stop = run(None, missing)
    assert "WARNING" in said and stop is None, ("no patches: a warning, no stop", said, stop)
    said, stop = run("work/exefs_patches.json", missing)
    assert stop and "driven body's target" in stop and "work/exefs_patches.json" in stop, ("patches: the stop names it", stop)
    assert "WARNING" in said, "the warning is still printed before the stop"
    found = dict(missing)
    for name in list(found):
        found[name] = 0
    quiet, _ = run(None, found)
    if "WARNING" not in quiet:   # (counts with every place found: nothing to stop for)
        said, stop = run("work/exefs_patches.json", found)
        assert stop is None, ("patches, every place found: no stop", stop)
    print("PASS: a code mod that takes a place the randomizer changes stops the build; without code mods a warning stays one")


if __name__ == "__main__":
    main()
