#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The sidebar's search: one field, one index, one ranked list.

Inputs
    The index :meth:`~iarch_settings.pages.plan.PagePlan.search_entries` already
    answers -- one entry per row across all fifteen pages -- and the text a person
    types.

Outputs
    A ranked list of destinations, each naming the page to show and the row to point
    at. Nothing here draws a widget or opens a page; the window does both, which is
    what lets this module be tested with no toolkit and no display.

Why the field is its own module
    ``window.py`` is already the largest widget module in the package. A search field
    that grew inside it would be a second navigation mechanism tangled into the first,
    and the ranking -- the only part with a wrong answer that is not obvious on screen
    -- would be unreachable from a test.

Why the ranking is not new
    :func:`iarch.lib.launcher_search.match_score` already answers "how well does this
    query match this line", with a length cap, a casefold and a deterministic
    tie-break, and the launcher has used it since Part 3. A second matcher here would
    be a second answer to the same question, and the two would drift. This module only
    decides *what* to match against and how to order the ties.

Why a result is a destination and not a row
    A person who types ``blur`` wants the page that owns the blur switch, not a copy of
    the switch inside a results list: a settings row outside its page has no context
    for what its value means against the rest of that page. So the list navigates. The
    row is carried anyway, because the page has to know what to point at when it
    arrives -- see :func:`highlight_for`.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iarch.lib.launcher_search import match_score  # noqa: E402

__all__ = ("RESULT_LIMIT", "MINIMUM_QUERY", "rank", "highlight_for", "search_entries",
           "is_query")

#: How many destinations the list shows at once. Above this a results list is a second
#: sidebar, and the reason to type is to narrow rather than to scroll.
RESULT_LIMIT = 12

#: One character is enough: a person who types ``b`` expects the blur and bar rows,
#: and refusing until the third character makes the field feel broken.
MINIMUM_QUERY = 1

#: Longer than the launcher's own cap would ever be useful in a settings search, and
#: short enough that a pasted paragraph cannot make the ranking quadratic.
MAXIMUM_QUERY = 128


def is_query(text: Any) -> bool:
    """Whether ``text`` is worth ranking: a real string inside the length bounds."""
    return isinstance(text, str) and MINIMUM_QUERY <= len(text.strip()) <= MAXIMUM_QUERY


def search_entries(plans: Iterable[Any]) -> List[Dict[str, Any]]:
    """The index, flattened from every page plan, in sidebar order.

    The order is the sidebar's and is kept as the final tie-break, so two rows that
    match equally well appear in the order a person would find them by browsing,
    rather than in whatever order a dictionary happened to yield.
    """
    entries: List[Dict[str, Any]] = []
    for plan in plans:
        for entry in plan.search_entries():
            row = dict(entry)
            row["order"] = len(entries)
            entries.append(row)
    return entries


def rank(query: Any, entries: Sequence[Dict[str, Any]],
         limit: int = RESULT_LIMIT) -> List[Dict[str, Any]]:
    """The destinations matching ``query``, best first.

    Three things decide the order, in this order, because each is the reason a person
    would be annoyed by the previous one alone:

    1. **How well the text matches.** :func:`match_score` on the row's own title first
       and only then on the whole collected line, so typing ``blur`` ranks the row
       called "Blur" above a row on another page whose subtitle happens to mention it.
    2. **That the match was on the row rather than on its page.** A row whose own text
       matched is what was asked for; a page whose name matched is somewhere to start
       reading. This is folded into the score as a documented penalty rather than a
       separate pass, so the ordering stays a single comparison.
    3. **The sidebar's order**, so equal matches do not shuffle between keystrokes.

    An entry that does not match at all is absent, not last: a results list that shows
    everything on an empty query is the list of all 495 rows, which is not an answer.
    """
    if not is_query(query):
        return []
    text = query.strip()
    scored: List[Tuple[int, int, Dict[str, Any]]] = []
    for entry in entries:
        own = _score_own(text, entry)
        whole = match_score(text, str(entry.get("text", "")))
        if own is None and whole is None:
            continue
        # A row's own match beats a match found only in its page's collected text.
        score = own if own is not None else (whole or 0) - _PAGE_ONLY_PENALTY
        scored.append((-score, int(entry.get("order", 0)), entry))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [{key: value for key, value in entry.items() if key != "order"}
            for _score, _order, entry in scored[:max(0, limit)]]


#: What a match that was found only in the page's collected text is worth against one
#: found in the row's own title or subtitle. Large enough that any row-name match wins,
#: small enough that such an entry still outranks nothing at all.
_PAGE_ONLY_PENALTY = 1000


def _score_own(text: str, entry: Dict[str, Any]) -> Optional[int]:
    """The best score for ``text`` against the row's own words, or ``None``.

    The row's own title outranks the group it sits in, and a **word** match outranks a
    scattered one. The second half matters more than it looks: ``match_score`` is a
    subsequence matcher, so ``bar`` matches "Keys on this page" through b-a-r spread
    across three words and the only row on the Bar page that a person did not want is
    the one they get. A subsequence match is still offered -- ``anm`` should find
    "Animation" -- but it is penalised below any match on a whole word, so it cannot
    displace one.
    """
    best: Optional[int] = None
    for field, weight in (("row", 0), ("group", _GROUP_PENALTY)):
        value = entry.get(field)
        if not isinstance(value, str) or not value:
            continue
        score = match_score(text, value)
        if score is None:
            continue
        if not _word_match(text, value):
            score -= _SCATTERED_PENALTY
        score -= weight
        if best is None or score > best:
            best = score
    return best


#: Charged when a match is in the row's group name rather than in the row itself.
_GROUP_PENALTY = 800

#: Charged when the characters matched are spread across words instead of sitting in
#: one. Larger than :data:`_GROUP_PENALTY` so "this row says it" beats "this row's
#: page mentions it" however the mention is spelled.
_SCATTERED_PENALTY = 2000


def _word_match(query: str, value: str) -> bool:
    """Whether ``query`` appears in ``value`` as part of a single word.

    Casefolded and compared on the characters themselves rather than on a regex,
    because a person's query is arbitrary text and not a pattern.
    """
    folded = value.casefold()
    needle = query.casefold().strip()
    if not needle:
        return False
    return any(needle in word for word in folded.split())


def highlight_for(query: Any, entries: Sequence[Dict[str, Any]]) -> Optional[str]:
    """The row the arriving page should point at, or ``None``.

    The page is shown and then this names the one row to mark, because scrolling to a
    row is a widget operation the window does and a decision about *which* row is not.
    """
    ranked = rank(query, entries, limit=1)
    if not ranked:
        return None
    row = str(ranked[0].get("row") or "").strip()
    return row or None
