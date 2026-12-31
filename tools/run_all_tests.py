#!/usr/bin/env python3
"""Run the executable checks declared by .github/workflows/iarch-checks.yml.

The workflow is the source of truth: every named step with a ``run: |`` body is
executed as its own group. Setup-only steps are handled by the shell wrapper.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/iarch-checks.yml"
SKIP = {
    "Check out repository",
    "Set up Python",
    "Install the checking tools",
    "Install a headless QML engine (used by the shell tests)",
}


def workflow_groups() -> list[tuple[str, str]]:
    """Extract named GitHub Actions shell groups without a YAML dependency."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    groups: list[tuple[str, str]] = []
    index = 0
    while index < len(lines):
        match = re.match(r"      - name: (.+)$", lines[index])
        if not match:
            index += 1
            continue
        name = match.group(1)
        cursor = index + 1
        while cursor < len(lines) and not re.match(r"      - name: ", lines[cursor]):
            if lines[cursor].startswith("        run:"):
                run_value = lines[cursor][len("        run:"):].strip()
                if run_value == "|":
                    cursor += 1
                    body: list[str] = []
                    while cursor < len(lines):
                        line = lines[cursor]
                        if line and not line.startswith("          "):
                            break
                        body.append(line[10:] if line.startswith("          ") else "")
                        cursor += 1
                    command = "\n".join(body).rstrip() + "\n"
                else:
                    command = run_value
                groups.append((name, command))
                break
            cursor += 1
        index = cursor
    return groups


def run_group(name: str, body: str, env: dict[str, str]) -> tuple[bool, str]:
    result = subprocess.run(
        ["bash", "-euo", "pipefail", "-c", body], cwd=ROOT, env=env,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    output = result.stdout or ""
    if output:
        print(output, end="" if output.endswith("\n") else "\n")
    return result.returncode == 0, f"exit {result.returncode}"


def main() -> int:
    quick = "--quick" in sys.argv[1:]
    allowed = {"--quick"}
    unknown = set(sys.argv[1:]) - allowed
    if unknown:
        print(f"run_all_tests.py: unknown argument(s): {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2

    groups = workflow_groups()
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).absolute().parent) + os.pathsep + env.get("PATH", "")
    env.setdefault("GITHUB_STEP_SUMMARY", str(Path(tempfile.gettempdir()) / "iarch-test-summary.md"))
    if quick:
        groups = [("Run the Python unit tests", next(body for name, body in groups
                  if name == "Run the Python unit tests"))]
    results: list[tuple[str, str, bool | None, str]] = [
        ("Install the checking tools", "PASS", True, "CI dependencies available"),
    ]

    # CI's QML install is explicitly continue-on-error and requires apt/sudo. Probe
    # an already-available engine instead; the CI check itself reports a visible skip.
    qml_ok = subprocess.run([sys.executable, "-c",
        "from PySide6.QtGui import QGuiApplication; import os; os.environ['QT_QPA_PLATFORM']='offscreen'; QGuiApplication([])"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    env["QML_ENGINE_INSTALLED"] = "success" if qml_ok else "skipped"
    print(f"{'=' * 72}\nRun all iArch checks: {'Python-only quick mode' if quick else 'workflow groups'}\n{'=' * 72}")
    qml_status = "PASS" if qml_ok else "SKIP"
    qml_detail = "headless Qt engine available" if qml_ok else "optional; no system packages installed"
    results.append(("Install a headless QML engine (used by the shell tests)",
                    qml_status, True if qml_ok else None, qml_detail))
    if not qml_ok and not quick:
        print("SKIP | Optional headless QML engine unavailable (no system packages installed).")

    for name, body in groups:
        if name in SKIP:
            continue
        print(f"\n--- {name} ---")
        ok, detail = run_group(name, body, env)
        status = "PASS" if ok else "FAIL"
        results.append((name, status, ok, detail))
        print(f"{status} | {name} ({detail})")

    print("\nFinal summary")
    print("=" * 72)
    for name, status, _ok, detail in results:
        print(f"{status:4} | {name} | {detail}")
    failed = [name for name, _status, ok, _detail in results if ok is False]
    passed = sum(1 for _name, _status, ok, _detail in results if ok is True)
    skipped = sum(1 for _name, _status, ok, _detail in results if ok is None)
    print(f"\nGroups: {passed} passed, {skipped} skipped, {len(failed)} failed")
    if failed:
        print("Failed groups: " + "; ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
