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

LOG="$DEST/install.log"
ISSUES_URL=https://github.com/Lawrence-Pearce/ChordGlyph/issues

# Run the whole install again with its output going to the screen and to
# install.log. sh has no pipefail, so the exit code comes back through a file.
if [ -z "${CHORDGLYPH_INSTALL_LOGGING:-}" ]; then
    mkdir -p "$DEST"
    STATUS="$DEST/.install-status"
    rm -f "$STATUS"
    { CHORDGLYPH_INSTALL_LOGGING=1 sh "$HERE/$(basename "$0")" "$@"; echo $? > "$STATUS"; } 2>&1 | tee "$LOG"
    CODE=$(cat "$STATUS" 2>/dev/null || echo 1)
    rm -f "$STATUS"
    # Here rather than in fail(), so a step that stops the install without
    # calling fail() (set -e) still points at the log
    if [ "$CODE" -ne 0 ]; then
        printf '\nA log of everything above is in: %s\n' "$LOG"
        # PRERELEASE: remove this note at release
        cat <<NOTE

ChordGlyph is still pre-release, so some computers aren't tested yet. Please
open an issue at $ISSUES_URL
and attach install.log (it shows your system version and folder names, but
nothing else about you or your music).
NOTE
        # END PRERELEASE
    fi
    exit "$CODE"
fi

say() { printf '\n==> [%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
# The wrapper above prints where the log is and how to report the problem
fail() { printf '\nSorry, the install stopped: %s\n' "$*"; exit 1; }

[ -d "$HERE/app" ] || fail "the 'app' folder is missing. Unzip the whole download first."

cat <<MSG
ChordGlyph installer
------------------
This downloads about 1.3 GB (the music-listening models and the bits they
need). On a normal connection that takes 5 to 20 minutes.
It installs to: $DEST
MSG

say "About this computer (for the log)"
echo "System: $(uname -srm)"
if [ "$(uname)" = Darwin ]; then
    echo "macOS: $(sw_vers -productVersion 2>/dev/null || echo unknown)"
elif [ -r /etc/os-release ]; then
    echo "Distribution: $(. /etc/os-release && echo "${PRETTY_NAME:-unknown}")"
fi
echo "Installer folder: $HERE"
echo "Install folder: $DEST"
echo "Free space: $(df -h "$DEST" 2>/dev/null | awk 'NR==2 {print $4}')"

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
echo "uv: $UV ($("$UV" --version 2>&1))"

# 2. Copy the app and install its libraries
say "Copying ChordGlyph"
mkdir -p "$DEST"
rm -rf "$DEST/app"
cp -R "$HERE/app" "$DEST/app"

say "Downloading libraries (this is the long bit)"
echo "It can sit quietly for several minutes before printing anything."
cd "$DEST/app"
"$UV" sync --frozen --no-dev --extra "$EXTRA" --python 3.11 || fail "downloading libraries failed (exit code $?). Check your internet connection and run the installer again; it carries on where it left off."

say "Downloading the models"
# Show the libraries' own output and a trace on a native crash: the log needs them
PYTHONFAULTHANDLER=1 PYTHONUNBUFFERED=1 TF_CPP_MIN_LOG_LEVEL=1 \
    "$UV" run --no-sync chordglyph-cli --download-models --verbosity 2 \
    || fail "the models didn't download (exit code $?)."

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
echo "The install log is in: $LOG"
