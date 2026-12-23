#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Check emitted kitty config directives against the pinned upstream option registry."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/'data/design/kitty-options.json').read_text(encoding='utf-8'))
SPECIAL={'include','map'}

def used_options():
    result=set()
    for path in (ROOT/'data/templates/kitty').glob('*.conf.in'):
        for line in path.read_text(encoding='utf-8').splitlines():
            words=line.strip().split()
            if words and not words[0].startswith('#') and words[0] not in SPECIAL:
                result.add(words[0])
    return result

if __name__=='__main__':
    unknown=used_options()-set(DATA['options'])
    if unknown: raise SystemExit('unknown kitty directives: '+', '.join(sorted(unknown)))
    print(f"{len(used_options())} kitty directives verified against {DATA['upstream']['release']}")
