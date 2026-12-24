# Changelog

## Unreleased

- `.chord` files show in the player's file browser. Installing the chord
  player from the window only copied the plugin, so Rockbox hid the charts.
  If you installed it with an earlier version, step 4 says **Charts are
  hidden in the file browser**: press **Reinstall**, then restart the
  player. The chord player itself hasn't changed

## v0.2.0 (13 December 2026)

Coming from v0.1.0? Update by hand this once: download this release and
run its installer, the same way as the first time. From v0.2.0 on, the
window tells you when a new version is out and updates itself when you
press **Update**. The chord player hasn't changed, so you don't need to
reinstall it on your player.

- The window says when a new version is out, with **What's new** and an
  **Update** button. Nothing downloads until you press it, the check runs
  at most once a day, and it can be turned off from the version number at
  the top right
- Updating is quicker and safer: running a newer installer over an existing
  copy only downloads what changed, keeps a GPU install on the GPU, and puts
  the previous version back if anything fails
- Charts keep to the beat: every bar starts a new line on its downbeat, and
  each cell is exactly one beat (or part of one), holding the chord playing
  then. Before, chords that didn't last a whole number of beats, or a short
  silence at the start, could put bars out of line with the music. Use
  **Update their look** to fix charts you've already made: no listening
  needed.
- Shorter short chord names, so one chord no longer widens a whole chart:
  sus chords are `s2` and `s4` (`G#s4`, was `G#sus4`), and half-diminished
  is `ø` (`Bø`, was `Bm7b5`). Use **Update their look** to change charts
  you've already made.
- Windows: the ChordGlyph shortcut and the uninstaller now work when your
  user folder's name has letters outside English (such as `José`). Run the
  installer again to fix an existing install.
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
- **Install the chord player** says when the download failed, instead of
  reporting it as a problem writing to the player
- The player strip says whether the chord player on your player is up to
  date, and offers **Update the chord player** when a newer one is out
- On a Rockbox daily build, **Install the chord player** also looks in
  earlier releases for a plugin made for your exact build, before offering
  a whole Rockbox build instead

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
