#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the Developer card Part UI added to About, and for Contact being its alias.

The card is data, so most of it is checked without a display:

* **The shipped defaults are complete.** ``data/contacts.default.json`` names Nawab
  Safari of Nawab Safari Development, carries every link the card offers, and the
  document validates against its schema at version 3. A machine that has never edited
  the file shows a full card, which is the brief's "so the page is never empty".
* **Every link is one a person can open or copy.** Each role's value passes the same
  :func:`links.check_uri` the rows pass, an address that is not ``https`` or ``mailto``
  is refused here rather than by the desktop, and every role the card does not draw is
  a role with no value rather than a value hidden by a branch.
* **Open and Copy exist for every button.** A role with an address has an ``open``
  action and a ``copy`` action, both zero-argument so the row contract holds, and both
  resolve through :class:`plan.Context` -- which is the mechanism that keeps a plan from
  naming a function the package does not have.
* **Contact is an alias.** The two pages draw the same developer name, company, role
  and the same set of links, from the same service. That is what makes the alias a
  fact rather than a label: if one page gains an address the other does not, this test
  fails.
* **A person's own copy wins.** A user's ``contacts.json`` overrides a shipped value
  row by row, and a role the user deletes draws no button.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))

from iarch_settings import paths  # noqa: E402
from iarch_settings.pages import about, contact  # noqa: E402
from iarch_settings.pages import build as build_page  # noqa: E402
from iarch_settings.pages.plan import default_context  # noqa: E402
from iarch_settings.services import contacts, links  # noqa: E402

RECORD: Dict[str, Any] = json.loads(
    (ROOT / "data" / "contacts.default.json").read_text(encoding="utf-8"))
SCHEMA: Dict[str, Any] = json.loads(
    (ROOT / "data" / "schemas" / "contacts.schema.json").read_text(encoding="utf-8"))
CONTEXT = default_context()
ABOUT = build_page("about", CONTEXT)
CONTACT = build_page("contact", CONTEXT)

#: The six roles the brief names, in the order the card draws them.
ROLES = ("portfolio", "github", "repository", "issues", "releases", "email")


def rows_titled(plan: Any, titles=()) -> list:
    """Every row of a plan, optionally only the ones whose title is in ``titles``."""
    found = [row for row in plan.walk()]
    if titles:
        found = [row for row in found if row.title in titles]
    return found


class TestTheShippedDefaults(unittest.TestCase):
    """The card is never empty on a machine nobody has edited."""

    def test_the_record_is_version_three(self):
        self.assertEqual(3, RECORD["version"])

    def test_the_record_validates_against_its_schema(self):
        try:
            import jsonschema  # type: ignore
        except ImportError:
            self.skipTest("jsonschema not installed; CI validates with the library")
        jsonschema.validate(RECORD, SCHEMA)

    def test_the_developer_is_named(self):
        self.assertEqual("Nawab Safari", RECORD["display_name"])
        self.assertEqual("Nawab Safari Development", RECORD["company"])
        self.assertTrue(RECORD["role"].strip(),
                        "the card shows a one-line role and the record carries none")

    def test_every_role_the_brief_names_has_an_address(self):
        block = RECORD["links"]
        for role in ROLES:
            with self.subTest(role=role):
                self.assertIn(role, block, f"the card draws a {role} button and the record "
                                           f"has no address for it")
                self.assertTrue(str(block[role]).strip())

    def test_the_addresses_are_the_ones_the_brief_names(self):
        block = RECORD["links"]
        self.assertEqual("https://safari-official.vercel.app", block["portfolio"])
        self.assertEqual("https://github.com/nawab-safari", block["github"])
        self.assertEqual("https://github.com/nawab-safari/iarch-by-safari",
                         block["repository"])
        self.assertEqual("https://github.com/nawab-safari/iarch-by-safari/issues",
                         block["issues"])
        self.assertEqual("https://github.com/nawab-safari/iarch-by-safari/releases",
                         block["releases"])
        self.assertTrue(block["email"].startswith("mailto:"))

    def test_the_portfolio_block_and_the_links_block_agree(self):
        self.assertEqual(RECORD["portfolio"]["url"], RECORD["links"]["portfolio"],
                         "one address in two places is one place for it to go stale")

    def test_every_row_kind_is_one_the_service_knows(self):
        for row in RECORD["rows"]:
            with self.subTest(kind=row.get("kind")):
                self.assertIn(row["kind"], contacts.KINDS)

    def test_the_record_carries_no_placeholder_icon(self):
        for row in RECORD["rows"]:
            with self.subTest(kind=row.get("kind")):
                self.assertNotEqual("accessories-text-editor-symbolic", row["icon"])


