import os

from chordglyph import devices


def make_player(root, name="IPOD", target="ipod4g", version="4.0"):
    mount = root / name
    (mount / ".rockbox").mkdir(parents=True)
    (mount / ".rockbox" / "rockbox-info.txt").write_text(
        f"Target: {target}\nTarget id: 17\nVersion: {version}\n")
    return mount


def test_reads_rockbox_info(tmp_path):
    d = devices.device_at(make_player(tmp_path))
    assert (d.target, d.version, d.name) == ("ipod4g", "4.0", "iPod 4th gen")


def test_plain_folder_with_rockbox_copy_is_not_a_player(tmp_path, monkeypatch):
    make_player(tmp_path)
    monkeypatch.setattr(devices.sys, "platform", "linux")
    monkeypatch.setenv("USER", "nobody")
    real_scandir = os.scandir
    monkeypatch.setattr(devices.os, "scandir",
                        lambda root: real_scandir(tmp_path) if root == "/mnt" else iter(()))
    monkeypatch.setattr(devices.os.path, "ismount", lambda p: False)
    assert list(devices.candidate_mounts()) == []
    monkeypatch.setattr(devices.os.path, "ismount", lambda p: True)
    assert list(devices.candidate_mounts()) == [str(tmp_path / "IPOD")]
