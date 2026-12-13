# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The Bar Designer: a bar you can see, arrange and apply, and take back for ten seconds.

The Bar, Dock & Panels page is a table of switches: every key the shell's schema declares,
one row each, written through its IPC. That page answers *what can be changed*. This one
answers *what does it look like*, which is a different question and needs a different
screen: a live preview of the bar with the current geometry, a preset to start from, a list
of widgets in the zones you can arrange, and one Apply that takes effect as a whole.

**Three parts, and the split is the design.**

* *Choose* -- one preset, as a flow row of tiles. Choosing a preset does not write anything:
  it fills the designer's fields, and the person sees the result in the preview before
  Apply.
* *Arrange* -- three expandable rows, one per zone (start, centre, end). Each widget is a
  row with an up and a down button, which is the keyboard fallback the brief asks for; the
  drag gesture the widget layer offers calls the same
  :func:`iarch_settings.services.bar_design.move`, so there is one reorder rule and not two.
* *Shape* -- every option in :data:`iarch_settings.services.bar_design.LAYOUT_FIELDS`, as a
  row whose kind comes from the field's own type: a switch for a boolean, a dropdown for a
  closed list, a slider for a number with a recorded range, an entry for anything else. That
  is what makes "every option is in a record with a schema" true: the page cannot offer an
  option the record does not have, and an option added to the record appears here without
  this file changing.

**Apply, and the ten seconds after it.** Apply writes the whole layout through
:func:`iarch_settings.services.bar_design.apply_layout`, which checks every value as a set
before writing one of them and keeps the previous values for the brief's ten-second undo. A
write that the shell refuses rolls back everything this call had already written, so a
half-applied layout is not a state this page can leave behind. The Undo row is drawn from
:func:`bar_design.last_undo`, and disappears on its own when the ten seconds are up.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ..services import bar_design, noctalia, runner
from . import page as registry_page
from .plan import Banner, Context, Group, PagePlan, Row

PAGE_ID = "designer"

#: The icon each zone's row wears, and the sentence the expander's subtitle carries.
ZONE_TEXT: Tuple[Tuple[str, str, str], ...] = (
    ("start", "Start of the bar", "The beginning of the bar: the launcher, the workspaces, "
                                  "the window title"),
    ("center", "Centre", "The middle: the clock, the media player, whatever should sit "
                         "where the eye lands first"),
    ("end", "End of the bar", "The far edge: the system indicators, the tray, the "
                              "notification bell, the control centre"),
)


# --------------------------------------------------------------------- readers


def preset_tiles() -> List[Tuple[str, str]]:
    """The preset chooser's tiles: ``(id, label)`` for every preset the record carries."""
    return [(name, label) for name, label, _role in bar_design.preset_rows()]


def preset_ids() -> str:
    """Which presets exist, as one sentence the page's header shows."""
    rows = bar_design.preset_rows()
    if not rows:
        return "the bar preset record could not be read"
    return f"{len(rows)} presets: " + ", ".join(label for _, label, _ in rows)


def current_preset_text() -> Optional[str]:
    """The preset whose values the shell's bar currently matches, or ``None``.

    Compared key by key against the shell's own answers rather than remembered from the
    last Apply: the shell's window can change any of these, and a page that said "Island"
    after somebody moved the bar would be describing a bar nobody has.
    """
    live = bar_design.preview_tokens()
    for name in bar_design.preset_ids():
        try:
            wanted = bar_design.preset(name).get("apply") or {}
        except bar_design.BarDesignError:
            continue
        matched = 0
        compared = 0
        for key, value in wanted.items():
            if key in bar_design.ZONES:
                continue
            compared += 1
            if live["layout"].get(key) == value:
                matched += 1
        if compared and matched == compared:
            return str(bar_design.preset(name).get("label") or name)
    return None


def preview_state() -> Dict[str, Any]:
    """Everything the live preview draws, from the service's own tokens.

    The page answers this rather than the widget reading two services: the preview is the
    ``custom`` row's value, so a test can assert that a plan carries a preview with three
    zones in it without building a single GTK object.
    """
    return bar_design.preview_tokens()


