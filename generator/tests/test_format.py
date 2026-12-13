import numpy as np
import pytest

from chordglyph import pipeline
from chordglyph.pipeline import ChordGlyphError

from .conftest import make_data


@pytest.mark.parametrize("level, harte, expected", [
    (0, "C:maj", "C:maj"),
    (1, "A:min7", "Am7"),
    (1, "G:7/3", "G7/3"),
    (2, "G:7/3", "G7"),
    (2, "B:hdim7", "Bm7b5"),
    (2, "D:dim", "Dd"),
    (1, "D:dim", "Ddim"),
    (2, "N", "N"),
    (2, "E:weird", "Eweird"),
])
def test_compact_chord(configure, level, harte, expected):
    configure(compact_level=level)
    label = harte if level == 0 else pipeline.compact_chord(harte)
    assert label == expected


def test_format_one_cell_per_beat(configure, data):
    configure(subdivisions=1)
    lines = pipeline.format_chords(data).splitlines()
    # every cell is as wide as the widest label in the song ("Am7")
    assert lines[0] == "[00:00.00]  C | % | % | % "
    assert lines[1] == "[00:02.00]  C | % | % | % "
    assert lines[2].startswith("[00:04.00] Am7|")


def test_lines_have_time_tags_the_plugin_reads(configure, data):
    configure()
    for line in pipeline.format_chords(data).splitlines():
        tag = line[1:line.index("]")]
        minutes, seconds = tag.split(":")
        assert 1 <= len(minutes) <= 2 and len(seconds.split(".")[0]) == 2


def test_cells_are_equal_width(configure, data):
    configure(compact_level=0, subdivisions=1)
    for line in pipeline.format_chords(data).splitlines():
        cells = line.split("] ", 1)[1].split("|")
        assert len({len(c) for c in cells}) == 1


def test_no_repeat_chord_names(configure, data):
    configure(subdivisions=1, repeat_chord_names=False)
    lines = pipeline.format_chords(data).splitlines()
    assert lines[1] == "[00:02.00]  % | % | % | % "


def test_confidence_threshold_drops_segments(configure, data):
    configure(subdivisions=1, confidence_threshold=0.5)
    assert "G7" not in pipeline.format_chords(data)


def test_subdivisions_halve_cell_length(configure, data):
    configure(subdivisions=2)
    lines = pipeline.format_chords(data).splitlines()
    assert lines[1].startswith("[00:01.00]")


def test_time_signature_from_downbeats():
    beats = np.arange(0, 24) * 0.5
    downbeats = beats[::3]
    _, numerator = pipeline.get_time_sig(beats, downbeats)
    assert numerator == 3


def test_too_few_downbeats_assumes_four(configure):
    configure(subdivisions=1)
    data = make_data()
    data["downbeats"] = [0.0]
    assert pipeline.format_chords(data).splitlines()[0].count("|") == 3


def test_no_beats_is_a_friendly_error(configure):
    configure()
    data = make_data()
    data["beats"] = [0.0]
    with pytest.raises(ChordGlyphError, match="beat"):
        pipeline.format_chords(data)


def test_no_chords_is_a_friendly_error(configure):
    configure(confidence_threshold=1.0)
    with pytest.raises(ChordGlyphError, match="no chords"):
        pipeline.format_chords(make_data())


def test_replace_filler():
    cells = [(0, "C"), (1, "%"), (2, "%"), (3, "%"), (4, "%"), (5, "D")]
    assert pipeline.replace_filler(cells, 4)[4] == (4, "C")


def test_long_songs_keep_counting_minutes():
    assert pipeline.format_time(72 * 60 + 5.1) == "72:05.10"


def test_explicit_config_leaves_the_run_config_alone(configure, data):
    from dataclasses import replace
    run_cfg = configure(compact_level=2, subdivisions=1)
    preview = pipeline.format_chords(data, replace(run_cfg, compact_level=0))
    assert "C:maj" in preview
    assert pipeline.CONFIG is run_cfg
    assert "C:maj" not in pipeline.format_chords(data)


def test_eta_leaves_out_reused_files():
    from chordglyph.progress import Progress
    p = Progress(4, stream=False)
    p.update("a", reused=True)
    assert p._eta_seconds(1.0) is None      # nothing listened to yet
    p.reused_time = 0.0
    p.update("b")
    assert p._eta_seconds(10.0) == 10.0 * 2
