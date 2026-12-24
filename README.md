<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo-light.svg" width="120" alt="ChordGlyph logo: a backwards C backed onto a G">
  </picture>
</p>

# ChordGlyph

**Automatic chord charts for your music library, scrolling in time on an
iPod or Sansa running Rockbox.**

<p align="center">
  <a href="https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest"><img alt="Download the latest version" src="https://img.shields.io/github/v/release/Lawrence-Pearce/ChordGlyph?style=for-the-badge&label=Download&color=1c3fcb"></a>
  <a href="#get-started"><img alt="How to install" src="https://img.shields.io/badge/How%20to-install-1e8fe1?style=for-the-badge"></a>
  <a href="docs/troubleshooting.md"><img alt="Get help" src="https://img.shields.io/badge/Get-help-14b8a6?style=for-the-badge"></a>
  <a href="https://lawrencepearce.au/projects/chordglyph/"><img alt="Read the story behind it" src="https://img.shields.io/badge/Read-the%20story-1c3fcb?style=for-the-badge"></a>
</p>
<p align="center">
  <img alt="Runs on Windows, macOS and Linux" src="https://img.shields.io/badge/app-Windows%20%7C%20macOS%20%7C%20Linux-1e8fe1">
  <img alt="Works with Rockbox 4.0" src="https://img.shields.io/badge/Rockbox-4.0-1e8fe1">
  <a href="https://github.com/Lawrence-Pearce/ChordGlyph/actions/workflows/generator.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/Lawrence-Pearce/ChordGlyph/generator.yml?branch=main&label=tests"></a>
  <a href="LICENSE"><img alt="Licence: GPL-2.0-or-later" src="https://img.shields.io/badge/licence-GPL--2.0--or--later-1c3fcb"></a>
</p>

