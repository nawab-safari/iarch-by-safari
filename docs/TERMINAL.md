# Premium Kitty terminal configuration

Kitty customizations deploy through `iarch-look` as numbered files under `~/.config/kitty/iarch/`. The engine only updates a marked include block in `kitty.conf`; existing user lines and the existing minima/theme includes are retained. `iarch-look apply kitty --dry-run` previews, `iarch-look apply kitty` applies, and `iarch-look revert kitty` restores the managed include block. Kitty configuration changes generally affect new windows or a subsequent config reload.

The Terminal Settings group is currently located in **Apps and Terminals**. It writes typed settings and provides Apply, preview, key map, reset and undo. Color updates can be live via `scripts/iarch-kitty-remote.sh recolor ~/.config/kitty/iarch/colors.conf` when the active kitty has exposed its configured private socket. Font size and opacity use the same restricted helper; it rejects non-allowlisted operations and sockets outside a private `XDG_RUNTIME_DIR`.

The template version floor is kitty 0.51.1, and emitted option names are checked against the pinned `data/design/kitty-options.json` record. Kitty options were read from the v0.51.1 source, not guessed. If kitty is absent or too old, the managed engine safely skips it and reports why. No package is installed.

## Keys

The key map uses kitty's default `kitty_mod` (Ctrl+Shift). `Ctrl+Shift+H/P/L` enters URL/path/path-with-line hints; `Ctrl+Shift+Alt+H/W` selects hash/word hints; `Ctrl+Shift+G` opens the last shell command output; `Ctrl+Shift+O/U/E` selects stack/tall/splits; arrows navigate panes; C/V copy/paste. `scripts/check-kitty-keybinds.py` compares these chords with the compositor key record. Generic development and monitor session files are deployed under `iarch/sessions/`. The compositor's `SUPER+CTRL+J` binding invokes `iarch-kitty-dropdown`: it starts one Kitty window with a dedicated class, moves that window to the named special workspace, and then toggles it; later presses reuse the same window. This is implemented with fixed argv calls and needs a live Hyprland/Kitty check before claiming runtime behavior. Kitty's scrollback pager wrapper selects an already installed `bat` or `less` and launches it with an argv list; if neither exists it returns a clear error. `scripts/iarch-kitty-icat.sh IMAGE...` uses the pre-existing Kitty image kitten without shell interpolation.

## Caveats

Kitty's socket is local-only and remote control is not enabled over TCP. The wrapper insists on an owner-only filesystem socket, but socket mode created by the installed kitty build must be confirmed live. The Terminal opacity slider currently controls Kitty opacity; the compositor continues using its existing shared glass/per-app opacity rule and is not yet synchronized from this slider. Foot output was not added because its include semantics could not be verified from an authoritative source in this environment. See `docs/UNVERIFIED.md`.
