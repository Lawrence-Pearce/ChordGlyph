# ChordGlyph

**No streaming service shows chords, so I taught a 2004 iPod to.**

ChordGlyph listens to your music on your computer and writes a chord chart for
every song. A small plugin on your Rockbox player then scrolls the chart in
time with the song, beat by beat, like a real chord sheet.

```
[00:15.60] Dm7 | %  | %  | %
[00:16.53] A#M7| %  | %  | %
[00:17.46]  Aa | %  | %  | %
[00:18.39] Dm7 | %  | %  | %
```

<sub>From the [example chart](examples/whatdoyousee/) for *whatdoyousee* by prodBigMike! and GlitchCat. Music provided by NoCopyrightSounds.</sub>

![The ChordGlyph window](docs/images/gui-light.png)

It comes in two parts:

| Part | Runs on | Does |
|---|---|---|
| **ChordGlyph app** | Windows, macOS or Linux | Listens to your songs with two AI models ([crema](https://github.com/bmcfee/crema) for chords, [beat_this](https://github.com/CPJKU/beat_this) for beats) and writes `.chord` files |
| **Chord player plugin** | Your iPod or Sansa running [Rockbox](https://www.rockbox.org) | Shows the `.chord` file for the song that's playing |

## What you need

- A computer with Windows 10 or later, macOS 12 or later, or Linux, and about 2 GB of free space
- An internet connection for the first install (about 1.3 GB download)
- A player running [Rockbox](https://www.rockbox.org): any iPod from the 1st gen to the Classic, the iPod mini or nano (1st/2nd gen), or a Sansa e200, c200, Fuze, Fuze+, Clip+ or Clip Zip

Full details: [docs/requirements.md](docs/requirements.md).

## Get started

### 1. Install the app

1. Download **`ChordGlyph-vX.Y.Z.zip`** from the [latest release](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest) and unzip it.
2. Double-click the installer for your computer:
   - **Windows:** `Install ChordGlyph (Windows).bat`
   - **Mac:** `Install ChordGlyph (Mac).command`
   - **Linux:** run `sh install.sh` in a terminal
3. Wait while it downloads everything (5 to 20 minutes). Then open **ChordGlyph** from your Desktop, Start menu or applications menu.

Windows or macOS may warn you about a downloaded file. [Here's what to click](docs/install.md#security-warnings).

### 2. Make the charts

1. Plug in your player, or have your music folder handy.
2. In ChordGlyph, choose your music folder (or press **Use the music on it** next to your player).
3. Press **Make the charts**. Each song takes a few seconds (about 6 on my computer), so a big library is a leave-it-overnight job. You can stop and carry on later.

More: [docs/usage.md](docs/usage.md).

### 3. Put the chord player on your iPod

With your player plugged in, press **Install the chord player** in ChordGlyph.
Then, on the player, start a song and open **Apps › chord_player**.

To install it yourself instead, see [docs/install-plugin-manually.md](docs/install-plugin-manually.md).

## Something wrong?

See [docs/troubleshooting.md](docs/troubleshooting.md). The usual suspects:
the plugin says *Incompatible version* (wrong file for your Rockbox
version), or a song shows no chords (no chart was made for it yet).

## More

- [The .chord file format](docs/chord-format.md), if you want to write or fix charts by hand
- [Building from source](docs/building.md) and [contributing](CONTRIBUTING.md)
- [The write-up](https://lawrencepearce.au/projects/chordglyph/) on why this exists

## Credits

- [crema](https://github.com/bmcfee/crema) by Brian McFee: chord recognition
- [beat_this](https://github.com/CPJKU/beat_this) by CPJKU: beat and downbeat tracking
- [Rockbox](https://www.rockbox.org), and its lrcplayer plugin by Teruaki Kawashima, which the chord player is built from
- Example and demo music: *whatdoyousee* by prodBigMike! and GlitchCat, provided by [NoCopyrightSounds](https://ncs.io/whatdoyousee)

## Licence

GPL-2.0-or-later. See [LICENSE](LICENSE). The bundled fonts use the SIL Open Font License.
