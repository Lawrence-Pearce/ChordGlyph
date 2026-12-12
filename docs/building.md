# Building from source

## Repository layout

```
plugin/      the Rockbox plugin (C) and the scripts that build it
generator/   the ChordGlyph app (Python package "chordglyph")
installer/   the end-user install scripts shipped in each release
docs/        user and developer documentation
.github/     CI: plugin builds, generator tests, releases
```

## The app

Needs [uv](https://docs.astral.sh/uv/). uv fetches Python 3.11 itself
(crema needs TensorFlow 2.15, which stops at Python 3.11).

```sh
cd generator
uv sync --extra cpu              # or --extra gpu for CUDA torch (Linux/Windows)
uv run chordglyph                  # the window
uv run chordglyph-cli ~/Music      # the command line
```

Tests need only numpy, not the models:

```sh
uv run pytest
uvx ruff check src tests
```

| Module | Does |
|---|---|
| `config.py` | `Config` dataclass and the command-line parser |
| `pipeline.py` | finds songs, runs the models, caches results, lays out charts |
| `audio.py` | loads audio: libsndfile first, PyAV (bundled ffmpeg) for m4a/aac/wma |
| `progress.py` | terminal progress line and the event feed the window listens to |
| `devices.py` | finds plugged-in Rockbox players |
| `plugin_install.py` | picks and installs the right `.rock` from the latest release |
| `web/` | the local web window (stdlib `http.server`, plain HTML/CSS/JS) |

The window's look is the [lawrencepearce.au](https://lawrencepearce.au) design:
`web/static/brand.css` is copied from the site and should be kept in step with it.

After changing dependencies, run `uv lock` and commit `uv.lock`. CI checks
it's up to date, and the installers install exactly what it lists.

## The plugin

You need a Rockbox source tree and the ARM cross-compiler for the **same**
Rockbox version (4.0 uses gcc 4.9.4, current daily builds gcc 9.5). Build the
toolchain once with Rockbox's own script:

```sh
git clone https://github.com/Rockbox/rockbox.git
cd rockbox && git checkout v4.0-final        # or the DAILY_REF in plugin/rockbox-refs.env
sudo tools/rockboxdev.sh --target=a          # installs arm-elf-eabi-gcc to /usr/local
```

Then, from this repo:

```sh
plugin/build.sh stable ipod4g     # dist/chord_player-ipod4g-rockbox-4.0.rock
plugin/build.sh daily ipod4g      # also dist/rockbox-ipod4g-chordglyph-<sha>.zip
```

`build.sh` fetches the pinned Rockbox commit into `.rockbox-src/`, adds the
plugin with `plugin/integrate.sh`, and builds. To work in your own Rockbox
checkout instead, run `plugin/integrate.sh /path/to/rockbox` once, and build
there as usual. The simulator (`tools/configure --type=s`) is handy for
testing without a player.

### One source, two plugin APIs

Rockbox plugins are tied to the plugin API version (`PLUGIN_API_VERSION` in
`apps/plugin.h`). `chord_player.c` has a small compatibility block at the top
for API changes between 4.0 (273) and current daily builds. When a new
upstream change breaks the build, add a shim there, gated on the API version
the change arrived in.

## Releases

1. Update `CHANGELOG.md` and the version in `generator/pyproject.toml` and
   `generator/src/chordglyph/__init__.py`.
2. Tag and push: `git tag v0.2.0 && git push origin v0.2.0`.
3. `release.yml` builds every plugin, runs the tests, and publishes a GitHub
   Release with the `.rock` files, daily zips, `SHA256SUMS` and the
   `ChordGlyph-vX.Y.Z.zip` installer bundle.

Release asset names are relied on by `plugin_install.py`. Don't rename them
without updating it.

`bump-daily.yml` tries the newest Rockbox commit monthly and opens a PR
moving `DAILY_REF` if the plugin still builds.
