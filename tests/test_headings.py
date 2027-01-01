"""Tests for the heading rule that Vijay writes in T053. They are skipped until the rule exists.

Covers FR-027 and data-model.md Passage.heading level. All headings are made up. The levels here are a starting point:
Vijay may change an example, but must keep at least one for each basis and one that is unclear.
"""
import pytest

from folio.parsing import headings


def heading(text, **changes):
    """Return a plain heading that looks just like body text, with only the given details changed."""
    return {"text": text, "page": 5, "first": False, "left": 72, "right": 300, "page_width": 612, "size": 10.0,
            "bold": False, "body_size": 10.0, **changes}


@pytest.fixture(autouse=True)
def rule_is_written():
    """Skip the tests while the rule is not written, so that a missing rule is visible but is not a failure."""
    try:
        headings.level(heading("Anything"))
    except NotImplementedError:
        pytest.skip("T053: the heading rule is not written yet")


@pytest.mark.parametrize("text, expected", [("Item 7. Made-up discussion", "main"), ("(a) Made-up policy", "sub")])
def test_numbering_gives_the_level(text, expected):
    """Catches a sub-section filed as a main section, which would give its figures the wrong section label."""
    assert headings.level(heading(text, bold=True)) == (expected, "numbering")


def test_position_gives_the_level():
    """Catches a statement title, centred at the top of a page, treated as a sub-heading of the page before."""
    made = heading("Made-up statement of cash flows", first=True, left=206, right=406)
    assert headings.level(made) == ("main", "position")


def test_font_gives_the_level():
    """Catches a large heading and a small one given the same level."""
    assert headings.level(heading("Made-up overview", size=16.0, bold=True)) == ("main", "font")
    assert headings.level(heading("Made-up detail", bold=True)) == ("sub", "font")


def test_a_heading_with_no_sign_of_its_level_is_unclear():
    """Catches a level that was guessed."""
    assert headings.level(heading("Made-up words")) == ("unclear", None)
