"""Tests for filings unlike the 10 supplied ones: an unfamiliar habit must never become a wrong fact.

Covers FR-011, FR-016, FR-065 and FR-066, and rule IV. Each case must end as "not stated", flagged or needs review.
All names and figures are made up.
"""
import pytest
from conftest import table

from folio.labels import facts, passages, units
from folio.parsing import doubt
from folio.records.store import NO_HEADING

YEARS = [[], ["2023"], ["2022"]]
CASH = [["Cash", "1,500", "40"]]
OPTIONS = {"chunking": {"method": "even", "size": 512, "overlap": 64}, "labels": {"embedded": True}}


def text(words, kind="paragraph", page=1):
    """Return a block of text as tables.py makes it."""
    return {"type": kind, "text": words, "page": page, "section_path": []}


def company(*blocks):
    """Return the company that Folio finds. None means that the filing needs review."""
    return facts.filing_facts(list(blocks))["company"]


def currency(words):
    """Return the currency that Folio finds in a filing with these words. None means "not stated"."""
    return facts.filing_facts([text(words)])["currency"]


# --- A company name without Inc, Corp, Ltd or Plc -------------------------------

def test_a_name_without_a_company_ending_goes_to_review():
    """Catches passages made for a filing whose company is not known."""
    found = facts.filing_facts([text("Halden Foods", "heading"), text("Annual Report")])
    assert found["company"] is None
    with pytest.raises(ValueError, match="needs review"):
        passages.build([], found, "abc123", "v1", OPTIONS)


def test_a_customer_in_a_heading_does_not_replace_a_name_without_an_ending():
    """Catches a customer shown as the company, because only the customer's name ends in "Ltd"."""
    found = company(text("Halden Foods", "heading"), text("Norbury Retail Ltd", "heading", 5))
    assert found in (None, "Halden Foods")


def test_a_bank_in_a_sentence_does_not_replace_a_name_without_an_ending():
    """Catches a bank shown as the company, because only the bank's name ends in "Ltd"."""
    found = company(text("Halden Foods", "heading"), text("Norbury Bank Ltd provides our loans."))
    assert found in (None, "Halden Foods")


# --- Another company named more often than the filing's own ---------------------

def test_another_company_named_more_often_is_not_the_company():
    """Catches every passage of a filing labelled with the name of a customer."""
    found = company(text("Halden Foods Ltd", "heading"), text("Norbury Retail Ltd", "heading", 5),
                    text("Norbury Retail Ltd", "heading", 6))
    assert found in (None, "Halden Foods Ltd")


REGISTRANT = [text("Halden Foods Ltd", "heading"), text("(Exact name of registrant)")]


def test_the_registrant_line_is_enough():
    """Catches a clear US filing sent to review because its headings often name a customer."""
    found, why = facts.find_company(REGISTRANT + [text("Norbury Retail Ltd", "heading", page) for page in (5, 6)])
    assert found == "Halden Foods Ltd" and why == "registrant line"


def test_first_pages_and_headings_that_agree_are_enough():
    """Catches a UK report, or an extract, sent to review although it clearly names one company."""
    found, why = facts.find_company([
        text("Halden Foods Ltd"), text("Norbury Bank Ltd provides our loans."), text("Halden Foods Ltd", page=2),
        text("HALDEN FOODS, LTD.", "page_header", 4), text("To the Shareholders of Halden Foods Ltd", "heading", 5),
        text("Norbury Retail Ltd", "heading", 6)])
    assert found == "Halden Foods Ltd" and "agree" in why


@pytest.mark.parametrize("blocks", [
    [text("Halden Foods Ltd", "heading", 4), text("Halden Foods Ltd", "heading", 5)],
    [text("Halden Foods Ltd"), text("Halden Foods Ltd", page=2)],
    [text("Halden Foods Ltd"), text("Norbury Retail Ltd"), text("Halden Foods Ltd", "heading", 5)],
    [text("Halden Foods Ltd"), text("Halden Foods Ltd", "heading", 5), text("Norbury Retail Ltd", "heading", 6)],
    [text("Halden Foods", "heading"), text("Norbury Retail Ltd", "heading", 2)],
], ids=["not on the first pages", "not in the headings", "another as often on the first pages",
        "another as often in the headings", "one heading cannot agree with itself"])
