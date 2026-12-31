# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The local all-check runner stays aligned with the CI workflow."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("run_all_tests", ROOT / "tools/run_all_tests.py")
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class TestWorkflowGroups(unittest.TestCase):
    def test_runner_groups_are_the_workflows_executable_run_steps_in_order(self):
        source = (ROOT / ".github/workflows/iarch-checks.yml").read_text(encoding="utf-8")
        groups = RUNNER.workflow_groups()
        names = [name for name, _body in groups]
        expected_names = [
            "Install the checking tools",
            "Install a headless QML engine (used by the shell tests)",
            "Confirm the checks run as a non-root user",
            "Check Bash syntax",
            "Run shellcheck (errors and warnings must be zero)",
            "Run the shell test suites",
            "Run the Python unit tests",
            "Check every generated file is up to date with its source",
            "Validate every JSON file in data/ against its schema",
            "Check every colour preset clears the WCAG contrast gate",
            "Check translated catalogue is compiled from its source",
            "Validate TOML and palette JSON",
            "Check keybindings were added without replacing current shortcuts",
            "Check the legacy v4 payload stayed out of the v5 payload",
            "Check no submodule or gitlink crept in",
            "Check the checkout is still clean after all of that",
        ]
        self.assertEqual(expected_names, names,
                         "the workflow changed: update the local runner's grouping contract")
        self.assertEqual(len(names), len(set(names)), "workflow run-step names must be unique")
        self.assertTrue(names, "no workflow run groups were extracted")
        for required in (
            "Confirm the checks run as a non-root user",
            "Check Bash syntax",
            "Run shellcheck (errors and warnings must be zero)",
            "Run the shell test suites",
            "Run the Python unit tests",
            "Check every generated file is up to date with its source",
            "Validate every JSON file in data/ against its schema",
            "Check every colour preset clears the WCAG contrast gate",
            "Check translated catalogue is compiled from its source",
            "Validate TOML and palette JSON",
            "Check the checkout is still clean after all of that",
        ):
            with self.subTest(group=required):
                self.assertIn(required, names)
        # The extracted shell suite must cover every current tests/*.sh file.
        shell_body = dict(groups)["Run the shell test suites"]
        for path in sorted((ROOT / "tests").glob("*.sh")):
            with self.subTest(shell=path.name):
                self.assertIn(path.name, shell_body)
        self.assertIn("python -m unittest discover -s tests -p 'test_*.py' -v", source)

    def test_shell_entrypoint_has_the_requested_modes(self):
        text = (ROOT / "tools/run_all_tests.sh").read_text(encoding="utf-8")
        for flag in ("--quick", "--no-venv", "--help"):
            with self.subTest(flag=flag):
                self.assertIn(flag, text)


if __name__ == "__main__":
    unittest.main()
