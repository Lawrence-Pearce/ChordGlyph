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
    (2, "B:hdim7", "Bø"),
    (1, "B:hdim7", "Bm7b5"),
    (2, "G#:sus4", "G#s4"),
    (2, "C:sus2", "Cs2"),
    (1, "G#:sus4", "G#sus4"),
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


def _chart(configure, chords, beats=None, downbeats=None, **settings):
    configure(**{"subdivisions": 1, **settings})
    data = make_data(chords=chords)
    if beats is not None:
        data["beats"] = beats
        data["downbeats"] = beats[::4] if downbeats is None else downbeats
    return pipeline.format_chords(data).splitlines()


def test_chords_off_the_beat_keep_time(configure):
    # chords 1.5 beats long: each line must still be one bar (2 s at 120 bpm)
    chords, t = [], 0.0
    for name in ["C:maj", "G:maj", "A:min", "F:maj"] * 4:
        chords.append([t, t + 0.75, name, 0.9])
        t += 0.75
    lines = _chart(configure, chords)
    assert [line[1:9] for line in lines[:3]] == ["00:00.00", "00:02.00", "00:04.00"]
    assert lines[0] == "[00:00.00] C |G |% |Am"


def test_lines_start_on_downbeats(configure):
    # a quarter-second of silence before the first downbeat mustn't push
    # every bar one beat early
    beats = [0.25 + i * 0.5 for i in range(16)]
    chords = [[0.0, 0.25, "N", None], [0.25, 2.25, "C:maj", 0.9],
              [2.25, 4.25, "G:maj", 0.9], [4.25, 8.25, "A:min", 0.9]]
    lines = _chart(configure, chords, beats)
    assert lines[:3] == ["[00:00.25] C |% |% |% ",
                         "[00:02.25] G |% |% |% ",
                         "[00:04.25] Am|% |% |% "]


def test_pickup_and_short_bar_get_short_lines(configure):
    beats = [i * 0.5 for i in range(16)]
    downbeats = [1.0, 3.0, 4.5, 6.5]           # 2-beat pickup, then 4, 3, 4
    chords = [[0, 1, "N", None], [1, 3, "C:maj", 0.9],
              [3, 4.5, "F:maj", 0.9], [4.5, 8, "G:maj", 0.9]]
    lines = _chart(configure, chords, beats, downbeats)
    assert lines[:4] == ["[00:00.00] N|%", "[00:01.00] C|%|%|%",
                         "[00:03.00] F|%|%", "[00:04.50] G|%|%|%"]


def test_unsure_chord_leaves_the_one_before_playing(configure):
    chords = [[0, 1, "C:maj", 0.9], [1, 1.5, "D:maj", 0.1], [1.5, 4, "E:min", 0.9]]
    lines = _chart(configure, chords, confidence_threshold=0.5)
    assert lines[0] == "[00:00.00] C |% |% |Em"
    assert lines[1].startswith("[00:02.00]")


def test_no_line_after_the_music_ends(configure, data):
    configure(subdivisions=1)
    assert pipeline.format_chords(data).splitlines()[-1].startswith("[00:14.00]")


def test_repeat_names_at_every_line_start(configure):
    lines = _chart(configure, [[0, 4, "C:maj", 0.9], [4, 8, "D:maj", 0.9]], subdivisions=2)
    assert [line.split("] ")[1][0] for line in lines] == ["C", "C", "C", "C", "D", "D", "D", "D"]


def test_long_songs_keep_counting_minutes():
    assert pipeline.format_time(72 * 60 + 5.1) == "72:05.10"


def test_charts_stop_at_99_59(configure, capsys):
    configure(subdivisions=1)
    # 102 minutes at 120 bpm in 4/4: bars every 2s, up to 99:58
    data = make_data(n_beats=12_201, chords=[[0.0, 6_120.0, "C:maj", 0.9]])
    lines = pipeline.format_chords(data).splitlines()
    assert lines[-1].startswith("[99:58.00]")
    assert all(int(line[1:line.index(":")]) < 100 for line in lines)
    note = "only the first 99:59 is charted (the player can't show more)"
    assert note in capsys.readouterr().err


def test_truncation_note_can_go_to_the_caller(configure, capsys):
    # process_single_file collects the note this way, so it can log it for
    # the song even though per-file output is silenced while processing
    configure(subdivisions=1)
    notes = []
    data = make_data(n_beats=12_201, chords=[[0.0, 6_120.0, "C:maj", 0.9]])
    pipeline.format_chords(data, report=notes.append)
    assert notes == ["only the first 99:59 is charted (the player can't show more)"]
    assert capsys.readouterr().err == ""


def test_no_note_when_the_song_fits_the_player(configure, data, capsys):
    configure(subdivisions=1)
    assert pipeline.format_chords(data)
    assert capsys.readouterr().err == ""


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


ROOTS = ["A", "A#", "B", "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#"]


@pytest.mark.parametrize("ascii_only", [False, True])
def test_short_names_stay_short(configure, ascii_only):
    # the widest name sets every cell's width: 4 characters at most, except
    # minor-major 7th (G#mM7), as docs/chord-names.md says
    configure(compact_level=2, ascii_only=ascii_only)
    for root in ROOTS:
        for quality in pipeline.QUALITY_SHORT:
            limit = 5 if quality == "minmaj7" else 4
            assert len(pipeline.compact_chord(f"{root}:{quality}")) <= limit, (root, quality)


def test_ascii_only_writes_h_for_half_diminished(configure):
    configure(compact_level=2, ascii_only=True)
    assert pipeline.compact_chord("B:hdim7") == "Bh"
    for root in ROOTS:
        for quality in pipeline.QUALITY_SHORT:
            assert pipeline.compact_chord(f"{root}:{quality}").isascii()


def test_chord_names_page_matches_the_code(configure):
    """docs/chord-names.md shows every quality at every level: keep it true."""
    import re
    from pathlib import Path
    page = Path(__file__).parents[2] / "docs" / "chord-names.md"
    rows = re.findall(r"^\| [^|`]+ \| `(C:[^`]+)` \| `([^`]+)` \| `([^`]+)` \|$",
                      page.read_text(encoding="utf-8"), re.M)
    assert {harte.split(":")[1] for harte, _, _ in rows} == set(pipeline.QUALITY_SHORT)
    for harte, bass, short in rows:
        configure(compact_level=1)
        assert pipeline.compact_chord(harte) == bass, harte
        configure(compact_level=2)
        assert pipeline.compact_chord(harte) == short, harte
