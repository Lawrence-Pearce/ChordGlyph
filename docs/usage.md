# Using ChordGlyph

## Making charts

Open **ChordGlyph**. Your browser shows three "files" to fill in.

### File 1: Music

Tell ChordGlyph where your songs are. Either:

- press **Use the music on it** next to your player, if it's plugged in and
  shows up there, or
- press **Choose folder…** and pick the folder with your music, or
- paste the folder's location into the box.

ChordGlyph looks through that folder and every folder inside it.

**Player or computer?** Pointing it straight at the player is simplest:
the charts end up exactly where the chord player looks. If you manage your
music on your computer and copy it across, point ChordGlyph at your
computer's music folder instead, and the `Chords` folders get copied along
with the songs. Running on your computer is also faster than reading songs
off an old iPod's disk.

### File 2: Layout

| Setting | What it does |
|---|---|
| **Chord names** | **Short** `G7` fits small screens best. **Short with bass** `G7/3` adds the bass note, written as an interval. **Full** `G:7/3` is the raw model output (Harte notation). |
| **Cells per beat** | How finely the beat is chopped. Each line always has one cell per beat of the bar (4 in 4/4), so at 1 a line is a whole bar, at 2 (the default) half a bar, at 4 a quarter. More cells catch quick chord changes, but give more, shorter lines that scroll by faster. |
| **Repeat the chord name** | Writes the chord again at the start of each line, instead of `%` (meaning "same as before"). Easier to read mid-song. |
| **Redo songs that already have a chart** | Normally finished songs are skipped. Tick this to redo everything. |

Under **More settings**:

- **Only redo the layout of existing charts:** ChordGlyph remembers what it
  heard in each song (in a hidden `.chord` folder). This rebuilds every chart
  from that memory in seconds, without listening again. Use it after
  changing the layout settings.
- **Skip chords the model is less sure of:** raise it if charts are full of
  flickering wrong chords. At 0 every chord is kept.
- **Songs at once:** charts several songs in parallel. Faster on big
  computers, but each one loads its own copy of the models, which takes a lot of memory. Leave it at 1 if unsure.

### Processing log

Press **Make the charts**. You'll see how many songs are done, roughly how
long is left, and a preview of the latest chart. Songs that can't be charted
(too short, damaged, or with no beat, like an audiobook) are listed with the
reason, and the rest carry on.

**Stop after this song** stops cleanly. Next time, ChordGlyph skips the songs
it already did and carries on.

### Where the charts go

Next to each song, in a folder called `Chords`:

```
Music/
└── Some Artist/
    └── Some Album/
        ├── 01 - First Song.mp3
        ├── Chords/
        │   └── 01 - First Song.chord   ← the chart
        └── .chord/
            └── 01 - First Song.json    ← what the models heard (hidden)
```

## On the player

1. Install the chord player ([README step 3](../README.md#3-put-the-chord-player-on-your-ipod)).
2. Play a song that has a chart.
3. Open **Plugins › Applications › chord_player**. The current line is highlighted and the
   chart scrolls with the song.

While it's open, the usual buttons control playback (play/pause, skip, seek,
volume). Open the plugin's menu with the player's menu button for:

- **Theme / Display Settings:** colours, alignment, wrapping, status bar, title, time.
- **Chord Settings › Chord Directory:** where to look for charts. Default `/Chords`.
- **Time Offset:** nudge the whole chart earlier or later if it runs ahead of or behind the music.
- **Timetag Editor:** fix the timing of single lines. Changes are saved to the `.chord` file.

You can also open a `.chord` file in the file browser while a song is
playing, to show that chart for the current song.

The plugin looks for `<song name>.chord` (or `<song title>.chord`) in the
song's folder, in a `Chords` folder next to it, and in the chart directory
from the settings.

## For power users: the command line

Everything the window does is also available from a terminal. From the
install folder (`%LOCALAPPDATA%\ChordGlyph\app`, `~/Library/Application Support/ChordGlyph/app`
or `~/.local/share/chordglyph/app`):

```sh
uv run chordglyph-cli ~/Music                 # chart everything new
uv run chordglyph-cli ~/Music --reformat --compact-level 1
uv run chordglyph-cli ~/Music -j 4 --log timing.csv
uv run chordglyph-cli --help                  # every option
```

Running `chordglyph ~/Music` (with a folder) also uses the command line
instead of opening the window.
