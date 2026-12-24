# Installing the chord player by hand

The ChordGlyph app can install the plugin for you (step 4, along the bottom of the window).
If you'd rather do it yourself, or the app can't:

1. **Find your Rockbox version and model.** On the player: **System ›
   Rockbox Info**. Or open the file `.rockbox/rockbox-info.txt` on the player's
   drive and look at the `Target:` and `Version:` lines.
2. **Download the matching file** from the
   [latest release](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest):
   `chord_player-<target>-rockbox-<version>.rock`. For example, an iPod 4th gen
   on Rockbox 4.0 needs `chord_player-ipod4g-rockbox-4.0.rock`.
3. **Plug in the player** and copy the file into `.rockbox/rocks/apps/` on
   it, renamed to **`chord_player.rock`**.

   `.rockbox` is a hidden folder. To see it: on Windows, in File Explorer
   choose **View › Show › Hidden items**. On a Mac, press **Cmd+Shift+.** in
   Finder. On Linux, press **Ctrl+H** in most file managers.
4. **Eject the player** properly before unplugging it.

Rockbox's file browser hides file types it doesn't know. To see `.chord`
files there and open them in the plugin, add this line to the end of
`.rockbox/viewers.config` on the player, then restart the player:

```
chord,apps/chord_player,1
```

## Model names

| Your player | Target |
|---|---|
| iPod 1st / 2nd gen | `ipod1g2g` |
| iPod 3rd gen | `ipod3g` |
| iPod 4th gen (grey screen) | `ipod4g` |
| iPod Photo / 4th gen Color | `ipodcolor` |
| iPod mini 1st / 2nd gen | `ipodmini1g` / `ipodmini2g` |
| iPod nano 1st / 2nd gen | `ipodnano1g` / `ipodnano2g` |
| iPod Video (5th / 5.5th gen) | `ipodvideo` |
| iPod Classic | `ipod6g` |
| Sansa e200 / c200 | `sansae200` / `sansac200` |
| Sansa Fuze / Fuze v2 / Fuze+ | `sansafuze` / `sansafuzev2` / `sansafuzeplus` |
| Sansa Clip+ / Clip Zip | `sansaclipplus` / `sansaclipzip` |

## Daily builds

If your version looks like `cebef3174f-261212`, you run a Rockbox *daily
build*. The plugin has to be built for that exact build:

- If the release has `chord_player-<target>-rockbox-<first part of your version>.rock`, use it.
  Each release builds the daily build that was current when it came out,
  so an [earlier release](https://github.com/Lawrence-Pearce/ChordGlyph/releases)
  may have yours. The app looks through recent releases for you.
- Otherwise, the release also has **`rockbox-<target>-chordglyph-<version>.zip`**:
  a complete Rockbox with the chord player built in. Install it like any
  Rockbox update: unzip it onto the root of the player's drive, letting it
  replace the `.rockbox` folder. Your settings are kept, but back up the
  `.rockbox` folder first if you've customised it.
- Or install the latest Rockbox **release** ([Rockbox Utility](https://www.rockbox.org/download/)
  makes this easy) and use the release plugin.
