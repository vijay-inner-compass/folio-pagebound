"""Tests for units: each figure keeps its own unit, and a unit is never guessed.

Covers FR-065 and SC-014. All figures are made up.
"""
import pytest
from conftest import table

from folio.labels import units

YEARS = [[], ["2022"], ["2021"]]


def test_the_title_gives_the_main_unit():
    """Catches a figure shown without "in thousands", which would make it a thousand times too small."""
    found = units.find(table(YEARS, [["Cash", "1,500", "40"]], title="Balances (in thousands)"))
    assert found["main"] == "in thousands" and found["main_from"] == "title"
    assert units.of(found, 0, 1) == "in thousands" and not found["conflict"]


def test_thousands_percent_and_per_share_together_are_not_a_conflict():
    """Catches the main unit applied to a percentage or a per-share figure, and a false flag."""
    rows = [["Revenue", "1,500", "1,400"], ["Margin", "14.2%", "17.6%"], ["Loss per share", "(0.12)", "(0.34)"]]
    found = units.find(table(YEARS, rows, title="Results (in thousands, except per share data)"))
    assert [units.of(found, r, 1) for r in range(3)] == ["in thousands", "%", "per share"]
    assert not found["conflict"] and found["found"] == ["in thousands", "%", "per share"]


def test_basic_and_diluted_take_the_unit_of_their_heading():
    """Catches "Basic" and "Diluted" shown in thousands, because their unit is in the row above."""
    rows = [["Loss per share:", "", ""], ["Basic", "(0.12)", "(0.34)"], ["Diluted", "(0.11)", "(0.33)"],
            ["Total assets", "900", "800"]]
    found = units.find(table(YEARS, rows, title="Results (in thousands)"))
    assert [units.of(found, r, 1) for r in range(1, 4)] == ["per share", "per share", "in thousands"]
    alone = units.find(table(YEARS, [["Basic", "(0.12)", "(0.34)"]], title="Results (in thousands)"))
    assert units.of(alone, 0, 1) is None


def test_a_percent_column_keeps_its_own_unit():
    """Catches a change in % labelled as thousands."""
    found = units.find(table([["(in thousands)"], ["2022"], ["% Change"]], [["Cash", "1,500", "3.1"],
                                                                         ["Loss per share", "(0.12)", "5.0"]]))
    assert units.of(found, 0, 1) == "in thousands" and units.of(found, 0, 2) == "%"
    assert units.of(found, 1, 2) == "%" and not found["conflict"]


def test_two_units_for_the_same_figure_are_flagged_and_not_stated():
    """Catches one of two different units chosen without telling anyone."""
    found = units.find(table([[], ["Amount (in thousands)"], ["Count"]], [["Rate (%)", "12", "3"]]))
    assert found["conflict"] and units.of(found, 0, 1) is None


def test_a_title_and_sentence_that_disagree_show_the_title_with_a_flag():
    """Catches the sentence used in place of the title, or the disagreement hidden."""
    made = table(YEARS, [["Cash", "1,500", "40"]], title="Balances (in thousands)",
                 before=["Balances (in thousands)", "The amounts below are in millions:"])
    found = units.find(made)
    assert found["conflict"] and units.of(found, 0, 1) == "in thousands"


def test_dollars_and_thousands_belong_together():
    """Catches a currency treated as a second unit."""
    found = units.find(table([[], ["$", "2022"], ["$", "2021"]], [["Cash", "$ 1,500", "$ 40"]],
                             title="Balances", before=["(dollars in thousands)", "Balances"]))
    assert not found["conflict"] and units.of(found, 0, 1) == "dollars in thousands"


def test_an_unclear_unit_is_not_stated():
    """Catches a unit that was guessed."""
    found = units.find(table(YEARS, [["Cash", "1,500", "40"]]))
    assert found["main"] is None and found["found"] == [] and not found["conflict"]


def test_units_in_ordinary_text():
    """Catches a unit missing from commentary that states it, or "in" read as a unit."""
    assert units.in_text("Sales were $5.1 million, up 3%, in the region.") == ["million", "%"]
    assert units.in_text("In the region, nothing changed.") == []


