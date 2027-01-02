"""Tests for the history of searches.

Covers FR-021, FR-022 and SC-010, and data-model.md Search. All questions are made up.
"""
from folio import cli, paths, settings
from folio.search import history, search


def searched(desk, question):
    """Process the intake folder, search, and return the number of the search."""
    desk.add()
    desk.run()
    return search.search(desk.records(), settings.load(), question)


def test_an_earlier_search_opens_with_the_same_question_and_results(desk):
    """Catches a search that cannot be repeated or continued the next day."""
    number = searched(desk, "What was the cash?")
    before, calls = search.reopen(desk.records(), number), len(desk.pinecone.searched)
    desk.pinecone.data.clear()
    again = search.reopen(desk.records(), number)
    assert again == before and again["question"] == "What was the cash?" and again["results"]
    assert len(desk.pinecone.searched) == calls, "opening again must ask and pay for nothing"


def test_every_field_is_kept_and_the_order_of_the_results(tmp_path):
    """Catches a record that does not say what was found, when, or with which settings."""
    kept = history.History(tmp_path / "searches.sqlite")
    number = kept.add("made-up question", ["b", "a", "c"], "v1", "trial")
    found = history.History(tmp_path / "searches.sqlite").one(number)
    assert found["record_ids"] == ["b", "a", "c"] and found["settings_version"] == "v1" and found["namespace"] == "trial"
    assert found["question"] == "made-up question" and found["time"].startswith("20")


def test_the_latest_search_comes_first(tmp_path):
    """Catches a list in which the search of this morning is the last line."""
    kept = history.History(tmp_path / "searches.sqlite")
    for question in ("one", "two", "two"):
        kept.add(question, [], "v1", "trial")
    assert [s["question"] for s in kept.latest()] == ["two", "two", "one"]
    assert [s["question"] for s in kept.latest(1)] == ["two"] and kept.one(99) is None


def test_the_history_is_apart_from_the_logs_and_records(desk, capfd):
    """Catches a typed question in a log, or in the records that everyone on the desk can read."""
    searched(desk, "secret made-up question")
    assert paths.SEARCHES != paths.RECORDS and paths.SEARCHES.parent == paths.LIVE
    capfd.readouterr()
    cli.main(["records"])
    assert "secret" not in capfd.readouterr().out
    assert b"secret" not in paths.RECORDS.read_bytes() and b"secret" not in paths.LIBRARY_LOG.read_bytes()
    assert b"secret" in paths.SEARCHES.read_bytes()
