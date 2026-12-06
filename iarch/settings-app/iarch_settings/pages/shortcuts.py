# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The Shortcuts page: the table, and a plain statement that it is a table.

The shortcut *system* -- the overlay behind ``Super+H``, searchable, in glass -- is
Part 7 of this project, and ``docs/ROADMAP.md:205-211`` says so. What exists today is
the truth that overlay will be drawn from, and since Part 5 the pipeline runs the
other way round than it used to. ``data/keybinds.default.json`` is the source: it holds
one entry per bind with its key, its action and its description, and ``iarch-keybinds``
renders ``.config/hypr/generated/keybinds.lua`` from it. ``tools/render_shortcuts.py``
renders the same JSON into ``docs/SHORTCUTS.md``. One source, two renderings, and the
Lua is now downstream of the data rather than upstream of it.

It was read-only for a reason: the binds reach the compositor as a generated Lua file,
so the thing a person edits is the record -- not the file the session reads -- and
choosing a key also means choosing one that is not already taken. That second half is
the collision check ``iarch-keybinds`` already makes, and the honest way to get it onto
this page is to call the tool rather than to write a second checker here. So the page
edits through ``services/keybinds.py``: a key, a modifier layer, a description, on or
off, back to what ships -- and every refusal is the tool's own sentence, because it
validated the map and this page never did.

The one thing the page still cannot do is press a key and watch what it caught. A
recorder -- press the combination, read it off the compositor -- needs a live session
and is recorded as the open half of this row in ``docs/UNVERIFIED.md`` (``KB-16``).

Nothing is parsed out of the Lua file at draw time. The page reads the JSON record,
which is the same file the generated Lua and the documentation are rendered from, so a
table here and a table in ``docs/SHORTCUTS.md`` cannot disagree unless one of them is
stale -- and the row that names the source names the command that regenerates it.

The bindings the record reserves get their own group. Those are the keys the
documentation marks as not-bound-yet so that Part 7 does not reassign one by accident,
and showing them next to the real binds, marked as planned, is what stops a person
looking for ``Super+H`` and concluding it is broken.
"""
from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional, Tuple

from .. import paths
from ..services import keybinds as keybind_service
from . import page as registry_page
from .plan import Banner, Context, Group, PagePlan, Row

PAGE_ID = "shortcuts"

RECORD = "keybinds.default.json"
DOCUMENT = "docs/SHORTCUTS.md"
SOURCE = ".config/hypr/generated/keybinds.lua"

#: A status the record gives a binding that is not ``bound``. Version 1 of the
#: record carried a ``status`` of "bound" or "reserved"; version 2 -- the source
#: ``iarch-keybinds`` renders the session from -- carries ``enabled`` and an action
#: whose type is ``none`` for a reserved key instead. ``BOUND`` is kept because the
#: planned group's copy still reads naturally around it, and the two helpers below
#: are what the page actually asks.
BOUND = "bound"


def key_string(item: Dict[str, Any]) -> str:
    """The combination the way a person reads it: modifiers then the key.

    Version 2 stores ``mods`` and ``key`` apart rather than one ``keys`` string, so
    that a rebind changes the key without touching the modifiers and an override
    file can carry the difference. This page joins them back for display.
    """
    return " + ".join(list(item.get("mods") or []) + [str(item.get("key") or "")])


def is_bound(item: Dict[str, Any]) -> bool:
    """Whether the session really binds this key, in the version-2 record."""
    action = item.get("action") or {}
    return bool(item.get("enabled")) and action.get("type") != "none"


# --------------------------------------------------------------------- readers


def record() -> Dict[str, Any]:
    """``data/keybinds.default.json``, parsed."""
    try:
        return json.loads(paths.data_file(RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def bindings() -> List[Dict[str, Any]]:
    """Every binding the record carries, in the record's own order."""
    found = record().get("bindings")
    return [item for item in found if isinstance(item, dict)] if isinstance(found, list) else []


def bound_bindings() -> List[Dict[str, Any]]:
    """The bindings that are really bound in the session."""
    return [item for item in bindings() if is_bound(item)]


