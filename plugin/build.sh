#!/bin/sh
# Build chord_player for one Rockbox target.
#
#   plugin/build.sh stable|daily TARGET [OUTDIR]
#
# stable: writes chord_player-TARGET-rockbox-<version>.rock
# daily:  also writes rockbox-TARGET-chordglyph-<sha>.zip, a full Rockbox
#         install with the plugin included
#
# Needs the ARM toolchain for that Rockbox version on PATH (build it with
# tools/rockboxdev.sh --target=a from the same version), plus git, make,
# perl and zip. The Rockbox source goes in $ROCKBOX_SRC (default:
# .rockbox-src/<stable|daily> in the repo root).
set -eu

KIND=${1:?usage: build.sh stable|daily TARGET [OUTDIR]}
TARGET=${2:?usage: build.sh stable|daily TARGET [OUTDIR]}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${3:-$HERE/../dist}
. "$HERE/rockbox-refs.env"

case "$KIND" in
    stable) REF=$STABLE_REF ;;
    daily)  REF=$DAILY_REF ;;
    *) echo "error: first argument must be stable or daily" >&2; exit 1 ;;
esac

SRC=${ROCKBOX_SRC:-$HERE/../.rockbox-src/$KIND}
if [ ! -d "$SRC/.git" ]; then
    # GitHub mirror of git.rockbox.org: allows a shallow fetch of one commit
    git init -q "$SRC"
    git -C "$SRC" remote add origin https://github.com/Rockbox/rockbox.git
fi
git -C "$SRC" fetch -q --depth 1 origin "$REF"
git -C "$SRC" checkout -q --force FETCH_HEAD
git -C "$SRC" clean -qfdx

"$HERE/integrate.sh" "$SRC"

BUILD="$SRC/build-$TARGET"
rm -rf "$BUILD"
mkdir -p "$BUILD" "$OUT"
OUT=$(cd "$OUT" && pwd)
cd "$BUILD"
../tools/configure --target="$TARGET" --type=n >/dev/null
make -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)"

if [ ! -f apps/plugins/chord_player.rock ]; then
    echo "error: chord_player.rock wasn't built for $TARGET" >&2
    exit 1
fi

if [ "$KIND" = stable ]; then
    cp apps/plugins/chord_player.rock "$OUT/chord_player-$TARGET-rockbox-$STABLE_VERSION.rock"
else
    SHORT=$(git -C "$SRC" rev-parse --short=10 HEAD)
    cp apps/plugins/chord_player.rock "$OUT/chord_player-$TARGET-rockbox-$SHORT.rock"
    make zip >/dev/null
    cp rockbox.zip "$OUT/rockbox-$TARGET-chordglyph-$SHORT.zip"
fi
echo "built $KIND $TARGET -> $OUT"
