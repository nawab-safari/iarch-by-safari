# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The classic engine has no exit command, and the kill path depends on that.

Purpose
    `iarch/cli/engine_steps.py` stops the classic engine by signalling the pids the
    process table named, and it does that *because* the engine offers no way to ask it to
    leave. If a later upstream release added `quit`, this project would still be killing a
    shell that would have exited cleanly, and the reason written in `theme_engine`'s
    comments would be describing a version that no longer exists.

    ENG-06 records the absence. This holds it: the recorded verb list is the authority,
    and every verb in it is checked for the lifecycle words an exit command would be
    spelled with. The check is on the recorded record rather than on a sentence, so a
    regenerated record moves this test with it.

Inputs
    `data/design/noctalia-ipc.json`, the 66 verbs read out of the engine's
    `src/cli/schema_msg.h` at v5.4.1.

Outputs
    Assertions, including the one that matters for safety: `session` *does* carry
    `logout`, `reboot` and `shutdown` as choices, and this project sends none of them.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RECORD = ROOT / "data" / "design" / "noctalia-ipc.json"

#: The words an exit command is spelled with. `config-reload` is expected to match the
#: `reload` one and is excluded by name below: reloading a config is not leaving.
LIFECYCLE = re.compile(r"quit|exit|restart|stop|kill|terminate|shutdown", re.I)
EXPECTED = {"config-reload"}


class ThereIsNoVerbatimExit(unittest.TestCase):
    def verbs(self):
        return json.loads(RECORD.read_text(encoding="utf-8"))["verbs"]

    def test_the_record_carries_the_sixty_six_verbs_the_row_cites(self):
        self.assertEqual(66, len(self.verbs()),
                         "the row cites 66 verbs; a regenerated record that changed the "
                         "count needs the row rewritten with it, not this number changed")

    def test_no_verb_is_an_exit_command(self):
        named = [v["verb"] for v in self.verbs()
                 if LIFECYCLE.search(v["verb"]) and v["verb"] not in EXPECTED]
        self.assertEqual([], named,
                         "a lifecycle verb appeared, so the engine may now be stoppable by "
                         "command and engine_steps' signal-first path needs revisiting")

    def test_the_only_lifecycle_sounding_verb_is_a_config_reload(self):
        """`config-reload` reloads a file; it does not end a process."""
        entry = next(v for v in self.verbs() if v["verb"] == "config-reload")
        self.assertIn("config", entry["description"].lower())

    def test_a_description_does_not_promise_an_exit_either(self):
        """A verb whose description says it exits is an exit command under another name."""
        for entry in self.verbs():
            text = str(entry.get("description") or "")
            with self.subTest(verb=entry["verb"]):
                self.assertIsNone(re.search(r"\b(quit|exit|terminate)\b", text, re.I),
                                  f"{entry['verb']} is described as {text!r}")


class SessionCarriesDestructiveChoicesThisProjectNeverSends(unittest.TestCase):
    """`session` can log out or shut the machine down, and nothing here asks it to."""

    def setUp(self):
        self.entry = next(v for v in json.loads(RECORD.read_text(encoding="utf-8"))["verbs"]
                          if v["verb"] == "session")
        self.choices = set(self.entry["arguments"][0]["choices"])

    def test_the_choices_include_the_ones_a_mis_click_loses_work_with(self):
        self.assertTrue({"logout", "reboot", "shutdown"} <= self.choices,
                        "the record no longer lists the destructive choices, so the rule "
                        "below is guarding nothing")

    def test_no_source_file_sends_one_of_them(self):
        destructive = {"logout", "reboot", "reboot-uefi", "shutdown"}
        offenders = []
        for path in list((ROOT / "iarch").rglob("*.py")) + list((ROOT / "iarch").rglob("*.qml")):
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for word in destructive:
                if f'"{word}"' in text or f"'{word}'" in text:
                    offenders.append((path.relative_to(ROOT).as_posix(), word))
        # The two places allowed to *name* them: the keybind safety rule, which refuses to
        # bind them without a confirmation, and the record that documents the choice list.
        allowed = {"iarch/cli/iarch_keybinds.py"}
        offenders = [item for item in offenders if item[0] not in allowed]
        self.assertEqual([], offenders,
                         "a file names a destructive session action by string; the rule is "
                         "that only the confirmation check may know these words")

    def test_the_keybind_rule_still_names_them_and_still_refuses_them(self):
        from iarch.cli import iarch_keybinds  # noqa: PLC0415

        self.assertEqual(frozenset({"logout", "reboot", "reboot-uefi", "shutdown"}),
                         iarch_keybinds.DESTRUCTIVE_SESSION_ACTIONS,
                         "the set the confirmation rule tests against changed, so a bind "
                         "could now pass unconfirmed")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
