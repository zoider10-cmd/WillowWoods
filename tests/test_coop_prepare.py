"""tools/coop/coop_prepare.py names the seed the way Squadala!'s co-op counts a seed: its id passes their server's
is_seed_id (coop/protocol/src/mod_world.cpp: "randomizer-" then a-z, 0-9, '_' or '-') and their manifest's id rule
(coop_mod_library.cpp: 1 to 48 characters), changes with the seed number and with any setting, and not with line ends."""
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "coop"))
import coop_prepare  # noqa: E402

STAMP = (b"placement 42 seed 1675675971 chests 3 keys 2 major 1 logic 1 open 11\n"
         b"fixes 107 intro skipped talks skipped rupees 200\n")


def is_seed_id(i):   # (their rule, as written in mod_world.cpp)
    p = "randomizer-"
    return len(i) > len(p) and i.startswith(p) and all(c.isdigit() or "a" <= c <= "z" or c in "_-" for c in i[len(p):])


def main():
    sid = coop_prepare.seed_id(STAMP)
    assert is_seed_id(sid), sid
    assert re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,47}", sid), sid
    assert sid.startswith("randomizer-ww-1675675971-"), sid
    assert coop_prepare.seed_id(STAMP.replace(b"\n", b"\r\n")) == sid, "line ends changed the id"
    assert coop_prepare.seed_id(STAMP.replace(b"chests 3", b"chests 2")) != sid, "a setting did not change the id"
    assert coop_prepare.seed_id(STAMP.replace(b"1675675971", b"1675675972")) != sid
    try:
        coop_prepare.seed_id(b"placement 42 chests 3\n")
        raise AssertionError("a stamp without a seed number was named")
    except ValueError:
        pass
    with tempfile.TemporaryDirectory() as t:
        mods = os.path.join(t, "mods")
        os.makedirs(os.path.join(mods, "rando-seed"))
        assert "nothing to name" in coop_prepare.name_seed(mods)
        with open(os.path.join(mods, "rando-seed", "rando_stamp.txt"), "wb") as f:
            f.write(STAMP)
        coop_prepare.name_seed(mods)
        with open(os.path.join(mods, "rando-seed", "mod.json"), encoding="utf-8") as f:
            m = json.load(f)
        assert m["id"] == sid and m["name"] and m["version"] and m["coop"] == "everyone", m
        assert "(as before)" in coop_prepare.name_seed(mods)
        coop_prepare.name_seed(mods, undo=True)
        assert not os.path.exists(os.path.join(mods, "rando-seed", "mod.json"))
        # (as the launcher runs it: given the romfs; the name only while the options file has rando_on=1)
        manifest = os.path.join(mods, "rando-seed", "mod.json")
        with open(os.path.join(t, "hookshot_options.ini"), "w") as f:
            f.write("rando_seed=1675675971\nrando_on=1\n")
        assert coop_prepare.main([os.path.join(t, "romfs")]) == 0 and os.path.exists(manifest)
        with open(os.path.join(t, "hookshot_options.ini"), "w") as f:
            f.write("rando_seed=1675675971\nrando_on=0\n")
        assert coop_prepare.main([os.path.join(t, "romfs")]) == 0 and not os.path.exists(manifest), \
            "the randomizer off kept the seed's co-op name"
    print("ok: the seed's co-op id %s" % sid)


if __name__ == "__main__":
    main()
