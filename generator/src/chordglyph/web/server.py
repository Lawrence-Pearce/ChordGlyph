"""The ChordGlyph window: a small local web app opened in your browser.

Standard library only. The server listens on 127.0.0.1 (never the network)
and every API call must carry a random token that's only in the URL we open,
so other websites and other users on the machine can't drive it.
"""

from __future__ import annotations

import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import webbrowser
from dataclasses import fields, replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .. import __version__, pipeline, updates
from ..config import Config
from ..devices import find_devices
from ..plugin_install import InstallError, install, plugin_status

STATIC = Path(__file__).with_name("static")
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}
PREVIEW_LINES = 12
# A fixed port keeps the page's address the same between launches, so the
# browser remembers your settings (they're stored per address).
DEFAULT_PORT = 47613

# Options the page may set, with the type each must have.
GUI_OPTIONS = {
    "compact_level": int, "subdivisions": int, "repeat_chord_names": bool,
    "confidence_threshold": float, "jobs": int, "existing": str, "ascii_only": bool,
}
DEFAULTS = {f.name: f.default for f in fields(Config) if f.name in GUI_OPTIONS}
DEFAULTS["existing"] = "skip"

# What to do with songs that already have a chart. New songs are always
# charted. "update" rebuilds charts from the cache (seconds, no listening);
# "relisten" runs the models again on every song (as slow as the first time).
EXISTING = {
    "skip": {},
    "update": {"relayout": True},
    "relisten": {"overwrite": True, "reinfer": True},
}

# Four bars of 4/4 at 120 bpm for the layout preview: steady chords, a
# change mid-bar, a half-diminished and a sus chord (the names that change
# most between levels), and one quick passing chord the model is unsure
# of, so the confidence setting visibly drops it.
LAYOUT_SAMPLE = {
    "beats": [i * 0.5 for i in range(17)],
    "downbeats": [0.0, 2.0, 4.0, 6.0, 8.0],
    "chords": [
        [0.0, 1.0, "C:maj", 0.9],
        [1.0, 2.0, "A:min7", 0.8],
        [2.0, 3.5, "F:maj7/3", 0.85],
        [3.5, 4.0, "G:7/5", 0.35],
        [4.0, 5.0, "B:hdim7", 0.8],
        [5.0, 6.0, "E:7/3", 0.8],
        [6.0, 7.0, "A:sus4", 0.75],
        [7.0, 8.0, "A:min", 0.85],
    ],
}
LAYOUT_SOURCE = [
    {"bar": 1, "chord": "C:maj", "beats": "2 beats"},
    {"bar": 1, "chord": "A:min7", "beats": "2"},
    {"bar": 2, "chord": "F:maj7/3", "beats": "3"},
    {"bar": 2, "chord": "G:7/5", "beats": "1, model unsure"},
    {"bar": 3, "chord": "B:hdim7", "beats": "2"},
    {"bar": 3, "chord": "E:7/3", "beats": "2"},
    {"bar": 4, "chord": "A:sus4", "beats": "2"},
    {"bar": 4, "chord": "A:min", "beats": "2"},
]

class Job:
    """The one run that can be going at a time, and the events it produced."""

    def __init__(self):
        self.lock = threading.Lock()
        self.thread = None
        self.stop = threading.Event()
        self.folder = None
        self.history = []           # events of the current run, replayed on reconnect
        self.subscribers = set()

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def publish(self, event):
        with self.lock:
            self.history.append(event)
            del self.history[:-500]  # a long run only needs recent events replayed
            for q in list(self.subscribers):
                q.put(event)

    def subscribe(self):
        q = queue.Queue()
        with self.lock:
            self.subscribers.add(q)
            backlog = list(self.history)
        return q, backlog

    def unsubscribe(self, q):
        with self.lock:
            self.subscribers.discard(q)

    def start(self, cfg):
        with self.lock:
            if self.running:
                return False
            self.history = []
            self.stop = threading.Event()
            self.folder = os.path.realpath(cfg.input_dir)
            self.thread = threading.Thread(target=self._run, args=(cfg,), daemon=True)
            self.thread.start()
        return True

    def _run(self, cfg):
        try:
            pipeline.run(cfg, listener=self.publish, stop=self.stop)
        except Exception as e:      # model load failure, disk full, ...
            self.publish({"type": "fatal", "error": f"{type(e).__name__}: {e}"})
            self.publish({"type": "done", "done": 0, "failed": 0, "total": 0,
                          "elapsed": 0, "stopped": True})


