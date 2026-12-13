# The .chord file format

A `.chord` file is plain text in the timed-line format Rockbox already uses
for lyrics (`.lrc`). You can write or fix one by hand in any text editor.

## Example

```
[ti:Example Song]
[ar:Example Artist]
[offset:-150]
[00:00.00]  C | % | % | %
[00:02.00]  C | % | Am7| %
[00:04.00] Am7| % | G7 | %
[00:06.00]  F | % | % | %
```

## Lines

Each line starts with a **time tag**, `[mm:ss.xx]`, saying when the line
starts in the song. The plugin highlights a line from its time until the
next line's time.

- `mm`: minutes, one or two digits (so up to 99 minutes)
- `ss`: seconds, exactly two digits
- `.xx` or `.xxx`: hundredths or thousandths of a second (optional)

Lines without a time tag are ignored. Lines don't have to be in time order,
and one line can carry several time tags (`[00:10.00][01:20.00]G | D`) to
show up more than once. Keep each line under 256 characters.

## Chart layout (what ChordGlyph writes)

After the time tag, ChordGlyph writes a line split into **cells** with `|`,
with as many cells as there are beats in a bar:

- each cell is one beat, or a fraction of one with *Cells per beat* above 1
  (at 2, the default, a line covers half a bar)
- every bar starts a new line, on the downbeat the beat model found. Beats
  before the first downbeat (a pickup) get a shorter line of their own, and
  so does the end of a bar that's shorter than the rest
- a cell holds the chord playing in the middle of its beat, or `%`, meaning
  "the chord before is still playing"
- `N` means no chord (silence, drums only), and `X` a chord the model couldn't name
- cells are padded with spaces to the same width, so the bars line up

The plugin shows the text after the time tag as it is, so nothing stops
you writing anything else there (lyrics, section names like `Chorus`).

## Optional header tags

| Tag | Meaning |
|---|---|
| `[ti:...]` | Title to show (if it differs from the song's tags) |
| `[ar:...]` | Artist to show |
| `[offset:N]` | Shift every line by N milliseconds. Positive shows lines later, negative earlier. Set by **Time Offset** in the plugin |

## Chord names

ChordGlyph writes chord names at one of three levels, shortening the
model's Harte notation (`root:quality/bass`):

| Full | Bass | Short |
|---|---|---|
| `G:7/3` | `G7/3` | `G7` |
| `G#:sus4` | `G#sus4` | `G#s4` |
| `B:hdim7` | `Bm7b5` | `Bø` |

[Chord names](chord-names.md) lists every chord at every level, with the
roots, bass intervals and other symbols.

## Encoding

ChordGlyph writes UTF-8 with a byte-order mark, so the plugin always reads
it as UTF-8. That matters for `ø` (half-diminished, in short names), and
for titles and anything you add yourself.

Files with a UTF-8 or UTF-16 byte-order mark are detected automatically;
for others the plugin uses **Chord Settings › Encoding**. If you write a
file by hand in UTF-8 without a byte-order mark and it has anything beyond
plain ASCII in it, set that to UTF-8.

## Where files go

The plugin looks for a chart named after the song file (`01 - Song.mp3` →
`01 - Song.chord`), or after the song's title tag, in:

1. the song's own folder
2. a `Chords` folder next to the song (the folder name is set in
   **Chord Settings › Chord Directory**, default `/Chords`)
3. that directory as a mirror of the music folder, if set to an absolute path that exists