def test_without_a_registrant_line_any_doubt_goes_to_review(blocks):
    """Catches a name accepted on weak evidence."""
    assert facts.find_company(blocks)[0] is None


# --- "FY23" ------------------------------------------------------------------------

def test_an_earlier_year_is_not_the_filing_year_of_an_fy23_report():
    """Catches the comparison year shown as the year of the filing."""
    found = facts.filing_facts([text("Annual Report FY23", "heading"),
                                text("Sales rose compared with the year ended March 31, 2022.")])
    assert found["filing_year"] is None


def test_a_short_year_later_in_the_filing_does_not_hide_a_year_on_the_first_pages():
    """Catches a stated year thrown away because of a short year in the text."""
    found = facts.filing_facts([text("For the fiscal year ended December 31, 2022"), text("Plans for FY23", page=30)])
    assert found["filing_year"] == "2022"


def test_a_table_with_only_short_years_is_flagged():
    """Catches a period that Folio cannot read, and that nobody is told about."""
    for made in (table([[], ["FY23"], ["FY22"]], CASH), table([[], ["Q4FY23"]], [["Shops", "12"]]),
                 table([[], ["FY2023-24"]], CASH), table([["Year"], ["Amount"]], [["FY23", "1,500"]], title="Plan of 2022")):
        assert facts.table_periods(made) == [] and NO_HEADING in doubt.check(made)


def test_a_full_year_with_fy_is_a_period():
    """Catches "FY2023" dropped, so that only the other year of the table is shown."""
    made = table([[], ["FY2023"], ["2022"]], CASH)
    assert facts.table_periods(made) == ["FY2023", "2022"] and doubt.check(made) == []


@pytest.mark.parametrize("columns, title", [([[], ["FY23"], ["2022"]], ""),
                                            ([[], ["FY23"], ["FY22"]], "Restated after the 2022 merger")],
                         ids=["beside a full year", "under a title with another year"])
def test_a_short_year_is_not_replaced_by_another_year(columns, title):
    """Catches figures for FY23 in a table that is labelled only 2022, with no flag."""
    made = table(columns, CASH, title=title)
    assert facts.table_periods(made) == [] and NO_HEADING in doubt.check(made)


# --- "in crore" --------------------------------------------------------------------

@pytest.mark.parametrize("words", ["in crore", "in crores", "₹ in crore", "Rs. in crore", "₹ crore", "in ₹ lakh",
                                   "in lakhs", "Rs. in lacs"])
def test_crore_and_lakh_are_units_of_their_own(words):
    """Catches crore shown as thousands, millions or billions. One crore is ten million."""
    found = units.find(table(YEARS, CASH, title=f"Balances ({words})"))
    assert units.of(found, 0, 1) == words and not found["conflict"]


def test_an_amount_in_crore_above_a_table_is_not_its_unit():
    """Catches a unit taken from a sentence about something else."""
    found = units.find(table(YEARS, CASH, before=["We repaid a loan of ₹500 crore:"]))
    assert units.of(found, 0, 1) is None


def test_shares_counted_in_crore_are_not_a_conflict():
    """Catches a false flag. Shares can be counted in crore, as they can in thousands."""
    found = units.find(table([[], ["2023 (in crore)"], ["Change"]], [["Number of shares", "15", "2"]]))
    assert not found["conflict"]


