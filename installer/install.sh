#!/bin/sh
# ChordGlyph installer for macOS and Linux.
#
#   sh install.sh             normal install (works on any computer)
#   sh install.sh --gpu       use an NVIDIA graphics card (Linux only)
#   sh install.sh --update    update an existing install (the app's Update
#                             button runs this), then reopen ChordGlyph
#
# Installs into your user folder. No admin password needed. Installing over
# an existing copy is an update: charts, settings and the downloaded models
# are kept, and if anything fails the previous version is put back.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
# The app's Update button starts this from inside the old app folder, which
# the install replaces
cd "$HERE"

GPU=""
UPDATE=""
WAIT_PID=""
parse_args() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --gpu) GPU=1 ;;
            --update) UPDATE=1 ;;
            --wait-pid) shift; WAIT_PID=${1:-} ;;
        esac
        shift
    done
}
parse_args "$@"

if [ "$(uname)" = Darwin ]; then
    DEST="$HOME/Library/Application Support/ChordGlyph"
else
    DEST="${XDG_DATA_HOME:-$HOME/.local/share}/chordglyph"
fi

LOG="$DEST/install.log"
INFO="$DEST/install.json"
ISSUES_URL=https://github.com/Lawrence-Pearce/ChordGlyph/issues

# A value from install.json, written by the last install ("" if missing)
info() { sed -n "s/.*\"$1\": *\"\([^\"]*\)\".*/\1/p" "$INFO" 2>/dev/null | head -n 1; }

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
        if [ -n "$UPDATE" ]; then
            # the app opened this window: keep it open so the message can be read
            printf '\nPress Enter to close this window. '
            read -r _ || true
        fi
    elif [ -n "$UPDATE" ]; then
        printf '\nOpening ChordGlyph...\n'
        # the update was downloaded to a temporary folder: tidy it away
        case "$HERE" in */chordglyph-update-*) rm -rf "$HERE" ;; esac
        cd "$DEST"
        exec "$DEST/chordglyph"
    fi
    exit "$CODE"
fi

say() { printf '\n==> [%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
# The wrapper above prints where the log is and how to report the problem
fail() { printf '\nSorry, the install stopped: %s\n' "$*"; exit 1; }

# If the install stops after the old version was moved aside, put it back.
# Its libraries are restored from uv's cache, so this is quick.
DONE=""
rollback() {
    [ -z "$DONE" ] && [ -d "$DEST/app.old" ] || return 0
    printf '\nPutting the previous version back.\n'
    rm -rf "$DEST/app"
    mv "$DEST/app.old" "$DEST/app"
    if [ ! -d "$DEST/app/.venv" ] && [ -n "${UV:-}" ]; then
        (cd "$DEST/app" && "$UV" sync --frozen --no-dev --extra "$EXTRA" --python 3.11 \
            >/dev/null 2>&1) || echo "(Couldn't restore its libraries: run the installer again.)"
    fi
}
trap rollback EXIT

[ -d "$HERE/app" ] || fail "the 'app' folder is missing. Unzip the whole download first."

NEW_VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' "$HERE/app/pyproject.toml" | head -n 1)
OLD_VERSION=$(info version)

# Keep a GPU install on the GPU when updating without --gpu
EXTRA=cpu
if [ -n "$GPU" ] && [ "$(uname)" = Linux ]; then
    EXTRA=gpu
elif [ -z "$GPU" ] && [ "$(info extra)" = gpu ]; then
    EXTRA=gpu
fi

if [ -n "$WAIT_PID" ]; then
    say "Waiting for ChordGlyph to close"
    i=0
    while kill -0 "$WAIT_PID" 2>/dev/null; do
        i=$((i + 1))
        [ "$i" -le 30 ] || fail "ChordGlyph is still open. Close it, then run the update again."
        sleep 1
    done
fi

if [ -n "$UPDATE" ] || [ -d "$DEST/app" ]; then
    cat <<MSG
ChordGlyph update
-----------------
Updating ChordGlyph ${OLD_VERSION:-(an earlier version)} to $NEW_VERSION in:
$DEST
Your charts, settings and downloaded models are kept. Only the parts that
changed are downloaded, so this usually takes a minute or two.
MSG
else
    cat <<MSG
ChordGlyph installer
------------------
This downloads about 1.3 GB (the music-listening models and the bits they
need). On a normal connection that takes 5 to 20 minutes.
It installs to: $DEST
MSG
fi

say "About this computer (for the log)"
echo "System: $(uname -srm)"
if [ "$(uname)" = Darwin ]; then
    echo "macOS: $(sw_vers -productVersion 2>/dev/null || echo unknown)"
elif [ -r /etc/os-release ]; then
    echo "Distribution: $(. /etc/os-release && echo "${PRETTY_NAME:-unknown}")"
fi
echo "Installer folder: $HERE"
echo "Install folder: $DEST"
echo "Version: ${OLD_VERSION:-none} -> $NEW_VERSION ($EXTRA)"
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

# 2. Put the new app in place, keeping the old one until everything works.
# The libraries live in $DEST/venv, outside the app folder, so an update
# only downloads what changed. (Installs before 0.2.0 kept them in app/.venv.)
say "Copying ChordGlyph $NEW_VERSION"
mkdir -p "$DEST"
rm -rf "$DEST/app.new" "$DEST/app.old"
cp -R "$HERE/app" "$DEST/app.new"
[ -d "$DEST/app" ] && mv "$DEST/app" "$DEST/app.old"
mv "$DEST/app.new" "$DEST/app"
export UV_PROJECT_ENVIRONMENT="$DEST/venv"

say "Downloading libraries (this is the long bit on a first install)"
echo "It can sit quietly for several minutes before printing anything."
cd "$DEST/app"
"$UV" sync --frozen --no-dev --extra "$EXTRA" --python 3.11 || fail "downloading libraries failed (exit code $?). Check your internet connection and run the installer again; it carries on where it left off."

say "Checking the models (downloading them if needed)"
# Show the libraries' own output and a trace on a native crash: the log needs them
PYTHONFAULTHANDLER=1 PYTHONUNBUFFERED=1 TF_CPP_MIN_LOG_LEVEL=1 \
    "$UV" run --no-sync chordglyph-cli --download-models --verbosity 2 \
    || fail "the models didn't download (exit code $?)."

# A beat model the last version used and this one doesn't: remove it
NEW_CKPT=$("$UV" run --no-sync python -c "from chordglyph.config import Config; print(Config().beat_checkpoint)" 2>/dev/null || true)
OLD_CKPT=$(info beat_checkpoint)
case "$OLD_CKPT" in
    ""|*[!A-Za-z0-9_-]*) ;;
    "$NEW_CKPT") ;;
    *) "$UV" run --no-sync python -c "
