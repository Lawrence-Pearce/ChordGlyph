# Chord names

ChordGlyph can write chord names at three levels of detail. Choose one
under **Chord names** in step 2 of the app (or with `--compact-level` on
the command line).

| Level | In the app | Command line | What it's for |
|---|---|---|---|
| Shortest | **Short** (the default) | `--compact-level 2` | Small screens. Names are 4 characters or fewer, except minor-major 7ths (`G#mM7`, 5). |
| With bass | **Bass** | `--compact-level 1` | Adds the bass note when it isn't the root (inversions). |
| Full | **Full** | `--compact-level 0` | Exactly what the model wrote, in Harte notation. |

A name is the **root**, then the **quality**, then (at *Bass* and *Full*
only) a slash and the **bass**: `F:maj7/3` is F major 7 with its third, A,
in the bass.

The longest name in a song sets the width of every cell in its chart, so
one long name makes the whole chart wider. That's why *Short* keeps names
so brief.

## Every chord, at every level

Shown on the root C. Any other root works the same way: `G#:sus4` is
`G#sus4` at *Bass* and `G#s4` at *Short*.

| Chord | Full | Bass | Short |
|---|---|---|---|
| Major | `C:maj` | `C` | `C` |
| Minor | `C:min` | `Cm` | `Cm` |
| Augmented | `C:aug` | `Caug` | `Ca` |
| Diminished | `C:dim` | `Cdim` | `Cd` |
| Suspended 2nd | `C:sus2` | `Csus2` | `Cs2` |
| Suspended 4th | `C:sus4` | `Csus4` | `Cs4` |
| Major 6th | `C:maj6` | `C6` | `C6` |
| Minor 6th | `C:min6` | `Cm6` | `Cm6` |
| Dominant 7th | `C:7` | `C7` | `C7` |
| Major 7th | `C:maj7` | `Cmaj7` | `CM7` |
| Minor 7th | `C:min7` | `Cm7` | `Cm7` |
| Diminished 7th | `C:dim7` | `Cdim7` | `Cd7` |
| Half-diminished 7th | `C:hdim7` | `Cm7b5` | `Cø` |
| Minor-major 7th | `C:minmaj7` | `CmMaj7` | `CmM7` |

These 14 are every quality the chord model knows.

### Plain letters instead of ø

At *Short*, a half-diminished chord is written `ø` (`Cø`), the usual jazz
symbol. Most Rockbox fonts have it, but a few don't and show a box
instead. If yours is one of them, tick **Write half-diminished as h, not
ø** in step 2 (or use `--ascii`):

| Chord | Short | Short, plain letters |
|---|---|---|
| Half-diminished 7th | `Cø` | `Ch` |

Then use **Update their look** in step 3 to change charts you've already
made.

## Roots

The model always uses sharps, never flats:

| Written | Also known as |
|---|---|
| `C#` | D♭ |
| `D#` | E♭ |
| `F#` | G♭ |
| `G#` | A♭ |
| `A#` | B♭ |

`C`, `D`, `E`, `F`, `G`, `A` and `B` are as you'd expect.

## Bass notes (Bass and Full only)

The bass is written as an interval up from the root, not as a note name.
It's always one of the chord's own notes:

| Written | Interval | On C, the bass is |
|---|---|---|
| `/2` | major 2nd | D |
| `/b3` | minor 3rd | E♭ |
| `/3` | major 3rd | E |
| `/4` | perfect 4th | F |
| `/b5` | diminished 5th | G♭ |
| `/5` | perfect 5th | G |
| `/b6` | minor 6th (also an augmented chord's raised 5th) | A♭ (G♯) |
| `/6` | major 6th | A |
| `/b7` | minor 7th | B♭ |
| `/7` | major 7th | B |

So `G7/3` is G7 with B in the bass, and `Am/b3` is A minor with C in the
bass. When the bass is the root, there's no slash. *Short* leaves the bass
out altogether.

## Other symbols

| Symbol | Meaning |
|---|---|
| `%` | The chord before is still playing |
| `N` | No chord (silence, or drums only) |
| `X` | A chord the model couldn't name |

The [chart format](chord-format.md) describes the rest of a `.chord` file.
