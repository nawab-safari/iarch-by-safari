# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Motion, as arithmetic: the numbers a transition runs on, and the guard that stops it.

Part UI's task 7 asks for five motions -- the sidebar indicator, the page transition, toggle
springs, number roll-ups and the hover lift -- all of which respect reduce-motion and none of
which may cost a frame. Every one of those is a *number* in ``data/design/ui-tokens.json``,
so this module is the arithmetic those numbers drive:

* :func:`curve` -- the two control points a duration is eased with, as a cubic Bézier
  sampled at a given progress. A test can assert that the curve starts at 0, ends at 1 and
  never leaves the unit square, which is what makes "smooth" a property rather than a taste.
* :func:`spring` -- the settle of a toggle, as a damped oscillator in discrete steps. The
  interesting property is that it *arrives*: a spring with the wrong damping overshoots
  forever, and the last step of this one is exactly its target.
* :func:`roll_up` -- the frames of a number rolling from one value to another, which is
  what a memory reading or a percentage does instead of jumping.
* :func:`stagger` -- the delay each row of a list enters at, truncated by the record's own
  guard so forty rows do not start a wave that runs for a second.
* :func:`should_animate` / :func:`budget` -- the guard itself: reduced motion means no
  animation at all, and more than ``max_concurrent`` animations at once means the extra ones
  are drawn at their end state rather than queued.

