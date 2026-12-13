import hashlib
import urllib.error

import pytest

from chordglyph import plugin_install
from chordglyph.devices import Device

from .test_devices import make_player

SHA = "a1b2c3d4e5f60718293a"   # a daily build's commit


def asset(name):
    return {"name": name, "browser_download_url": f"https://example.invalid/{name}"}


def release(*names):
    return {"tag_name": "v0.2.0", "assets": [asset(n) for n in names]}


def ipod(version):
    return Device(mount="/media/IPOD", target="ipod4g", version=version, name="iPod 4th gen")


@pytest.mark.parametrize("version, label", [
    ("4.0", "4.0"),
    ("4.0.1", "4.0.1"),
    (f"{SHA[:7]}-260101", SHA[:7]),
    (f"{SHA}-260101", SHA[:10]),         # long hashes are cut to 10, as in build.sh
    (f"{SHA[:10]}M-260101", SHA[:10]),   # M: built with local changes
    ("  4.0\n", "4.0"),
    ("", None),
    ("unknown", None),
    ("4.0-beta", None),
])
def test_version_label(version, label):
    assert plugin_install.version_label(version) == label


def test_choose_asset_for_a_release_build():
    rel = release("chord_player-ipod4g-rockbox-4.0.rock",
                  f"chord_player-ipod4g-rockbox-{SHA[:10]}.rock",
                  f"rockbox-ipod4g-chordglyph-{SHA[:10]}.zip",
                  "chord_player-ipodvideo-rockbox-4.0.rock")
    rock, zip_asset = plugin_install.choose_asset(rel, ipod("4.0"))
    assert rock["name"] == "chord_player-ipod4g-rockbox-4.0.rock"
    assert zip_asset["name"] == f"rockbox-ipod4g-chordglyph-{SHA[:10]}.zip"


def test_choose_asset_for_the_matching_daily_build():
    rel = release(f"chord_player-ipod4g-rockbox-{SHA[:10]}.rock")
    rock, zip_asset = plugin_install.choose_asset(rel, ipod(f"{SHA}-260101"))
    assert rock["name"] == f"chord_player-ipod4g-rockbox-{SHA[:10]}.rock"
    assert zip_asset is None


def test_choose_asset_for_another_daily_build_offers_the_zip():
    rel = release(f"chord_player-ipod4g-rockbox-{SHA[:10]}.rock",
                  f"rockbox-ipod4g-chordglyph-{SHA[:10]}.zip")
    rock, zip_asset = plugin_install.choose_asset(rel, ipod("0123456789-260101"))
    assert rock is None and zip_asset is not None


def test_choose_asset_for_an_unknown_version():
    rock, zip_asset = plugin_install.choose_asset(release(), ipod(""))
    assert rock is None and zip_asset is None


def test_expected_sha256(monkeypatch):
    sums = b"aaaa  chord_player-ipod4g-rockbox-4.0.rock\nbbbb  other.rock\n"
    monkeypatch.setattr(plugin_install, "_get", lambda url, accept=None: sums)
    rel = release("SHA256SUMS")
    assert plugin_install.expected_sha256(rel, "chord_player-ipod4g-rockbox-4.0.rock") == "aaaa"
    assert plugin_install.expected_sha256(rel, "missing.rock") is None
    assert plugin_install.expected_sha256(release(), "anything") is None    # no SHA256SUMS


def _fake_github(monkeypatch, files, fail=None):
    """Serve `files` (name -> bytes) as the latest release; `fail` names
    one that raises a network error instead."""
    rel = release(*files)
    monkeypatch.setattr(plugin_install, "latest_release", lambda: rel)

    def get(url, accept=None):
        name = url.rsplit("/", 1)[1]
        if name == fail:
            raise urllib.error.URLError("connection reset")
        return files[name]
    monkeypatch.setattr(plugin_install, "_get", get)


def test_install_copies_the_plugin(tmp_path, monkeypatch):
    plugin = b"rock"
    _fake_github(monkeypatch, {
        "chord_player-ipod4g-rockbox-4.0.rock": plugin,
        "SHA256SUMS": (hashlib.sha256(plugin).hexdigest()
                       + "  chord_player-ipod4g-rockbox-4.0.rock\n").encode(),
    })
    mount = make_player(tmp_path)
    result = plugin_install.install(str(mount))
    assert (mount / ".rockbox" / "rocks" / "apps" / "chord_player.rock").read_bytes() == plugin
    assert result["file"] == "chord_player-ipod4g-rockbox-4.0.rock"


def test_install_rejects_a_damaged_download(tmp_path, monkeypatch):
    _fake_github(monkeypatch, {
        "chord_player-ipod4g-rockbox-4.0.rock": b"rock",
        "SHA256SUMS": b"0000  chord_player-ipod4g-rockbox-4.0.rock\n",
    })
    mount = make_player(tmp_path)
    with pytest.raises(plugin_install.InstallError, match="damaged"):
        plugin_install.install(str(mount))
    assert not (mount / ".rockbox" / "rocks" / "apps" / "chord_player.rock").exists()


@pytest.mark.parametrize("fail", ["chord_player-ipod4g-rockbox-4.0.rock", "SHA256SUMS"])
def test_download_failure_is_not_a_player_problem(tmp_path, monkeypatch, fail):
    # a network error is an OSError: it must not reach the app's
    # "Couldn't write to the player" handler
    _fake_github(monkeypatch, {"chord_player-ipod4g-rockbox-4.0.rock": b"rock",
                               "SHA256SUMS": b""}, fail=fail)
    with pytest.raises(plugin_install.InstallError, match="Couldn't download") as caught:
        plugin_install.install(str(make_player(tmp_path)))
    assert caught.value.link == plugin_install.RELEASES_URL


def test_install_on_a_drive_without_rockbox(tmp_path):
    with pytest.raises(plugin_install.InstallError, match="doesn't have Rockbox"):
        plugin_install.install(str(tmp_path))
