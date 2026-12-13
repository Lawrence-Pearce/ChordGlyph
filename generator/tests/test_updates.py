"""The update check and the Update button's download (updates.py), with
GitHub faked. Nothing is installed: the installer command is only built."""

import hashlib
import io
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import pytest

import chordglyph
from chordglyph import plugin_install, updates
from chordglyph.plugin_install import InstallError

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("latest, current, newer", [
    ("v0.2.0", "0.1.0", True),
    ("0.10.0", "0.9.0", True),       # numbers, not text: 10 > 9
    ("v1.0", "0.9.9", True),
    ("v0.2.0", "0.2.0", False),
    ("v0.2", "0.2.0", False),        # missing parts count as 0
    ("v0.1.0", "0.2.0", False),      # never offer an older version
    ("nightly", "0.1.0", False),
    ("", "0.1.0", False),
])
def test_is_newer(latest, current, newer):
    assert updates.is_newer(latest, current) is newer


def test_package_and_project_versions_match():
    # the update check compares against __version__; the installer reads pyproject
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version = "(.+)"', project, re.M).group(1) == chordglyph.__version__


def _zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _release(tag="v9.0.0", with_zip=True):
    names = ["SHA256SUMS"] + ([f"ChordGlyph-{tag}.zip"] if with_zip else [])
    return {"tag_name": tag, "html_url": f"https://example.invalid/releases/{tag}",
            "assets": [{"name": n, "browser_download_url": f"https://example.invalid/{n}"}
                       for n in names]}


def _fake_github(monkeypatch, release, payload, listed_sha=None):
    name = f"ChordGlyph-{release['tag_name']}.zip"
    sha = listed_sha or hashlib.sha256(payload).hexdigest()
    files = {name: payload, "SHA256SUMS": f"{sha}  {name}\n".encode()}

    def get(url, accept=None):
        return files[url.rsplit("/", 1)[1]]
    monkeypatch.setattr(plugin_install, "_get", get)
    monkeypatch.setattr(updates, "_get", get)
    monkeypatch.setattr(updates, "latest_release", lambda: release)


@pytest.fixture
def installed(tmp_path, monkeypatch):
    # downloads unpack under tmp_path, not the system's temporary folder
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    home = tmp_path / "ChordGlyph"
    home.mkdir()
    (home / "install.json").write_text('{"version": "0.1.0", "extra": "cpu"}', encoding="utf-8")
    monkeypatch.setenv("CHORDGLYPH_HOME", str(home))
    return home


def test_check_offers_a_newer_version(installed):
    info = updates.check(_release())
    assert info["latest"] == "9.0.0"
    assert info["current"] == chordglyph.__version__
    assert info["newer"] is True
    assert info["can_update"] is True
    assert info["notes_url"].endswith("/v9.0.0")


def test_check_without_the_installer_only_offers_a_download(monkeypatch):
    monkeypatch.delenv("CHORDGLYPH_HOME", raising=False)
    info = updates.check(_release())
    assert info["newer"] is True and info["can_update"] is False


def test_check_without_a_release_zip_only_offers_a_download(installed):
    assert updates.check(_release(with_zip=False))["can_update"] is False


def test_check_reports_being_offline(monkeypatch):
    def offline():
        raise OSError("no network")
    monkeypatch.setattr(updates, "latest_release", offline)
    with pytest.raises(InstallError, match="Couldn't check for updates"):
        updates.check()


def test_prepare_unpacks_the_installer(installed, monkeypatch):
    payload = _zip({"install.sh": "#!/bin/sh\n", "install-windows.ps1": "#\r\n",
                    "app/pyproject.toml": 'version = "9.0.0"\n'})
    _fake_github(monkeypatch, _release(), payload)
    command = updates.prepare()
    script = Path(command[command.index("-File") + 1] if sys.platform == "win32" else command[1])
    assert script.is_file()
    assert (script.parent / "app" / "pyproject.toml").is_file()
    assert ("-Update" if sys.platform == "win32" else "--update") in command


def test_prepare_refuses_a_download_that_doesnt_match_its_checksum(installed, monkeypatch):
    _fake_github(monkeypatch, _release(), _zip({"install.sh": ""}), listed_sha="0" * 64)
    with pytest.raises(InstallError, match="checksum"):
        updates.prepare()


def test_prepare_refuses_a_zip_without_an_installer(installed, monkeypatch):
    _fake_github(monkeypatch, _release(), _zip({"README.txt": "hello"}))
    with pytest.raises(InstallError, match="missing its installer"):
        updates.prepare()
    assert not list(installed.parent.glob("chordglyph-update-*"))   # tidied away


def test_prepare_refuses_a_damaged_zip(installed, monkeypatch):
    _fake_github(monkeypatch, _release(), b"not a zip")
    with pytest.raises(InstallError, match="damaged"):
        updates.prepare()


@pytest.mark.parametrize("platform, script, flag", [
    ("linux", "install.sh", "--update"),
    ("darwin", "install.sh", "--update"),
    ("win32", "install-windows.ps1", "-Update"),
])
def test_installer_command(tmp_path, platform, script, flag):
    (tmp_path / script).write_text("", encoding="utf-8")
    command = updates.installer_command(tmp_path, platform)
    assert str(tmp_path / script) in command
    assert flag in command
    if platform == "win32":
        assert command[command.index("-WaitPid") + 1].isdigit()