def pick_folder(initial=None):
    """Open the OS folder picker. Runs in a child process because Tk must own
    the main thread (macOS) and the server's threads aren't it."""
    code = (
        "import sys, tkinter as tk\n"
        "from tkinter import filedialog\n"
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
        "p = filedialog.askdirectory(title='Choose your music folder',"
        " initialdir=sys.argv[1] or None, mustexist=True)\n"
        "sys.stdout.write(p or '')\n"
    )
    try:
        out = subprocess.run([sys.executable, "-c", code, initial or ""],
                             capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() or None


def build_config(body, need_folder=True):
    folder = os.path.expanduser(str(body.get("folder", "")).strip())
    if need_folder and (not folder or not os.path.isdir(folder)):
        raise ValueError("That folder doesn't exist.")
    options = {}
    for name, kind in GUI_OPTIONS.items():
        if name in body:
            options[name] = kind(body[name])
    existing = options.pop("existing", "skip")
    if existing not in EXISTING:
        raise ValueError("Unknown choice for songs that already have a chart.")
    options.update(EXISTING[existing])
    # verbosity 0: the console window is for people, not TensorFlow's notes
    cfg = replace(Config(input_dir=folder, verbosity=0), **options)
    if cfg.compact_level not in (0, 1, 2):
        raise ValueError("Unknown chord name style.")
    if not 1 <= cfg.subdivisions <= 8:
        raise ValueError("Cells per beat must be between 1 and 8.")
    if not 0.0 <= cfg.confidence_threshold <= 1.0:
        raise ValueError("Confidence must be between 0 and 1.")
    if not 0 <= cfg.jobs <= (os.cpu_count() or 1):
        raise ValueError("Too many workers for this computer.")
    return cfg


class Handler(BaseHTTPRequestHandler):
    server_version = "ChordGlyph"
    job: Job
    token: str
    port: int

    # quiet: the console window is for people, not request logs
    def log_message(self, format, *args):
        pass

    # security checks

    def _host_ok(self):
        host = self.headers.get("Host", "")
        return host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def _token_ok(self, query):
        given = self.headers.get("X-ChordGlyph-Token") or query.get("t", [""])[0]
        return secrets.compare_digest(given, self.token)

    # responses

    def _send(self, status, body=b"", content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; "
                         "style-src 'self'; script-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _json(self, data, status=HTTPStatus.OK):
        self._send(status, json.dumps(data).encode())

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 <= length <= 1_000_000:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(length) or b"{}")

    # routing

    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if not self._host_ok():
            return self._send(HTTPStatus.FORBIDDEN)

        if not url.path.startswith("/api/"):
            return self._static(url.path)
        if not self._token_ok(query):
            return self._send(HTTPStatus.FORBIDDEN)

        if url.path == "/api/state":
            return self._json({
                "version": __version__, "running": self.job.running,
                "folder": self.job.folder, "defaults": DEFAULTS,
                "cpus": os.cpu_count() or 1,
                "devices": [d.to_dict() for d in find_devices()],
            })
        if url.path == "/api/devices":
            return self._json([d.to_dict() for d in find_devices()])
        if url.path == "/api/plugin-status":
            mount = query.get("mount", [""])[0]
            if mount not in {d.mount for d in find_devices()}:
                return self._json({"error": "That player isn't plugged in any more."},
                                  HTTPStatus.BAD_REQUEST)
            return self._json(plugin_status(mount, check=query.get("check") == ["1"]))
        if url.path == "/api/events":
            return self._events()
        if url.path == "/api/preview":
            return self._preview(query.get("path", [""])[0])
        if url.path == "/api/layout":
            return self._layout(query)
        if url.path == "/api/scan":
            return self._scan(query.get("folder", [""])[0])
        if url.path == "/api/update":
            try:
                return self._json(updates.check())
            except InstallError as e:
                return self._json({"error": str(e), "link": e.link}, HTTPStatus.BAD_GATEWAY)
        return self._send(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        url = urlparse(self.path)
        if not self._host_ok() or not self._token_ok(parse_qs(url.query)):
            return self._send(HTTPStatus.FORBIDDEN)
        try:
            body = self._body()
        except ValueError:
            return self._json({"error": "Bad request."}, HTTPStatus.BAD_REQUEST)

        if url.path == "/api/pick-folder":
            return self._json({"folder": pick_folder(body.get("initial"))})

        if url.path == "/api/run":
            try:
                cfg = build_config(body)
            except (ValueError, TypeError) as e:
                return self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
            if not self.job.start(cfg):
                return self._json({"error": "Already running."}, HTTPStatus.CONFLICT)
            return self._json({"ok": True})

        if url.path == "/api/stop":
            self.job.stop.set()
            return self._json({"ok": True})

        if url.path == "/api/install-plugin":
            mount = str(body.get("mount", ""))
            if mount not in {d.mount for d in find_devices()}:
                return self._json({"error": "That player isn't plugged in any more."},
                                  HTTPStatus.BAD_REQUEST)
            try:
                return self._json({"ok": True, **install(mount)})
            except InstallError as e:
                return self._json({"error": str(e), "link": e.link}, HTTPStatus.BAD_GATEWAY)
            except OSError as e:
                return self._json({"error": f"Couldn't write to the player: {e}"},
                                  HTTPStatus.INTERNAL_SERVER_ERROR)

        if url.path == "/api/update":
            return self._update()

        return self._send(HTTPStatus.NOT_FOUND)

    # handlers

    def _update(self):
        if updates.install_home() is None:
            return self._json({"error": "This copy of ChordGlyph wasn't installed by its "
                                        "installer, so it can't update itself.",
                               "link": updates.RELEASES_URL}, HTTPStatus.CONFLICT)
        if self.job.running:
            return self._json({"error": "Stop the current run before updating."},
                              HTTPStatus.CONFLICT)
        try:
            command = updates.prepare()
        except InstallError as e:
            return self._json({"error": str(e), "link": e.link}, HTTPStatus.BAD_GATEWAY)
        except OSError as e:
            return self._json({"error": f"Couldn't unpack the update: {e}"},
                              HTTPStatus.INTERNAL_SERVER_ERROR)
        # serve() runs the installer once the server has stopped
        self.server.update_command = command
        self._json({"ok": True})
        threading.Thread(target=self.server.shutdown, daemon=True).start()

    def _static(self, path):
        name = "index.html" if path in ("/", "") else path.lstrip("/")
        target = (STATIC / name).resolve()
        if STATIC.resolve() not in target.parents or not target.is_file():
            return self._send(HTTPStatus.NOT_FOUND)
        kind = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        self._send(HTTPStatus.OK, target.read_bytes(), kind)

    def _preview(self, path):
        """First lines of a chart from the current run, and nothing else."""
        real = os.path.realpath(path)
        folder = self.job.folder
        if (not folder or not real.endswith(".chord")
                or os.path.commonpath([real, folder]) != folder or not os.path.isfile(real)):
            return self._send(HTTPStatus.FORBIDDEN)
        with open(real, encoding="utf-8-sig", errors="replace") as f:
            lines = [next(f, "") for _ in range(PREVIEW_LINES)]
        self._json({"lines": [line.rstrip("\n") for line in lines if line]})

    def _scan(self, folder):
        """How many songs in `folder` are new, and how many charts can be
        brought up to date from saved results."""
        folder = os.path.expanduser(folder)
        if not folder or not os.path.isdir(folder):
            return self._json({"error": "That folder doesn't exist."}, HTTPStatus.BAD_REQUEST)
        try:
            return self._json(pipeline.scan_folder(folder, Config(input_dir=folder)))
        except OSError as e:
            return self._json({"error": f"Couldn't read that folder: {e}"},
                              HTTPStatus.INTERNAL_SERVER_ERROR)

    def _layout(self, query):
        """The sample chords laid out with the given settings, by the real
        formatter, so the preview always matches what a run will write."""
        body = {}
        for name, kind in GUI_OPTIONS.items():
            if name in query:
                value = query[name][0]
                body[name] = value in ("1", "true") if kind is bool else value
        try:
            cfg = build_config(body, need_folder=False)
            lines = pipeline.format_chords(LAYOUT_SAMPLE, cfg).splitlines()
        except pipeline.ChordGlyphError as e:
            lines, error = [], str(e)
        except (ValueError, TypeError) as e:
            return self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        else:
            error = None
        self._json({"source": LAYOUT_SOURCE, "lines": lines, "error": error})

    def _events(self):
        """Server-Sent Events: replay this run so far, then stream new events."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        q, backlog = self.job.subscribe()
        try:
            self.wfile.write(b'data: {"type": "reset"}\n\n')
            for event in backlog:
                self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
            self.wfile.flush()
            while True:
                try:
                    event = q.get(timeout=15)
                    self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.job.unsubscribe(q)


def _bind(port):
    """A server on `port`, or on any free port if that one's taken
    (e.g. ChordGlyph is already open)."""
    for candidate in (port, 0):
        try:
            return ThreadingHTTPServer(("127.0.0.1", candidate), Handler)
        except OSError:
            continue
    raise OSError("couldn't open a local port")


def serve(open_browser=True, port=None):
    httpd = _bind(port or DEFAULT_PORT)
    port = httpd.server_address[1]
    token = secrets.token_urlsafe(24)
    httpd.RequestHandlerClass = type("BoundHandler", (Handler,),
                                     {"job": Job(), "token": token, "port": port})
    httpd.daemon_threads = True
    url = f"http://127.0.0.1:{port}/?t={token}"

    print(f"ChordGlyph {__version__} is running.")
    print("Your browser should open by itself. If it doesn't, open this address:")
    print(f"  {url}")
    print("Keep this window open while you use ChordGlyph. Close it to quit.", flush=True)
    if open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    httpd.update_command = None
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    if httpd.update_command:
        updates.hand_over(httpd.update_command)
