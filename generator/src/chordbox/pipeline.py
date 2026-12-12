from __future__ import annotations
import multiprocessing
import os
import sys
import pickle
from contextlib import contextmanager
import warnings
from typing import LiteralString
import numpy as np
import soundfile as sf
from pathlib import Path
from typing import TYPE_CHECKING
from progress import Progress

if TYPE_CHECKING:                       # only the type checker sees these
    # heavy (torch / tensorflow): imported for real only in init_worker(),
    # so --reformat runs without loading either
    from beat_this.inference import Audio2Beats
    from crema.models.chord import ChordModel
    from config import Config

CHORD_MODEL: ChordModel | None = None
BEAT_MODEL: Audio2Beats | None = None
CONFIG: Config | None = None


CANDIDATE_EXTENSIONS = {} # working sound file extensions. TODO: m4a support
QUALITY = {} # harte notation quality converter mapping

CACHE_VERSION = 1   # bump if the layout of the cached dict changes
CACHE_EXT = ".pkl"


# inference: raw model output only, no formatting, so it can be cached

def infer(signal, sr):
    """
    Run both models and return their raw output as a plain dict:

        beats, downbeats: float64 arrays of seconds, straight from the beat model
        chords: list of (start, end, harte_label, confidence), unfiltered

    Only builtins and numpy arrays, so the pickle never depends on our classes.
    """
    beats, downbeats = BEAT_MODEL(signal, sr)
    annotation = CHORD_MODEL.predict(y=signal, sr=sr)

    chords = []
    for obs in annotation.data:
        confidence = None if obs.confidence is None else float(obs.confidence)
        chords.append((float(obs.time), float(obs.time + obs.duration),
                       str(obs.value), confidence))

    return {
        "version": CACHE_VERSION,
        "beats": np.asarray(beats, dtype=np.float64),
        "downbeats": np.asarray(downbeats, dtype=np.float64),
        "chords": chords,
        "meta": {"beat_checkpoint": CONFIG.beat_checkpoint, "dbn": CONFIG.dbn},
    }


def extract_chords(raw_chords):
    """
    Filter and relabel the cached chord segments for output.

    Return (start, end, label, confidence) tuples. Labels stay in Harte
    notation (e.g. 'C:maj') at compact level 0, otherwise they are shortened (Cm).
    """
    segments = []
    for start, end, value, confidence in raw_chords:
        if confidence is not None and confidence < CONFIG.confidence_threshold:
            continue
        if CONFIG.compact_level != 0:
            value = compact_chord(value)
        segments.append((start, end, value, confidence))

    return segments


# output formating functions

def get_median_difference_beats(beats):
    differences = np.diff(beats)
    return np.median(differences)

def compact_chord(harte):
    """Compact harte notation"""
    if harte in ("N", "X"):
        return harte
    root, _, rest = harte.partition(":")
    quality, slash, bass = rest.partition("/")

    if CONFIG.compact_level == 2: # delete everything after /
        return root + QUALITY.get(quality, quality)

    return root + QUALITY.get(quality, quality) + (slash + bass)


def format_chords(data):
    """Turn cached inference results into the text of a .chord file."""
    beats = data["beats"]
    downbeats = data["downbeats"]

    _, beats_per_bar = get_time_sig(beats, downbeats)

    if CONFIG.subdivisions > 1:
    # High division will give better accuracy at the cost of wasted space
        idx = np.arange(len(beats))
        idx_fine = np.linspace(0, len(beats) - 1, (len(beats) - 1) * CONFIG.subdivisions + 1)

        beats =  np.interp(idx_fine, idx, beats)

    return make_chord_cells(data["chords"], beats, beats_per_bar)


