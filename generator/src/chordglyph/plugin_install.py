"""Install the chord_player plugin onto a plugged-in Rockbox player.

Plugins only load on the Rockbox version they were built for, so the
right file depends on the player's version (from rockbox-info.txt):

- a release such as "4.0" uses chord_player-<target>-rockbox-4.0.rock
- a daily build "<sha>-<date>" uses chord_player-<target>-rockbox-<sha>.rock,
  which only exists if it's the daily commit ChordGlyph was built against.
  Each release builds one daily commit (bumped monthly), so recent releases
  are searched too before offering a whole Rockbox build instead.

The plugin builds reproducibly: an unchanged chord_player.c gives the same
file in every release, so comparing checksums tells whether the plugin on
a player is the latest one.

Copying the plugin isn't enough on its own: Rockbox's file browser hides
file types it has no viewer for (with the default "Show Files: Supported"),
so install also adds the .chord line to .rockbox/viewers.config, as
plugin/integrate.sh does for the full Rockbox build.

Release asset names come from plugin/build.sh and .github/workflows/release.yml.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import ssl
import urllib.request
from pathlib import Path

from .devices import Device, device_at

GITHUB_REPO = "Lawrence-Pearce/ChordGlyph"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RECENT_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=10"
PLUGIN_NAME = "chord_player.rock"
VIEWER_LINE = "chord,apps/chord_player,1"   # keep in step with plugin/integrate.sh


class InstallError(Exception):
    """Why the plugin couldn't be installed, in words for the user."""

    def __init__(self, message, link=None):
        super().__init__(message)
        self.link = link


def version_label(version: str) -> str | None:
    """The part of a Rockbox version string that names a build: "4.0" for a
    release, the 10-character commit hash for a daily build."""
    version = version.strip()
    if re.fullmatch(r"\d+(\.\d+)+", version):
        return version
    m = re.fullmatch(r"([0-9a-f]{7,40})(M)?-\d{6}", version)
    return m.group(1)[:10] if m else None


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _get(url, accept="application/octet-stream"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "ChordGlyph"})
    with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
        return resp.read()


def latest_release():
    return json.loads(_get(API_URL, "application/vnd.github+json"))


def recent_releases():
    """The last few published releases, newest first."""
    releases = json.loads(_get(RECENT_URL, "application/vnd.github+json"))
    return [r for r in releases if not r.get("draft") and not r.get("prerelease")]


def plugin_path(mount) -> Path:
    return Path(mount) / ".rockbox" / "rocks" / "apps" / PLUGIN_NAME


def viewers_path(mount) -> Path:
    return Path(mount) / ".rockbox" / "viewers.config"


def viewer_registered(mount) -> bool:
    """Whether Rockbox knows .chord files (so its file browser shows them)."""
    try:
        text = viewers_path(mount).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return any(line.strip().lower().startswith("chord,") for line in text.splitlines())


def register_viewer(mount):
    """Add the .chord line to viewers.config, keeping the file's line endings.
    Rockbox reads the file at startup, so it takes effect after a restart."""
    if viewer_registered(mount):
        return
    path = viewers_path(mount)
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        data = b""
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    if data and not data.endswith(b"\n"):
        data += newline
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(data + VIEWER_LINE.encode() + newline)
    os.replace(tmp, path)


def find_plugin(device: Device):
    """(release, rock_asset, zip_asset) for this player. The plugin comes
    from the latest release, or failing that the newest recent release that
    has one for this player's Rockbox version; the Rockbox zip always comes
    from the latest release. rock_asset and zip_asset may be None."""
    release = latest_release()
    rock, zip_asset = choose_asset(release, device)
    if rock is None and version_label(device.version):
        for older in recent_releases():
            if older.get("tag_name") == release.get("tag_name"):
                continue
            older_rock, _ = choose_asset(older, device)
            if older_rock is not None:
                return older, older_rock, zip_asset
    return release, rock, zip_asset


def plugin_status(mount, check=True) -> dict:
    """Whether the chord player is on this player, and (if `check`, which
    asks GitHub) whether it's the latest one for its Rockbox version.

    state: "missing", "unregistered" (on the player, but .chord files are
    hidden because viewers.config doesn't list them: older installs),
    "current", "outdated", or "installed" when it couldn't be compared (not
    checked, offline, or no build for this version).
    """
    try:
        have = hashlib.sha256(plugin_path(mount).read_bytes()).hexdigest()
    except OSError:
        return {"state": "missing"}
    if not viewer_registered(mount):
        return {"state": "unregistered"}
    device = device_at(mount)
    if not check or device is None:
        return {"state": "installed"}
    try:
        release, rock, _ = find_plugin(device)
        want = expected_sha256(release, rock["name"]) if rock else None
    except (OSError, ValueError):
        return {"state": "installed"}
    if want is None:
        return {"state": "installed"}
    return {"state": "current" if have == want else "outdated",
            "release": release.get("tag_name", "")}


def choose_asset(release, device: Device):
    """Return (rock_asset, zip_asset); either may be None."""
    assets = {a["name"]: a for a in release.get("assets", [])}
    label = version_label(device.version)
    rock = assets.get(f"chord_player-{device.target}-rockbox-{label}.rock") if label else None
    zips = [a for name, a in assets.items()
            if name.startswith(f"rockbox-{device.target}-chordglyph-") and name.endswith(".zip")]
    return rock, (zips[0] if zips else None)


def expected_sha256(release, asset_name):
    sums = next((a for a in release.get("assets", []) if a["name"] == "SHA256SUMS"), None)
    if sums is None:
        return None
    for line in _get(sums["browser_download_url"]).decode().splitlines():
        digest, _, name = line.partition("  ")
        if name.strip() == asset_name:
            return digest.strip()
    return None


def install(mount) -> dict:
    """Download the matching plugin and copy it to the player."""
    device = device_at(mount)
    if device is None:
        raise InstallError("That drive doesn't have Rockbox on it.")

    try:
        release, rock, zip_asset = find_plugin(device)
    except (OSError, ValueError) as e:
        raise InstallError(f"Couldn't reach GitHub to download the plugin ({e}). "
                           "Check your internet connection.", RELEASES_URL) from e

    if rock is None:
        if zip_asset is not None:
            raise InstallError(
                f"There's no ready-made plugin for Rockbox {device.version or '(unknown)'} "
                f"on the {device.name}. Plugins only work on the Rockbox version they "
                "were built for. Install the Rockbox build from this link, which already "
                "includes ChordGlyph, or update to the latest Rockbox release.",
                zip_asset["browser_download_url"])
        raise InstallError(f"ChordGlyph doesn't have a build for the {device.name} yet.",
                           RELEASES_URL)

    try:
        data = _get(rock["browser_download_url"])
        digest = expected_sha256(release, rock["name"])
    except OSError as e:
        # network errors are OSErrors too: say so here, or the app would
        # report them as a problem writing to the player
        raise InstallError(f"Couldn't download the plugin from GitHub ({e}). "
                           "Check your internet connection and try again.",
                           RELEASES_URL) from e
    if digest and hashlib.sha256(data).hexdigest() != digest:
        raise InstallError("The download was damaged (checksum mismatch). Try again.")

    dest = plugin_path(mount)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(PLUGIN_NAME + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, dest)
    register_viewer(mount)
    return {"device": device.to_dict(), "file": rock["name"],
            "release": release.get("tag_name", "")}
