# Troubleshooting

## Installing

### The install log

Each run of the installer writes everything it shows to `install.log`:

- **Windows:** `%LOCALAPPDATA%\ChordGlyph\install.log`
- **Mac:** `~/Library/Application Support/ChordGlyph/install.log`
- **Linux:** `~/.local/share/chordglyph/install.log`

It contains your system version, folder names and the installer's output,
nothing about your music. Attach it if you
[open an issue](https://github.com/Lawrence-Pearce/ChordGlyph/issues).

<!-- PRERELEASE: remove this note at release -->
ChordGlyph is still pre-release and hasn't been tested on many computers.
If the installer fails, an issue with the log attached is the quickest way
to get it fixed.
<!-- END PRERELEASE -->

**"the models didn't download"**
The log shows which step failed (loading, then testing each model) and the
error. Run the installer again in case it was the connection; if it fails
the same way, open an issue with the log.

**"Windows protected your PC" / "unidentified developer"**
The installers aren't signed. See [install.md](install.md#security-warnings).

**The installer stops partway through downloading**
Usually the internet connection dropped. Run the installer again: it reuses
everything it already downloaded.

**"the 'app' folder is missing"**
You ran the installer from inside the zip. Unzip the whole download first,
then run the installer from the unzipped folder.

## The ChordGlyph window

**The browser doesn't open**
The text window shows an address starting with `http://127.0.0.1:`. Copy
it into your browser.

**"Can't reach ChordGlyph. Is its window still open?"**
The text window was closed. Open ChordGlyph again from its shortcut.

**An update stopped part way**
The previous version is put back, so ChordGlyph still works. The text
window says why it stopped, and the full log is in `install.log` (see
[the install log](#the-install-log)). Try **Update** again later, or update
by hand: download the release and run its installer.

**"Choose folder…" does nothing**
On some Linux setups the folder picker can't open. Paste the folder's
location into the box instead.

**My player isn't listed**
Make sure it's plugged in and shows up as a drive (on an iPod running
Rockbox, it should say it's connected over USB), then press **Look again**.
Only players with Rockbox installed are listed.

## Charts

**A song fails with "couldn't find a beat"**
The song is silent, very short, or has no steady rhythm (speech,
ambient). Nothing to fix there.

**A song fails with "LibsndfileError" or "InvalidDataError"**
The file is damaged, or it's DRM-protected (old iTunes Store `.m4p` files).

**A chord shows as a box (like `B□`)**
It's a half-diminished chord, written `ø`, and your player's font doesn't
have that symbol. In step 2, tick **Write half-diminished as h, not ø**,
then make the charts again with **Update their look** chosen. See
[chord names](chord-names.md).

**A chord name looks odd (`Cs4`, `Ca`, `CM7`)**
Short names are abbreviated to fit small screens: `s4` is sus4, `a`
augmented, `M7` major 7th. [Chord names](chord-names.md) lists them all.

**The chords are wrong**
The models make mistakes, especially in dense mixes, heavy distortion and
songs with key changes. Try **Hide chords the model is unsure of** around
0.3, then make the charts again with **Update their look** chosen for
songs that already have a chart: they're rebuilt from what was already
heard, with no re-listening. You can also fix lines by hand: the `.chord` file is plain text
([format](chord-format.md)).

**Lines are split in the wrong places in songs that change time signature**
ChordGlyph works out one time signature per song (the most common one), so
songs in 7/8 for a verse, or that change halfway, get some lines cut in
odd places.

**Charting is very slow**
Each song takes a few seconds on a recent computer. Older computers can
take 20 or more. Charting a music folder on your computer is faster than
charting straight off an iPod's disk.

## On the player

**"Incompatible version" when opening chord_player**
The plugin was built for a different Rockbox version than yours. Check your
version (**System › Rockbox Info**) and get the matching file
([manual install](install-plugin-manually.md)). After you update Rockbox,
install the matching plugin again.

**`.chord` files don't show in the file browser**
Rockbox hides file types it doesn't know, and only reads its list of them
when it starts. Restart the player after installing the chord player. If
they're still hidden, the chord player was installed by an older
ChordGlyph: press **Reinstall** in step 4 (the strip says **Charts are
hidden in the file browser**), eject the player and restart it. To fix it
by hand, see [installing by hand](install-plugin-manually.md).

**The plugin opens but shows no chords**
- Does the song have a chart? Look for `Chords/<song name>.chord` next to the song.
- Was the song renamed after charting? The chart must have the same name as the song file.
- Did you move the `Chords` folder? Check **Chord Settings › Chord Directory**
  in the plugin's menu (default `/Chords`).

**The chart runs ahead of or behind the music**
Use **Time Offset** in the plugin's menu to shift it.

**Still stuck?**
[Open an issue](https://github.com/Lawrence-Pearce/ChordGlyph/issues) with your
player model, Rockbox version, and what you expected to happen.
