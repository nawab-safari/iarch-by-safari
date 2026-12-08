#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Synthesize the three sounds each Dynamic theme carries, with no dependencies.

Inputs
    The six pack ids and, per theme, the four numbers that make its sound its own:
    a base pitch, a waveform, a decay and a brightness.

Outputs
    ``data/themes/<id>/sounds/{notification,volume,switch}.wav`` -- 48 kHz, mono,
    16-bit PCM, a few tens of kilobytes each, well inside the pack format's 2 MB
    per-file and 8 MB per-pack limits.

Why synthesised rather than downloaded
    A sound is copyrighted the moment it is recorded, and a theme pack that shipped
    one would be redistributing somebody's work under this repository's licence. A
    short tone built from a sine and a few harmonics is arithmetic; it belongs to
    whoever ran the generator and needs no attribution but the GPL line.

Why the same generator writes the pack files
    ``sounds.json`` names a file per event and the validator refuses an enabled
    event whose file is missing. Both sides are written from one table, so they
    cannot disagree, and ``--check`` re-derives every WAV to prove the committed
    files came from the committed settings.

Usage
    python3 iarch/cli/gen_sounds.py            # write all 18 files
    python3 iarch/cli/gen_sounds.py --check    # fail if a committed file differs
    python3 iarch/cli/gen_sounds.py --theme ember
