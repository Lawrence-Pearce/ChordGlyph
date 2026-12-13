"""Finding out about new versions of ChordGlyph, and updating to one.

Nothing here runs by itself. The window asks for `check()` when it opens (at
most once a day, and only if the person hasn't turned that off), and
`prepare()` only runs when they press Update. Updating hands over to the new
version's own installer in update mode, which keeps the previous version if
anything goes wrong.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from . import __version__
from .plugin_install import RELEASES_URL, InstallError, _get, expected_sha256, latest_release


def parse_version(text: str) -> tuple[int, ...] | None:
    """(0, 2, 0) from "v0.2.0" or "0.2.0"; None for anything else."""
    match = re.fullmatch(r"v?(\d+(?:\.\d+)*)", text.strip())
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def is_newer(latest: str, current: str) -> bool:
    new, old = parse_version(latest), parse_version(current)
    if new is None or old is None:
        return False
    width = max(len(new), len(old))
    return new + (0,) * (width - len(new)) > old + (0,) * (width - len(old))


def install_home() -> Path | None:
    """The install folder when this copy came from the installer (its
    launcher sets CHORDGLYPH_HOME), or None when run from source."""
    home = os.environ.get("CHORDGLYPH_HOME")
    if home and (Path(home) / "install.json").is_file():
        return Path(home)
    return None


def zip_name(tag: str) -> str:
    return f"ChordGlyph-{tag}.zip"


def check(release=None) -> dict:
    """What the window's update notice needs. Raises InstallError if GitHub
    can't be reached."""
    if release is None:
        try:
            release = latest_release()
        except (OSError, ValueError) as e:
            raise InstallError(f"Couldn't check for updates ({e}).", RELEASES_URL) from e
    tag = str(release.get("tag_name", ""))
    has_zip = any(a.get("name") == zip_name(tag) for a in release.get("assets", []))
    return {
        "current": __version__,
        "latest": tag.lstrip("v"),
        "newer": is_newer(tag, __version__),
        "notes_url": release.get("html_url") or RELEASES_URL,
        "can_update": has_zip and install_home() is not None,
    }


def prepare(release=None) -> list[str]:
    """Download the latest release, check it against its SHA256SUMS, unpack
    it, and return the command that runs its installer in update mode."""
    try:
        release = release or latest_release()
        tag = release["tag_name"]
        name = zip_name(tag)
        asset = next((a for a in release["assets"] if a["name"] == name), None)
        if asset is None:
            raise InstallError(f"The {tag} release has no {name} to update from.", RELEASES_URL)
        expected = expected_sha256(release, name)
        data = _get(asset["browser_download_url"])
    except (OSError, KeyError, ValueError) as e:
        raise InstallError(f"Couldn't download the update ({e}). "
                           "Check your internet connection.", RELEASES_URL) from e
    if expected is None or hashlib.sha256(data).hexdigest() != expected:
        raise InstallError("The download didn't match its checksum, so it wasn't used. "
                           "Try again, or download it from the release page.", RELEASES_URL)

    # The installer deletes this folder once the update has worked
    folder = Path(tempfile.mkdtemp(prefix="chordglyph-update-"))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(folder)   # zipfile drops absolute paths and ".." parts
        return installer_command(folder)
    except (InstallError, OSError, zipfile.BadZipFile) as e:
        shutil.rmtree(folder, ignore_errors=True)
        if isinstance(e, zipfile.BadZipFile):
            raise InstallError(f"The update download is damaged ({e}).", RELEASES_URL) from e
        raise


def installer_command(folder: Path, platform: str = sys.platform) -> list[str]:
    folder = Path(folder)
    if platform == "win32":
        script = folder / "install-windows.ps1"
        command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                   "-File", str(script), "-Update", "-WaitPid", str(os.getpid())]
    else:
        script = folder / "install.sh"
        command = ["/bin/sh", str(script), "--update"]
    if not script.is_file():
        raise InstallError("The update download is missing its installer.", RELEASES_URL)
    # the installer keeps a GPU install on the GPU by itself (install.json)
    return command


def hand_over(command: list[str]) -> None:
    """Run the installer once the window's server has stopped.

    On macOS and Linux the installer takes over this process, so it shows in
    the same terminal window and the app's files are no longer in use. On
    Windows it opens in a new console window and waits for this one to exit.
    """
    print("\nClosing ChordGlyph to update it. The installer will reopen it.\n", flush=True)
    if sys.platform == "win32":
        subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        os.execv(command[0], command)
