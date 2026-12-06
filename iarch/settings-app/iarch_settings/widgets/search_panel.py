#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The search field and the list of destinations under it.

Inputs
    The ranked destinations :mod:`iarch_settings.widgets.search` answers, and a
    callback the window supplies for "a person chose this one".

Outputs
    A :class:`Gtk.Box` holding a ``Gtk.SearchEntry`` and a ``Gtk.ListBox``. Choosing a
    destination calls the callback with the entry's page; the box hides itself and the
    field empties, because a search that stays open after it has been acted on makes a
    person close it twice.

Why this is not in the window
    The window is already the largest file in the package, and this is the only part of
    it that is *both* a widget and a decision. Everything with a right answer -- what
    matches, in what order, and what to point at on arrival -- is in
    :mod:`iarch_settings.widgets.search` and tested without a toolkit. What is left
    here is deliberately dumb: build rows, forward the choice.

Why the row is a button and not a list row
    A settings result is a place to go, so it behaves like the sidebar: one press, one
    page. A ``Gtk.ListBoxRow`` with a ``row-activated`` handler would work and would
    also let a person select a result without going there, which is a state the list
    has no meaning for. Buttons also mean the keyboard works without a selection
    model of our own.

Why the debounce is the widget's
    ``gtk_search_entry_set_search_delay`` is a property of the widget at this GTK
    release, so the pause between a keystroke and the search is not a ``GLib.timeout``
    this module owns and has to cancel. The 150 ms default is left alone.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence

from .. import i18n
from ..gtkenv import Gtk, Pango

__all__ = ("SearchPanel", "SEARCH_CLASS", "RESULT_CLASS", "PLACEHOLDER", "_END")

#: ``Pango.EllipsizeMode.END``, which is its own namespace rather than Gtk's: Pango is a
#: separate typelib and ``gtkenv`` imports it beside the other four. Named rather than
#: written as GTK's integer, because a bare ``3`` in a widget call is the magic number
#: the rest of this package avoids.
_END = Pango.EllipsizeMode.END if Pango is not None else None

#: The class ``glass.css`` defines for the search area, and the one for a result row.
SEARCH_CLASS = "iarch-search"
RESULT_CLASS = "iarch-search-result"

#: What the empty field says. A verb, so it reads as an instruction rather than as a
#: label: "Search" alone leaves a person wondering what is searched.
PLACEHOLDER = "Search settings"


class SearchPanel(Gtk.Box if Gtk is not None else object):  # type: ignore[misc]
    """The field, its results, and nothing else.

    Constructed with no toolkit loaded this class cannot exist, which is why the window
    only builds one when it has a display; :mod:`iarch_settings.gtkenv` answers that
    question and every test of the ranking runs without this module ever being imported
    by the toolkit path.
    """

    def __init__(self, on_chosen: Callable[[Dict[str, Any]], None],
                 rank: Callable[[str], Sequence[Dict[str, Any]]],
                 highlight: Optional[Callable[[str], Optional[str]]] = None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._on_chosen = on_chosen
        self._rank = rank
        self._highlight = highlight
        self._results: List[Dict[str, Any]] = []
        self.add_css_class(SEARCH_CLASS)

        self.entry = Gtk.SearchEntry()
        self.entry.set_placeholder_text(i18n._(PLACEHOLDER))
        # The signal, not a key-press controller: `changed` is what fires after the
        # widget's own debounce, and it fires for a paste and for a clear button too.
        self.entry.connect("changed", self._on_changed)
        # Escape clears rather than closing the window, because a person who typed
        # three characters and wants them gone is not asking to leave.
        self.entry.connect("stop-search", self._on_stop_search)
        self.append(self.entry)

        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.list.add_css_class(RESULT_CLASS)
        self.list.set_visible(False)
        self.append(self.list)

    # ------------------------------------------------------------------ the field

    def focus_entry(self) -> None:
        """Put the cursor in the field, which is what ``Control+f`` asks for."""
        self.entry.grab_focus()

    def text(self) -> str:
        return str(self.entry.get_text() or "")

    def clear(self) -> None:
        """Empty the field, which also empties the list through ``changed``."""
        self.entry.set_text("")

    def _on_stop_search(self, _entry: Any) -> None:
        self.clear()

    def _on_changed(self, entry: Any) -> None:
        self.refresh(str(entry.get_text() or ""))

    # ------------------------------------------------------------------ the results

    def refresh(self, query: str) -> None:
        """Re-rank for ``query`` and rebuild the list under the field."""
        self._results = list(self._rank(query)) if query.strip() else []
        while (child := self.list.get_first_child()) is not None:
            self.list.remove(child)
        for entry in self._results:
            self.list.append(self._row(entry))
        self.list.set_visible(bool(self._results))

    def _row(self, entry: Dict[str, Any]) -> Any:
        button = Gtk.Button()
        button.add_css_class(RESULT_CLASS)
        # Left-aligned and flat, so the list reads as a list of destinations rather
        # than as a row of buttons: a centred button in a full-width list looks like a
        # dialog's default action.
        button.set_halign(Gtk.Align.FILL)
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label.new(str(entry.get("row", "")))
        title.set_xalign(0.0)
        title.set_ellipsize(_END)  # Pango.EllipsizeMode.END, via Gtk's own import
        column.append(title)
        # The page and the group, because "Blur" alone does not say which of two pages
        # it is on, and the group is where a person would look for it once they arrive.
        where = " · ".join(part for part in (str(entry.get("page", "")),
                                             str(entry.get("group", ""))) if part)
        if where:
            subtitle = Gtk.Label.new(where)
            subtitle.set_xalign(0.0)
            subtitle.add_css_class("dim-label")
            column.append(subtitle)
        button.set_child(column)
        button.connect("clicked", self._on_result_clicked, entry)
        return button

    def _on_result_clicked(self, _button: Any, entry: Dict[str, Any]) -> None:
        self.choose(entry)

    def choose(self, entry: Dict[str, Any]) -> None:
        """Act on one destination, then get out of the way."""
        self._on_chosen(dict(entry))
        self.clear()
