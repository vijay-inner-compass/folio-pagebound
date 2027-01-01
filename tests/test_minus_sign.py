"""One of the FR-058 tests: a loss must never become a profit.

Covers FR-011, FR-058 and rule III. All figures are made up.
"""
from conftest import docling_document, table
from test_doubt import BOX, words

from folio.parsing import doubt, tables
from folio.records.store import MISSING_NUMBER


def test_brackets_stay_around_a_loss():
    """Catches a clean-up step that removes brackets."""
    page = docling_document(("table", [["", "2022"]], [["Net loss", "$ (1,234)"], ["Other", "( 56 )"]]))
    assert [row[1] for row in tables.from_docling(page, 1)[0]["rows"]] == ["$ (1,234)", "( 56 )"]


def test_a_figure_that_lost_its_sign_is_not_accepted():
    """Catches 1,234 accepted in place of (1,234) because the digits are the same."""
    page = words("2022", "Net", "loss", "(1,234)")
    assert doubt.check(table([[], ["2022"]], [["Net loss", "1,234"]], box=BOX), page) == [MISSING_NUMBER]
    assert doubt.check(table([[], ["2022"]], [["Net loss", "(1,234)"]], box=BOX), page) == []
    page = words("2022", "Net", "loss", "-1,234")
    assert doubt.check(table([[], ["2022"]], [["Net loss", "1,234"]], box=BOX), page) == [MISSING_NUMBER]
