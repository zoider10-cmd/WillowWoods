"""Puts the co-op's tools in a Willow Woods game folder, so the launcher's Play makes the game ready for co-op.

    python -I scripts/coop_install.py <game folder> [--check]

What it copies (the source is this checkout; nothing comes from the game, and nothing of the game is read):
  tools/coop/coop_prepare.py  -> <game>/rando/coop_prepare.py   (the launcher runs it at Play: Launcher.cs RunCoop)
  third_party/squadala/       -> <game>/coop/squadala/          (Squadala!'s table merge, merge_tables.py, which
                                                                 coop_prepare.py runs from there)
A file already the same is left as it is; a file of an older copy that this one no longer has is taken away from
<game>/coop/squadala (only there). --check says what would change and changes nothing (exit 1 when something would).

The co-op module (hookshot_coop.dll), its server (coop_server.exe), coop.ini and the puppet pack (made from the player's
own game) are not this script's: share/design-multiplayer-research.md says where they come from.
Squadala! is daurosk's and its contributors' (GPL-3.0, third_party/squadala/PROVENANCE.md).
"""
import argparse
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def wanted():
    """[(source, path in the game folder)]"""
    out = [(os.path.join(ROOT, "tools", "coop", "coop_prepare.py"), os.path.join("rando", "coop_prepare.py"))]
    src = os.path.join(ROOT, "third_party", "squadala")
    for here, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            if f.endswith(".pyc"):
                continue
            full = os.path.join(here, f)
            out.append((full, os.path.join("coop", "squadala", os.path.relpath(full, src))))
    return out


def plan(game):
    """(copies [(source, target)], removals [target])"""
    copies = []
    keep = set()
    for src, rel in wanted():
        dst = os.path.join(game, rel)
        keep.add(os.path.normcase(os.path.abspath(dst)))
        if not (os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False)):
            copies.append((src, dst))
    removals = []
    ours = os.path.join(game, "coop", "squadala")
    for here, dirs, files in os.walk(ours):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            full = os.path.join(here, f)
            if os.path.normcase(os.path.abspath(full)) not in keep and not f.endswith(".pyc"):
                removals.append(full)
    return copies, removals


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("game")
    p.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    game = os.path.abspath(a.game)
    if not os.path.isfile(os.path.join(game, "hookshot.exe")) and not os.path.isdir(os.path.join(game, "rando")):
        raise SystemExit("not a game folder (no hookshot.exe, no rando/): %s" % game)
    copies, removals = plan(game)
    for src, dst in copies:
        print("%s %s" % ("would copy" if a.check else "copy", os.path.relpath(dst, game)))
    for dst in removals:
        print("%s %s" % ("would remove" if a.check else "remove", os.path.relpath(dst, game)))
    if a.check:
        return 1 if copies or removals else 0
    for src, dst in copies:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    for dst in removals:
        os.remove(dst)
    print("co-op tools in %s: %d copied, %d removed, %d as they were" % (
        game, len(copies), len(removals), len(wanted()) - len(copies)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
