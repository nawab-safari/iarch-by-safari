# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The redesigned window's own pieces: header, badges, rows, hero, tiles, strip, states.

:mod:`iarch_settings.widgets` turns a plan's *rows* into the widgets a preferences page
is made of. This module draws the things a page of rows cannot express, and it is a
separate module for one reason: every one of them is a *decision* as well as a widget.
A badge's gradient comes from a category, a tile's press is an action, an empty state's
sentence depends on why the page has nothing to draw -- and all of those are testable on
a machine with no toolkit, which is every machine this repository's tests run on.

**The tokens are read, never typed.** A size, a radius, a duration or a colour in here
comes out of :mod:`iarch_settings.services.design`, which reads
``data/design/ui-tokens.json``. So the sheet (``glass.css``, rendered from the same
record) and the Python agree by construction rather than by review, and a token changed
in one place is changed in both.

**Two halves, and the seam is deliberate.** The ``*_classes``, ``*_text``, ``badge_tint``
and ``empty_state`` functions answer strings and tuples and are called by tests directly.
The ``*_widget`` methods build GTK objects and are never called without a display. A
behaviour that could be written into either half goes in the first one.

**Why the header is a widget and not a title bar.** A page's own title in an
``Adw.HeaderBar`` is one 15 px label in a 50 px strip. The brief wants the page's icon,
its title, its subtitle and its actions at a size that reads as the top of a document, so
the header is the first thing inside the scrolling page: an icon badge at the header size,
a ``title`` on the type scale, the plan's description under it and its header actions on
the trailing edge. The bar above it keeps the window and navigation controls.
"""
from __future__ import annotations

import re
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..gtkenv import Adw, Gdk, GLib, Gtk, Pango
from ..services import design
from ..services.design import EMPTY_STATES as EMPTY_KINDS

__all__ = (
    "Surface", "HEADER_CLASS", "ROW_CLASS", "ROW_TITLE_CLASS", "BADGE_CLASS",
    "BADGE_TINT_PROPERTY", "header_classes", "badge_classes", "row_classes",
    "badge_tint", "badge_css", "strip_pills", "empty_state", "state_classes",
    "tile_classes", "motion_ms", "reduce_motion", "PILL_SEPARATOR",
    "BAR_PREVIEW_CLASS", "BAR_ZONE_CLASS", "BAR_WIDGET_CLASS", "bar_preview_plan",
    "GALLERY_STATES", "gallery_entries",
)

#: The bar preview's classes, and the gallery's states.
BAR_PREVIEW_CLASS = "iarch-bar-preview"
BAR_ZONE_CLASS = "iarch-bar-zone"
BAR_WIDGET_CLASS = "iarch-bar-widget"

#: Every state a widget row can be drawn in, in the order a gallery shows them. The brief's
#: task 8 asks for "every widget in every state"; this tuple is what "every state" means here,
#: and :func:`gallery_entries` is built from it so the gallery cannot fall behind it.
GALLERY_STATES: Tuple[Tuple[str, str, str, str], ...] = (
    ("empty", "Nothing to show", "inbox-symbolic",
     "A page with nothing to draw says why, and offers the way out"),
    ("error", "Something failed", "dialog-error-symbolic",
     "The reason, the command, and what to try"),
    ("busy", "In progress", "view-refresh-symbolic",
     "A write the shell has not answered for yet"),
    ("denied", "Not available here", "dialog-password-symbolic",
     "A control the record does not offer on this machine"),
    ("readonly", "Set elsewhere", "object-locked-symbolic",
     "A value another page or the desktop owns"),
    ("warning", "Works, with a caveat", "dialog-warning-symbolic",
     "Present, and flagged rather than hidden"),
    ("placeholder", "Still reading", "content-loading-symbolic",
     "A row whose reader has not answered yet: a placeholder, not a zero"),
    ("normal", "A row at rest", "object-select-symbolic",
     "The ordinary case: an icon, a title, a subtitle, a control"),
)

#: The classes the sheet defines for these pieces. Named here so a typo is one import
#: away from failing the class-list test rather than one selector away from no styling.
HEADER_CLASS = "iarch-page-header"
ROW_CLASS = "iarch-row"
ROW_TITLE_CLASS = "iarch-row-title"
BADGE_CLASS = "iarch-icon-badge"

#: The CSS name the badge's two gradient stops are set through. GTK reads a custom CSS
#: property off a widget's style context, and ``alpha()`` cannot be applied to a colour a
#: stylesheet has never seen -- so the tint is written as a property and the block that
#: uses it is added by the widget that set it (see :func:`badge_css`).
BADGE_TINT_PROPERTY = "-iarch-badge-tint"

#: What separates the pills of a status strip, as text. A middle dot rather than a pipe:
#: the strip is read as one line, and a pipe reads as markup.
PILL_SEPARATOR = "  ·  "


# ------------------------------------------------------------------- the classes


def header_classes(extra: Sequence[str] = ()) -> Tuple[str, ...]:
    """The style classes a page header carries."""
    return tuple(dict.fromkeys((HEADER_CLASS, *extra)))


def badge_classes(category: str = "", extra: Sequence[str] = ()) -> Tuple[str, ...]:
    """The classes of an icon badge, including the category that tints it.

    The category class (``iarch-badge-warm``) names the visual *family*; the two stops
    are still read from the record by :func:`badge_tint`, because a stylesheet cannot
    interpolate a colour that a settings file chose.
    """
    found = [BADGE_CLASS]
    name = str(category or "").strip()
    if name:
        found.append(f"iarch-badge-{name}")
    found.extend(str(item) for item in extra if str(item).strip())
    return tuple(dict.fromkeys(found))


def row_classes(kind: str = "", extra: Sequence[str] = ()) -> Tuple[str, ...]:
    """The classes of a redesigned row: the row itself and the kind it draws."""
    found = [ROW_CLASS]
    name = str(kind or "").strip()
    if name:
        found.append(f"iarch-row-{name}")
    found.extend(str(item) for item in extra if str(item).strip())
    return tuple(dict.fromkeys(found))


def tile_classes(checked: bool = False, extra: Sequence[str] = ()) -> Tuple[str, ...]:
    """The classes of a quick-action or gallery tile."""
    found = ["iarch-quick-tile"]
    if checked:
        found.append("checked")
    found.extend(str(item) for item in extra if str(item).strip())
    return tuple(dict.fromkeys(found))


def state_classes(kind: str) -> Tuple[str, ...]:
    """The classes of an empty or error state, by the kind it is."""
    design.empty_state(str(kind))  # refuses a kind the record does not list
    return ("iarch-empty-state", f"iarch-empty-{kind}")


def motion_ms(name: str) -> int:
    """One motion duration, from the record. Zero when the record has no such name."""
    try:
        return design.motion_ms(name)
    except design.DesignError:
        return 0


def reduce_motion(context: Any = None, env: Optional[Dict[str, str]] = None) -> bool:
    """Whether motion should be suppressed, reading both switches.

    ``animation.reduce_motion`` in this project's settings file and the desktop's
    ``gtk-enable-animations``: a person who asked their desktop for no motion gets no
    motion whatever the settings file says, which is the point of reading both. A run
    with neither -- a test, a headless build -- answers ``False``, because a machine with
    no opinion has not asked for less motion.
    """
    wanted = False
    if context is not None:
        try:
            wanted = bool(context.value("animation.reduce_motion"))
        except Exception:  # noqa: BLE001 - an unreadable document is not a request
            wanted = False
    if wanted:
        return True
    try:
        from .. import paths  # noqa: PLC0415 - only when asked
        from ..services import gtk_settings  # noqa: PLC0415
        from .window import animations_disabled  # noqa: PLC0415 - the window owns it

        return bool(animations_disabled(gtk_settings.read(paths.config_dir(env))))
    except Exception:  # noqa: BLE001 - one of the two readings is enough
        return False


# -------------------------------------------------------------------- the badge


def badge_tint(category: str) -> Tuple[str, str]:
    """The two gradient stops behind a row's icon, by category."""
    return design.badge_tint(category)


