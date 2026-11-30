"""The shader list and the item wheel's files, which every build writes again in the game folder after the new game is in
(nx2/make_game.py lets these steps fail), are the old ones or whole new ones: a step stopped or failing half way (a full disk)
never leaves a part of one. The real statements that write each file are cut out of its script and run with made-up data,
once whole and once failing after the file has been begun. Not checked: what the scripts read from the game.

python -I -B tests/test_assets_whole.py
"""
import ast
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
# (script, the list it writes from, one good item; the output is a.out, or out)
FILES = (("shader_census", "stage_list", (1, 2, b"control", b"code")), ("wheel_assets", "icons", ("a", 1, 2, 3, b"blocks")),
         ("wheel_names", "langs", ("en", {})), ("wheel_sounds", "blobs", b"sound"))
START = {"shader_census": b"HKSEED01", "wheel_assets": b"HWIA", "wheel_names": b"HWNM", "wheel_sounds": b"HWSN"}


def writing(script):
    """the with that writes the script's file, and the statement after it when there is one"""
    tree = ast.parse((ROOT / "nx2" / (script + ".py")).read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        for body in (getattr(node, "body", None), getattr(node, "orelse", None)):
            for i, stmt in enumerate(body if isinstance(body, list) else ()):
                if isinstance(stmt, ast.With) and any(isinstance(c, ast.Constant) and c.value == START[script] for c in ast.walk(stmt)):
                    found.append(body[i:i + 2])
    assert len(found) == 1, "%s: %d places write its file" % (script, len(found))
    return compile(ast.Module(body=found[0], type_ignores=[]), script, "exec")


class Whole(unittest.TestCase):
    def test_a_file_is_the_old_one_or_a_whole_new_one(self):
        for script, name, good in FILES:
            code = writing(script)
            for failing in (False, True):
                with self.subTest(script=script, failing=failing), tempfile.TemporaryDirectory() as tmp:
                    out = os.path.join(tmp, "file.bin")
                    Path(out).write_bytes(b"old")
                    names = {}

                    def replace(src, dst, names=names):   # (Windows doesn't move a file that is open)
                        self.assertTrue(names["f"].closed, "it is moved while it is open")
                        os.replace(src, dst)
                    names.update({"os": SimpleNamespace(replace=replace, path=os.path), "struct": struct, "sys": sys, "out": out, "a": SimpleNamespace(out=out), "programs": [],
                             "print": lambda *a, **k: None, name: [good, None] if failing else [good]})
                    if failing:
                        with self.assertRaises((TypeError, AttributeError)):
                            exec(code, names)
                        self.assertEqual(b"old", Path(out).read_bytes())
                    else:
                        exec(code, names)
                        self.assertTrue(Path(out).read_bytes().startswith(START[script]))
                        self.assertEqual(["file.bin"], os.listdir(tmp))


if __name__ == "__main__":
    unittest.main()