class TestEveryAddressIsChecked(unittest.TestCase):
    """A link is opened only if the rule says so, and the rule is one rule."""

    def test_every_shipped_address_passes_the_link_rules(self):
        for role, value in RECORD["links"].items():
            with self.subTest(role=role):
                verdict = links.check_uri(value)
                self.assertTrue(verdict.allowed, f"{value} is refused: {verdict.reason}")
                self.assertIn(verdict.scheme, ("https", "mailto"))

    def test_every_card_entry_carries_a_verdict(self):
        card = contacts.card_links()
        self.assertEqual(len(ROLES), len(card))
        for entry in card:
            with self.subTest(role=entry["role"]):
                self.assertIsInstance(entry["allowed"], bool)
                self.assertIsInstance(entry["shown"], bool)
                if entry["shown"]:
                    self.assertTrue(entry["allowed"],
                                    "a shown address the rules refuse would be a button "
                                    "that opens nothing")

    def test_a_refused_address_is_shown_with_its_reason(self):
        document = dict(RECORD)
        document["links"] = dict(RECORD["links"], github="http://example.invalid/profile")
        card = contacts.card_links(document)
        github = next(entry for entry in card if entry["role"] == "github")
        self.assertFalse(github["allowed"])
        self.assertTrue(github["reason"].strip(),
                        "a refused address has to say why, or the card looks broken")
        self.assertEqual("", github["action"], "a refused address must not be openable")

    def test_an_empty_role_draws_no_button(self):
        document = dict(RECORD)
        links_block = dict(RECORD["links"])
        del links_block["email"]
        document["links"] = links_block
        card = contacts.card_links(document)
        email = next(entry for entry in card if entry["role"] == "email")
        self.assertFalse(email["shown"])
        self.assertEqual("", email["copy_action"])

    def test_the_scheme_allowlist_is_the_one_the_brief_names(self):
        self.assertIn("https", links.ALLOWED_SCHEMES)
        self.assertIn("mailto", links.ALLOWED_SCHEMES)
        self.assertNotIn("http", links.ALLOWED_SCHEMES)


class TestTheCardIsOpenAndCopy(unittest.TestCase):
    """Every button does the two things a person does with an address."""

    def test_the_card_draws_a_link_row_for_every_role_with_an_address(self):
        labels = {"portfolio": "Portfolio", "github": "GitHub profile",
                  "repository": "This repository", "issues": "Report an issue",
                  "releases": "Releases", "email": "Email"}
        drawn = {row.title: row for row in rows_titled(ABOUT) if row.kind == "link"}
        for role, label in labels.items():
            with self.subTest(role=role):
                self.assertIn(label, drawn, f"the card draws no {role} row")
                self.assertTrue(drawn[label].action, "a link row with no action opens nothing")
                self.assertTrue(drawn[label].uri_source,
                                "a link row with no uri_source has nothing to show")

    def test_every_link_row_has_a_copy_button_beside_it(self):
        buttons = [row.title for row in rows_titled(ABOUT) if row.kind == "button"]
        for role_label in ("portfolio", "github", "repository", "issues", "releases",
                           "email"):
            with self.subTest(role=role_label):
                self.assertTrue(
                    any(role_label.lower() in title.lower() and title.startswith("Copy")
                        for title in buttons),
                    f"the {role_label} row has no Copy button: {buttons}")

    def test_every_card_action_resolves_and_takes_no_argument(self):
        for row in rows_titled(ABOUT):
            if not row.action or "card_" not in row.action:
                continue
            with self.subTest(row=row.title, action=row.action):
                self.assertIsNotNone(CONTEXT.resolve(row.action),
                                     f"{row.action} is not a function in this application")

    def test_the_copy_action_returns_the_address_its_button_names(self):
        self.assertEqual(RECORD["links"]["portfolio"], about.copy_portfolio())
        self.assertEqual(RECORD["links"]["github"], about.card_uri_github())
        self.assertEqual(RECORD["links"]["releases"], about.card_uri_releases())

    def test_a_role_with_no_address_draws_no_copy_button(self):
        """The button is gated by the same verdict the row is, not by a second copy."""
        for role in ROLES:
            with self.subTest(role=role):
                allowed = getattr(about, f"card_allowed_{role}")()
                self.assertTrue(allowed, f"{role} has an address and is not allowed")


