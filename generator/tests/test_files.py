import json
import os
import pickle

from chordglyph import pipeline
from chordglyph.audio import is_audio_file

from .conftest import make_data


def test_paths(configure, tmp_path):
    configure()
    song = str(tmp_path / "Album" / "01 - Song.flac")
    assert pipeline.generate_chord_file_path(song) == str(
        tmp_path / "Album" / "Chords" / "01 - Song.chord")
    cache = pipeline.generate_cache_path(song)
    assert cache == str(tmp_path / "Album" / ".chord" / "01 - Song.json")
    assert pipeline.chord_path_from_cache(cache) == pipeline.generate_chord_file_path(song)


def test_audio_extensions():
    assert is_audio_file("a.MP3") and is_audio_file("b.m4a") and is_audio_file("c.flac")
    assert not is_audio_file("cover.jpg") and not is_audio_file("x.chord")


def test_find_music_files_skips_done_and_junk(configure, tmp_path):
    configure()
    album = tmp_path / "Album"
    (album / "Chords").mkdir(parents=True)
    for name in ("01.mp3", "02.m4a", "._03.mp3", "cover.jpg"):
        (album / name).write_bytes(b"")
    (album / "Chords" / "01.chord").write_text("x")
    (tmp_path / ".rockbox").mkdir()
    (tmp_path / ".rockbox" / "beep.wav").write_bytes(b"")

    found = pipeline.find_music_files(str(tmp_path), report=lambda t: None)
    assert [os.path.basename(f) for f in found] == ["02.m4a"]


def test_cache_round_trip(configure, tmp_path):
    configure()
    path = str(tmp_path / ".chord" / "song.json")
    pipeline.save_cache(path, make_data())
    assert pipeline.load_cache(path) == json.loads(json.dumps(make_data()))


def test_legacy_pickle_cache_is_converted(configure, tmp_path):
    configure()
    old = make_data()
    old["version"] = 1
    pkl = tmp_path / "Album" / ".chord" / "song.pkl"
    pkl.parent.mkdir(parents=True)
    pkl.write_bytes(pickle.dumps(old))

    data = pipeline.load_cache(str(pkl))
    assert data["version"] == pipeline.CACHE_VERSION
    assert (pkl.parent / "song.json").exists()
    assert pipeline.find_cache_files(str(tmp_path)) == [str(pkl.parent / "song.json")]


def test_reformat_writes_charts_and_reports_events(configure, tmp_path):
    configure(reformat=True)
    pipeline.save_cache(str(tmp_path / "Album" / ".chord" / "song.json"), make_data())
    events = []
    pipeline.reformat_all(listener=events.append)
    chart = tmp_path / "Album" / "Chords" / "song.chord"
    assert chart.read_text().startswith("[00:00.00]")
    assert [e["type"] for e in events] == ["start", "file", "done"]
    assert events[1]["output"] == str(chart)


def test_timing_log(configure, tmp_path):
    log = tmp_path / "t.csv"
    configure(log=str(log))
    with pipeline._timing_log() as write:
        write("a.mp3", "")
    assert log.read_text().splitlines()[0] == "jobs_done,elapsed_s,file,error"