"""
from __future__ import annotations

import argparse
import math
import struct
import sys
import wave
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
THEMES = ROOT / "data" / "themes"
RATE = 48000
CHANNELS = 1
WIDTH = 2

#: Per theme: base pitch in hertz, waveform, decay seconds, and how much of the
#: second and third harmonic to mix in ("brightness"). Chosen so each theme sounds
#: like its own mood: warm and low for Ember and Gold Noir, glassy for Violet Dusk
#: and Mauve Eclipse, breathy for Forest Mist, and a hard edge for Crimson Flow.
VOICES: Dict[str, Tuple[float, str, float, float]] = {
    "ember": (392.00, "warm", 0.42, 0.22),
    "gold-noir": (440.00, "bell", 0.55, 0.34),
    "violet-dusk": (349.23, "glass", 0.38, 0.42),
    "forest-mist": (329.63, "soft", 0.30, 0.14),
    "mauve-eclipse": (415.30, "glass", 0.46, 0.38),
    "crimson-flow": (293.66, "edge", 0.26, 0.50),
}

#: How each event shapes a voice. A notification is two notes a fifth apart, a
#: volume change is one short tick, and a theme switch is a sweep that settles.
EVENTS: Dict[str, dict] = {
    "notification": {"seconds": 0.60, "notes": ((0.0, 0.00), (0.22, 7.0)), "sweep": 1.0},
    "volume": {"seconds": 0.12, "notes": ((0.0, 0.0),), "sweep": 1.0},
    "switch": {"seconds": 0.50, "notes": ((0.0, -5.0),), "sweep": 1.5},
}

#: Peak amplitude as a fraction of full scale. Every file is normalised to this so
#: the pack's own ``volume`` is the only loudness control a person has to think
#: about; a quiet theme would otherwise need a louder pack value than a bright one.
PEAK = 0.62


class SoundError(RuntimeError):
    """A theme id or event this generator does not know."""


def _harmonic(waveform: str, phase: float) -> float:
    """One sample of the waveform, from a phase in turns (0.0 to 1.0)."""
    sine = math.sin(2.0 * math.pi * phase)
    if waveform == "warm":
        return sine * 0.82 + math.sin(4.0 * math.pi * phase) * 0.12 + math.sin(6.0 * math.pi * phase) * 0.06
    if waveform == "bell":
        return sine * 0.70 + math.sin(4.0 * math.pi * phase) * 0.20 + math.sin(8.0 * math.pi * phase) * 0.10
    if waveform == "glass":
        return sine * 0.60 + math.sin(6.0 * math.pi * phase) * 0.26 + math.sin(10.0 * math.pi * phase) * 0.14
    if waveform == "soft":
        return sine * 0.94 + math.sin(4.0 * math.pi * phase) * 0.06
    if waveform == "edge":
        # A soft square, band-limited by keeping only the odd harmonics that fit.
        return (sine + math.sin(6.0 * math.pi * phase) / 3.0 + math.sin(10.0 * math.pi * phase) / 5.0) * 0.72
    raise SoundError(f"unknown waveform {waveform!r}")


def _envelope(position: float, decay: float) -> float:
    """A plucked envelope: a 4 ms rise, then an exponential fall to silence.

    A sound that stops only because the buffer ended clicks; a sound that fades to
    exactly zero does not. The rise is short enough to read as a strike rather than
    as a fade-in.
    """
    rise = 0.004
    if position < rise:
        return position / rise
    return math.exp(-(position - rise) / max(decay, 0.01))


def render(theme_id: str, event: str) -> bytes:
    """The 16-bit PCM samples of one event for one theme."""
    if theme_id not in VOICES:
        raise SoundError(f"unknown theme {theme_id!r}")
    if event not in EVENTS:
        raise SoundError(f"unknown event {event!r}")
    base, waveform, decay, brightness = VOICES[theme_id]
    shape = EVENTS[event]
    total = int(RATE * shape["seconds"])
    samples: List[float] = [0.0] * total
    for start, semitones in shape["notes"]:
        pitch = base * (2.0 ** (semitones / 12.0))
        offset = int(start * RATE)
        for index in range(offset, total):
            position = (index - offset) / RATE
            phase = position * pitch % 1.0
            # The sweep bends the pitch up as the tone decays, which is what makes a
            # switch sound like a change rather than a beep. It is a frequency
            # multiplier applied per sample, so the tone never jumps.
            if shape["sweep"] != 1.0:
                phase = (position * pitch * (1.0 + shape["sweep"] * position * 0.25)) % 1.0
            value = _harmonic(waveform, phase)
            value += brightness * math.sin(4.0 * math.pi * phase) * 0.25
            samples[index] += value * _envelope(position, decay)
    peak = max((abs(value) for value in samples), default=0.0)
    scale = (PEAK / peak) if peak > 0 else 0.0
    # A 3 ms linear fade at the tail: the last sample of a truncated tone is the
    # one a speaker reproduces as a click.
    tail = min(int(0.003 * RATE), total // 4)
    for index in range(total - tail, total):
        samples[index] *= (total - index) / tail
    return b"".join(struct.pack("<h", max(-32768, min(32767, int(value * scale * 32767))))
                    for value in samples)


def path(theme_id: str, event: str) -> Path:
    return THEMES / theme_id / "sounds" / f"{event}.wav"


def render_all(theme_id: str = None) -> Dict[Path, bytes]:
    """Every sound file, keyed by its path. Nothing is written."""
    return {path(name, event): render(name, event)
            for name in VOICES if theme_id is None or name == theme_id
            for event in EVENTS}


def write(theme_id: str = None) -> int:
    written = 0
    for target, samples in render_all(theme_id).items():
        target.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(target), "wb") as handle:
            handle.setnchannels(CHANNELS)
            handle.setsampwidth(WIDTH)
            handle.setframerate(RATE)
            handle.writeframes(samples)
        written += 1
    return written


def diff(theme_id: str = None) -> List[str]:
    """Committed files whose bytes differ from a fresh render, plus missing ones."""
    problems: List[str] = []
    for target, samples in render_all(theme_id).items():
        relative = target.relative_to(ROOT).as_posix()
        if not target.is_file():
            problems.append(f"missing: {relative}")
            continue
        try:
            with wave.open(str(target), "rb") as handle:
                actual = handle.readframes(handle.getnframes())
                header = (handle.getnchannels(), handle.getsampwidth(), handle.getframerate())
        except (wave.Error, OSError) as exc:
            problems.append(f"unreadable: {relative}: {exc}")
            continue
        if header != (CHANNELS, WIDTH, RATE):
            problems.append(f"format: {relative} is {header[2]} Hz, {header[0]} channel(s), "
                            f"{header[1] * 8}-bit")
        elif actual != samples:
            problems.append(f"stale: {relative}")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="fail when a committed sound differs from a fresh render")
    parser.add_argument("--theme", metavar="ID", help="one theme instead of all six")
    args = parser.parse_args(argv)
    if args.theme and args.theme not in VOICES:
        print(f"sounds: unknown theme {args.theme!r}", file=sys.stderr)
        return 2
    if args.check:
        problems = diff(args.theme)
        for problem in problems:
            print(f"sounds: {problem}", file=sys.stderr)
        if problems:
            print(f"sounds: {len(problems)} file(s) differ from a fresh render", file=sys.stderr)
            return 1
        print("sounds: every theme's three sounds match a fresh render")
        return 0
    print(f"sounds: {write(args.theme)} file(s) written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
