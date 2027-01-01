"""Tests for periods: the filing's year and the periods of a table are two separate facts.

Covers FR-007, FR-011, FR-016 and SC-015. All names and figures are made up.
"""
from conftest import table

from folio.labels import facts
from folio.parsing import doubt
from folio.records.store import NO_HEADING


def text(words, kind="paragraph", page=1):
    """Return a block of text as tables.py makes it."""
    return {"type": kind, "text": words, "page": page, "section_path": []}


COVER = [text("FORM 10-K"), text("For the fiscal year ended December 31, 2022"), text("Made-up Widgets, Inc.", "heading"),
         text("(Exact name of registrant as specified in its charter)")]


def test_a_2021_table_in_a_2022_filing_is_labelled_2021():
    """Catches a table for an earlier year shown as if it were for the filing's year."""
    found = facts.filing_facts(COVER)
    assert found["filing_year"] == "2022"
    assert facts.table_periods(table([[], ["Year ended December 31, 2021"]], [["Cash", "1,500"]])) == [
        "Year ended December 31, 2021"]


def test_a_table_with_no_period_is_flagged_and_gets_no_year():
    """Catches the filing's year used to fill the gap."""
    made = table([[], ["Group"], ["Company"]], [["Cash", "1,500", "40"]])
    assert facts.table_periods(made) == [] and doubt.check(made) == [NO_HEADING]


def test_each_column_keeps_its_own_year():
    """Catches two columns given one year."""
    made = table([[], ["Years ended December 31,", "2022"], ["Years ended December 31,", "2021"]], [["Cash", "1", "2"]])
    assert facts.table_periods(made) == ["Years ended December 31, 2022", "Years ended December 31, 2021"]


def test_the_title_gives_the_period_when_the_headings_do_not():
    """Catches a false flag on a table whose date is in its title."""
    made = table([[], ["Group"]], [["Cash", "1,500"]], title="Balances at 31 December 2021")
    assert facts.table_periods(made) == ["31 December 2021"]


def test_years_down_the_side_count_as_periods():
    """Catches a false flag on a repayment table, which lists its years as rows."""
    assert facts.table_periods(table([["Year"], ["Amount"]], [["2023", "$ 10"], ["2024", "$ 20"]])) == ["2023", "2024"]


def test_a_year_in_the_name_of_a_loan_is_not_a_period():
    """Catches "2029 Notes" read as figures for 2029."""
    made = table([[], ["2029 Notes"], ["Notes due 2031"]], [["Balance", "$ 10", "$ 20"]])
    assert facts.table_periods(made) == []


def test_missing_facts_are_not_guessed():
    """Catches a made-up company, year or date. Without a company, the filing must go to a person."""
    found = facts.filing_facts([text("Nothing useful here.")])
    assert found == {"company": None, "filing_year": None, "filing_date": None, "currency": None}


def test_the_company_is_spelled_as_in_the_filing():
    """Catches a name that was tidied into something the filing never says."""
    assert facts.filing_facts(COVER)["company"] == "Made-up Widgets, Inc."


def test_a_filing_date_is_used_only_when_the_signatures_agree():
    """Catches one of two different dates chosen without a reason."""
    signed = [text("SIGNATURES", "heading", 9), text("Date: March 1, 2023", page=9)]
    assert facts.filing_facts(COVER + signed)["filing_date"] == "March 1, 2023"
    assert facts.filing_facts(COVER + signed + [text("Date: March 4, 2023", page=9)])["filing_date"] is None
