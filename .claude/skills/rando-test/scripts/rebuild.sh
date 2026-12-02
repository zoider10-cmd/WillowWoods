#!/bin/bash
# rebuild.sh: the game rebuilt into the game folder from this checkout (nx2/make_game.py --update), keeping the translated
# C files so a function can be read after (%LOCALAPPDATA%/HookshotBuilder/sa/gen/code_*.c). About 1.5 to 2 minutes for a
# change to host/ or to nx2/oot_patches.py. Prints the patches applied, errors and the time; the whole log goes to
# $WORK/build.log. GAME as in run_headless.sh. Not while the game or the launcher is open.
set -u
GAME="${GAME:-/f/Games/OOT Remake Rando}"
WORK="${WORK:-${TEMP:-/tmp}/rando-test}"
WORK="$(cygpath -u "$WORK" 2>/dev/null || echo "$WORK")"
mkdir -p "$WORK"
if tasklist 2>/dev/null | grep -qi "hookshot.exe\|Mako Launcher\|Willow Woods Launcher"; then echo "the game or the launcher is running: not built"; exit 1; fi
root="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$root" || exit 1
# THE SHADERS (found 2026-12-02): the game prepares every shader again, about 20 minutes at its next start, when it was last
# built by the OTHER compiler. There are two: this checkout's llvm-mingw (the default here), and the one a published builder
# uses (its emsdk's clang with Microsoft's C++ library: HOOKSHOT_MSVC=1). The shader caches hold the C++ library in their
# stamp (gpu/vk/vk_shader.cpp translator_stamp), so a folder a builder made (the launcher's Update, a test copy made with
# build.py) keeps its shaders only if it is rebuilt the builder's way:
#   ROUTE=builder bash rebuild.sh          (BUILDER_TOOLS: a builder's tools folder; default the newest under
#                                           %LOCALAPPDATA%\Willow Woods\builders)
# Seen on a test copy, 2026-12-02: rebuilt so from this checkout it kept "47798 program keys". Say which route a folder was
# last built by before building into it, and don't switch without saying what it costs.
ROUTE="${ROUTE:-project}"
if [ "$ROUTE" = "builder" ]; then
  if [ -z "${BUILDER_TOOLS:-}" ]; then
    base="$(cygpath -u "$LOCALAPPDATA")/Willow Woods/builders"
    BUILDER_TOOLS="$(ls -d "$base"/*/HookshotBuilder/tools 2>/dev/null | sort -V | tail -1)"
  fi
  [ -f "$BUILDER_TOOLS/emsdk/upstream/bin/clang.exe" ] || { echo "no builder's tools at \"$BUILDER_TOOLS\" (BUILDER_TOOLS)"; exit 1; }
  echo "the builder's compiler route: $BUILDER_TOOLS"
  t="$(cygpath -w "$BUILDER_TOOLS")"
  clean_path="$(echo "$PATH" | tr ':' '\n' | grep -vi "llvm-mingw" | paste -sd: -)"
  HOOKSHOT_KEEP_BUILD_FILES=1 HOOKSHOT_MSVC=1 HOOKSHOT_MINGW= EMSDK="$t\\emsdk" RX_CPM="$t\\cpm" WGPU_NATIVE="$t\\wgpu-native" PATH="$clean_path" \
    "$BUILDER_TOOLS/python/python.exe" -I nx2/make_game.py --update "$(cygpath -w "$GAME")" ${NO_PREPARE:+--no-prepare-shaders} > "$WORK/build.log" 2>&1
else
  HOOKSHOT_KEEP_BUILD_FILES=1 PATH="$root/llvm-mingw/bin:$PATH" py -I nx2/make_game.py --update "$(cygpath -w "$GAME")" > "$WORK/build.log" 2>&1
fi
code=$?
echo "build exit $code (the log: $WORK/build.log)"
# (the button prompts' AssertionError is old and harmless: "the button prompts of other controllers were not made")
# (errors first: the patches' lines are many, and a failed compile's lines were cut off after them, 2026-11-19)
grep -E "error:|failed|@@error|the build took" "$WORK/build.log" | head -20
grep -E "^oot_patches: " "$WORK/build.log" | grep -v "WARNING: the model swap guards" | head -40
exit $code