ChordGlyph is a free, open-source app that listens to the songs in your
music library, recognises their chords and beats, and writes a chord chart
for each one. A small plugin for [Rockbox](https://www.rockbox.org), the
open-source firmware for old MP3 players, then shows the chart on your
iPod or SanDisk Sansa and scrolls it in time with the song, so you can
play along on guitar, piano or ukulele. It's free, needs no account, and
does all its listening on your own computer.

https://github.com/user-attachments/assets/f5476604-afe6-4e0a-a21d-766b880d12b5

<p align="center"><sub>
<i>whatdoyousee</i> by prodBigMike! and GlitchCat, on a simulated iPod 4th gen.
<code>A#M7</code> is B♭ major 7, <code>Aa</code> is A augmented, and <code>%</code> means keep playing the same chord.
Music provided by NoCopyrightSounds.
</sub></p>

## Contents

- [How it works](#how-it-works)
- [What you need](#what-you-need)
- [Get started](#get-started)
- [Download the chord player](#download-the-chord-player)
- [Help](#help)
- [For developers](#for-developers)
- [More documentation](#more-documentation)
- [Credits](#credits)
- [Licence](#licence)

## How it works

ChordGlyph comes in two parts:

| Part | Runs on | What it does |
|---|---|---|
| **ChordGlyph app** | Your Windows, Mac or Linux computer | Listens to each song with two AI models ([crema](https://github.com/bmcfee/crema) for chords, [beat_this](https://github.com/CPJKU/beat_this) for beats and bars) and writes a `.chord` chart next to it |
| **Chord player** | Your iPod or Sansa running Rockbox | Shows the chart for the song that's playing, one beat per cell, scrolling as the song goes |

All the listening happens once, on your computer. The player only has to
read a small text file, so it works on hardware from 2004.

## What you need

- A computer with Windows 10 or later, macOS 12 or later, or Linux, with
  about 2 GB of free space and an internet connection for the first install
- A player running Rockbox 4.0 (or a recent daily build). Supported:

  | iPod | Sansa |
  |---|---|
  | 1st to 4th gen, Photo / Color, Video, Classic | e200, c200 |
  | mini 1st and 2nd gen | Fuze, Fuze v2, Fuze+ |
  | nano 1st and 2nd gen | Clip+, Clip Zip |

  Don't have Rockbox yet? [Rockbox Utility](https://www.rockbox.org/download/)
  installs it.

Full details: [system requirements](docs/requirements.md).

## Get started

### 1. Install the app

1. Download **`ChordGlyph-v…zip`** from the
   [latest release](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest)
   and unzip it.
2. Double-click the installer for your computer:
   - **Windows:** `Install ChordGlyph (Windows).bat`
   - **Mac:** `Install ChordGlyph (Mac).command`
   - **Linux:** run `sh install.sh` in a terminal
3. Wait while it downloads everything it needs (about 1.3 GB, so 5 to 20
   minutes). Then open **ChordGlyph** from your Desktop, Start menu or
   applications menu.

<details>
<summary>New to GitHub? Where the download is</summary>

You don't need a GitHub account. Open the
[latest release](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest)
and scroll down to **Assets**. Click the file whose name starts with
`ChordGlyph-v` and ends in `.zip`. The two files called *Source code* are
for developers, and the `.rock` and `rockbox-…zip` files are for installing
the chord player by hand.

</details>

Windows and macOS warn about apps downloaded from the internet.
[Here's what to click](docs/install.md#security-warnings).

**Only download ChordGlyph from
[this project's releases](https://github.com/Lawrence-Pearce/ChordGlyph/releases).**
Copies of it elsewhere on GitHub or other sites, even ones that look the
same, may have been changed. Every release has a `SHA256SUMS` file listing
the checksum of each download.

### 2. Make the charts

1. Open ChordGlyph. It opens in your web browser, but runs entirely on your
   computer.
2. Choose your music folder.
3. Press **Make the charts**. Each song takes a few seconds, so a big library
   is a leave-it-overnight job. You can stop at any time and carry on later.

![The ChordGlyph window: four steps on one screen. Choose a music folder, pick how charts look with a live preview, make the charts with a log of each song, and install the chord player on your iPod](docs/images/gui-light.png)

Chart your music on your computer, not straight off the player: old players
read files slowly. More in the [usage guide](docs/usage.md).

### 3. Put the chord player on your player

Plug in your player and press **Install the chord player** in ChordGlyph.
Copy your music and its `Chords` folders across as usual.

On the player, start a song, then open **Plugins › Applications ›
chord_player**. After you restart the player, you can also open any `.chord`
file from the file browser.

## Download the chord player

The app installs the chord player for you. To install it by hand, download
the file for your player below and follow the
[manual install guide](docs/install-plugin-manually.md).

These are for **Rockbox 4.0**, the current release. To check your version,
look in **System › Rockbox Info** on the player.

| Player | Chord player for Rockbox 4.0 |
|---|---|
| iPod 1st / 2nd gen | [chord_player-ipod1g2g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipod1g2g-rockbox-4.0.rock) |
| iPod 3rd gen | [chord_player-ipod3g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipod3g-rockbox-4.0.rock) |
| iPod 4th gen (grey screen) | [chord_player-ipod4g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipod4g-rockbox-4.0.rock) |
| iPod Photo / Color | [chord_player-ipodcolor-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipodcolor-rockbox-4.0.rock) |
| iPod mini 1st gen | [chord_player-ipodmini1g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipodmini1g-rockbox-4.0.rock) |
| iPod mini 2nd gen | [chord_player-ipodmini2g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipodmini2g-rockbox-4.0.rock) |
| iPod nano 1st gen | [chord_player-ipodnano1g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipodnano1g-rockbox-4.0.rock) |
| iPod nano 2nd gen | [chord_player-ipodnano2g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipodnano2g-rockbox-4.0.rock) |
| iPod Video (5th / 5.5th gen) | [chord_player-ipodvideo-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipodvideo-rockbox-4.0.rock) |
| iPod Classic | [chord_player-ipod6g-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-ipod6g-rockbox-4.0.rock) |
| Sansa e200 | [chord_player-sansae200-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansae200-rockbox-4.0.rock) |
| Sansa c200 | [chord_player-sansac200-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansac200-rockbox-4.0.rock) |
| Sansa Fuze | [chord_player-sansafuze-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansafuze-rockbox-4.0.rock) |
| Sansa Fuze v2 | [chord_player-sansafuzev2-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansafuzev2-rockbox-4.0.rock) |
| Sansa Fuze+ | [chord_player-sansafuzeplus-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansafuzeplus-rockbox-4.0.rock) |
| Sansa Clip+ | [chord_player-sansaclipplus-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansaclipplus-rockbox-4.0.rock) |
| Sansa Clip Zip | [chord_player-sansaclipzip-rockbox-4.0.rock](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest/download/chord_player-sansaclipzip-rockbox-4.0.rock) |

**On a daily build?** A plugin only loads on the exact Rockbox build it was
made for. Each [release](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest)
also has a complete Rockbox with the chord player built in
(`rockbox-<player>-chordglyph-<build>.zip`) and a matching plugin. The
[manual install guide](docs/install-plugin-manually.md#daily-builds) explains
which to use.

## Help

<!-- PRERELEASE: remove this note at release -->
> **ChordGlyph is still pre-release.** It hasn't been tested on many
> computers yet, so the installer may fail on yours. If it does, please
> [open an issue](https://github.com/Lawrence-Pearce/ChordGlyph/issues) and
> attach `install.log` ([where to find it](docs/troubleshooting.md#the-install-log)).
<!-- END PRERELEASE -->

The [troubleshooting guide](docs/troubleshooting.md) covers the usual problems:

| Problem | Fix |
|---|---|
| The player says *Incompatible version* | The plugin file doesn't match your Rockbox version. See [Download the chord player](#download-the-chord-player). |
| A song shows no chords | It doesn't have a chart yet, or its `Chords` folder wasn't copied to the player. |
| The chords are a little early or late | Change **Time Offset** in the chord player's menu. |
| You want the newest version | Press **Update** when the window says a new version is out. See [Updating](docs/install.md#updating). |

Still stuck? [Open an issue](https://github.com/Lawrence-Pearce/ChordGlyph/issues)
and say what you tried. Issues are public, so leave out anything private.

## For developers

The app is a Python package in [`generator/`](generator/), and the chord
player is a C plugin for Rockbox in [`plugin/`](plugin/). The app needs
[uv](https://docs.astral.sh/uv/), which fetches Python 3.11 for you:

```sh
cd generator
uv sync --extra cpu            # or --extra gpu for CUDA on Linux and Windows
uv run chordglyph              # the window
uv run chordglyph-cli ~/Music  # the command line
uv run pytest                  # tests, which need only numpy, not the models
```

[Building from source](docs/building.md) covers the repository layout,
each module, and building the plugin with the Rockbox toolchain.

To contribute, comment on an issue with your plan to fix it and wait until
it's assigned to you before opening a pull request. Ideas without an issue
start as a new issue. [CONTRIBUTING.md](CONTRIBUTING.md) has the details.

## More documentation

- [Usage guide](docs/usage.md): every setting, and the command-line version
- [Chord names](docs/chord-names.md): every chord at each level of detail
- [The `.chord` format](docs/chord-format.md), to write or fix charts by hand
- [Example chart](examples/whatdoyousee/) for the song in the demo
- [Install guide](docs/install.md), [system requirements](docs/requirements.md)
  and [installing the chord player by hand](docs/install-plugin-manually.md)
- [Building from source](docs/building.md) and [contributing](CONTRIBUTING.md)
- [The write-up](https://lawrencepearce.au/projects/chordglyph/): why this
  exists and how it was made

## Credits

- [crema](https://github.com/bmcfee/crema) by Brian McFee: chord recognition
- [beat_this](https://github.com/CPJKU/beat_this) by CPJKU: beat and downbeat tracking
- [Rockbox](https://www.rockbox.org), and its lrcplayer plugin by Teruaki
  Kawashima, which the chord player is built from
- Demo music: *whatdoyousee* by prodBigMike! and GlitchCat, provided by
  [NoCopyrightSounds](https://ncs.io/whatdoyousee)

## Licence

GPL-2.0-or-later: see [LICENSE](LICENSE). The bundled fonts use the SIL Open
Font License.