@pytest.mark.parametrize("made", [
    table(YEARS, CASH, title="Balances (in crore)", before=["Amounts are in millions unless stated."]),
    table([[], ["2023 (in crore)"], ["2022"]], CASH, title="Balances (in millions)"),
    table(YEARS, [["Cash (in crore)", "1,500", "40"]], title="Balances (in millions)"),
    table(YEARS, CASH, title="Balances (₹ in crore, US$ in millions)"),
    table([[], ["2023 (₹ in crore, US$ in millions)"], ["2022"]], CASH),
], ids=["title", "column", "row", "both in the title", "both in a column"])
def test_crore_beside_millions_is_flagged_and_not_shown_as_millions(made):
    """Catches a figure in crore shown in millions, which makes it ten times too small."""
    found = units.find(made)
    unit = units.of(found, 0, 1)
    assert found["conflict"] and (unit is None or unit == "in crore")


def test_crore_in_a_sentence_is_not_listed_as_only_million():
    """Catches "million" given as the only unit, when the main figure is in crore."""
    assert set(units.in_text("Revenue was ₹1,500 crore (about $180 million).")) == {"crore", "million"}
    assert units.in_text("We sold 5 lakh units.") == ["lakh"]


# --- "Group" instead of "Consolidated" ----------------------------------------------

def test_group_alone_is_not_the_company_alone():
    """Catches the group's figures shown as the company's."""
    assert facts.scope(table(YEARS, CASH, title="Group balance sheet")) == (None, None)


def test_a_group_table_does_not_take_company_from_its_section():
    """Catches the nearest words, "Group", ignored in favour of a heading further away."""
    made = table(YEARS, CASH, title="Group balance sheet", section_path=["Company statements"])
    assert facts.scope(made) == (None, None)
    made = table(YEARS, CASH, title="Group balance sheet", section_path=["Consolidated statements"])
    assert facts.scope(made) == ("Consolidated", "section")  # stated by the filing, not guessed


def test_columns_for_group_and_company_give_no_single_scope():
    """Catches one scope given to a table that has a column for each."""
    for title in ("Company balance sheet", "Consolidated balance sheet"):
        assert facts.scope(table([[], ["Group", "2023"], ["Company", "2023"]], CASH, title=title)) == (None, None)
    assert facts.scope(table([[], ["Group"]], [["Cash", "1,500"]], title="Company balance sheet")) == (None, None)
    assert facts.scope(table(YEARS, CASH, title="Company balance sheet")) == ("Company", "title")


def test_group_and_company_together_are_not_the_company_alone():
    """Catches a table that holds both scopes shown as only one of them."""
    assert facts.scope(table(YEARS, CASH, title="Group and Company balance sheet")) == (None, None)


# --- "₹" ------------------------------------------------------------------------------

def test_rupees_alone_are_not_another_currency():
    """Catches a currency that was guessed."""
    assert currency("Revenue was ₹1,500 and costs were ₹1,400.") == "INR"


def test_rs_is_rupees_of_india_only_if_the_filing_mentions_india():
    """Catches a guess. Pakistan, Sri Lanka and other countries print "Rs" too."""
    assert currency("Revenue was Rs. 1,500 and costs were Rs 1,400. Our shops are in India.") == "INR"
    assert currency("Revenue was Rs. 1,500 and costs were Rs 1,400.") == "Rs"
    assert currency("RSUs and FRs were granted.") is None


def test_one_dollar_loan_does_not_make_a_rupee_filing_usd():
    """Catches rupee figures shown as US dollars, because only the dollar sign was counted."""
    words = "Revenue was ₹1,500, costs were ₹1,400 and tax was ₹90. A bank in the United States lent us $10."
    assert currency(words) == "INR"
    assert currency("Revenue was Rs. 1,500, costs were Rs. 1,400. A bank in the United States lent us $10.") == "Rs"
    assert currency("Revenue was ¥1,500, costs were ¥1,400. A bank in the United States lent us $10.") == "¥"


def test_two_currencies_used_about_equally_are_not_stated():
    """Catches rupees chosen over dollars, or the reverse, without a reason."""
    assert currency("Revenue was ₹1,500 and ₹90, or $18 and $1 in the United States.") is None
