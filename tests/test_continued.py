"""Tests for tables that continue on the next page.

Covers FR-010 and plan question Q3: join only when the link is clear, otherwise flag. All figures are made up.
"""
from conftest import table

from folio.parsing import continued
from folio.records.store import UNCLEAR_LINK

COLUMNS = [["Item"], ["2022"]]


def text(words, kind="paragraph", page=1):
    """Return a block of text as tables.py makes it."""
    return {"type": kind, "text": words, "page": page, "reasons": []}


def part(page, title="", columns=COLUMNS, before=()):
    """Return one part of a table on the given page."""
    return table(columns, [["Cash", "500"]], title=title, before=before, page=page, pages=[page], id=f"p{page:03d}-b001")


def test_a_repeated_title_joins_the_parts_and_lists_both_pages():
    """Catches the second part shown without its title, or without the page that explains it."""
    first, second = part(1, "Made-up debt"), part(2, "Made-up debt", columns=[[], []])
    continued.link([[first], [text("Made-up debt", "heading", 2), second]])
    assert second["pages"] == [1, 2] and second["table_id"] == first["id"] and second["reasons"] == []
    assert second["columns"] == COLUMNS
    assert second["carried"] == {"page": 1, "title": "Made-up debt", "columns": True}


def test_a_continued_mark_joins_the_parts():
    """Catches a clear link that is ignored."""
    first, second = part(1, "Made-up debt"), part(2, "Made-up debt (Continued)")
    continued.link([[first], [second]])
    assert second["pages"] == [1, 2] and second["carried"]["columns"] is False


def test_an_unclear_link_is_flagged_and_nothing_is_carried():
    """Catches headings guessed for a table that only looks like the next part."""
    first, second = part(1, "Made-up debt"), part(2)
    continued.link([[first, text("12")], [second]])
    assert second["reasons"] == [UNCLEAR_LINK] and first["reasons"] == [UNCLEAR_LINK]
    assert second["pages"] == [2] and "carried" not in second


def test_a_different_number_of_columns_is_not_joined():
    """Catches values placed under headings that were made for another layout."""
    first, second = part(1, "Made-up debt"), part(2, "Made-up debt", columns=[["Item"], ["2022"], ["2021"]])
    continued.link([[first], [second]])
    assert second["reasons"] == [UNCLEAR_LINK] and second["pages"] == [2]


def test_a_new_table_is_neither_joined_nor_flagged():
    """Catches false flags on two tables that have nothing to do with each other."""
    first, second = part(1, "Made-up debt"), part(2, "Made-up leases")
    continued.link([[first], [second]])
    assert second["reasons"] == [] and second["pages"] == [2]
    third = part(2)
    continued.link([[part(1, "Made-up debt"), text("A closing sentence about something else.")], [third]])
    assert third["reasons"] == []


def test_a_running_heading_is_not_a_repeated_title():
    """Catches every table in the notes joined, because "Notes (Continued)" is printed on each page."""
    pages = [[text("Notes (Continued)", "heading", n), part(n, "Notes (Continued)")] for n in range(1, 5)]
    continued.link(pages)
    assert all(page[1]["pages"] == [n] for n, page in enumerate(pages, start=1))
    assert pages[1][1]["reasons"] == [UNCLEAR_LINK]
