#!/usr/bin/env bash
# Run the same executable check groups as .github/workflows/iarch-checks.yml.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: tools/run_all_tests.sh [--quick] [--no-venv] [--help]

Run repository checks from any working directory and invoke this script from bash,
fish, or another shell (the shebang selects bash).
  --quick    Run only the Python unit-test group.
  --no-venv  Use the active python3 and require CI dependencies to already exist.
  --help     Show this help and exit.

By default, create .venv if needed and install the workflow's Python check
requirements there. No system packages are installed. The optional headless QML
engine is probed if already available; otherwise its CI checks remain visibly skipped.
EOF
}

QUICK=0
USE_VENV=1
while (($#)); do
    case "$1" in
        --quick) QUICK=1 ;;
        --no-venv) USE_VENV=0 ;;
        --help|-h) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

if ((USE_VENV)); then
    if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
        python3 -m venv "$ROOT/.venv"
    fi
    PYTHON="$ROOT/.venv/bin/python"
    "$PYTHON" -m pip install --quiet --upgrade pip
    "$PYTHON" -m pip install --quiet shellcheck-py jsonschema Pillow luaparser Jinja2 dbus-next pyte
    printf 'PASS | Install the checking tools (venv: %s)\n' "$ROOT/.venv"
else
    PYTHON="${PYTHON:-python3}"
    "$PYTHON" -c 'import jsonschema, PIL, luaparser, jinja2, dbus_next, pyte' || {
        echo '--no-venv requires CI dependencies already installed in the selected Python.' >&2
        exit 2
    }
    command -v shellcheck >/dev/null || {
        echo '--no-venv requires shellcheck on PATH.' >&2
        exit 2
    }
    printf 'PASS | CI dependencies available (--no-venv)\n'
fi

if ((QUICK)); then
    exec "$PYTHON" "$ROOT/tools/run_all_tests.py" --quick
fi
exec "$PYTHON" "$ROOT/tools/run_all_tests.py"
