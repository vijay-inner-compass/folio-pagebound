"""Tests for following a result back to its source.

Covers FR-037, FR-054, FR-073 and SC-009. All filings are made up.
"""
import pytest
from conftest import annual_report, shown

from folio import cli, messages, settings
from folio.search import trace


def processed(desk, **given):
    """Process one filing, and return (the records, its passages)."""
    desk.add(**given)
    run = next(iter(desk.run().values()))
    records = desk.records()
    return records, records.passages(run["file_id"], run["settings_version"])


def test_a_trace_shows_where_a_result_comes_from(desk):
    """Catches a result that nobody can explain afterwards."""
    records, passages = processed(desk)
    for passage in passages:
        found = trace.trace(records, passage["record_id"])
        assert found["original_text"] == passage["original_text"] and found["added_text"] == passage["added_text"]
        assert found["pages"] == passage["pages"] and found["parsers"] == passage["parsers"]
        assert found["settings_version"] == settings.version(settings.load()) and found["file"] == "widgets.pdf"
        assert found["searched_text"] == passage["embedded_text"] and found["confirmation"] is None


def test_labels_are_marked_as_added_and_not_mixed_with_the_filing(desk):
    """Catches words of Folio that are quoted as words of the filing."""
    records, passages = processed(desk)
    found = trace.trace(records, passages[0]["record_id"])
    assert "Company: " in found["added_text"] and "Company: " not in found["original_text"]


def test_a_confirmed_company_shows_the_person_time_and_page(desk):
    """Catches a name that a person gave, without a way to ask that person (FR-073)."""
    desk.add("nameless.pdf", annual_report(registrant=False, company="the writer"))
    desk.run()
    cli.main(["confirm", "nameless.pdf", "--company", "made-up report", "--page", "1", "--by", "A. Person"])
    run = desk.run()["nameless.pdf"]
    records = desk.records()
    record_id = records.passages(run["file_id"], run["settings_version"])[0]["record_id"]
    confirmation = trace.trace(records, record_id)["confirmation"]
    assert (confirmation["confirmed_by"], confirmation["page"]) == ("A. Person", 1) and confirmation["time"]
    records.add_removal(run["file_id"], "B. Person")
    assert trace.trace(records, record_id)["confirmation"] == {**confirmation, "ended": trace.trace(
        records, record_id)["confirmation"]["ended"]}, "an old result must still say who gave its company"


def test_a_child_is_shown_apart_from_its_sub_section(desk):
    """Catches a trace that does not show which small piece was found."""
    rules = settings.load()
    rules["default"]["chunking"] = {"method": "parent_child", "size": 512, "shown": 2048}
    desk.add()
    run = desk.run(rules)["widgets.pdf"]
    records = desk.records()
    child = next(p for p in records.passages(run["file_id"], run["settings_version"]) if p["kind"] == "table")
    found = trace.trace(records, child["record_id"])
    assert found["original_text"] == child["original_text"] and child["original_text"] in found["sub_section"]


def test_an_unknown_record_id_is_explained(desk):
    """Catches a code trace after a typing mistake."""
    with pytest.raises(messages.Failed) as refused:
        trace.trace(desk.records(), "nothing")
    assert refused.value.problem == messages.NO_RECORD


def test_nothing_can_be_changed(page):
    """Catches a reviewer who can change a passage, or the copy in the records (FR-054)."""
    records, passages = processed(page)
    record_id = passages[0]["record_id"]
    trace.trace(records, record_id)["original_text"] = "changed"
    assert records.passage(record_id) == passages[0]
    at = page.show("Status and flags")
    at.text_input(key="record").set_value(f"  {record_id} ")
    next(b for b in at.button if b.label == "Trace").click().run()
    assert not at.exception and len(at.get("text_area")) == len(at.get("data_editor")) == 0
    words = shown(at)
    assert passages[0]["settings_version"] in words and "Added by Folio" in words and record_id in words
    assert page.records().passage(record_id) == passages[0]


def test_every_search_result_has_its_trace_on_the_page(page):
    """Catches a reviewer who must copy an ID to see where a result comes from."""
    _, passages = processed(page)
    at = page.show("Search")
    at.text_input(key="question").set_value("What was the cash?")
    next(b for b in at.button if b.label == "Search").click().run()
    assert all(p["record_id"] in shown(at) for p in passages[:3]) and "Settings version" in shown(at)
