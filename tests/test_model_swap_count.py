"""Game-free: the randomizer's model swap guards are counted by function, not by file (nx2/oot_patches.py report_counts).

patch_model_swap makes six of the game's functions safe for a model swap of Link. The lift puts them in four files
(code_002.c, code_hot.c, code_004.c, code_010.c on the 2026-12-03 builds), and the count was one a file with any of them,
against an expected 1: every build printed "the model swap guards was found 4 times", a warning that said nothing. With
code mods (OOT_EXEFS_PATCHES) a warning stops the build, so that one stopped them all. The count is now one a function the
guard is in, against the six: no warning with all six, however the files split them, and a warning when one is missing.

python -I -B tests/test_model_swap_count.py
"""
import contextlib
import io
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nx2"))
import oot_patches as o  # noqa: E402

HEAD = "void %s(Ctx *__restrict A64_NOESC c) {\n"


def func(name, body="    return;\n"):
    return HEAD % name + body + "}\n"


HAIR = func("f_804d8240", "L_804d83b8:;\n    return;\nL_804d8410:;   /* none */\n    return;\n")
FILES = {   # (as the lift split them)
    "code_002.c": func("f_8031f510") + func("f_8031ef80"),
    "code_hot.c": func("f_80312220") + func("f_8030a320"),
    "code_004.c": HAIR,
    "code_010.c": func("f_80e6a110"),
}


def warnings(files):
    paths, counts = [], []
    for name, body in files.items():
        _, c, _ = o.patch_file('#include "a64.h"\n' + body, name, protect_hearts=True)
        paths.append(Path(name))
        counts.append(c)
    said = io.StringIO()
    old = os.environ.pop("OOT_EXEFS_PATCHES", None)
    try:
        with contextlib.redirect_stdout(said):
            o.report(paths, counts, protect_hearts=True)
    finally:
        if old is not None:
            os.environ["OOT_EXEFS_PATCHES"] = old
    return [line for line in said.getvalue().splitlines() if "model swap" in line]


def main():
    said = warnings(FILES)
    assert not said, ("all six functions over four files: no warning", said)
    one = dict(FILES, **{"code_010.c": "void other(void) {}\n"})
    said = warnings(one)
    assert said, "one function missing: the warning"
    together = {"code_002.c": "".join(FILES.values())}
    said = warnings(together)
    assert not said, ("all six in one file: no warning", said)
    print("PASS: the model swap guards are counted by function: no warning with all six, a warning with one missing")


if __name__ == "__main__":
    main()
