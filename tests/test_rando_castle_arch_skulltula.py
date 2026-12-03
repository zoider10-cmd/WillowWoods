"""The Gold Skulltula under the ruined archway outside Ganon's Castle asks for the Hookshot (placement 57; the 2026-12-03
port survey, OOTRR 6aa4ff7, checked against our own Atlas text: "high up on its back face, out of your sword's reach. Take
it down with the Hookshot"). Its rule asked only for an adult, so a seed could put an item needed before the Hookshot
there. Seeds made before keep their rules (a seed being played keeps its items). Game-free.

    python -I -B tests/test_rando_castle_arch_skulltula.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

ARCH = 0x4e13cc311cd04df4
failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def main():
    check(S.SKULLTULA_RULES.get(ARCH) == S.ADULT, "the archway's Skulltula's own rule is no longer the adult's (the Hookshot is added to it, not written in)")
    frm = getattr(S, "HOOK_SKULLS_FROM", {}).get(ARCH)
    check(frm is not None and S.PLACEMENT >= frm == 57, "the archway's Skulltula does not ask for the Hookshot from placement 57")
    was = getattr(S, "HOOK_PLACEMENT", None)
    try:
        S.HOOK_PLACEMENT = S.PLACEMENT
        check(S.hook_asks("GanonCastle", h=ARCH), "a new seed's archway Skulltula does not ask for the Hookshot")
        S.HOOK_PLACEMENT = 56
        check(not S.hook_asks("GanonCastle", h=ARCH), "a seed of placement 56 gets the new rule: its items would move when it is written again")
        check(S.hook_asks("GanonCastle", h=0xfbbc2d490276c68e), "an older Hookshot Skulltula lost its rule")
    finally:
        S.HOOK_PLACEMENT = was
    need = S.each(S.hook_need, S.ADULT, S.HOOK_OR.get(ARCH))
    check(not S.met(need, set(S.ADULT)) and S.met(need, set(S.ADULT) | {S.HOOK}) and S.met(need, set(S.ADULT) | {S.LONG}),
          "the rule with the Hookshot is not met by an adult with the Hookshot or the Longshot, or is met without either")
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("HOOK_PLACEMENT = placement" in seed, "main does not tell hook_asks the seed's placement")
    print("FAIL" if failed else "PASS: the archway's Gold Skulltula asks for the Hookshot")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
