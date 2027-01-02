"""Tests for turning a parser's output into tables and text.

Covers FR-009, FR-010 and rule III: values, signs and headings stay exactly as in the filing. All figures are made up.
"""
import pytest
from conftest import docling_document, plumber_page

from folio.parsing import tables


def only_table(blocks):
    """Return the single table among the blocks. Fails if there is none, or more than one."""
    found = [b for b in blocks if b["type"] == "table"]
    assert len(found) == 1
    return found[0]


def test_signs_brackets_and_headings_stay_as_printed():
    """Catches a loss shown as a profit, and a figure that lost its column heading."""
    page = docling_document(("heading", "Results"), ("table", [["", "2022", "2021"]], [["Net loss", "(1,234)", "-56"]]))
    table = only_table(tables.from_docling(page, 7))
    assert table["rows"] == [["Net loss", "(1,234)", "-56"]]
    assert table["columns"] == [[], ["2022"], ["2021"]]
    assert table["page"] == 7 and table["title"] == "Results"


def test_a_lone_dollar_sign_joins_its_number_and_the_original_is_kept():
    """Catches "$" read as a value of its own, and a clean-up that hides what the parser gave."""
    page = docling_document(("table", [["", "2022", "2022"]], [["Cash", "$", "500"], ["Debt", "", "(20)"]]))
    table = only_table(tables.from_docling(page, 1))
    assert table["rows"] == [["Cash", "$ 500"], ["Debt", "(20)"]]
    assert table["raw_rows"][0] == ["Cash", "$", "500"]


def test_two_real_values_are_never_joined():
    """Catches two figures merged into one cell by the "$" rule."""
    page = docling_document(("table", [["", "2022", "2021"]], [["Cash", "$", "500"], ["Debt", "30", "20"]]))
    assert only_table(tables.from_docling(page, 1))["rows"][1] == ["Debt", "30", "20"]


def test_a_footnote_belongs_to_the_table_that_uses_it():
    """Catches a figure shown without the note that limits it, and a note taken from ordinary text."""
    page = docling_document(("table", [["", "2022"]], [["Cash (1)", "500"]]), ("text", "(1) Includes restricted cash."),
                            ("text", "(2) Another subject."))
    blocks = tables.from_docling(page, 1)
    assert only_table(blocks)["footnotes"] == [{"text": "(1) Includes restricted cash.", "page": 1}]


def test_the_title_is_not_the_unit_line_or_an_unrelated_sentence():
    """Catches "(in thousands)" or the end of an ordinary paragraph used as the title."""
    page = docling_document(("heading", "Made-up balance sheet"), ("text", "(in thousands)"),
                            ("table", [["", "2022"]], [["Cash", "500"]]))
    assert only_table(tables.from_docling(page, 1))["title"] == "Made-up balance sheet"
    page = docling_document(("text", "Income rose in 2019."), ("table", [["", "2022"]], [["Cash", "500"]]))
    assert only_table(tables.from_docling(page, 1))["title"] == ""


def test_a_first_row_of_years_becomes_the_headings():
    """Catches years treated as figures, which would leave the real figures without a period."""
    page = docling_document(("table", [], [["", "2022", "2021"], ["Cash", "500", "400"]]))
    table = only_table(tables.from_docling(page, 1))
    assert table["columns"] == [[], ["2022"], ["2021"]] and table["rows"] == [["Cash", "500", "400"]]


def test_a_title_listed_after_its_table_is_put_back_in_page_order():
    """Catches a table that takes the title of the next one, because the parser listed them out of order."""
    page = docling_document(("heading", "First"), ("table", [["", "2022"]], [["Cash", "500"]]))
    page["body"]["children"].reverse()
    assert only_table(tables.from_docling(page, 1))["title"] == "First"


