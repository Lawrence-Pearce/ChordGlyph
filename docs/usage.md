# Using ChordGlyph

## Making charts

Open **ChordGlyph**. Your browser shows four numbered steps, all on one
screen: music and look on the left, making the charts on the right, and
the player along the bottom.

When a new version is out, the top of the window says so. See
[Updating](install.md#updating).

### 1: Music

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

### 2: Look

| Setting | What it does |
|---|---|
| **Chord names** | **Short** `G7` fits small screens best. **Bass** `G7/3` adds the bass note, written as an interval. **Full** `G:7/3` is the raw model output (Harte notation). **every name** links to [Chord names](chord-names.md), which shows every chord at each level. |
| **Cells per beat** | How finely the beat is chopped. Each line has one cell per beat of the bar (4 in 4/4), so at 1 a line is a whole bar, at 2 (the default) half a bar, at 4 a quarter. Every bar starts on a new line. More cells catch quick chord changes, but give more, shorter lines that scroll by faster. |
| **Repeat the chord name** | Writes the chord again at the start of each line, instead of `%` (meaning "same as before"). Easier to read mid-song. |
| **Write half-diminished as h, not ø** | Short names write half-diminished chords as `ø` (`Bø`). A few player fonts don't have `ø` and show a box: tick this to write `h` (`Bh`) instead. |
| **Hide chords the model is unsure of** | Raise it if charts are full of flickering wrong chords. At *off* every chord is kept. |

A preview under the settings shows a sample chart with your settings, and
updates as you change them. (In a short window it's the **preview** tab in
step 3 instead.)

### 3: Make the charts

New songs are always listened to and charted. For **songs that already
have a chart**, choose:

| Choice | What happens | When to use it |
|---|---|---|
| **Skip them** (the default) | They're left as they are. | Most of the time: charting songs you've added since last time. |
| **Update their look** | Their charts are rebuilt with the current settings from step 2, from what ChordGlyph heard the first time (kept in a hidden `.chord` folder). Takes seconds, no listening. | After changing the look. Step 2 reminds you if you change it after making charts, with a button that picks this choice. |
| **Listen again** | Every song is listened to from scratch. As slow as the first time. | Only after a ChordGlyph update that improves the models. |

The choice goes back to **Skip them** after each run. Charts from before
ChordGlyph kept what it heard can't be updated without listening again, so
**Update their look** skips those.

Above the button, ChordGlyph says what pressing it will do: how many new
songs it will listen to (the slow part), and what happens to the rest.

**Songs at once:** leave it at 1 unless you know what you're doing. Each
song at once loads its own copy of the models, and they compete for the
processor, so more is often slower. On a test library of 413 songs, 1 at
once took 45 minutes, 2 took 34, and 4 took 82.

Press **Make the charts**. The **log** tab lists every song as it's done:
`charted` (listened to), `updated` (new look from saved results) or
`error`, with the reason. Songs that can't be charted (too short, damaged,
or with no beat, like an audiobook) don't stop the rest. A text bar at the
top shows how far along it is and roughly how long is left. **latest
chart** shows the start of the newest chart.

**Stop after this song** stops cleanly. Next time, ChordGlyph carries on
where it stopped.

### 4: Player

Along the bottom: with your player plugged in, press **Install the chord
player** next to it. You only need to do this once per player.

When the chord player is already on it, the strip says whether it's the
latest one:

- **Chord player up to date**: nothing to do.
- **A newer chord player is out**: press **Update the chord player**. This
  only happens when a ChordGlyph release changes the chord player itself,
  which is less often than the app changes.
- **Chord player installed**: it couldn't be compared, because you're
  offline or update checks are turned off (see [Updating](install.md#updating)).
- **Charts are hidden in the file browser**: it was installed by an older
  ChordGlyph, which didn't tell Rockbox about `.chord` files. Press
  **Reinstall**, then restart the player.

Comparing asks GitHub for the latest release. With no chord player on the
player, nothing is asked until you press the button.

You don't need to reinstall the chord player for a new daily build of
Rockbox you aren't using: it only has to match the Rockbox on your player.
If you install a different Rockbox build, install the chord player again.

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
playing, to show that chart for the current song. Installing the chord
player adds `.chord` files to Rockbox's list of file types; Rockbox reads
that list when it starts, so restart the player once after installing.

The plugin looks for `<song name>.chord` (or `<song title>.chord`) in the
song's folder, in a `Chords` folder next to it, and in the chart directory
from the settings.

## For power users: the command line

Everything the window does is also available from a terminal. From the
install folder (`%LOCALAPPDATA%\ChordGlyph\app`, `~/Library/Application Support/ChordGlyph/app`
or `~/.local/share/chordglyph/app`):

```sh
uv run chordglyph-cli ~/Music                 # chart everything new
uv run chordglyph-cli ~/Music --relayout      # ...and update existing charts from saved results
uv run chordglyph-cli ~/Music --reformat --compact-level 1   # only update existing charts
uv run chordglyph-cli ~/Music --relayout --ascii   # h instead of ø, for fonts without it
uv run chordglyph-cli ~/Music -j 4 --log timing.csv
uv run chordglyph-cli --help                  # every option
```

Running `chordglyph ~/Music` (with a folder) also uses the command line
instead of opening the window.
