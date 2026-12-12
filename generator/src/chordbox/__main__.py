"""``chordbox`` / ``python -m chordbox``: open the ChordBox window in your browser.

Any arguments are passed to the command-line tool instead, so
``python -m chordbox ~/Music`` behaves like ``chordbox-cli ~/Music``.
"""

import multiprocessing
import sys


def main():
    multiprocessing.freeze_support()
    if len(sys.argv) > 1:
        from .cli import main as cli_main
        cli_main(sys.argv[1:])
        return
    from .web.server import serve
    serve()


if __name__ == "__main__":
    main()
