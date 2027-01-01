"""Tests for the workflow from a PDF to confirmed records.

Covers FR-005, FR-026, FR-034, FR-049 and SC-007, and plan section 1.
"""
import json

from conftest import annual_report, fake_docling

from folio import messages, paths, settings
from folio.parsing import readers
from folio.storage import embed


def test_every_file_ends_with_a_result_and_one_bad_file_does_not_stop_the_others(desk):
    """Catches a file that disappears from the list, and a run that ends at the first problem."""
    desk.add("a-good.pdf")
    desk.run()
    (paths.INTAKE / "b-damaged.pdf").write_bytes(b"%PDF-1.4 nothing")
    desk.add("c-long.pdf", [*annual_report("Gadgets, Inc."), ["X" + "y" * 20000]])  # one word too long for the model
    desk.add("d-good.pdf", annual_report("Gizmos, Inc."))
    (paths.INTAKE / "notes.txt").write_text("not a filing")
    assert {name: run["result"] for name, run in desk.run().items()} == {
        "a-good.pdf": "skipped", "b-damaged.pdf": "needs review", "c-long.pdf": "failed", "d-good.pdf": "succeeded",
        "notes.txt": "needs review"}


def test_success_needs_every_passage_confirmed(desk, monkeypatch):
    """Catches a filing shown as succeeded while a passage is missing from the index."""
    desk.add()
    monkeypatch.setattr(desk.pinecone, "fetch", lambda ids, namespace: type("Reply", (), {"vectors": {}}))
    run = desk.run()["widgets.pdf"]
    upload = desk.records().all("upload")[0]
    assert run["result"] == "failed" and run["reason"] == messages.NOT_CONFIRMED.reason
    assert upload["sent"] > 0 and upload["confirmed"] == 0


def test_a_good_filing_is_confirmed_recorded_and_kept(desk):
    """Catches a success without its records: steps, counts, text and the original file."""
    path = desk.add()
    run, records = desk.run()["widgets.pdf"], desk.records()
    upload, steps = records.all("upload")[0], records.steps(run["id"])
    assert run["result"] == "succeeded" and upload["sent"] == upload["confirmed"] == len(desk.pinecone.data["trial"])
    assert [s["name"] for s in steps] == list(messages.STEPS) and {s["state"] for s in steps} == {"done"}
    assert json.loads(steps[3]["counts"])["pages"] == 2 and steps[3]["done"] == steps[3]["total"] == 2
    kept = records.passages(run["file_id"], run["settings_version"])
    assert len(kept) == upload["sent"] and "(40)" in " ".join(p["original_text"] for p in kept)
    assert (paths.LIVE / "originals" / f"{run['file_id']}.pdf").read_bytes() == path.read_bytes()
    assert not paths.PARSED.exists()  # a filing that was not supplied stays out of the folder assistants may read


def test_records_go_to_trial_until_the_settings_are_approved(desk):
    """Catches records that analysts rely on before anyone approved them."""
    desk.add()
    rules = settings.load()
    desk.run(rules)
    assert list(desk.pinecone.data) == ["trial"]
    rules["approval"] = {"settings_version": settings.version(rules), "approved_by": "A Person", "date": "2027-01-02"}
    desk.run(rules)
    assert set(desk.pinecone.data) == {"trial", "live"}


def test_a_failed_file_can_be_run_again(desk, monkeypatch):
    """Catches a file that stays failed for ever, also after a run that stopped without a word."""
    desk.add()

    def refuse():
        """Stand in for a key that is not set."""
        raise embed.ServiceFailed("no key", "key missing")
    monkeypatch.setattr(embed, "connect", refuse)
    run = desk.run()["widgets.pdf"]
    assert run["result"] == "failed" and run["reason"] == messages.SERVICE["key missing"].reason
    monkeypatch.setattr(embed, "connect", lambda: desk.pinecone)
    records = desk.records()
    records.set_status(run["file_id"], run["settings_version"], run["namespace"], "processing")  # as after a crash
    assert desk.run()["widgets.pdf"]["result"] == "succeeded"


def test_pages_of_a_supplied_filing_are_not_read_twice(desk, monkeypatch):
    """Catches hours of reading repeated for the 10 supplied filings."""
    supplied = desk.add(folder=paths.FILINGS)
    for parser in ("docling", "pdfplumber"):
        readers.save_pages(supplied, parser, paths.PARSED, desk.records())
    monkeypatch.setitem(readers.READERS, "docling", lambda: lambda path, page: 1 / 0)
    desk.add()
    assert desk.run()["widgets.pdf"]["result"] == "succeeded" and not (paths.LIVE / "parsed").exists()


def test_a_page_that_docling_cannot_read_is_counted(desk, monkeypatch):
    """Catches a filing read mostly by the fallback parser with nobody told, or a page that no parser could read."""
    def first_page_only(path, page):
        """Read page 1 as usual, and fail on the others."""
        return fake_docling(path, page) if page == 1 else 1 / 0
    monkeypatch.setitem(readers.READERS, "docling", lambda: first_page_only)
    desk.add()
    run = desk.run()["widgets.pdf"]
    assert json.loads(desk.records().steps(run["id"])[3]["counts"])["fallback"] == 1
    monkeypatch.setitem(readers.READERS, "pdfplumber", lambda: first_page_only)
    desk.add("other.pdf", annual_report("Gadgets, Inc."))
    assert desk.run()["other.pdf"]["reason"] == messages.PAGE_UNREADABLE.reason
