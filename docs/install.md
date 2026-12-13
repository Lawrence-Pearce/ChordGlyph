# Installing the ChordGlyph app

<!-- PRERELEASE: remove this note at release -->
> **ChordGlyph is still pre-release.** It hasn't been tested on many
> computers yet, so the installer may fail on yours. If it does, please
> [open an issue](https://github.com/Lawrence-Pearce/ChordGlyph/issues) and
> attach `install.log` ([where to find it](troubleshooting.md#the-install-log)).
<!-- END PRERELEASE -->

1. Go to the [latest release](https://github.com/Lawrence-Pearce/ChordGlyph/releases/latest)
   and download **`ChordGlyph-vX.Y.Z.zip`** (under *Assets*).
2. Unzip it. On Windows, right-click it and choose **Extract All**. Don't run
   the installer from inside the zip.
3. Run the installer for your system (below).
4. Wait. It downloads about 1.3 GB, which takes 5 to 20 minutes. The window
   shows what it's doing. If your internet drops, run it again and it
   carries on where it left off.

## Windows

Double-click **`Install ChordGlyph (Windows).bat`**. When it's finished there's
a **ChordGlyph** shortcut on your Desktop and in the Start menu.

## Mac

Double-click **`Install ChordGlyph (Mac).command`**. When it's finished there's
a **ChordGlyph** file on your Desktop. Double-click it to start.

## Linux

Open a terminal in the unzipped folder and run:

```sh
sh install.sh
```

ChordGlyph then appears in your applications menu.

## Starting ChordGlyph

Opening ChordGlyph shows a small text window, then your web browser opens on
the ChordGlyph page. **Keep the text window open** while you use ChordGlyph.
Close it to quit.

ChordGlyph runs entirely on your computer. The page in your browser is served
by the app itself and can't be reached from other computers. Nothing about
your music is uploaded anywhere.

## Security warnings

The installers aren't signed (that costs money every year), so your
computer may ask whether you trust them:

- **Windows** ("Windows protected your PC"): click **More info**, then **Run anyway**.
- **Mac** ("can't be opened because it is from an unidentified developer"):
  right-click (or Control-click) the file, choose **Open**, then **Open** again.
  Do the same the first time you open the ChordGlyph shortcut.

Before you click those, you can read the scripts in any text editor.
They're short.

## NVIDIA graphics cards

ChordGlyph works fine without a graphics card. If you have an NVIDIA card on
Windows or Linux and want a bit more speed, install the GPU version instead:

- **Windows:** in a terminal in the unzipped folder, run
  `"Install ChordGlyph (Windows).bat" -Gpu`
- **Linux:** `sh install.sh --gpu`

This downloads about 3 GB more.

## Updating

ChordGlyph never updates by itself. When a new version is out, the top of
the window says so, next to **What's new** and **Update**:

1. Press **Update** and confirm. ChordGlyph downloads the new version,
   checks it against the release's checksums, then closes.
2. Its text window shows the installer updating it. When it's done,
   ChordGlyph opens again in a new browser tab.

What the update does:

- your charts, settings and the downloaded models are kept
- only the libraries that changed are downloaded, so it usually takes a
  minute or two
- if anything goes wrong part way, the previous version is put back, and
  the installer says where its log is

**Not now** hides the notice until the next version. To stop checking,
click the version number at the top right and untick **Check for updates
when ChordGlyph opens**. **Check now** in the same place checks straight
away.

The check asks GitHub (api.github.com) for the latest version number, at
most once a day. It sends nothing about you or your music.

You can also update by hand: download the new release and run its
installer, the same way as the first time. Versions before 0.2.0 can't
check for updates, so update those by hand once.

## Uninstalling

Your music and the charts ChordGlyph made are never touched.

- **Windows:** run `%LOCALAPPDATA%\ChordGlyph\Uninstall ChordGlyph.bat`
- **Mac:** run `sh ~/Library/Application\ Support/ChordGlyph/uninstall.sh`
- **Linux:** run `sh ~/.local/share/chordglyph/uninstall.sh`

To remove the charts too, delete the `Chords` and `.chord` folders that
ChordGlyph made next to your songs.
