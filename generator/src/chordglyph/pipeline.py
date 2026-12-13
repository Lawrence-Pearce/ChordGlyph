"""Find audio files, run the chord and beat models, and write .chord files.

Model output is cached as JSON next to each song (in ``cache_folder``), so
the chart layout can be changed later with --reformat without re-running
the models.
"""

from __future__ import annotations

import bisect
import csv
import json
import multiprocessing
import os
import pickle
import sys
import time
import warnings
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .audio import is_audio_file, load_mono
from .progress import Progress

if TYPE_CHECKING:                       # only the type checker sees these
    # heavy (torch / tensorflow): imported for real only in init_worker(),
    # so --reformat runs without loading either
    import threading
    from collections.abc import Callable

    from beat_this.inference import Audio2Beats
    from crema.models.chord import ChordModel

    from .config import Config

CHORD_MODEL: ChordModel | None = None
BEAT_MODEL: Audio2Beats | None = None
CONFIG: Config | None = None
MODEL_KEY = None    # settings the loaded models were built with

CACHE_VERSION = 2   # bump if the layout of the cached dict changes
CACHE_EXT = ".json"
LEGACY_CACHE_EXT = ".pkl"   # version 1 caches, read once and converted

PLAYER_TIME_LIMIT = 100 * 60   # seconds: the player reads at most two minute digits
CHART_TRUNCATED_NOTE = "only the first 99:59 is charted (the player can't show more)"


class ChordGlyphError(Exception):
    """A per-file problem worth showing to the user as-is."""


class DamagedCacheError(ChordGlyphError):
    """A song's saved results can't be read (cut short, edited by hand, or
    from a version of ChordGlyph that saved them differently)."""


class NeedsListening(Exception):
    """Raised instead of listening, when listening isn't allowed (the models
    aren't loaded yet): the song goes in the queue for listening instead."""


# inference: raw model output only, no formatting, so it can be cached

def infer(signal, sr):
    """
    Run both models and return their raw output as a plain dict:

        beats, downbeats: lists of seconds, straight from the beat model
        chords: list of [start, end, harte_label, confidence], unfiltered
    """
    beats, downbeats = BEAT_MODEL(signal, sr)
    annotation = CHORD_MODEL.predict(y=signal, sr=sr)

    chords = []
    for obs in annotation.data:
        confidence = None if obs.confidence is None else float(obs.confidence)
        chords.append([float(obs.time), float(obs.time + obs.duration),
                       str(obs.value), confidence])

    return {
        "version": CACHE_VERSION,
        "beats": [float(b) for b in beats],
        "downbeats": [float(b) for b in downbeats],
        "chords": chords,
        "meta": {"beat_checkpoint": CONFIG.beat_checkpoint, "dbn": CONFIG.dbn},
    }


def extract_chords(raw_chords, cfg=None):
    """
    Filter and relabel the cached chord segments for output.

    Return (start, end, label, confidence) tuples. Labels stay in Harte
    notation (e.g. 'C:maj') at compact level 0, otherwise they are shortened (Cm).

    The formatting functions take an optional `cfg`; without one they use the
    run's CONFIG. The GUI's layout preview passes its own, so it never
    touches a run that's in progress.
    """
    cfg = cfg or CONFIG
    segments = []
    for start, end, value, confidence in raw_chords:
        if confidence is not None and confidence < cfg.confidence_threshold:
            continue
        if cfg.compact_level != 0:
            value = compact_chord(value, cfg)
        segments.append((start, end, value, confidence))

    return segments


# output formatting functions

def compact_chord(harte, cfg=None):
    """Compact harte notation"""
    cfg = cfg or CONFIG
    quality_names = quality_map(cfg.compact_level, cfg.ascii_only)
    if harte in ("N", "X"):
        return harte
    root, _, rest = harte.partition(":")
    quality, slash, bass = rest.partition("/")

    if cfg.compact_level == 2: # delete everything after /
        return root + quality_names.get(quality, quality)

    return root + quality_names.get(quality, quality) + (slash + bass)