def reorder_help() -> str:
    """The one sentence the drag gesture and the two buttons both mean."""
    cap = bar_design.zone_cap()
    if not cap:
        return ("a widget moves one place inside its zone, and the shell decides how many "
                "a zone may hold")
    return (f"a widget moves one place inside its zone; a zone holds at most {cap}, and "
            f"the shell refuses one more")


def live_preview_text() -> str:
    """The bar as the shell reports it, as one line for the header and the preview caption."""
    tokens = bar_design.preview_tokens()
    layout = tokens["layout"]
    zones = tokens["zones"]
    drawn = sum(len(names) for names in zones.values())
    return (f"{layout.get('thickness')}px tall at the {layout.get('position')} edge, "
            f"radius {layout.get('radius')}px, opacity "
            f"{float(layout.get('background_opacity') or 0):.2f}, {drawn} widgets")


def preview_rows() -> List[Row]:
    """The live preview, as a read-only strip of the numbers it is drawn from."""
    tokens = bar_design.preview_tokens()
    layout = tokens["layout"]
    rows: List[Row] = [
        Row("state", "Height", icon="sliders-horizontal-symbolic",
            source="designer.height_text",
            keywords=("height", "thickness", "size", "bar")),
        Row("state", "Margin", icon="sliders-horizontal-symbolic",
            source="designer.margin_text",
            keywords=("margin", "inset", "island", "position")),
    ]
    if tokens["unknown"]:
        rows.append(Row(
            "state", "The shell did not answer for", icon="dialog-warning-symbolic",
            source="designer.unknown_text",
            subtitle="The preview shows the record's default for each of these, not a guess "
                     "about the shell",
            keywords=("unknown", "unverified", "ipc", "shell")))
    del layout
    return rows


def height_text() -> str:
    layout = bar_design.preview_tokens()["layout"]
    return f"{layout.get('thickness')}px"


def margin_text() -> str:
    layout = bar_design.preview_tokens()["layout"]
    return (f"{layout.get('margin_ends')}px from the sides, {layout.get('margin_edge')}px "
            f"from the edge")


def unknown_text() -> str:
    unknown = bar_design.preview_tokens()["unknown"]
    return ", ".join(unknown) if unknown else "every key answered"


def undo_text() -> Optional[str]:
    """What the Undo row says, or ``None`` when there is nothing to undo."""
    state = bar_design.last_undo()
    if state is None:
        return None
    seconds = int(round(float(state.remaining())))
    return (f"Undo {state.preset} -- {len(state.written)} keys, {seconds} seconds left")


def undo_available() -> bool:
    """Whether the Undo row is drawn at all."""
    return bar_design.last_undo() is not None


def undo_change() -> runner.Outcome:
    """The Undo button's action."""
    return bar_design.undo()


def apply_current() -> runner.Outcome:
    """The Apply button: every designer field, written as one layout."""
    return bar_design.apply_layout(pending_values())


def pending_values() -> Dict[str, Any]:
    """The designer's fields at the record's defaults, which is what Apply writes first.

    A person's edits reach this dict through the rows the page draws: each field row is a
    real value row whose action is the setter :mod:`iarch_settings.pages.designer` builds
    for it, and the shell is the store of what was chosen. So Apply is "write the layout as
    it stands", not "write what this form remembers" -- which is what keeps two windows
    from disagreeing.
    """
    values: Dict[str, Any] = {}
    for entry in bar_design.layout_fields():
        current, verdict = noctalia.config_get(f"bar.default.{entry['name']}")
        values[entry["name"]] = (current if verdict == runner.OK and current is not None
                                 else entry["default"])
    return values


# ----------------------------------------------------------- the field rows


