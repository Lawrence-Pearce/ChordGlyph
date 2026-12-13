#!/usr/bin/env python3
"""Add each song's play time to a timing CSV, keep a running total of hours
processed, and build an Excel chart of total hours vs time elapsed.

Usage:  chordglyph-cli MUSIC --log timing.csv, then
        python playtime.py timing.csv [output_stem]
Needs:  pip install mutagen openpyxl   (dev-only, not a ChordGlyph dependency)
Writes: <stem>.csv and <stem>.xlsx  (default stem: <input>_playtime)
"""
import csv
import sys
from pathlib import Path

from mutagen import File as MutagenFile
from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.utils import get_column_letter

NEW_COLS = ["play_time_s", "play_time", "total_playtime_hours"]


def fmt(seconds: float) -> str:
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def duration(path: str):
    """Song length in seconds, or None if the file is missing/unreadable."""
    try:
        audio = MutagenFile(path)
        return audio.info.length if audio is not None else None
    except Exception:
        return None


def to_num(v):
    """Store numbers as numbers in the xlsx so Excel can chart them."""
    for cast in (int, float):
        try:
            return cast(v)
        except (TypeError, ValueError):
            pass
    return v or None


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "timing.csv")
    stem = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name(f"{src.stem}_playtime")

    with src.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames) + [c for c in NEW_COLS if c not in reader.fieldnames]
        # skip any TOTAL row from an earlier run: it has no elapsed time and wrecks charts
        rows = [r for r in reader if r["file"] != "TOTAL" and r["elapsed_s"].strip()]

    total, missing = 0.0, 0
    for row in rows:
        length = duration(row["file"])
        if length is None:
            missing += 1
            row["play_time_s"] = row["play_time"] = ""
        else:
            total += length
            row["play_time_s"] = f"{length:.3f}"
            row["play_time"] = fmt(length)
        row["total_playtime_hours"] = f"{total / 3600:.4f}"  # running total so far

    # CSV: data rows only, so it can be graphed as-is
    with stem.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, restval="")
        writer.writeheader()
        writer.writerows(rows)

    # XLSX: same data as real numbers + a scatter chart (X = elapsed_s, Y = total hours)
    wb = Workbook()
    ws = wb.active
    ws.title = "timing"
    ws.append(fields)
    for row in rows:
        ws.append([to_num(row.get(c, "")) for c in fields])

    last = len(rows) + 1
    x = Reference(ws, min_col=fields.index("elapsed_s") + 1, min_row=2, max_row=last)
    y = Reference(ws, min_col=fields.index("total_playtime_hours") + 1, min_row=2, max_row=last)
    series = Series(y, x)
    series.marker.symbol = "none"
    series.smooth = False

    chart = ScatterChart()
    chart.scatterStyle = "lineMarker"
    chart.title = "Total hours processed vs time elapsed"
    chart.x_axis.title = "Time elapsed (s)"
    chart.y_axis.title = "Total playtime processed (hours)"
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend = None
    chart.width, chart.height = 24, 13
    chart.series.append(series)

    side = len(fields) + 2  # leave a blank column between the data and the chart
    ws.cell(row=1, column=side, value="Total playtime")
    ws.cell(row=1, column=side + 1, value=fmt(total))
    ws.add_chart(chart, f"{get_column_letter(side)}3")
    wb.save(stem.with_suffix(".xlsx"))

    print(f"Songs: {len(rows)}  (unreadable/missing: {missing})")
    print(f"Total playtime: {fmt(total)}  ({total:.1f} s = {total / 3600:.3f} h)")
    print(f"Wrote {stem.with_suffix('.csv')} and {stem.with_suffix('.xlsx')}")


if __name__ == "__main__":
    main()
