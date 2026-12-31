#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The one window: registered pages in a sidebar beside the page that is showing.

This is the only module in the application that constructs widgets other than rows, and
it holds three decisions that are worth stating before the code.

**The window owns the toolkit and the renderer owns the decisions.** A
:class:`~iarch_settings.widgets.Renderer` answers every question a row raises -- what it
shows, where its value goes, whether it may be pressed, whether the person has agreed --
and this module only draws the answers. So the same plan renders identically here and in a
test that has no toolkit at all, and a bug in what a row *does* is findable without a
display.

**Nothing here is stacked that is not meant to be stepped through.** Registered pages are
built once and ``add``ed to the :class:`Adw.NavigationView`; choosing one ``replace``s the
visible page rather than pushing it. The difference is the back button: with a push per
visit, a person who has looked at six pages has six back steps through pages they have
already left, and the sidebar stops being the way to move around. The split view still
collapses to one pane below its fold threshold, and in that state ``replace`` is what makes
a chosen page the only page.

**The sizes come from the record, not from here.** ``1100x720`` and the ``760x560`` minimum
are what ``data/design/adwaita.json`` records for :class:`Adw.ApplicationWindow`. The
sidebar's width is left at libadwaita's own default, because ``tokens.json`` has no sidebar
measurement and inventing one here would put a design number in the one file that is not
checked against a token. The gap between a sidebar row's icon and its label *is* a token:
``spacing.sm``, read out of ``tokens.json`` at build time.

**The search field is the sidebar's, not a page's.** It sits above the grouped page buttons
and answers for all of them at once, because a search that only looked at the page you are
already on would be a filter rather than a search. ``adwaita.json`` now records
``Gtk.SearchEntry`` and the four calls the field makes, read out of ``gtksearchentry.h``
and ``gtkeditable.h`` at the same 4.10.0 ref the rest of that file cites. The ranking is
in :mod:`iarch_settings.widgets.search` and the widgets are in
:mod:`iarch_settings.widgets.search_panel`, so this module only has to place one box and
answer what choosing a result means.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import i18n, paths
from ..gtkenv import Adw, Gdk, Gio, GLib, Gtk
from ..pages import DEFAULT_PAGE, PAGES
from ..pages import build as build_page
from ..pages.plan import RESPONSE_CANCEL, RESPONSE_CONFIRM, Context
from ..services import config_store, design, gtk_settings, motion, themes
from . import Renderer
from .search import highlight_for as _highlight_for, search_entries as _index
from .search_panel import SearchPanel
from .surface import Surface

__all__ = ("Window", "WINDOW_WIDTH", "WINDOW_HEIGHT", "MINIMUM_WIDTH", "MINIMUM_HEIGHT",
           "STYLE_PROVIDER_PRIORITY", "REDUCE_MOTION_CLASS", "SIDEBAR_CLASS",
           "HIGHLIGHT_CLASS", "ANIMATIONS_KEY", "TRANSITION_CLASS", "NAV_ROW_CLASS",
           "NAV_INDICATOR_CLASS", "sidebar_spacing", "sidebar_width",
           "density_mode_for", "transition_ms")

#: The window's default and minimum size, from ``data/design/adwaita.json``'s entry for
#: ``Adw.ApplicationWindow`` rather than from a number chosen in this file.
WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 720
MINIMUM_WIDTH = 760
MINIMUM_HEIGHT = 560

#: Navigation groups are an information hierarchy, not a second page registry. Every id
#: must still resolve through PAGES; a test asserts the groups partition that registry.
NAVIGATION_GROUPS = (
    ("Overview", ("home",)),
    ("Appearance", ("appearance", "glass", "animations", "fonts", "designer")),
    ("Devices", ("display", "sound", "power")),
    ("Apps", ("bar", "startup", "files", "apps")),
    ("System", ("shortcuts", "features", "backup", "contact", "gallery", "about")),
)


