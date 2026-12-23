# Kitty managed templates

These inputs produce the dedicated `~/.config/kitty/iarch/` files and the one marked include in the existing kitty.conf. Do not write directly to a home directory from this folder; `data/templates/kitty/manifest.json` is deployed by the transactional look engine. Options are checked against `data/design/kitty-options.json` pinned to kitty v0.51.1.
