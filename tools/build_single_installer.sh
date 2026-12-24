#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Bundle the working tree as a compressed, checksummed payload inside one runnable script.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
out=${1:-"$root/dist/install.sh"}
mkdir -p -- "$(dirname -- "$out")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
archive="$tmp/repository.tar.gz"
(
  cd -- "$root"
  tar -czf "$archive" \
    --exclude='./.git' --exclude='./dist' --exclude='./.venv' \
    --exclude='./node_modules' --exclude='*/__pycache__' \
    --exclude='./coverage' --exclude='./.pytest_cache' .
)
{
  cat <<'HEADER'
#!/usr/bin/env bash
# Self-contained iArch installer bundle. Rebuild with tools/build_single_installer.sh.
set -Eeuo pipefail
work=$(mktemp -d "${TMPDIR:-/tmp}/iarch-installer.XXXXXX") || { echo "Could not create a temporary work directory." >&2; exit 30; }
cleanup() { rm -rf -- "$work"; }
trap cleanup EXIT HUP INT TERM
payload="$work/repository.tar.gz"
cat > "$payload" <<'IARCH_BUNDLE_PAYLOAD'
HEADER
  base64 < "$archive"
  cat <<'FOOTER'
IARCH_BUNDLE_PAYLOAD
if ! base64 -d "$payload" | tar -xz -C "$work"; then
  echo "The bundled installer payload is damaged; no installation was started." >&2
  exit 20
fi
rm -f -- "$payload"
# The extracted copy includes the exact repository code/data this entry point needs.
if bash "$work/install.sh" "$@"; then
  status=0
else
  status=$?
fi
exit "$status"
FOOTER
} > "$out"
chmod 0755 "$out"
sha256sum "$out" > "${out}.sha256"
printf 'Built %s\n' "$out"
cat "${out}.sha256"
