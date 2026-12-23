#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Measure fish startup only when the executable is already available; install nothing.
set -euo pipefail
if ! command -v fish >/dev/null 2>&1; then
  printf 'UNTESTED-LIVE: fish is not installed; no startup timing claim made.\n'
  exit 0
fi
for path in data/templates/fish/*.fish.in data/templates/fish/completions/*.fish; do
  [[ -f "$path" ]] || continue
  fish --no-execute "$path"
done
python3 - <<'PY'
import subprocess, time
samples=[]
for _ in range(5):
    start=time.perf_counter()
    subprocess.run(['fish','-i','-c','exit'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    samples.append((time.perf_counter()-start)*1000)
print('interactive startup samples ms:', ', '.join(f'{x:.1f}' for x in samples))
print(f'median: {sorted(samples)[len(samples)//2]:.1f} ms (includes host runtime variability)')
PY
