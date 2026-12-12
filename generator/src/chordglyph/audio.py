"""Load any supported audio file as mono float32.

soundfile (libsndfile) handles most formats quickly. Formats it can't read,
such as the AAC/ALAC .m4a files that iTunes libraries are full of, are
decoded with PyAV, which bundles its own ffmpeg, so users install nothing.
"""

from __future__ import annotations

import os

import numpy as np

# Formats libsndfile reads directly.
SOUNDFILE_EXTENSIONS = {
    ".wav", ".flac", ".ogg", ".oga", ".opus", ".mp3",
    ".aiff", ".aif", ".aifc", ".au", ".snd", ".caf", ".w64", ".rf64",
}
# Formats that need ffmpeg (via PyAV).
FFMPEG_EXTENSIONS = {".m4a", ".mp4", ".aac", ".alac", ".wma", ".ape", ".wv", ".mpc"}

AUDIO_EXTENSIONS = SOUNDFILE_EXTENSIONS | FFMPEG_EXTENSIONS


def is_audio_file(path) -> bool:
    return os.path.splitext(str(path))[1].lower() in AUDIO_EXTENSIONS


def load_mono(path) -> tuple[np.ndarray, int]:
    """Return (signal, sample_rate): a 1-D float32 array and its rate in Hz."""
    ext = os.path.splitext(str(path))[1].lower()
    if ext not in FFMPEG_EXTENSIONS:
        try:
            return _load_soundfile(path)
        except Exception:
            pass  # e.g. an odd MP3 libsndfile rejects: let ffmpeg try
    return _load_av(path)


def _load_soundfile(path):
    import soundfile as sf

    signal, sr = sf.read(path, dtype="float32", always_2d=True)
    return signal.mean(axis=1), int(sr)


def _load_av(path):
    import av

    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise ValueError("no audio stream in file")
        stream = container.streams.audio[0]
        sr = stream.codec_context.sample_rate or 44100
        # planar float in the file's own channel layout; we average the
        # channels ourselves, exactly like the soundfile path, so a song gives
        # the same signal (and level) whichever decoder reads it
        resampler = av.AudioResampler(format="fltp", rate=sr)
        chunks = []
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().mean(axis=0))
        for out in resampler.resample(None):  # flush
            chunks.append(out.to_ndarray().mean(axis=0))

    if not chunks:
        raise ValueError("file decoded to no audio")
    return np.concatenate(chunks).astype(np.float32, copy=False), int(sr)
