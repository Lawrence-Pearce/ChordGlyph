import pytest

from chordglyph.config import parse_args


def test_defaults(tmp_path):
    cfg = parse_args([str(tmp_path)])
    assert cfg.device == "auto" and cfg.torch_threads == 0 and cfg.log is None


def test_download_models_needs_no_folder():
    assert parse_args(["--download-models"]).download_models


@pytest.mark.parametrize("args", [
    [],
    ["/definitely/not/here"],
    ["{d}", "--reformat", "--reinfer"],
    ["{d}", "--relayout", "--reinfer"],
    ["{d}", "--output-folder", "a/b"],
    ["{d}", "--confidence-threshold", "2"],
    ["{d}", "--cache-folder", "Chords"],
])
def test_rejects_bad_input(tmp_path, args):
    with pytest.raises(SystemExit):
        parse_args([a.format(d=tmp_path) for a in args])


def test_output_ext_gets_a_dot(tmp_path):
    assert parse_args([str(tmp_path), "--output-ext", "txt"]).output_ext == ".txt"