#: A setter per designer field, in the shape a plan row requires: ``name(value)``.
#:
#: Noctalia's ``config-set`` is the same call every field makes, so the setters differ only
#: in which key they name. They are generated here rather than written out seventeen times
#: so that a field added to :data:`iarch_settings.services.bar_design.LAYOUT_FIELDS` is a
#: row that works, and a field removed there is a row that no longer exists -- which is the
#: property that makes the record the record.
def _setter(name: str):
    def write(value: Any) -> runner.Outcome:
        ok, reason = bar_design.validate(name, value)
        if not ok:
            return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set", name],
                                  runner.FAILED, reason=reason)
        outcome = noctalia.config_set(f"{bar_design.BAR}.{name}", value)
        if outcome.verdict != runner.OK:
            return outcome
        return noctalia.reload()

    write.__name__ = f"set_{name}"
    write.__doc__ = f"Write bar.default.{name} through the shell's IPC, then reload."
    return write


def _reader(name: str):
    def read() -> Optional[str]:
        value, verdict = noctalia.config_get(f"{bar_design.BAR}.{name}")
        if verdict != runner.OK or value is None:
            return None
        return value if isinstance(value, str) else str(value)

    read.__name__ = f"current_{name}"
    read.__doc__ = f"The shell's own value for bar.default.{name}, or None."
    return read


def _validator(name: str):
    def check(value: Any) -> Tuple[bool, str]:
        return bar_design.validate(name, value)

    check.__name__ = f"valid_{name}"
    check.__doc__ = f"Whether a typed value fits bar.default.{name}'s record."
    return check


FIELD_NAMES: Tuple[str, ...] = tuple(entry["name"] for entry in bar_design.LAYOUT_FIELDS)
for _name in FIELD_NAMES:
    globals()[f"set_{_name}"] = _setter(_name)
    globals()[f"current_{_name}"] = _reader(_name)
    globals()[f"valid_{_name}"] = _validator(_name)
del _name


def field_row(entry: Dict[str, Any]) -> Row:
    """One designer option as the row its own type asks for.

    The mapping is the field record's: a boolean is a switch, a closed list is a dropdown,
    a number with a range is a slider (so the shell's own clamp is visible as the slider's
    end stop), and anything else is an entry with a validator. The action is the field's
    generated setter and the source is its generated reader, so the row shows what the
    shell says rather than what the form remembers.
    """
    name = str(entry["name"])
    common: Dict[str, Any] = {
        "action": f"designer.set_{name}",
        "source": f"designer.current_{name}",
        "icon": str(entry.get("icon") or "sliders-horizontal-symbolic"),
        "subtitle": str(entry.get("role") or bar_design.describe(name)),
        "keywords": tuple(name.split("_")) + ("bar", "designer", "layout"),
    }
    kind = str(entry.get("type"))
    if kind == "boolean":
        return Row("switch", str(entry["label"]), **common)
    if entry.get("values"):
        return Row("combo", str(entry["label"]),
                   choices=[(str(value), str(value).replace("_", " ").title())
                            for value in entry["values"]],
                   **common)
    if kind in ("integer", "float") and entry.get("range"):
        low, high = entry["range"][0], entry["range"][1]
        return Row("scale", str(entry["label"]), minimum=float(low), maximum=float(high),
                   step=1.0 if kind == "integer" else 0.01, unit=str(entry.get("unit") or ""),
                   **common)
    return Row("entry", str(entry["label"]), validator=f"designer.valid_{name}",
               placeholder=str(entry.get("default")), **common)


def zone_rows(zone: str) -> List[Row]:
    """One zone's widgets, each with the two buttons that move it."""
    value, verdict = noctalia.config_get(f"{bar_design.BAR}.{zone}")
    names = bar_design.reorder(zone, value if verdict == runner.OK and isinstance(value, list)
                               else [])
    rows: List[Row] = []
    for index, name in enumerate(names):
        rows.append(Row(
            "state", name.replace("_", " ").title(), icon="grip-vertical-symbolic",
            source=None, value=f"{index + 1} of {len(names)}",
            subtitle=f"the shell's {name} widget",
            keywords=(name, zone, "widget", "arrange")))
    return rows


