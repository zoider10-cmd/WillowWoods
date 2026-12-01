"""A Steam Controller is read without Steam, and the SDL the Windows game ships is the one its notes name.

A player's Steam Controller did nothing in the game. Two faults:

- SDL reads the first (2015) Steam Controller itself only when SDL_JOYSTICK_HIDAPI_STEAM is on, and it is off unless
  asked for (wiki.libsdl.org/SDL3/SDL_HINT_JOYSTICK_HIDAPI_STEAM). Without Steam's own pad it is then a mouse and a
  keyboard, and the game sees no controller. host/pad_sdl.c asks for it before SDL starts, as a plain hint, so
  SDL_JOYSTICK_HIDAPI_STEAM=0 in the environment still turns it off.
- third_party/sdl2/VERSION.txt names sdl2-compat and SDL 3 ("newer controllers (Steam Controller and others)"), but
  the SDL2.dll every release carried was the old SDL 2.32.10 with no SDL3.dll: SDL 2 has no driver for the 2026 Steam
  Controller. The DLLs are not in the repository (they come with the build's tools), so their part is checked only
  where they are: each file's version is the one VERSION.txt names, and SDL3.dll is there beside an SDL2.dll that
  needs it.

python -I -B tests/test_steam_controller_hint.py
"""
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAD = ROOT / "host" / "pad_sdl.c"
SDL = ROOT / "third_party" / "sdl2"


def hint_asked():
    text = PAD.read_text(encoding="utf-8")
    m = re.search(r"static int pads_start\(void\) \{(.*?)\n\}", text, re.S)
    if not m:
        raise SystemExit("host/pad_sdl.c: no pads_start")
    body = m.group(1)
    hint = body.find('hos_sdl_hint("SDL_JOYSTICK_HIDAPI_STEAM", "1")')
    init = body.find("hos_sdl_init(")
    if hint < 0:
        raise SystemExit("pads_start does not ask SDL for its Steam Controller driver (SDL_JOYSTICK_HIDAPI_STEAM): "
                         "without Steam the first Steam Controller is not a controller to the game")
    if init < 0 or hint > init:
        raise SystemExit("pads_start sets SDL_JOYSTICK_HIDAPI_STEAM after SDL starts: SDL reads it when it starts")
    if "hos_sdl_hint_override(\"SDL_JOYSTICK_HIDAPI_STEAM\"" in body:
        raise SystemExit("SDL_JOYSTICK_HIDAPI_STEAM is set over the environment's: a player can no longer turn it off")


def dll_version(path):
    """A DLL's file version, "2.32.74", from its version resource (VS_FIXEDFILEINFO: 0xFEEF04BD, then the structure's
    own version, then the file version's two halves)"""
    data = path.read_bytes()
    at = data.find(struct.pack("<I", 0xFEEF04BD))
    if at < 0:
        raise SystemExit("%s: no version resource" % path)
    ms, ls = struct.unpack_from("<II", data, at + 8)
    return "%d.%d.%d" % (ms >> 16, ms & 0xFFFF, ls >> 16)


def shipped():
    names = dict(re.findall(r"^(SDL[23]\.dll): \S+ ([0-9.]+)", (SDL / "VERSION.txt").read_text(encoding="utf-8"), re.M))
    if sorted(names) != ["SDL2.dll", "SDL3.dll"]:
        raise SystemExit("third_party/sdl2/VERSION.txt no longer names SDL2.dll and SDL3.dll with a version each")
    if not (SDL / "SDL2.dll").exists() and not (SDL / "SDL3.dll").exists():
        return "no SDL DLLs in this checkout (they come with the build's tools): their versions not checked"
    for name, want in sorted(names.items()):
        dll = SDL / name
        if not dll.exists():
            raise SystemExit("third_party/sdl2/%s is missing, and VERSION.txt names it (%s): the game would ship "
                             "without it" % (name, want))
        have = dll_version(dll)
        if have != want:
            raise SystemExit("third_party/sdl2/%s is version %s, and VERSION.txt names %s: the release would not "
                             "carry the SDL its notes say" % (name, have, want))
    return "the SDL DLLs here are the versions VERSION.txt names"


def main():
    faults, said = [], ""
    for part in (hint_asked, shipped):   # (both said in one run: neither fault hides the other)
        try:
            said = part() or said
        except SystemExit as e:
            faults.append(str(e))
    if faults:
        raise SystemExit("FAIL: " + "\nFAIL: ".join(faults))
    print("PASS: SDL's Steam Controller driver is asked for before SDL starts; " + said)


if __name__ == "__main__":
    main()
