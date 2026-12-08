#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Bounded JSON-in/JSON-out launcher calculation and search helper.

Desktop search reads local metadata only. Explicit activation delegates a checked
application ID to gtk-launch without interpreting Exec or invoking a shell.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from iarch.lib.launcher_math import calculate, convert  # noqa: E402
from iarch.lib.launcher_search import rank  # noqa: E402
from iarch.lib.launcher_modes import route, web_url  # noqa: E402
from iarch.lib import launcher_desktop, launcher_emoji, launcher_clipboard  # noqa: E402
from iarch.lib import capture_args  # noqa: E402


def respond(request):
    if not isinstance(request, dict):
        raise ValueError('request must be an object')
    action = request.get('action')
    if action == 'desktop-search' and set(request) == {'action', 'query'}:
        return {'results': launcher_desktop.search(request['query'])}
    if action == 'desktop-launch' and set(request) == {'action', 'id'}:
        return launcher_desktop.launch(request['id'])
    if action == 'calculate' and set(request) == {'action', 'expression'}:
        return {'result': str(calculate(request['expression']))}
    if action == 'convert' and set(request) == {'action', 'expression', 'from', 'to'}:
        return {'result': str(convert(request['expression'], request['from'], request['to']))}
    if action == 'search' and set(request) <= {'action', 'query', 'entries', 'frequency', 'limit'} and 'query' in request and 'entries' in request:
        return {'results': rank(request['query'], request['entries'], request.get('frequency'), request.get('limit', 30))}
    if action == 'route' and set(request) <= {'action', 'query', 'commands', 'engine'} and 'query' in request:
        routed = route(request['query'], request.get('commands') or (), request.get('engine') or '')
        return {'mode': routed.mode, 'argument': routed.argument, 'label': routed.label}
    if action == 'emoji' and set(request) <= {'action', 'query', 'limit'} and 'query' in request:
        return {'results': launcher_emoji.search(request['query'], request.get('limit', 24))}
    if action == 'web-url' and set(request) == {'action', 'template', 'query'}:
        return {'url': web_url(request['template'], request['query'])}
    if action == 'clipboard-list' and set(request) <= {'action', 'query'}:
        entries = launcher_clipboard.list_entries()
        if entries is None:
            return {'available': False, 'entries': []}
        return {'available': True,
                'entries': launcher_clipboard.filter_entries(entries, request.get('query', ''))}
    if action == 'colour-pick' and set(request) <= {'action', 'format', 'copy'}:
        return {'command': list(capture_args.colour_pick(request.get('format', 'hex'),
                                                         bool(request.get('copy', True))))}
    if action == 'colour-parse' and set(request) == {'action', 'stdout'}:
        return {'colour': capture_args.parse_colour(request['stdout'])}
    if action == 'screenshot-message' and set(request) == {'action', 'path'}:
        return {'message': capture_args.screenshot_message(request['path'])}
    if action == 'clipboard-copy' and set(request) == {'action', 'id'}:
        data = launcher_clipboard.decode(request['id'])
        if data is None:
            raise ValueError('that clipboard entry is no longer available')
        return {'id': request['id'], 'text': data.decode('utf-8', 'replace'),
                'bytes': len(data)}
    raise ValueError('invalid request')


def main():
    try:
        data = sys.stdin.buffer.read(1048577)
        if len(data) > 1048576:
            raise ValueError('request too large')
        request = json.loads(data.decode('utf-8'), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('invalid number')))
        print(json.dumps(respond(request), ensure_ascii=True, separators=(',', ':')))
        return 0
    except (ValueError, UnicodeError, RecursionError) as exc:
        print('launcher: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
