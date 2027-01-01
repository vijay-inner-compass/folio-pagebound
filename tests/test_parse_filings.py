"""Tests for reading all the supplied filings in one go.

Covers FR-027, FR-035 and rule IX. The PDFs are made up and the parser is a stand-in.
"""
import json

import pytest

from folio import paths
from folio.evaluation import parse_filings
from folio.records.store import Records


@pytest.fixture
def folders(pdf, tmp_path, monkeypatch):
    """Two made-up filings in temporary folders that stand in for the real ones."""
    for name, folder in (("FILINGS", "filings"), ("PARSED", "artifacts/parsed"), ("ARTIFACTS", "artifacts")):
        monkeypatch.setattr(paths, name, tmp_path / folder)
    monkeypatch.setattr(paths, "DEVELOPMENT_RECORDS", tmp_path / "artifacts" / "development.sqlite")
    (tmp_path / "filings").mkdir()
    for name in ("one", "two"):
        pdf(f"filings/{name}.pdf", [[name], ["Page two"]])
    return tmp_path


def test_every_filing_is_read_and_its_time_is_recorded(folders):
    """Catches a filing that is left out, or model calls kept in the private record file."""
    parse_filings.run("docling", reader=lambda path, page: {"page": page}, say=lambda text: None)
    times = json.loads((paths.ARTIFACTS / "parse-times-docling.json").read_text(encoding="utf-8"))
    assert {name: t["pages"] for name, t in times.items()} == {"one.pdf": 2, "two.pdf": 2}
    assert len(Records(paths.DEVELOPMENT_RECORDS).all("model_call")) == 8  # two models on four pages


def test_a_second_run_keeps_the_first_time(folders):
    """Catches a rerun that reads nothing and then reports that parsing took no time."""
    def reader(path, page):
        """Stand in for a parser."""
        return {"page": page}
    parse_filings.run("docling", reader=reader, say=lambda text: None)
    file = paths.ARTIFACTS / "parse-times-docling.json"
    saved = json.loads(file.read_text(encoding="utf-8"))
    saved["one.pdf"]["seconds"] = 99.0
    file.write_text(json.dumps(saved), encoding="utf-8")
    parse_filings.run("docling", reader=reader, say=lambda text: None)
    assert json.loads(file.read_text(encoding="utf-8"))["one.pdf"]["seconds"] == 99.0
