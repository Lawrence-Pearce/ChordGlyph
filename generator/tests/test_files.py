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
    assert chart.read_text(encoding="utf-8-sig").startswith("[00:00.00]")
    assert [e["type"] for e in events] == ["start", "file", "done"]
    assert events[1]["output"] == str(chart)


def test_timing_log(configure, tmp_path):
    log = tmp_path / "t.csv"
    configure(log=str(log))
    with pipeline._timing_log() as write:
        write("a.mp3", "")
    assert log.read_text().splitlines()[0] == "jobs_done,elapsed_s,file,error"


def _library(tmp_path):
    """new.mp3 has no chart; cached.mp3 has a chart and cached results;
    old.mp3 has a chart but nothing to rebuild it from."""
    album = tmp_path / "Album"
    (album / "Chords").mkdir(parents=True)
    for name in ("new.mp3", "cached.mp3", "old.mp3"):
        (album / name).write_bytes(b"")
    (album / "Chords" / "cached.chord").write_text("x")
    (album / "Chords" / "old.chord").write_text("x")
    pipeline.save_cache(str(album / ".chord" / "cached.json"), make_data())
    return album


def test_relayout_picks_cached_charts_first(configure, tmp_path):
    configure(relayout=True)
    album = _library(tmp_path)
    found = pipeline.find_music_files(str(tmp_path), report=lambda t: None)
    assert found == [str(album / "cached.mp3"), str(album / "new.mp3")]


def test_scan_folder_counts(configure, tmp_path):
    cfg = configure()
    _library(tmp_path)
    assert pipeline.scan_folder(str(tmp_path), cfg) == {
        "songs": 3, "new": 1, "cached": 1, "uncached": 1}


def test_name_clash_warns_only_one_gets_a_chart(configure, tmp_path):
    configure()
    album = _library(tmp_path)
    (album / "new.flac").write_bytes(b"")   # same name as new.mp3, other format
    lines = []
    pipeline.find_music_files(str(tmp_path), report=lines.append)
    assert "new.flac and new.mp3 share a chart name: only one gets a chart" in lines


def test_scan_folder_warns_about_name_clash(configure, tmp_path, capsys):
    cfg = configure()
    album = _library(tmp_path)
    (album / "new.flac").write_bytes(b"")
    pipeline.scan_folder(str(tmp_path), cfg)
    assert "new.flac and new.mp3 share a chart name: only one gets a chart" \
        in capsys.readouterr().err


def test_unchanged_chart_is_not_rewritten(tmp_path):
    chart = tmp_path / "Chords" / "song.chord"
    pipeline.write_to_file(chart, "same")
    os.utime(chart, (0, 0))
    pipeline.write_to_file(chart, "same")
    assert chart.stat().st_mtime == 0
    pipeline.write_to_file(chart, "changed")
    assert chart.read_text(encoding="utf-8-sig") == "changed"


def test_relayout_of_cached_charts_never_loads_models(configure, tmp_path, monkeypatch):
    configure(relayout=True)
    album = _library(tmp_path)
    (album / "new.mp3").unlink()            # leave only charts that can be rebuilt

    def no_models(*args, **kwargs):
        raise AssertionError("models loaded for a cache-only run")
    monkeypatch.setattr(pipeline, "ensure_models", no_models)

    events = []
    pipeline.run_jobs(listener=events.append)
    files = [e for e in events if e["type"] == "file"]
    assert [(e["name"], e["reused"], e["error"]) for e in files] == [
        (os.path.join("Album", "cached.mp3"), True, "")]
    assert events[-1]["type"] == "done"
    chart = (album / "Chords" / "cached.chord").read_text(encoding="utf-8-sig")
    assert chart.startswith("[00:00.00]")


def test_cached_charts_come_before_loading_models(configure, tmp_path, monkeypatch):
    configure(relayout=True)
    _library(tmp_path)
    order = []
    monkeypatch.setattr(pipeline, "ensure_models", lambda **kw: order.append("load"))
    monkeypatch.setattr(pipeline, "safe_process",
                        lambda f: (order.append(os.path.basename(f)), (f, ""))[1])
    pipeline.run_jobs(listener=lambda e: None)
    assert order == ["cached.mp3", "load", "new.mp3"]


def test_charts_start_with_a_utf8_byte_order_mark(tmp_path):
    # without it the chord player reads the file in its default codepage,
    # usually Latin-1, and ø comes out as two wrong characters
    chart = tmp_path / "Chords" / "song.chord"
    pipeline.write_to_file(chart, "[00:00.00] Bø | %\n")
    assert chart.read_bytes().startswith(b"\xef\xbb\xbf")
    os.utime(chart, (0, 0))
    pipeline.write_to_file(chart, "[00:00.00] Bø | %\n")
    assert chart.stat().st_mtime == 0       # unchanged: not rewritten
