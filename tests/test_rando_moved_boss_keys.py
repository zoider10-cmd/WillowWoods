"""A check the game holds back until a temple is done (Lake Hylia's chest, the sun's shot: story_waits) asks for the keys of
the dungeon its temple's boss is fought from, not the temple's own, when Boss shuffle moved that boss (the owner's seed,
2026-12-02: Morpha fought from the Shadow Temple's boss room, and the lake's two checks asked for the Water Temple's small
key on top of the Shadow Temple's keys, which boss_rooms_of already asks for). Seeds of an older placement keep what they
asked. Cuts main's KEYS_ENDING_FROM block out of tools/rando/rando_seed.py and runs it on made-up keys. No game files.

python -I -B tests/test_rando_moved_boss_keys.py"""
import importlib.util
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from srccut import between  # noqa: E402

LAKE, FOREST_WAIT = 1, 2


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def run_block(S, src, placement):
    cut = between(src, "            if placement >= KEYS_ENDING_FROM:", "        PROGRESSION = PROGRESSION | frozenset(small_tags.values())")
    key_sets = {d: frozenset({"key@" + d}) for d in ("WaterTemple", "ShadowTemple", "ForestTemple")}
    env = {
        "placement": placement, "KEYS_ENDING_FROM": S.KEYS_ENDING_FROM, "frozenset": frozenset, "print": lambda *a: None,
        "story_waits": lambda: {LAKE: ("WaterTemple",), FOREST_WAIT: ("ForestTemple",)},
        "key_sets": key_sets, "boss_room": {"WaterTemple": "ShadowTemple"},   # (Morpha fought from the Shadow Temple's boss room)
        "needs": {LAKE: frozenset(), FOREST_WAIT: frozenset()}, "each": lambda f, n: f(n),
    }
    for name in ("KEYS_MOVED_FROM",):
        if hasattr(S, name):
            env[name] = getattr(S, name)
    exec(textwrap.dedent(cut), env)
    return env["needs"]


def main():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("rando_seed", ROOT / "tools" / "rando" / "rando_seed.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    src = (ROOT / "tools" / "rando" / "rando_seed.py").read_text(encoding="utf-8")
    new = run_block(S, src, max(S.PLACEMENT, 56))
    check("key@WaterTemple" not in new[LAKE], "a check waiting for a moved boss still asks for its temple's own keys (the Water Temple's)")
    check(new[FOREST_WAIT] == {"key@ForestTemple"}, "a check waiting for an unmoved boss no longer asks for its temple's keys")
    check(S.PLACEMENT >= 56, "the placement was not raised: seeds made before would change")
    old = run_block(S, src, 55)
    check(old[LAKE] == {"key@WaterTemple"}, "a seed of placement 55 no longer asks what it asked")
    print("PASS: a check waiting for a moved boss asks for the keys of the room it is fought from alone (boss_rooms_of)")


if __name__ == "__main__":
    main()
