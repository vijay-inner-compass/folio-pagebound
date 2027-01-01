"""One of the FR-058 tests: a loss must never become a profit.

Covers FR-011, FR-058 and rule III. All figures are made up.
"""
import pytest
from conftest import docling_document, table
from test_doubt import BOX, words

from folio.parsing import doubt, tables
from folio.records.store import MISSING_NUMBER, MIXED_HEADING, NO_HEADING, TWO_AMOUNTS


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


SIGNS = ["$", "£", "€", "₹", "¥", "Rs", "Rs.", "US$"]


@pytest.mark.parametrize("sign", SIGNS)
def test_a_loss_stays_negative_with_any_currency_sign(sign):
    """Catches a loss read as a profit, because the sign stands between the bracket and the figure."""
    for loss in (f"({sign}1,234)", f"({sign} 1,234)", f"{sign}(1,234)", f"{sign} (1,234)", f"-{sign}1,234",
                 f"−{sign}1,234", f"{sign}-1,234"):
        assert doubt.numbers(loss) == {"-1234": 1}, loss


@pytest.mark.parametrize("sign", SIGNS)
def test_a_profit_stays_positive_with_any_currency_sign(sign):
    """Catches a profit read as a loss, also in a range such as "10 - 15"."""
    for profit in (f"{sign}1,234", f"{sign} 1,234", f"Cash {sign}1,234"):
        assert doubt.numbers(profit) == {"1234": 1}, profit
    assert doubt.numbers(f"{sign}10 - {sign}15") == {"10": 1, "15": 1}


@pytest.mark.parametrize("sign", SIGNS)
def test_a_lost_bracket_is_flagged_with_any_currency_sign(sign):
    """Catches a parser that drops the brackets of a loss, and a false flag when it keeps them."""
    page = words("2022", "Net", "loss", f"({sign}1,234)")
    assert doubt.check(table([[], ["2022"]], [["Net loss", f"{sign}1,234"]], box=BOX), page) == [MISSING_NUMBER]
    assert doubt.check(table([[], ["2022"]], [["Net loss", f"({sign}1,234)"]], box=BOX), page) == []


@pytest.mark.parametrize("sign", SIGNS)
def test_the_other_doubt_checks_know_every_currency_sign(sign):
    """Catches a doubtful table that passes only because its currency is unfamiliar."""
    assert doubt.check(table([[], ["Amount"]], [["Cash", f"{sign}500"]])) == [NO_HEADING]
    assert doubt.check(table([[], ["2022", f"{sign} 500"]], [["Cash", "40"]])) == [MIXED_HEADING]
    assert doubt.check(table([[], ["2022"]], [["Cash", f"{sign} 15 {sign} 14"]])) == [TWO_AMOUNTS]
    assert doubt.check(table([[], ["2022"]], [["Cash", f"{sign} 15"]])) == []


@pytest.mark.parametrize("sign", SIGNS)
def test_a_sign_in_its_own_column_is_joined_to_its_figure(sign):
    """Catches figures that move one column, because the currency sign was taken for a value."""
    assert tables.join_dollar_columns([[], ["2022"], ["2022"]], [["Loss", sign, "(1,234)"]]) == (
        [[], ["2022"]], [["Loss", f"{sign} (1,234)"]])


def test_a_loss_after_dot_leaders_stays_negative():
    """Catches a lost bracket that is hidden by the dots between a row name and its figure."""
    for loss in ("Net loss ......(1,234)", "Net loss ......(₹1,234)", "Net loss ......$ (1,234)", "Net loss ......-₹1,234"):
        assert doubt.numbers(loss) == {"-1234": 1}, loss
    assert doubt.numbers("Net profit ......₹1,234") == {"1234": 1}
