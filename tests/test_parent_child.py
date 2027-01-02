"""Tests for searching small passages and showing the sub-section around them.

Covers FR-028, and plan section 3 and data-model.md Sub-section. Every name and figure is made up.
"""
import pytest
from test_structure import ENOUGH, FACTS, Filing

from folio import settings
from folio.labels import passages
from folio.records.store import Records

OPTIONS = {"chunking": {"method": "parent_child", "size": 60}, "labels": {"embedded": True}}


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
    small.rules["default"]["chunking"] = {"method": "parent_child", "size": 60}
    small.add()
    run, records = small.run()["widgets.pdf"], small.records()
    assert run["result"] == "succeeded"
    for child in records.passages(run["file_id"], run["settings_version"]):
        assert child["original_text"] in records.shown(child["record_id"])["original_text"]
