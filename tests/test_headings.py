"""Tests for the heading rule: main, sub or unclear, and what the level was based on.

Covers FR-027 and data-model.md Passage.heading level. All headings are made up.
"""
import pytest

from folio.parsing import assemble, headings


def heading(text, **changes):
    """Return a plain heading that looks just like body text, with only the given details changed."""
    return {"text": text, "page": 5, "first": False, "left": 72, "right": 300, "margin": 72, "page_width": 612,
            "size": 10.0, "bold": False, "italic": False, "body_size": 10.0, **changes}


@pytest.mark.parametrize("text, expected", [
    ("Item 7. Made-up discussion", "main"), ("PART II", "main"), ("NOTE 12 - MADE-UP LEASES", "main"),
    ("3. Made-up debt", "main"), ("(4) MADE-UP DEBT", "main"),
    ("(a) Made-up policy", "sub"), ("b) Made-up policy", "sub"), ("(iv) Made-up policy", "sub"), ("3.1. Made-up loans", "sub"),
    ("3.12 Made-up loans", "sub")])
def test_numbering_gives_the_level(text, expected):
    """Catches a sub-section filed as a main section, which would give its figures the wrong section label."""
    assert headings.level(heading(text, bold=True)) == (expected, "numbering")


def test_a_third_level_counts_as_a_sub_heading():
    """Catches a third level that is taken as a new main section. Folio keeps only two levels."""
    assert headings.level(heading("3.1.2. Made-up short loans")) == ("sub", "numbering")
    assert headings.level(heading("Made-up short loans", left=100, italic=True))[0] == "sub"


@pytest.mark.parametrize("text", [
    "2022 made-up goals", "2022. Made-up goals", "3.5 million made-up shares", "(In thousands)", "(40)", "J. Made-up",
    "Section 99(b) made-up compliance", "Part of a made-up plan", "Notes on made-up risks"])
def test_words_that_only_look_numbered_do_not_count(text):
    """Catches a year, an amount, a name or a law that is read as the number of a section."""
    assert headings.level(heading(text)) == ("unclear", None)


def test_a_single_number_needs_another_sign():
    """Catches an item of a list, in plain type, that is taken as a main section."""
    assert headings.level(heading("3. Made-up step")) == ("unclear", None)
    assert headings.level(heading("3. Made-up step", left=100, bold=True)) == ("sub", "position")


def test_position_gives_the_level():
    """Catches a statement title, centred at the top of a page, treated as a sub-heading of the page before."""
    made = heading("Made-up statement of cash flows", first=True, left=206, right=406)
    assert headings.level(made) == ("main", "position")
    assert headings.level(heading("Made-up detail", left=96, right=180, bold=True)) == ("sub", "position")


def test_a_centred_line_lower_on_the_page_is_unclear():
    """Catches a caption such as a unit, or a title inside a note, that starts a new main section."""
    assert headings.level(heading("Made-up title", left=206, right=406, bold=True)) == ("unclear", None)
    assert headings.level(heading("(In thousands)", first=True, left=256, right=356, bold=True)) == ("unclear", None)


def test_font_gives_the_level():
    """Catches a large heading and a small one given the same level."""
    assert headings.level(heading("Made-up overview", size=16.0, bold=True)) == ("main", "font")
    assert headings.level(heading("Made-up detail", bold=True)) == ("sub", "font")
    assert headings.level(heading("Made-up detail", italic=True)) == ("sub", "font")


def test_bold_type_alone_can_be_unclear():
    """Catches a statement title at the left margin that is filed under the section of the page before."""
    assert headings.level(heading("Made-up statement of cash flows", first=True, bold=True)) == ("unclear", None)
    assert headings.level(heading("MADE-UP SIGNATURES", bold=True)) == ("unclear", None)


def test_a_heading_with_no_sign_of_its_level_is_unclear():
    """Catches a level that was guessed."""
    assert headings.level(heading("Made-up words")) == ("unclear", None)
    unknown = dict.fromkeys(("left", "right", "margin", "page_width", "size", "body_size"))
    assert headings.level(heading("Made-up words", **unknown)) == ("unclear", None)


def line(text, x0, x1=300, font="Made-Regular"):
    """Return one line of a page as pdfplumber gives it."""
    return {"text": text, "x0": x0, "x1": x1, "size": 10.0, "font": font}


def test_the_position_comes_from_the_page_and_not_from_docling():
    """Catches an indent measured between two parsers, which can use different scales for the same page."""
    page = {"width": 612, "lines": [line("3", 20), line("Made-up words", 72), line("More words", 72),
                                    line("Made-up detail", 100, font="Made-Oblique")]}
    block = {"text": "Made-up detail", "page": 5, "first": False, "box": [72, 0, 120, 0]}
    assert assemble._level(block, page, 10.0) == ("sub", "position")
    lost = {**block, "text": "Not on the page"}
    assert assemble._level(lost, page, 10.0) == ("unclear", None)  # a guess from Docling's own scale would be wrong