def badge_css(category: str) -> str:
    """The stylesheet that paints one badge's gradient, or ``""`` for the default.

    The sheet's ``.iarch-icon-badge`` block already draws the accent gradient, so this
    answers nothing for the ``neutral`` category and a two-line provider for every other
    one. It is a provider rather than a rule in ``glass.css`` for the reason
    :data:`iarch_settings.services.design.badge_tint` exists: the stops are a colour the
    *record* holds, and a record can be changed without re-rendering a stylesheet.
    """
    name = str(category or "")
    if not name or name == "neutral":
        return ""
    start, stop = badge_tint(name)
    return (f"{BADGE_CLASS} {{\n"
            f"  background-image: linear-gradient(135deg, {start}, {stop});\n"
            f"}}\n")


# ------------------------------------------------------------------- the strip


def strip_pills(pairs: Iterable[Sequence[Any]]) -> List[Tuple[str, str]]:
    """The pills of a status strip, from ``(label, value)`` pairs.

    A pair whose value is ``None`` is dropped rather than drawn as an empty pill: the
    strip reports what the machine answered, and a pill with no answer is a gap the eye
    reads as a layout fault. The label of a dropped pair is not lost -- the page's own
    state rows still carry it -- so the strip is a summary rather than the only copy.
    """
    pills: List[Tuple[str, str]] = []
    for pair in pairs or ():
        try:
            label, value = pair[0], pair[1]
        except (IndexError, TypeError):
            continue
        if value is None or str(value).strip() == "":
            continue
        pills.append((str(label), str(value)))
    return pills