def planned_bindings() -> List[Dict[str, Any]]:
    """The bindings the record reserves but the session does not have yet."""
    return [item for item in bindings() if not is_bound(item)]


def categories() -> List[str]:
    """The record's own categories, in the order they first appear.

    Ordered by first appearance rather than sorted, because the extractor writes them
    in the order the Lua file declares its sections and that order is the one the
    documentation prints -- so this page, the document and the source file all read the
    same way down.
    """
    found: List[str] = []
    for item in bound_bindings():
        category = str(item.get("category") or "Other")
        if category not in found:
            found.append(category)
    return found


def modifier_text() -> str:
    """What the record says the main modifier is, in words a person can find on a keyboard."""
    modifier = str(record().get("modifier") or "SUPER")
    return (f"{modifier} is the Super key -- the Windows key on most keyboards, Command "
            f"on an Apple one")


def action_text(item: Dict[str, Any]) -> str:
    """What a binding does, quoted from the record's own action object.

    Quoted and not paraphrased on purpose: a shortcut table that rewrote
    ``noctalia msg panel-toggle launcher`` into "opens a panel" would be a table
    nobody could check against the session, which is the one place this page is
    allowed to name an upstream project.
    """
    action = item.get("action") or {}
    if not isinstance(action, dict):
        return str(action)
    kind = str(action.get("type") or "")
    if kind == "exec":
        return "runs " + " ".join(action.get("command") or [])
    if kind == "shell":
        return "runs (shell) " + str(action.get("script") or "")
    if kind == "noctalia":
        argv = [str(action.get("verb") or ""), *(action.get("args") or [])]
        return "sends the shell " + " ".join(part for part in argv if part)
    if kind == "iarch":
        argv = [str(action.get("cli") or ""), *(action.get("args") or [])]
        return "runs " + " ".join(part for part in argv if part)
    if kind == "dispatch":
        dispatcher = str(action.get("dispatcher") or "")
        return "compositor action " + dispatcher.removeprefix("hl.dsp.")
    if kind == "lua":
        return "a short Lua routine"
    if kind == "none":
        return "no action recorded"
    return kind or "no action recorded"


def _slug(text: str) -> str:
    """An identifier-safe version of a description, for a generated reader's name."""
    return "".join(character if character.isalnum() else "_"
                   for character in str(text).lower()).strip("_") or "binding"


def _keys_reader(item: Dict[str, Any]) -> Callable[[], str]:
    """Build the reader one binding's row shows: the keys it is bound to."""

    def read() -> str:
        return key_string(item)

    read.__doc__ = f"The keys for {item.get('description') or item.get('keys')!r}."
    return read


#: One reader per binding, by the index the record gives it. A state row reads
#: something rather than carrying a literal, which is the plan's rule and the right
#: one: a row whose value is baked into the plan is a row that cannot be re-read when
#: the record is regenerated while the window is open. The names are slugs of the
#: descriptions so a plan dump is readable, and :data:`READER_NAMES` is what the rows
#: resolve through, so a duplicated description cannot make two rows read one key.
READER_NAMES: Dict[int, str] = {}


def _register() -> None:
    used: set = set()
    for index, item in enumerate(bindings()):
        base = _slug(item.get("description") or key_string(item) or index)
        name = f"keys_{base}"
        counter = 2
        while name in used:
            name = f"keys_{base}_{counter}"
            counter += 1
        used.add(name)
        READER_NAMES[index] = name
        reader = _keys_reader(item)
        reader.__name__ = name
        globals()[name] = reader


_register()


def reader_for(index: int) -> str:
    """The module attribute that reads one binding's keys."""
    return f"shortcuts.{READER_NAMES.get(index, 'keys_binding')}"