def navigation_groups() -> List[tuple[str, tuple[Any, ...]]]:
    """The registered page specs grouped for sidebar presentation, preserving group order."""
    by_id = {spec.id: spec for spec in PAGES}
    flattened = [page_id for _title, page_ids in NAVIGATION_GROUPS for page_id in page_ids]
    if len(flattened) != len(set(flattened)) or set(flattened) != set(by_id):
        raise ValueError("navigation groups must contain each registered page exactly once")
    return [(title, tuple(by_id[page_id] for page_id in page_ids))
            for title, page_ids in NAVIGATION_GROUPS]

#: ``GTK_STYLE_PROVIDER_PRIORITY_APPLICATION``, declared at
#: ``GNOME/gtk@4.10.0:gtk/gtkstyleprovider.h:73``. It is below ``PRIORITY_USER`` (800),
#: which is where GTK itself puts ``~/.config/gtk-4.0/gtk.css``
#: (``gtk/gtksettings.c:1037``), so a sheet this project ships cannot outrank one the
#: person can edit. ``style/glass.css`` styles only ``iarch-`` classes, so nothing is lost
#: by staying below it.
STYLE_PROVIDER_PRIORITY = 600

#: The class ``glass.css`` defines for a session that asked for less motion, and the two
#: switches that put it on the window. It is a class and not an ``@media`` query because
#: GTK's own property document puts media queries at "Since GTK 4.20" and this application
#: argues for a 4.10 floor; the evidence is in ``adwaita.json:rejected``.
REDUCE_MOTION_CLASS = "iarch-reduce-motion"
SIDEBAR_CLASS = "iarch-glass-sidebar"
HIGHLIGHT_CLASS = "iarch-highlight"

#: The three classes Part UI added to the navigation: the pane a page change slides into,
#: one sidebar row, and the stripe that marks the selected row. All three are in
#: ``glass.css`` and in ``data/design/adwaita.json``, so a rename is two records and a
#: test rather than a selector that quietly matches nothing.
TRANSITION_CLASS = "iarch-page-transition"
NAV_ROW_CLASS = "iarch-nav-row"
NAV_INDICATOR_CLASS = "iarch-indicator"

#: The desktop's own animation switch, one of the eleven keys
#: ``data/design/gtk-settings.json`` records. It is read out of the person's
#: ``settings.ini`` rather than out of ``Gtk.Settings``, so this module needs no GObject
#: the record does not carry and the reading is the same one the Fonts page shows.
ANIMATIONS_KEY = "gtk-enable-animations"

_TOKENS: Optional[Dict[str, Any]] = None


def sidebar_spacing(root: Optional[Path] = None) -> int:
    """The gap between a sidebar row's icon and its label: ``tokens.json:spacing.sm``.

    Read out of the token file rather than written here, because ``glass.css`` is held to
    the rule that it contains no number it chose and a Python file is not exempt from it.
    """
    global _TOKENS
    if _TOKENS is None:
        try:
            _TOKENS = json.loads(paths.design_file("tokens.json", root).read_text(
                encoding="utf-8"))
        except (OSError, ValueError):
            _TOKENS = {}
    spacing = ((_TOKENS.get("spacing") or {}).get("sm"))
    return int(spacing) if spacing is not None else 0


def sidebar_width(root: Optional[Path] = None, mode: str = "") -> int:
    """The floating sidebar's width, from the density mode's own measurement.

    Part UI made the sidebar narrower in compact density (248 -> 224) and the number lives
    in ``ui-tokens.json:density.modes``, so the split view's minimum and maximum are both
    set from it rather than left at libadwaita's default -- a sidebar that kept one width
    while its rows compressed would read as a column of buttons in a wider card.
    """
    return int(design.density(mode, root)["sidebar_width"])


