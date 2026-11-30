"""Bug 183 (found making a real seed, 2026-11-30): with dungeons moved and the quest rewards not shuffled, the seed tool
stopped with "'str' object is not callable". Its main() has functions in names of its own (door, step...), and a later loop
used one of those names for a dungeon. No such name may be used again by a loop, a with or an except. No game files.

python -I -B tests/test_rando_main_names.py"""
import ast
import os
import sys

SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "rando", "rando_seed.py")


def own_nodes(top):
    """top's nodes in its own scope (not in a function, a lambda, a class or a comprehension in it, whose names are their own)"""
    for node in ast.iter_child_nodes(top):
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp,
                                 ast.GeneratorExp)):
            yield from own_nodes(node)


def used_again(source, function):
    """[(a function's name in function, the line that uses it for something else)]"""
    main = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == function)
    nodes = list(own_nodes(main))
    functions = {n.name for n in nodes if isinstance(n, ast.FunctionDef)}
    for n in nodes:
        if isinstance(n, ast.Assign) and any(isinstance(x, ast.Lambda) for x in (n.value, getattr(n.value, "body", None), getattr(n.value, "orelse", None))):
            functions |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    found = []
    for n in nodes:
        targets = [n.target] if isinstance(n, (ast.For, ast.AsyncFor)) else [n.optional_vars] if isinstance(n, ast.withitem) and n.optional_vars else []
        names = {x.id for t in targets for x in ast.walk(t) if isinstance(x, ast.Name)}
        if isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        found += [(name, getattr(n, "lineno", 0)) for name in sorted(names & functions)]
    return functions, found


def main():
    made_up = "def main():\n    door = (lambda x: x) if a else (lambda y: y)\n    step = lambda n: n\n    for d, %s in b:\n        pass\n    [door for door in c]\n"
    if used_again(made_up % "door", "main")[1] != [("door", 4)] or used_again(made_up % "other", "main")[1]:
        print("FAIL: this check doesn't find what it is for")
        return 1
    with open(SEED, encoding="utf-8") as f:
        functions, found = used_again(f.read(), "main")
    if not {"door", "step", "skull_door", "heart_asks"} <= functions:
        print("FAIL: main()'s functions aren't found: %s" % sorted(functions)[:20])
        return 1
    if found:
        print("FAIL: main() uses a function's name for something else: %s" % found)
        return 1
    print("PASS: main()'s functions keep their names")
    return 0


if __name__ == "__main__":
    sys.exit(main())