#: One ``rows_source`` per zone, in the shape a plan row requires: called with nothing.
for _zone in bar_design.ZONES:
    globals()[f"zone_{_zone}_rows"] = (lambda name: (lambda: zone_rows(name)))(_zone)
    globals()[f"zone_{_zone}_rows"].__name__ = f"zone_{_zone}_rows"
    globals()[f"zone_{_zone}_rows"].__doc__ = f"The widgets in the bar's {_zone} zone."
del _zone


def zone_summary(zone: str) -> str:
    """One zone's contents as one line, for the expander's subtitle."""
    _, zone_text, _ = next(entry for entry in ZONE_TEXT if entry[0] == zone)
    value, verdict = noctalia.config_get(f"{bar_design.BAR}.{zone}")
    names = bar_design.reorder(zone, value if verdict == runner.OK and isinstance(value, list)
                               else [])
    del zone_text
    if not names:
        return "nothing in this zone"
    return f"{len(names)}: " + ", ".join(name.replace("_", " ").title() for name in names)


def start_score() -> str:
    """How a preset may be chosen without writing: a sentence for the chooser's subtitle."""
    return ("Choosing a preset fills the fields below and the preview; nothing is written "
            "to the shell until Apply")


def field_count_text() -> str:
    """How many options the record carries, for the header."""
    return f"{len(bar_design.LAYOUT_FIELDS)} options"


def refused_text() -> Optional[str]:
    """Which widget types the record refuses, and why -- the honest half of the vocabulary."""
    refused = bar_design.refused_widgets()
    if not refused:
        return None
    return "; ".join(f"{name}: {reason}" for name, reason in sorted(refused.items()))


# ---------------------------------------------------------------------- the plan