def binding_rows(category: str) -> List[Row]:
    """One row per bound binding in a category: the description, and the keys.

    The description is the row's title and the key combination is its value, because
    that is the order a person reads a shortcut table in -- what it does, then what to
    press -- and it is the order ``docs/SHORTCUTS.md`` prints.
    """
    rows: List[Row] = []
    for index, item in enumerate(bindings()):
        if not is_bound(item):
            continue
        if str(item.get("category") or "Other") != category:
            continue
        rows.append(Row(
            "state", str(item.get("description") or key_string(item) or "An undescribed bind"),
            source=reader_for(index),
            icon="preferences-desktop-keyboard-shortcuts-symbolic",
            subtitle=action_text(item),
            keywords=tuple(part for part in (key_string(item), category,
                                             str(item.get("description")),
                                             action_text(item))
                           if part)))
    return rows


def nothing_reserved_text() -> str:
    """The sentence the reserved group shows when the record reserves nothing."""
    return f"all {len(bindings())} bindings the record carries are bound in the session"


def planned_rows() -> List[Row]:
    """The reserved keys, marked as what they are."""
    rows: List[Row] = []
    for index, item in enumerate(bindings()):
        if is_bound(item):
            continue
        rows.append(Row(
            "state", str(item.get("description") or key_string(item) or "A reserved key"),
            source=reader_for(index), icon="dialog-information-symbolic",
            subtitle=f"planned, not bound: {action_text(item)}",
            keywords=(key_string(item), "planned", "reserved", "part 7",
                      str(item.get("description") or ""))))
    if not rows:
        rows.append(Row(
            "state", "Nothing reserved", source="shortcuts.nothing_reserved_text",
            icon="object-select-symbolic",
            subtitle="Every binding the record carries is bound in the session",
            keywords=("planned", "reserved", "none")))
    return rows


def category_groups() -> List[Group]:
    """One group per category, in the record's order."""
    groups: List[Group] = []
    for category in categories():
        rows = binding_rows(category)
        groups.append(Group(
            category,
            Row("expander", f"{len(rows)} shortcut{'s' if len(rows) != 1 else ''}",
                rows=tuple(rows), icon="preferences-desktop-keyboard-shortcuts-symbolic",
                subtitle=category, keywords=(category, "shortcuts", "keys", "binds")),
            style_classes=("iarch-glass-card",) if not groups else (),
        ))
    return groups


def count_text() -> str:
    """How many shortcuts the record carries, for the header."""
    found = bound_bindings()
    return (f"{len(found)} shortcut{'s' if len(found) != 1 else ''} in "
            f"{len(categories())} categories")


def source_text() -> str:
    """Where the table comes from, naming the command that regenerates the session.

    The JSON record is the source and the Lua is generated from it, so the command
    that keeps the session true is the generator, not an extractor.
    """
    return (f"{RECORD} is the source; {SOURCE} is generated from it by "
            f"iarch-keybinds generate --write")


def document_text() -> str:
    """The other rendering of the same data, and the command that checks it."""
    return (f"{DOCUMENT} is rendered from the same JSON by "
            f"tools/render_shortcuts.py, and --check says whether it is stale")


def stale_text() -> Optional[str]:
    """Whether the record and the generated Lua disagree, if the generator can be asked.

    A read that runs the tool rather than trusting the file's timestamp, because the
    question a person has on this page is whether the table in front of them is the
    table the session has. ``None`` means the check could not be run, which is a
    different answer from "it is current" and is drawn as such.
    """
    from ..services import runner  # noqa: PLC0415

    if runner.which("python3") is None:
        return None
    root = paths.repo_root()
    outcome = runner.run(
        "python3",
        [str(root / "iarch" / "cli" / "iarch_keybinds.py"), "generate", "--check"],
        cwd=root, timeout=runner.DEFAULT_TIMEOUT)
    if outcome.verdict == runner.UNVERIFIED:
        return None
    if outcome.verdict == runner.OK:
        return "the record and the generated Lua agree"
    return ("the generated Lua is stale: run iarch-keybinds generate --write and then "
            "python3 tools/render_shortcuts.py --write")


# ------------------------------------------------------------ changing a bind


def can_edit() -> bool:
    """Whether the tool this page edits through is here, in words a person can act on."""
    if keybind_service.tool().is_file():
        return True
    return False


def editing_text() -> str:
    """The sentence the banner carries: what an edit goes through, and what it refuses."""
    if not can_edit():
        return ("Editing is unavailable: iarch-keybinds is not in this checkout, so this "
                "page can show the map and cannot change it")
    return keybind_service.REASON