def test_a_unit_split_over_neighbouring_headings_is_joined():
    """Catches figures without "in thousands", because the parser put its two halves in two columns."""
    columns = [[], ["June 30,", "2022", "(In"], ["June 30,", "2022", "Thousands)"], ["June 30,", "2021", "Thousands)"]]
    found = units.find(table(columns, [["Cash", "1,500", "40", "30"]]))
    assert found["main"] == "In Thousands" and found["main_from"] == "headings" and not found["unclear"]
    assert units.of(found, 0, 1) == units.of(found, 0, 3) == "In Thousands"
    pair = units.find(table([[], ["2022", "(Dollars in"], ["2021", "millions)"]], [["Cash", "1,500", "40"]]))
    assert pair["main"] == "Dollars in millions"


def test_half_a_unit_without_its_other_half_is_unclear():
    """Catches half a unit that is ignored, or completed by a guess."""
    for columns in ([[], ["2022"], ["2021", "Thousands)"]], [[], ["2022", "(In"], ["2021"]],
                    [[], ["2022", "(In"], ["2021"], ["2020", "Thousands)"]]):
        found = units.find(table(columns, [["Cash", "1,500", "40", "30"][:len(columns)]]))
        assert found["unclear"] and found["main"] is None


def test_half_a_unit_is_not_unclear_if_the_title_states_the_unit():
    """Catches a flag on a table whose unit is printed in full elsewhere."""
    found = units.find(table([[], ["2022"], ["2021", "thousands)"]], [["Cash", "1,500", "40"]], title="Cash (in thousands)"))
    assert found["main"] == "in thousands" and not found["unclear"]


def test_other_brackets_in_headings_are_not_a_unit():
    """Catches a false flag on a heading such as "(unaudited)", or on a note mark."""
    for words in ("(unaudited)", "Total (1)", "(restated", "see note 4)"):
        assert not units.find(table([[], ["2022", words], ["2021"]], [["Cash", "1,500", "40"]]))["unclear"]


# --- "In thousands, except per share data" ---------------------------------------------------------------------

EXCEPTIONS = ["except per share data", "except share and per share data", "except for per-share amounts", "except percentages"]


@pytest.mark.parametrize("exception", EXCEPTIONS)
@pytest.mark.parametrize("place", ["title", "every heading", "one heading", "first heading", "sentence before"])
def test_the_exception_is_never_the_unit_of_the_other_figures(place, exception):
    """Catches a whole statement shown as "per share" or "%", because its unit names an exception."""
    words, columns, more = f"(in thousands, {exception})", [["Item"], ["2022"], ["2021"]], {"title": "Made-up results"}
    if place == "title":
        more["title"] += " " + words
    elif place == "sentence before":
        more["before"] = [f"The amounts are as follows {words}:"]
    else:
        for c in {"every heading": (1, 2), "one heading": (1,), "first heading": (0,)}[place]:
            columns[c] = [*columns[c], words]
    found = units.find(table(columns, [["Cash", "1,500", "40"], ["Debt", "(900)", "(800)"]], **more))
    assert {units.of(found, r, c) for r in (0, 1) for c in (1, 2)} == {"in thousands"}
    assert found["main"] == "in thousands" and found["found"] == ["in thousands"] and not found["conflict"]


def results(*rows, exception="except share and per share data", columns=YEARS):
    """Return the unit of the first figure of each row, in a table in thousands with an exception."""
    whole = [["Revenue", "1,500", "1,400"], ["Costs", "1,200", "1,100"], ["Tax", "90", "80"], ["Debt", "700", "600"]]
    found = units.find(table(columns, [*whole, *rows], title=f"Results (in thousands, {exception})"))
    return [units.of(found, r, 1) for r in range(len(whole), len(whole) + len(rows))]


def test_a_row_is_per_share_only_if_it_or_its_heading_says_so():
    """Catches a figure per share shown in thousands, and the unit of a heading that spreads too far."""
    assert results(["Loss per share", "(0.12)", "(0.34)"]) == ["per share"]
    assert results(["Loss per share:", "", ""], ["Continuing business", "(0.10)", "(0.30)"], ["Basic", "(0.12)", "(0.34)"],
                   ["Total assets", "900", "800"]) == ["per share", "per share", "per share", "in thousands"]


def test_an_odd_row_without_a_stated_unit_is_not_stated():
    """Catches 0.64 shown in thousands, although the table says that some figures are not."""
    assert results(["Dividends declared", "0.64", "0.60"]) == [None]
    assert results(["Tax rate", "21", "22"], ["Return on equity", "13.7", "12.1"], exception="except percentages") == [None, None]