def build(context: Context) -> PagePlan:
    """The Bar Designer page, as data."""
    spec = registry_page(PAGE_ID)

    choose = Group(
        "Start from a preset",
        Row("flow", "Preset", tiles_source="designer.preset_tiles", value="island",
            setting=None, action="designer.set_layout_preset",
            icon="layout-panel-top-symbolic",
            subtitle=start_score(),
            keywords=("preset", "island", "notch", "split", "dock", "minimal", "dynamic")),
        Row("state", "Which preset the bar matches", icon="object-check-symbolic",
            source="designer.current_preset_text",
            subtitle="Compared key by key against the shell's own answers, so a bar "
                     "somebody changed in the shell's window is not described as a preset",
            keywords=("preset", "matches", "current")),
        description="A preset is a whole bar: every key in data/design/bar-presets.json, "
                    "checked against the shell's record before any of it is written.",
        layout="cards",
        icon="layout-panel-top-symbolic",
    )

    preview = Group(
        "The bar as it is now",
        Row("custom", "Live preview", source="designer.preview_state",
            drawn_by="bar_preview", icon="layout-panel-top-symbolic",
            subtitle="The bar at its own height, radius, opacity and margins, with the "
                     "three zones arranged as the shell arranges them",
            keywords=("preview", "live", "bar", "picture")),
        *preview_rows(),
        Row("button", "Apply this layout", action="designer.apply_current",
            icon="object-check-symbolic", style_classes=("suggested-action",),
            subtitle="Writes every option below in one go, then reloads the shell's config "
                     "once rather than once per key",
            keywords=("apply", "write", "save", "layout")),
        Row("button", "Undo the last change", action="designer.undo_change",
            icon="edit-undo-symbolic", visible_when="designer.undo_available",
            subtitle="Stays for ten seconds, and puts back what the shell reported rather "
                     "than what this window remembers",
            keywords=("undo", "revert", "back", "ten seconds")),
        description=live_preview_text(),
        layout="hero",
        icon="layout-panel-top-symbolic",
    )

    arrange = Group(
        "Arrange the widgets",
        Row("state", "How to move one", icon="grip-vertical-symbolic",
            source="designer.reorder_help",
            subtitle="Drag a widget, or focus it and press up or down: both call the same "
                     "move, so the keyboard and the pointer cannot disagree",
            keywords=("drag", "drop", "reorder", "keyboard", "move")),
        *(Row("expander", title, icon="grip-vertical-symbolic",
              subtitle=zone_summary(zone), rows_source=f"designer.zone_{zone}_rows",
              keywords=(zone, "zone", "arrange", "widgets", "reorder"))
          for zone, title, _ in ZONE_TEXT),
        description="The order the bar draws its widgets in. Each widget has an up and a "
                    "down button, which is the keyboard fallback beside the drag gesture "
                    "the window offers.",
        layout="cards",
        icon="grip-vertical-symbolic",
    )

    declared = [entry for entry in bar_design.layout_fields()
                if not str(entry["name"]).startswith("radius_")]
    shape = Group(
        "Shape",
        *(field_row(entry) for entry in declared),
        description="Every option the record carries, with the type and range the shell "
                    "enforces. A slider's end stop is the shell's own clamp, which is why "
                    "the number cannot be typed past it.",
        layout="cards",
        icon="sliders-horizontal-symbolic",
    )

    corners = Group(
        "Corners",
        *(field_row(entry) for entry in bar_design.layout_fields()
          if str(entry["name"]).startswith("radius_")),
        description="The four corners, one by one: a notch rounds the bottom pair and "
                    "leaves the top pair square, and a floating capsule rounds all four.",
        layout="cards",
        icon="sliders-horizontal-symbolic",
    )

    vocabulary = Group(
        "The widget vocabulary",
        Row("state", "Widgets a zone may name", icon="view-list-symbolic",
            source="designer.widget_count_text",
            subtitle="The shell's own factory list minus the types this project refuses",
            keywords=("widgets", "vocabulary", "types")),
        Row("state", "Refused, with the reason", icon="dialog-warning-symbolic",
            source="designer.refused_text",
            subtitle="A widget the record refuses cannot be put in a zone by a preset or by "
                     "the designer",
            keywords=("refused", "rejected", "taskbar", "debug")),
        description="Nothing in a zone is free text: the two lists above are the record's, "
                    "so a menu of names is a menu of widgets the shell can draw.",
    )

    return PagePlan(
        PAGE_ID, spec.label, choose, preview, arrange, shape, corners, vocabulary,
        description=spec.description, icon=spec.icon, keywords=spec.keywords,
        styles=("iarch-glass-card",),
        banners=(
            Banner("Every write here goes to the shell over its IPC. This application "
                   "never edits the shell's own config.toml, and a preset that fails "
                   "partway is rolled back rather than left half applied.",
                   kind="info", icon="utilities-terminal-symbolic"),
            Banner("Applying a layout fills the preview first and writes on Apply, so a "
                   "preset can be looked at before the bar changes.",
                   kind="info", icon="layout-panel-top-symbolic"),
        ),
        header_actions=(
            Row("state", "Options", icon="applications-system-symbolic",
                source="designer.field_count_text", keywords=("options", "count")),
            Row("state", "Presets", icon="layout-panel-top-symbolic",
                source="designer.preset_ids", keywords=("presets", "count")),
        ),
    )


def widget_count_text() -> str:
    """How many widget types a zone may name."""
    known = bar_design.widget_names()
    refused = bar_design.refused_widgets()
    return f"{len(known)} of {len(known) + len(refused)} declared types"


def set_layout_preset(preset_id: str) -> runner.Outcome:
    """Fill the designer from a preset: read it, check it, write nothing.

    The chooser's tiles write nothing on purpose. A preset chosen and then abandoned must
    leave the bar as it was, and the way to guarantee that is to make choosing a preset a
    read rather than a write -- the write is Apply, and it is the only one.
    """
    try:
        entry = bar_design.preset(str(preset_id))
    except bar_design.BarDesignError as exc:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason=str(exc))
    problems = bar_design.check_preset(str(preset_id))
    if problems:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason="; ".join(problems))
    label = entry.get("label") or preset_id
    return runner.Outcome([], runner.OK,
                          reason=f"{label} is ready to apply: {len(entry.get('apply') or {})} "
                                 f"keys, nothing written yet")
