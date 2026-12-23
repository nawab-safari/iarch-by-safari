# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Apps and Terminals: status and reversible per-app look controls."""
from __future__ import annotations

from typing import Any, List

from . import page as registry_page
from .plan import Context, Group, PagePlan, Row

PAGE_ID = "apps"
APP_IDS = ("fish", "prompt", "kitty", "thunar", "bar", "dock", "wallpaper")
APP_LABELS = {"fish": "fish", "prompt": "Prompt", "kitty": "kitty",
              "thunar": "Thunar", "bar": "Bar", "dock": "Dock",
              "wallpaper": "Wallpaper"}


def groups() -> List[Group]:
    """One accessible card per app, with a switch, status and three actions."""
    output = []
    for app in APP_IDS:
        title = APP_LABELS[app]
        icon = "settings-symbolic"
        output.append(Group(
            title,
            Row("switch", f"Enable {title} look", setting=f"look_apps.{app}", icon=icon,
                subtitle="Skip safely when the app is not installed"),
            Row("state", "Status", source=f"look_apps.status_{app}", icon=icon,
                subtitle="Installed and managed state; user edits are reported as drift"),
            Row("button", "Preview", action=f"look_apps.preview_{app}", icon=icon,
                subtitle="Show the proposed output without writing it"),
            Row("button", "Open config folder", action=f"look_apps.open_folder_{app}", icon=icon,
                subtitle="Open the app's config directory if a file opener is available"),
            Row("button", "Revert", action=f"look_apps.revert_{app}", icon="settings-symbolic",
                subtitle="Restore the previous bytes from iArch's backup",
                risky=True, confirm=f"Revert {title} customization?",
                confirm_body="The current managed file will be replaced by its last backup. User text outside the managed section is preserved."),
            description="A verified adapter applies the shared palette; unavailable apps are skipped and never installed.",
            icon=icon,
        ))
    output.append(Group(
        "Files — Thunar",
        Row("flow", "Apply a Files preset", tiles_source="look_apps.thunar_presets",
            action="look_apps.apply_thunar_preset", icon="folder-open-symbolic",
            subtitle="Thunar-scoped GTK3 colors and density; user CSS outside the managed section is preserved"),
        Row("button", "Undo Files preset", action="look_apps.undo_thunar_preset",
            icon="edit-undo-symbolic", subtitle="Restore the prior GTK stylesheet if it has not changed since apply"),
        Row("combo", "Hidden files", source="look_apps.thunar_hidden_enabled",
            action="look_apps.set_thunar_hidden", choices=((False, "Hide"), (True, "Show")),
            icon="view-reveal-symbolic", subtitle="Reads and updates Thunar's existing show-hidden preference"),
        Row("button", "Undo hidden-files change", action="look_apps.undo_thunar_hidden",
            icon="edit-undo-symbolic"),
        Row("state", "Hidden-files capability", source="look_apps.thunar_hidden_status",
            icon="dialog-information-symbolic"),
        Row("button", "Add standard folder bookmarks", action="look_apps.add_thunar_bookmarks",
            icon="folder-open-symbolic", subtitle="Merge existing Home, Downloads and Desktop folders without replacing your bookmarks"),
        Row("state", "Optional thumbnailers", source="look_apps.thunar_thumbnailer_status",
            icon="settings-symbolic", subtitle="Detection only; no optional tool is installed or launched"),
        Row("state", "Custom actions file", source="look_apps.thunar_action_file_status",
            icon="settings-symbolic", subtitle="Read-only XML status; malformed files are preserved"),
        Row("button", "Remove iArch folder bookmarks", action="look_apps.remove_thunar_bookmarks",
            icon="edit-clear-symbolic", subtitle="Remove only exact standard-folder entries added by this helper",
            risky=True, confirm="Remove iArch folder bookmarks?", confirm_body="Only exact Home, Downloads and Desktop entries added by this helper are removed; all other bookmark entries remain unchanged."),
        description="Four schema-backed presets. Thunar itself must already be installed; restart it to load GTK CSS.",
        icon="folder-open-symbolic"))
    output.append(Group(
        "Shell Settings",
        Row("switch", "Enable shell extras", setting="shell.enabled", icon="utilities-terminal-symbolic",
            subtitle="Install numbered fish include files without replacing config.fish"),
        Row("switch", "Abbreviations", setting="shell.abbreviations", icon="utilities-terminal-symbolic"),
        Row("switch", "User key bindings", setting="shell.key_bindings", icon="input-keyboard-symbolic"),
        Row("switch", "Vi editing mode", setting="shell.vi_mode", icon="input-keyboard-symbolic",
            subtitle="Use fish's documented vi key binding mode in new shells"),
        Row("switch", "Safe helper functions", setting="shell.safe_functions", icon="utilities-terminal-symbolic"),
        Row("switch", "Use zoxide when installed", setting="shell.zoxide", icon="folder-open-symbolic",
            subtitle="Opt in to its documented fish hook; no install or network access"),
        Row("switch", "Use Atuin when installed", setting="shell.atuin", icon="utilities-terminal-symbolic",
            subtitle="Opt in to local shell history integration; synchronization is not enabled by iArch"),
        Row("switch", "Use direnv when installed", setting="shell.direnv", icon="folder-open-symbolic",
            subtitle="Opt in to its fish hook for environment loading"),
        Row("switch", "Long command notifications", setting="shell.long_command_notifications", icon="dialog-information-symbolic",
            subtitle="Off by default; uses notify-send only after a long command if already installed"),
        Row("scale", "Long command threshold (seconds)", setting="shell.long_command_seconds", minimum=1, maximum=3600, step=1,
            icon="settings-symbolic"),
        Row("combo", "Greeting", setting="shell.greeting", choices=(("quiet", "Quiet"), ("fast", "Fast")), icon="user-info-symbolic"),
        Row("scale", "Greeting prompt count", setting="shell.greeting_prompts", minimum=1, maximum=20, step=1,
            icon="user-info-symbolic", subtitle="Stop the short themed greeting after this many prompts"),
        Row("combo", "Prompt sample", setting="shell.prompt_preset", choices=(("classic", "Pill"), ("git-aware", "Powerline"), ("minimal", "Minimal"), ("informative", "Two-line Pro"), ("compact-icons", "Compact Icons"), ("pure-fish", "Pure Fish fallback")), icon="utilities-terminal-symbolic"),
        Row("button", "Preview prompt samples", action="look_apps.shell_samples", icon="utilities-terminal-symbolic",
            subtitle="Render five data-driven presets with an ASCII fallback"),
        Row("button", "Reset shell preferences", action="look_apps.reset_shell", icon="settings-symbolic",
            subtitle="Restore schema defaults; preserve all shell files", risky=True,
            confirm="Reset shell preferences?", confirm_body="Shell setting values return to their defaults. Your shell config files are not replaced."),
        Row("button", "Undo last shell apply", action="look_apps.undo_shell", icon="settings-symbolic",
            subtitle="Restore journaled fish files within the ten-minute undo window", risky=True,
            confirm="Undo the last shell apply?", confirm_body="The most recent managed apply will be rolled back."),
        description="Conservative shell settings. Prompt choices are samples; no user prompt config is overwritten.",
        icon="utilities-terminal-symbolic"))
    output.append(Group(
        "Terminal Settings",
        Row("combo", "Terminal visual preset", setting="terminal.style_preset", choices=(("theme", "Match active theme"), ("custom", "Custom")), icon="utilities-terminal-symbolic",
            subtitle="Theme mode uses per-theme opacity, padding, tab and cursor values"),
        Row("entry", "Monospace font family", setting="terminal.font_family", icon="utilities-terminal-symbolic"),
        Row("scale", "Font size", setting="terminal.font_size", minimum=7, maximum=36, step=0.5, unit="pt", icon="utilities-terminal-symbolic"),
        Row("switch", "Ligatures", setting="terminal.ligatures", icon="utilities-terminal-symbolic"),
        Row("combo", "Window padding", setting="terminal.padding", choices=(("tight", "Tight"), ("comfortable", "Comfortable"), ("airy", "Airy")), icon="settings-symbolic"),
        Row("scale", "Window opacity", setting="terminal.opacity", minimum=0.2, maximum=1, step=0.01, icon="settings-symbolic",
            subtitle="Kitty background opacity; compositor opacity currently follows the shared glass rule"),
        Row("switch", "Dynamic opacity keys", setting="terminal.dynamic_opacity", icon="settings-symbolic"),
        Row("combo", "Tab style", setting="terminal.tab_style", choices=(("fade", "Fade"), ("powerline", "Powerline"), ("separator", "Separator"), ("slant", "Slant")), icon="utilities-terminal-symbolic"),
        Row("combo", "Tab bar position", setting="terminal.tab_position", choices=(("top", "Top"), ("bottom", "Bottom")), icon="utilities-terminal-symbolic"),
        Row("switch", "Show tab numbers", setting="terminal.tab_numbers", icon="utilities-terminal-symbolic"),
        Row("combo", "Cursor shape", setting="terminal.cursor_shape", choices=(("beam", "Beam"), ("block", "Block"), ("underline", "Underline")), icon="utilities-terminal-symbolic"),
        Row("switch", "Cursor blink", setting="terminal.cursor_blink", icon="utilities-terminal-symbolic"),
        Row("switch", "Cursor trail", setting="terminal.cursor_trail", icon="utilities-terminal-symbolic"),
        Row("spin", "Scrollback lines", setting="terminal.scrollback_lines", minimum=1000, maximum=1000000, step=1000, icon="utilities-terminal-symbolic"),
        Row("switch", "Shell integration", setting="terminal.shell_integration", icon="utilities-terminal-symbolic"),
        Row("switch", "Copy on select", setting="terminal.copy_on_select", icon="edit-copy-symbolic"),
        Row("switch", "Confirm risky paste", setting="terminal.paste_confirm", icon="dialog-warning-symbolic"),
        Row("combo", "Window layout", setting="terminal.layout", choices=(("splits", "Splits"), ("stack", "Stack"), ("tall", "Tall")), icon="view-grid-symbolic"),
        Row("switch", "Restricted Unix remote control", setting="terminal.remote_control", icon="settings-symbolic",
            subtitle="Local socket only; no TCP listener"),
        Row("button", "Apply terminal changes", action="look_apps.apply_kitty", icon="utilities-terminal-symbolic",
            subtitle="Write backed-up include files and attempt live updates over the private Unix socket"),
        Row("button", "Preview terminal sample", action="look_apps.terminal_preview", icon="utilities-terminal-symbolic"),
        Row("button", "View generated key bindings", action="look_apps.kitty_keymap", icon="input-keyboard-symbolic"),
        Row("button", "Reset terminal preferences", action="look_apps.reset_terminal", icon="settings-symbolic",
            risky=True, confirm="Reset terminal preferences?", confirm_body="Terminal settings return to defaults; kitty.conf is preserved."),
        Row("button", "Undo last kitty apply", action="look_apps.undo_kitty", icon="settings-symbolic",
            risky=True, confirm="Undo the last kitty apply?", confirm_body="Restore journaled kitty files within the ten-minute undo window."),
        description="Kitty config is emitted as separate included files. Changes take effect in new or reloaded windows.",
        icon="utilities-terminal-symbolic"))
    return output


def build(context: Context) -> PagePlan:
    """Build the plan from the fixed app catalog and look switch record."""
    spec = registry_page(PAGE_ID)
    groups_list = groups()
    return PagePlan(spec.id, spec.label, *groups_list, icon=spec.icon,
                    description=spec.description, keywords=spec.keywords)
