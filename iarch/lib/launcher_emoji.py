# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""A small, local emoji table: names, the character, and a synonym or two.

Purpose
    Part 3 asks the launcher for emoji as one of its modes. A complete emoji
    database is neither needed nor wanted here: it would be a large copied dataset
    with its own licence, and the shell shows this list in a launcher where a
    person types two or three letters and picks.

    The characters are Unicode code points, which are not copyrightable; the names
    are the conventional short names people already know. Nothing here is copied
    from a package or a dataset, and no file is read at runtime.

Inputs
    A query string. Outputs
    Up to ``limit`` matches as ``{"name", "char", "keywords"}``, ranked so an exact
    name beats a prefix, which beats a synonym, which beats a subsequence — the
    same ordering the application search uses.
"""
from __future__ import annotations

MAX_QUERY = 32
MAX_RESULTS = 50

#: name -> (character, extra search words). Kept deliberately short and grouped by
#: what a launcher is usually used for, not by the Unicode blocks.
_EMOJI = {
    'check': ('\u2714', 'done yes ok tick'),
    'cross': ('\u2716', 'no wrong delete'),
    'warning': ('\u26a0', 'careful alert'),
    'info': ('\u2139', 'information about'),
    'star': ('\u2b50', 'favourite favorite important'),
    'heart': ('\u2764', 'love like'),
    'fire': ('\U0001f525', 'hot lit good'),
    'thumbsup': ('\U0001f44d', 'yes ok approve plus one'),
    'thumbsdown': ('\U0001f44e', 'no disapprove minus one'),
    'wave': ('\U0001f44b', 'hello hi bye'),
    'clap': ('\U0001f44f', 'applause nice well done'),
    'rocket': ('\U0001f680', 'launch ship deploy fast'),
    'sparkles': ('\u2728', 'new clean shiny magic'),
    'bug': ('\U0001f41b', 'issue defect fixme'),
    'wrench': ('\U0001f527', 'fix tool repair settings'),
    'gear': ('\u2699', 'settings config options'),
    'lock': ('\U0001f512', 'secure private locked'),
    'unlock': ('\U0001f513', 'open insecure'),
    'key': ('\U0001f511', 'password secret credential'),
    'shield': ('\U0001f6e1', 'security protect safe'),
    'terminal': ('\U0001f4bb', 'shell console command code'),
    'file': ('\U0001f4c4', 'document page text'),
    'folder': ('\U0001f4c1', 'directory path'),
    'calendar': ('\U0001f4c5', 'date schedule day'),
    'clock': ('\U0001f570', 'time hour minute'),
    'alarm': ('\u23f0', 'timer wake'),
    'bell': ('\U0001f514', 'notification alert ring'),
    'mute': ('\U0001f507', 'silent quiet volume off'),
    'speaker': ('\U0001f50a', 'volume sound loud'),
    'music': ('\U0001f3b5', 'song track audio play'),
    'pause': ('\u23f8', 'stop hold'),
    'camera': ('\U0001f4f7', 'photo screenshot capture'),
    'video': ('\U0001f3a5', 'record film movie'),
    'monitor': ('\U0001f5a5', 'screen display desktop'),
    'battery': ('\U0001f50b', 'charge power energy'),
    'plug': ('\U0001f50c', 'power cable charge'),
    'wifi': ('\U0001f4f6', 'network wireless signal'),
    'bluetooth': ('\U0001f517', 'wireless pair device'),
    'globe': ('\U0001f310', 'web internet world browser'),
    'mail': ('\u2709', 'email message letter'),
    'chat': ('\U0001f4ac', 'message talk comment'),
    'phone': ('\U0001f4f1', 'mobile call'),
    'search': ('\U0001f50d', 'find magnify lookup'),
    'pencil': ('\u270f', 'edit write compose'),
    'clipboard': ('\U0001f4cb', 'copy paste list'),
    'save': ('\U0001f4be', 'disk store'),
    'trash': ('\U0001f5d1', 'delete remove bin'),
    'download': ('\u2b07', 'save fetch'),
    'upload': ('\u2b06', 'send push'),
    'arrow-right': ('\u27a1', 'next forward'),
    'arrow-left': ('\u2b05', 'back previous'),
    'arrow-up': ('\u2b06', 'top north'),
    'arrow-down': ('\u2b07', 'bottom south'),
    'refresh': ('\U0001f504', 'reload again sync'),
    'plus': ('\u2795', 'add new'),
    'minus': ('\u2796', 'remove subtract'),
    'question': ('\u2753', 'help unknown'),
    'exclamation': ('\u2757', 'important alert'),
    'sleep': ('\U0001f634', 'zzz tired suspend'),
    'coffee': ('\u2615', 'break drink cafe'),
    'sun': ('\u2600', 'day light bright'),
    'moon': ('\U0001f319', 'night dark sleep'),
    'cloud': ('\u2601', 'weather rain'),
    'snowflake': ('\u2744', 'cold winter freeze'),
    'leaf': ('\U0001f343', 'green nature eco'),
    'recycle': ('\u267b', 'reuse loop'),
    'package': ('\U0001f4e6', 'box build artifact'),
    'chart': ('\U0001f4c8', 'graph stats increase'),
    'book': ('\U0001f4d6', 'read docs manual'),
    'link': ('\U0001f517', 'url chain connect'),
    'pin': ('\U0001f4cc', 'stick important location'),
    'flag': ('\U0001f3f3', 'mark report'),
    'trophy': ('\U0001f3c6', 'win award first'),
    'zap': ('\u26a1', 'fast power energy'),
}


def _score(query: str, name: str, keywords: str):
    """Lower is better; ``None`` means the query does not match this emoji."""
    if not query:
        return 0
    if name == query:
        return 0
    if name.startswith(query):
        return 1 + (len(name) - len(query)) / 1000
    if query in keywords.split():
        return 2
    if query in keywords:
        return 3
    # Subsequence, so "thmb" still finds thumbsup.
    position = 0
    for character in query:
        position = name.find(character, position)
        if position < 0:
            return None
        position += 1
    return 4


def search(query: str, limit: int = 24) -> list:
    """Return matching emoji, best first. Never raises on a strange query."""
    if not isinstance(query, str):
        raise ValueError('query must be text')
    if len(query) > MAX_QUERY:
        raise ValueError(f'query is longer than {MAX_QUERY} characters')
    if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit <= MAX_RESULTS:
        raise ValueError('invalid result limit')
    needle = query.strip().lower().lstrip(':')
    ranked = []
    for name, (character, keywords) in _EMOJI.items():
        score = _score(needle, name, keywords)
        if score is None:
            continue
        ranked.append((score, name, character, keywords))
    ranked.sort(key=lambda item: (item[0], item[1]))
    return [{'name': name, 'char': character, 'keywords': keywords}
            for _, name, character, keywords in ranked[:limit]]


def lookup(name: str):
    """The character for one exact name, or None. Used by a keyboard shortcut."""
    if not isinstance(name, str):
        return None
    entry = _EMOJI.get(name.strip().lower().lstrip(':'))
    return entry[0] if entry else None
