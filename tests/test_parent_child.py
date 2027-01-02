"""Tests for searching small passages and showing the sub-section around them.

Covers FR-028, and plan section 3 and data-model.md Sub-section. Every name and figure is made up.
"""
import pytest
from test_structure import ENOUGH, FACTS, Filing

from folio import settings
from folio.chunking.tokens import count
from folio.labels import passages
from folio.records.store import Records

OPTIONS = {"chunking": {"method": "parent_child", "size": 60, "shown": 2048}, "labels": {"embedded": True}}


@pytest.fixture
def made():
    """Return the passages and sub-sections of a small filing."""
    filing = (Filing().heading("main", "Results").text("Sales rose.").text(ENOUGH).table([["Cash", "1,500", "(40)"]])
              .heading("sub", "Costs").text("Costs fell."))
    return (passages.build(filing.blocks, FACTS, "abc123", "v1", OPTIONS),
            passages.sub_sections(filing.blocks, FACTS, "abc123", "v1", OPTIONS))


def test_each_paragraph_and_table_is_searched_alone(made):
    """Catches small pieces that are joined, which would make this the same as the structure method."""
    assert [p["original_text"] for p in made[0]] == [
        "Results\n\nSales rose.", ENOUGH, "Item | 2022 | 2021\nCash | 1,500 | (40)", "Costs\n\nCosts fell."]


def test_each_child_points_to_the_sub_section_that_contains_it(made):
    """Catches a reader who is shown the wrong section."""
    children, parents = made
    by_id = {p["sub_section_id"]: p for p in parents}
    assert len(parents) == 2 and len({c["parent_id"] for c in children}) == 2
    for child in children:
        assert child["original_text"] in by_id[child["parent_id"]]["original_text"]
    assert parents[1]["section_path"] == ["Results", "Costs"] and parents[0]["pages"] == [1]


def test_a_reader_is_shown_the_sub_section_and_others_their_own_passage(made, tmp_path):
    """Catches a search that shows only the small piece, or changes a passage of another method."""
    records = Records(tmp_path / "records.sqlite")
    children, parents = made
    plain = {**children[0], "record_id": "other", "parent_id": None}
    records.save_passages([*children, plain])
    records.save_sub_sections(parents)
    shown = records.shown(children[2]["record_id"])
    assert shown["original_text"] == parents[0]["original_text"] and ENOUGH in shown["original_text"]
    assert shown["record_id"] == children[2]["record_id"] and shown["company"] == "Made-up Inc."
    assert shown["tables"][0]["periods"] == ["2022", "2021"]
    assert records.shown("other")["original_text"] == children[0]["original_text"]
    assert records.passage(children[2]["record_id"])["original_text"].startswith("Item")
    assert records.shown("unknown") is None


def test_other_methods_have_no_sub_sections():
    """Catches sub-sections stored for a method that does not use them."""
    options = settings.load()["default"]
    assert passages.sub_sections(Filing().text("Words.").blocks, FACTS, "abc", "v1", options) == []


def test_the_workflow_keeps_the_sub_sections(small):
    """Catches a real run that stores children whose sub-section cannot be shown."""
    small.rules["default"]["chunking"] = {"method": "parent_child", "size": 60, "shown": 2048}
    small.add()
    run, records = small.run()["widgets.pdf"], small.records()
    assert run["result"] == "succeeded"
    for child in records.passages(run["file_id"], run["settings_version"]):
        assert child["original_text"] in records.shown(child["record_id"])["original_text"]


PARAGRAPHS = [f"Paragraph {n} holds some made-up words about the trade of year {n}, and it ends here." for n in range(12)]


@pytest.fixture
def long(tmp_path):
    """Return a function that gives the children of a long sub-section, and what a reader is shown for each."""
    def read(filing, shown):
        """Build the filing with a limit on what is shown."""
        options = {**OPTIONS, "chunking": {**OPTIONS["chunking"], "shown": shown}}
        records = Records(tmp_path / f"{shown}.sqlite")
        children = passages.build(filing.blocks, FACTS, "abc123", "v1", options)
        records.save_passages(children)
        records.save_sub_sections(passages.sub_sections(filing.blocks, FACTS, "abc123", "v1", options))
        return [(child, records.shown(child["record_id"])) for child in children]
    return read


def report(middle=None):
    """Return a sub-section with twelve paragraphs, and something between them if it is given."""
    filing = Filing().heading("main", "Results")
    for number, words in enumerate(PARAGRAPHS):
        if number == 6 and middle:
            middle(filing)
        filing.text(words)
    return filing


def test_a_long_sub_section_is_cut_around_the_child_between_paragraphs(long):
    """Catches a reader who is shown too much, a text cut in the middle, or a text without the piece that was found."""
    pairs = long(report(), 100)
    assert len(pairs) == 12
    for child, shown in pairs:
        words = shown["original_text"]
        assert child["original_text"] in words and count(words) <= 100 and shown["cut"]
        assert set(words.split("\n\n")) <= {"Results", *PARAGRAPHS}
    middle = pairs[6][1]["original_text"].split("\n\n")
    assert PARAGRAPHS[5] in middle and PARAGRAPHS[6] in middle and PARAGRAPHS[7] in middle
    assert pairs[6][0]["parent_id"] == pairs[0][0]["parent_id"], "the children still share one sub-section"


def test_a_short_sub_section_is_shown_whole_and_not_called_cut(long):
    """Catches a limit that cuts what fits, or a warning that is always there."""
    for child, shown in long(report(), 2048):
        assert all(words in shown["original_text"] for words in PARAGRAPHS) and not shown["cut"]


def test_a_table_with_its_notes_is_shown_whole_or_not_at_all(long):
    """Catches a table cut in two, or labels and pages of a table that the reader does not see."""
    def middle(filing):
        """Add a table on page 2, with a note."""
        filing.page = 2
        filing.table([[f"Cash {n} (1)", "1,500", "(40)"] for n in range(5)], notes=["(1) Made-up note."])
        filing.page = 3
    for child, shown in long(report(middle), 130):
        rows = shown["original_text"].count("| 1,500 |")
        assert rows in (0, 5) and ("(1) Made-up note." in shown["original_text"]) == (rows == 5)
        assert bool(shown["tables"]) == (rows == 5) == (2 in shown["pages"]), "labels and pages fit what is shown"
        assert count(shown["original_text"]) <= 130


def test_a_block_that_is_too_long_alone_shows_only_the_piece_that_was_found(long):
    """Catches a limit that is passed without a word, because one paragraph is longer than it."""
    sentences = " ".join(f"Sentence {n} holds a few made-up words." for n in range(40))
    for child, shown in long(Filing().heading("main", "Results").text(sentences), 100):
        assert shown["original_text"] == child["original_text"] and shown["cut"]


def test_a_passage_of_another_method_is_not_called_cut():
    """Catches the words "cut short" beside a whole passage."""
    assert not any(p["cut"] for p in Filing().text(ENOUGH).build())
