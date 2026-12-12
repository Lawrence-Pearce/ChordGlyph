#!/bin/sh
# ChordGlyph installer for macOS and Linux.
#
#   sh install.sh          normal install (works on any computer)
#   sh install.sh --gpu    use an NVIDIA graphics card (Linux only)
#
# Installs into your user folder. No admin password needed.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
EXTRA=cpu
[ "${1:-}" = "--gpu" ] && [ "$(uname)" = Linux ] && EXTRA=gpu

if [ "$(uname)" = Darwin ]; then
    DEST="$HOME/Library/Application Support/ChordGlyph"
else
    DEST="${XDG_DATA_HOME:-$HOME/.local/share}/chordglyph"
fi

say() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nSorry, the install stopped: %s\n' "$*" >&2; exit 1; }

[ -d "$HERE/app" ] || fail "the 'app' folder is missing. Unzip the whole download first."

cat <<MSG
ChordGlyph installer
------------------
This downloads about 1.3 GB (the music-listening models and the bits they
need). On a normal connection that takes 5 to 20 minutes.
It installs to: $DEST
MSG

# 1. uv: fetches the right Python and all the libraries for us
UV=$(command -v uv 2>/dev/null || true)
if [ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ]; then UV="$HOME/.local/bin/uv"; fi
if [ -z "$UV" ]; then
    say "Getting uv (the tool that installs everything else)"
    if command -v curl >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh
    else
        fail "this computer has neither curl nor wget to download with."
    fi
    UV="$HOME/.local/bin/uv"
    [ -x "$UV" ] || fail "uv didn't install. Check your internet connection and try again."
fi

# 2. Copy the app and install its libraries
say "Copying ChordGlyph"
mkdir -p "$DEST"
rm -rf "$DEST/app"
cp -R "$HERE/app" "$DEST/app"

say "Downloading libraries (this is the long bit)"
cd "$DEST/app"
"$UV" sync --frozen --no-dev --extra "$EXTRA" --python 3.11 || fail "downloading libraries failed. Check your internet connection and run the installer again; it carries on where it left off."

say "Downloading the models"
"$UV" run --no-sync chordglyph-cli --download-models || fail "the models didn't download."

# 3. Launcher and shortcut
cat > "$DEST/chordglyph" <<LAUNCH
#!/bin/sh
cd "$DEST/app" && exec "$UV" run --no-sync chordglyph "\$@"
LAUNCH
chmod +x "$DEST/chordglyph"
cp "$DEST/app/src/chordglyph/web/static/favicon.svg" "$DEST/chordglyph.svg"

if [ "$(uname)" = Darwin ]; then
    mkdir -p "$HOME/Applications"
    SHORTCUT="$HOME/Applications/ChordGlyph.command"
    printf '#!/bin/sh\nexec "%s/chordglyph"\n' "$DEST" > "$SHORTCUT"
    chmod +x "$SHORTCUT"
    cp "$SHORTCUT" "$HOME/Desktop/ChordGlyph.command" 2>/dev/null || true
    WHERE="ChordGlyph on your Desktop (also in your Applications folder in your home folder)"
else
    APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$APPS"
    SHORTCUT="$APPS/chordglyph.desktop"
    cat > "$SHORTCUT" <<DESKTOP
[Desktop Entry]
Type=Application
Name=ChordGlyph
Comment=Chord charts for your Rockbox player
Exec="$DEST/chordglyph"
Icon=$DEST/chordglyph.svg
Terminal=true
Categories=Audio;Music;
DESKTOP
    WHERE="ChordGlyph in your applications menu"
fi

cat > "$DEST/uninstall.sh" <<UNINSTALL
#!/bin/sh
# Removes ChordGlyph. Your music and the charts it made are left alone.
rm -f "$SHORTCUT" "$HOME/Desktop/ChordGlyph.command"
rm -rf "$DEST"
echo "ChordGlyph has been removed."
UNINSTALL
chmod +x "$DEST/uninstall.sh"

say "All done!"
echo "Open $WHERE."
echo "To remove it later, run: sh \"$DEST/uninstall.sh\""
