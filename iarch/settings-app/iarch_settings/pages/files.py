# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Files & Folders controls. Writes go through the bounded Thunar service."""
from __future__ import annotations
from typing import Any
from . import page as registry_page
from ..services import livewall as livewall_service
from .plan import Context, Group, PagePlan, Row

PAGE_ID = "files"

def wallpaper_library_choices():
    return livewall_service.library_choices()

def optimize_wallpaper(image_id: str) -> str:
    return livewall_service.optimize_library_image(image_id)

def wallpaper_schedule_choices():
    return livewall_service.schedule_choices()

def wallpaper_slideshow_choices():
    return livewall_service.slideshow_choices()

def enable_wallpaper_slideshow(name: str) -> str:
    return livewall_service.enable_slideshow(name)

def apply_wallpaper_schedule(name: str) -> str:
    return livewall_service.apply_schedule(name)

def enable_wallpaper_schedule(name: str) -> str:
    return livewall_service.enable_schedule(name)

def disable_wallpaper_schedule() -> str:
    return livewall_service.disable_schedule()

def livewall_status() -> str:
    return livewall_service.status()

def livewall_image_choices():
    return livewall_service.image_choices()

def apply_livewall(image_id: str) -> str:
    return livewall_service.apply_image(image_id)

def restore_livewall() -> str:
    return livewall_service.restore()

def build(context: Context) -> PagePlan:
    spec = registry_page(PAGE_ID)
    group = Group(
        "Files & Folders",
        Row("state", "Preset preview", source="look_apps.thunar_preset_preview",
            icon="folder-open-symbolic", subtitle="Four palette and density presets are available below"),
        Row("flow", "Apply appearance preset", tiles_source="look_apps.thunar_presets",
            action="look_apps.apply_thunar_preset", icon="view-grid-symbolic",
            subtitle="Preview by label; applies a Thunar-scoped GTK3 stylesheet with safe merge and Undo"),
        Row("button", "Undo appearance preset", action="look_apps.undo_thunar_preset",
            icon="edit-undo-symbolic", subtitle="Refuses if the managed stylesheet changed after apply"),
        Row("combo", "Hidden files", source="look_apps.thunar_hidden_enabled",
            action="look_apps.set_thunar_hidden", choices=((False, "Hide"), (True, "Show")),
            icon="view-reveal-symbolic", subtitle="Reads and updates Thunar's existing show-hidden preference"),
        Row("button", "Undo hidden-files change", action="look_apps.undo_thunar_hidden",
            icon="edit-undo-symbolic"),
        Row("state", "Hidden-files capability", source="look_apps.thunar_hidden_status",
            icon="dialog-information-symbolic"),
        Row("button", "Add standard folder bookmarks", action="look_apps.add_thunar_bookmarks",
            icon="folder-open-symbolic", subtitle="Merge Home, Downloads and Desktop without replacing other bookmarks"),
        Row("button", "Remove iArch folder bookmarks", action="look_apps.remove_thunar_bookmarks",
            icon="edit-clear-symbolic", subtitle="Remove only exact managed folder URI lines",
            risky=True, confirm="Remove iArch folder bookmarks?",
            confirm_body="Only exact Home, Downloads and Desktop entries added by this helper are removed; all other bookmark entries remain unchanged."),
        Row("state", "Optional thumbnailers", source="look_apps.thunar_thumbnailer_status",
            icon="settings-symbolic", subtitle="Presence-only detection; nothing is installed or launched"),
        Row("state", "Custom actions file", source="look_apps.thunar_action_file_status",
            icon="settings-symbolic", subtitle="XML is checked before change; malformed files are preserved"),
        Row("button", "Add managed default-app action", action="look_apps.add_thunar_action",
            icon="document-open-symbolic", subtitle="Adds only iArch's fixed action ID and preserves unrelated XML"),
        Row("button", "Remove managed default-app action", action="look_apps.remove_thunar_action",
            icon="edit-clear-symbolic", subtitle="Removes only iArch's exact unique ID",
            risky=True, confirm="Remove managed file action?",
            confirm_body="Only the action with iArch's fixed unique ID is removed; all other actions remain in the XML file."),
        Row("button", "Add managed Ctrl+Alt+O shortcut", action="look_apps.add_thunar_accelerator",
            icon="input-keyboard-symbolic", subtitle="Refuses the write if the key is already assigned"),
        Row("button", "Remove managed shortcut", action="look_apps.remove_thunar_accelerator",
            icon="edit-clear-symbolic", subtitle="Removes only the managed action path"),
        description="Changes use existing files only, preserve unrelated user data, and skip unavailable tools.",
        icon="folder-open-symbolic")
    wallpaper = Group(
        "Wallpaper library",
        Row("flow", "Optimize an imported wallpaper", tiles_source="files.wallpaper_library_choices",
            action="files.optimize_wallpaper", icon="folder-pictures-symbolic",
            subtitle="Creates a bounded WebP derivative; preserves the imported original"),
        description="Import remains available through the iArch wallpaper CLI; this page operates on verified library IDs.",
        icon="folder-pictures-symbolic")
    live = Group(
        "Live wallpaper",
        Row("state", "Backend capability", source="files.livewall_status",
            icon="dialog-information-symbolic", subtitle="Uses installed help to verify commands before any wallpaper mutation"),
        Row("flow", "Apply verified library image", tiles_source="files.livewall_image_choices",
            action="files.apply_livewall", icon="view-grid-symbolic",
            subtitle="Requires an already-running supported daemon; iArch will not install or start one"),
        Row("flow", "Apply current time-of-day schedule", tiles_source="files.wallpaper_schedule_choices",
            action="files.apply_wallpaper_schedule", icon="chronometer-symbolic",
            subtitle="Manually resolves local time and applies via the guarded client"),
        Row("flow", "Enable automatic time-of-day schedule", tiles_source="files.wallpaper_schedule_choices",
            action="files.enable_wallpaper_schedule", icon="chronometer-symbolic",
            subtitle="Creates an iArch-owned user timer; checks once per minute; no daemon is started"),
        Row("flow", "Enable automatic wallpaper slideshow", tiles_source="files.wallpaper_slideshow_choices",
            action="files.enable_wallpaper_slideshow", icon="view-grid-symbolic",
            subtitle="Cycles verified local images at the saved interval through the guarded adapter"),
        Row("button", "Disable automatic wallpaper schedule", action="files.disable_wallpaper_schedule",
            icon="edit-undo-symbolic", subtitle="Removes only the iArch-owned user timer and leaves wallpaper daemons untouched"),
        Row("button", "Restore cached live wallpaper", action="files.restore_livewall",
            icon="edit-undo-symbolic", subtitle="Runs only when installed help confirms restore support"),
        description="Capability-gated adapter; unsupported commands fail closed.",
        icon="view-grid-symbolic")
    return PagePlan(spec.id, spec.label, group, wallpaper, live, icon=spec.icon,
                    description=spec.description, keywords=spec.keywords)
