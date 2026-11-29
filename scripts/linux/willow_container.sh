#!/bin/bash
# Willow Woods' Linux package, made in an Ubuntu 22.04 container with Podman, as an ordinary user. It uploads nothing.
#
#   scripts/linux/willow_container.sh <new folder for the result>
#
# No folder of this PC is shared with the container (no -v, no --mount), and no protection is turned off: SELinux stays on, it
# has no capabilities, and can gain none. What goes in is a fresh copy of the current commit, without its history. What comes
# out is /out alone. It downloads from Docker Hub (Ubuntu), Ubuntu and its toolchain PPA, tools.lock's servers, GitHub, PyPI,
# ffmpeg.org and videolan.org. scripts/linux/docker.sh is not used: it shares the whole checkout, with SELinux's labels off.
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=${1:?the new folder for the result}
[ "$(id -u)" != 0 ] || { echo "run this as your own user, not as root"; exit 1; }
[ "$(podman info --format '{{.Host.Security.Rootless}}')" = true ] || { echo "Podman is not rootless here"; exit 1; }
[ ! -e "$OUT" ] || { echo "$OUT is there already"; exit 1; }
git diff --quiet HEAD || { echo "there are changes that are not in a commit"; exit 1; }
VERSION="$(head -1 VERSION)-test.$(git rev-parse --short=8 HEAD)"
NAME=willow-package-$$
mkdir -p "$HOME/.cache"
TMP=$(mktemp -d "$HOME/.cache/willow-package.XXXXXX")
trap 'podman rm -f "$NAME" >/dev/null 2>&1 || true; rm -rf "$TMP"' EXIT

# (a copy of the commit alone: no ignored or untracked file, such as share/ or work/, no history, and no address to come back to)
git clone -q --depth 1 --no-tags "file://$PWD" "$TMP/src"
git -C "$TMP/src" remote remove origin
rm -rf "$TMP/src/.git/logs" "$TMP/src/.git/FETCH_HEAD"
[ "$(git -C "$TMP/src" rev-parse HEAD)" = "$(git rev-parse HEAD)" ] || { echo "the copy is not the current commit"; exit 1; }
mkdir "$TMP/context"   # (empty: building the images is given no files)

podman build -t localhost/willow-linux-base -f scripts/linux/Dockerfile "$TMP/context"
podman build --pull=never -t localhost/willow-linux-build -f scripts/linux/Dockerfile.willow "$TMP/context"
podman create --name "$NAME" --pull=never --cap-drop=all --security-opt=no-new-privileges --pids-limit=4096 \
    -e HOOKSHOT_VERSION="$VERSION" localhost/willow-linux-build bash /src/scripts/linux/willow_build.sh >/dev/null
tar -C "$TMP/src" --owner=0 --group=0 --numeric-owner -cf - . | podman cp - "$NAME:/src"
podman start --attach "$NAME"
mkdir -p "$OUT"
podman cp "$NAME:/out/." "$OUT"
(cd "$OUT" && sha256sum -c SHA256SUMS)
echo "made in $OUT"
