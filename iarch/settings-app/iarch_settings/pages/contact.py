# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The Contact page, which is the About page's Developer card by another name.

Part UI made Contact an alias. There is one Developer card in this application and it
lives on About: a name, a company, a one-line role, and six icon buttons -- portfolio,
GitHub profile, this repository, issues, releases, email -- each with **Open** and
**Copy**, so the two things a person does with an address are both one click away and
neither of them needs a browser.

Why an alias rather than a second page. The reach-a-human surface used to be its own
page with its own layout: a headline, a portfolio button, an expander listing five
channels it deliberately did not draw, and four rows explaining the link rules. That is
the same information About's card carries, drawn twice, and two drawings of one card is
two places for the same address to disagree with itself. So this module keeps the
*plan* of a Contact page -- the id, the title, the search keywords -- and returns the
Developer card, which About builds from the same service:

* ``display_name``, ``company`` and ``role`` come from
  ``data/contacts.default.json``, so the card is never empty on a machine nobody has
  edited;
* the six buttons come from that document's ``links`` block, through
  :func:`iarch_settings.services.contacts.card_links`, and each one carries the same
  :func:`iarch_settings.services.links.check_uri` verdict the rows below it carry, so
  the card and the rows cannot disagree about what is safe to open;
* a role with no value draws no button rather than a button that opens nothing.

Two rules still decide what is safe to put on screen, and both live in
:mod:`iarch_settings.services.links` rather than here: the scheme allowlist (``https``,
``mailto``, ``tel``) and the shape checks (a hostname, an address, a number). The service
returns a verdict and a reason, so a refused address is drawn with the reason instead of
vanishing -- a row that disappeared would leave a person wondering whether what they
typed was saved.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from ..services import contacts, links
from . import page as registry_page
from .about import CARD_ROLES
from .plan import Banner, Context, Group, PagePlan, Row

PAGE_ID = "contact"


# --------------------------------------------------------------------- readers


def data() -> Dict[str, Any]:
    """Everything the page needs before it draws a row."""
    try:
        return contacts.available()
    except contacts.ContactsError:
        return {}


def display_name() -> str:
    """Whose page this is."""
    return str(data().get("display_name") or contacts.display_name())


def company_text() -> str:
    """The company or studio, or a sentence saying there is none.

    A state row cannot be empty -- a blank line under a name reads as a layout bug --
    so the reader answers with a sentence rather than with ``""``.
    """
    name = str(data().get("company") or contacts.company())
    return name if name else "Independent"


def role_text() -> str:
    """What they made, in one line."""
    return str(data().get("role") or contacts.role())


def portfolio_uri() -> str:
    """The portfolio address."""
    return str(data().get("portfolio", {}).get("url") or links.portfolio_url())


def portfolio_note() -> Optional[str]:
    """The record's own sentence about the portfolio."""
    note = (data().get("portfolio") or {}).get("note")
    return str(note) if note else None


def portfolio_button_text() -> str:
    """The label the record gives the button, so the page does not invent one."""
    return str((data().get("portfolio") or {}).get("button_label") or "Visit the portfolio")


def source_text() -> str:
    """Where the card came from, and whose copy wins."""
    return (f"{data().get('source') or 'data/contacts.default.json'}, and a copy of your own "
            f"in the configuration directory wins over it -- the same merge rule the "
            f"settings file uses")


def policy_text() -> str:
    """The scheme allowlist, as one sentence."""
    return ("a row may only be " + ", ".join(links.ALLOWED_SCHEMES) + "; "
            + ", ".join(links.REFUSED_SCHEMES) + " are refused outright, because a settings "
            "window that opened whatever its data file happened to contain would be a way to "
            "run something by editing a JSON document")


def checks_text() -> str:
    """What is checked about a link besides its scheme."""
    return ("the host is matched against the shape a hostname has, an address against the "
            "shape an email address has and a number against the shape a telephone number "
            "has; a control character, or a length past the recorded limits, refuses the row "
            "-- and the refusal arrives with a reason, so a row can say why instead of "
            "disappearing")


def problems_text() -> Optional[str]:
    """Anything the record's own load complained about."""
    found = data().get("problems") or []
    return "; ".join(str(item) for item in found) if found else None


def shown_count_text() -> str:
    """How many buttons the card draws and which of them could not be opened."""
    card = data().get("card") or []
    drawn = [item for item in card if item.get("shown")]
    refused = [item for item in drawn if not item.get("allowed")]
    if not drawn:
        return "no address is set, so the card draws no button"
    if refused:
        return (f"{len(drawn)} button(s), and {len(refused)} address(es) the link rules "
                f"refuse: " + ", ".join(str(item.get("role")) for item in refused))
    return f"{len(drawn)} button(s), every address allowed by the link rules"


def _card_button(role: str) -> Row:
    """One card button as a link row: its value, its verdict and its reason.

    A row rather than a widget, so the card is data like every other part of this
    application. The action is :func:`contact.open_card_link`; the row's ``action``
    contract is zero-argument, so one zero-argument opener per role is built below.
    """
    for item in data().get("card") or []:
        if item.get("role") != role:
            continue
        texts = CARD_ROLES.get(role, {})
        return Row(
            "link", str(texts.get("label") or role.replace("-", " ").title()),
            uri_source=f"contact.card_uri_{role}", action=f"contact.open_card_{role}",
            icon=str(texts.get("icon") or "insert-link-symbolic"),
            subtitle=str(item.get("reason") or texts.get("subtitle") or item.get("value") or ""),
            keywords=tuple(str(texts.get("keywords") or "").split()) + (role, "link",
                                                                       "open", "copy"))
    return Row("state", str(role).title(), source="contact.missing_role_text",
               icon="dialog-warning-symbolic",
               subtitle="The record has no value for this role")