def test_decimals_in_a_table_of_decimals_keep_the_main_unit():
    """Catches the unit taken from every figure of a table that is printed with decimals."""
    found = units.find(table(YEARS, [["Cash", "1.50", "1.40"], ["Debt", "2.50", "2.40"]],
                             title="Balances (in millions, except per share data)"))
    assert units.of(found, 0, 1) == units.of(found, 1, 1) == "in millions"


def test_a_row_that_only_mentions_per_share_is_not_per_share():
    """Catches a loss of 97 million, a share count or a total of dividends shown as an amount per share."""
    assert results(["Net loss used for loss per share", "(97,157)", "(9,326)"]) == [None]
    assert results(["Weighted-average shares used in computing loss per share", "38,593,894", "37,038,195"]) == ["shares"]
    assert results(["Shares used in computing loss per share:", "", ""], ["Basic", "222,004", "220,428"])[1] == "shares"
    assert results(["Dividends on common stock ($0.16 per share declared)", "(10,379)", "(9,775)"]) == ["in thousands"]
    assert results(["Basic loss per share", "", ""], ["Basic loss", "340,660", "948,581"])[1] is None


def test_the_par_value_in_a_row_name_is_not_its_unit():
    """Catches the amount of the common stock shown as a number of shares, or as an amount per share."""
    assert results(["Common stock, $0.01 par value; 5,000 shares authorized; 900 shares issued", "14", "13"]) == [None]
    assert results(["Liquidation value per share", "25.00", "25.00"]) == ["per share"]


def test_a_percentage_in_a_row_name_is_not_its_unit():
    """Catches the dividends on a 4.5% share shown as a percentage."""
    assert results(["Dividends on Series D 4.5%", "(1,160)", "(796)"]) == ["in thousands"]
    assert results(["Costs as a % of revenue", "60.5", "61.5"], ["Margin", "5.5%", "4.5%"]) == ["%", "%"]


def test_columns_keep_the_unit_that_they_state_themselves():
    """Catches a "Per Share Amount" or "% Change" column that gets the main unit."""
    words = "(in thousands, except per share data)"
    found = units.find(table([[], ["Income", words], ["Shares", words], ["Per Share Amount", words], ["% Change", words]],
                             [["Basic", "44,783", "16,969", "2.64", "3.1"]]))
    assert [c and c[0] for c in found["columns"]] == [None, None, None, "per share", "%"]
    assert found["main"] == "in thousands" and not found["conflict"]


def test_a_column_of_shares_is_not_in_thousands_if_shares_are_the_exception():
    """Catches 14 million shares shown as 14 billion."""
    for words, unit in (("except share and per share data", "shares"), ("except per share data", "in thousands")):
        found = units.find(table([[], ["Common stock", "Shares"], ["Common stock", "Amount"]],
                                 [["Issued", "14,410,143", "14"]], title=f"Equity (in thousands, {words})"))
        assert units.of(found, 0, 2) == "in thousands"
        assert found["columns"][1] == (("shares", "shares") if unit == "shares" else None)


def test_two_scales_in_the_headings_are_not_joined_by_an_exception():
    """Catches one scale applied to a column that states another."""
    found = units.find(table([[], ["2022", "(in thousands, except per share data)"], ["2022", "(in millions)"]],
                             [["Cash", "1,500", "2"]]))
    assert found["main"] is None and [units.of(found, 0, c) for c in (1, 2)] == ["in thousands", "in millions"]


def test_an_amount_for_shares_is_not_a_number_of_shares():
    """Catches money received for shares shown as a count, because the row name starts with "Shares"."""
    assert results(["Shares to be issued", "17", "-"]) == ["in thousands"]


def test_odd_rows_are_noticed_even_if_there_are_many():
    """Catches ratios shown in thousands, because half of the table holds ratios."""
    rows = [["Revenue", "1,500", "1,400"], ["Return on equity", "13.74", "17.64"], ["Cost ratio", "5.07", "9.26"]]
    found = units.find(table(YEARS, rows, title="Results (in thousands, except per share data)"))
    assert [units.of(found, r, 1) for r in range(3)] == ["in thousands", None, None]
