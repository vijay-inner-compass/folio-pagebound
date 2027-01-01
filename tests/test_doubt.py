"""Tests for the checks that flag a doubtful table. Each check has one table that is flagged and one that is not.

Covers FR-011 and FR-012. All figures are made up.
"""
from conftest import table

from folio.parsing import doubt
from folio.records.store import MISSING_NUMBER, MIXED_HEADING, NO_HEADING, TWO_AMOUNTS

GOOD = [["Item"], ["2022"], ["2021"]]


def words(*texts, top=100):
    """Return page words side by side, as pdfplumber gives them, inside the box used below."""
    return [{"text": t, "x0": 60 + 40 * i, "x1": 90 + 40 * i, "top": top, "bottom": top + 10} for i, t in enumerate(texts)]


BOX = [50, 90, 560, 200]


def test_a_clean_table_has_no_flag():
    """Catches checks that flag everything, which would make a flag mean nothing."""
    found = table(GOOD, [["Cash", "1,500", "(40)"]], box=BOX)
    assert doubt.check(found, words("Item", "2022", "2021", "Cash", "1,500", "(40)")) == []


def test_two_amounts_in_one_cell():
    """Catches two rows merged into one, where a reader would take the wrong figure."""
    assert doubt.check(table(GOOD, [["Cash", "1,500 2,700", "40"]])) == [TWO_AMOUNTS]
    for fine in ("$ 1,500", "( 1,500 )", "10.01 - 15.00", "3.5 %", "12/31/2022"):
        assert doubt.check(table(GOOD, [["Cash", fine, "40.0"]])) == [], fine


def test_a_note_number_beside_a_value_is_not_a_second_amount():
    """Catches a false flag for "1,500 (1)", but only when the table really has a note 1."""
    note = [{"text": "(1) Made-up note.", "page": 1}]
    assert doubt.check(table(GOOD, [["Cash", "1,500 (1)", "40"]], footnotes=note)) == []
    assert doubt.check(table(GOOD, [["Cash", "1,500 (1)", "40"]])) == [TWO_AMOUNTS]


def test_a_heading_that_mixes_years_or_amounts():
    """Catches a figure that could belong to either of two years."""
    rows = [["Cash", "1,500", "40"]]
    assert doubt.check(table([[], ["2022 2021"], ["2020"]], rows)) == [MIXED_HEADING]
    assert doubt.check(table([[], ["2022", "$ 1,234"], ["2021"]], rows)) == [MIXED_HEADING]
    assert doubt.check(table([[], ["Years ended 2022 and 2021", "2022"], ["Years ended 2022 and 2021", "2021"]], rows)) == []


def test_a_number_missing_from_the_table():
    """Catches a figure on the page that the parser dropped."""
    found = table(GOOD, [["Cash", "1,500", ""]], box=BOX)
    assert doubt.check(found, words("2022", "2021", "Cash", "1,500", "40")) == [MISSING_NUMBER]
    outside = words("2022", "2021", "Cash", "1,500") + words("999", top=400)
    assert doubt.check(found, outside) == []


def test_a_missing_heading_or_period():
    """Catches figures shown without their column or year."""
    rows = [["Cash", "1,500", "40"]]
    assert doubt.check(table([[], ["2022"], []], rows)) == [NO_HEADING]
    assert doubt.check(table([[], ["Group"], ["Company"]], rows)) == [NO_HEADING]
    assert doubt.check(table([[], ["Group"], ["Company"]], rows, title="Balances at 31 December 2022")) == []


def test_a_table_without_amounts_needs_no_period():
    """Catches useless flags on lists, such as the contents page."""
    assert doubt.check(table([["Item"], ["Page"]], [["Risk factors", "12"]])) == []


def test_a_table_read_as_plain_text_is_noticed():
    """Catches figures that lost their rows and columns, with no table left to flag."""
    assert doubt.table_as_text("2022 2021 Revenue 1,500 1,400 Costs 1,900 1,700 Net loss (400) (300)")
    assert not doubt.table_as_text("Revenue was 1,500 in 2022 and 1,400 in 2021, and costs were 1,900 and 1,700 in the same years.")


def test_numbers_lost_from_the_whole_page_are_reported():
    """Catches a figure that the parser left out of every table and paragraph."""
    blocks = [table(GOOD, [["Cash", "1,500", "40"]])]
    assert doubt.lost_from_page(blocks, "2022 2021 Cash 1,500 40 and 7,777") == ["7777"]
    assert doubt.lost_from_page(blocks, "2022 2021 Cash 1,500 40") == []
