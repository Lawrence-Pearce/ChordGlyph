# Installing the ChordBox app

1. Go to the [latest release](https://github.com/Lawrence-Pearce/ChordBox/releases/latest)
   and download **`ChordBox-vX.Y.Z.zip`** (under *Assets*).
2. Unzip it. On Windows, right-click it and choose **Extract All**. Don't run
   the installer from inside the zip.
3. Run the installer for your system (below).
4. Wait. It downloads about 1.3 GB, which takes 5 to 20 minutes. The window
   shows what it's doing. If your internet drops, run it again and it
   carries on where it left off.

## Windows

Double-click **`Install ChordBox (Windows).bat`**. When it's finished there's
a **ChordBox** shortcut on your Desktop and in the Start menu.

## Mac

Double-click **`Install ChordBox (Mac).command`**. When it's finished there's
a **ChordBox** file on your Desktop. Double-click it to start.

## Linux

Open a terminal in the unzipped folder and run:

```sh
sh install.sh
```

ChordBox then appears in your applications menu.

## Starting ChordBox

Opening ChordBox shows a small text window, then your web browser opens on
the ChordBox page. **Keep the text window open** while you use ChordBox.
Close it to quit.

ChordBox runs entirely on your computer. The page in your browser is served
by the app itself and can't be reached from other computers. Nothing about
your music is uploaded anywhere.

## Security warnings

The installers aren't signed (that costs money every year), so your
computer may ask whether you trust them:

- **Windows** ("Windows protected your PC"): click **More info**, then **Run anyway**.
- **Mac** ("can't be opened because it is from an unidentified developer"):
  right-click (or Control-click) the file, choose **Open**, then **Open** again.
  Do the same the first time you open the ChordBox shortcut.

Before you click those, you can read the scripts in any text editor.
They're short.

## NVIDIA graphics cards

ChordBox works fine without a graphics card. If you have an NVIDIA card on
Windows or Linux and want a bit more speed, install the GPU version instead:

- **Windows:** in a terminal in the unzipped folder, run
  `"Install ChordBox (Windows).bat" -Gpu`
- **Linux:** `sh install.sh --gpu`

This downloads about 3 GB more.

## Updating

Download the new release and run its installer. It replaces the old version.
Your charts and settings are kept.

## Uninstalling

Your music and the charts ChordBox made are never touched.

- **Windows:** run `%LOCALAPPDATA%\ChordBox\Uninstall ChordBox.bat`
- **Mac:** run `sh ~/Library/Application\ Support/ChordBox/uninstall.sh`
- **Linux:** run `sh ~/.local/share/chordbox/uninstall.sh`

To remove the charts too, delete the `Chords` and `.chord` folders that
ChordBox made next to your songs.
