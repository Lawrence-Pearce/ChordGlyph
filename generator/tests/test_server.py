"""The app's settings checks (build_config), which turn what the page
sends into a run's Config. No server is started."""

from pathlib import Path

import pytest

from chordglyph.web import server


def test_defaults(tmp_path):
    cfg = server.build_config({"folder": str(tmp_path)})
    assert cfg.input_dir == str(tmp_path)
    assert (cfg.overwrite, cfg.relayout, cfg.reinfer) == (False, False, False)
    assert cfg.verbosity == 0


@pytest.mark.parametrize("existing, flags", [
    ("skip", (False, False, False)),
    ("update", (False, True, False)),
    ("relisten", (True, False, True)),
])
def test_existing_chart_choices(tmp_path, existing, flags):
    cfg = server.build_config({"folder": str(tmp_path), "existing": existing})
    assert (cfg.overwrite, cfg.relayout, cfg.reinfer) == flags


def test_home_folder_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))    # Windows
    (tmp_path / "Music").mkdir()
    cfg = server.build_config({"folder": "~/Music"})
    # compared as paths: on Windows the typed "/" stays, which Windows accepts
    assert Path(cfg.input_dir) == tmp_path / "Music"


def test_settings_are_passed_on(tmp_path):
    cfg = server.build_config({"folder": str(tmp_path), "compact_level": 1,
                               "subdivisions": 4, "repeat_chord_names": False,
                               "confidence_threshold": 0.3, "ascii_only": True})
    assert (cfg.compact_level, cfg.subdivisions, cfg.repeat_chord_names,
            cfg.confidence_threshold, cfg.ascii_only) == (1, 4, False, 0.3, True)


def test_unknown_options_are_ignored(tmp_path):
    cfg = server.build_config({"folder": str(tmp_path), "output_folder": "/etc"})
    assert cfg.output_folder == "Chords"


@pytest.mark.parametrize("body, message", [
    ({}, "doesn't exist"),
    ({"folder": "/no/such/folder"}, "doesn't exist"),
    ({"existing": "everything"}, "Unknown choice"),
    ({"compact_level": 3}, "chord name style"),
    ({"subdivisions": 0}, "Cells per beat"),
    ({"subdivisions": 9}, "Cells per beat"),
    ({"confidence_threshold": 1.5}, "Confidence"),
    ({"jobs": -1}, "workers"),
    ({"jobs": 10_000}, "workers"),
])
def test_bad_settings_are_refused(tmp_path, body, message):
    if "folder" not in body and message != "doesn't exist":
        body = {"folder": str(tmp_path), **body}
    with pytest.raises(ValueError, match=message):
        server.build_config(body)


def test_layout_preview_needs_no_folder():
    cfg = server.build_config({"compact_level": 0}, need_folder=False)
    assert cfg.compact_level == 0
