"""Find plugged-in players running Rockbox.

Rockbox writes ``.rockbox/rockbox-info.txt`` to the player's disk, with lines
like ``Target: ipod4g`` and ``Version: 4.0``. We look for it on every
mounted drive.
"""

from __future__ import annotations

import os
import string
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

MODEL_NAMES = {
    "ipod1g2g": "iPod 1st/2nd gen",
    "ipod3g": "iPod 3rd gen",
    "ipod4g": "iPod 4th gen",
    "ipodcolor": "iPod Photo / Color",
    "ipodmini1g": "iPod mini 1st gen",
    "ipodmini2g": "iPod mini 2nd gen",
    "ipodnano1g": "iPod nano 1st gen",
    "ipodnano2g": "iPod nano 2nd gen",
    "ipodvideo": "iPod Video",
    "ipod6g": "iPod Classic",
    "sansae200": "Sansa e200",
    "sansac200": "Sansa c200",
    "sansafuze": "Sansa Fuze",
    "sansafuzev2": "Sansa Fuze v2",
    "sansaclipplus": "Sansa Clip+",
    "sansaclipzip": "Sansa Clip Zip",
    "sansafuzeplus": "Sansa Fuze+",
}


@dataclass
class Device:
    mount: str      # drive root, e.g. "E:\\" or "/run/media/me/IPOD"
    target: str     # Rockbox model name, e.g. "ipod4g"
    version: str    # "4.0" for a release, "<sha>-<yymmdd>" for a daily build
    name: str       # friendly model name

    def to_dict(self):
        return asdict(self)


def read_rockbox_info(mount) -> dict[str, str] | None:
    """Parse <mount>/.rockbox/rockbox-info.txt into a dict, or None."""
    info = Path(mount) / ".rockbox" / "rockbox-info.txt"
    try:
        text = info.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip().lower()] = value.strip()
    return fields


def device_at(mount) -> Device | None:
    fields = read_rockbox_info(mount)
    if not fields or "target" not in fields:
        return None
    target = fields["target"]
    return Device(mount=str(mount), target=target, version=fields.get("version", ""),
                  name=MODEL_NAMES.get(target, target))


def candidate_mounts():
    """Every place a USB drive is likely to be mounted on this OS."""
    if sys.platform == "win32":
        import ctypes

        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i, letter in enumerate(string.ascii_uppercase):
            if mask & (1 << i) and letter not in "AB":
                yield f"{letter}:\\"
        return

    roots = ["/Volumes"] if sys.platform == "darwin" else []
    user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    if user:
        roots += [f"/run/media/{user}", f"/media/{user}"]
    roots += ["/media", "/mnt"]
    seen = set()
    for root in roots:
        try:
            entries = sorted(os.scandir(root), key=lambda e: e.name)
        except OSError:
            continue
        for entry in entries:
            # only real mounts: a plain folder holding a copied .rockbox
            # (a backup, or an unmounted mount point) isn't a player
            if entry.path not in seen and entry.is_dir() and os.path.ismount(entry.path):
                seen.add(entry.path)
                yield entry.path


def find_devices() -> list[Device]:
    devices = []
    for mount in candidate_mounts():
        device = device_at(mount)
        if device is not None:
            devices.append(device)
    return devices
