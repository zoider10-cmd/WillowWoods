"""Another player's item (Archipelago) has a look of its own: rando_seed.py AP_ITEM, on made-up files, no game.

ap_pack gives it a pack made from the Gold Skulltula's token's (custom_pack) with a ModelInfo of its own naming the
Princess Mask's shelf model (AP_LOOK), the token's own ModelInfo left as it is; ap_look_fields gives its row of the list
of actors that model, its box and the larger heap; a pot or a Gold Skulltula may drop it (drops_more); a shelf or a
scrub keeps a junk stand-in (ap_shows); and the seed tool makes its rows and words as the Triforce Piece's.

    python -I -B tests/test_rando_ap_look.py
"""
import collections
import os
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "rando"))
import rando_seed as S  # noqa: E402


def check(ok, what):
    if not ok:
        raise SystemExit("FAIL: " + what)


def main():
    od = collections.OrderedDict
    token_info = S.MODEL_INFO_FILE % "Obj_Token_Gold"
    one = (0xD2, struct.pack("<f", 1.0))
    pack = S.sarc_write(od([
        (S.ACTOR_FILE % S.AP_PARENT, S.byml_build(("dict", od([("Components", ("dict", od([("ModelInfoRef", ("string", "?" + token_info))])))])), 7)),
        (token_info, S.byml_build(("dict", od([("DebugModelScale", ("dict", od((a, one) for a in "XYZ"))), ("FmdbName", ("string", "Obj_Token_Gold")),
                                               ("ModelProjectName", ("string", "Obj_Token_Gold"))])), 7))]))
    new, parts = S.ap_pack(pack)
    files = S.sarc_read(new)
    own = S.MODEL_INFO_FILE % S.AP_ITEM
    check(own in files and own in parts and S.ACTOR_FILE % S.AP_ITEM in parts, "its pack has no ModelInfo of its own listed as its own file: %r" % (parts,))
    info = S.byml_parse(files[own])[0][1]
    check((info["FmdbName"][1], info["ModelProjectName"][1]) == S.AP_LOOK[1:], "its model is %s of %s, not the mask's" % (info["FmdbName"][1], info["ModelProjectName"][1]))
    check("DebugModelScale" not in info, "the mask is scaled: it is about the token's size")
    actor = S.byml_parse(files[S.ACTOR_FILE % S.AP_ITEM])[0][1]
    check(actor["$parent"][1] == S.ACTOR_REF % S.AP_PARENT and actor["Components"][1]["ModelInfoRef"][1] == "?" + own,
          "its actor does not name its own ModelInfo over its parent's")
    check(S.byml_parse(files[token_info])[0][1]["FmdbName"][1] == "Obj_Token_Gold", "the token's own ModelInfo was changed")
    check(len(S.AP_ITEM) < 25, "its name is 25 letters or more: a longer one stops the item get")

    def row(name, model, heap):
        return ("dict", od([("FmdbName", ("string", model)), ("InstanceHeapSize", (0xD1, struct.pack("<I", heap))), ("ModelAabbMax", ("string", model + " max")),
                            ("ModelProjectName", ("string", model)), ("__RowId", ("string", name))]))
    table = S.byml_build(("array", [row(S.AP_PARENT, "Obj_Token_Gold", 9000), row(S.AP_LOOK[0], "Mask", 5000)]), 7)
    fields = S.ap_look_fields(table)
    check(fields.get("FmdbName") == ("string", "Mask") and fields.get("ModelAabbMax") == ("string", "Mask max") and
          struct.unpack("<I", fields["InstanceHeapSize"][1])[0] == 9000, "the row's fields are not the mask's model, box and the larger heap: %r" % (fields,))
    try:
        S.ap_look_fields(S.byml_build(("array", [row(S.AP_PARENT, "Obj_Token_Gold", 5000)]), 7))
        check(False, "a list without the mask's row does not stop")
    except ValueError:
        pass
    check(S.drops_more(S.AP_ITEM, 0), "a pot or a Gold Skulltula may not drop it")
    check(S.ap_shows("Obj_TBox_A") and S.ap_shows("pot") and S.ap_shows("skulltula") and not S.ap_shows("shop") and not S.ap_shows("scrub"),
          "it is not shown where it can be, or shown on a shelf or a scrub")
    check(S.AP_LOOK[0] not in S.ITEM_WORDS and S.ITEM_WORDS.get(S.AP_ITEM), "it has no words for the spoiler")

    src = open(os.path.join(ROOT, "tools", "rando", "rando_seed.py"), encoding="utf-8").read()
    check("if AP_ITEM in gives.values():   # (another player's item, as the piece: a pick-up" in src, "it is not made a pick-up")
    check("own_items.append((AP_ITEM, AP_PARENT, ap_pack, ap_look_fields, AP_WORDS," in src, "its rows and words are not made")
    menu = open(os.path.join(ROOT, "gpu", "vk", "vk_menu.cpp"), encoding="utf-8").read()
    check('{"%s", "Another player\'s item"}' % S.AP_ITEM in menu, "the Tracker does not name it")
    print("ok: another player's item has a look of its own")


if __name__ == "__main__":
    main()
