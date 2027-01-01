"""Tests for scope: figures for the group and for the company alone must not be confused.

Covers FR-016, FR-066 and SC-015. All figures are made up.
"""
from conftest import table

from folio.labels import facts

ROWS = [["Cash", "1,500"]]


def test_two_statements_that_differ_only_in_scope():
    """Catches the group's cash shown as the company's cash."""
    group = table([[], ["2022"]], ROWS, title="Consolidated statement of financial position")
    company = table([[], ["2022"]], ROWS, title="Company statement of financial position")
    assert facts.scope(group) == ("Consolidated", "title") and facts.scope(company) == ("Company", "title")


def test_the_section_gives_the_scope_when_the_title_does_not():
    """Catches a stated scope that is missed, because it is in the section heading."""
    made = table([[], ["2022"]], ROWS, title="Cash", section_path=["Consolidated balance sheets"])
    assert facts.scope(made) == ("Consolidated", "section")


def test_a_statement_with_no_scope_is_not_stated():
    """Catches a scope that was guessed, or taken from a text that names both."""
    assert facts.scope(table([[], ["2022"]], ROWS, title="Cash by region")) == (None, None)
    both = table([[], ["2022"]], ROWS, title="Consolidated and Company statement of cash flows")
    assert facts.scope(both) == (None, None)
    assert facts.scope(table([[], ["2022"]], ROWS, title="Company cars")) == (None, None)
