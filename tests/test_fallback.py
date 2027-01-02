"""Tests for building one filing from both parsers.

Covers FR-060, FR-011 and plan question Q6: which reading analysts see, and a flag that never disappears. All
figures are made up.
"""
from conftest import docling_document, plumber_page

from folio.parsing import assemble, headings
from folio.records.store import MISSING_NUMBER, NO_HEADING, NO_TEXT, REASONS, TWO_AMOUNTS, UNIT_UNCLEAR

CHOICE = {"parser": "docling", "fallback_parser": "pdfplumber"}
MERGED = docling_document(("heading", "Made-up debt"),
                          ("table", [["", "2022", "2021"]], [["Loan", "1,500 2,700", "40.0"]]))
CLEAN = docling_document(("heading", "Made-up debt"), ("table", [["", "2022", "2021"]], [["Loan", "1,500", "40.0"]]))
# Docling's made-up table starts at 740 - 20 from the bottom, which is 72 from the top of a 792 point page.
BOX = [60, 72, 560, 100]


def plumber(rows):
    """Return a pdfplumber page with one table in the same place as Docling's."""
    return plumber_page(text="Made-up debt", tables=[{"box": BOX, "rows": rows}])


def build(docling, pdfplumber):
    """Build a filing of one page from the two saved pages. None means that the parser failed."""
    pages = {"docling": docling, "pdfplumber": pdfplumber}
    return assemble.build(lambda parser, page: pages[parser], 1, CHOICE)


def only_table(result):
    """Return the only table of the result."""
    return next(b for b in result["blocks"] if b["type"] == "table")


def test_a_clean_table_keeps_the_default_parser():
    """Catches the fallback used when nothing is wrong."""
    result = build(CLEAN, plumber([["", "2022", "2021"], ["Loan", "9,999", "9.9"]]))
    assert only_table(result)["parser"] == "docling" and only_table(result)["rows"][0][1] == "1,500"
    assert result["flags"] == []


def test_a_doubtful_table_shows_the_fallback_and_keeps_the_flag_and_both_readings():
    """Catches a flag removed because the second parser succeeded, and a first reading that is lost."""
    result = build(MERGED, plumber([["", "2022", "2021"], ["Loan A", "1,500", "40.0"], ["Loan B", "2,700", ""]]))
    table = only_table(result)
    assert table["parser"] == "pdfplumber" and table["rows"][1][:2] == ["Loan B", "2,700"]
    assert table["other_reading"]["parser"] == "docling" and table["other_reading"]["rows"][0][1] == "1,500 2,700"
    assert table["title"] == "Made-up debt"
    assert result["flags"] == [{"page": 1, "table_id": table["id"], "reason": TWO_AMOUNTS}]


def test_when_both_are_doubtful_the_default_is_shown():
    """Catches one doubtful reading replaced by another, as if that made it better."""
    table = only_table(build(MERGED, plumber([["", "2022", "2021"], ["Loan", "1,500 2,700", "40.0"]])))
    assert table["parser"] == "docling" and table["other_reading"]["parser"] == "pdfplumber"


def test_when_the_fallback_finds_no_table_the_default_is_shown_with_its_flag():
    """Catches a table that disappears because the fallback could not see it."""
    result = build(MERGED, plumber_page(text="Made-up debt"))
    assert only_table(result)["parser"] == "docling" and only_table(result)["other_reading"] is None
    assert len(result["flags"]) == 1


def test_a_part_of_a_table_is_not_accepted_as_the_better_reading():
    """Catches a fallback that looks clean only because it read half of the table."""
    page = plumber([["", "2022", "2021"], ["Loan A", "1,500", "40.0"]])
    page["words"] = [{"text": t, "x0": 70 + 60 * i, "x1": 100 + 60 * i, "top": 90, "bottom": 98}
                     for i, t in enumerate(["1,500", "2,700", "40.0", "8,800"])]
    assert only_table(build(MERGED, page))["parser"] == "docling"


