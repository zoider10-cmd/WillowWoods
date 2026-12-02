"""What the shader caches are good for: the shader translator's sources, and the stamp made of them.

nx2/build.py compiles the stamp into the renderer (HOOKSHOT_SHADER_STAMP), where translator_stamp (gpu/vk/vk_shader.cpp) folds
in what the translator is told of the GPU and the environment, and the sizes and C++ library of the records. The program cache
(hookshot_programs.bin), the prepare record and the Vulkan pipeline cache files are dropped whole when it changes, and every
player translates every program again at the next start, so the stamp holds the sources that can change a translated program:

- gpu/vk/eden, gpu/vk/sirit and gpu/vk/compat, every file: Eden's recompiler, the SPIR-V emitter and what they are built with;
- vk_shader.cpp: what drives them (the environment they read, the passes, the program keys and the answers kept with them);
- vk_bank.cpp: the driver constant banks c0 and c2 the translation reads constants from;
- vk_state.h: NvnState, which those two read (its arrays and its defaults: the seeds are translated from a blank one).

Not vk_api.h. The translator reaches the host through MkwVkHost's gpu_read, gpu_guest, guest_base and guest_size, which carry the
game's memory, and depth_minus_w, whose answer translator_stamp holds itself: what they answer is the host's code (host/), which
the stamp never held, and a change to how they are called changes vk_shader.cpp or vk_bank.cpp. The NVN types NvnState is made of
are gpu/render/rx_nvn.h's, which vk_api.h includes but which the stamp never held either. The rest of vk_api.h (MKWVK_API_VERSION,
the menu's option ids, the controls, the prompts, MkwVkRenderer) the translator does not use, and the menu, input and audio rows
added there made every player translate every program again.

Files are stamped with Windows line ends as Unix ones, otherwise byte for byte, comments included. scripts/dev_packs.py prepares
a runtime again by the same files (stamped), and nx2/bake.py, nx2/bake_mimo.py and nx2/bake_ds/bake_all.py stamp their banks
with stamp().

THE PIN (Willow Woods, 2026-12-02; the owner: "20 minutes is a long time for an update"). The sources' own stamp moves with
any edit, a comment or a log line too: v0.1.10 to v0.1.11 changed two lines of vk_shader.cpp (a log counter) and every
player prepared every shader again, about 20 minutes. So the stamp the build uses is pinned: PIN_STAMP, good for the sources
whose own stamp is PIN_SOURCES. While the sources are those, stamp() is PIN_STAMP. When a stamped file changes, stamp() goes
back to the sources' own stamp (never an old cache read by a new translator), tests/test_translator_pin.py fails, and whoever
made the change decides, once:

    python nx2/translator_files.py keep "<why the change does not alter any translated program>"
        the edit changes no SPIR-V the translator makes (a comment, a log line, a counter): PIN_STAMP stays, PIN_SOURCES
        becomes the new sources'. Players keep their shaders.
    python nx2/translator_files.py new
        the edit can change a translated program (or you are not sure): PIN_STAMP and PIN_SOURCES become the new sources'.
        Every player prepares again at the next start.
    python nx2/translator_files.py show
        the pin, the sources' own stamp and whether they agree.

When in doubt it is "new": a wrong "keep" leaves players with programs the old translator made. The pin is in this file so
that it goes wherever the stamp's own code goes (the builder's zip, a dev pack's check of this file).
"""
import hashlib
import os

PIN_STAMP = "ecc90db34cb9814a"     # (what the build uses while the sources are the ones below: v0.1.11's)
PIN_SOURCES = "ecc90db34cb9814a"   # (the sources' own stamp the pin was last decided for)
# (each "keep", newest last: the sources' stamp it was decided for and why)
PIN_KEPT = (
)

DIRS = ("eden", "sirit", "compat")                       # (gpu/vk/<dir>/: every file below)
FILES = ("vk_shader.cpp", "vk_bank.cpp", "vk_state.h")   # (gpu/vk/<file>: after the folders' files, in this order)


def files(vk):
    """The stamped files below gpu/vk (vk), in the stamp's order: the folders' files sorted, then FILES as listed (appended,
    not sorted in: docs/BAKE.md's stamp trap)"""
    found = [os.path.join(d, f) for top in DIRS for d, _, fs in os.walk(os.path.join(vk, top)) for f in fs]
    return sorted(found) + [os.path.join(vk, n) for n in FILES]


def stamped(rel):
    """Whether a path relative to the checkout (gpu/vk/..., / separated) is one of the stamp's"""
    return rel.startswith(tuple("gpu/vk/%s/" % d for d in DIRS)) or rel in tuple("gpu/vk/" + f for f in FILES)


def sources(vk):
    """The sources' own stamp, 16 hex digits, for the translator below gpu/vk (vk): it moves with every byte of them"""
    h = hashlib.sha1(usedforsecurity=False)
    for f in files(vk):
        with open(f, "rb") as src:
            h.update(os.path.relpath(f, vk).replace("\\", "/").encode() + src.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def stamp(vk):
    """HOOKSHOT_SHADER_STAMP's 16 hex digits for the translator below gpu/vk (vk): PIN_STAMP while the sources are the ones
    it was decided for (PIN_SOURCES), else the sources' own stamp (THE PIN, above)"""
    own = sources(vk)
    return PIN_STAMP if own == PIN_SOURCES else own


def main(argv):
    """show, keep "<why>" or new (THE PIN, above); --vk <folder> for another gpu/vk than this checkout's"""
    import re
    here = os.path.dirname(os.path.abspath(__file__))
    args = list(argv)
    vk = os.path.join(here, "..", "gpu", "vk")
    if "--vk" in args:
        at = args.index("--vk")
        vk = args[at + 1]
        del args[at:at + 2]
    what = args[0] if args else "show"
    own = sources(vk)
    if what == "show":
        print("pinned stamp %s, decided for sources %s; the sources now: %s" % (PIN_STAMP, PIN_SOURCES, own))
        print("the build uses %s: %s" % (stamp(vk), "the pin" if own == PIN_SOURCES else
                                         "the sources' own stamp, NOT the pin: decide with keep or new"))
        return 0 if own == PIN_SOURCES else 1
    if what not in ("keep", "new") or (what == "keep" and (len(args) < 2 or len(args[1].strip()) < 10)):
        print('usage: translator_files.py show | keep "<why no translated program changes>" | new   [--vk <gpu/vk>]')
        return 2
    if own == PIN_SOURCES:
        print("the sources are the ones the pin was decided for: nothing to decide")
        return 0
    path = os.path.abspath(__file__)
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    eol = "\r\n" if "\r\n" in text else "\n"

    def put(name, value, text):
        new, n = re.subn(r'(?m)^%s = "[0-9a-f]{16}"' % name, '%s = "%s"' % (name, value), text)
        if n != 1:
            raise SystemExit("%s was not found once in %s" % (name, path))
        return new
    text = put("PIN_SOURCES", own, text)
    if what == "new":
        text = put("PIN_STAMP", own, text)
        print("a NEW stamp, %s: every player prepares the shaders again at the next start" % own)
    else:
        why = args[1].strip().replace("\\", "/").replace('"', "'")
        mark = "PIN_KEPT = (" + eol
        if text.count(mark) != 1:
            raise SystemExit("PIN_KEPT was not found once in %s" % path)
        end = text.index(")", text.index(mark) + len(mark))
        text = text[:end] + '    ("%s", "%s"),%s' % (own, why, eol) + text[end:]
        print("the stamp stays %s for the sources %s: players keep their shaders" % (PIN_STAMP, own))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
