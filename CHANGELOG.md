# Changelog

## Unreleased

- Shorter short chord names, so one chord no longer widens a whole chart:
  sus chords are `s2` and `s4` (`G#s4`, was `G#sus4`), and half-diminished
  is `ø` (`Bø`, was `Bm7b5`). Use **Update their look** to change charts
  you've already made.
- New setting, **Write half-diminished as h, not ø**, for player fonts
  without `ø` (`--ascii` on the command line)
- Charts are written with a UTF-8 byte-order mark, so the player always
  reads them as UTF-8
- A song whose saved results are damaged is listened to again, instead of
  failing every time with a Python error
- With **Songs at once** above 1, a run now stops with a clear message if
  the models can't load, instead of waiting forever
- New [chord names](docs/chord-names.md) page listing every chord at each
  level, linked from the app

## v0.1.0 (12 December 2026)

First public release.

Renamed from ChordBox before release: that name was generic and already used
by about 20 GitHub projects. ChordGlyph is nearly unused, and a glyph is
exactly what the player draws: one chord symbol on a tiny screen.

- ChordGlyph app with a window (opens in your browser) and a command line
- One-click installers for Windows, macOS and Linux
- m4a / AAC / ALAC / WMA support
- Finds plugged-in Rockbox players and installs the chord player for you
- Chord player plugin for Rockbox 4.0 and a pinned daily build, on 17 iPod
  and Sansa models
- `.chord` files open in the chord player from the file browser
- Removed the lyric-era ID3 reading that showed lyrics instead of chords
