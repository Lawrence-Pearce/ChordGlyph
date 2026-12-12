#!/bin/sh
# ChordBox installer for macOS and Linux.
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
    DEST="$HOME/Library/Application Support/ChordBox"
else
    DEST="${XDG_DATA_HOME:-$HOME/.local/share}/chordbox"
fi

say() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nSorry, the install stopped: %s\n' "$*" >&2; exit 1; }

[ -d "$HERE/app" ] || fail "the 'app' folder is missing. Unzip the whole download first."

cat <<MSG
ChordBox installer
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
say "Copying ChordBox"
mkdir -p "$DEST"
rm -rf "$DEST/app"
cp -R "$HERE/app" "$DEST/app"

say "Downloading libraries (this is the long bit)"
cd "$DEST/app"
"$UV" sync --frozen --no-dev --extra "$EXTRA" --python 3.11 || fail "downloading libraries failed. Check your internet connection and run the installer again; it carries on where it left off."

say "Downloading the models"
"$UV" run --no-sync chordbox-cli --download-models || fail "the models didn't download."

# 3. Launcher and shortcut
cat > "$DEST/chordbox" <<LAUNCH
#!/bin/sh
cd "$DEST/app" && exec "$UV" run --no-sync chordbox "\$@"
LAUNCH
chmod +x "$DEST/chordbox"
cp "$DEST/app/src/chordbox/web/static/favicon.svg" "$DEST/chordbox.svg"

if [ "$(uname)" = Darwin ]; then
    mkdir -p "$HOME/Applications"
    SHORTCUT="$HOME/Applications/ChordBox.command"
    printf '#!/bin/sh\nexec "%s/chordbox"\n' "$DEST" > "$SHORTCUT"
    chmod +x "$SHORTCUT"
    cp "$SHORTCUT" "$HOME/Desktop/ChordBox.command" 2>/dev/null || true
    WHERE="ChordBox on your Desktop (also in your Applications folder in your home folder)"
else
    APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$APPS"
    SHORTCUT="$APPS/chordbox.desktop"
    cat > "$SHORTCUT" <<DESKTOP
[Desktop Entry]
Type=Application
Name=ChordBox
Comment=Chord charts for your Rockbox player
Exec="$DEST/chordbox"
Icon=$DEST/chordbox.svg
Terminal=true
Categories=Audio;Music;
DESKTOP
    WHERE="ChordBox in your applications menu"
fi

cat > "$DEST/uninstall.sh" <<UNINSTALL
#!/bin/sh
# Removes ChordBox. Your music and the charts it made are left alone.
rm -f "$SHORTCUT" "$HOME/Desktop/ChordBox.command"
rm -rf "$DEST"
echo "ChordBox has been removed."
UNINSTALL
chmod +x "$DEST/uninstall.sh"

say "All done!"
echo "Open $WHERE."
echo "To remove it later, run: sh \"$DEST/uninstall.sh\""