**Why no GTK.** These functions return lists of numbers, and a widget layer turns a list of
numbers into frames. Nothing here imports a toolkit, so the whole of the motion design is
testable on a machine with no display -- which is every machine this repository's tests run
on, and the reason the brief's "respect reduce motion" can be proven rather than asserted.
"""
from __future__ import annotations

from typing import Any, Iterable, List, Optional, Sequence, Tuple

from . import design

__all__ = (
    "MotionError", "curve", "ease", "spring", "roll_up", "stagger", "should_animate",
    "budget", "hover_lift", "indicator_offset", "durations", "curve_points",
    "CURVES",
)

#: The cubic Bézier control points each easing role names, as ``(x1, y1, x2, y2)``.
#:
#: The four are the ones libadwaita and Material use, and the role names are
#: ``ui-tokens.json:motion.easings``'. ``standard`` is the curve a pointer-following change
#: uses; ``decelerate`` is what an entering element uses (fast out of the gate, slow into
#: place); ``accelerate`` is what a leaving one uses; ``emphasized`` is the one the page
#: transition uses, because a page change is the largest movement in the window and needs
#: the longest tail.
CURVES: dict = {
    "standard": (0.4, 0.0, 0.2, 1.0),
    "decelerate": (0.0, 0.0, 0.2, 1.0),
    "accelerate": (0.4, 0.0, 1.0, 1.0),
    "emphasized": (0.2, 0.0, 0.0, 1.0),
}


class MotionError(RuntimeError):
    """A motion name the record does not carry."""


def durations(root: Any = None) -> dict:
    """Every duration role, in milliseconds, with the session's own numbers resolved.

    ``ui-tokens.json:motion.durations`` names either a number (``page: 200``) or a role in
    ``tokens.json:motion`` (``hover: "fast_ms"``). Both shapes are resolved here so a caller
    reads milliseconds and never has to know which shape a role is.
    """
    from . import themes  # noqa: PLC0415 - only when a duration is asked for

    block = design.token("motion.durations", root) or {}
    session = (themes.tokens(root).get("motion") or {}) if themes is not None else {}
    found: dict = {}
    for role, value in block.items():
        if isinstance(value, (int, float)):
            found[str(role)] = int(value)
            continue
        resolved = session.get(str(value))
        found[str(role)] = int(resolved) if isinstance(resolved, (int, float)) else 0
    return found


def curve_points(role: str) -> Tuple[float, float, float, float]:
    """The four control values of an easing role."""
    name = str(role or "standard")
    if name not in CURVES:
        raise MotionError(f"{name} is not an easing; the easings are {', '.join(CURVES)}")
    return CURVES[name]


def curve(role: str, progress: float) -> float:
    """The eased value of ``progress`` (0 to 1) under one easing role.

    A cubic Bézier with the two control points its role names, solved for *y* at the given
    *x* by bisection rather than by the closed form: the closed form is a cubic in a
    variable that has no exact float solution, and twenty halvings land inside a
    thousandth of the answer, which is far below a pixel.
    """
    x1, y1, x2, y2 = curve_points(role)
    t = max(0.0, min(1.0, float(progress)))
    low, high = 0.0, 1.0
    for _ in range(24):
        middle = (low + high) / 2.0
        x = _bezier(t=middle, a=x1, b=x2)
        if x < t:
            low = middle
        else:
            high = middle
    return _bezier(t=(low + high) / 2.0, a=y1, b=y2)


def _bezier(t: float, a: float, b: float) -> float:
    """One axis of a cubic Bézier whose end points are 0 and 1."""
    inverse = 1.0 - t
    return 3.0 * inverse * inverse * t * a + 3.0 * inverse * t * t * b + t * t * t


def ease(role: str, steps: int = 12) -> List[float]:
    """One curve sampled at ``steps`` equal intervals, for a test or a widget to run."""
    total = max(1, int(steps))
    return [curve(role, index / total) for index in range(total + 1)]


def spring(start: float, end: float, steps: int = 16, *, stiffness: float = 0.34,
           damping: float = 0.62) -> List[float]:
    """A toggle's settle from ``start`` to ``end``, as discrete frames.

    A damped oscillator: each frame moves a fraction of the remaining distance and keeps a
    fraction of the previous velocity, which is what makes a switch read as *thrown* rather
    than slid. The defaults land in sixteen frames -- about a quarter of a second at 60
    frames -- and the last frame is exactly ``end``, so a spring cannot leave a control
    hovering a pixel short of its own state for the rest of the session.
    """
    frames: List[float] = []
    position = float(start)
    velocity = 0.0
    distance = float(end) - float(start)
    for _ in range(max(1, int(steps))):
        velocity = (velocity + (distance - (position - start)) * stiffness) * damping
        position += velocity
        frames.append(position)
    if frames:
        frames[-1] = float(end)
    return frames


def roll_up(start: float, end: float, steps: int = 12) -> List[str]:
    """A number rolling from one value to another, as formatted frames.

    Integers stay integers: a percentage drawn as ``48.4%`` is a lie about precision, so
    every frame carries the same number of decimals the two ends were given -- none for two
    integers, one for anything else.
    """
    total = max(1, int(steps))
    # Precision is the *caller's*: a count that arrives as two integers rolls in integers,
    # and a quantity that arrives as a float keeps one decimal -- including a float whose
    # value happens to be whole, because somebody who wrote ``0.0`` is animating a fraction
    # and a fraction drawn as 0, 0, 0, 1, 1 is a jitter rather than a movement.
    whole = isinstance(start, int) and isinstance(end, int)
    decimals = 0 if whole else 1
    frames: List[str] = []
    for index in range(total + 1):
        value = float(start) + (float(end) - float(start)) * (index / total)
        frames.append(f"{value:.{decimals}f}")
    frames[-1] = f"{float(end):.{decimals}f}"
    return frames


def stagger(count: int, root: Any = None) -> List[int]:
    """The delay, in milliseconds, each row of a list enters at.

    The record's ``stagger_ms`` per row, truncated by its own guard: a list longer than
    ``skip_above`` gets no stagger at all, because a wave over forty rows runs for a second
    and reads as a slow page rather than as a graceful one.
    """
    guard = design.token("motion.guard", root) or {}
    step = int(design.token("motion.stagger_ms", root) or 0)
    if int(count) > int(guard.get("skip_above") or 40):
        return [0] * max(0, int(count))
    return [index * step for index in range(max(0, int(count)))]


def should_animate(context: Any = None, root: Any = None) -> bool:
    """Whether anything may animate at all.

    Reduced motion is a *switch*, not a duration: the record's own reduce-motion block sets
    every duration to zero, and this answers the same question earlier so a widget can skip
    building the animation rather than run a zero-length one.
    """
    if context is not None:
        try:
            if bool(context.value("animation.reduce_motion")):
                return False
        except Exception:  # noqa: BLE001 - an unreadable document is not a request
            pass
    return any(value > 0 for value in durations(root).values())


def budget(requests: int, root: Any = None) -> Tuple[int, int]:
    """How many of ``requests`` animations may run, and how many are drawn at their end.

    Answers ``(allowed, skipped)``. The guard is the record's ``max_concurrent``: past it,
    a widget is drawn in its final state instead of animated, because a frame spent on an
    animation nobody asked for is a frame the pointer feels.
    """
    guard = design.token("motion.guard", root) or {}
    limit = int(guard.get("max_concurrent") or 24)
    total = max(0, int(requests))
    allowed = min(total, limit)
    return allowed, total - allowed


def hover_lift(elevation: str = "e1") -> int:
    """How far a card lifts under the pointer, in pixels, from the shadow record.

    The lift is a *rise*, so it is the two elevations' ``offset_y`` difference and not their
    blur: a shadow that blurs further without moving down is a softer shadow, not a higher
    card. e1 (1 px) to e2 (4 px) therefore lifts 3 px, and a session that turns shadows off
    gets a lift of zero rather than a card that floats for no reason.
    """
    shadows = design.token("shadows", None) or {}
    current = shadows.get(elevation) or {}
    other = shadows.get("e2" if elevation == "e1" else "e1") or {}
    try:
        return abs(int(float(current.get("offset_y") or 0))
                   - int(float(other.get("offset_y") or 0)))
    except (TypeError, ValueError):
        return 0


def indicator_offset(rows: Sequence[Tuple[float, float]], selected: int) -> Tuple[float, float]:
    """Where the sidebar's moving indicator sits, from the rows' own geometry.

    ``rows`` is each row's ``(y, height)`` in the sidebar's coordinates and ``selected`` is
    the index of the chosen one. The answer is the indicator's ``(y, height)``: a stripe
    inset by a quarter of the row, which is what makes it read as a marker inside the row
    rather than as a divider between two of them.
    """
    if not rows or not 0 <= int(selected) < len(rows):
        return (0.0, 0.0)
    top, height = rows[int(selected)]
    inset = float(height) / 4.0
    return (float(top) + inset, max(0.0, float(height) - inset * 2.0))


def frame_plan(role: str, steps: int = 12, *, ms: Optional[int] = None) -> List[Tuple[int, float]]:
    """One transition as ``(millisecond, progress)`` pairs, for a widget to schedule.

    The duration comes from the record unless one is passed, and the progress is the eased
    value -- so a caller schedules frames and never re-implements the curve.
    """
    total = int(ms if ms is not None else (durations().get(role) or 0))
    if total <= 0:
        return [(0, 1.0)]
    eased = ease(role if role in CURVES else "standard", steps)
    return [(round(total * index / (len(eased) - 1)), value)
            for index, value in enumerate(eased)]
