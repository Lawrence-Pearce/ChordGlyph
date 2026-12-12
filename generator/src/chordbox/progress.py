"""A single-line progress report with an ETA. Standard library only."""

from __future__ import annotations
import shutil
import sys
import time


def format_duration(seconds):
    """Seconds as M:SS, or H:MM:SS once past an hour."""
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class Progress:
    """
    Report progress through `total` jobs on one line, redrawn in place.

    The ETA is the average time per finished job so far times the jobs left.
    Wall-clock based, so with a worker pool it reflects the pool's throughput.
    When the stream is not a terminal (e.g. redirected to a log), each update
    is printed as its own plain line instead.
    """

    def __init__(self, total, stream=None, draw_now=True):
        self.total = total
        self.stream = stream if stream is not None else sys.stderr
        self.inline = self.stream.isatty()
        self.done = 0
        self.failed = 0
        self.last_name = ""
        self.start = time.perf_counter()
        self._line_open = False     # an unfinished inline line is on screen
        if draw_now:                # off when others may still print (pool startup)
            self._draw()

    def update(self, name, error=""):
        """Record one finished job; report `error` above the bar if it failed."""
        self.done += 1
        self.last_name = name
        if error:
            self.failed += 1
            self.message(f"Failed: {name}: {error}", redraw=False)
        self._draw()

    def message(self, text, redraw=True):
        """Print text on its own line without mangling the bar."""
        self._clear()
        print(text, file=self.stream, flush=True)
        if redraw:
            self._draw()

    def close(self):
        """Finish the line and print a summary."""
        self._clear()
        elapsed = format_duration(time.perf_counter() - self.start)
        summary = f"Done {self.done} file{'s' if self.done != 1 else ''} in {elapsed}"
        if self.failed:
            summary += f", {self.failed} failed"
        print(summary, file=self.stream, flush=True)

    # internals

    def _line(self):
        elapsed = time.perf_counter() - self.start
        if self.done:
            eta = format_duration(elapsed / self.done * (self.total - self.done))
        else:
            eta = "--:--"
        width = len(str(self.total))
        percent = 100 * self.done / self.total if self.total else 100.0
        head = (f"[{self.done:>{width}}/{self.total}] {percent:5.1f}%  "
                f"elapsed {format_duration(elapsed)}  ETA {eta}")
        return head, self.last_name

    def _draw(self):
        head, name = self._line()
        if not self.inline:
            if self.done:               # no "0 done" line in logs
                print(f"{head}  {name}", file=self.stream, flush=True)
            return

        # never let the line wrap: a wrapped line can't be redrawn with \r
        columns = shutil.get_terminal_size().columns - 1
        line = f"{head}  {name}" if name else head
        if len(line) > columns:
            room = columns - len(head) - 2
            line = f"{head}  {name[:max(room - 1, 0)]}…" if room > 1 else head[:columns]
        self.stream.write("\r" + line + "\x1b[K")
        self.stream.flush()
        self._line_open = True

    def _clear(self):
        if self.inline and self._line_open:
            self.stream.write("\r\x1b[K")
            self.stream.flush()
            self._line_open = False
