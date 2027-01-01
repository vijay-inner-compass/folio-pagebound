"""Tests for reading and saving pages.

Covers FR-035, FR-060 and rule IX: pages of a filing added later must not reach a folder that assistants may read.
"""
import json

import pytest

from folio import paths
from folio.parsing import readers
from folio.parsing.page_text import file_id
from folio.records.store import Records


@pytest.fixture
def setup(pdf, tmp_path, monkeypatch):
    """One supplied filing, a record file, and temporary folders in place of the real ones."""
    monkeypatch.setattr(paths, "FILINGS", tmp_path / "filings")
    monkeypatch.setattr(paths, "PARSED", tmp_path / "artifacts" / "parsed")
    (tmp_path / "filings").mkdir()
    path = pdf("filings/supplied.pdf", [["One"], ["Two"]])
    return path, Records(tmp_path / "records.sqlite"), tmp_path


def fake(calls, fail_on=None):
    """Return a reader that remembers the pages it read and can fail on one of them."""
    def read(path, page):
        """Remember the page, then return it or fail."""
        calls.append(page)
        if page == fail_on:
            raise RuntimeError("bad page")
        return {"page": page}
    return read


def test_a_page_is_saved_once_and_a_stopped_run_continues(setup):
    """Catches a stopped run that starts again from page 1, or leaves half a file."""
    path, records, _ = setup
    calls = []
    with pytest.raises(readers.ParserFailed) as stopped:
        readers.save_pages(path, "docling", paths.PARSED, records, reader=fake(calls, fail_on=2), stop_on_error=True)
    assert "page 2" in str(stopped.value)
    result = readers.save_pages(path, "docling", paths.PARSED, records, reader=fake(calls))
    assert calls == [1, 2, 2] and result["failed"] == []
    assert readers.load(path, "docling", 2, paths.PARSED) == {"page": 2}
    assert not list(paths.PARSED.rglob("*.part"))


def test_one_bad_page_is_reported_and_the_rest_are_read(setup):
    """Catches one bad page that stops the filing, or is skipped without being reported."""
    path, records, _ = setup
    result = readers.save_pages(path, "docling", paths.PARSED, records, reader=fake([], fail_on=1))
    assert result["failed"] == [1] and result["saved"] == 1
    assert readers.load(path, "docling", 1, paths.PARSED) is None


def test_only_supplied_filings_may_be_saved_where_assistants_can_read(setup, pdf):
    """Catches a client file copied to a folder that assistants may read."""
    _, records, folder = setup
    later = pdf("added later.pdf", [["Private"]])
    with pytest.raises(PermissionError):
        readers.save_pages(later, "docling", paths.PARSED, records, reader=fake([]))
    readers.save_pages(later, "docling", folder / "live", records, reader=fake([]))
    assert (folder / "live" / file_id(later) / "docling" / "p0001.json").exists()


def test_each_docling_page_records_both_models_without_tokens(setup):
    """Catches AI models used without a record, or a token count that was made up."""
    path, records, _ = setup
    readers.save_pages(path, "docling", paths.PARSED, records, reader=fake([], fail_on=2))
    calls = records.all("model_call")
    assert len(calls) == 4 and {c["tokens"] for c in calls} == {"not applicable"}
    assert {c["model"] for c in calls} == set(readers.DOCLING_MODELS)
    assert sorted(c["success"] for c in calls) == [0, 0, 1, 1]


def test_pdfplumber_is_not_a_model_and_is_not_recorded_as_one(setup):
    """Catches records of AI use where none took place, and missing word positions."""
    path, records, _ = setup
    readers.save_pages(path, "pdfplumber", paths.PARSED, records)
    assert records.all("model_call") == []
    saved = readers.load(path, "pdfplumber", 2, paths.PARSED)
    assert saved["text"].strip() == "Two" and saved["words"][0]["text"] == "Two" and saved["lines"]
    json.dumps(saved)


def test_docling_runs_without_ocr():
    """Catches OCR switched on without approval, and cell text guessed by a model instead of read from the PDF."""
    options = readers.docling_options()
    assert options.do_ocr is False
    assert options.table_structure_options.do_cell_matching is True  # cell text comes from the PDF
