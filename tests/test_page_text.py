"""Tests for the file ID, and for the text and number of each page.

Covers FR-010 and FR-023.
"""
import shutil

from folio.parsing.page_text import file_id, page_texts, text_on_page


def test_a_renamed_file_keeps_its_id(pdf, tmp_path):
    """Catches a renamed copy treated as a new filing, which would create duplicates."""
    first = pdf("first.pdf", [["Cash 1,234"]])
    copy = tmp_path / "another name.pdf"
    shutil.copyfile(first, copy)
    assert file_id(first) == file_id(copy)
    assert file_id(first) != file_id(pdf("other.pdf", [["Cash 1,235"]]))


def test_page_numbers_are_the_physical_ones(pdf):
    """Catches the printed page number being used, which sends the analyst to the wrong page."""
    path = pdf("report.pdf", [["Cover, no number"], ["Page i"], ["Page 1", "Cash 1,234"]])
    texts = page_texts(path)
    assert len(texts) == 3
    assert "1,234" in text_on_page(path, 3)  # the third sheet, although it is printed as page 1
    assert "1,234" not in text_on_page(path, 1)


def test_brackets_are_read_as_printed(pdf):
    """Catches brackets lost while reading, which turns a loss into a profit."""
    assert "(1,234)" in text_on_page(pdf("loss.pdf", [["Net loss (1,234)"]]), 1)
