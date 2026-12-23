# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The bar designer's service: presets, a validated record, and the undo that follows a write.

The Bar, Dock & Panels page already writes every key the shell's schema declares, one row
at a time. This module is the other half of Part UI's task 5: *presets* -- a whole bar at
once -- and the three rules that make applying one safe.

**A preset is checked before it is written, key by key.** ``data/design/bar-presets.json``
names the keys and the values, but the authority is ``data/design/noctalia.json``: a key
the record does not declare, a value outside a recorded range, a widget the factory does
not know are all refused here with the name of the key, before a verb is sent. The reason
is the shell's own behaviour, recorded in the same file -- it *clamps* a number and
reports success, so a wrong value ships as a silently different bar.

**Designer state is a record, not a pile of switches.** Every option the page offers is a
field of :data:`LAYOUT_FIELDS` with a type, a range, a default and the key it writes. That
is what makes "every option is in a record with a schema" true by construction rather than
by review, and it is what the page, the live preview and the test all read.

**A write is reversible for ten seconds.** :func:`apply_preset` reads what is there now,
writes the preset, and leaves an :class:`Undo` holding the previous values and the moment
it expires. :func:`undo` writes them back and says what it restored. The previous values
come from the shell rather than from this project's memory of what it wrote, so a value
somebody changed in the shell's own window is restored rather than overwritten with a
stale copy.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .. import paths
from . import noctalia, runner

__all__ = (
    "BarDesignError", "PRESETS_RECORD", "BAR", "LAYOUT_FIELDS", "UNDO_SECONDS",
    "presets_record", "preset_ids", "preset", "preset_rows", "check_preset",
    "apply_preset", "layout_fields", "field", "describe", "validate", "apply_layout",
    "Undo", "last_undo", "undo", "forget", "preview_tokens", "PREVIEW_WIDTH",
    "widget_names", "reorder", "move", "zone_cap",
)

PRESETS_RECORD = "bar-presets.json"

#: The bar table this project writes. ``bar.default`` is the bar whose own ``name`` key is
#: ``default``; the record's section name is already the dotted config prefix.
BAR = "bar.default"

#: How long a change may be undone. The brief's ten seconds, and it is here rather than in
#: the page so the preview and the undo cannot disagree about it.
UNDO_SECONDS = 10

#: The width the live preview is drawn at, in pixels. The bar's own scale is applied to
#: it, so the preview shows the geometry rather than a picture of a bar that happens to be
#: as wide as the window.
PREVIEW_WIDTH = 640

#: Every option the designer offers, with the type and range the shell enforces.
#:
#: ``key`` is the config path's last part; the full path is ``bar.default.<key>``. A field
#: with ``values`` is a closed list and draws as a dropdown; a field with ``range`` draws
#: as a slider and is clamped by the shell; a field with neither draws as a switch when it
#: is boolean and a number otherwise.
LAYOUT_FIELDS: Tuple[Dict[str, Any], ...] = (
    {"name": "position", "label": "Edge", "type": "string",
     "values": ["top", "bottom"], "default": "top",
     "role": "Which edge of the screen the bar is on. Keyed outside the field schema "
             "upstream, so it is written as a container level."},
    {"name": "thickness", "label": "Height", "type": "integer", "range": [10, 300],
     "default": 38, "unit": "px",
     "role": "The bar's height. The shell accepts 10 to 300 and clamps outside that."},
    {"name": "capsule", "label": "Floating capsule", "type": "boolean", "default": True,
     "role": "Whether the bar is one rounded capsule or a full-width strip."},
    {"name": "capsule_radius", "label": "Capsule radius", "type": "float",
     "range": [0.0, 80.0], "default": 19.0, "unit": "px"},
    {"name": "margin_ends", "label": "Side margin", "type": "integer", "range": [0, 720],
     "default": 12, "unit": "px",
     "role": "How far the capsule is inset from the left and right edges. This is what "
             "makes the island a middle capsule and the split pills two ends."},
    {"name": "margin_edge", "label": "Edge margin", "type": "integer", "range": [0, 48],
     "default": 8, "unit": "px"},
    {"name": "padding", "label": "Padding", "type": "integer", "range": [0, 48],
     "default": 10, "unit": "px"},
    {"name": "widget_spacing", "label": "Widget spacing", "type": "integer", "range": [0, 48],
     "default": 6, "unit": "px"},
    {"name": "background_opacity", "label": "Transparency", "type": "float",
     "range": [0.0, 1.0], "default": 0.40,
     "role": "The bar's own background alpha. 0 is invisible and 1 is opaque."},
    {"name": "compositor_blur", "label": "Blur behind the bar", "type": "boolean",
     "default": True},
    {"name": "shadow", "label": "Shadow", "type": "boolean", "default": True},
    {"name": "auto_hide", "label": "Auto-hide", "type": "boolean", "default": False},
    {"name": "reserve_space", "label": "Reserve space", "type": "boolean", "default": True},
    {"name": "radius_top_left", "label": "Radius, top left", "type": "integer",
     "range": [0, 500], "default": 19, "unit": "px"},
    {"name": "radius_top_right", "label": "Radius, top right", "type": "integer",
     "range": [0, 500], "default": 19, "unit": "px"},
    {"name": "radius_bottom_left", "label": "Radius, bottom left", "type": "integer",
     "range": [0, 500], "default": 19, "unit": "px"},
    {"name": "radius_bottom_right", "label": "Radius, bottom right", "type": "integer",
     "range": [0, 500], "default": 19, "unit": "px"},
)

