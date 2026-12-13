"""Run-time configuration for the chord extraction script.

``Config`` holds every setting that can change between runs, and
``parse_args()`` builds one from the command line.

``Config`` is a plain module-level (frozen) dataclass, so it pickles cleanly
and can be handed to spawned workers. With the "spawn" start method, workers
re-import the module and never see globals you set in ``__main__``, so pass
the config through the pool initializer instead:

    cfg = parse_args()
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=cfg.jobs, initializer=init_worker,
                  initargs=(cfg,)) as pool:
        ...


"""

from __future__ import annotations
import argparse
import os
from dataclasses import MISSING, dataclass, fields
from typing import Sequence


@dataclass(frozen=True)
class Config:
    #  required (unless download_models)
    input_dir: str = ""

    # parallelism
    jobs: int = 0   # 0 or 1 = main process, N>1 = pool of N
    torch_threads: int = 0  # torch CPU threads per worker, 0 = share all cores

    #  behaviour
    overwrite: bool = False # reprocess files that already have output
    reformat: bool = False  # rebuild .chord files from cached inference only
    reinfer: bool = False   # ignore cached inference and run the models again
    relayout: bool = False  # also rebuild existing charts that have cached inference
    verbosity: int = 1      # library output: 0 = none, 1 = startup only, 2 = all

    #  chord output
    compact_level: int = 2  # 0 = Harte, 1 = short + bass, 2 = short
    subdivisions: int = 2   # chord cells per beat
    confidence_threshold: float = 0.0 # drop chord segments below this
    repeat_chord_names: bool = True # re-print chord name at the start of a bar
    ascii_only: bool = False # short names: half-diminished as h, not ø

    # beat tracker
    device: str = "auto"  # auto = cuda if available, else cpu
    beat_checkpoint: str = "final0"
    dbn: bool = False

    # output files
    output_folder: str = "Chords"
    output_ext: str = ".chord"
    cache_folder: str = ".chord"  # hidden subfolder for raw inference results
    log: str | None = None # CSV of per-file timing and errors; None = no log

    # setup
    download_models: bool = False  # fetch model weights and exit

    @property
    def use_pool(self) -> bool:
        """True when a multiprocessing pool should be used."""
        return self.jobs > 1


# Single source of truth for defaults: argparse reads them from the dataclass.
_DEFAULTS = {f.name: f.default for f in fields(Config) if f.default is not MISSING}


