#!/bin/sh
# Add the ChordGlyph chord_player plugin to a Rockbox source tree.
#
#   plugin/integrate.sh /path/to/rockbox
#
# Copies chord_player.c into apps/plugins/ and registers it so that:
#   - it is built for every target with a bitmap LCD (SOURCES),
#   - it is installed to .rockbox/rocks/apps/ (CATEGORIES),
#   - selecting a .chord file in the file browser opens it (viewers.config).
# Safe to run more than once: each line is only added if it's missing.
set -eu

ROCKBOX=${1:?usage: integrate.sh /path/to/rockbox}
HERE=$(cd "$(dirname "$0")" && pwd)
PLUGINS="$ROCKBOX/apps/plugins"

[ -f "$PLUGINS/SOURCES" ] || { echo "error: $ROCKBOX doesn't look like a Rockbox tree" >&2; exit 1; }

cp "$HERE/chord_player.c" "$PLUGINS/chord_player.c"

# SOURCES: next to lrcplayer.c, so it lands in the same #ifdef (bitmap LCD) block.
if ! grep -qx 'chord_player.c' "$PLUGINS/SOURCES"; then
    grep -qx 'lrcplayer.c' "$PLUGINS/SOURCES" || { echo "error: lrcplayer.c not found in SOURCES" >&2; exit 1; }
    awk '{ print } $0 == "lrcplayer.c" { print "chord_player.c" }' "$PLUGINS/SOURCES" \
        > "$PLUGINS/SOURCES.tmp" && mv "$PLUGINS/SOURCES.tmp" "$PLUGINS/SOURCES"
fi

grep -qx 'chord_player,apps' "$PLUGINS/CATEGORIES" \
    || echo 'chord_player,apps' >> "$PLUGINS/CATEGORIES"

grep -q '^chord,' "$PLUGINS/viewers.config" \
    || echo 'chord,apps/chord_player,1' >> "$PLUGINS/viewers.config"

echo "chord_player added to $ROCKBOX"