def density_mode_for(settings: Optional[Dict[str, Any]] = None) -> str:
    """The density mode the settings document asks for, or the record's default.

    ``appearance.density`` is a free string in the schema, so an unknown one -- a hand
    edit, a value from a newer version -- falls back to the default rather than raising
    while a window is opening. The record refuses the unknown name; :func:`density_mode`
    is what a test asserts that with.
    """
    wanted = str((settings or {}).get("appearance", {}).get("density") or "").strip()
    default = str(design.token("density.default"))
    known = tuple(design.token("density.modes"))
    return wanted if wanted in known else default


def transition_ms(root: Optional[Path] = None) -> int:
    """How long a page change animates for: ``ui-tokens.json:motion.durations.page``."""
    return design.motion_ms("page", root)


def animations_disabled(read: Optional[Dict[str, Any]] = None) -> bool:
    """Whether the person's own ``settings.ini`` asks for no animations.

    The key is recorded as ``bool``, so the file can hold ``0``, ``1``, ``false`` or
    ``true``; anything else -- an absent file, an absent key, a spelling GTK itself would
    ignore -- means no opinion, and no opinion is not a request for less motion.
    """
    values = (read or {}).get("gtk4") or {}
    raw = values.get(ANIMATIONS_KEY)
    if raw is None:
        return False
    return str(raw).strip().lower() in ("0", "false", "no", "off")


