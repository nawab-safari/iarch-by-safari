# iarch/settings-app — the glass settings application

A GTK4 + libadwaita application (`dev.safari.iarch`) that edits
`~/.config/iarch/settings.json`, renders the About → Open-source licenses page from
`data/licenses.json`, and calls the generators in `iarch/lib/`.

## Two layers, one reason

Every page is a **plan** and a **rendering**. The plan
(`iarch_settings/pages/*.py`) is data: rows, their kinds, the record or function each one
reads, the bounds it is drawn with. The rendering (`iarch_settings/widgets/`) is widgets.
Only the rendering needs GTK, so a machine with no display can still build every page and
check it — which is what `tests/test_settings_pages.py` and its neighbours do, including
that every icon the plans name is one `data/design/adwaita.json` verified. The Apps and
Terminals page is another record-driven plan: its seven per-app switches are schema-backed,
actions are allowlisted services, and unverified adapters report a safe skip rather than
writing guessed configuration.

Nothing in a plan runs a command to read a value, and no page writes a file directly. A
row names a function in `iarch_settings/services/`, and the service decides *how*: through
`iarch-keybinds` for a rebind, through a generator in `iarch/lib/` for a setting, through
`runner.py` for anything that is a program.

## The Shortcuts page

It was read-only for a whole part, and the reason was good: the session reads a Lua file
generated from `data/keybinds.default.json`, so an edit is a change to the record, and
choosing a key means choosing one that is not taken. That second half is the collision
check `iarch-keybinds` already makes, so the page calls the tool rather than writing a
second checker that would disagree with it the day one of them was fixed.

What that buys: a refusal on this page is the tool's refusal, quoted — *"conflict:
applications.file-manager: already bound by 'applications.terminal'"* — and nothing was
written, because the tool validated the whole map before touching a file. What it does not
buy: recording a combination by pressing it. That needs a live session and is `KB-16` in
`docs/UNVERIFIED.md`.

The shipped record is never the target of an edit. A change is a difference kept in
`~/.config/iarch/keybinds.json`, the previous version of every file it overwrote is in
`~/.local/state/iarch/backups/`, and *Back to what ships* drops one binding's difference.

Until the application is installed, the same settings remain editable by hand in
`~/.config/iarch/settings.json`; the repository defaults in `data/` apply.

## GTK runtime and troubleshooting

The application needs the distribution's GTK stack and PyGObject bindings. These are native
system packages, not a portable pip wheel: the bindings must match the machine's GLib/GTK
libraries and introspection typelibs. The Arch and Fedora installers include `python-gobject`
/ `python3-gobject`, `gtk4` and `libadwaita` in their core package sets. For a manual install:

```sh
# Arch
sudo pacman -S python-gobject gtk4 libadwaita
# Fedora
sudo dnf install python3-gobject gtk4 libadwaita
```

Run `scripts/iarch-settings.sh --describe` to check the GTK/PyGObject runtime before opening
the window. If an action or a machine-backed reader raises after the window is open, the
Settings renderer logs the traceback and reports a readable toast rather than letting the
exception escape the GTK callback. This guard does not replace testing the reported action
on the live desktop; GTK dialogs, compositor IPC and external tools still need their normal
runtime capabilities.
