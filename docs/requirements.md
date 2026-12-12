# What you need

## Computer (for the ChordGlyph app)

| | Minimum | Better |
|---|---|---|
| System | Windows 10, macOS 12 (Intel or Apple Silicon), or a 64-bit Linux from the last few years | |
| Disk space | 2 GB for the app, plus a few KB per song for charts | |
| Memory | 4 GB | 8 GB or more |
| Internet | Needed for the first install (about 1.3 GB) and for installing the plugin | Not needed after that |
| Graphics card | Not needed | An NVIDIA card makes it a bit faster on Linux and Windows ([how](install.md#nvidia-graphics-cards)) |

You don't need to install Python or anything else first. The installer
fetches everything into its own folder, which you can delete later
([uninstalling](install.md#uninstalling)).

### Speed

Charting one song takes a few seconds. On my computer a 31-hour test library
(414 songs) took 45 minutes, about 6 seconds per song. Songs that already
have a chart are skipped, so you can stop and carry on whenever you like.

### Music formats

MP3, AAC/ALAC (`.m4a`, like iTunes uses), FLAC, WAV, OGG, Opus, AIFF and
WMA. Files with DRM (old iTunes Store purchases, `.m4p`) can't be read.

## Player (for the chord player plugin)

A player with [Rockbox](https://www.rockbox.org) installed. ChordGlyph builds
the plugin for:

| Apple | SanDisk |
|---|---|
| iPod 1st/2nd gen, 3rd gen, 4th gen (incl. Photo/Color) | Sansa e200, c200 |
| iPod mini 1st and 2nd gen | Sansa Fuze, Fuze v2, Fuze+ |
| iPod nano 1st and 2nd gen | Sansa Clip+, Clip Zip |
| iPod Video (5th/5.5th gen), iPod Classic | |

### Which Rockbox version?

A plugin only works on the Rockbox version it was built for. To check
yours: on the player, go to **System › Rockbox Info**.

- **4.0** (the current release): fully supported. This is what most people have.
- **A daily build** (a version like `cebef3174f-261212`): supported only if it's the
  exact build ChordGlyph was made against. Otherwise, ChordGlyph's release
  includes a complete Rockbox for your player with the chord player already in it.
  See [install-plugin-manually.md](install-plugin-manually.md#daily-builds).