def missing_role_text() -> str:
    """What a button says when the record stopped carrying its role."""
    return "this address is not in the record, so there is nothing to open"


def _card_uri(role: str) -> Callable[[], str]:
    def read() -> str:
        for item in data().get("card") or []:
            if item.get("role") == role:
                return str(item.get("value") or "")
        return ""

    read.__name__ = f"card_uri_{role}"
    read.__doc__ = f"The {role} address the card's button opens."
    return read


def _card_opener(role: str) -> Callable[[], bool]:
    def open_it() -> bool:
        for item in data().get("card") or []:
            if item.get("role") == role:
                # open_row checks the value again on the way out: the document is a
                # file a person edits while this window is up.
                return contacts.open_row(item)
        return False

    open_it.__name__ = f"open_card_{role}"
    open_it.__doc__ = f"Open the {role} address, checked again on the way out."
    return open_it


def _card_copier(role: str) -> Callable[[], str]:
    def copy_it() -> str:
        for item in data().get("card") or []:
            if item.get("role") == role:
                return contacts.copy_value(item)
        return ""

    copy_it.__name__ = f"copy_card_{role}"
    copy_it.__doc__ = f"The {role} address, as the string a Copy button puts on the clipboard."
    return copy_it


for _role in contacts.CARD_LINKS:
    globals()[f"card_uri_{_role}"] = _card_uri(_role)
    globals()[f"open_card_{_role}"] = _card_opener(_role)
    globals()[f"copy_card_{_role}"] = _card_copier(_role)
del _role


def card_actions() -> List[Row]:
    """The six buttons, as rows: Open and Copy for each role that has an address."""
    rows: List[Row] = []
    for role in contacts.CARD_LINKS:
        rows.append(_card_button(role))
        rows.append(Row(
            "button", f"Copy the {role} address", action=f"contact.copy_card_{role}",
            icon="edit-copy-symbolic",
            subtitle="For a person who would rather paste it somewhere than open it",
            keywords=(role, "copy", "clipboard", "address")))
    return rows


# ------------------------------------------------------------------- the actions


def open_portfolio() -> bool:
    """Open the portfolio, through the same rule every link in this product is checked by."""
    return links.open_uri(portfolio_uri())


def copy_portfolio() -> str:
    """Put the portfolio address on the clipboard, and say what was copied."""
    for item in data().get("card") or []:
        if item.get("role") == "portfolio":
            return contacts.copy_value(item)
    return portfolio_uri()


# ------------------------------------------------------------------ the plan


def build(context: Context) -> PagePlan:
    """The Developer card, as the Contact page.

    It is deliberately the same groups About's card builds, in the same order, from the
    same service. A test asserts the two pages draw the same card; that is what "alias"
    means here -- not a link between two pages, but one card with two ways in.
    """
    spec = registry_page(PAGE_ID)

    who = Group(
        "Developer",
        Row("state", "Name", icon="avatar-default-symbolic", source="contact.display_name",
            keywords=("name", "nawab", "safari", "author", "maintainer", "developer")),
        Row("state", "Company", icon="emblem-system-symbolic", source="contact.company_text",
            keywords=("company", "studio", "development", "developer")),
        Row("state", "Role", icon="user-info-symbolic", source="contact.role_text",
            keywords=("role", "developer", "designer", "contact")),
        Row("state", "How many addresses", icon="insert-link-symbolic",
            source="contact.shown_count_text",
            keywords=("links", "addresses", "buttons", "count")),
        description="One card, drawn here and on About from the same record.",
        icon="user-round-symbolic",
        style_classes=("iarch-section-card",),
    )

    buttons = Group(
        "Open or copy",
        *card_actions(),
        description="Every address, with Open and Copy on it. A role with no address draws "
                    "no button rather than a button that opens nothing.",
        icon="insert-link-symbolic",
        style_classes=("iarch-section-card",),
    )

    groups: List[Group] = [who, buttons]

    groups.append(Group(
        "The rules behind a link",
        Row("state", "Which schemes are allowed", icon="insert-link-symbolic",
            source="contact.policy_text", keywords=("scheme", "https", "mailto", "tel",
                                                    "allowlist", "refused")),
        Row("state", "What else is checked", icon="object-check-symbolic",
            source="contact.checks_text",
            subtitle="Enforced in services/links.py, not here, so a second window that opens "
                     "a link is checked by the same rule",
            keywords=("host", "email", "tel", "control character", "length", "verdict")),
        Row("state", "Where the card comes from", icon="document-save-symbolic",
            source="contact.source_text", keywords=("contacts.default.json", "source",
                                                    "merge", "your copy")),
        Row("state", "Anything the load complained about", icon="dialog-warning-symbolic",
            source="contact.problems_text", keywords=("problems", "load", "record")),
        description="A link is data, and data that opens something is checked in one place.",
        icon="shield-check-symbolic",
        style_classes=("iarch-section-card",),
    ))

    return PagePlan(
        PAGE_ID, spec.label, *groups,
        description=spec.description, icon=spec.icon, keywords=spec.keywords,
        styles=("iarch-glass-card",),
        banners=(
            Banner("Contact is this page's other name: the card below is the same card "
                   "About draws, from one record, so the two can never disagree about an "
                   "address.",
                   kind="info", icon="dialog-information-symbolic"),
        ),
        header_actions=(
            Row("button", "Open the portfolio", action="contact.open_portfolio",
                icon="web-browser-symbolic",
                subtitle=portfolio_button_text(),
                keywords=("portfolio", "website", "open")),
            Row("button", "Copy the portfolio address", action="contact.copy_portfolio",
                icon="edit-copy-symbolic", keywords=("copy", "portfolio", "address")),
        ),
    )
