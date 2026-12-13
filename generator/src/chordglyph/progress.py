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
    is printed as its own plain line instead. With no stream at all (a GUI
    launched without a console) nothing is printed.

    `listener`, if given, is called with a dict for every event, so the GUI
    can follow the same run: {"type": "start" | "file" | "message" | "done", ...}.
    """

    def __init__(self, total, stream=None, draw_now=True, listener=None):
        self.total = total
        self.stream = stream if stream is not None else sys.stderr
        self.listener = listener
        try:
            self.inline = bool(self.stream) and self.stream.isatty()
        except (AttributeError, ValueError):
            self.inline = False
        self.done = 0
        self.failed = 0
        self.reused = 0             # files rebuilt from the cache: near-instant
        self.reused_time = 0.0      # time not spent listening: left out of the ETA
        self._last_update = None
        self.last_name = ""
        self.start = time.perf_counter()
        self._line_open = False     # an unfinished inline line is on screen
        self._emit({"type": "start", "total": total})
        if draw_now:                # off when others may still print (pool startup)
            self._draw()

    def update(self, name, error="", output=None, reused=False, note=""):
        """Record one finished job; report `error` above the bar if it failed,
        else `note` (something worth knowing about a song that succeeded).
        `output` (the file written) is passed on to the listener only.
        `reused` marks a job that reused cached results: it took moments, so
        it doesn't count towards the time per song behind the ETA."""
        now = time.perf_counter()
        if reused:
            self.reused += 1
            self.reused_time += now - (self._last_update or self.start)
        self._last_update = now
        self.done += 1
        self.last_name = name
        if error:
            self.failed += 1
            self._print(f"Failed: {name}: {error}")
        elif note:
            self._print(f"Note: {name}: {note}")
        elapsed = time.perf_counter() - self.start
        self._emit({
            "type": "file", "name": name, "error": error, "note": note,
            "output": output, "reused": reused,
            "done": self.done, "failed": self.failed, "total": self.total,
            "elapsed": elapsed, "eta": self._eta_seconds(elapsed),
        })
        self._draw()

    def exclude(self, seconds):
        """Leave `seconds` (e.g. loading the models) out of the ETA."""
        self.reused_time += seconds

    def message(self, text, redraw=True):
        """Print text on its own line without mangling the bar."""
        self._print(text)
        self._emit({"type": "message", "text": text})
        if redraw:
            self._draw()

    def close(self, stopped=False):
        """Finish the line and print a summary."""
        elapsed = time.perf_counter() - self.start
        plural = "s" if self.done != 1 else ""
        summary = f"Done {self.done} file{plural} in {format_duration(elapsed)}"
        if self.failed:
            summary += f", {self.failed} failed"
        if stopped:
            summary = "Stopped. " + summary
        self._print(summary)
        self._emit({"type": "done", "done": self.done, "failed": self.failed,
                    "total": self.total, "elapsed": elapsed, "stopped": stopped})

    # internals

    def _emit(self, event):
        if self.listener is not None:
            self.listener(event)

    def _print(self, text):
        if not self.stream:
            return
        self._clear()
        print(text, file=self.stream, flush=True)

    def _eta_seconds(self, elapsed):
        listened = self.done - self.reused
        if self.done == self.total:
            return 0.0
        if not listened:
            return None
        return (elapsed - self.reused_time) / listened * (self.total - self.done)

    def _line(self):
        elapsed = time.perf_counter() - self.start
        eta_s = self._eta_seconds(elapsed)
        eta = "--:--" if eta_s is None else format_duration(eta_s)
        width = len(str(self.total))
        percent = 100 * self.done / self.total if self.total else 100.0
        head = (f"[{self.done:>{width}}/{self.total}] {percent:5.1f}%  "
                f"elapsed {format_duration(elapsed)}  ETA {eta}")
        return head, self.last_name

    def _draw(self):
        if not self.stream:
            return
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
