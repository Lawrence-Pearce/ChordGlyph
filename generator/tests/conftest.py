import pytest

from chordglyph import pipeline
from chordglyph.config import Config


def make_data(n_beats=33, beat=0.5, beats_per_bar=4, chords=None):
    """Synthetic cache dict: a steady beat at 120 bpm in 4/4."""
    beats = [i * beat for i in range(n_beats)]
    downbeats = beats[::beats_per_bar]
    if chords is None:
        chords = [
            [0.0, 4.0, "C:maj", 0.9],
            [4.0, 6.0, "A:min7", 0.8],
            [6.0, 8.0, "G:7/3", 0.4],
            [8.0, 16.0, "F:maj", 0.95],
        ]
    return {"version": pipeline.CACHE_VERSION, "beats": beats,
            "downbeats": downbeats, "chords": chords, "meta": {}}


@pytest.fixture
def configure(tmp_path):
    """Set up pipeline globals from Config overrides; returns the Config."""
    def _configure(**overrides):
        cfg = Config(input_dir=str(tmp_path), **overrides)
        pipeline.misc_init(cfg)
        return cfg
    return _configure


@pytest.fixture
def data():
    return make_data()
