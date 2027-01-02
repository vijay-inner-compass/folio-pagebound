"""Tests for units: each figure keeps its own unit, and a unit is never guessed.

Covers FR-065 and SC-014. All figures are made up.
"""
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
