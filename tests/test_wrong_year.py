"""One of the FR-058 tests: a figure must never be shown under the wrong year.

Covers FR-009, FR-011 and FR-058. All figures are made up.
"""
from conftest import docling_document

from folio.parsing import doubt, tables
from folio.records.store import NO_HEADING


def test_a_year_stays_with_its_figure():
    """Catches 14.2% for one year read as the value for the other."""
    page = docling_document(("heading", "Made-up ratios"), ("table", [["", "2022", "2021"]], [["Ratio", "14.2%", "17.6%"]]))
    found = tables.from_docling(page, 1)[1]
    by_year = {column[0]: found["rows"][0][i] for i, column in enumerate(found["columns"]) if column}
    assert by_year == {"2022": "14.2%", "2021": "17.6%"}


def test_missing_headings_are_flagged():
    """Catches figures without a year that look complete."""
    page = docling_document(("table", [], [["Ratio", "14.2%", "17.6%"]]))
    assert NO_HEADING in doubt.check(tables.from_docling(page, 1)[0])