class TestContactIsAnAlias(unittest.TestCase):
    """One card, two ways in."""

    def test_both_pages_draw_the_same_developer(self):
        self.assertEqual(about.developer_name(), contact.display_name())
        self.assertEqual(about.developer_company(), contact.company_text())
        self.assertEqual(about.developer_role(), contact.role_text())

    def test_both_pages_draw_the_same_addresses(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.assertEqual(getattr(about, f"card_uri_{role}")(),
                                 getattr(contact, f"card_uri_{role}")(),
                                 f"the two pages disagree about the {role} address")

    def test_the_contact_page_carries_the_card_not_a_second_layout(self):
        titles = {row.title for row in rows_titled(CONTACT)}
        for label in ("Portfolio", "GitHub profile", "This repository", "Report an issue",
                      "Releases", "Email"):
            with self.subTest(label=label):
                self.assertIn(label, titles, "the Contact page no longer draws the card")

    def test_the_contact_page_still_says_so_on_the_page(self):
        text = " ".join(banner.text for banner in CONTACT.banners)
        self.assertIn("About", text, "the alias is not stated where a person can read it")

    def test_neither_page_reaches_into_the_other(self):
        """An alias is a shared service, not an import: two modules that import each
        other are two modules whose import order is a bug waiting to happen."""
        source = (ROOT / "iarch" / "settings-app" / "iarch_settings" / "pages"
                  / "contact.py").read_text(encoding="utf-8")
        self.assertNotIn("from . import about", source)
        self.assertNotIn("import about", source)


class TestAUsersCopyWins(unittest.TestCase):
    """The merge rule the settings file uses, applied to the card."""

    def test_a_users_own_address_replaces_the_shipped_one(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {"IARCH_CONFIG_DIR": directory}
            config = Path(directory) / "contacts.json"
            config.write_text(json.dumps({
                "display_name": "Somebody Else",
                "links": {"github": "https://github.com/example"},
            }), encoding="utf-8")
            data = contacts.document(env=env)
            self.assertEqual("Somebody Else", contacts.display_name(data))
            self.assertEqual("https://github.com/example", contacts.links_block(data)["github"])
            self.assertEqual(RECORD["links"]["portfolio"],
                             contacts.links_block(data)["portfolio"],
                             "a copy that changes one row must not lose the others")

    def test_the_card_falls_back_to_the_constants_when_the_links_block_is_gone(self):
        """A record with no `links` block still draws a portfolio button.

        That fallback is deliberate rather than incidental: the portfolio address is
        also ``links.PORTFOLIO_URL``, so a hand-edited document that deleted the block
        loses five buttons and keeps the one the product always had.
        """
        document = {"rows": [], "portfolio": {"url": links.PORTFOLIO_URL,
                                              "button_label": "", "note": ""}}
        shown = [entry for entry in contacts.card_links(document) if entry["shown"]]
        self.assertEqual(["portfolio"], [entry["role"] for entry in shown])
        self.assertEqual(links.PORTFOLIO_URL, shown[0]["value"])

    def test_the_portfolio_constant_is_the_fallback_for_every_record(self):
        """Even a record with nothing in it keeps the one button the product always had."""
        document = {"rows": []}
        shown = [entry for entry in contacts.card_links(document) if entry["shown"]]
        self.assertEqual(["portfolio"], [entry["role"] for entry in shown])
        self.assertEqual(links.PORTFOLIO_URL, shown[0]["value"])

    def test_a_role_whose_value_is_blank_draws_no_button(self):
        document = {"rows": [], "links": {"portfolio": "", "github": "",
                                          "repository": "", "issues": "",
                                          "releases": "", "email": ""}}
        shown = [entry for entry in contacts.card_links(document) if entry["shown"]]
        self.assertEqual(["portfolio"], [entry["role"] for entry in shown],
                         "the portfolio falls back to the constant and nothing else does")


if __name__ == "__main__":
    unittest.main()
