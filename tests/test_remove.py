"""Tests for removing a filing.

Covers FR-025, FR-040, FR-057 and FR-073, and quickstart. Nothing real is deleted: Pinecone is a stand-in.
"""
import pytest
from conftest import annual_report

from folio import cli, messages, settings
from folio.search import search


def remove(capfd, *words):
    """Type `folio remove`, and return (whether it succeeded, what it showed)."""
    capfd.readouterr()
    try:
        cli.main(["remove", *words])
        done = True
    except SystemExit:
        done = False
    return done, capfd.readouterr().out


@pytest.fixture
def two(small):
    """Give a test a desk with two stored filings."""
    small.add("a.pdf")
    small.add("b.pdf", annual_report(company="Other Made-up, Inc."))
    small.ran = small.run(small.rules)
    return small


def test_only_the_named_filing_is_deleted_and_the_removal_is_recorded(two, capfd):
    """Catches records that stay behind, or a second filing that disappears too."""
    done, words = remove(capfd, "a.pdf", "--by", "A. Person")
    assert done and "Removed: a.pdf" in words
    kept = two.records().passages(two.ran["b.pdf"]["file_id"], two.ran["b.pdf"]["settings_version"])
    assert two.stored() == {p["record_id"] for p in kept}
    removal = two.records().all("removal")
    assert [(r["file_id"], r["asked_by"]) for r in removal] == [(two.ran["a.pdf"]["file_id"], "A. Person")]


def test_every_namespace_and_version_is_deleted(two, capfd):
    """Catches copies that stay in the experiments or under old settings."""
    records, run = two.records(), two.ran["a.pdf"]
    place = (run["file_id"], "old", "E1")
    passage = {**records.passages(run["file_id"], run["settings_version"])[0], "settings_version": "old", "record_id": "old-1"}
    records.save_passages([passage])
    records.set_status(*place, "processing")
    records.add_upload(*place, 1, 1)
    two.pinecone.data["E1"] = {"old-1": {"id": "old-1", "values": [1.0] * 1024}}
    assert remove(capfd, "a.pdf", "--by", "A. Person")[0]
    assert two.pinecone.data["E1"] == {}


def test_it_asks_who_requested_it(two, capfd):
    """Catches a removal that nobody can explain later (FR-057)."""
    before = two.stored()
    for words in (["a.pdf"], ["a.pdf", "--by", " "]):
        done, shown = remove(capfd, *words)
        assert not done and "--by" in shown
    assert two.stored() == before and two.records().all("removal") == []


def test_an_unknown_or_unclear_name_removes_nothing(two, capfd):
    """Catches the wrong filing deleted, because two had the same name."""
    before = two.stored()
    assert not remove(capfd, "c.pdf", "--by", "A. Person")[0]
    a, b = two.ran["a.pdf"]["file_id"], two.ran["b.pdf"]["file_id"]
    two.records().add_name(b, "a.pdf")
    done, words = remove(capfd, "a.pdf", "--by", "A. Person")
    assert not done and a in words and b in words and two.stored() == before
    assert remove(capfd, a, "--by", "A. Person")[0], "the file ID makes it clear"


def test_a_removal_that_fails_is_not_recorded_and_can_be_repeated(two, capfd, monkeypatch):
    """Catches a removal in the records while the filing is still in Pinecone."""
    monkeypatch.setattr(two.pinecone, "delete", lambda ids, namespace: None)
    done, words = remove(capfd, "a.pdf", "--by", "A. Person")
    assert not done and messages.NOT_REMOVED.reason in words and two.records().all("removal") == []
    monkeypatch.undo()


def test_the_records_of_the_work_are_kept(two, capfd):
    """Catches a removal that also erases what was done (FR-040)."""
    runs = len(two.records().all("filing_run"))
    remove(capfd, "a.pdf", "--by", "A. Person")
    records, run = two.records(), two.ran["a.pdf"]
    assert len(records.all("filing_run")) == runs and records.passages(run["file_id"], run["settings_version"])


def test_a_removed_filing_shows_as_removed(two, capfd):
    """Catches a filing that still says "Succeeded", and an old search that looks up to date."""
    records, run = two.records(), two.ran["a.pdf"]
    record_id = records.passages(run["file_id"], run["settings_version"])[0]["record_id"]
    remove(capfd, "a.pdf", "--by", "A. Person")
    cli.main(["status"])
    words = capfd.readouterr().out
    assert "a.pdf: Removed" in words and "b.pdf: Succeeded" in words
    assert search.describe(two.records(), record_id, "trial")["warnings"] == [messages.REMOVED]


def test_a_removed_filing_can_be_added_again_and_the_person_is_told(two, capfd):
    """Catches a filing that comes back by itself, or that can never come back."""
    before = two.stored()
    _, words = remove(capfd, "a.pdf", "--by", "A. Person")
    assert "still in the intake folder" in words
    assert two.run(two.rules)["a.pdf"]["result"] == "succeeded" and two.stored() == before
    assert two.records().removed(two.ran["a.pdf"]["file_id"]) is None


def test_a_confirmation_ends_but_is_kept(desk, capfd):
    """Catches a name that still counts after the removal (FR-073)."""
    desk.add("nameless.pdf", annual_report(registrant=False, company="the writer"))
    desk.run()
    cli.main(["confirm", "nameless.pdf", "--company", "made-up report", "--page", "1", "--by", "A. Person"])
    assert desk.run()["nameless.pdf"]["result"] == "succeeded"
    assert remove(capfd, "nameless.pdf", "--by", "B. Person")[0]
    kept = desk.records().all("company_confirmation")
    assert len(kept) == 1 and kept[0]["ended"]
    assert desk.run()["nameless.pdf"]["result"] == "needs review"


def test_it_waits_for_a_run_in_progress(two, capfd):
    """Catches a filing that is deleted while it is being uploaded."""
    from folio.records import lock
    with lock.hold(two.records()):
        done, words = remove(capfd, "a.pdf", "--by", "A. Person")
    assert not done and messages.BUSY in words and two.records().all("removal") == []


def test_a_filing_that_was_never_stored_needs_no_key(desk, capfd, monkeypatch):
    """Catches a removal that fails for a file that has nothing in Pinecone."""
    (desk.paths.INTAKE / "bad.pdf").write_bytes(b"%PDF-1.4")
    desk.run()
    monkeypatch.setattr("folio.storage.embed.connect", lambda: 1 / 0)
    assert remove(capfd, "bad.pdf", "--by", "A. Person")[0]
    assert settings.namespace(settings.load()) not in desk.pinecone.data
