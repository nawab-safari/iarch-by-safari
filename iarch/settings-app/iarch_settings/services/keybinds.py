# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Changing a keybind, through the one program allowed to change one.

The Shortcuts page was read-only because the honest way to rebind is not "write the
JSON": ``iarch-keybinds set`` validates the map after the change and refuses the whole
edit if the result would have a problem, which is what stops a persona choosing
``SUPER + E`` for their terminal and silently losing the file manager. Re-implementing
that check here would be a second collision rule, and the two would disagree the day one
of them was fixed.

So this module runs the tool. Three consequences, each of which is a design decision:

* **Nothing is written by this package.** ``set``, ``add``, ``disable``, ``enable`` and
  ``reset`` are the only verbs, the tool writes the override file, and this module reads
  back what it said. A refusal is the tool's refusal, quoted.
* **The target is the live home.** The record in this repository is the *shipped* map and
  is never the target of a mutation; the tool already refuses to write it, and
  ``--config-home`` is passed explicitly so the same is true when a test runs.
* **An edit that did not run is not an edit that failed.** ``iarch-keybinds`` is not
  installed on this machine yet, so every verb can return ``unverified`` with the reason
  — and the page draws that as "could not tell", never as "saved".

``data/keybinds.default.json`` remains the source of truth for what ships; the override
file the tool writes is the difference a person made, which is exactly what ``reset``
drops and ``export`` writes out.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .. import paths
from . import runner

#: The record the shipped map lives in. Never written by the tool, and named here so a
#: reader can see that this module does not write it either.
RECORD = "keybinds.default.json"

#: Where the tool keeps a person's differences, relative to the config home.
OVERRIDES = "iarch/keybinds.json"

#: The keysyms ``iarch-keybinds set --key`` accepts are whatever xkbcommon calls them,
#: which is thousands of names and not a list worth copying. So the field is validated
#: as a *word* rather than against an enumeration: a keysym is letters and digits and
#: begins with a letter. The thing that decides whether a name is real is the tool's own
#: validation, which runs before anything is written -- a validator here that tried to be
#: exhaustive would refuse a legitimate key and still not be complete.
KEYSYM = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,30}$")

#: The modifier names the record uses. Anything else is not a layer this shell has, and
#: passing it through would produce a map the compositor reads differently from the one
#: the cheatsheet lists.
MODIFIERS: Tuple[str, ...] = ("SUPER", "SHIFT", "CTRL", "ALT")

#: A binding id, as the record spells them: ``category.subject``.
BINDING_ID = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)+$")

#: The prefixes ``iarch-keybinds`` prints its outcome under, one per verb. A line under
#: any of these is the sentence that answers "what happened"; a line under none of them is
#: the reason, and both matter on a refusal.
VERBS: Tuple[str, ...] = ("set", "add", "disable", "enable", "reset")

#: Why the page can now offer an edit at all, in one sentence, for the banner.
REASON = ("A rebind goes through iarch-keybinds, which validates the whole map and "
          "refuses the change if two binds would share a key; this page never writes "
          "the file itself")


# ------------------------------------------------------------------ the answers


class Change:
    """What happened to one request, in the shape a page can draw.

    Four states, because three would collapse two different things. ``ok`` means the
    tool said it wrote the change. ``refused`` means the tool considered it and said no,
    with its own sentence — a conflict, a locked bind, a map it would not produce.
    ``unavailable`` means the question could not be put, because the tool is not on this
    machine. ``failed`` means it ran and broke, which is a bug rather than a decision.
    """

    __slots__ = ("verdict", "sentence", "outcome")

    OK = "ok"
    REFUSED = "refused"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"

    def __init__(self, verdict: str, sentence: str, outcome: Any = None) -> None:
        self.verdict = verdict
        self.sentence = sentence
        self.outcome = outcome

    @property
    def ok(self) -> bool:
        return self.verdict == self.OK

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Change({self.verdict!r}, {self.sentence!r})"


def tool() -> Path:
    """The keybind tool in this checkout, whichever way this package was run."""
    return paths.repo_root() / "iarch" / "cli" / "iarch_keybinds.py"


def config_home() -> Path:
    """The ``.config`` directory the live session reads and the tool writes.

    ``--config-home`` names the config directory itself, not the home that contains it
    — ``<config-home>/iarch/keybinds.json`` and ``<config-home>/hypr/generated/``. This
    resolver had it a level too high at first, which the tool's own output caught: the
    override landed in ``<home>/iarch/`` while the generated Lua landed in
    ``<home>/hypr/``, two siblings that a real session never reads together.
    """
    import os  # noqa: PLC0415

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg).expanduser()
    return Path.home() / ".config"


def _run(args: Sequence[str], *, home: Optional[Path] = None) -> runner.Outcome:
    """Run the tool with ``--yes`` and an explicit config home.

    ``--yes`` because a settings page whose button opened a prompt on a terminal would
    be a button that does nothing: the dialog is the confirmation, and it is the one
    carrying the sentence about what will change.
    """
    home = config_home() if home is None else home
    return runner.python_tool(tool(), [*args, "--yes", "--config-home", str(home)],
                              cwd=paths.repo_root())


