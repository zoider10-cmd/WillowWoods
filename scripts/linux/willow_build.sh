#!/bin/bash
# Inside the container (scripts/linux/willow_container.sh), in a fresh copy of one commit: Willow Woods' Linux AppImage, and
# the source of the compiled parts it carries from Ubuntu and FFmpeg, in /out. It builds no game, and there is none to read.
#
# The compiler, FFmpeg, SDL2 and the headers are tools.lock's, each checked by its SHA-256. The sysroot is this system's own:
# tools.lock's has no licences, and doesn't say which packages it was made of, so its source can't be given with it.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -z "$(git status --porcelain --untracked-files=all)" ] || { echo "this is not a clean copy of a commit:"; git status --short; exit 1; }
# (made by playing the game: not to be shared unless the owner decides so. appimage.sh would take it)
[ ! -e work ] || { echo "work/ must not be here"; exit 1; }
export HOOKSHOT_VERSION="${HOOKSHOT_VERSION:?the version to give it}"
: "${WILLOW_COMMIT:?the commit it is made of}"   # (the copy here is a repository of its own)
export DEPS=$PWD/build-linux/deps TOOLS=$PWD/build-linux/tools
# (root here has no capabilities: it can't give a file to another user, as tar does by itself when it is root)
export TAR_OPTIONS=--no-same-owner
OUT=${OUT:-/out}
mkdir -p "$OUT"

scripts/linux/deps.sh sysroot
PY=$DEPS/python/bin/python3
"$PY" -I -B scripts/linux/willow_package.py licences "$DEPS/sysroot"
"$PY" -I -B scripts/tools.py install "$TOOLS" --system linux-x64 --cache "$PWD/build-linux/tools-cache" --only emsdk ffmpeg sdl2 cpm
rm -rf "$TOOLS/usr/lib/hookshot/sysroot"
cp -a "$DEPS/sysroot" "$TOOLS/usr/lib/hookshot/sysroot"

# ---- the source, at the very versions: of Ubuntu's packages with compiled code in the sysroot, and of FFmpeg and dav1d ----
SRC=$PWD/build-linux/sources
rm -rf "$SRC" && mkdir -p "$SRC/ubuntu" "$SRC/ffmpeg"
cp "$DEPS/sysroot/licenses/PACKAGES.tsv" scripts/linux/deps.sh scripts/linux/Dockerfile "$SRC/"
awk -F '\t' '$5 == "compiled" { print $3 "=" $4 }' "$SRC/PACKAGES.tsv" | sort -u > "$SRC/ubuntu/WANTED"
[ -s "$SRC/ubuntu/WANTED" ] || { echo "no source package is known for the sysroot"; exit 1; }
# (_apt is another user, which this container may not become)
while read -r p; do
    (cd "$SRC/ubuntu" && apt-get -o APT::Sandbox::User=root source --download-only "$p")
done < "$SRC/ubuntu/WANTED"
value() { sed -n "s/^$1=//p" scripts/linux/deps.sh; }
curl -fL --retry 5 --proto '=https' -o "$SRC/ffmpeg/ffmpeg.tar.xz" "https://ffmpeg.org/releases/ffmpeg-$(value FFMPEG_VER).tar.xz"
echo "$(value FFMPEG_SHA256)  $SRC/ffmpeg/ffmpeg.tar.xz" | sha256sum -c -
curl -fL --retry 5 --proto '=https' -o "$SRC/ffmpeg/dav1d.tar.gz" \
    "https://code.videolan.org/videolan/dav1d/-/archive/$(value DAV1D_VER)/dav1d-$(value DAV1D_VER).tar.gz"
# (a tag's archive is made on demand: checked by what it unpacks to, as deps.sh's tree_is does)
mkdir "$SRC/dav1d-check" && tar -xzf "$SRC/ffmpeg/dav1d.tar.gz" -C "$SRC/dav1d-check" --strip-components=1
got=$(cd "$SRC/dav1d-check" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1)
[ "$got" = "$(value DAV1D_TREE)" ] || { echo "dav1d's source is not the expected one"; exit 1; }
rm -rf "$SRC/dav1d-check"
tar -C "$SRC" -cf "$OUT/WillowWoods-Linux-sources.tar" .

# ---- the AppImage: the project's own, made Willow Woods' and checked before it is packed ----
TOOLS_READY=1 APPDIR_FINISH=scripts/linux/willow_package.py APPIMAGE_OUT=$OUT/WillowWoods-Linux-x86_64.AppImage \
    scripts/linux/appimage.sh
[ -z "$(git status --porcelain --untracked-files=all)" ] || { echo "the build changed the commit's files:"; git status --short; exit 1; }
BUNDLED=1 scripts/linux/check_player_build.sh "$OUT/WillowWoods-Linux-x86_64.AppImage"
echo "$WILLOW_COMMIT" > "$OUT/COMMIT"
(cd "$OUT" && sha256sum WillowWoods-Linux-x86_64.AppImage WillowWoods-Linux-sources.tar COMMIT > SHA256SUMS && cat SHA256SUMS)