def build_parser() -> argparse.ArgumentParser:
    d = _DEFAULTS
    p = argparse.ArgumentParser(
        description="Generate beat-aligned .chord files for every audio file "
                    "under a directory.",
    )

    p.add_argument(
        "input_dir", nargs="?", default="",
        help="Folder to scan recursively for audio files.",
    )
    p.add_argument(
        "--download-models", action="store_true", default=d["download_models"],
        help="Download and check the model weights, then exit. Run once after "
             "installing so the first real run doesn't stall.",
    )
    p.add_argument(
        "-j", "--jobs", type=int, metavar="N", default=d["jobs"],
        help="Number of worker processes. 0 or 1 runs everything in the main "
             "process; N>1 starts a pool of N. (default: %(default)s)",
    )
    p.add_argument(
        "--torch-threads", type=int, metavar="N", default=d["torch_threads"],
        help="Torch CPU threads per worker. 0 splits your cores evenly "
             "between workers. (default: %(default)s)",
    )
    p.add_argument(
        "--overwrite", action="store_true", default=d["overwrite"],
        help="Reprocess files even if their .chord file already exists. "
             "(default: skip existing)",
    )
    p.add_argument(
        "--reformat", action="store_true", default=d["reformat"],
        help="Rebuild every output file from cached inference results, "
             "without loading the models. Always overwrites. (default: off)",
    )
    p.add_argument(
        "--reinfer", action="store_true", default=d["reinfer"],
        help="Ignore cached inference results and run the models again. "
             "(default: use the cache when present)",
    )
    p.add_argument(
        "--relayout", action="store_true", default=d["relayout"],
        help="Also rebuild songs that already have a chart, from their cached "
             "results (fast: no listening), so a layout change reaches every "
             "song. Charts without cached results are left alone. (default: off)",
    )
    p.add_argument(
        "-v", "--verbosity", type=int, choices=(0, 1, 2), default=d["verbosity"],
        help="Output from the ML libraries. 0 = silent, "
             "1 = startup messages only (model loading, GPU detection), "
             "2 = everything, including per-file warnings and Keras progress "
             "bars, which break up the progress line. (default: %(default)s)",
    )
    p.add_argument(
        "--compact-level", type=int, choices=(0, 1, 2), default=d["compact_level"],
        help="Chord label style. 0 = full Harte (C:min/b3), "
             "1 = short names, keep bass (Cm/b3), "
             "2 = shortest names, drop bass (Cm). Every name at each "
             "level: docs/chord-names.md. (default: %(default)s)",
    )
    p.add_argument(
        "--subdivisions", type=int, metavar="N", default=d["subdivisions"],
        help="Chord cells per beat. Each line has one cell per beat of the "
             "bar, so 1 = a bar per line, 2 = half a bar, and so on. Higher "
             "catches quicker changes. (default: %(default)s)",
    )
    p.add_argument(
        "--device", default=d["device"],
        help="Torch device for the beat tracker: auto, cpu, cuda, cuda:0. "
             "auto uses an NVIDIA GPU when one is available. "
             "Does not affect the chord model. (default: %(default)s)",
    )
    p.add_argument(
        "--beat-checkpoint", metavar="NAME_OR_PATH", default=d["beat_checkpoint"],
        help="beat_this checkpoint name or path. (default: %(default)s)",
    )
    p.add_argument(
        "--dbn", action="store_true", default=d["dbn"],
        help="Use DBN post-processing for beat tracking. (default: off)",
    )
    p.add_argument(
        "--confidence-threshold", type=float, metavar="X",
        default=d["confidence_threshold"],
        help="Discard chord segments with confidence below X (0.0-1.0). "
             "(default: %(default)s, keep all)",
    )
    p.add_argument(
        "--ascii", dest="ascii_only", action="store_true", default=d["ascii_only"],
        help="With --compact-level 2, write half-diminished chords as h "
             "instead of ø, for player fonts that don't have ø. "
             "(default: off)",
    )
    p.add_argument(
        "--no-repeat-chord-names", dest="repeat_chord_names",
        action="store_false", default=d["repeat_chord_names"],
        help="Don't re-print the chord name at the start of each bar; "
             "held chords show as %%. (default: names repeat)",
    )
    p.add_argument(
        "--log", metavar="PATH", default=d["log"],
        help="Also write per-file timing and errors to this CSV file. "
             "(default: no log)",
    )
    p.add_argument(
        "--output-folder", metavar="NAME", default=d["output_folder"],
        help="Subfolder, next to each audio file, for output. "
             "(default: %(default)s)",
    )
    p.add_argument(
        "--output-ext", metavar="EXT", default=d["output_ext"],
        help="Extension for output files. (default: %(default)s)",
    )
    p.add_argument(
        "--cache-folder", metavar="NAME", default=d["cache_folder"],
        help="Subfolder, next to each audio file, for cached inference "
             "results. (default: %(default)s)",
    )
    return p


def _validate(p: argparse.ArgumentParser, ns: argparse.Namespace) -> None:
    """Reject bad values with a normal argparse error, and tidy up a few."""
    if ns.download_models:
        pass
    elif not ns.input_dir:
        p.error("input_dir is required (or use --download-models)")
    elif not os.path.isdir(ns.input_dir):
        p.error(f"input_dir is not a directory: {ns.input_dir!r}")
    if ns.jobs < 0:
        p.error("--jobs must be 0 or greater")
    if ns.torch_threads < 0:
        p.error("--torch-threads must be 0 (auto) or greater")
    if ns.subdivisions < 1:
        p.error("--subdivisions must be at least 1")
    if not 0.0 <= ns.confidence_threshold <= 1.0:
        p.error("--confidence-threshold must be between 0.0 and 1.0")

    for flag, folder in (("--output-folder", ns.output_folder),
                         ("--cache-folder", ns.cache_folder)):
        if not folder or folder in (".", "..") or os.path.basename(folder) != folder:
            p.error(f"{flag} must be a plain folder name, not a path")
    if ns.output_folder == ns.cache_folder:
        p.error("--output-folder and --cache-folder must differ")
    if ns.reformat and ns.reinfer:
        p.error("--reformat and --reinfer cannot be used together")

    ext = ns.output_ext.strip()
    if not ext.lstrip("."):
        p.error("--output-ext must not be empty")
    ns.output_ext = ext if ext.startswith(".") else "." + ext

    # --ascii only rewrites the shortest chord names, so say so instead of
    # quietly doing nothing when a longer form was asked for.
    if ns.ascii_only and ns.compact_level != 2:
        print("--ascii only changes the shortest chord names (--compact-level 2)")


def parse_args(argv: Sequence[str] | None = None) -> Config:
    """Parse the command line (or ``argv``) into a validated ``Config``."""
    p = build_parser()
    ns = p.parse_args(argv)
    _validate(p, ns)
    return Config(**vars(ns))


if __name__ == "__main__":
    from pprint import pprint

    cfg = parse_args()
    pprint(cfg)
    print("use_pool:", cfg.use_pool)
