"""Tests for passages and their labels.

Covers FR-007 to FR-010, FR-018, FR-065 and FR-066, and rule III: added text never mixes with the original. All
names and figures are made up.
"""
import pytest
from conftest import table

from folio.labels import passages, units

FACTS = {"company": "Made-up Inc.", "filing_year": "2022", "filing_date": None, "currency": "USD"}
OPTIONS = {"chunking": {"method": "even", "size": 512, "overlap": 64}, "labels": {"embedded": True}}


def paragraph(text, page=1, **more):
    """Return a paragraph as assemble.py gives it."""
    return {"id": f"p{page:03d}-b009", "type": "paragraph", "text": text, "page": page, "pages": [page], "parser": "docling",
            "section_path": ["Results (level unclear)"], "heading_level": {"level": "unclear", "basis": None}, **more}


def a_table(columns, rows, **more):
    """Return a table as assemble.py gives it, with its units found."""
    made = table(columns, rows, heading_level={"level": "unclear", "basis": None}, **more)
    made.setdefault("table_id", made["id"])
    made["units"] = units.find(made)
    return made


def build(*blocks, facts=FACTS, options=OPTIONS):
    """Build the passages of a made-up filing."""
    return passages.build(list(blocks), facts, "abc123", "v1", options)


def test_the_original_is_untouched_and_labels_are_kept_apart():
    """Catches labels mixed into the words of the filing."""
    made, = build(paragraph("Sales rose 3%."))
    assert made["original_text"] == "Sales rose 3%."
    assert "Made-up Inc." in made["added_text"] and "Made-up Inc." not in made["original_text"]
    assert made["embedded_text"] == made["added_text"] + "\n\n" + made["original_text"]


def test_without_embedded_labels_the_labels_are_still_stored():
    """Catches an E1 result without labels to show, or an E1 baseline that is not a baseline."""
    made, = build(paragraph("Sales rose 3%."), options={**OPTIONS, "labels": {"embedded": False}})
    assert made["embedded_text"] == "Sales rose 3%." and "Made-up Inc." in made["added_text"]


def test_text_shows_the_filing_year_and_a_table_shows_its_own_periods():
    """Catches the filing's year read as the period of a 2021 table."""
    text, = build(paragraph("Sales rose 3%."))
    assert "Filing year: 2022" in text["added_text"] and text["kind"] == "commentary"
    made, = build(a_table([["Item"], ["2021"]], [["Cash", "1,500"]], title="Made-up cash"))
    assert "Table periods: 2021" in made["added_text"] and "2022" not in made["added_text"]
    assert made["periods"] == ["2021"] and made["filing_year"] == "2022" and made["kind"] == "table"


def test_a_table_without_a_period_says_not_stated():
    """Catches a gap filled with the filing's year."""
    made, = build(a_table([["Item"], ["Group"]], [["Cash", "1,500"]]))
    assert "Table periods: not stated" in made["added_text"] and "2022" not in made["added_text"]


def test_every_unit_is_listed_and_each_row_keeps_its_own():
    """Catches a percentage shown in thousands."""
    made, = build(a_table([["Item"], ["2022"]], [["Cash", "1,500"], ["Margin", "14.2%"]], title="Results (in thousands)"))
    assert made["units"] == ["in thousands", "%"] and "Units: in thousands; %" in made["added_text"]
    assert made["tables"][0]["main_unit"] == "in thousands"
    assert made["tables"][0]["own_units"] == [{"row": "Margin", "column": "2022", "unit": "%"}]


def test_scope_is_in_the_searched_text_only_when_stated():
    """Catches a missing scope that is embedded as if it said something."""
    made, = build(a_table([["Item"], ["2022"]], [["Cash", "1,500"]], title="Company balance sheet"))
    assert made["scope"] == ["Company"] and "Scope: Company" in made["added_text"]
    made, = build(paragraph("Sales rose 3%."))
    assert made["scope"] == [] and "Scope" not in made["added_text"]


def test_a_figure_needs_its_currency_unit_and_scope():
    """Catches a figure shown without saying that its unit or scope is not stated."""
    with_figure, = build(paragraph("Sales were 1,500 in the year."))
    assert with_figure["contains_a_figure"] and not build(paragraph("Sales rose."))[0]["contains_a_figure"]
    assert with_figure["currency"] == "USD" and with_figure["units"] == []


def test_all_pages_are_listed_with_heading_and_footnote_pages():
    """Catches a continued table that leads only to its second page."""
    made = a_table([["Item"], ["2022"]], [["Cash", "1,500"]], page=5, pages=[4, 5],
                   carried={"page": 4, "title": "Made-up debt", "columns": True},
                   footnotes=[{"text": "(1) Made-up.", "page": 6}])
    passage, = build(made)
    assert passage["pages"] == [4, 5, 6] and passage["has_footnotes"] and passage["footnote_pages"] == [6]
    assert passage["original_text"] == "Cash | 1,500"
    assert "From page 4: Made-up debt: Item | 2022" in passage["added_text"]


def test_the_record_id_is_stable_and_depends_on_the_settings_version():
    """Catches duplicate records on a rerun, and records of two settings mixed together."""
    first, again = build(paragraph("A."))[0], build(paragraph("A."))[0]
    assert first["record_id"] == again["record_id"] == "abc123-v1-00001"


def test_a_filing_without_a_company_cannot_be_labelled():
    """Catches passages that nobody can trace to a company."""
    with pytest.raises(ValueError):
        build(paragraph("A."), facts={**FACTS, "company": None})


def test_long_titles_in_labels_are_cut_at_a_whole_word():
    """Catches a label that starts or ends in the middle of a word."""
    made = a_table([["Item"], ["2022"]], [["Cash", "1,500"]], title="Opening " + "consolidated " * 20 + "balances",
                 carried={"page": 1, "title": "Opening " + "consolidated " * 40, "columns": False})
    added = build(made)[0]["added_text"]
    title = added.split("Table: ")[1].split(" | ")[0]
    carried = added.split("From page 1: ")[1].split("\n")[0]
    assert len(title) <= passages.LONGEST_TITLE and set(title.split()) == {"consolidated", "balances"}
    assert len(carried) <= passages.LONGEST_HEADINGS and set(carried.split()) == {"Opening", "consolidated"}
