# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The UI gallery: every widget this window draws, in every state it can be in.

The brief's task 8 asks for a gallery page so that the interface can be *reviewed* rather
than imagined, and the reason is the one thing a test cannot check: an empty state, a loading
state and a failed one are three grey boxes until somebody looks at all three side by side.
This page draws them side by side, with the sentence each one carries, so a review is a
reading of the real thing.

**Why a page and not a screenshot in a document.** A screenshot is out of date the moment a
token changes. This page is generated from the same records the rest of the window is
generated from -- :data:`iarch_settings.widgets.surface.GALLERY_STATES` for the states,
``ui-tokens.json`` for the measurements, ``adwaita.json`` for the widgets -- so it cannot
show a state the window no longer has, and it will show a state somebody adds.

**What it deliberately does not do.** It writes nothing. Every row here is a ``custom`` or a
``state``: a gallery that changed a setting would be a page a reviewer could break the
session with, and the point of the page is that it is safe to press everything on it.
"""
from __future__ import annotations

from typing import Any, Dict, List

from ..services import design
from ..widgets.surface import GALLERY_STATES, gallery_entries
from . import page as registry_page
from .plan import Banner, Context, Group, PagePlan, Row

PAGE_ID = "gallery"


# ------------------------------------------------------------------------ readers


def state_entries() -> List[Dict[str, str]]:
    """The gallery's cards, as the widget layer draws them."""
    return gallery_entries()


def state_count_text() -> str:
    """How many states the gallery holds, and which they are."""
    names = [entry["kind"] for entry in gallery_entries()]
    return f"{len(names)} states: {', '.join(names)}"


def token_count_text() -> str:
    """How many numbers the window's look is built from."""
    tokens = design.tokens()
    return f"{len(tokens)} token groups, {len(state_entries())} states drawn"


def row_kind_list() -> str:
    """Every row kind, as one line, straight from the plan's own vocabulary."""
    from .plan import CUSTOM_WIDGETS, GROUP_LAYOUTS, ROW_KINDS  # noqa: PLC0415 - late

    return (f"{len(ROW_KINDS)} row kinds, {len(GROUP_LAYOUTS)} group layouts, "
            f"{len(CUSTOM_WIDGETS)} custom widgets")


def gallery_note() -> str:
    """Why the page exists, in one sentence, for the header's own subtitle."""
    return ("Every widget in every state it can be in. Nothing here writes anything: the "
            "page is safe to press, which is what makes it usable for a review.")


# --------------------------------------------------------------------------- page


def build(context: Context) -> PagePlan:
    """The gallery, as data."""
    spec = registry_page(PAGE_ID)

    states = Group(
        "Every state",
        Row("custom", "The gallery", source="gallery.state_entries", drawn_by="gallery",
            icon="view-grid-symbolic",
            subtitle="One card per state, with the sentence that state says to a person",
            keywords=("gallery", "states", "empty", "error", "busy", "denied", "readonly")),
        description=gallery_note(),
        layout="tiles",
        icon="view-grid-symbolic",
    )

    vocabulary = Group(
        "The vocabulary",
        Row("state", "Row kinds", icon="view-list-symbolic", source="gallery.row_kind_list",
            subtitle="A kind a plan names and this window cannot draw is a failure at test "
                     "time, not a blank card at run time",
            keywords=("kinds", "rows", "layouts", "vocabulary")),
        Row("state", "States drawn", icon="object-check-symbolic",
            source="gallery.state_count_text",
            subtitle="The design record's own empty states, plus the row states it does not "
                     "describe as empty",
            keywords=("states", "count", "gallery")),
        Row("state", "Tokens in use", icon="sliders-horizontal-symbolic",
            source="gallery.token_count_text",
            subtitle="Every number the look is built from, read from ui-tokens.json",
            keywords=("tokens", "design", "numbers")),
        description="What the gallery is made of, so a reviewer can tell a missing widget "
                    "from a missing state.",
        icon="view-list-symbolic",
    )

    return PagePlan(
        PAGE_ID, spec.label, states, vocabulary,
        description=spec.description, icon=spec.icon, keywords=spec.keywords,
        styles=("iarch-glass-card",),
        banners=(
            Banner("This page draws the window's own widgets, not a mock-up of them, and it "
                   "writes nothing.", kind="info", icon="view-grid-symbolic"),
        ),
        header_actions=(
            Row("state", "States", icon="object-check-symbolic",
                source="gallery.state_count_text", keywords=("states", "count")),
        ),
    )
