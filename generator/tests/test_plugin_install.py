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
    assert plugin_install.viewer_registered(mount)


STOCK_VIEWERS = "txt,viewers/viewer,1\nlog,viewers/lastfm_scrobbler_viewer,4\n"


def test_register_viewer_appends_once(tmp_path):
    mount = make_player(tmp_path)
    viewers = plugin_install.viewers_path(mount)
    viewers.write_text(STOCK_VIEWERS, encoding="utf-8", newline="")
    assert not plugin_install.viewer_registered(mount)
    plugin_install.register_viewer(mount)
    plugin_install.register_viewer(mount)
    assert viewers.read_text(encoding="utf-8") == STOCK_VIEWERS + plugin_install.VIEWER_LINE + "\n"
    assert plugin_install.viewer_registered(mount)


@pytest.mark.parametrize("before, after", [
    (b"txt,viewers/viewer,1\r\n", b"txt,viewers/viewer,1\r\nchord,apps/chord_player,1\r\n"),
    (b"txt,viewers/viewer,1", b"txt,viewers/viewer,1\nchord,apps/chord_player,1\n"),
    (None, b"chord,apps/chord_player,1\n"),
])
def test_register_viewer_keeps_the_file_tidy(tmp_path, before, after):
    mount = make_player(tmp_path)
    viewers = plugin_install.viewers_path(mount)
    if before is not None:
        viewers.write_bytes(before)
    plugin_install.register_viewer(mount)
    assert viewers.read_bytes() == after


def test_register_viewer_leaves_an_existing_chord_line(tmp_path):
    mount = make_player(tmp_path)
    viewers = plugin_install.viewers_path(mount)
    viewers.write_bytes(b"chord,apps/chord_player,2\n")   # someone's own choice of icon
    plugin_install.register_viewer(mount)
    assert viewers.read_bytes() == b"chord,apps/chord_player,2\n"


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


# ---------- what's on the player, and daily builds from older releases ----------

def _put_plugin(mount, data, registered=True):
    path = plugin_install.plugin_path(mount)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if registered:
        plugin_install.register_viewer(mount)


def _sums(**files):
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in files.items()).encode()


def _fake_releases(monkeypatch, *releases):
    """releases: (tag, {name: bytes}) pairs, newest first. Each tag's files
    are served from its own URLs."""
    served, listed = {}, []
    for tag, files in releases:
        assets = []
        for name, data in files.items():
            url = f"https://example.invalid/{tag}/{name}"
            served[url] = data
            assets.append({"name": name, "browser_download_url": url})
        listed.append({"tag_name": tag, "assets": assets})
    monkeypatch.setattr(plugin_install, "latest_release", lambda: listed[0])
    monkeypatch.setattr(plugin_install, "recent_releases", lambda: listed)
    monkeypatch.setattr(plugin_install, "_get", lambda url, accept=None: served[url])


ROCK = "chord_player-ipod4g-rockbox-4.0.rock"


def test_status_without_a_plugin_doesnt_ask_github(tmp_path, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("asked GitHub")
    monkeypatch.setattr(plugin_install, "_get", no_network)
    assert plugin_install.plugin_status(make_player(tmp_path))["state"] == "missing"


def test_status_of_an_install_that_hid_the_charts(tmp_path, monkeypatch):
    # installed before install() wrote viewers.config: say so without asking GitHub
    def no_network(*args, **kwargs):
        raise AssertionError("asked GitHub")
    monkeypatch.setattr(plugin_install, "_get", no_network)
    mount = make_player(tmp_path)
    _put_plugin(mount, b"new", registered=False)
    assert plugin_install.plugin_status(mount) == {"state": "unregistered"}


def test_status_up_to_date(tmp_path, monkeypatch):
    _fake_releases(monkeypatch, ("v0.2.0", {ROCK: b"new", "SHA256SUMS": _sums(**{ROCK: b"new"})}))
    mount = make_player(tmp_path)
    _put_plugin(mount, b"new")
    assert plugin_install.plugin_status(mount) == {"state": "current", "release": "v0.2.0"}


def test_status_outdated(tmp_path, monkeypatch):
    _fake_releases(monkeypatch, ("v0.2.0", {ROCK: b"new", "SHA256SUMS": _sums(**{ROCK: b"new"})}))
    mount = make_player(tmp_path)
    _put_plugin(mount, b"old")
    assert plugin_install.plugin_status(mount)["state"] == "outdated"


def test_status_when_not_checking_or_offline(tmp_path, monkeypatch):
    mount = make_player(tmp_path)
    _put_plugin(mount, b"old")
    assert plugin_install.plugin_status(mount, check=False) == {"state": "installed"}

    def offline():
        raise urllib.error.URLError("no network")
    monkeypatch.setattr(plugin_install, "latest_release", offline)
    assert plugin_install.plugin_status(mount) == {"state": "installed"}


def test_a_daily_build_finds_its_plugin_in_an_older_release(tmp_path, monkeypatch):
    old_sha, new_sha = "1111111111", "2222222222"
    old_rock = f"chord_player-ipod4g-rockbox-{old_sha}.rock"
    _fake_releases(
        monkeypatch,
        ("v0.3.0", {f"chord_player-ipod4g-rockbox-{new_sha}.rock": b"new daily",
                    f"rockbox-ipod4g-chordglyph-{new_sha}.zip": b"zip", "SHA256SUMS": b""}),
        ("v0.2.0", {old_rock: b"old daily", "SHA256SUMS": _sums(**{old_rock: b"old daily"})}),
    )
    mount = make_player(tmp_path, version=f"{old_sha}-260101")
    result = plugin_install.install(str(mount))
    assert (result["file"], result["release"]) == (old_rock, "v0.2.0")
    assert plugin_install.plugin_path(mount).read_bytes() == b"old daily"
    assert plugin_install.plugin_status(mount)["state"] == "current"


def test_a_daily_build_with_no_plugin_anywhere_is_offered_the_zip(tmp_path, monkeypatch):
    new_sha = "2222222222"
    _fake_releases(
        monkeypatch,
        ("v0.3.0", {f"chord_player-ipod4g-rockbox-{new_sha}.rock": b"new daily",
                    f"rockbox-ipod4g-chordglyph-{new_sha}.zip": b"zip"}),
        ("v0.2.0", {"chord_player-ipod4g-rockbox-3333333333.rock": b"other"}),
    )
    mount = make_player(tmp_path, version="0123456789-260101")
    with pytest.raises(plugin_install.InstallError, match="no ready-made plugin") as caught:
        plugin_install.install(str(mount))
    assert caught.value.link.endswith(f"rockbox-ipod4g-chordglyph-{new_sha}.zip")
