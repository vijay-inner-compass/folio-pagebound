"""Tests for comparing the parsers with values written by hand.

Covers FR-027 and FR-061. A comparison that misses a mistake would lead to the wrong parser. All figures are made up.
"""
import tomllib

from conftest import docling_document

from folio.evaluation import parsers
from folio.parsing import tables

EXPECTED = {"reading_order": ["Made-up results", "Net loss", "A closing sentence"], "footnotes": ["(1) Made-up note"],
            "cells": [{"row": "Net loss (1)", "column": ["2022"], "value": "(1,234)"}]}


def page(value="(1,234)", last="A closing sentence."):
    """Return the blocks of a made-up page, with one value and the last sentence as given."""
    return tables.from_docling(docling_document(
        ("heading", "Made-up results"), ("table", [["", "2022", "2021"]], [["Net loss (1)", value, "(56)"]]),
        ("text", "(1) Made-up note."), ("text", last)), 1)


def results(blocks, expected=EXPECTED):
    """Return {what was checked: result} for one page."""
    return {(r["check"], r["what"]): r["result"] for r in parsers.compare(blocks, expected)}


def test_a_correct_page_passes_every_check():
    """Catches a comparison that no parser could pass."""
    found = results(page())
    assert len(found) == 3 and set(found.values()) == {"ok"}


def test_a_wrong_value_and_a_lost_sign_are_reported():
    """Catches a profit accepted in place of a loss."""
    name = ("cell", "Net loss (1) | 2022")
    assert results(page("(9,999)"))[name] == "wrong value: (9,999)"
    assert results(page("1,234"))[name] == "wrong value: 1,234"
    assert results(page("$ (1,234)"))[name] == "ok"  # the currency sign is not part of the figure


def test_a_value_under_an_unclear_or_missing_heading_is_reported():
    """Catches a correct figure that nobody can place."""
    wanted = {"cells": [{"row": "Net loss (1)", "column": ["2020"], "value": "(1,234)"},
                        {"row": "Other", "column": ["2022"], "value": "5"}]}
    assert list(results(page(), wanted).values()) == ["column unclear", "row not found"]


def test_a_wrong_order_and_a_lost_sentence_are_reported():
    """Catches text that is read in the wrong order, or lost."""
    wanted = {"reading_order": ["A closing sentence", "Made-up results"]}
    assert list(results(page(), wanted).values()) == ["wrong order: Made-up results"]
    assert results(page(last="Other words."))[("reading order", "3 places")] == "not found: A closing sentence"


def test_a_footnote_that_is_not_linked_is_reported():
    """Catches a note that is on the page but lost from its table."""
    wanted = {"footnotes": ["(1) Made-up note", "(2) Another"]}
    assert list(results(page(), wanted).values()) == ["ok", "not linked to a table"]


def test_heading_levels_are_compared():
    """Catches a rule that looks finished but gives the wrong level."""
    blocks = [{"type": "heading", "text": "Item 1. Made-up", "heading_level": {"level": "main", "basis": "numbering"}},
              {"type": "heading", "text": "Detail", "heading_level": {"level": "unclear", "basis": None}}]
    expected = [{"text": "Item 1. Made-up", "level": "main"}, {"text": "Detail", "level": "sub"}, {"text": "Lost", "level": "sub"}]
    assert [r["result"] for r in parsers.compare_headings(blocks, expected)] == ["ok", "wrong level: unclear", "not found"]


def test_another_page_is_proposed_for_testing_a_fix():
    """Catches a fix that is tested only on the page it was made for."""
    flags = {"a.pdf": [{"page": 4, "reason": "X"}, {"page": 9, "reason": "X"}], "b.pdf": [{"page": 2, "reason": "X"},
                                                                                       {"page": 3, "reason": "Y"}]}
    assert parsers.propose(flags, "X", ("a.pdf", 4)) == [("b.pdf", 2), ("a.pdf", 9)]


def test_blank_places_in_the_form_are_ignored():
    """Catches a half-filled form reported as parser mistakes."""
    blank = {"reading_order": [], "footnotes": [], "cells": [{"row": "", "column": [], "value": ""}]}
    assert parsers.compare(page(), blank) == []


def test_a_new_form_names_the_pages_but_holds_no_answers():
    """Catches expected values kept in the code, where they could be mistaken for facts that Folio read."""
    form = tomllib.loads(parsers._form())
    assert [(p["filing"], p["pages"]) for p in form["pages"]] == [
        ("Medallion", [28]), ("Medallion", [45]), ("Wheeler", [69]), ("Incyte", [42, 43]), ("Armadale", [23, 24]),
        ("Weis", [4])]
    assert [(h["filing"], h["pages"]) for h in form["headings"]] == [("Medallion", [28, 29]), ("Armadale", [32, 33])]
    for page_form in form["pages"]:
        assert page_form["cells"] == [{"row": "", "column": [], "value": ""}] * 3
        assert page_form["reading_order"] == page_form["footnotes"] == []
        assert page_form.get("continues", "") == ""
    assert all(item == {"text": "", "level": ""} for h in form["headings"] for item in h["items"])