def changed_text() -> str:
    """How many bindings differ from the shipped map, and which."""
    return keybind_service.changed_text()


def backups_text() -> str:
    """Where the previous version of anything changed here was put."""
    return (f"the previous version of every file an edit overwrote is kept in "
            f"{keybind_service.backups()}")


def keyboard_keys_text() -> str:
    """The key field's help, in the words of the tool's own vocabulary."""
    return "a keysym: RETURN, E, F5, Insert, Page_Up -- the names xkbcommon uses"


def modifier_keys_text() -> str:
    """The modifier field's help, listing exactly the layers this shell has."""
    return "one or more of " + ", ".join(keybind_service.MODIFIERS) + ", comma separated"


def _edit_rows() -> List[Row]:
    """The four things a person can do without a recorder, each a whole request.

    Every one of them is a button rather than a form: the plan has no way to pass two
    values to one action, and that is a good limit here -- a rebind that needs a key and
    an id at once is a request the page cannot make, so it is where a terminal is the
    right answer rather than a page that pretended.
    """
    rows: List[Row] = [
        Row("button", "Change a key",
            subtitle="pick a binding, then type the key it should listen for",
            icon="input-keyboard-symbolic",
            action="shortcuts.change_key",
            keywords=("rebind", "change", "key", "shortcut")),
        Row("button", "Change the modifier layer",
            subtitle="move a binding between " + ", ".join(keybind_service.MODIFIERS),
            icon="preferences-desktop-keyboard-shortcuts-symbolic",
            action="shortcuts.change_mods",
            keywords=("modifier", "layer", "super", "shift", "ctrl", "alt")),
        Row("button", "Turn a binding off",
            subtitle="without deleting it: the difference that turned it off is what "
                     "turns it back on",
            icon="view-conceal-symbolic",
            action="shortcuts.turn_off",
            keywords=("disable", "off", "unbind")),
        Row("button", "Back to what ships",
            subtitle="drop one binding's difference; the shipped map is never edited",
            icon="edit-clear-symbolic",
            action="shortcuts.restore",
            keywords=("reset", "undo", "restore", "shipped")),
    ]
    return rows


def change_key(binding_id: str = "applications.terminal", key: str = "INSERT") -> str:
    """Move one binding onto ``key``, and say what the tool said.

    The arguments exist so this is callable and testable; the GTK dialog is what collects
    them from a person, and it passes both.
    """
    return keybind_service.set_key(binding_id, key).sentence


def change_mods(binding_id: str = "applications.terminal", mods: str = "SUPER") -> str:
    """Move one binding onto another layer."""
    return keybind_service.set_mods(binding_id, mods).sentence


def turn_off(binding_id: str = "media.play-pause") -> str:
    """Turn one binding off, keeping the difference that remembers it."""
    return keybind_service.disable(binding_id).sentence


def restore(binding_id: str = "applications.terminal") -> str:
    """Drop one binding's difference."""
    return keybind_service.reset(binding_id).sentence


# ------------------------------------------------------------------ the plan