def strip_text(pairs: Iterable[Sequence[Any]]) -> str:
    """One status strip as a sentence, which is what a test and a tooltip read."""
    return PILL_SEPARATOR.join(f"{label} {value}" for label, value in strip_pills(pairs))


# -------------------------------------------------------------- the empty states


def empty_state(kind: str) -> Dict[str, str]:
    """One empty state's title, body and glyph, from the record."""
    return design.empty_state(kind)


# ------------------------------------------------------------------- the surface


def bar_preview_plan(tokens: Mapping[str, Any]) -> Dict[str, Any]:
    """The bar preview as geometry: a width, a height, a radius and three zones of names.

    ``bar_design.preview_tokens`` answers what the bar *is*; this answers how it *draws*.
    The split is deliberate, and it is the same split the rest of this file makes: the
    service knows the record and the shell, the widget layer knows pixels. Each zone's
    width is proportional to the names it holds -- four characters a widget plus a gap --
    so a bar with one widget is drawn as a bar with one widget rather than as three empty
    thirds, and a zone the shell did not answer for is marked rather than drawn as empty.

    The answer carries no GTK: a test can assert that a preview of five widgets is wider in
    the start zone than a preview of one, which is the property a person sees as "the
    preview matches the bar".
    """
    zones = dict(tokens.get("zones") or {})
    known = set(tokens.get("unknown") or ())
    gaps = 8
    per_widget = 4 * int(tokens.get("height") or 38) // 2
    measured: Dict[str, Dict[str, Any]] = {}
    total = 0
    for zone in ("start", "center", "end"):
        names = [str(name) for name in (zones.get(zone) or ())]
        width = (len(names) * per_widget) + max(0, len(names) - 1) * gaps
        measured[zone] = {"widgets": names, "width": width,
                          "unknown": any(name in known for name in names)}
        total += width
    return {
        "width": int(tokens.get("width") or 640),
        "height": int(tokens.get("height") or 38),
        "radius": int(tokens.get("radius") or 0),
        "opacity": float(tokens.get("opacity") or 0.0),
        "margin": int(tokens.get("margin") or 0),
        "zones": measured,
        "filled": sum(len(entry["widgets"]) for entry in measured.values()),
        "used_width": total,
    }


def gallery_entries() -> List[Dict[str, str]]:
    """The gallery's cards: every state, with the sentence and the glyph each one draws.

    Four of the eight are the design record's own empty states, so their sentences come from
    that table rather than from a second list of words; the other four are row states the
    record does not describe as *empty*, and their sentences are the role :data:`GALLERY_STATES`
    gives them. ``icon`` is the record's for the first four and the state's for the rest.
    """
    found: List[Dict[str, str]] = []
    for kind, title, icon, role in GALLERY_STATES:
        recorded = EMPTY_KINDS.get(kind) or {}
        found.append({"kind": kind, "title": title,
                      "icon": str(recorded.get("icon") or icon),
                      "role": role,
                      "text": str(recorded.get("body") or role)})
    return found