def _sentence(outcome: runner.Outcome) -> str:
    """The tool's own words, trimmed to the line that says what happened.

    Its success and refusal messages both go to stderr, one line each, and the first line
    beginning ``set:``/``add:``/``disable:``/``enable:``/``reset:`` is the one that
    answers. Falling back to the whole of stderr keeps a tool that started saying
    something else from being summarised into silence.
    """
    if not outcome.ran:
        return outcome.reason or "iarch-keybinds is not installed"
    text = (outcome.stderr or outcome.stdout or "").strip()
    if not text:
        return outcome.reason or f"iarch-keybinds exited {outcome.exit_code} without saying why"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    summary = ""
    problem = ""
    for line in lines:
        if line.split(":", 1)[0] in VERBS:
            summary = summary or line
        elif not problem:
            problem = line
    # A refusal prints its reason *and* then a summary line. Keeping only the summary
    # left "1 problem(s), nothing was changed" -- true, and useless: the whole point of
    # routing an edit through the tool is telling the person which bind already has the
    # key. Both, the reason first.
    if problem and summary:
        return f"{problem} — {summary}"
    return summary or problem or lines[0]


def _classify(outcome: runner.Outcome) -> Change:
    if not outcome.ran:
        return Change(Change.UNAVAILABLE, _sentence(outcome), outcome)
    if outcome.ok:
        return Change(Change.OK, _sentence(outcome), outcome)
    # A non-zero exit from this tool is a refusal it made deliberately: it validates the
    # map before writing and exits 1 saying what it would not do. It is not a crash.
    return Change(Change.REFUSED, _sentence(outcome), outcome)


# ------------------------------------------------------------------- read back


def backups() -> Path:
    """Where the tool keeps the previous version of every file it overwrote.

    The same directory ``lib/configstore.py`` uses for the whole product, with the same
    rotation: the answer to "what did it change and where is what it replaced" is this
    path, and the page names it because a person who has just changed a key may want to
    go back to what was there.
    """
    import os  # noqa: PLC0415

    state = os.environ.get("IARCH_STATE_DIR")
    if state:
        return Path(state).expanduser() / "backups"
    stated = os.environ.get("XDG_STATE_HOME")
    root = Path(stated).expanduser() if stated else Path.home() / ".local" / "state"
    return root / "iarch" / "backups"


def overrides(home: Optional[Path] = None) -> Dict[str, Any]:
    """The live override file, parsed, or an empty record when there is none."""
    home = config_home() if home is None else home
    for candidate in (home / OVERRIDES,):
        try:
            found = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(found, dict):
            return found
    return {}


def changed(home: Optional[Path] = None) -> List[str]:
    """The ids a person has changed, in the order the file lists them."""
    record = overrides(home)
    found = record.get("bindings")
    ids: List[str] = []
    if isinstance(found, dict):
        ids = [str(key) for key in found]
    elif isinstance(found, list):
        ids = [str(item.get("id")) for item in found if isinstance(item, dict) and item.get("id")]
    return ids


def changed_text(home: Optional[Path] = None) -> str:
    """One sentence: how many bindings differ from the shipped map."""
    ids = changed(home)
    if not ids:
        return "every binding is the shipped one; nothing has been changed on this machine"
    noun = "binding differs" if len(ids) == 1 else "bindings differ"
    return f"{len(ids)} {noun} from {RECORD}: {', '.join(ids[:6])}" + (
        " and more" if len(ids) > 6 else "")


# ------------------------------------------------------------------ the verbs


def validate_key(key: str) -> Tuple[bool, str]:
    """Whether ``key`` is shaped like a keysym, for an entry row's validator.

    Shaped like one, not known to be one: see :data:`KEYSYM`. The tool is what decides
    whether xkbcommon agrees, and it decides before anything is written.
    """
    spelling = str(key or "").strip()
    if not spelling:
        return False, "a key is needed: RETURN, E, F5, Insert"
    if " " in spelling:
        return False, "one key, no spaces: RETURN, E, F5, Insert"
    if not KEYSYM.match(spelling):
        return False, "letters and digits, starting with a letter: RETURN, E, F5, Insert"
    return True, ""


def validate_binding_id(binding_id: str) -> Tuple[bool, str]:
    """Whether ``binding_id`` is shaped like a record id, for an entry row's validator."""
    spelling = str(binding_id or "").strip()
    if not spelling:
        return False, "an id is needed: applications.terminal"
    if not BINDING_ID.match(spelling):
        return False, "category.subject, lower case: mytools.editor"
    return True, ""


def validate_mods(mods: str) -> Tuple[bool, str]:
    """Whether every modifier named is one of the four this shell has."""
    parts = [part.strip().upper() for part in str(mods or "").split(",") if part.strip()]
    if not parts:
        return False, "at least one modifier: SUPER, or SUPER,SHIFT"
    unknown = [part for part in parts if part not in MODIFIERS]
    if unknown:
        return False, f"{', '.join(unknown)} is not a modifier here: {', '.join(MODIFIERS)}"
    if len(set(parts)) != len(parts):
        return False, "a modifier is listed twice"
    return True, ""