def format_chords(data, cfg=None, report=None):
    """Turn cached inference results into the text of a .chord file.

    The chart is built on the beat grid: every cell is one beat (or a
    fraction of one, with subdivisions) and holds the chord sounding at its
    middle. Lines start on the song's downbeats, so each bar begins a new
    line wherever the beat tracker found it, and a bar is split into lines
    of `beats_per_bar` cells (one bar a line at subdivisions 1, half a bar
    at 2). Beats before the first downbeat (a pickup) get a shorter line.

    A chart that would run past the player's 99:59 stops there; `report`
    (default: stderr) is told why, so the caller can log it for the song.
    """
    cfg = cfg or CONFIG
    beats = np.asarray(data["beats"], dtype=np.float64)
    downbeats = np.asarray(data["downbeats"], dtype=np.float64)

    if len(beats) < 2:
        raise ChordGlyphError("couldn't find a beat (too short, silent, or no rhythm)")
    beat_length = float(np.median(np.diff(beats)))
    if not beat_length > 0:
        raise ChordGlyphError("couldn't work out the beat length")

    _, beats_per_bar = get_time_sig(beats, downbeats)
    bar_starts = _downbeat_indexes(beats, downbeats)

    if cfg.subdivisions > 1:
        # High division will give better accuracy at the cost of wasted space
        idx = np.arange(len(beats))
        idx_fine = np.linspace(0, len(beats) - 1, (len(beats) - 1) * cfg.subdivisions + 1)
        beats = np.interp(idx_fine, idx, beats)
        bar_starts = [i * cfg.subdivisions for i in bar_starts]

    segments = extract_chords(data["chords"], cfg)
    if not segments:
        raise ChordGlyphError("no chords found (try a lower --confidence-threshold)")

    # no cells after the music ends (the beat list often ends on its last beat)
    song_end = max(chord[1] for chord in data["chords"])
    beats = beats[beats < song_end - 1e-6]
    if len(beats) == 0:
        raise ChordGlyphError("couldn't find a beat (too short, silent, or no rhythm)")
    cell_length = beat_length / cfg.subdivisions
    ends = np.append(beats[1:], beats[-1] + cell_length)
    labels = _cell_labels(segments, (beats + ends) / 2)
    lines = _line_spans(len(beats), bar_starts, beats_per_bar)
    # the player reads at most two minute digits: stop at 99:59
    cut = next((i for i, (first, _) in enumerate(lines)
                if beats[first] >= PLAYER_TIME_LIMIT), len(lines))
    if cut < len(lines):
        (report or _stderr)(CHART_TRUNCATED_NOTE)
        lines = lines[:cut]
    return _write_lines(beats, labels, lines, cfg.repeat_chord_names)


def _downbeat_indexes(beats, downbeats):
    """The beat each downbeat falls on, in order, without repeats."""
    if len(downbeats) == 0:
        return []
    nearest = np.abs(beats[:, None] - downbeats[None, :]).argmin(axis=0)
    return sorted({int(i) for i in nearest})


def _cell_labels(segments, middles):
    """The chord name for every cell: the chord sounding at the cell's
    middle, or "%" while the chord before it is still playing. A cell no
    chord covers (a gap left by the confidence setting) carries on the
    chord before it; before the first chord it is "N"."""
    starts = [seg[0] for seg in segments]
    labels = []
    playing = None
    for middle in middles:
        i = bisect.bisect_right(starts, middle) - 1
        chord = segments[i][2] if i >= 0 and middle < segments[i][1] else None
        if chord is None:
            chord = playing if playing is not None else "N"
        labels.append("%" if chord == playing else chord)
        playing = chord
    return labels


def _line_spans(n_cells, bar_starts, cells_per_line):
    """(first, last + 1) cell of every line. A line never crosses a bar
    line, so every downbeat starts a new line."""
    bounds = sorted({0, *(i for i in bar_starts if 0 < i < n_cells), n_cells})
    spans = []
    for start, end in zip(bounds, bounds[1:]):
        for first in range(start, end, cells_per_line):
            spans.append((first, min(first + cells_per_line, end)))
    return spans


