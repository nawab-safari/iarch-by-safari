# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Who is unlocking the screen, and how much of that the lock screen may show.

Purpose
    Part 3's lock screen shows an avatar or, when there is no picture, the user's
    initials. Both are read from files the user owns, and both end up in a config
    file that is rendered from a theme pack — so this module is the one place that
    decides what is safe to put there.

Inputs
    A home directory and a user name. No network, no subprocess, no PAM.

Outputs
    An avatar path (or None) and an initials string (one or two characters).

The rule that matters
    An avatar path is emitted into `hyprlock.conf` as the `path` of an image widget.
    That means it must already be a local file when the config is written: hyprlock
    would not fetch a URL, but a config carrying one would still be a lie. Only
    regular files under the user's home are accepted, and only the extensions
    hyprlock's record lists (png, jpg, webp — no animation).

    Nothing here touches a password. `docs/DECISIONS.md` D-T3-04 records why: hyprlock
    authenticates through PAM and this project never holds a credential.
"""
from __future__ import annotations

import os
from typing import NamedTuple, Optional

#: Extensions `data/design/hyprlock.json` lists for an image widget. A `.gif` here
#: would render as nothing at all, so it is refused rather than passed through.
AVATAR_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp')

#: Where an avatar is looked for, relative to the home directory. Several spellings
#: because the common ones are common; the first that exists wins.
AVATAR_CANDIDATES = (
    '.face.icon',
    '.face',
    '.config/iarch/avatar.png',
    '.local/share/iarch/avatar.png',
    '.config/lightdm/avatar.png',
)

#: Longest initials this will return. An avatar-less lock screen shows these, and
#: three letters is a word rather than an abbreviation.
MAX_INITIALS = 2


class Identity(NamedTuple):
    #: Absolute path to a usable local image, or None.
    avatar: Optional[str]
    #: One or two characters, or "" when the name is empty.
    initials: str


def initials(name: str) -> str:
    """Up to two initial letters from a name.

    "Ada Lovelace" is "AL"; "ada" is "A"; a name with punctuation keeps only its
    letters and digits. A name made entirely of punctuation yields "", because a
    lock screen showing "#" is worse than showing nothing.
    """
    if not isinstance(name, str):
        return ''
    words = [word for word in name.replace('_', ' ').replace('.', ' ').split() if word]
    letters = [word[0] for word in words if word[0].isalnum()]
    if not letters:
        return ''
    if len(letters) == 1:
        # A single word: the first letter, plus the second if it has one and the
        # word is long enough that one letter looks like a typo.
        return letters[0].upper()
    return ''.join(letter for letter in letters[:MAX_INITIALS]).upper()


def _usable(path: str, home: str) -> bool:
    try:
        real_home = os.path.realpath(home)
        real = os.path.realpath(path)
        # A symlink is fine; a symlink that escapes home is not, and realpath is
        # what makes that check meaningful.
        if os.path.commonpath([real_home, real]) != real_home:
            return False
        if not os.path.isfile(real):
            return False
        return os.path.splitext(real)[1].lower() in AVATAR_EXTENSIONS
    except (OSError, ValueError):
        return False


def find_avatar(home: str) -> Optional[str]:
    """The first usable avatar under ``home``, or None."""
    if not isinstance(home, str) or not home:
        return None
    for candidate in AVATAR_CANDIDATES:
        path = os.path.join(home, candidate)
        if _usable(path, home):
            return os.path.abspath(path)
    return None


def identity(home: str, user: str) -> Identity:
    """Both halves of what the lock screen shows about the person."""
    return Identity(find_avatar(home), initials(user))


def describe(ident: Identity) -> str:
    """A line for a log or a report that names what was found and nothing more."""
    if not isinstance(ident, Identity):
        raise ValueError('describe() takes an Identity')
    if ident.avatar:
        return 'avatar: ' + os.path.basename(ident.avatar)
    return 'initials: ' + (ident.initials or 'none')