def set_key(binding_id: str, key: str, *, home: Optional[Path] = None) -> Change:
    """Move one binding onto another key, leaving its modifiers alone."""
    valid, reason = validate_key(key)
    if not valid:
        return Change(Change.REFUSED, reason)
    if not BINDING_ID.match(str(binding_id or "").strip()):
        return Change(Change.REFUSED, f"{binding_id!r} is not a binding id")
    return _classify(_run(["set", str(binding_id).strip(), "--key", str(key).strip()], home=home))


def set_mods(binding_id: str, mods: str, *, home: Optional[Path] = None) -> Change:
    """Move one binding onto another layer, leaving its key alone."""
    valid, reason = validate_mods(mods)
    if not valid:
        return Change(Change.REFUSED, reason)
    if not BINDING_ID.match(str(binding_id or "").strip()):
        return Change(Change.REFUSED, f"{binding_id!r} is not a binding id")
    joined = ",".join(part.strip().upper() for part in str(mods).split(",") if part.strip())
    return _classify(_run(["set", str(binding_id).strip(), "--mods", joined], home=home))


def set_description(binding_id: str, description: str, *, home: Optional[Path] = None) -> Change:
    """Rename what the cheat sheet says about a binding."""
    text = str(description or "").strip()
    if not text:
        return Change(Change.REFUSED, "a description is needed: it is the cheat sheet's row")
    if len(text) > 80:
        return Change(Change.REFUSED, "80 characters at most, so the row does not wrap")
    if "\n" in text or "\r" in text:
        return Change(Change.REFUSED, "one line: the cheat sheet draws a row, not a page")
    if not BINDING_ID.match(str(binding_id or "").strip()):
        return Change(Change.REFUSED, f"{binding_id!r} is not a binding id")
    return _classify(_run(["set", str(binding_id).strip(), "--description", text], home=home))


def disable(binding_id: str, *, home: Optional[Path] = None) -> Change:
    """Turn a binding off without deleting the difference that turned it off."""
    if not BINDING_ID.match(str(binding_id or "").strip()):
        return Change(Change.REFUSED, f"{binding_id!r} is not a binding id")
    return _classify(_run(["disable", str(binding_id).strip()], home=home))


def enable(binding_id: str, *, home: Optional[Path] = None) -> Change:
    """Turn a binding back on."""
    if not BINDING_ID.match(str(binding_id or "").strip()):
        return Change(Change.REFUSED, f"{binding_id!r} is not a binding id")
    return _classify(_run(["enable", str(binding_id).strip()], home=home))


def reset(binding_id: str, *, home: Optional[Path] = None) -> Change:
    """Drop one binding back to what ships."""
    if not BINDING_ID.match(str(binding_id or "").strip()):
        return Change(Change.REFUSED, f"{binding_id!r} is not a binding id")
    return _classify(_run(["reset", str(binding_id).strip()], home=home))


def reset_all(*, home: Optional[Path] = None) -> Change:
    """Drop every difference, which is the button nobody should press by accident."""
    return _classify(_run(["reset", "--all"], home=home))


def add(binding_id: str, *, mods: str, key: str, description: str, category: str,
        command: str, home: Optional[Path] = None) -> Change:
    """Add a binding of one's own that runs a command.

    Only the exec form is offered: ``--dispatch`` takes a Lua table literal and
    ``--noctalia`` a verb, and both are a list a person should be reading in the
    documentation rather than typing into a settings page's text box.
    """
    for value, validator, label in ((binding_id, validate_binding_id, "id"),
                                    (key, validate_key, "key"),
                                    (mods, validate_mods, "modifier")):
        valid, reason = validator(value)
        if not valid:
            return Change(Change.REFUSED, f"{label}: {reason}")
    text = str(description or "").strip()
    if not text:
        return Change(Change.REFUSED, "a description is needed: it is the cheat sheet's row")
    if len(text) > 80:
        return Change(Change.REFUSED, "80 characters at most, so the row does not wrap")
    heading = str(category or "").strip()
    if not heading:
        return Change(Change.REFUSED, "a category is needed: it is the heading it is listed under")
    argv = str(command or "").strip()
    if not argv:
        return Change(Change.REFUSED, "a command is needed: a bind that runs nothing is not a bind")
    joined = ",".join(part.strip().upper() for part in str(mods).split(",") if part.strip())
    return _classify(_run(["add", str(binding_id).strip(), "--mods", joined,
                           "--key", str(key).strip(), "--description", text,
                           "--category", heading, "--exec", argv], home=home))


# ------------------------------------------------------------------ the report


def summary(home: Optional[Path] = None) -> Dict[str, Any]:
    """What the page needs in one read: the changed ids and whether the tool can run.

    ``available`` is about the *tool*, not about the map: the record can be perfect and
    the edit still impossible, and a page that offered a button whose only outcome was
    "not installed" would be worse than one that says so first.
    """
    return {
        "available": tool().is_file() and runner.which(sys.executable or "python3") is not None,
        "changed": changed(home),
        "sentence": changed_text(home),
        "reason": REASON,
        "home": str(config_home() if home is None else home),
        "backups": str(backups()),
    }