def test_a_page_that_the_default_cannot_read_uses_the_fallback():
    """Catches a missing page in a filing that looks complete."""
    line = {"text": "Words from the page", "x0": 72, "x1": 200, "top": 50, "bottom": 60, "size": 10, "font": "A"}
    result = build(None, plumber_page(text="Words from the page", lines=[line]))
    assert [(b["text"], b["parser"]) for b in result["blocks"]] == [("Words from the page", "pdfplumber")]


def test_a_page_without_text_is_flagged():
    """Catches a scanned page that is skipped without a word."""
    assert build(None, plumber_page())["flags"] == [{"page": 1, "table_id": "", "reason": NO_TEXT}]


def test_a_number_lost_from_the_page_is_flagged():
    """Catches a figure that the parser left out completely."""
    result = build(CLEAN, plumber_page(text="Made-up debt 2022 2021 Loan 1,500 40.0 and 7,777"))
    assert {"page": 1, "table_id": "", "reason": MISSING_NUMBER} in result["flags"]


def test_a_table_that_the_parser_did_not_recognise_is_flagged():
    """Catches a table read as one line of text, which would look like an ordinary paragraph."""
    page = docling_document(("text", "2022 2021 Revenue 1,500 1,400 Costs 1,900 1,700"))
    assert build(page, plumber_page())["flags"] == [{"page": 1, "table_id": "", "reason": NO_HEADING}]


def test_a_heading_that_is_not_in_the_page_text_has_an_unclear_level():
    """Catches a level that is guessed without the font and the position of the heading."""
    table = only_table(build(CLEAN, plumber([])))
    assert table["section_path"] == ["Made-up debt (level unclear)"]
    assert table["heading_level"] == {"level": "unclear", "basis": None}


def test_sub_headings_sit_under_their_main_heading(monkeypatch):
    """Catches a figure filed under the sub-heading of an earlier section."""
    levels = {"Main one": ("main", "font"), "Sub": ("sub", "font"), "Main two": ("main", "font")}
    monkeypatch.setattr(headings, "level", lambda heading: levels[heading["text"]])
    page = docling_document(("heading", "Main one"), ("heading", "Sub"), ("text", "A"), ("heading", "Main two"), ("text", "B"))
    paths = {b["text"]: b["section_path"] for b in build(page, plumber_page())["blocks"]}
    assert paths["A"] == ["Main one", "Sub"] and paths["B"] == ["Main two"]


def test_a_heading_used_again_lower_on_a_page_starts_its_own_section():
    """Catches later pages that carry the name of the section before, because a repeated heading was skipped."""
    filler = [("text", "Made-up words that fill the page and say nothing about any figure at all.")]
    pages = [docling_document(("heading", "Made-up Notes"), *filler * depth, ("heading", "Reserve for Losses"), *filler,
                              ("heading", "Loans to Directors"), *filler) for depth in (2, 9, 5)]
    pages.append(docling_document(("heading", "Made-up Notes"), *filler, ("heading", "Reserve for Losses"), *filler))
    pages.append(docling_document(("heading", "Made-up Notes"), *filler))
    built = assemble.build(lambda parser, page: pages[page - 1] if parser == "docling" else plumber_page(), 5, CHOICE)
    last = [b for b in built["blocks"] if b["page"] == 5 and b["type"] == "paragraph"][0]
    assert "Reserve for Losses" in last["section_path"][-1]
    assert [b["type"] for b in built["blocks"] if b["text"] == "Made-up Notes"] == ["heading"] + ["page_header"] * 4


def test_half_a_unit_in_the_headings_flags_the_table():
    """Catches a table whose unit cannot be read, shown without a word about it."""
    page = docling_document(("heading", "Made-up cash"),
                            ("table", [["Item", "2022", "2021 Thousands)"]], [["Cash", "1,500", "1,400"]]))
    built = assemble.build(lambda parser, n: page if parser == "docling" else plumber_page(), 1, CHOICE)
    assert UNIT_UNCLEAR in [flag["reason"] for flag in built["flags"]] and UNIT_UNCLEAR in REASONS