def format_time(seconds):
    """conver seconds to minutes:seconds. TODO: Hours?"""
    minutes = int(seconds // 60)
    secs = seconds % 60
    return f"{minutes:02d}:{secs:05.2f}"


def chords_to_beats(raw_chords, beat_length):
    """Yield (time, label) for every beat: the chord, then "%" while it holds."""
    for start, end, chord, _confidence in extract_chords(raw_chords):
        beats_spanned = max(1, int((end - start) // beat_length))
        yield start, chord
        for i in range(1, beats_spanned):
            yield start + i * beat_length, "%"

def replace_filler(cells, beats_per_bar):
    """Put the chord name again at the start of every bar, replacing %."""
    chord_name = ""
    for i in range(len(cells)):
        if cells[i][1] != "%":
            chord_name = cells[i][1]
        if i % beats_per_bar == 0 and chord_name != "":
            cells[i] = (cells[i][0], chord_name)

    return cells


def make_chord_cells(raw_chords, beats, beats_per_bar):
    """call chord extract and place chords into cells"""
    chords_content = ""
    beat_length = get_median_difference_beats(beats)
    cells = list(chords_to_beats(raw_chords, beat_length))

    cell_width = max(len(l) for _, l in cells)

    if CONFIG.repeat_chord_names:
        cells = replace_filler(cells, beats_per_bar)

    for i in range(0, len(cells), beats_per_bar):
        bar = cells[i:i + beats_per_bar]
        bar_start_time = bar[0][0]

        row = ""
        for _, label in bar:
            row += f"{label:^{cell_width}s}|"

        row = row[:-1]
        chords_content += f"[{format_time(bar_start_time)}] {row}\n"
    return chords_content

def get_time_sig(beats, downbeats):
    """Calculates the overall beat. TODO: Make sliding window to deal with meter changes"""
    db_idx = np.abs(beats[:, None] - downbeats[None, :]).argmin(axis=0)
    beats_per_bar = np.diff(db_idx)  # e.g. [4 4 4 4 3 4 4 ...]

    time_sig_numerator = np.bincount(beats_per_bar).argmax()  # most common value
    return beats_per_bar, time_sig_numerator



# file handling
def has_candidate_extension(file_path):
    """Return True if the file's extension is one soundfile might support."""
    _, extension = os.path.splitext(file_path)
    return extension.lower() in CANDIDATE_EXTENSIONS


def find_music_files(directory):
    """
    Walk `directory` and all of its subdirectories, and return a sorted list
    of the paths of every file that soundfile is able to load.

    Paths are built from the `directory` argument, so a relative directory
    gives relative paths and an absolute directory gives absolute paths.
    """
    music_file_paths = []
    skipped = 0

    for current_folder, _subfolders, file_names in os.walk(directory):
        for file_name in file_names:
            file_path = os.path.join(current_folder, file_name)

            if not has_candidate_extension(file_path):
                continue
            if not CONFIG.overwrite and Path(generate_chord_file_path(file_path)).exists():
                skipped += 1
                continue
            music_file_paths.append(file_path)

    if skipped:
        print(f"Skipping {skipped} file{'s' if skipped != 1 else ''} with "
              f"existing output (use --overwrite to redo)", file=sys.stderr)
    return sorted(music_file_paths)


def generate_chord_file_path(music_file_path: LiteralString | str | bytes):
    """Return .chord file path for given music file"""

    filename, file_extension = os.path.splitext(music_file_path)
    file = Path(filename)
    file_name = f"{file.name}{CONFIG.output_ext}"
    return os.path.join(str(file.parent), CONFIG.output_folder, file_name)



def generate_cache_path(music_file_path):
    """Return the cached-inference path for given music file."""
    stem = Path(os.path.splitext(music_file_path)[0])
    return os.path.join(str(stem.parent), CONFIG.cache_folder, stem.name + CACHE_EXT)


def chord_path_from_cache(cache_path):
    """Return the .chord path that belongs to a cache file (audio not needed)."""
    cache = Path(cache_path)
    song_dir = cache.parent.parent          # <song dir>/<cache_folder>/<stem>.pkl
    return os.path.join(str(song_dir), CONFIG.output_folder, cache.stem + CONFIG.output_ext)


def write_to_file(filepath, content):
    """Write content to filepath, create subdirs if needed."""
    output = Path(filepath)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")


def save_cache(cache_path, data):
    """Pickle data atomically: a crash never leaves a half-written cache."""
    cache = Path(cache_path)
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_name(cache.name + ".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, cache)


def load_cache(cache_path):
    """Unpickle cached inference results. Only load caches this program wrote."""
    with open(cache_path, "rb") as f:
        data = pickle.load(f)
    if not isinstance(data, dict) or data.get("version") != CACHE_VERSION:
        raise ValueError(f"unsupported cache format in {cache_path}")
    return data

# single process functions


def process_single_file(file_path):
    """Process single music file: infer (or reuse the cache), save output."""
    cache_path = generate_cache_path(file_path)

    if not CONFIG.reinfer and os.path.exists(cache_path):
        data = load_cache(cache_path)
    else:
        signal, sr = sf.read(file_path, dtype="float32")

        if signal.ndim == 2: # mono needed for the inference models
            signal = signal.mean(axis=1)

        data = infer(signal, sr)
        save_cache(cache_path, data)

    write_to_file(generate_chord_file_path(file_path), format_chords(data))


@contextmanager
def silence_fds():
    """
    Send stdout and stderr to /dev/null at the OS level, so C libraries are
    muted too (e.g. mpg123's "Illegal Audio-MPEG-Header" notes). Python's
    warnings filters can't reach output written straight to fd 1 / fd 2.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    saved = [os.dup(1), os.dup(2)]
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        for fd in (*saved, devnull):
            os.close(fd)


def safe_process(file_path):
    """Process one file; return (path, error) instead of raising.
    Below verbosity 2, anything printed while processing is hidden."""
    try:
        if CONFIG.verbosity < 2:
            with silence_fds():
                process_single_file(file_path)
        else:
            process_single_file(file_path)
        return file_path, ""
    except Exception as e:
        return file_path, repr(e)

# Innit Functions
def misc_init(cfg: Config):
    global CANDIDATE_EXTENSIONS, QUALITY, CONFIG
    CONFIG = cfg

    if CONFIG.compact_level == 2:
        QUALITY = {
            "maj": "", "min": "m", "aug": "a", "dim": "d",
            "sus2": "sus2", "sus4": "sus4",
            "maj6": "6", "min6": "m6",
            "7": "7", "maj7": "M7", "min7": "m7",
            "dim7": "d7", "hdim7": "m7b5", "minmaj7": "mM7",
        }
    else:
        QUALITY = {
            "maj": "", "min": "m", "aug": "aug", "dim": "dim",
            "sus2": "sus2", "sus4": "sus4",
            "maj6": "6", "min6": "m6",
            "7": "7", "maj7": "maj7", "min7": "m7",
            "dim7": "dim7", "hdim7": "m7b5", "minmaj7": "mMaj7",
        }

    CANDIDATE_EXTENSIONS = {
        ".wav", ".flac", ".ogg", ".oga", ".opus", ".mp3",
        ".aiff", ".aif", ".aifc", ".au", ".snd", ".caf",
        ".w64", ".rf64", ".mat", ".mat4", ".mat5", ".pvf",
        ".xi", ".htk", ".sds", ".sd2", ".avr", ".paf",
        ".svx", ".voc", ".nist", ".sph", ".ircam", ".sf", ".wve",
    }

def init_worker(cfg: Config | None = None):
    """Load the models. Spawned pool workers start with fresh globals, so
    they get the config passed in and set it up here."""
    global CHORD_MODEL, BEAT_MODEL
    if cfg is not None:
        misc_init(cfg)

    if CONFIG.verbosity == 0:
        # TF reads this once, when its C++ library loads: must be set before import
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
        warnings.simplefilter("ignore")

    # import now to avoid loading issues
    import torch
    torch.set_num_threads(CONFIG.torch_threads)
    import crema.models.chord
    from beat_this.inference import Audio2Beats

    CHORD_MODEL = crema.models.chord.ChordModel()
    BEAT_MODEL = Audio2Beats(checkpoint_path=CONFIG.beat_checkpoint, device=CONFIG.device, dbn=CONFIG.dbn)

    if CONFIG.verbosity < 2:
        # startup is over: hide per-file output that would break the progress line
        import tensorflow as tf
        tf.keras.utils.disable_interactive_logging()  # Keras bar on every predict
        tf.get_logger().setLevel("ERROR")
        warnings.simplefilter("ignore")               # e.g. librosa FutureWarning


# run functions
def find_cache_files(directory):
    """Return a sorted list of every cache file under `directory`."""
    cache_paths = []
    for current_folder, _subfolders, file_names in os.walk(directory):
        if os.path.basename(current_folder) != CONFIG.cache_folder:
            continue
        for file_name in file_names:
            if file_name.endswith(CACHE_EXT):
                cache_paths.append(os.path.join(current_folder, file_name))
    return sorted(cache_paths)


def reformat_all():
    """Rebuild every output file from the cache. No models are loaded."""
    cache_paths = find_cache_files(CONFIG.input_dir)
    if not cache_paths:
        print("Nothing to reformat: no cached results found", file=sys.stderr)
        return

    progress = Progress(len(cache_paths))
    for cache_path in cache_paths:
        error = ""
        try:
            write_to_file(chord_path_from_cache(cache_path),
                          format_chords(load_cache(cache_path)))
        except Exception as e:
            error = repr(e)
        progress.update(_progress_name(cache_path), error)
    progress.close()


def _progress_name(file_path):
    return os.path.relpath(file_path, CONFIG.input_dir)


def run_jobs():
    music_files = find_music_files(CONFIG.input_dir)
    if not music_files:
        print("Nothing to do", file=sys.stderr)
        return

    all_cached = not CONFIG.reinfer and all(
        os.path.exists(generate_cache_path(f)) for f in music_files)

    if all_cached or not CONFIG.use_pool:
        if not all_cached:      # otherwise the models are never needed
            print("Loading models...", file=sys.stderr, flush=True)
            init_worker()
        # timer starts after model loading, so it doesn't skew the ETA
        progress = Progress(len(music_files))
        for f in music_files:
            path, error = safe_process(f)
            progress.update(_progress_name(path), error)
        progress.close()
        return

    # pool: model loading happens in the workers, so early ETAs run a bit long
    print(f"Starting {CONFIG.jobs} workers...", file=sys.stderr, flush=True)
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=CONFIG.jobs, initializer=init_worker,
                  initargs=(CONFIG,)) as p:
        # workers print their startup output while loading: draw after the first result
        progress = Progress(len(music_files), draw_now=False)
        for path, error in p.imap_unordered(safe_process, music_files):
            progress.update(_progress_name(path), error)
    progress.close()


# launcher
def run(cfg: Config):
    misc_init(cfg)
    if cfg.reformat:
        reformat_all()
    else:
        run_jobs()


# main
def main():
    from config import parse_args
    cfg = parse_args()
    run(cfg)


if __name__ == "__main__":
    main()

