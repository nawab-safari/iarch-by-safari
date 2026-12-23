#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Render a Starship preset TOML sample to stdout; never edits the user's config."""
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'iarch/settings-app'))
from iarch_settings.look.record import effective

data=json.loads((ROOT/'data/shell/prompt-presets.json').read_text(encoding='utf-8'))
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('preset',choices=sorted(data['presets']))
parser.add_argument('--ascii',action='store_true',help='render the preset ASCII fallback')
args=parser.parse_args()
preset=data['presets'][args.preset]
if args.preset=='pure-fish':
    print('# Pure Fish fallback: no Starship configuration needed.')
else:
    prompt_format=preset.get('format_ascii',preset['format']) if args.ascii else preset['format']
    print('format = '+json.dumps(prompt_format,ensure_ascii=False))
    print('right_format = '+json.dumps(preset['right_format'],ensure_ascii=False))
    print('palette = "iarch"')
    print('add_newline = false')
    palette=effective(Path.home())["palette"]
    print("[palettes.iarch]")
    for role in ("background", "surface", "text", "text-muted", "accent", "accent-2", "success", "warning", "danger", "info"):
        print(f'{role.replace("-", "_")} = '+json.dumps(palette[role]))
    for module, values in data.get("modules", {}).items():
        print(f"\n[{module}]")
        for key, value in values.items():
            print(f"{key} = {json.dumps(value, ensure_ascii=False)}")
