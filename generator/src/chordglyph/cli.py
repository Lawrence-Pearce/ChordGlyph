"""Command-line entry point: ``chordglyph-cli <music folder> [options]``."""

import multiprocessing


def main(argv=None):
    multiprocessing.freeze_support()
    from . import pipeline
    from .config import parse_args

    try:
        pipeline.run(parse_args(argv))
    except KeyboardInterrupt:
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()
