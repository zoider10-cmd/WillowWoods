"""host/oot_menu.c's hos_coop_menu_state (Squadala!'s patch 0018, by daurosk and contributors, GPL-3.0,
https://github.com/daurosk/oot-remake-multiplayer): the co-op module finds it by name in hookshot.exe to put the other
players on the minimap and the Map page. The module's own copy of the struct (hookshot/src/coop_map_page.cpp,
HosCoopMenuState, Squadala! v0.13.2) must read the same fields at the same places, the export must be by name
(dllexport), and the HUD refresh may run only at the HUD screen's own update. No game is involved: the source is read."""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))   # (python -I leaves the check's own folder off the path)
from srccut import block, between  # noqa: E402

ROOT = HERE.parent

# The module's struct, field by field (Squadala! v0.13.2's coop_map_page.cpp)
MODULE_FIELDS = [
    ("uint32_t", "size"), ("int32_t", "map_page"), ("int32_t", "menu_open"), ("int32_t", "reserved"),
    ("uint64_t", "hud_screen"), ("uint64_t", "panel_screen"), ("int64_t", "hud_ran_ns_ago"),
    ("uint32_t", "hud_refreshes"), ("uint32_t", "reserved2"), ("uint32_t", "screen_count"), ("uint32_t", "reserved3"),
    ("uint64_t", "screens[24]"),
]


def fields(struct_text):
    """(type, name) for each field, in order, comments left out"""
    body = re.sub(r"/\*.*?\*/", "", struct_text, flags=re.S)
    body = body[body.index("{") + 1:body.rindex("}")]
    out = []
    for decl in body.split(";"):
        decl = decl.strip()
        if not decl:
            continue
        kind, names = decl.split(None, 1)
        out += [(kind, n.strip()) for n in names.split(",")]
    return out


def main():
    text = (ROOT / "host" / "oot_menu.c").read_text(encoding="utf-8")
    struct = between(text, "typedef struct HosCoopMenuState {", "} HosCoopMenuState;") + "}"
    assert fields(struct) == MODULE_FIELDS, "HosCoopMenuState differs from the co-op module's: %r" % (fields(struct),)
    for name in ("hos_coop_menu_state(HosCoopMenuState *out)", "hos_coop_hud_refresh(void)"):
        assert "__declspec(dllexport) int " + name in text, name + " is not exported by name"
    tick = block(text, "void hos_oot_menu_tick(Ctx *c, uint64_t screen) {\n    if (!screen) return;")
    assert "peek64(screen) == HUD_SCREEN_VTABLE && InterlockedExchange(&hud_refresh_wanted, 0)" in tick, \
        "the HUD refresh runs somewhere other than the HUD screen's own update"
    seen = block(text, "static Seen *screen_seen(uint64_t screen, int64_t now) {")
    assert "free_one->screen == hud_screen) hud_screen = 0" in seen, "a reused slot no longer forgets the HUD screen"
    refresh = block(text, "__declspec(dllexport) int hos_coop_hud_refresh(void) {")
    assert "guest_call" not in refresh, "hos_coop_hud_refresh calls the game itself (it may only ask)"
    print("ok: hos_coop_menu_state matches the co-op module")
    return 0


if __name__ == "__main__":
    sys.exit(main())