def test_a_page_with_two_columns_keeps_the_order_of_the_parser():
    """Catches the left and right columns mixed line by line."""
    page = docling_document(("text", "Left one"), ("text", "Left two"), ("text", "Right one"), ("text", "Right two"))
    for item, (left, top) in zip(page["texts"], [(50, 700), (50, 600), (320, 705), (320, 605)]):
        item["prov"][0]["bbox"] = {"l": left, "r": left + 220, "t": top, "b": top - 80}
    assert [b["text"] for b in tables.from_docling(page, 1)] == ["Left one", "Left two", "Right one", "Right two"]


def test_running_headers_are_kept_but_marked():
    """Catches a running header searched as if it were content, or a company name that is lost with it."""
    page = docling_document(("header", "Made-up Inc."), ("text", "Words"), ("footer", "12"))
    assert [(b["type"], b["text"]) for b in tables.from_docling(page, 1)] == [
        ("paragraph", "Words"), ("page_header", "Made-up Inc."), ("page_footer", "12")]


def test_pdfplumber_pieces_are_matched_to_their_headings():
    """Catches a bracket cut off from its number, and a figure placed under the wrong year."""
    rows = [["", "2022", "", "2021", ""], ["Net loss", "(6,474", ")", "(12", ")"]]
    page = plumber_page(text="Results\nNet loss (6,474) (12)", tables=[{"box": [60, 100, 560, 140], "rows": rows}])
    table = only_table(tables.from_pdfplumber(page, 3))
    assert table["rows"] == [["Net loss", "(6,474)", "(12)"]]
    assert table["columns"] == [[], ["2022"], ["2021"]] and table["parser"] == "pdfplumber"


def test_a_row_that_does_not_fit_the_headings_is_reported_not_guessed():
    """Catches values moved one column to the left because an empty cell was dropped."""
    rows = [["", "2022", "", "2021", ""], ["Net loss", "(6,474", ")", "(12", ")"], ["Tax", "", "", "(5", ")"]]
    table = only_table(tables.from_pdfplumber(plumber_page(tables=[{"box": [0, 0, 9, 9], "rows": rows}]), 1))
    assert table["uncertain_rows"] == [1]


def test_a_line_that_gives_crore_or_lakh_is_not_the_title():
    """Catches a table whose title is lost, because "(₹ in crore)" stands between the two."""
    for unit in ("(₹ in crore)", "(Rs. in lakhs)", "(₹ crore)"):
        page = docling_document(("heading", "Made-up balances"), ("text", unit),
                                ("table", [["", "2022"]], [["Cash", "1,500"]]))
        found = tables.from_docling(page, 1)[-1]
        assert found["title"] == "Made-up balances" and unit in found["title_lines"]


@pytest.mark.parametrize("line", ["____________________", "- - - - - - -", "———————"])
def test_a_line_of_dashes_does_not_part_a_table_from_its_notes(line):
    """Catches a note lost because the filing prints a short line above it."""
    blocks = tables.from_docling(docling_document(
        ("table", [["Item", "2022"]], [["Cash (1)", "1,500"]]), ("text", line), ("text", "(1) Includes restricted cash.")), 1)
    assert [note["text"] for note in only_table(blocks)["footnotes"]] == ["(1) Includes restricted cash."]
    assert blocks[1]["footnote_of"] == only_table(blocks)["id"], "the line is no passage of its own"


def test_a_line_of_dashes_above_other_text_links_nothing():
    """Catches ordinary text taken for a note, because a line stands above it."""
    blocks = tables.from_docling(docling_document(
        ("table", [["Item", "2022"]], [["Cash (1)", "1,500"]]), ("text", "________"), ("text", "Cash rose this year."),
        ("text", "(1) A list that starts later.")), 1)
    assert only_table(blocks)["footnotes"] == [] and not any("footnote_of" in b for b in blocks)


def test_a_long_title_is_cut_at_a_whole_word():
    """Catches a title that starts in the middle of a word."""
    words = "Made-up " + "consolidated " * 40 + "balances"
    title = only_table(tables.from_docling(docling_document(
        ("heading", words), ("table", [["Item", "2022"]], [["Cash", "1,500"]])), 1))["title"]
    assert len(title) <= tables.LONGEST_TITLE and set(title.split()) == {"consolidated", "balances"}
