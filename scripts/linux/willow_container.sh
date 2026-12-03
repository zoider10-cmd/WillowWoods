#!/bin/bash
# Willow Woods' Linux package, made in an Ubuntu 22.04 container with Podman, as an ordinary user. It uploads nothing.
#
#   scripts/linux/willow_container.sh <new folder for the result>
#
# No folder of this PC is shared with the container (no -v, no --mount), and no protection is turned off: SELinux stays on, it
# has no capabilities, and can gain none. What goes in is a fresh copy of the current commit's files, without its history, the
# notes in share/ (some are in git) and the test saves in assets/saves. What comes out is /out alone. It downloads from Docker Hub (Ubuntu), Ubuntu and its toolchain PPA, tools.lock's servers, GitHub, PyPI,
# ffmpeg.org and videolan.org. scripts/linux/docker.sh is not used: it shares the whole checkout, with SELinux's labels off.
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=${1:?the new folder for the result}
[ "$(id -u)" != 0 ] || { echo "run this as your own user, not as root"; exit 1; }
[ "$(podman info --format '{{.Host.Security.Rootless}}')" = true ] || { echo "Podman is not rootless here"; exit 1; }
[ ! -e "$OUT" ] || { echo "$OUT is there already"; exit 1; }
git diff --quiet HEAD || { echo "there are changes that are not in a commit"; exit 1; }
# (WILLOW_RELEASE=1: the release's own name, VERSION's line alone, for the package that is published; any other is a test's)
VERSION="$(head -1 VERSION)"
[ "${WILLOW_RELEASE:-}" = 1 ] || VERSION="$VERSION-test.$(git rev-parse --short=8 HEAD)"
NAME=willow-package-$$
mkdir -p "$HOME/.cache"
TMP=$(mktemp -d "$HOME/.cache/willow-package.XXXXXX")
trap 'podman rm -f "$NAME" >/dev/null 2>&1 || true; rm -rf "$TMP"' EXIT

# (the commit's files alone: none that is ignored or not in git, such as work/. Then a new repository of them, without
# share/ and assets/saves even in its history: what the package is checked against)
git clone -q --depth 1 --no-tags "file://$PWD" "$TMP/src"
COMMIT=$(git rev-parse HEAD)
[ "$(git -C "$TMP/src" rev-parse HEAD)" = "$COMMIT" ] || { echo "the copy is not the current commit"; exit 1; }
rm -rf "$TMP/src/.git" "$TMP/src/share" "$TMP/src/assets/saves"
git -C "$TMP/src" init -q
git -C "$TMP/src" add -A -f
git -C "$TMP/src" -c user.name=willow -c user.email=willow@localhost -c commit.gpgsign=false commit -q --no-verify -m "$COMMIT"
for gone in share work assets/saves build-linux; do
    [ ! -e "$TMP/src/$gone" ] || { echo "$gone must not go in"; exit 1; }
done
# (WILLOW_LOOK=1: the copy is made and shown, and no container is)
if [ -n "${WILLOW_LOOK:-}" ]; then
    echo "the copy of $COMMIT as $VERSION, $(git -C "$TMP/src" ls-files | wc -l) files:"
    git -C "$TMP/src" ls-files
    exit 0
fi
mkdir "$TMP/context"   # (empty: building the images is given no files)

podman build -t localhost/willow-linux-base -f scripts/linux/Dockerfile "$TMP/context"
podman build --pull=never -t localhost/willow-linux-build -f scripts/linux/Dockerfile.willow "$TMP/context"
podman create --name "$NAME" --pull=never --cap-drop=all --security-opt=no-new-privileges --pids-limit=4096 \
    -e HOOKSHOT_VERSION="$VERSION" -e WILLOW_COMMIT="$COMMIT" localhost/willow-linux-build bash /src/scripts/linux/willow_build.sh >/dev/null
tar -C "$TMP/src" --owner=0 --group=0 --numeric-owner -cf - . | podman cp - "$NAME:/src"
podman start --attach "$NAME"
mkdir -p "$OUT"
podman cp "$NAME:/out/." "$OUT"
(cd "$OUT" && sha256sum -c SHA256SUMS)
echo "made in $OUT"