class Window:
    """The window, its sidebar and the page that is showing.

    :param application: the :class:`Adw.Application` this window belongs to.
    :param context: the plan context. Built here when not given, from the open
        :class:`~iarch_settings.services.config_store.Store`, so the pages draw the
        person's own settings rather than the repository's defaults.
    """

    def __init__(self, application: Any = None, *, context: Optional[Context] = None,
                 root: Optional[Path] = None,
                 env: Optional[Dict[str, str]] = None) -> None:
        self.application = application
        self.root = root
        self.env = dict(env) if env else None
        self.context = context if context is not None else self._open_context()
        self.renderer = Renderer(self.context, toast=self.toast, confirm=self.confirm)
        #: The redesigned window's own pieces -- page headers, badges, hero, tiles, the
        #: status strip, the empty states. It draws through the renderer, so it has no
        #: second way to read a setting or call an action.
        self.surface = Surface(self.renderer, root=self.root)
        #: The density mode this window draws in, read once at build time from the
        #: settings document and the record's default behind it.
        self.density = density_mode_for(self.context.settings)
        #: Whether motion is suppressed, set by :meth:`apply_reduce_motion`. A page change
        #: reads it before adding the transition class, so the rule lives here and not in
        #: the stylesheet: the sheet cannot stop a class being added.
        self.reduced_motion = False
        #: The CSS providers this window attached. A provider with no Python reference
        #: left pointing at it is collected, and a collected provider stops styling, so
        #: the list is what keeps ``glass.css`` applied for as long as the window lives.
        self.providers: List[Any] = []
        self.buttons: Dict[str, Any] = {}
        self.pages: Dict[str, Any] = {}
        self.window: Any = None
        self.view: Any = None
        self.overlay: Any = None
        self.split: Any = None
        self.toolbar: Any = None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Window({len(self.pages)} pages, page={self.current_page()!r})"

    # ------------------------------------------------------------------ the context

    def _open_context(self) -> Context:
        """A context holding the person's own settings file, or the defaults behind it.

        The store is opened here rather than in the application because it is the window
        that draws it, and a window built with no store would draw defaults while writing
        nowhere -- which is the state :meth:`Renderer.write` reports as "no settings file
        is open".
        """
        store = None
        settings: Dict[str, Any] = {}
        try:
            store = config_store.Store(root=self.root, env=self.env)
            settings = store.load()
        except Exception:  # noqa: BLE001 - a window opens even when the file does not
            store = None
            settings = {}
        return Context(root=self.root, env=self.env, settings=settings, store=store)

    # ------------------------------------------------------------------- the widgets

    def build(self) -> Any:
        """The window and everything in it."""
        self.renderer.ensure()
        self.load_style()
        self.register_icons()
        self.overlay = Adw.ToastOverlay()
        self.split = Adw.NavigationSplitView()
        width = sidebar_width(self.root, self.density)
        # Both bounds, not one: a split view whose minimum is below its maximum lets the
        # person drag the sidebar to a width the density mode was not measured for, and
        # the floating card then has a row of text its own card cannot hold.
        self.split.set_min_sidebar_width(float(width))
        self.split.set_max_sidebar_width(float(width))
        self.view = Adw.NavigationView()
        self._build_pages()
        self.split.set_sidebar(Adw.NavigationPage.new(self.sidebar(), i18n._("Pages")))
        self.split.set_content(Adw.NavigationPage.new(self.view, i18n._("Settings")))
        self.overlay.set_child(self.split)
        self.toolbar = Adw.ToolbarView()
        self.toolbar.add_top_bar(self.header_bar())
        self.toolbar.set_content(self.overlay)
        self.window = Adw.ApplicationWindow(application=self.application) \
            if self.application is not None else Adw.ApplicationWindow()
        self.window.set_content(self.toolbar)
        self.window.set_default_size(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.apply_density()
        self.apply_reduce_motion()
        self.show_page(self.start_page())
        return self.window

    def header_bar(self) -> Any:
        """The bar across the top.

        Returned bare, with no title widget: the page's own title is already the
        :class:`Adw.PreferencesPage` title underneath it, and a second copy of the same
        sentence in the bar would be the same words twice on one screen. The bar is here
        for the window's own controls, which the application adds.
        """
        return Adw.HeaderBar()

    def sidebar(self) -> Any:
        """The column of page buttons, one per page, grouped so one is down at a time.

        The buttons are :class:`Gtk.ToggleButton` in a group, which is the radio behaviour
        without a radio widget: ``gtk_toggle_button_set_group`` is still available at 4.10
        and ``set_active`` on one button is what moves the selection, so the sidebar's
        state and the visible page cannot disagree.
        """
        spacing = sidebar_spacing(self.root)
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
        self.renderer.add_class(column, SIDEBAR_CLASS)
        # Above the buttons rather than in the header bar: the header bar belongs to
        # the visible page, and a field there would look like it searched that page.
        self.search = SearchPanel(on_chosen=self._on_search_chosen,
                                  rank=self._rank_search,
                                  highlight=self._highlight_search)
        column.append(self.search)
        first: Any = None
        grouped_rows: List[Any] = []
        for heading, specs in navigation_groups():
            label = Gtk.Label.new(i18n._(heading))
            label.set_xalign(0.0)
            self.renderer.add_class(label, "iarch-nav-group")
            column.append(label)
            for spec in specs:
                button = self._sidebar_button(spec, spacing, first)
                if first is None:
                    first = button
                grouped_rows.append(button)
                column.append(button)
        # The moving indicator: one stripe for the whole column, placed when the first row
        # has a height. It is one widget rather than one per row because a stripe that
        # blinks on and off per row is a second thing to animate; one that slides is the
        # brief's "animated active indicator".
        self.indicator = Gtk.Box()
        self.renderer.add_classes(self.indicator, (NAV_INDICATOR_CLASS,))
        column.append(self.indicator)
        self.sidebar_rows = grouped_rows
        return column

    def place_indicator(self) -> bool:
        """Put the stripe beside the selected row, from the rows' measured geometry.

        Two readings and one decision. The *geometry* is each row's allocation in the
        sidebar's coordinates, because a row's height is the density mode's and the column
        scrolls; the *decision* is :func:`iarch_settings.services.motion.indicator_offset`,
        which answers a y and a height. Nothing moves when motion is reduced: the stripe is
        relocated without a transition, which is what the sheet's reduce-motion block says.
        """
        if getattr(self, "indicator", None) is None:
            return False
        rows: List[Any] = getattr(self, "sidebar_rows", [])
        if not rows:
            return False
        index = 0
        for position, button in enumerate(rows):
            if button.get_active():
                index = position
                break
        heights = []
        for button in rows:
            allocation = button.get_allocation()
            heights.append((float(allocation.y), float(allocation.height)))
        top, height = motion.indicator_offset(heights, index)
        self.indicator.set_size_request(-1, int(height))
        self.indicator.set_margin_top(int(top) - int(heights[index][0]) if heights else 0)
        return True

    def _sidebar_button(self, spec: Any, spacing: int, group: Any) -> Any:
        button = Gtk.ToggleButton()
        self.renderer.add_classes(button, (NAV_ROW_CLASS,))
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
        if str(spec.icon or ""):
            # The vendored symbol first, the Adwaita name it replaces second: a page's
            # icon is the one thing in the sidebar a person uses to find the page, so it
            # is looked up through the record's chain rather than by its Adwaita name.
            chain = design.icon_chain(str(spec.icon), self.root)
            image = Gtk.Image.new_from_icon_name(chain[0] if chain else str(spec.icon))
            self.renderer.add_class(image, "iarch-nav-icon")
            row.append(image)
        label = Gtk.Label.new(str(spec.label))
        # Wrapped rather than ellipsised: a page name that is cut off is a page a person
        # cannot identify, and the sidebar is at its narrowest exactly when the window is.
        label.set_wrap(True)
        label.set_xalign(0.0)
        row.append(label)
        button.set_child(row)
        if group is not None:
            button.set_group(group)
        button.set_tooltip_text(str(spec.description or spec.label))
        button.set_active(spec.id == DEFAULT_PAGE)
        # The signal, not the method: gtk_toggle_button_toggled() is deprecated at 4.10
        # and exists only to emit the signal by hand.
        button.connect("toggled", self._on_sidebar_button, spec.id)
        self.buttons[spec.id] = button
        return button

    def _build_pages(self) -> None:
        """Build every registered page once and add it without pushing any of them."""
        for spec in PAGES:
            plan = build_page(spec.id, self.context)
            widget = self.page_for(plan)
            page = Adw.NavigationPage.new_with_tag(widget, str(plan.title), str(spec.id))
            self.view.add(page)
            self.pages[spec.id] = page

    def page_for(self, plan: Any) -> Any:
        """One page as the redesigned window draws it: header, banner, cards.

        The header is the first thing inside the scrolling page rather than a title in the
        toolbar -- see :meth:`iarch_settings.widgets.surface.Surface.page_header` for why --
        and it carries the plan's own icon, title, description and header actions. Below it
        a banner (if the plan has one that applies right now), then one widget per group,
        drawn in the shape the group's ``layout`` names.

        The page itself is a :class:`Gtk.ScrolledWindow` holding a vertical box, not an
        :class:`Adw.PreferencesPage`, because a hero and a tile grid are not rows in a
        preferences list: a preferences page would pad them as if they were, and the card
        the sheet draws for a group is the card the group asked for.
        """
        self.renderer.ensure()
        scroller = Gtk.ScrolledWindow()
        scroller.set_hexpand(True)
        scroller.set_vexpand(True)
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                         spacing=int(design.token("grid.base", self.root, 8)))
        self.renderer.add_classes(column, ("iarch-page-body",))
        column.append(self.surface.page_header(plan))
        for banner in tuple(getattr(plan, "banners", ()) or ()):
            if not self.surface_banner_visible(banner):
                continue
            column.append(self.surface.banner_widget(banner))
        for group in tuple(getattr(plan, "groups", ()) or ()):
            built = self.group_for(group)
            if built is not None:
                column.append(built)
        scroller.set_child(column)
        self.renderer.add_classes(column, tuple(getattr(plan, "styles", ()) or ()))
        return scroller

    def surface_banner_visible(self, banner: Any) -> bool:
        """Whether a banner's ``when`` is true right now."""
        return bool(self.renderer.visible_banner(banner))

    def group_for(self, group: Any) -> Any:
        """One group in the shape its ``layout`` names, or ``None`` when it has no rows.

        The four shapes are :data:`iarch_settings.pages.plan.GROUP_LAYOUTS`: a card of
        rows (the default), the page's hero, a grid of tiles, a strip of pills. A group of
        cards goes through the renderer, so its rows are the same widgets every other
        page's rows are; the other three go through :class:`Surface`, which draws the
        shape and leaves each row's behaviour where it was.
        """
        layout = str(getattr(group, "layout", "cards") or "cards")
        rows = [row for row in tuple(getattr(group, "rows", ()) or ())
                if self.renderer.visible(row)]
        if not rows:
            return None
        if layout == "hero":
            return self.surface.hero(group)
        if layout == "tiles":
            return self.group_card(group, self.surface.tile_grid(group))
        if layout == "status":
            return self.group_card(group, self.surface.status_strip(rows))
        widget = self.renderer.group_widget(group)
        self.renderer.add_class(widget, "iarch-section-card")
        return widget

    def group_card(self, group: Any, body: Any) -> Any:
        """A titled card around a body that is not a list of rows.

        A tile grid and a status strip have no title of their own, and both belong in the
        same card every other group on the page is in -- a grid of tiles floating on the
        canvas beside four cards would read as part of the page background.
        """
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.renderer.add_classes(card, ("iarch-section-card", "iarch-group-card"))
        title = str(getattr(group, "title", "") or "").strip()
        if title:
            label = Gtk.Label.new(title)
            label.set_xalign(0.0)
            self.renderer.add_classes(label, ("heading",))
            card.append(label)
        description = str(getattr(group, "description", "") or "").strip()
        if description:
            text = Gtk.Label.new(description)
            text.set_xalign(0.0)
            text.set_wrap(True)
            self.renderer.add_classes(text, ("dim-label", "caption"))
            card.append(text)
        card.append(body)
        self.renderer.add_classes(card, tuple(getattr(group, "style_classes", ()) or ()))
        return card

    # --------------------------------------------------------------------- the style

    def apply_density(self) -> str:
        """Put the density class on the window and answer which mode it is.

        Comfortable is the shape ``glass.css`` draws without being asked, so its class is
        empty and nothing is added: a class for the default would be a second copy of
        every measurement in the sheet, waiting to disagree with the first.
        """
        name = density_class(self.density, self.root)
        if name and self.window is not None:
            self.renderer.add_class(self.window, name)
        return name

    def register_icons(self) -> List[str]:
        """Add ``assets/icons`` to the display's icon theme, answering the paths added.

        Before the first icon is drawn, and to the *display's* theme rather than to a
        theme of this window's own: a symbolic icon looked up through a search path the
        display knows about is the icon every widget in the window finds, and a theme
        attached to one widget would leave the other four hundred lookups on the fallback.

        A machine with no display -- a test, a headless build -- answers the empty list:
        there is nothing to add a path to, and the fallback chain in
        :func:`iarch_settings.services.design.icon_chain` is what draws nothing broken.
        """
        paths_found = list(design.icon_theme_dirs(self.root))
        display = Gdk.Display.get_default()
        if display is None or not paths_found:
            return []
        theme = Gtk.IconTheme.get_for_display(display)
        added: List[str] = []
        for path in paths_found:
            theme.add_search_path(str(path))
            added.append(str(path))
        return added

    def load_style(self) -> Optional[Path]:
        """Attach ``style/glass.css`` to the display, answering the path it loaded.

        Loaded from the file and not from a string, because
        ``gtk_css_provider_load_from_data`` takes ``(data, length)`` at GTK 4.10 and
        ``(bytes)`` at 4.12 and later -- the spelling that works on both is the file one,
        which is what ``adwaita.json:portability`` records. Parsing errors are never fatal
        in GTK, so a sheet that fails to parse still loads and simply does nothing; the
        sheet is checked at build time instead, against ``data/design/gtk.json``.
        """
        path = paths.style_file()
        if not path.is_file():
            self.renderer.say(f"{path} is not there, so the window is drawn without it")
            return None
        display = Gdk.Display.get_default()
        if display is None:
            self.renderer.say("there is no display to attach a stylesheet to")
            return None
        provider = Gtk.CssProvider()
        provider.load_from_file(Gio.File.new_for_path(str(path)))
        Gtk.StyleContext.add_provider_for_display(display, provider,
                                                 STYLE_PROVIDER_PRIORITY)
        self.providers.append(provider)
        return path

    def apply_reduce_motion(self) -> bool:
        """Put ``iarch-reduce-motion`` on the window when either switch asks for it.

        Two readings and not one, and they stay separate: ``animation.reduce_motion`` in
        this project's own settings file, and the desktop's ``gtk-enable-animations``. A
        person who asked their desktop for no motion gets no motion from this window
        whatever the settings file says, which is the point of reading both.
        """
        wanted = bool(self.context.value("animation.reduce_motion"))
        try:
            desktop = animations_disabled(gtk_settings.read(paths.config_dir(self.env)))
        except Exception:  # noqa: BLE001 - an unreadable ini is not a request for motion
            desktop = False
        if wanted or desktop:
            self.reduced_motion = True
            if self.window is not None:
                self.renderer.add_class(self.window, REDUCE_MOTION_CLASS)
            return True
        self.reduced_motion = False
        return False

    # ------------------------------------------------------------------- navigation

    def start_page(self) -> str:
        """The page to open on: the last one this window closed, if it still exists.

        ``app.last_page`` is a free string in the schema, so it can name a page that has
        since gone; an unknown id falls back to :data:`DEFAULT_PAGE` rather than to an
        empty pane.
        """
        try:
            if themes.welcome_pending(self.env):
                return DEFAULT_PAGE
        except (OSError, ValueError, RuntimeError):
            return DEFAULT_PAGE
        remembered = str(self.context.value("app.last_page") or "").strip()
        if remembered in self.pages:
            return remembered
        return DEFAULT_PAGE

    def show_page(self, page_id: str) -> bool:
        """Make one page the visible one, replacing rather than pushing.

        **The transition.** Part UI asked for a 200 ms slide and fade between pages, and
        ``Adw.NavigationView`` already animates a ``replace`` -- but only in the direction
        it was told to, and not at the duration the design record states. So the pane
        carrying the new page wears :data:`TRANSITION_CLASS` for one duration and loses it
        afterwards, which is what makes the fade the record's rather than libadwaita's.
        The class is removed on a timeout of exactly ``motion.durations.page``, so the
        sheet's transition and this removal cannot disagree about how long it ran.

        With reduce-motion on, the class is not added at all and the replace is a swap:
        the interface promised not to animate, and a 0 ms transition that still goes
        through the class would be motion the sheet has to undo.
        """
        page = self.pages.get(str(page_id))
        if page is None:
            self.renderer.say(f"{page_id} is not a page this window has")
            return False
        self.transition_page(page)
        self.view.replace(page)
        self.place_indicator()
        store = getattr(self.context, "store", None)
        if store is not None:
            store.set("app.last_page", str(page_id))
        return True

    def transition_page(self, page: Any) -> bool:
        """Put the transition class on a page's pane, and take it off again.

        Answers whether the class was added, so a test on a machine with no toolkit can
        assert the rule -- "reduced motion means no transition class" -- without a display.
        """
        if self.reduced_motion:
            return False
        widget = page.get_child() if hasattr(page, "get_child") else None
        if widget is None:
            return False
        self.renderer.add_class(widget, TRANSITION_CLASS)
        delay = transition_ms(self.root)
        # A machine with no toolkit -- a test, a headless build -- has no main loop to put
        # a timeout on, and the class is simply left for the next page to replace.
        if delay > 0 and GLib is not None:
            GLib.timeout_add(delay, self._drop_transition, widget)
        return True

    def _drop_transition(self, widget: Any) -> bool:
        """Remove the transition class, once the animation the record states has run."""
        self.renderer.remove_class(widget, TRANSITION_CLASS)
        return False

    def current_page(self) -> Optional[str]:
        """The tag of the visible page, which is the page id it was built with."""
        if self.view is None:
            return None
        return self.view.get_visible_page_tag()

    def _on_sidebar_button(self, button: Any, page_id: str) -> None:
        if not button.get_active():
            return
        self.show_page(page_id)

    # --------------------------------------------------------------------- the search

    def search_index(self) -> List[Dict[str, Any]]:
        """Every row of every page, built once and kept.

        Built lazily and cached: the index is built from all registered page plans
        that are already in memory, but rebuilding it on every keystroke would make the
        field's cost grow with typing speed rather than with the settings file.
        """
        if getattr(self, "_search_index", None) is None:
            self._search_index = _index(build_page(spec.id, self.context)
                                        for spec in PAGES)
        return self._search_index

    def _rank_search(self, query: str) -> List[Dict[str, Any]]:
        from .search import rank  # noqa: PLC0415 - one call, and the module is small
        return rank(query, self.search_index())

    def _highlight_search(self, query: str) -> Optional[str]:
        return _highlight_for(query, self.search_index())

    def _on_search_chosen(self, entry: Dict[str, Any]) -> None:
        """Go to the page a result names, then say which row was meant.

        The page is shown first and the row is pointed at second, because pointing at a
        row on a page that is not visible is nothing. A page that refuses the move --
        an id that is no longer one of ours -- leaves the highlight unsaid rather than
        marking a row on the page that stayed.
        """
        page_id = str(entry.get("page", ""))
        if not self.show_page(page_id):
            return
        button = self.buttons.get(page_id)
        if button is not None:
            button.set_active(True)
        row = str(entry.get("row", "")).strip()
        if row:
            self.renderer.say(i18n._("Showing {} on {}").format(row, page_id))

    def focus_search(self) -> bool:
        """Put the cursor in the field, which is what ``app.focus-search`` means."""
        search_panel = getattr(self, "search", None)
        if search_panel is None:
            return False
        search_panel.focus_entry()
        return True

    # ------------------------------------------------------- sentences and questions

    def toast(self, message: str) -> None:
        """Show one sentence the way the shell shows one."""
        if self.overlay is None:
            return
        toast = Adw.Toast.new(str(message))
        self.overlay.add_toast(toast)

    def confirm(self, question: str, body: str = "") -> bool:
        """Ask one question and wait for the answer.

        Synchronous, and the reason is that a row's confirmation is a gate on a write the
        caller goes on to do or not do in the same breath. GTK 4 removed the synchronous
        dialog run, so this re-enters the main loop for the duration of one dialog and
        quits it from the response callback. That is safe here because this window owns
        the only dialog in the application and nothing else opens one while it is up; it
        would not be safe as a general way to ask a question.

        With no window built yet -- a headless run, or a test -- the answer is ``True``,
        which is :meth:`Renderer.ask`'s own rule for a run with nobody to ask.
        """
        if self.window is None:
            return True
        dialog = Adw.AlertDialog.new(str(question), str(body or ""))
        dialog.add_response(RESPONSE_CANCEL, i18n._("Cancel"))
        dialog.add_response(RESPONSE_CONFIRM, i18n._("Continue"))
        dialog.set_default_response(RESPONSE_CANCEL)
        dialog.set_close_response(RESPONSE_CANCEL)
        dialog.set_response_appearance(RESPONSE_CONFIRM,
                                       Adw.ResponseAppearance.SUGGESTED)
        answers: List[bool] = []
        loop = GLib.MainLoop()

        def answered(_dialog: Any, response: str) -> None:
            answers.append(str(response) == RESPONSE_CONFIRM)
            if loop.is_running():
                loop.quit()

        dialog.choose(self.window, None, answered)
        loop.run()
        return bool(answers and answers[0])
