# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Decide what the launcher is being asked to do, from what was typed.

Purpose
    A search-first launcher has to answer five different questions with one text
    box: find an application, do arithmetic, convert a unit, insert an emoji, or
    search the web. Part 3 fixes the prefixes (``>`` system, calculator, ``:``
    emoji, web), so the routing is a small pure function rather than a stack of
    conditionals inside a QML handler.

Inputs
    The typed string. Nothing else: no files, no environment, no network.

Outputs
    A `Routed` value naming the mode and carrying the argument the mode needs.
    Modes are closed: a string this module does not understand is `search`, which
    is the safe answer because it does not run anything.

Why not evaluate
    The calculator half is `launcher_math.calculate`, which parses with ``ast``
    rather than ``eval``. This module only decides *that* something looks like
    arithmetic; it never computes it, so a bug here cannot become an execution.
"""
from __future__ import annotations

import re
from typing import NamedTuple

#: The most characters a launcher query may carry. Beyond this a person is not
#: searching, they are pasting, and every mode refuses rather than truncating.
MAX_QUERY = 256

#: Longest expression handed to the calculator. ``launcher_math`` enforces the
#: same bound; this one exists so a 400-character paste is refused as a query
#: rather than as an expression.
MAX_EXPRESSION = 128

#: Mode names. ``web`` exists only when a search engine URL is configured, so a
#: build with no engine never claims it can search the web.
MODES = ('application', 'calculator', 'conversion', 'emoji', 'system', 'web', 'search', 'clipboard')

#: ``5 km to mi``, ``12 in in cm``, ``100 f to c``. The unit words come from
#: launcher_math's own tables; this pattern only finds the shape.
_CONVERSION = re.compile(
    r'^\s*(?P<value>[0-9eE+*/%().\s-]{1,64}?)\s*(?P<source>[a-z]{1,4})\s+(?:to|in|->)\s+(?P<target>[a-z]{1,4})\s*$',
    re.IGNORECASE)

#: Arithmetic: digits, operators, parentheses and a decimal point, at least one
#: digit, and no letters. ``-`` alone is not an expression.
_ARITHMETIC = re.compile(r'^[\s0-9.+\-*/%()eE^]+$')

#: ``:smile`` or ``:smile_name``. The emoji name alphabet is what the emoji list
#: uses; anything else is not a name.
_EMOJI = re.compile(r'^:[a-z0-9_+\-]{1,60}$')

#: ``;`` opens the clipboard history, and what follows it filters. ``;`` alone
#: shows everything recent; ``;secret`` filters. The semicolon is used because a
#: clipboard entry can start with almost any character, so the prefix must not be
#: something a person would paste by accident.
_CLIPBOARD = re.compile(r'^;\s?(?P<filter>[^\n]{0,120})$')

#: System commands: ``> lock``, ``>reload``. A single ``>`` with nothing after it
#: is a prefix the person is still typing.
_SYSTEM = re.compile(r'^\s*>\s*(?P<command>[a-z0-9_\- ]{1,64})?$')


class Routed(NamedTuple):
    """What the launcher should do, and with what."""

    mode: str
    argument: str
    #: A short explanation for the UI: "Calculator", "12 in → cm", ":smile".
    label: str = ''


def _system_commands(source: dict) -> list:
    return sorted(source)


def route(text: str, system_commands=(), engine_template: str = '') -> Routed:
    """Classify one query.

    ``system_commands`` is the closed list of verbs the ``>`` prefix accepts, so a
    typed word that is not in it falls through to a search instead of being sent
    to a dispatcher. ``engine_template`` is a URL containing ``{query}``; when it
    is empty the web mode is never offered.
    """
    if not isinstance(text, str):
        raise ValueError('query must be text')
    if len(text) > MAX_QUERY:
        raise ValueError(f'query is longer than {MAX_QUERY} characters')
    stripped = text.strip()
    if not stripped:
        return Routed('application', '', '')

    system = _SYSTEM.match(stripped)
    if system:
        command = (system.group('command') or '').strip()
        if not command:
            return Routed('system', '', 'System')
        if command in system_commands:
            return Routed('system', command, '> ' + command)
        # A verb this build does not have must not be executed, and must not be
        # silently dropped either: it is a search that will find nothing.
        return Routed('search', command, 'No such command')

    if _EMOJI.match(stripped):
        return Routed('emoji', stripped[1:], stripped)

    clipboard = _CLIPBOARD.match(stripped)
    if clipboard:
        return Routed('clipboard', clipboard.group('filter').strip(), 'Clipboard')

    conversion = _CONVERSION.match(stripped)
    if conversion:
        value = conversion.group('value').strip()
        if value and _ARITHMETIC.match(value) and _has_digit(value):
            return Routed('conversion', stripped,
                          f"{value} {conversion.group('source').lower()} → {conversion.group('target').lower()}")

    if _ARITHMETIC.match(stripped) and _has_digit(stripped) and len(stripped) <= MAX_EXPRESSION:
        # A bare number is a search for that number, not a calculation that echoes
        # itself back.
        if not re.fullmatch(r'\s*[0-9.]+\s*', stripped):
            return Routed('calculator', stripped, 'Calculator')

    if engine_template and stripped.startswith('?') and not stripped.startswith('? '):
        # "?term" is an explicit web search; "? term" is a question for the app
        # search, which may well have a better answer than the web.
        return Routed('web', stripped[1:], 'Search the web')

    return Routed('search', stripped, '')


def _has_digit(value: str) -> bool:
    return any(character.isdigit() for character in value)


def web_url(template: str, query: str) -> str:
    """Turn an engine template into a URL, or raise.

    The template is configuration, not input, and is still validated: a template
    without ``{query}`` would silently search for nothing, and one that does not
    start with ``https://`` would send a query over plain text.
    """
    if not isinstance(template, str) or '{query}' not in template or not template.startswith('https://'):
        raise ValueError('the search engine template must be an https URL containing {query}')
    if not isinstance(query, str) or not query.strip():
        raise ValueError('nothing to search for')
    from urllib.parse import quote_plus
    return template.replace('{query}', quote_plus(query.strip()[:MAX_QUERY]))
