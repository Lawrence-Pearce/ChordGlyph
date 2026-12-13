# Contributing

Bug reports, chart-quality examples and fixes are all welcome.

- **Bugs:** open an issue with your OS, player model, Rockbox version
  (**System › Rockbox Info**) and what happened. For app problems, the
  text window's output helps.
- **Before writing code for an issue,** leave a comment on it with your
  plan to fix it: what you'll change, and how you'll test it. Wait until
  the issue is assigned to you, then link it in your pull request's
  description (`Fixes #123`). Pull requests that don't fix an issue
  assigned to their author are closed automatically. This is because a
  number of bot accounts have been opening pull requests here within
  minutes of an issue going up. *Good first issue* tickets are kept for
  people getting started with open source.
- **Code:** see [docs/building.md](docs/building.md) for setup. Keep pull
  requests focused, run `uv run pytest` and `uvx ruff check src tests` in
  `generator/`, and build the plugin for at least one target if you touch it.
- **Never commit music**, not even short clips, unless it's openly licensed
  (CC0 / public domain), and say where it came from.

<!--
Triage: open pull requests are sorted by a script that reads the first line
of the description. Start the description with "Area:" and the part of the
project the change touches (generator, app, plugin, installer or docs), for
example "Area: generator", then a blank line, then the description itself.
-->

By contributing you agree your work is licensed under GPL-2.0-or-later,
like the rest of the project.