def _write_lines(times, labels, spans, repeat_chord_names):
    """The chart text: a time tag, then the line's cells padded to one width."""
    if repeat_chord_names:
        labels = list(labels)
        playing = None
        starts = {first for first, _ in spans}
        for i, label in enumerate(labels):
            if label != "%":
                playing = label
            elif i in starts and playing is not None:
                labels[i] = playing         # name the chord again at each line start
    width = max(len(label) for label in labels)
    out = []
    for first, end in spans:
        cells = "|".join(f"{label:^{width}s}" for label in labels[first:end])
        out.append(f"[{format_time(times[first])}] {cells}\n")
    return "".join(out)


def format_time(seconds):
    """Seconds as mm:ss.xx, the lyric-file time tag format the plugin reads.
    Minutes keep counting past 59 (e.g. 72:05.10). The plugin reads at most
    two minute digits, so charts stop at PLAYER_TIME_LIMIT (see below)."""
    minutes = int(seconds // 60)
    secs = seconds % 60
    return f"{minutes:02d}:{secs:05.2f}"


def get_time_sig(beats, downbeats):
    """The song's usual number of beats in a bar, from the gaps between
    downbeats (most common wins). Lines are this many cells long."""
    if len(downbeats) < 2:
        return np.array([], dtype=int), 4      # not enough bars to tell: assume 4/4
    db_idx = np.abs(beats[:, None] - downbeats[None, :]).argmin(axis=0)
    beats_per_bar = np.diff(db_idx)  # e.g. [4 4 4 4 3 4 4 ...]

    time_sig_numerator = int(np.bincount(beats_per_bar).argmax())  # most common value
    if time_sig_numerator < 1:
        time_sig_numerator = 4
    return beats_per_bar, time_sig_numerator


# file handling

def _audio_files(directory, cfg):
    """Every supported audio file under `directory`, unsorted."""
    for current_folder, subfolders, file_names in os.walk(directory):
        # never descend into our own output/cache folders or Rockbox's
        subfolders[:] = [d for d in subfolders
                         if d not in (cfg.output_folder, cfg.cache_folder, ".rockbox")]
        for file_name in file_names:
            if file_name.startswith("._"):          # macOS resource-fork junk
                continue
            file_path = os.path.join(current_folder, file_name)
            if is_audio_file(file_path):
                yield file_path


def _song_state(file_path, cfg):
    """'new' (no chart yet), 'cached' (a chart and cached results, so its
    layout can be redone without listening) or 'uncached' (a chart only)."""
    if not os.path.exists(_chart_path(file_path, cfg)):
        return "new"
    if any(os.path.exists(_cache_path(file_path, cfg, ext))
           for ext in (CACHE_EXT, LEGACY_CACHE_EXT)):
        return "cached"
    return "uncached"


def scan_folder(directory, cfg):
    """Count what a run on `directory` with `cfg` would do. Doesn't touch
    the pipeline's globals, so it's safe while a run is going."""
    counts = {"songs": 0, "new": 0, "cached": 0, "uncached": 0}
    for file_path in _audio_files(directory, cfg):
        counts["songs"] += 1
        counts[_song_state(file_path, cfg)] += 1
    return counts


def find_music_files(directory, report=None, cli=True):
    """
    Walk `directory` and all of its subdirectories, and return a sorted list
    of the paths of every supported audio file that still needs doing.

    Songs that already have a chart are skipped, unless --overwrite (all of
    them) or --relayout (those with cached results). Songs whose cache can
    be reused come first: they take moments, and the ETA then settles on
    the songs that need listening to.

    Paths are built from the `directory` argument, so a relative directory
    gives relative paths and an absolute directory gives absolute paths.
    """
    music_file_paths = []
    skipped = relaid = 0

    for file_path in _audio_files(directory, CONFIG):
        state = _song_state(file_path, CONFIG)
        if state == "new" or CONFIG.overwrite:
            music_file_paths.append(file_path)
        elif state == "cached" and CONFIG.relayout:
            music_file_paths.append(file_path)
            relaid += 1
        else:
            skipped += 1

    say = report or _stderr
    if relaid:
        say(f"Updating the layout of {relaid} existing chart{'s' if relaid != 1 else ''} "
            f"from saved results (no listening needed)")
    if skipped:
        text = f"Skipping {skipped} song{'s' if skipped != 1 else ''} that already have a chart"
        if CONFIG.relayout:
            text += " but no saved results to rebuild it from"
        elif cli:
            text += " (use --relayout or --overwrite to redo)"
        say(text)
    return sorted(music_file_paths, key=lambda f: (not _reuses_cache(f), f))


def _reuses_cache(file_path):
    return not CONFIG.reinfer and existing_cache(file_path) is not None


def _stderr(text):
    if sys.stderr:
        print(text, file=sys.stderr, flush=True)


def _chart_path(music_file_path, cfg):
    stem = Path(os.path.splitext(music_file_path)[0])
    return os.path.join(str(stem.parent), cfg.output_folder, stem.name + cfg.output_ext)


def _cache_path(music_file_path, cfg, ext=CACHE_EXT):
    stem = Path(os.path.splitext(music_file_path)[0])
    return os.path.join(str(stem.parent), cfg.cache_folder, stem.name + ext)


def generate_chord_file_path(music_file_path):
    """Return .chord file path for given music file"""
    return _chart_path(music_file_path, CONFIG)


def generate_cache_path(music_file_path, ext=CACHE_EXT):
    """Return the cached-inference path for given music file."""
    return _cache_path(music_file_path, CONFIG, ext)


def existing_cache(music_file_path):
    """Path of this song's cache (current or legacy format), or None."""
    for ext in (CACHE_EXT, LEGACY_CACHE_EXT):
        path = generate_cache_path(music_file_path, ext)
        if os.path.exists(path):
            return path
    return None


def chord_path_from_cache(cache_path):
    """Return the .chord path that belongs to a cache file (audio not needed)."""
    cache = Path(cache_path)
    song_dir = cache.parent.parent          # <song dir>/<cache_folder>/<stem>.json
    return os.path.join(str(song_dir), CONFIG.output_folder, cache.stem + CONFIG.output_ext)


def write_to_file(filepath, content):
    """Write content to filepath, create subdirs if needed."""
    output = Path(filepath)
    try:
        if output.read_text(encoding="utf-8-sig") == content:
            return      # unchanged: spare the player's disk a rewrite
    except (OSError, UnicodeDecodeError):
        pass
    output.parent.mkdir(parents=True, exist_ok=True)
    # The byte-order mark tells the chord player the file is UTF-8 (for ø).
    # Without one it uses the player's default codepage, usually Latin-1.
    output.write_text(content, encoding="utf-8-sig")


def save_cache(cache_path, data):
    """Write the cache atomically: a crash never leaves a half-written file."""
    cache = Path(cache_path)
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_name(cache.name + ".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, cache)


def load_cache(cache_path):
    """Load cached inference results, converting a legacy pickle cache to
    JSON. Raises DamagedCacheError if the file can't be used."""
    try:
        if cache_path.endswith(LEGACY_CACHE_EXT):
            return _migrate_legacy_cache(cache_path)
        data = json.loads(Path(cache_path).read_text(encoding="utf-8"))
    except (ValueError, KeyError, TypeError, EOFError, pickle.UnpicklingError) as e:
        # JSONDecodeError and UnicodeDecodeError are ValueErrors
        raise DamagedCacheError("its saved results are damaged") from e
    if (not isinstance(data, dict) or data.get("version") != CACHE_VERSION
            or not all(isinstance(data.get(key), list)
                       for key in ("beats", "downbeats", "chords"))):
        raise DamagedCacheError("its saved results are damaged or from another version")
    return data


def _migrate_legacy_cache(pkl_path):
    """Read a version 1 cache (pickle, from before the public release) and
    save it as JSON next to it. Pickles can run code when loaded, so this is
    only for caches you made yourself; delete .pkl files you didn't."""
    with open(pkl_path, "rb") as f:
        old = pickle.load(f)  # noqa: S301 - see docstring
    if not isinstance(old, dict) or old.get("version") != 1:
        raise ValueError(f"unsupported cache format in {pkl_path}")
    data = {
        "version": CACHE_VERSION,
        "beats": [float(b) for b in old["beats"]],
        "downbeats": [float(b) for b in old["downbeats"]],
        "chords": [[float(s), float(e), str(v), None if c is None else float(c)]
                   for s, e, v, c in old["chords"]],
        "meta": dict(old.get("meta", {})),
    }
    save_cache(pkl_path[: -len(LEGACY_CACHE_EXT)] + CACHE_EXT, data)
    return data


# single process functions

def process_single_file(file_path, listen=True):
    """Process single music file: infer (or reuse the cache), save output.
    A damaged cache is listened to again, unless `listen` is False: then
    NeedsListening is raised, for a caller that hasn't loaded the models.

    Return a note worth logging for the song ("" if none), e.g. that the
    chart stopped at 99:59. It travels back through safe_process because
    per-file output is silenced while a file is being processed."""
    cache_path = None if CONFIG.reinfer else existing_cache(file_path)
    data = None

    if cache_path is not None:
        try:
            data = load_cache(cache_path)
        except DamagedCacheError:
            if not listen:
                raise NeedsListening from None
    if data is None:
        signal, sr = load_mono(file_path)
        if len(signal) < sr * 2:
            raise ChordGlyphError("shorter than 2 seconds")
        data = infer(signal, sr)
        save_cache(generate_cache_path(file_path), data)

    notes = []
    write_to_file(generate_chord_file_path(file_path),
                  format_chords(data, report=notes.append))
    return notes[0] if notes else ""


@contextmanager
def silence_fds():
    """
    Send stdout and stderr to /dev/null at the OS level, so C libraries are
    muted too (e.g. mpg123's "Illegal Audio-MPEG-Header" notes). Python's
    warnings filters can't reach output written straight to fd 1 / fd 2.
    Does nothing when there is no console to silence (GUI without a terminal).
    """
    for stream in (sys.stdout, sys.stderr):
        if stream:
            stream.flush()
    try:
        saved = [os.dup(1), os.dup(2)]
    except OSError:
        yield
        return
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        yield
    finally:
        for stream in (sys.stdout, sys.stderr):
            if stream:
                stream.flush()
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        for fd in (*saved, devnull):
            os.close(fd)


def safe_process(file_path, listen=True):
    """Process one file; return (path, error, note) instead of raising.
    Below verbosity 2, anything printed while processing is hidden.
    NeedsListening (only with listen=False) is passed on."""
    try:
        with silence_fds() if CONFIG.verbosity < 2 else nullcontext():
            note = process_single_file(file_path, listen)
        return file_path, "", note
    except NeedsListening:
        raise
    except ChordGlyphError as e:
        return file_path, str(e), ""
    except Exception as e:
        return file_path, repr(e), ""

# Init functions
# Chord quality names for each level. docs/chord-names.md shows every one of
# them, and a test checks that page against these tables: change both.
#
# Short (level 2) keeps names to four characters or fewer with a two-letter
# root (G#s4), because the widest name sets every cell's width. The one
# exception is minor-major 7th (G#mM7), which is rare.
QUALITY_SHORT = {
    "maj": "", "min": "m", "aug": "a", "dim": "d",
    "sus2": "s2", "sus4": "s4",
    "maj6": "6", "min6": "m6",
    "7": "7", "maj7": "M7", "min7": "m7",
    "dim7": "d7", "hdim7": "ø", "minmaj7": "mM7",
}
# Short with --ascii: for player fonts that have no ø
QUALITY_SHORT_ASCII = {**QUALITY_SHORT, "hdim7": "h"}
QUALITY_LONG = {
    "maj": "", "min": "m", "aug": "aug", "dim": "dim",
    "sus2": "sus2", "sus4": "sus4",
    "maj6": "6", "min6": "m6",
    "7": "7", "maj7": "maj7", "min7": "m7",
    "dim7": "dim7", "hdim7": "m7b5", "minmaj7": "mMaj7",
}


def quality_map(compact_level, ascii_only=False):
    """Harte quality -> short name, for compact level 2 (terse) or 1."""
    if compact_level == 2:
        return QUALITY_SHORT_ASCII if ascii_only else QUALITY_SHORT
    return QUALITY_LONG


def misc_init(cfg: Config):
    global CONFIG
    CONFIG = cfg


def _torch_threads():
    if CONFIG.torch_threads:
        return CONFIG.torch_threads
    workers = CONFIG.jobs if CONFIG.use_pool else 1
    return max(1, (os.cpu_count() or 1) // workers)


def _resolve_device(torch):
    if CONFIG.device != "auto":
        return CONFIG.device
    return "cuda" if torch.cuda.is_available() else "cpu"


def init_worker(cfg: Config | None = None):
    """Load the models. Spawned pool workers start with fresh globals, so
    they get the config passed in and set it up here."""
    global CHORD_MODEL, BEAT_MODEL, MODEL_KEY
    if cfg is not None:
        misc_init(cfg)

    if CONFIG.verbosity == 0:
        # TF reads this once, when its C++ library loads: must be set before import
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
        warnings.simplefilter("ignore")

    # import now to avoid loading issues
    import torch
    torch.set_num_threads(_torch_threads())
    import crema.models.chord
    from beat_this.inference import Audio2Beats

    CHORD_MODEL = crema.models.chord.ChordModel()
    BEAT_MODEL = Audio2Beats(checkpoint_path=CONFIG.beat_checkpoint,
                             device=_resolve_device(torch), dbn=CONFIG.dbn)
    MODEL_KEY = _model_key()

    if CONFIG.verbosity < 2:
        # startup is over: hide per-file output that would break the progress line
        import tensorflow as tf
        tf.keras.utils.disable_interactive_logging()  # Keras bar on every predict
        tf.get_logger().setLevel("ERROR")
        warnings.simplefilter("ignore")               # e.g. librosa FutureWarning


def _model_key():
    return (CONFIG.beat_checkpoint, CONFIG.device, CONFIG.dbn, _torch_threads())


def ensure_models(listener=None, report=None):
    """Load the models unless this process already has them with the same
    settings (the GUI runs many jobs in one process). `report`, if given,
    shows the "loading" note instead of sending it to `listener`."""
    if CHORD_MODEL is None or BEAT_MODEL is None or MODEL_KEY != _model_key():
        (report or (lambda t: _report(listener, t)))("Loading models...")
        init_worker()


def _log_environment():
    """Print what an install bug report needs: versions, paths and devices."""
    import platform
    from importlib import metadata

    _stderr(f"  Python {platform.python_version()} at {sys.executable}")
    _stderr(f"  System: {platform.platform()} ({platform.machine()})")
    home = str(Path.home())
    _stderr(f"  Home folder: {home}"
            + ("" if home.isascii() else "  (contains non-ASCII characters)"))
    for package in ("numpy", "torch", "tensorflow", "crema", "beat_this",
                    "librosa", "soundfile"):
        try:
            version = metadata.version(package)
        except metadata.PackageNotFoundError:
            version = "not installed"
        _stderr(f"  {package}: {version}")
    _stderr(f"  Settings: beat_checkpoint={CONFIG.beat_checkpoint} "
            f"device={CONFIG.device} dbn={CONFIG.dbn}")


def _download_beat_checkpoint():
    """Fetch a named beat_this checkpoint into torch's hub cache, where
    beat_this looks for it. Done here rather than left to beat_this, which
    prints a progress line for every 0.2% (hundreds of lines in the log)."""
    name = CONFIG.beat_checkpoint
    if os.path.exists(name) or name.startswith(("http://", "https://")):
        _stderr(f"  using {name} (not a named checkpoint, beat_this loads it)")
        return
    import torch
    from beat_this.inference import CHECKPOINT_URL

    path = Path(torch.hub.get_dir()) / "checkpoints" / f"beat_this-{name}.ckpt"
    if path.exists():
        _stderr(f"  already downloaded: {path}")
        return
    url = f"{CHECKPOINT_URL}/{name}.ckpt"
    _stderr(f"  from {url}\n  to {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.hub.download_url_to_file(url, str(path), progress=False)
    _stderr(f"  {path.stat().st_size / 1e6:.0f} MB")


def download_models():
    """Load both models once (downloading the beat checkpoint if needed) and
    run them on a few seconds of tone, to prove the install works. Each step
    is named as it starts, so a failure says where it happened."""
    import faulthandler
    if sys.stderr:
        faulthandler.enable()   # a crash in native code still leaves a trace

    _stderr("Downloading and checking models (first time only)...")
    _log_environment()
    sr = 22050
    t = np.arange(sr * 3) / sr
    tone = (0.1 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)

    if CONFIG.verbosity >= 2:
        _stderr("  TensorFlow, Keras, crema and librosa print deprecation warnings "
                "while loading: they are expected and harmless.")

    steps = [
        ("Downloading the beat model (first time only)", _download_beat_checkpoint),
        ("Loading the models", init_worker),
        ("Testing the beat model", lambda: BEAT_MODEL(tone, sr)),
        ("Testing the chord model", lambda: CHORD_MODEL.predict(y=tone, sr=sr)),
    ]
    for name, step in steps:
        _stderr(f"[{time.strftime('%H:%M:%S')}] {name}...")
        start = time.perf_counter()
        try:
            # TensorFlow prints alarming-looking GPU notes even when all is well
            with silence_fds() if CONFIG.verbosity < 2 else nullcontext():
                step()
        except BaseException:
            _stderr(f"Model check failed at: {name}"
                    + ("" if CONFIG.verbosity >= 2 else
                       " (run with --verbosity 2 to see the libraries' own output)"))
            raise
        _stderr(f"  done in {time.perf_counter() - start:.1f} s")
    _stderr("Models ready.")


# run functions
def find_cache_files(directory):
    """Return a sorted list of every cache file under `directory`, preferring
    the JSON cache when a song has both it and a legacy pickle."""
    caches = {}
    for current_folder, _subfolders, file_names in os.walk(directory):
        if os.path.basename(current_folder) != CONFIG.cache_folder:
            continue
        for file_name in file_names:
            stem, ext = os.path.splitext(file_name)
            key = os.path.join(current_folder, stem)
            if ext == CACHE_EXT or (ext == LEGACY_CACHE_EXT and key not in caches):
                caches[key] = os.path.join(current_folder, file_name)
    return sorted(caches.values())


def reformat_all(listener=None, stop=None):
    """Rebuild every output file from the cache. No models are loaded."""
    cache_paths = find_cache_files(CONFIG.input_dir)
    if not cache_paths:
        _report(listener, "Nothing to reformat: no cached results found")
        _emit_empty_done(listener)
        return

    progress = Progress(len(cache_paths), listener=listener)
    for cache_path in cache_paths:
        if stop is not None and stop.is_set():
            progress.close(stopped=True)
            return
        error = ""
        notes = []
        output = chord_path_from_cache(cache_path)
        try:
            write_to_file(output, format_chords(load_cache(cache_path),
                                                report=notes.append))
        except DamagedCacheError as e:
            error = f"{e}: make its chart again with --reinfer"
        except ChordGlyphError as e:
            error = str(e)
        except Exception as e:
            error = repr(e)
        # name it like the song: <album dir>/<song name>, not the cache file
        song = os.path.join(os.path.dirname(os.path.dirname(cache_path)),
                            os.path.splitext(os.path.basename(cache_path))[0])
        progress.update(_progress_name(song), error, None if error else output,
                        reused=True, note=notes[0] if notes else "")
    progress.close()


def _progress_name(file_path):
    return os.path.relpath(file_path, CONFIG.input_dir)


def _emit_empty_done(listener):
    if listener is not None:
        listener({"type": "done", "done": 0, "failed": 0, "total": 0,
                  "elapsed": 0, "stopped": False})


def _report(listener, text):
    _stderr(text)
    if listener is not None:
        listener({"type": "message", "text": text})


@contextmanager
def _timing_log():
    """Yield a function that logs one finished file, or a no-op without --log."""
    if not CONFIG.log:
        yield lambda path, error: None
        return
    start = time.perf_counter()
    count = 0
    with open(CONFIG.log, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["jobs_done", "elapsed_s", "file", "error"])

        def log(path, error):
            nonlocal count
            count += 1
            writer.writerow([count, round(time.perf_counter() - start, 3), path, error])
            f.flush()                   # a crash or Ctrl-C keeps what's logged so far

        yield log


def run_jobs(listener=None, stop=None):
    music_files = find_music_files(CONFIG.input_dir,
                                   report=lambda t: _report(listener, t),
                                   cli=listener is None)
    if not music_files:
        _report(listener, "Nothing to do: no new songs found")
        _emit_empty_done(listener)
        return

    # Charts rebuilt from the cache need no models: do them first, straight
    # away, and only load the models (or start workers) for songs that need
    # listening to. find_music_files already puts the cached ones first.
    quick = [f for f in music_files if _reuses_cache(f)]
    slow = music_files[len(quick):]         # grows if a cache turns out damaged

    def stopped():
        return stop is not None and stop.is_set()

    with _timing_log() as log:
        progress = Progress(len(music_files), listener=listener,
                            draw_now=not (slow and CONFIG.use_pool))

        def finish(path, error, note="", reused=False):
            log(path, error)
            progress.update(_progress_name(path), error,
                            None if error else generate_chord_file_path(path),
                            reused=reused, note=note)

        for f in quick:
            if stopped():
                progress.close(stopped=True)
                return
            try:
                finish(*safe_process(f, listen=False), reused=True)
            except NeedsListening:
                progress.message(f"Listening to {_progress_name(f)} again: "
                                 "its saved results are damaged")
                slow.append(f)

        if not slow or stopped():
            progress.close(stopped=stopped())
            return

        # model loading isn't time spent on songs: keep it out of the ETA
        load_start = time.perf_counter()
        if not CONFIG.use_pool:
            ensure_models(report=progress.message)
            progress.exclude(time.perf_counter() - load_start)
            for f in slow:
                if stopped():
                    break
                finish(*safe_process(f), reused=False)
            progress.close(stopped=stopped())
            return

        # pool: model loading happens in the workers, so early ETAs run a bit long
        progress.message(f"Starting {CONFIG.jobs} workers...")
        ctx = multiprocessing.get_context("spawn")
        with ctx.Pool(processes=CONFIG.jobs, initializer=_init_pool_worker,
                      initargs=(CONFIG, _LOAD_MODELS)) as p:
            for path, error, note, load_error in p.imap_unordered(_pool_process, slow):
                if load_error:
                    # leaving the with-block terminates the pool
                    raise ChordGlyphError(f"couldn't load the models: {load_error}")
                finish(path, error, note, reused=False)
                if stopped():
                    break
        progress.close(stopped=stopped())


# A worker whose initializer raises is replaced by a new one that fails the
# same way, forever, and the run never ends. So the initializer keeps the
# error, and the worker hands it back with the first song it's given.
_LOAD_MODELS = init_worker      # swapped in tests for a loader that fails
_LOAD_ERROR = None


def _init_pool_worker(cfg, load_models):
    global _LOAD_ERROR
    try:
        load_models(cfg)
    except BaseException as e:      # noqa: BLE001 - reported with the first song
        misc_init(cfg)
        _LOAD_ERROR = f"{type(e).__name__}: {e}"


def _pool_process(file_path):
    if _LOAD_ERROR is not None:
        return file_path, "", "", _LOAD_ERROR
    path, error, note = safe_process(file_path)
    return path, error, note, None


# launcher
def run(cfg: Config,
        listener: Callable[[dict], None] | None = None,
        stop: threading.Event | None = None):
    """Run one job described by `cfg`. `listener` gets progress events and
    `stop` (a threading.Event) ends the run early, both used by the GUI."""
    misc_init(cfg)
    if cfg.download_models:
        download_models()
    elif cfg.reformat:
        reformat_all(listener, stop)
    else:
        run_jobs(listener, stop)
