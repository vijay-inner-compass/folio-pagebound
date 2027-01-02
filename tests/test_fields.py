"""Tests for the suggested values, period, unit and scope of the evidence form.

Covers FR-030, FR-056 and rule V (T093): a suggestion comes only from the printed page, and nothing is guessed. All words
and figures are made up.
"""
import ast
from pathlib import Path

import pytest

from folio.evaluation import fields


@pytest.mark.parametrize("line, context, expected, complete", [
    ("Net loss (1,234) (56)", "a loss of (1,234)", ["(1,234)"], True),
    ("Net loss $ (1,234)", "a loss of $(1,234)", ["(1,234)"], True),
    ("Net loss ($1,234)", "a loss of (1,234)", ["($1,234)"], True),       # as printed, with what is in the brackets
    ("Net loss (1,234)", "a loss of 1,234", [], False),                   # the page has another sign
    ("Revenue 1,234", "a loss of (1,234)", [], False),
    ("Revenue 1,234,000", "revenue of 1,234", [], False),
    ("Margin 14.2 % 17.6 %", "margin of 14.2%", ["14.2 %"], True),
    ("Margin 14.2 17.6", "margin of 14.2%", [], False),                   # the % is not printed beside it
    ("Revenue - 3,635", "revenue of 3,635", ["3,635"], True),             # the dash is an empty cell
    ("Revenue 1,500", "1,500 in 2022, up from 1,400", ["1,500"], False),
    ("2022 2021", "in 2022", [], True),                                   # a year is not a value
    ("Year ended December 31, 2022", "on December 31, 2022", [], True),
    ("See Note 3", "3 segments", [], False),                              # one digit says too little
    ("Form 10-K", "the 10-K", [], True)])
def test_values_are_only_figures_in_both_as_printed(line, context, expected, complete):
    """Catches a lost bracket, a year taken as a value, and a missing figure that nobody is told about."""
    assert fields.values([line], context) == (expected, complete)


@pytest.mark.parametrize("page, context, expected, complete", [
    ("2022 2021", "in 2022", ["2022"], True),
    ("As of December 31, 2022", "at december 31, 2022", ["December 31, 2022"], True),
    ("December 31,\n2022 2021", "at December 31, 2021", ["2021"], True),  # the day stands above the years
    ("31 December 2022", "the year 2022, to 31 December 2022", ["31 December 2022"], True),
    ("2022 2021", "2022 against 2021", ["2022", "2021"], True),
    ("2022", "2022 against 2020", ["2022"], False),
    ("Total 2,022 12022", "in 2022", [], False),                          # parts of other figures
    ("FY22", "in 2022", [], False),
    ("2022", "no period here", [], True)])
def test_periods_must_be_printed_on_the_page(page, context, expected, complete):
    """Catches a period that only the golden dataset gives, or one found inside another figure."""
    assert fields.periods([page], context) == (expected, complete)


@pytest.mark.parametrize("page, line, context, expected", [
    ("(In thousands)\nRevenue 1,500 1,400", "Revenue 1,500 1,400", "1,500", "In thousands"),
    ("(£’000)\nRevenue 1,500", "Revenue 1,500", "1,500", "£’000"),
    ("(in thousands)\nMargin 14.2%", "Margin 14.2%", "14.2%", "%"),
    ("Margin (%) 14.2 17.6", "Margin (%) 14.2 17.6", "14.2", "%"),
    ("(in thousands)\nRevenue 1,500 12%", "Revenue 1,500 12%", "1,500", "in thousands"),  # the % is another figure's
    ("(in thousands, except per share data)\nEarnings per share 2.50", "Earnings per share 2.50", "2.50", "per share"),
    ("(in thousands, except per share data)\nBasic 2.50", "Basic 2.50", "2.50", None),    # may be the exception
    ("(in thousands)\nRevenue was $5.2 million", "Revenue was $5.2 million", "5.2", "million"),
    ("(in thousands)\nRevenue was $5.2\nmillion in all", "Revenue was $5.2", "5.2", "million"),
    ("(in thousands)\nWe had 1,500 people", "We had 1,500 people", "1,500", None),        # a sentence, not the table
    ("(in thousands)\n(in millions)\nRevenue 1,500", "Revenue 1,500", "1,500", None),
    ("Revenue 1,500", "Revenue 1,500", "1,500", None),
    ("(in thousands)\nRevenue 1,500", "Revenue 1,500", "9,999", None),                    # no value, so no unit of it
    ("(in thousands)\nRevenue 1,500\nMargin 14%", "Revenue 1,500\nMargin 14%", "1,500 and 14%", None)])
def test_a_unit_is_given_only_if_it_is_clear(page, line, context, expected):
    """Catches "in thousands" given to a percentage, an amount per share or a figure in a sentence."""
    assert fields.unit([page], line.split("\n"), context) == expected


@pytest.mark.parametrize("page, expected", [
    ("CONSOLIDATED BALANCE SHEETS\nCash 5", "Consolidated"),
    ("Consolidated Statements of Income (in thousands)", "Consolidated"),
    ("Notes to Consolidated Financial Statements 45", "Consolidated"),
    ("Consolidated statement of cash flows for the year ended 31 December 2022", "Consolidated"),
    ("Consolidated income rose in the year", "not stated"),
    ("Company Statement of Financial Position", "Company"),
    ("Statement of Cash Flows - Company", "Company"),
    ("Consolidated Balance Sheet\nCompany Balance Sheet", None),          # a person must say which one it is
    ("Consolidated and Company Balance Sheets", None),
    ("Our consolidated results improved", "not stated"),                  # a sentence, not a title
    ("The notes are part of these consolidated statements.", "not stated"),
    ("Widgets Company\nCompany Overview", "not stated"),                  # a name and a topic, not a scope
    ("Consolidated Widgets, Inc", "not stated"),
    ("Unconsolidated Balance Sheets\nNon-Consolidated Income", "not stated"),
    ("Balance Sheets", "not stated")])
def test_a_scope_must_be_printed_in_a_title(page, expected):
    """Catches a scope taken from a sentence or a company name, or one chosen when the page gives both."""
    assert fields.scope([page]) == expected


def test_suggestions_do_not_use_what_folio_made():
    """Catches Folio marking its own work: neither file may use the parsed tables, the labels or the records."""
    for name in ("fields.py", "evidence.py"):
        tree = ast.parse((Path(fields.__file__).parent / name).read_text(encoding="utf-8"))
        used = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level}
        assert used <= {None, "parsing.page_text"}
