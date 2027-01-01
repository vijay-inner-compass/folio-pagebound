"""Tests for even-sized chunks and the token estimate.

Covers FR-013 and plan question Q4. All text is made up.
"""
from conftest import table

from folio.chunking import even, tokens


def paragraph(text, page=1):
    """Return a paragraph as tables.py makes it."""
    return {"type": "paragraph", "text": text, "page": page, "pages": [page], "section_path": []}


WORDS = paragraph(" ".join(f"Sentence number {n} has some made-up words." for n in range(200)))


def test_no_chunk_is_larger_than_the_limit():
    """Catches a passage too long for the model."""
    chunks = even.cut([WORDS], size=100, overlap=20)
    assert len(chunks) > 5 and all(tokens.count(c["text"]) <= 100 for c in chunks)


def test_chunks_overlap_and_nothing_is_lost():
    """Catches words dropped at a cut, or a cut with no overlap."""
    chunks = even.cut([WORDS], size=100, overlap=20)
    spans = [c["span"] for c in chunks]
    assert all(after[0] < before[1] for before, after in zip(spans, spans[1:]))
    assert all(f"number {n} " in " ".join(c["text"] for c in chunks) for n in range(200))


def test_every_page_touched_is_listed_through_its_blocks():
    """Catches a result that leads to only the first of its pages."""
    chunk, = even.cut([paragraph("One.", 1), paragraph("Two.", 2)], size=100, overlap=0)
    assert [b["page"] for b in chunk["sources"]] == [1, 2] and chunk["text"] == "One.\n\nTwo."


def test_a_table_keeps_its_headings_and_carried_ones_are_left_out():
    """Catches figures without headings, and headings from another page shown as original text."""
    made = table([["Item"], ["2022"]], [["Cash", "1,500"]])
    assert even.cut([made], 100, 0)[0]["text"] == "Item | 2022\nCash | 1,500"
    made["carried"] = {"page": 1, "title": "", "columns": True}
    assert even.cut([made], 100, 0)[0]["text"] == "Cash | 1,500"


def test_running_headers_and_footers_are_left_out():
    """Catches page numbers and running titles searched as if they were content."""
    assert even.cut([{**paragraph("12"), "type": "page_footer"}], 100, 0) == []


def test_the_estimate_is_cautious_with_figures():
    """Catches figures counted as one token each, which would send text that is too long."""
    assert tokens.count("1,234,567") >= 5 and tokens.count("") == 0
