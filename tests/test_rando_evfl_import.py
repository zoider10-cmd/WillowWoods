"""The seed tool's evfl library is found whichever settings are on (tools/rando/rando_seed.py).

The launchers run the tool with -I, which leaves its folder, where evfl is, off the path: evfl_module() puts it there. Boss shuffle's
door imported evfl itself, so it was only found when another setting had asked for it before. Without one: "Boss shuffle: No
module named 'evfl'. Nothing written."

Every function of the tools that imports evfl but evfl_module() is found, and Boss shuffle's door is called in a Python of its own,
as Play starts one: it must get as far as reading its flow.

python -I -B tests/test_rando_evfl_import.py
"""
import ast
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = []
CALL = r'''
import importlib.util, sys
spec = importlib.util.spec_from_file_location("rando_seed", sys.argv[1])
seed = importlib.util.module_from_spec(spec)
folder = sys.argv[1].replace("\\", "/").rsplit("/", 1)[0]
sys.path.insert(0, folder)       # (the tool's own other modules, as a script's are found at its start)
spec.loader.exec_module(seed)
sys.path.remove(folder)          # (and -I's path again)
try:
    seed.boss_door_flow(*[b"not a flow"] * seed.boss_door_flow.__code__.co_argcount)
except ImportError as e:
    print("ImportError: %s" % e)
except Exception as e:
    print("it was read")
else:
    print("it was read")
'''


def main():
    failed = []
    for path in sorted((ROOT / "tools" / "rando").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for parent in ast.walk(tree):
            for node in ast.iter_child_nodes(parent):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                if any(n.split(".")[0] == "evfl" for n in names) and getattr(parent, "name", "") != "evfl_module":
                    failed.append("%s:%d imports evfl itself, not by evfl_module()" % (path.name, node.lineno))
    done = subprocess.run([sys.executable, "-I", "-B", "-c", CALL, str(ROOT / "tools" / "rando" / "rando_seed.py")], text=True,
                          capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    if done.stdout.strip() != "it was read":
        failed.append("Boss shuffle's door: %s" % (done.stdout.strip() or done.stderr.strip()[-300:]))
    for line in failed:
        print("FAIL: " + line)
    if failed:
        raise SystemExit("the seed tool's evfl: %d checks failed" % len(failed))
    print("PASS: evfl is found whichever settings are on")


if __name__ == "__main__":
    main()
