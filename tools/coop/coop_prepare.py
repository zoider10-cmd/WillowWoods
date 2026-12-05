"""Gets a Willow Woods game folder ready for a co-op start (Squadala!'s co-op module, hookshot_coop.dll).

    python -I tools/coop/coop_prepare.py <game folder or its romfs> [--squadala <Squadala! checkout>] [--undo]

The launcher runs it at Play as it runs rando_seed.py (Launcher.cs RunAtPlay: <game>/rando/coop_prepare.py <romfs>),
after the seed and the cosmetics are written, when the game folder has the co-op module (hookshot_coop.dll).

Two things, both in <game folder>/mods:

1. The seed gets a co-op name. Squadala!'s co-op (https://github.com/daurosk/oot-remake-multiplayer, GPL-3.0, by
   daurosk and others) counts a mod as a randomizer seed only when its id starts with "randomizer-" (its server's
   coop/protocol/mod_world.cpp is_seed_id, its module's coop_rando.h kSeedPrefix). Willow Woods' seed is the folder
   mods/rando-seed, whose id would be "rando-seed": the co-op saw no seed in it, so any two seeds joined (and the guest's
   log said "the host plays without the randomizer"). This writes mods/rando-seed/mod.json (their mod library's manifest:
   coop_mod_library.cpp ParseManifest) with the id "randomizer-ww-<seed number>-<settings>", <settings> 8 hex digits of
   FNV-1a over the seed's rando_stamp.txt (the seed number and every setting that made it). Their seed gate (docs/
   seed-gate.md) then lets a player join only with the host's seed id and the same hash of the seed's game files
   (romfs); with another seed, or the same seed made from other settings, the server turns the join away. The mod
   loader of Willow Woods (host/mods.c) does not read mod.json: nothing changes for the game itself.

2. The co-op pack's rows join the seed's tables. The seed and the puppet pack (mods/contents/<title>/coop-puppet) each
   ship RSDB ActorInfo and GameActorInfo and a size table; the game reads one copy, and without the pack's rows every
   other player shows as a fairy. Squadala!'s own tool does the join, unchanged: tools/puppet_pack/merge_tables.py of
   the checkout given by --squadala (it keeps the seed's own copies and writes the notes coop-rows.txt and
   coop-merged.txt their module checks; --undo puts the copies back).

Run it after a new seed is written and before the game starts. With the randomizer off (the options file's
rando_on=0: the game leaves mods/rando-seed out) the seed loses its co-op name, so the co-op sees the game the player
plays. --squadala defaults to <game folder>/coop/squadala when that holds Squadala!'s tools. Nothing here leaves the
game folder.
"""
import argparse
import json
import os
import subprocess
import sys

SEED_FOLDER = "rando-seed"
MANIFEST = "mod.json"
STAMP = "rando_stamp.txt"


def fnv1a32(data):
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def seed_id(stamp_bytes):
    """randomizer-ww-<seed number>-<8 hex of the stamp>: the stamp's first line says "placement N seed <number> ..." """
    words = stamp_bytes.decode("utf-8", "replace").split()
    number = ""
    for k, w in enumerate(words[:-1]):
        if w == "seed" and words[k + 1].isdigit():
            number = words[k + 1]
            break
    if not number:
        raise ValueError("the seed's %s names no seed number" % STAMP)
    # (stamps written on Windows and Linux differ only in their line ends: the id does not)
    norm = stamp_bytes.replace(b"\r\n", b"\n")
    return "randomizer-ww-%s-%08x" % (number, fnv1a32(norm))


def manifest_for(sid):
    return {
        "id": sid,
        "name": "Willow Woods seed",
        "version": "1",
        "author": "the Willow Woods randomizer",
        "description": "This game's randomizer seed. In co-op every player needs the same one: the same seed number "
                       "and settings in the launcher.",
        "coop": "everyone",
    }


def name_seed(mods, undo=False):
    folder = os.path.join(mods, SEED_FOLDER)
    path = os.path.join(folder, MANIFEST)
    if undo:
        if os.path.exists(path):
            os.remove(path)
            return "%s: removed" % path
        return "%s: none" % path
    stamp = os.path.join(folder, STAMP)
    if not os.path.isfile(stamp):
        return "no seed (%s has no %s): nothing to name" % (folder, STAMP)
    with open(stamp, "rb") as f:
        sid = seed_id(f.read())
    text = json.dumps(manifest_for(sid), indent=2) + "\n"
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = f.read()
    if old != text:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    return "the seed's co-op id: %s%s" % (sid, "" if old != text else " (as before)")


def rando_on(game):
    """the options file's rando_on (hookshot_options.ini beside the game): the game plays the seed only when it is 1"""
    try:
        with open(os.path.join(game, "hookshot_options.ini"), encoding="utf-8", errors="replace") as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k.strip() == "rando_on":
                    return v.strip() == "1"
    except OSError:
        pass
    return False


def join_tables(game, squadala, undo=False):
    tool = os.path.join(squadala, "tools", "puppet_pack", "merge_tables.py")
    if not os.path.isfile(tool):
        raise SystemExit("no %s: give --squadala the Squadala! checkout" % tool)
    cmd = [sys.executable, "-I", "-B", tool, "--mods", os.path.join(game, "mods")]
    cmd += ["--undo"] if undo else ["--romfs", os.path.join(game, "romfs")]
    return subprocess.run(cmd, cwd=game).returncode


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("game", help="the game folder, or its romfs (as the launcher gives it)")
    p.add_argument("--squadala", help="a Squadala! checkout: its merge_tables.py joins the pack's rows (left out: only the name)")
    p.add_argument("--undo", action="store_true")
    a = p.parse_args(argv)
    game = os.path.abspath(a.game)
    if os.path.basename(game.rstrip("/\\")).lower() == "romfs":
        game = os.path.dirname(game.rstrip("/\\"))
    mods = os.path.join(game, "mods")
    if not os.path.isdir(mods):
        raise SystemExit("no mods folder in %s" % a.game)
    print(name_seed(mods, a.undo or not rando_on(game)))
    squadala = os.path.abspath(a.squadala) if a.squadala else None   # (the tool runs in the game folder)
    if squadala is None:
        shipped = os.path.join(game, "coop", "squadala")
        squadala = shipped if os.path.isfile(os.path.join(shipped, "tools", "puppet_pack", "merge_tables.py")) else None
    if squadala:
        return join_tables(game, squadala, a.undo)
    print("no Squadala! tools (give --squadala): the pack's rows were not joined")
    return 0


if __name__ == "__main__":
    sys.exit(main())
