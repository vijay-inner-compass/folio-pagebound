"""Tests for the parsing failure that is fixed: printed rows that Docling merged into one.

Covers FR-012, FR-060 and FR-061, and rules III and IV: a table is rebuilt only from the words printed on its page, it is
never changed without a flag, and it is left alone when anything does not fit. All figures are made up.
"""
from conftest import docling_document, plumber_page

from folio.parsing import assemble
from folio.records.store import REBUILT, TWO_AMOUNTS
from folio.workflow import reading

CHOICE = {"parser": "docling", "fallback_parser": "pdfplumber"}
HEAD = ["", "2022", "2021"]
GOOD = ["Loan A", "1,500", "(40)"]


def words(*lines, top=75, step=10):
    """Return page words. Each line is a list of (x0, text), and the text is split into words of 5 points a letter."""
    made = []
    for number, line in enumerate(lines):
        for x, text in line:
            for word in text.split():
                made.append({"text": word, "x0": x, "x1": x + 5 * len(word), "top": top + step * number,
                             "bottom": top + step * number + 8})
                x += 5 * len(word) + 3
    return made


def row(label, *values):
    """Return one printed line: the label at the left, and each value aligned to the right of its column."""
    return [(62, label), *((right - 5 * len(v), v) for right, v in zip((300, 400), values) if v)]


def build(rows, printed):
    """Build a page whose table Docling read as rows, while the page really shows the printed lines."""
    pages = {"docling": docling_document(("table", [HEAD], rows)),
             "pdfplumber": plumber_page(words=words(*printed, top=54))}
    result = assemble.build(lambda parser, page: pages[parser], 1, CHOICE)
    return next(b for b in result["blocks"] if b["type"] == "table"), [f["reason"] for f in result["flags"]]


PRINTED = [row("", "2022", "2021"), row(*GOOD), row("Loan B", "2,700", "—"), row("Total", "4,200", "(40)")]
MERGED = [GOOD, ["Loan B Total", "2,700 4,200", "- (40)"]]


def test_merged_rows_are_split_as_they_are_printed():
    """Catches a total that nobody can find, because it shares a cell with the row above it."""
    table, _ = build(MERGED, PRINTED)
    assert table["rows"] == [GOOD, ["Loan B", "2,700", "—"], ["Total", "4,200", "(40)"]]
    assert table["text"].endswith("Total | 4,200 | (40)")


def test_a_split_table_keeps_its_flag_and_its_first_reading():
    """Catches a repair that nobody can see or check."""
    table, flags = build(MERGED, PRINTED)
    assert TWO_AMOUNTS in flags and REBUILT in flags
    assert table["other_reading"]["rows"] == MERGED and table["other_reading"]["parser"] == "docling"
    kept = reading(table)
    assert "2 rows" not in kept["shown"]["text"] and "1 row was split into 2" in kept["changed"]


def test_a_table_that_was_not_changed_says_nothing():
    """Catches a mark that is on every table, and therefore means nothing."""
    table, flags = build([GOOD], PRINTED[:2])
    assert REBUILT not in flags and "changed" not in reading(table)


def test_a_merged_row_is_left_alone_when_it_does_not_fit_the_page():
    """Catches a figure that is placed by guessing."""
    lost = [*PRINTED[:2], row("Loan B", "2,700", "—"), row("Total", "4,200", "(40)", ), row("Other", "9,900", "8,800")]
    strange = [*PRINTED[:2], row("Loan B", "2,700", "—"), [(62, "Total"), (330, "4,200"), (380, "(40)")]]
    other_number = [*PRINTED[:2], row("Loan B", "2,700", "—"), row("Total", "4,300", "(40)")]
    lost_sign = [*PRINTED[:2], row("Loan B", "2,700", "—"), row("Total", "4,200", "40")]
    for printed in (strange, other_number, lost_sign):
        table, flags = build(MERGED, printed)
        assert table["rows"] == MERGED and TWO_AMOUNTS in flags and REBUILT not in flags
    table, flags = build([*MERGED, ["Other", "9,900", "8,800"]], lost)
    assert table["rows"][-1] == ["Other", "9,900", "8,800"] and len(table["rows"]) == 4  # the next row is not taken in


def test_a_merged_first_row_is_left_alone():
    """Catches heading lines that are turned into rows of figures. Nothing above the row shows where it starts."""
    table, flags = build([["Loan A Loan B", "1,500 2,700", "(40) -"], ["Total", "4,200", "(40)"]], PRINTED)
    assert table["rows"][0][1] == "1,500 2,700" and REBUILT not in flags
