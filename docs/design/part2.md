# Part 2 — Shell customization design

Fish extras are separate numbered files deployed through Part 1's transactional look engine; the user's `config.fish` and Starship TOML are never overwritten. Settings are schema-backed; no software is installed. Bash is minimal and zsh is untouched. Prompt presets are data and preview-only until a user explicitly applies an adapter. The five visual variants are Pill, Powerline, Minimal, Two-line Pro and Compact Icons; Pure Fish is a separate fallback. Sample renderers expose an ASCII formatting mode without touching the user's Starship file.

The Shell group is presented in Apps and Terminals: the master switch, abbreviations, user key bindings, safe helpers, notification opt-in/threshold, greeting and prompt sample. Defaults keep notifications and greeting quiet. Fish startup performs no network access or external command discovery loops. Optional notifier behavior is not implemented because its availability/semantics were not verified.

Controls use the existing plan renderer, labels and icons, keyboard-operable standard widgets, explicit prompt choice names and no motion-dependent signals. Nerd Font and ASCII sample modes are available. Right/transient prompt remain sample-only, not enabled at startup.

Apply and undo remain journaled and backed up. `--no-shell-extras` omits optional numbered fish files while retaining the fish look adapter. Fish syntax and live startup time must be checked on a target with fish; absent shell tools are skipped, never installed.
