"""Make the shortcut icons from the tile SVGs (needs rsvg-convert).

    python dev/make_icons.py

Writes chordglyph.ico (Windows shortcuts) and chordglyph-512.png (macOS)
next to the SVGs in src/chordglyph/web/static/. The 16 and 24 px sizes use
icon-tile-small.svg: the turquoise second print blurs into the ink there.

Each .ico frame is stored as PNG, which Windows has read since Vista. It
keeps the file small (ImageMagick would store uncompressed bitmaps).
"""

import struct
import subprocess
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "chordglyph" / "web" / "static"
SIZES = [16, 24, 32, 48, 64, 256]


def render(svg: Path, size: int) -> bytes:
    return subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), str(svg)],
                          check=True, capture_output=True).stdout


def ico(frames: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(frames))     # reserved, type 1 = icon, count
    entries, images = b"", b""
    offset = len(header) + 16 * len(frames)
    for size, png in frames:
        side = size % 256                                # 0 means 256
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(png), offset)
        images += png
        offset += len(png)
    return header + entries + images


def main():
    def source(size):
        return STATIC / ("icon-tile-small.svg" if size < 32 else "icon-tile.svg")

    frames = [(size, render(source(size), size)) for size in SIZES]
    (STATIC / "chordglyph.ico").write_bytes(ico(frames))
    (STATIC / "chordglyph-512.png").write_bytes(render(STATIC / "icon-tile.svg", 512))
    print("Wrote chordglyph.ico and chordglyph-512.png")


if __name__ == "__main__":
    main()
