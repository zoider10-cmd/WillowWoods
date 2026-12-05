"""scripts/coop_install.py puts the co-op's tools where the launcher's Play finds them: coop_prepare.py in the game's
rando/ (Launcher.cs RunCoop runs rando\\coop_prepare.py) and Squadala!'s table merge in coop/squadala (coop_prepare.py's
default), copies nothing twice, takes away only an older copy's files under coop/squadala, and --check changes nothing.
No game is involved: a folder with an empty hookshot.exe stands for one."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import coop_install  # noqa: E402


def main():
    with open(os.path.join(ROOT, "launcher", "Launcher.cs"), encoding="utf-8") as f:
        assert 'RunAtPlay("coop_prepare.py"' in f.read(), "the launcher no longer runs rando\\coop_prepare.py"
    with open(os.path.join(ROOT, "tools", "coop", "coop_prepare.py"), encoding="utf-8") as f:
        assert '"coop", "squadala"' in f.read(), "coop_prepare.py no longer looks for <game>/coop/squadala"
    with tempfile.TemporaryDirectory() as game:
        open(os.path.join(game, "hookshot.exe"), "wb").close()
        assert coop_install.main([game, "--check"]) == 1, "--check saw nothing to do in an empty game folder"
        assert not os.path.exists(os.path.join(game, "rando")), "--check changed the folder"
        assert coop_install.main([game]) == 0
        assert os.path.isfile(os.path.join(game, "rando", "coop_prepare.py"))
        merge = os.path.join(game, "coop", "squadala", "tools", "puppet_pack", "merge_tables.py")
        assert os.path.isfile(merge)
        for f in ("LICENSE", "PROVENANCE.md"):
            assert os.path.isfile(os.path.join(game, "coop", "squadala", f)), f
        assert coop_install.main([game, "--check"]) == 0, "a second install would change something"
        stale = os.path.join(game, "coop", "squadala", "tools", "puppet_pack", "gone.py")
        mine = os.path.join(game, "rando", "mine.txt")
        for p in (stale, mine):
            open(p, "w").close()
        assert coop_install.main([game]) == 0
        assert not os.path.exists(stale), "an older copy's file stayed"
        assert os.path.exists(mine), "a file outside coop/squadala was taken away"
    print("ok: the co-op's tools go where Play finds them")


if __name__ == "__main__":
    main()