def build(context: Context) -> PagePlan:
    """The Shortcuts page, as data."""
    spec = registry_page(PAGE_ID)

    groups: List[Group] = [Group(
        "Every shortcut",
        Row("state", "What the table is", icon="preferences-desktop-keyboard-shortcuts-symbolic",
            source="shortcuts.count_text",
            subtitle="One source, three renderings: the Lua file the compositor reads, "
                     "the document a person reads, and this page",
            keywords=("shortcuts", "count", "categories", "table")),
        Row("state", "The modifier", icon="input-keyboard-symbolic",
            source="shortcuts.modifier_text",
            subtitle="Mouse bindings are listed with their button, and locked media "
                     "keys keep working while the screen is locked",
            keywords=("super", "modifier", "windows key", "command", "mouse", "locked")),
        description="Grouped the way the source file is, so this page and "
                    "docs/SHORTCUTS.md read the same way down.",
        style_classes=("iarch-glass-card",),
    )]
    groups.extend(category_groups())
    groups.append(Group(
        "Planned and reserved",
        Row("expander", "Keys claimed and not bound", rows=tuple(planned_rows()),
            icon="dialog-information-symbolic",
            subtitle="Reserved in the record so that a later bind cannot take one of "
                     "these keys by accident, and so the list Super+H opens shows them "
                     "as what they are instead of leaving a hole",
            keywords=("planned", "reserved", "super+h", "cheatsheet", "part 7")),
        description="Super+H already lists every shortcut; what is still Part 7 is the "
                    "glass window you type into rather than a terminal. These are the "
                    "keys the record has claimed and not bound, and pressing one does "
                    "nothing -- claiming it is what stops something else taking it.",
    ))
    groups.append(Group(
        "Where this comes from",
        Row("state", "The source", icon="accessories-text-editor-symbolic",
            source="shortcuts.source_text",
            subtitle="Read out of the description fields the binds already carry; a "
                     "bind without a description is a bind this table cannot show",
            keywords=("keybinds.default.json", "iarch-keybinds", "source", "descriptions")),
        Row("state", "The document", icon="document-save-symbolic",
            source="shortcuts.document_text",
            subtitle="If the document and the session disagree, the session is right "
                     "and the document is stale",
            keywords=("SHORTCUTS.md", "render_shortcuts", "check", "stale")),
        Row("state", "Is it current?", icon="view-refresh-symbolic",
            source="shortcuts.stale_text",
            subtitle="Asked of the generator, not of a timestamp",
            keywords=("stale", "check", "generate", "current")),
        description="The record is the source and the session reads a Lua file generated "
                    "from it, which is why an edit here goes through the generator.",
    ))
    groups.append(Group(
        "Change a shortcut",
        Row("expander", "What this page can change", rows=tuple(_edit_rows()),
            icon="preferences-desktop-keyboard-shortcuts-symbolic",
            subtitle=editing_text(),
            keywords=("edit", "rebind", "change", "disable", "reset")),
        Row("state", "Changed on this machine", icon="object-select-symbolic",
            source="shortcuts.changed_text",
            subtitle="The shipped map in this repository is never the target of an "
                     "edit; a change is a difference kept beside it",
            keywords=("changed", "override", "difference", "rebind")),
        Row("state", "Where the old one went", icon="document-save-symbolic",
            source="shortcuts.backups_text",
            subtitle="Backed up by the same rule every generator in this product "
                     "keeps: the last five, in one directory",
            keywords=("backup", "previous", "restore", "undo")),
        Row("state", "The key field", icon="input-keyboard-symbolic",
            source="shortcuts.keyboard_keys_text",
            subtitle="A name it does not recognise is refused before anything is "
                     "written, and the refusal is the tool's own sentence",
            keywords=("keysym", "return", "e", "f5", "insert", "name")),
        Row("state", "The modifier field", icon="preferences-desktop-keyboard-shortcuts-symbolic",
            source="shortcuts.modifier_keys_text",
            subtitle="Anything else is not a layer this shell has, and passing it "
                     "through would produce a map the compositor reads differently "
                     "from the one the cheatsheet lists",
            keywords=("modifier", "super", "shift", "ctrl", "alt", "layer")),
        description="A refusal here is the tool refusing: it validates the whole map "
                    "after the change and writes nothing if the result would have a "
                    "problem, which is what stops two binds sharing a key.",
    ))

    return PagePlan(
        PAGE_ID, spec.label, *groups,
        description=spec.description, icon=spec.icon, keywords=spec.keywords,
        styles=("iarch-glass-card",),
        banners=(
            Banner("A shortcut is changed by iarch-keybinds, which refuses a change "
                   "that would put two binds on one key. The table above is the merged "
                   "map; what you change is kept as a difference beside it.",
                   kind="info", icon="dialog-information-symbolic"),
        ),
        header_actions=(
            Row("state", "Shortcuts", icon="preferences-desktop-keyboard-shortcuts-symbolic",
                source="shortcuts.count_text", keywords=("shortcuts", "count")),
        ),
    )