import pathlib, sys, torch
old = pathlib.Path(torch.hub.get_dir(), 'checkpoints', 'beat_this-' + sys.argv[1] + '.ckpt')
if old.exists():
    old.unlink()
    print('Removed the old beat model:', old)
" "$OLD_CKPT" || true ;;
esac

# 3. Launcher, shortcut and what was installed
cat > "$DEST/chordglyph" <<LAUNCH
#!/bin/sh
cd "$DEST/app" && UV_PROJECT_ENVIRONMENT="$DEST/venv" CHORDGLYPH_HOME="$DEST" exec "$UV" run --no-sync chordglyph "\$@"
LAUNCH
chmod +x "$DEST/chordglyph"
cp "$DEST/app/src/chordglyph/web/static/favicon.svg" "$DEST/chordglyph.svg"

if [ "$(uname)" = Darwin ]; then
    mkdir -p "$HOME/Applications"
    SHORTCUT="$HOME/Applications/ChordGlyph.command"
    printf '#!/bin/sh\nexec "%s/chordglyph"\n' "$DEST" > "$SHORTCUT"
    chmod +x "$SHORTCUT"
    cp "$SHORTCUT" "$HOME/Desktop/ChordGlyph.command" 2>/dev/null || true
    # Give both the ChordGlyph icon instead of the plain script icon. Not
    # essential: if macOS refuses, they keep the plain one.
    osascript -l JavaScript -e '
        ObjC.import("AppKit");
        function run(argv) {
            var icon = $.NSImage.alloc.initWithContentsOfFile(argv[0]);
            for (var i = 1; i < argv.length; i++)
                $.NSWorkspace.sharedWorkspace.setIconForFileOptions(icon, argv[i], 0);
        }' "$DEST/app/src/chordglyph/web/static/chordglyph-512.png" \
        "$SHORTCUT" "$HOME/Desktop/ChordGlyph.command" >/dev/null 2>&1 || true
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

# Read by the app (to update) and by the next install
cat > "$INFO" <<JSON
{
  "version": "$NEW_VERSION",
  "extra": "$EXTRA",
  "uv": "$UV",
  "beat_checkpoint": "$NEW_CKPT",
  "platform": "$(uname)"
}
JSON

DONE=1
rm -rf "$DEST/app.old"

if [ -n "$UPDATE" ]; then
    say "Updated to ChordGlyph $NEW_VERSION"
else
    say "All done!"
    echo "Open $WHERE."
    echo "To remove it later, run: sh \"$DEST/uninstall.sh\""
fi
echo "The install log is in: $LOG"
