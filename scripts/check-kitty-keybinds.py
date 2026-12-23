#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Compare kitty-local chords with the compositor's recorded global map."""
import json
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def kitty_keys():
    result=set()
    for line in (ROOT/'data/templates/kitty/keys.conf.in').read_text().splitlines():
        words=line.split()
        if len(words)>=3 and words[0]=='map':
            chord=words[1].lower().replace('kitty_mod','ctrl+shift')
            result.add('+'.join(sorted(chord.split('+'))))
    return result

def hypr_keys():
    data=json.loads((ROOT/'data/keybinds.default.json').read_text())
    keys=set()
    for row in data.get('bindings',[]):
        mods=[str(x).lower() for x in row.get('mods',[])]
        key=str(row.get('key','')).lower()
        keys.add('+'.join(sorted(mods+[key])))
    return keys

if __name__=='__main__':
    overlap=kitty_keys()&hypr_keys()
    if overlap: raise SystemExit('kitty/compositor key conflicts: '+', '.join(sorted(overlap)))
    print(f"{len(kitty_keys())} kitty-local mappings have no collision with the global key record")
