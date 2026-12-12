# chord_player (Rockbox plugin)

Shows a `.chord` chart in time with the playing song. Derived from Rockbox's
`lrcplayer` plugin.

| File | Purpose |
|---|---|
| `chord_player.c` | The plugin. Builds against Rockbox 4.0 and current daily builds |
| `integrate.sh` | Adds the plugin to a Rockbox source tree (SOURCES, CATEGORIES, viewers.config) |
| `build.sh` | Builds the plugin for one target, as CI does |
| `rockbox-refs.env` | The Rockbox versions releases are built against |
| `targets.txt` | The models CI builds for |

Users: see [install-plugin-manually.md](../docs/install-plugin-manually.md).
Developers: see [building.md](../docs/building.md#the-plugin).
