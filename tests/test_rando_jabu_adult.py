"""An adult into Jabu-Jabu's belly (the owner, 2026-12-03; share/design-jabu-adult.md): the adult's Zora's Fountain has no
Jabu-Jabu, no door and no place to come out at. The door is the game's side's (an adult on a mark is sent in, and from the
belly's entrance out again, put back by the door); the seed gives the adult's map the mark. Game-free: the seed's function
on a made-up map, and the game's side's code read.
- the mark is a copy of one of the map's own pieces, with a Hash of its own, at the door's place, always there;
- nothing else of the map changes; a map without such a piece stops the seed;
- the game's side sends only an adult, to the belly's own start point; out to a start point the adult's fountain has (one
  added to the map was not found: a black screen), then by the door, further from the mark than it takes to be sent in again;
- Barinade's blue warp's way out for an adult is the same.

    python -I -B tests/test_rando_jabu_adult.py
"""
import collections
import os
import re
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("FAIL: " + what)


def actor(gyaml, at, hash_, name=None, presence=False):
    node = collections.OrderedDict()
    node["Gyaml"] = ("string", gyaml)
    node["Hash"] = (0xD5, struct.pack("<Q", hash_))
    if name:
        node["Name"] = ("string", name)
    node["Phive"] = ("dict", collections.OrderedDict((("Placement", ("dict", collections.OrderedDict((("ID", (0xD5, struct.pack("<Q", hash_))),)))),)))
    if presence:
        node["Presence"] = ("dict", collections.OrderedDict((("FlagName", ("string", "SomeFlag")),)))
    node["Translate"] = ("array", [(0xD2, struct.pack("<f", v)) for v in at])
    return ("dict", node)


def a_map(actors):
    return S.byml_build(("dict", collections.OrderedDict((("Actors", ("array", actors)),))), 7)


def actors_of(data):
    return S.byml_parse(data)[0][1]["Actors"][1]


def main():
    for name in ("jabu_adult_door", "JABU_ADULT_FILE", "JABU_ADULT_MARK", "JABU_ADULT_DOOR", "JABU_ADULT_OUT"):
        if not hasattr(S, name):
            print("FAIL: the seed tool has no %s" % name)
            return 1
    os.environ.pop("RANDO_TEST_JABU_MARKS", None)
    was = a_map([actor("StartPos", (-11.0, 101.6, -24.5), 1, "ZoraFountain_FromZoraDomain"),
                 actor(S.JABU_ADULT_MARK, (60.0, 104.0, 90.0), 3, presence=True), actor(S.JABU_ADULT_MARK, (61.0, 104.0, 91.0), 4)])
    now = S.jabu_adult_door(was)
    before, after = actors_of(was), actors_of(now)
    check(after[:len(before)] == before and len(after) == len(before) + 1, "the map's own pieces were changed, or not one was added")
    mark = after[-1][1]
    check(mark["Gyaml"][1] == S.JABU_ADULT_MARK and "Presence" not in mark and S.actor_place(after[-1]) == tuple(round(v, 1) for v in S.JABU_ADULT_DOOR),
          "the mark is not a piece of its kind at JABU_ADULT_DOOR, or it waits for a flag")
    hashes = [a[1]["Hash"][1] for a in after]
    check(len(set(hashes)) == len(hashes) and mark["Phive"][1]["Placement"][1]["ID"] == mark["Hash"], "the mark has another piece's Hash, or its placement's ID is not its own")
    try:
        S.jabu_adult_door(a_map([actor("StartPos", (0.0, 0.0, 0.0), 1, "Some")]))
        check(False, "a map with no piece of the mark's kind: the seed went on")
    except ValueError:
        pass
    away = sum((a - b) ** 2 for a, b in zip(S.JABU_ADULT_OUT, S.JABU_ADULT_DOOR)) ** 0.5
    seed = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("changed[rel] = jabu_adult_door(" in seed and S.FIXES_VERSION >= 124,
          "every seed does not write the door's mark, or seeds made before are not written again")
    host = open(os.path.join(ROOT, "host", "hos_main.c"), encoding="utf-8").read()
    fn = host[host.index("static void oot_jabu_adult(Ctx *c, uint64_t actor, const char *map) {"):]
    fn = fn[:fn.index("\n}\n")]
    check("oot_link_child != 0) return;" in fn and 'strstr(map, "_Adult")' in fn, "the game's side sends a child, or an adult standing in the child's fountain")
    check("static const float oot_jabu_door[3] = {%.1ff, %.2ff, %.1ff};" % S.JABU_ADULT_DOOR in host and
          "static const float oot_jabu_out[3] = {%.1ff, %.1ff, %.1ff};" % S.JABU_ADULT_OUT in host,
          "the game's side's door or its way-out place is not where the seed's are")
    arm = float(re.search(r"#define OOT_JABU_ARM ([0-9.]+)f", host).group(1))
    check(arm < away < 8, "the way out puts Link %.1f m from the mark: nearer than %.1f m he is never armed again, or sent in at once" % (away, arm))
    check('#define OOT_JABU_OUT "ZoraFountain_FromZoraDomain"' in host and '"Dm_SY_BancChangeArrive"' in fn and "OOT_JABU_START" in fn,
          "the way out is not by a start point the adult's fountain has with the plain arrival, or the way in not the belly's own start point")
    check("oot_jabu_out_at = hos_now_ns();" in fn and "memcpy(oot_put_place, oot_jabu_out, sizeof oot_put_place);" in fn,
          "an adult sent out is not put by his door")
    check("oot_event_playing(c)" in fn and "0xef2b60c2u" in fn, "the door is looked at while an event plays or a map loads")
    warp = host[host.index("static void oot_warp_out(Ctx *c, uint64_t actor, const char *map, int64_t now) {"):]
    warp = warp[:warp.index("\n}\n")]
    check('oot_own_destination.adult_start = "ZoraFountain_FromZoraDomain"' in warp and "oot_jabu_out_at = now;" in warp,
          "Barinade's blue warp sends an adult to a place the adult's fountain has not")
    print("FAIL" if failed else "PASS: an adult's door to Jabu-Jabu's belly")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