class Surface:
    """The redesigned widgets, as methods on one object.

    :param renderer: the :class:`~iarch_settings.widgets.Renderer` the window is using.
        Every row, value and action goes through it, so this class has no second way to
        read a setting or call an action -- and the sentences it would show land in the
        renderer's ``messages``, which is what a test asserts on.
    :param root: the repository root the design records are read from.
    """

    def __init__(self, renderer: Any, *, root: Optional[Path] = None) -> None:
        self.renderer = renderer
        self.root = root
        #: The providers this object attached. Kept alive for the same reason the
        #: window's list exists: a provider with no Python reference is collected, and a
        #: collected provider stops painting.
        self.providers: List[Any] = []
        self.badges: List[Any] = []
        self._theme_candidate = ""
        self._theme_busy = False

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Surface({len(self.badges)} badges)"

    # -------------------------------------------------------------------- helpers

    def token(self, dotted: str, default: Any = None) -> Any:
        """One design number, with this surface's root."""
        return design.token(dotted, self.root, default)

    def add_classes(self, widget: Any, names: Sequence[str]) -> Any:
        for name in names or ():
            text = str(name or "").strip()
            if text:
                widget.add_css_class(text)
        return widget

    # --------------------------------------------------------------------- header

    def page_header(self, plan: Any) -> Any:
        """The top of a page: badge, title, subtitle and the plan's header actions.

        A :class:`Gtk.Box` rather than an ``Adw.HeaderBar``, and outside the toolbar: the
        bar belongs to the window's own controls and stays across page changes, while this
        header belongs to the page and changes with it. The actions are the plan's
        ``header_actions`` rows, built by the renderer so a page cannot draw a button here
        that is not a row somewhere else.
        """
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=int(self.token("grid.base", 8)))
        self.add_classes(box, header_classes())
        badge = self.icon_badge(str(getattr(plan, "icon", "") or ""), "neutral",
                                size=int(design.token("icon.sizes.header", self.root, 28) or 28))
        box.append(badge)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        title = Gtk.Label.new(str(getattr(plan, "title", "") or ""))
        title.set_xalign(0.0)
        title.set_wrap(True)
        self.add_classes(title, ("title-1", "iarch-page-title"))
        text.append(title)
        subtitle = str(getattr(plan, "description", "") or "").strip()
        if subtitle:
            label = Gtk.Label.new(subtitle)
            label.set_xalign(0.0)
            label.set_wrap(True)
            self.add_classes(label, ("dim-label", "caption"))
            text.append(label)
        box.append(text)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        actions.set_halign(Gtk.Align.END)
        for row in tuple(getattr(plan, "header_actions", ()) or ()):
            built = self.renderer.row_widget(row)
            if built is not None:
                actions.append(built)
        box.append(actions)
        return box

    # ---------------------------------------------------------------------- badge

    def icon_badge(self, icon: str, category: str = "neutral", *, size: Optional[int] = None) -> Any:
        """The rounded square behind a row's icon, with the category's gradient.

        The glyph is looked up through the record's chain (vendored symbol first, the
        Adwaita name it replaces second, ``image-missing`` last), so a name that is in the
        record but not on disk still draws something rather than a hole.
        """
        badge = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        badge.set_valign(Gtk.Align.CENTER)
        self.add_classes(badge, badge_classes(category))
        if size is not None:
            badge.set_size_request(int(size), int(size))
        chain = design.icon_chain(icon, self.root) if str(icon or "").strip() else ()
        if chain:
            image = Gtk.Image.new_from_icon_name(chain[0])
            image.set_pixel_size(int(self.token("icon.badge.icon", 18) or 18))
            badge.append(image)
        css = badge_css(category)
        if css:
            self.attach_css(badge, css)
        self.badges.append(badge)
        return badge

    def attach_css(self, widget: Any, css: str, priority: int = 600) -> Any:
        """Attach one small provider to one widget, keeping it alive here.

        The provider is attached to the widget rather than to the display so that two
        badges of two categories cannot overwrite each other's gradient -- a display-wide
        provider with the same selector would paint the last one attached.
        """
        provider = Gtk.CssProvider()
        try:
            provider.load_from_data(css.encode("utf-8"), -1)
        except TypeError:  # GTK 4.12 and later take the bytes alone
            provider.load_from_data(css.encode("utf-8"))
        context = widget.get_style_context()
        context.add_provider(provider, priority)
        self.providers.append(provider)
        return widget

    # ----------------------------------------------------------------------- rows

    def row_shell(self, row: Any) -> Any:
        """A row's frame: the icon badge, the row itself and its control.

        Returns the ``Gtk.Box`` the caller adds to a card, or ``None`` when the row is not
        visible. The row widget itself is the renderer's -- this only puts a badge beside
        it and, for a tile-shaped row, a compact frame -- so there is exactly one place a
        row is built from a plan.
        """
        if not self.renderer.visible(row):
            return None
        built = self.renderer.row_widget(row)
        if built is None:
            return None
        category = str(getattr(row, "badge", "") or "") or self.category_for(row)
        frame = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.add_classes(frame, row_classes(str(getattr(row, "kind", "") or "")))
        if str(getattr(row, "icon", "") or "").strip():
            frame.append(self.icon_badge(str(row.icon), category))
        built.set_hexpand(True)
        frame.append(built)
        return frame

    def category_for(self, row: Any) -> str:
        """Which badge family a row belongs to, from its kind.

        The common row is ``neutral``, which follows the person's accent. The three that
        keep their own colour are the ones whose colour *means* something: a state row
        reports the machine (``system``), a risky row is a warning (``warm``), and a
        destructive one is a refusal (``danger``).
        """
        kind = str(getattr(row, "kind", "") or "")
        if kind == "state":
            return "system"
        if bool(getattr(row, "risky", False)):
            return "danger"
        if kind == "link":
            return "cool"
        if kind == "button":
            return "success"
        return "neutral"

    # ----------------------------------------------------------------------- hero

    def hero(self, group: Any) -> Any:
        """The page's loudest card: its title, its preview and the facts under it.

        Three parts and no more. The *preview* is the first ``flow`` row's tiles drawn as
        swatches -- that is what a theme preview is -- the *facts* are the first group of
        ``state`` rows, drawn as a status strip, and everything else keeps its ordinary
        row. A hero with no flow row is still a hero: it is then a title and its rows on
        the loudest card, which is what Home is on a machine that reports nothing.
        """
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=int(self.token("grid.base", 8)))
        self.add_classes(card, ("iarch-home-hero",))
        if str(getattr(group, "title", "") or "").strip():
            title = Gtk.Label.new(str(group.title))
            title.set_xalign(0.0)
            self.add_classes(title, ("title-2",))
            card.append(title)
        if str(getattr(group, "description", "") or "").strip():
            body = Gtk.Label.new(str(group.description))
            body.set_xalign(0.0)
            body.set_wrap(True)
            self.add_classes(body, ("dim-label", "caption"))
            card.append(body)
        tiles: List[Any] = []
        facts: List[Any] = []
        for row in tuple(getattr(group, "rows", ()) or ()):
            if str(getattr(row, "kind", "")) == "flow" and not tiles:
                tiles.append(row)
                continue
            if str(getattr(row, "kind", "")) == "state":
                facts.append(row)
                continue
            shell = self.row_shell(row)
            if shell is not None:
                card.append(shell)
        if tiles:
            card.append(self.preview(tiles[0]))
        if facts:
            card.append(self.status_strip(facts))
        return card

    def preview(self, row: Any) -> Any:
        """A theme preview: the preset's colours as swatches on the preview surface.

        The colours come from the page's ``home.theme_preview`` reader rather than from
        the row's tiles, because a tile is a *choice* and a preview is not: the accent
        cannot be overridden (the Appearance page says so and refuses), so a row of
        pressable swatches would be a control that does nothing. The row exists to hold
        the preview in the plan; the swatches are what it draws.
        """
        frame = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.add_classes(frame, ("iarch-glass-preview",))
        tiles = self.renderer.maybe("home.theme_preview") or []
        for tile in tiles or ():
            try:
                identifier, label = tile[0], tile[1]
            except (IndexError, TypeError):
                continue
            chip = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            self.add_classes(chip, tile_classes(False))
            swatch = Gtk.Box()
            swatch.set_size_request(int(self.token("grid.base", 8)) * 4,
                                    int(self.token("grid.base", 8)) * 2)
            self.add_classes(swatch, ("iarch-swatch",))
            chip.append(swatch)
            name = Gtk.Label.new(str(label))
            name.set_xalign(0.0)
            self.add_classes(name, ("caption",))
            chip.append(name)
            frame.append(chip)
            del identifier
        return frame

    # ------------------------------------------------------------------ the bar

    def bar_preview(self, tokens: Mapping[str, Any]) -> Any:
        """The Bar Designer's live preview: one rounded strip with three zones of pills.

        The strip's own measurements are the bar's, scaled to
        :data:`iarch_settings.services.bar_design.PREVIEW_WIDTH`, so the preview is a picture
        of the geometry rather than a picture of a bar the width of this window. Each zone
        is a box whose width comes from :func:`bar_preview_plan`, so a zone with no widgets
        takes no room and the three are arranged exactly as the shell arranges them.

        A widget the shell did not answer for wears the ``unknown`` class: a preview that
        silently used a default would be a picture of a bar nobody has.
        """
        plan = bar_preview_plan(tokens)
        frame = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add_classes(frame, (BAR_PREVIEW_CLASS,))
        frame.set_size_request(plan["width"], plan["height"])
        for index, zone in enumerate(("start", "center", "end")):
            measured = plan["zones"][zone]
            holder = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                             spacing=int(self.token("spacing.gap", 4) or 4))
            self.add_classes(holder, (BAR_ZONE_CLASS, f"{BAR_ZONE_CLASS}-{zone}"))
            if measured["width"]:
                holder.set_size_request(measured["width"], -1)
            if index == 1:
                # The centre zone takes the slack, which is how the shell centres a
                # centred group: `hexpand` on the middle, not a fixed offset on each side.
                holder.set_hexpand(True)
                holder.set_halign(Gtk.Align.CENTER)
            elif index == 2:
                holder.set_halign(Gtk.Align.END)
            else:
                holder.set_halign(Gtk.Align.START)
            for name in measured["widgets"]:
                pill = Gtk.Label.new(str(name).replace("-", " "))
                self.add_classes(pill, (BAR_WIDGET_CLASS,))
                holder.append(pill)
            if not measured["widgets"]:
                spacer = Gtk.Box()
                holder.append(spacer)
            frame.append(holder)
        return frame

    # --------------------------------------------------------------- the gallery

    def theme_studio(self, state: Any) -> Any:
        """Draw safe preset samples with local preview, explicit Apply and snapshot restore.

        Choosing a card changes only this widget's candidate. The palette is an in-app
        sample; the settings file and desktop are changed only by the Apply action, which
        delegates to the page service and the existing guarded theme CLI.
        """
        payload = state if isinstance(state, dict) else {}
        presets = [item for item in payload.get("presets", []) if isinstance(item, dict)]
        current = str(payload.get("current") or "midnight-glass")
        self._theme_candidate = current
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                       spacing=int(self.token("grid.base", 8) or 8))
        self.add_classes(root, ("iarch-theme-studio",))
        grid = Gtk.FlowBox()
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_max_children_per_line(2)
        grid.set_min_children_per_line(1)
        grid.set_row_spacing(int(self.token("spacing.gap", 4) or 4))
        grid.set_column_spacing(int(self.token("spacing.gap", 4) or 4))
        first: Any = None
        status = Gtk.Label.new("Choose a palette to preview here; no files are changed.")
        status.set_xalign(0.0)
        status.set_wrap(True)
        self.add_classes(status, ("iarch-theme-studio-status", "caption"))
        state_labels: Dict[str, Any] = {}

        def select(button: Any, preset_id: str) -> None:
            if not button.get_active():
                return
            self._theme_candidate = preset_id
            for item_id, label in state_labels.items():
                if item_id == preset_id:
                    label.set_text("Selected for preview" if item_id != current else "Current · selected")
                elif item_id == current:
                    label.set_text("Current" if payload.get("saved") else "Recommended default")
                else:
                    label.set_text("")
            preset = next((item for item in presets if item.get("id") == preset_id), {})
            status.set_text(f"Sample preview: {preset.get('label', preset_id)} · "
                            f"{preset.get('mode', 'dark').title()} mode · "
                            f"{preset.get('intensity', 'frosted').title()} intensity. "
                            "Only Apply writes the selected theme.")

        for item in presets:
            preset_id = str(item.get("id") or "")
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", preset_id):
                continue
            card = Gtk.ToggleButton()
            self.add_classes(card, ("iarch-theme-preset-card",))
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                              spacing=int(self.token("spacing.sm", 8) or 8))
            title = Gtk.Label.new(str(item.get("label") or preset_id))
            title.set_xalign(0.0)
            title.set_wrap(True)
            self.add_classes(title, ("heading",))
            content.append(title)
            mark = Gtk.Label.new("Current" if preset_id == current and payload.get("saved")
                                 else ("Recommended default" if preset_id == current else ""))
            mark.set_xalign(0.0)
            mark.set_wrap(True)
            self.add_classes(mark, ("caption", "iarch-theme-preset-mark"))
            state_labels[preset_id] = mark
            content.append(mark)
            swatches = []
            for pair in item.get("swatches", []):
                if not isinstance(pair, (list, tuple)) or len(pair) < 2:
                    continue
                color = str(pair[1])
                if re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                    swatches.append(color)
            strip = Gtk.DrawingArea()
            strip.set_content_width(190)
            strip.set_content_height(22)

            def draw_swatches(_area: Any, cr: Any, width: int, height: int,
                              colours: Sequence[str]) -> None:
                if not colours:
                    return
                cell = width / len(colours)
                for index, colour in enumerate(colours):
                    rgba = Gdk.RGBA()
                    if rgba.parse(colour):
                        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, rgba.alpha)
                        cr.rectangle(index * cell, 0, cell, height)
                        cr.fill()

            strip.set_draw_func(draw_swatches, swatches)
            self.add_classes(strip, ("iarch-theme-swatches",))
            content.append(strip)
            description = Gtk.Label.new(str(item.get("description") or ""))
            description.set_xalign(0.0)
            description.set_wrap(True)
            self.add_classes(description, ("caption", "dim-label"))
            content.append(description)
            mode = Gtk.Label.new(f"{str(item.get('mode') or 'dark').title()} · "
                                 f"{str(item.get('intensity') or 'frosted').title()} default")
            mode.set_xalign(0.0)
            self.add_classes(mode, ("caption", "iarch-label-mono"))
            content.append(mode)
            card.set_child(content)
            card.set_tooltip_text(f"{item.get('label', preset_id)}. "
                                  f"{item.get('description', '')}")
            if first is not None:
                card.set_group(first)
            else:
                first = card
            card.set_active(preset_id == current)
            card.connect("toggled", select, preset_id)
            grid.append(card)

        root.append(grid)
        root.append(status)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                          spacing=int(self.token("spacing.gap", 4) or 4))
        preview = Gtk.Button.new_with_label("Preview sample")
        apply = Gtk.Button.new_with_label("Apply theme")
        self.add_classes(apply, ("suggested-action",))
        restore = Gtk.Button.new_with_label("Restore previous settings")
        restore.set_sensitive(bool(payload.get("restore_available")))
        restore.set_tooltip_text(
            "Restore the newest settings snapshot (it may include settings beyond the theme)."
            if payload.get("restore_available") else "No previous settings snapshot is available.")
        actions.append(preview)
        actions.append(apply)
        actions.append(restore)
        root.append(actions)

        def preview_selected(_button: Any) -> None:
            chosen = next((item for item in presets
                           if item.get("id") == self._theme_candidate), {})
            status.set_text(f"Sample preview only: {chosen.get('label', self._theme_candidate)}. "
                            "No settings or desktop files were changed.")

        def finish_action(button: Any, result: Any, label: str) -> bool:
            self._theme_busy = False
            button.set_sensitive(True)
            verdict = getattr(result, "verdict", "failed")
            reason = getattr(result, "reason", "") or getattr(result, "stderr", "") or label
            if verdict == "ok":
                status.set_text(reason)
                self.renderer.say(reason)
            else:
                status.set_text(f"{label} did not complete: {reason}")
                self.renderer.say(f"{label} did not complete: {reason}")
            return False

        def start_action(button: Any, action: str, label: str) -> None:
            if self._theme_busy:
                return
            if action == "appearance.restore_previous" and not self.renderer.ask(
                    "Restore the previous settings snapshot?",
                    "This restores the newest saved settings file, which may include changes "
                    "beyond the theme. The current file is backed up first."):
                status.set_text("Restore cancelled; current settings were kept.")
                return
            self._theme_busy = True
            button.set_sensitive(False)
            status.set_text(f"{label} in progress…")
            preset_id = self._theme_candidate

            def work() -> None:
                try:
                    result = (self.renderer.call(action, preset_id)
                              if action == "appearance.apply_preset"
                              else self.renderer.call(action))
                except Exception as exc:  # the worker reports failures on the main loop
                    result = type("ActionFailure", (), {
                        "verdict": "failed", "reason": str(exc), "stderr": ""})()
                GLib.idle_add(finish_action, button, result, label)

            threading.Thread(target=work, daemon=True,
                             name="iarch-theme-studio-action").start()

        preview.connect("clicked", preview_selected)
        apply.connect("clicked", lambda button: start_action(button,
                                                              "appearance.apply_preset",
                                                              "Apply theme"))
        restore.connect("clicked", lambda button: start_action(button,
                                                                 "appearance.restore_previous",
                                                                 "Restore settings"))
        return root

    def gallery_grid(self) -> Any:
        """The UI gallery: every state of every widget, drawn on one page.

        The brief's task 8 asks for a page that shows every widget in every state, and the
        reason is a review that cannot be done by reading code: an empty state and a loading
        state are the same grey box until somebody looks at both. Each card carries the
        state's own sentence from the record, so a reviewer reads what a person would.
        """
        box = Gtk.FlowBox()
        box.set_selection_mode(Gtk.SelectionMode.NONE)
        box.set_max_children_per_line(4)
        box.set_min_children_per_line(1)
        box.set_row_spacing(int(self.token("spacing.gap", 4) or 4))
        box.set_column_spacing(int(self.token("spacing.gap", 4) or 4))
        for entry in gallery_entries():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                           spacing=int(self.token("grid.base", 8)))
            self.add_classes(card, tile_classes(False))
            badge = self.icon_badge(entry["icon"], "neutral")
            card.append(badge)
            title = Gtk.Label.new(entry["title"])
            title.set_xalign(0.0)
            self.add_classes(title, ("body",))
            card.append(title)
            body = Gtk.Label.new(entry["text"])
            body.set_xalign(0.0)
            body.set_wrap(True)
            self.add_classes(body, ("caption", "dim-label"))
            card.append(body)
            kind = Gtk.Label.new(entry["kind"])
            kind.set_xalign(0.0)
            self.add_classes(kind, ("caption", "iarch-label-mono"))
            card.append(kind)
            box.append(card)
        return box

    # --------------------------------------------------------------------- tiles

    def tile_grid(self, group: Any) -> Any:
        """A grid of pressable tiles, one press each: the quick actions, the presets.

        A ``Gtk.FlowBox`` so the grid reflows with the window, and each tile is a button
        whose action is the row's -- which means a tile is a row, not a second kind of
        control, and the same plan check that refuses a button with no action refuses a
        tile with no action.
        """
        box = Gtk.FlowBox()
        box.set_selection_mode(Gtk.SelectionMode.NONE)
        box.set_max_children_per_line(4)
        box.set_min_children_per_line(2)
        box.set_row_spacing(int(self.token("spacing.gap", 4) or 4))
        box.set_column_spacing(int(self.token("spacing.gap", 4) or 4))
        for row in tuple(getattr(group, "rows", ()) or ()):
            if not self.renderer.visible(row):
                continue
            tile = Gtk.Button()
            self.add_classes(tile, tile_classes(False))
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            if str(getattr(row, "icon", "") or "").strip():
                content.append(self.icon_badge(str(row.icon), self.category_for(row)))
            label = Gtk.Label.new(str(row.title))
            label.set_xalign(0.0)
            label.set_wrap(True)
            self.add_classes(label, ("body",))
            content.append(label)
            subtitle = str(getattr(row, "subtitle", "") or "").strip()
            if subtitle:
                caption = Gtk.Label.new(subtitle)
                caption.set_xalign(0.0)
                caption.set_wrap(True)
                self.add_classes(caption, ("caption", "dim-label"))
                content.append(caption)
            tile.set_child(content)
            tile.set_tooltip_text(subtitle or str(row.title))
            tile.connect("clicked", self._on_tile, row)
            box.append(tile)
        return box

    def _on_tile(self, _tile: Any, row: Any) -> None:
        """Press one tile: the row's action, through the renderer's own call."""
        self.renderer.activate(row)

    # ---------------------------------------------------------------------- strip

    def status_strip(self, rows: Sequence[Any]) -> Any:
        """A strip of label-and-value pills, one per state row that answered."""
        strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=int(self.token("grid.base", 8)))
        self.add_classes(strip, ("iarch-status-strip",))
        for row in rows or ():
            pill = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.add_classes(pill, ("iarch-status-pill",))
            label = Gtk.Label.new(str(getattr(row, "title", "") or ""))
            label.set_xalign(0.0)
            self.add_classes(label, ("caption", "dim-label"))
            pill.append(label)
            value = Gtk.Label.new(self.renderer.read_source(row))
            value.set_xalign(0.0)
            value.set_ellipsize(Pango.EllipsizeMode.END)
            self.add_classes(value, ("caption-heading",))
            pill.append(value)
            strip.append(pill)
        return strip

    # --------------------------------------------------------------------- states

    def empty_state(self, kind: str, *, detail: str = "") -> Any:
        """The page's own answer when it has nothing to draw.

        An ``Adw.StatusPage`` at the compact size rather than a blank card: the four kinds
        in :data:`iarch_settings.services.design.EMPTY_STATES` each say *why* there is
        nothing here, and the sentence is the difference between an empty page and a
        broken one.
        """
        state = design.empty_state(kind)
        page = Adw.StatusPage()
        page.set_icon_name(state["icon"])
        page.set_title(state["title"])
        page.set_description(str(detail or state["body"]))
        self.add_classes(page, state_classes(kind))
        return page

    def banner_widget(self, banner: Any) -> Any:
        """A strip for a message that is not an error dialog, keeping its kind's tint."""
        widget = Adw.Banner()
        widget.set_title(str(getattr(banner, "text", "") or ""))
        icon = str(getattr(banner, "icon", "") or "")
        if icon:
            widget.set_icon_name(icon)
        kind = str(getattr(banner, "kind", "") or "info")
        self.add_classes(widget, ("iarch-banner", f"iarch-banner-{kind}"))
        return widget
