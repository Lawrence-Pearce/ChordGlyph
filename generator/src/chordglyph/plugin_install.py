"""Install the chord_player plugin onto a plugged-in Rockbox player.

Plugins only load on the Rockbox version they were built for, so the
right file depends on the player's version (from rockbox-info.txt):

- a release such as "4.0" uses chord_player-<target>-rockbox-4.0.rock
- a daily build "<sha>-<date>" uses chord_player-<target>-rockbox-<sha>.rock,
  which only exists if it's the daily commit ChordGlyph was built against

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
PLUGIN_NAME = "chord_player.rock"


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
        release = latest_release()
    except OSError as e:
        raise InstallError(f"Couldn't reach GitHub to download the plugin ({e}). "
                           "Check your internet connection.", RELEASES_URL) from e

    rock, zip_asset = choose_asset(release, device)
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

    dest_dir = Path(mount) / ".rockbox" / "rocks" / "apps"
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest_dir / (PLUGIN_NAME + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, dest_dir / PLUGIN_NAME)
    return {"device": device.to_dict(), "file": rock["name"],
            "release": release.get("tag_name", "")}