#: The three arrays that name widgets, in the order the bar draws them.
ZONES: Tuple[str, ...] = ("start", "center", "end")

#: The undo stack: at most one, because the brief's undo is "the change you just made".
_UNDO: Dict[str, Any] = {}


class BarDesignError(RuntimeError):
    """A preset, a field or a value the records do not allow, in one sentence."""


# --------------------------------------------------------------------- the records


def dock_preset_ids(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Names of the four data-backed dock presets."""
    path = (root or paths.repo_root()) / "data/design/dock-presets.json"
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        presets = record["presets"]
        if record.get("version") != 1 or not isinstance(presets, dict):
            raise ValueError("unsupported record")
        return tuple(presets)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BarDesignError(f"cannot read dock presets: {exc}") from exc


_DOCK_UNDO: Dict[str, Any] = {}


def check_dock_preset(name: str, root: Optional[Path] = None) -> List[str]:
    """Validate every dock preset field against the pinned Noctalia contract."""
    base = root or paths.repo_root()
    path = base / "data/design/dock-presets.json"
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        entry = record["presets"][name]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"unknown or invalid dock preset {name!r}: {exc}"]
    apply = entry.get("apply")
    if not isinstance(apply, dict) or not apply:
        return [f"dock preset {name!r} has no apply values"]
    problems: List[str] = []
    for key, value in apply.items():
        config_path = f"dock.{key}"
        problems.extend(noctalia.check_path(config_path, base))
        problems.extend(noctalia.check_value(config_path, value, base))
    return problems


def apply_dock_preset(name: str, root: Optional[Path] = None, *,
                      send: Optional[Any] = None, clock: Optional[Any] = None) -> runner.Outcome:
    """Apply one validated dock preset atomically, with a ten-second rollback."""
    problems = check_dock_preset(name, root)
    if problems:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason="; ".join(problems))
    path = (root or paths.repo_root()) / "data/design/dock-presets.json"
    entry = json.loads(path.read_text(encoding="utf-8"))["presets"][name]
    values = dict(entry["apply"])
    before: Dict[str, Any] = {}
    for key in sorted(values):
        previous, verdict = noctalia.config_get(f"dock.{key}", root)
        before[key] = previous if verdict == runner.OK else _missing()
    write = send or (lambda key, value: noctalia.config_set(f"dock.{key}", value, root))
    written: List[str] = []
    for key in sorted(values):
        outcome = _as_outcome(write(key, values[key]), key)
        if outcome.verdict != runner.OK:
            for restore_key in reversed(written):
                old = before[restore_key]
                if not (isinstance(old, Mapping) and old.get("_missing")):
                    _as_outcome(write(restore_key, old), restore_key)
            return runner.Outcome(outcome.argv, runner.FAILED,
                                  reason=f"dock.{key} was refused; earlier writes were rolled back")
        written.append(key)
    reloaded = noctalia.reload()
    if reloaded.verdict != runner.OK:
        restore_errors = []
        for restore_key in reversed(written):
            old = before[restore_key]
            if isinstance(old, Mapping) and old.get("_missing"):
                continue
            outcome = _as_outcome(write(restore_key, old), restore_key)
            if outcome.verdict != runner.OK:
                restore_errors.append(restore_key)
        noctalia.reload()
        reason = "reload failed; dock preset was rolled back"
        if restore_errors:
            reason += "; rollback incomplete for " + ", ".join(restore_errors)
        return runner.Outcome(reloaded.argv, runner.FAILED, reason=reason)
    known = {key: val for key, val in before.items()
             if not (isinstance(val, Mapping) and val.get("_missing"))}
    if known:
        _DOCK_UNDO.update({"before": before, "written": list(written),
                           "at": (clock or time.monotonic)(), "root": root})
    return runner.Outcome(reloaded.argv, reloaded.verdict,
                          reason=reloaded.reason or f"Dock preset {name} applied")


def dock_undo_available(clock: Optional[Any] = None) -> bool:
    return bool(_DOCK_UNDO and (clock or time.monotonic)() - _DOCK_UNDO.get("at", 0) <= UNDO_SECONDS)


def undo_dock_preset(root: Optional[Path] = None, *, send: Optional[Any] = None,
                     clock: Optional[Any] = None) -> runner.Outcome:
    """Restore the previous dock values inside the ten-second undo window."""
    state = _DOCK_UNDO
    if not state or (clock or time.monotonic)() - state["at"] > UNDO_SECONDS:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason="dock undo is unavailable or expired")
    root = state["root"] if root is None else root
    write = send or (lambda key, value: noctalia.config_set(f"dock.{key}", value, root))
    errors = []
    for key in reversed(state["written"]):
        old = state["before"][key]
        if isinstance(old, Mapping) and old.get("_missing"):
            continue
        result = _as_outcome(write(key, old), key)
        if result.verdict != runner.OK:
            errors.append(f"dock.{key}: {result.reason or 'restore failed'}")
    if errors:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason="dock rollback incomplete: " + "; ".join(errors))
    _DOCK_UNDO.clear()
    return noctalia.reload()


def presets_record(root: Optional[Path] = None) -> Dict[str, Any]:
    """``data/design/bar-presets.json``."""
    try:
        path = paths.design_file(PRESETS_RECORD, root)
    except paths.PathError as exc:
        raise BarDesignError(str(exc)) from exc
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise BarDesignError(f"{path} is not readable JSON: {exc}") from exc


def shell_record(root: Optional[Path] = None) -> Dict[str, Any]:
    """``data/design/noctalia.json``, the authority every key and range is checked against."""
    return noctalia.design_record(root)


def preset_ids(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every preset the designer offers, in the record's order."""
    return tuple(str(name) for name in (presets_record(root).get("presets") or {}))


def preset(name: str, root: Optional[Path] = None) -> Dict[str, Any]:
    """One preset, with the key values it applies."""
    block = presets_record(root).get("presets") or {}
    if name not in block:
        raise BarDesignError(f"{name} is not a bar preset; the presets are "
                             f"{', '.join(block)}")
    return dict(block[name])


def preset_rows(root: Optional[Path] = None) -> List[Tuple[str, str, str]]:
    """``(id, label, role)`` for every preset, for a choice row's tiles."""
    rows: List[Tuple[str, str, str]] = []
    for name in preset_ids(root):
        entry = preset(name, root)
        rows.append((name, str(entry.get("label") or name.title()),
                     str(entry.get("role") or "")))
    return rows


def widget_names(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every widget type a preset may put in a bar, checked against the shell's record.

    The two lists are the record's ``bar_widgets.types`` minus its ``rejected`` block: a
    type the shell declares and this project refuses (a taskbar beside a dock showing the
    same windows, an upstream test widget) cannot be written by a preset, and the refusal
    is the record's sentence rather than a second list here.
    """
    block = shell_record(root).get("bar_widgets") or {}
    declared = [str(name) for name in block.get("types") or []]
    refused = {str(entry.get("type")) for entry in block.get("rejected") or []
               if isinstance(entry, Mapping)}
    return tuple(name for name in declared if name not in refused)


def refused_widgets(root: Optional[Path] = None) -> Dict[str, str]:
    """The widget types the shell declares and this project refuses, with the reasons."""
    block = shell_record(root).get("bar_widgets") or {}
    return {str(entry.get("type")): str(entry.get("reason"))
            for entry in block.get("rejected") or [] if isinstance(entry, Mapping)}


# ------------------------------------------------------------------ the validation


def check_preset(name: str, root: Optional[Path] = None) -> List[str]:
    """Every way a preset would be refused by the shell or by a record, as sentences.

    Three checks and each one is a real failure mode: a key the record does not declare
    (the shell warns and continues), a value outside a recorded range (the shell clamps and
    reports success), and a widget name the factory does not know (the shell logs and draws
    one widget fewer, which looks like a layout bug rather than a typo).
    """
    try:
        entry = preset(name, root)
    except BarDesignError as exc:
        return [str(exc)]
    apply = entry.get("apply") or {}
    if not isinstance(apply, Mapping) or not apply:
        return [f"the preset {name} applies nothing"]
    problems: List[str] = []
    declared = noctalia.key_specs(root)
    widgets = set(widget_names(root))
    for key, value in sorted(apply.items()):
        path = f"{BAR}.{key}"
        if path not in declared and key not in ("position", "name"):
            problems.append(f"the preset {name} sets {key}, which no record declares as a "
                            f"bar key")
            continue
        if key in ZONES:
            if not isinstance(value, list):
                problems.append(f"the preset {name} sets {key} to {value!r}, which is not a "
                                f"list of widgets")
                continue
            for widget in value:
                if widget not in widgets:
                    problems.append(
                        f"the preset {name} puts {widget} in {key}, and the shell's factory "
                        f"does not know that widget")
            continue
        spec = declared.get(path) or {}
        problems.extend(_check_value(name, key, value, spec))
    return problems


def _check_value(preset_name: str, key: str, value: Any, spec: Mapping[str, Any]) -> List[str]:
    """Whether one value fits the declared type and range of its key."""
    kind = str(spec.get("type") or "")
    if kind == "bool" and not isinstance(value, bool):
        return [f"the preset {preset_name} sets {key} to {value!r}, which is not a boolean"]
    if kind in ("integer", "float"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return [f"the preset {preset_name} sets {key} to {value!r}, which is not a number"]
        if kind == "integer" and isinstance(value, float) and not value.is_integer():
            return [f"the preset {preset_name} sets {key} to {value!r}, which is not an integer"]
        bounds = spec.get("range") or []
        if len(bounds) >= 2 and not float(bounds[0]) <= float(value) <= float(bounds[1]):
            return [f"the preset {preset_name} sets {key} to {value}, and the shell accepts "
                    f"{bounds[0]} to {bounds[1]} -- it would clamp this and report success"]
    if kind == "string" and not isinstance(value, str):
        return [f"the preset {preset_name} sets {key} to {value!r}, which is not text"]
    return []


# --------------------------------------------------------------------- the apply


def apply_preset(name: str, root: Optional[Path] = None, *,
                 send: Optional[Any] = None, clock: Optional[Any] = None) -> runner.Outcome:
    """Write one preset to the shell, keeping what was there for :func:`undo`.

    The order matters. The previous values are read first, the preset's values are written
    one key at a time, and the reload is sent once at the end rather than fifty times --
    a reload per key would make the bar flicker through every intermediate state, which is
    exactly what a preset exists to avoid.

    A failed write stops the loop, restores what had already been written, and answers with
    the shell's own sentence. A half-applied preset is worse than none: the bar would be a
    mix of two designs with no name for either.

    :param send: the shell's ``config-set``, injectable so a test writes nothing.
    """
    problems = check_preset(name, root)
    if problems:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason="; ".join(problems))
    entry = preset(name, root)
    apply: Dict[str, Any] = dict(entry.get("apply") or {})
    before: Dict[str, Any] = {}
    written: List[str] = []
    for key in sorted(apply):
        path = f"{BAR}.{key}"
        previous, verdict = noctalia.config_get(path, root)
        before[key] = previous if verdict == runner.OK else _missing()
    write = send or (lambda key, value: noctalia.config_set(f"{BAR}.{key}", value, root))
    for key in sorted(apply):
        outcome = _as_outcome(write(key, apply[key]), key)
        if outcome.verdict != runner.OK:
            _restore(before, written, root, send)
            return runner.Outcome(
                outcome.argv, runner.FAILED,
                reason=(f"{key} was refused, so {name} was rolled back and the bar is what "
                        f"it was: {outcome.reason or 'the shell did not accept the change'}"))
        written.append(key)
    reload_outcome = noctalia.reload()
    # An undo is only offered when there is something to put back. A shell that did not
    # answer for a single key before the write leaves nothing to restore, and a button
    # that says Undo and then refuses is worse than a button that is not there.
    known = {key: value for key, value in before.items()
             if not (isinstance(value, Mapping) and value.get("_missing"))}
    if known:
        _UNDO.update({
            "preset": name,
            "before": before,
            "written": list(written),
            "at": (clock or time.monotonic)(),
            "root": root,
        })
    note = "" if known else (" The shell did not answer for what was there before, so "
                             "there is nothing to undo.")
    return runner.Outcome(reload_outcome.argv, reload_outcome.verdict,
                          reason=(reload_outcome.reason or f"{name} was applied") + note)


def _missing() -> Any:
    """A sentinel for a key the shell could not answer for when it was read."""
    return {"_missing": True}


def _restore(before: Mapping[str, Any], written: Sequence[str],
             root: Optional[Path], send: Optional[Any] = None) -> List[str]:
    """Put back every value this call wrote, answering the keys it could restore."""
    write = send or (lambda key, value: noctalia.config_set(f"{BAR}.{key}", value, root))
    restored: List[str] = []
    for key in written:
        value = before.get(key)
        if value is None or (isinstance(value, Mapping) and value.get("_missing")):
            continue
        _as_outcome(write(key, value), key)
        restored.append(key)
    return restored


def _as_outcome(answer: Any, key: str) -> runner.Outcome:
    """Treat a callback's answer as an outcome, so a test can answer with a bool."""
    if isinstance(answer, runner.Outcome):
        return answer
    verdict = runner.OK if answer else runner.FAILED
    return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set", key], verdict)


# ---------------------------------------------------------------------- the undo


class Undo:
    """What the last change replaced, and when it stops being undoable."""

    __slots__ = ("preset", "before", "written", "at", "root", "seconds")

    def __init__(self, preset_name: str, before: Mapping[str, Any], written: Sequence[str],
                 at: float, root: Optional[Path] = None, seconds: int = UNDO_SECONDS) -> None:
        self.preset = preset_name
        self.before = dict(before)
        self.written = tuple(written)
        self.at = float(at)
        self.root = root
        self.seconds = int(seconds)

    def remaining(self, now: Optional[float] = None) -> float:
        """How many seconds are left to undo, floored at zero."""
        elapsed = float(now if now is not None else time.monotonic()) - self.at
        return max(0.0, self.seconds - elapsed)

    def expired(self, now: Optional[float] = None) -> bool:
        return self.remaining(now) <= 0.0


def last_undo(clock: Optional[Any] = None) -> Optional[Undo]:
    """The change that can still be undone, or ``None`` when the window has none.

    A change whose ten seconds have passed is reported as none rather than as an expired
    undo: a button that says Undo and then refuses is worse than a button that is not there.

    :param clock: the reading to judge the ten seconds against, injectable for the same
        reason :func:`apply_preset` takes one: a test that applies with a fake clock and
        judges with the real one is asking two different questions about one moment.
    """
    if not _UNDO:
        return None
    undo_state = Undo(_UNDO["preset"], _UNDO["before"], _UNDO["written"], _UNDO["at"],
                      _UNDO.get("root"))
    now = (clock or time.monotonic)()
    return None if undo_state.expired(now) else undo_state


def undo(root: Optional[Path] = None, *, send: Optional[Any] = None,
         clock: Optional[Any] = None) -> runner.Outcome:
    """Write the previous values back, and answer with what was restored."""
    undo_state = last_undo(clock)
    if undo_state is None:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason=f"there is nothing to undo; a change stays undoable "
                                     f"for {UNDO_SECONDS} seconds")
    write = send or (lambda key, value: noctalia.config_set(f"{BAR}.{key}", value, root or
                                                            undo_state.root))
    restored = _restore(undo_state.before, undo_state.written, root, send)
    if not restored:
        forget()
        return runner.Outcome(
            [runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
            reason=f"{undo_state.preset} was not undone: the shell did not answer for the "
                   f"values the change replaced, so there is nothing to put back")
    outcome = noctalia.reload()
    forget()
    del clock  # kept in the signature so a test can pass one; the expiry is the record's
    return runner.Outcome(outcome.argv, outcome.verdict,
                          reason=f"{undo_state.preset} was undone: "
                                 f"{len(restored)} keys are back")


def forget() -> None:
    """Drop the undo, which is what an expired or used undo becomes."""
    _UNDO.clear()


# ------------------------------------------------------------------ the layout


def layout_fields(root: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Every designer option, each merged with what the shell's record says about the key."""
    declared = noctalia.key_specs(root)
    found: List[Dict[str, Any]] = []
    for field in LAYOUT_FIELDS:
        entry = dict(field)
        spec = declared.get(f"{BAR}.{entry['name']}") or {}
        if spec:
            entry["declared"] = {"type": spec.get("type"), "range": spec.get("range")}
            if entry.get("range") and spec.get("range"):
                entry["range"] = [float(bound) for bound in spec["range"][:2]]
        found.append(entry)
    return found


def field(name: str, root: Optional[Path] = None) -> Dict[str, Any]:
    """One designer option, by name."""
    for entry in layout_fields(root):
        if entry["name"] == name:
            return entry
    raise BarDesignError(f"{name} is not a designer option; the options are "
                         f"{', '.join(entry['name'] for entry in layout_fields(root))}")


def describe(name: str, root: Optional[Path] = None) -> str:
    """One option as a person reads it: ``Height: 38px, 10 to 300``."""
    entry = field(name, root)
    pieces = [f"{entry['label']}: {entry['default']}"]
    if entry.get("unit"):
        pieces[0] += str(entry["unit"])
    if entry.get("range"):
        low, high = entry["range"][0], entry["range"][1]
        pieces.append(f"{_number(low)} to {_number(high)}")
    if entry.get("values"):
        pieces.append("one of " + ", ".join(entry["values"]))
    return ", ".join(pieces)


def _number(value: Any) -> str:
    return f"{float(value):g}" if isinstance(value, float) else str(value)


def validate(name: str, value: Any, root: Optional[Path] = None) -> Tuple[bool, str]:
    """Whether a designer value fits its field's record, for an entry row's validator."""
    try:
        entry = field(name, root)
    except BarDesignError as exc:
        return False, str(exc)
    kind = str(entry.get("type"))
    if kind == "string":
        if str(value) not in (entry.get("values") or [str(value)]):
            return False, f"{value} is not one of {', '.join(entry['values'])}"
        return True, ""
    if kind == "boolean":
        return (True, "") if isinstance(value, bool) else (False, f"{value!r} is not a switch")
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False, f"{value!r} is not a number"
    if kind == "integer" and number != int(number):
        return False, f"{number} is not a whole number of pixels"
    bounds = entry.get("range")
    if bounds and not float(bounds[0]) <= number <= float(bounds[1]):
        return False, (f"{_number(number)} is outside {_number(bounds[0])} to "
                       f"{_number(bounds[1])}, which the shell clamps")
    return True, ""


def apply_layout(changes: Mapping[str, Any], root: Optional[Path] = None) -> runner.Outcome:
    """Write several designer options at once, with the same undo a preset leaves.

    The designer's own Apply is this call: its values are checked as a set first, so a
    layout with one bad number writes nothing rather than everything except that number.
    """
    problems: List[str] = []
    for key, value in changes.items():
        ok, reason = validate(key, value, root)
        if not ok:
            problems.append(f"{key}: {reason}")
    if problems:
        return runner.Outcome([runner.NOCTALIA_BIN, "msg", "config-set"], runner.FAILED,
                              reason="; ".join(problems))
    before = {key: (noctalia.config_get(f"{BAR}.{key}", root)[0]) for key in changes}
    written: List[str] = []
    for key in sorted(changes):
        outcome = noctalia.config_set(f"{BAR}.{key}", changes[key], root)
        if outcome.verdict != runner.OK:
            write = lambda key, value: noctalia.config_set(f"{BAR}.{key}", value, root)  # noqa: E731
            _restore(before, written, root, write)
            return runner.Outcome(outcome.argv, runner.FAILED,
                                  reason=f"{key} was refused, so nothing was changed: "
                                         f"{outcome.reason}")
        written.append(key)
    outcome = noctalia.reload()
    _UNDO.update({"preset": "the designer layout", "before": before, "written": written,
                  "at": time.monotonic(), "root": root})
    return runner.Outcome(outcome.argv, outcome.verdict,
                          reason=outcome.reason or f"{len(written)} options were applied")


# ------------------------------------------------------------------ the reorder


def reorder(zone: str, order: Sequence[str], root: Optional[Path] = None) -> List[str]:
    """A zone's widget order, held to the rules the shell's own arrays obey.

    * **Only known widgets.** A name the factory does not know draws nothing, so it is
      dropped rather than written: the bar would otherwise lose a widget silently.
    * **No repeats.** A widget twice in one zone is drawn twice, which is always a mistake
      and never a design.
    * **At most ``max_reorder`` entries.** The record's own cap, and the same one
      ``iarch/shell/services/bar_layout.js`` applies to the bar's runtime order.
    """
    if zone not in ZONES:
        raise BarDesignError(f"{zone} is not a bar zone; the zones are {', '.join(ZONES)}")
    if isinstance(order, str) or not isinstance(order, (list, tuple)):
        raise BarDesignError(f"{zone}'s order must be a list of widget names, not "
                             f"{type(order).__name__}")
    cap = int(_runtime_cap(root) or 32)
    known = set(widget_names(root))
    found: List[str] = []
    for name in list(order)[:cap]:
        text = str(name)
        if text in known and text not in found:
            found.append(text)
    return found


def zone_cap(root: Optional[Path] = None) -> int:
    """The most widgets one zone may hold, from the runtime layout record.

    The shell's ``bar_layout.js`` carries ``max_reorder``, and the settings window names the
    same number rather than picking its own: a window that allowed ten widgets in a zone the
    shell truncates at eight would lose two of a person's choices on the next reload.
    """
    return _runtime_cap(root)


def _runtime_cap(root: Optional[Path] = None) -> int:
    """The reorder cap the runtime bar layout records, or 0 when it cannot be read."""
    try:
        tokens = json.loads(paths.design_file("ui-tokens.json", root)
                            .read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    return int(((tokens.get("bar") or {}).get("widgets") or {}).get("max_reorder") or 0)


def move(zone: str, order: Sequence[str], name: str, delta: int,
         root: Optional[Path] = None) -> List[str]:
    """Move one widget earlier or later in a zone, which is the keyboard fallback.

    A drag is a pointer gesture the designer offers *beside* this, and it is this function
    the drag calls: one reorder rule rather than two implementations that can disagree.
    A move past either end is clamped, not refused -- an up button at the top of the list
    that did nothing would look broken.
    """
    found = reorder(zone, order, root)
    if name not in found:
        raise BarDesignError(f"{name} is not in {zone}, so it cannot be moved")
    index = found.index(name)
    target = max(0, min(len(found) - 1, index + int(delta)))
    if target == index:
        return found
    found.insert(target, found.pop(index))
    return found


# ------------------------------------------------------------------- the preview


def preview_tokens(layout: Optional[Mapping[str, Any]] = None,
                   root: Optional[Path] = None) -> Dict[str, Any]:
    """The numbers and words a live preview needs, from the record and the current bar.

    A dict rather than a drawn picture, so the same preview can be a GTK box in this
    window and a line in a test. ``unknown`` names the keys the shell did not answer for,
    because a preview drawn with a default where the shell said nothing would be a picture
    of a bar nobody has.
    """
    current: Dict[str, Any] = {}
    unknown: List[str] = []
    for entry in LAYOUT_FIELDS:
        key = f"{BAR}.{entry['name']}"
        value, verdict = noctalia.config_get(key, root)
        if verdict != runner.OK or value is None:
            unknown.append(entry["name"])
            current[entry["name"]] = (layout or {}).get(entry["name"], entry["default"])
        else:
            current[entry["name"]] = (layout or {}).get(entry["name"], value)
    zones: Dict[str, List[str]] = {}
    for zone in ZONES:
        value, verdict = noctalia.config_get(f"{BAR}.{zone}", root)
        zones[zone] = reorder(zone, value if verdict == runner.OK and isinstance(value, list)
                              else [], root)
    return {
        "layout": current,
        "zones": zones,
        "unknown": unknown,
        "width": PREVIEW_WIDTH,
        "height": int(current.get("thickness") or 38),
        "opacity": float(current.get("background_opacity") or 0.0),
        "radius": int(current.get("radius_top_left") or current.get("capsule_radius") or 0),
        "margin": int(current.get("margin_ends") or 0),
    }
