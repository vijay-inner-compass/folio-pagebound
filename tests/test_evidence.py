"""Tests for the form and check of the marked evidence.

Covers FR-030, FR-056 and rule IX: the check must never print evidence, because its output may be shared. The
questions and figures are made up.
"""
from pathlib import Path

import pytest

from folio import paths
from folio.evaluation import evidence

EXAMPLE = Path(__file__).parent / "fixtures" / "evidence_example.toml"


@pytest.fixture
def filings(pdf, tmp_path):
    """A folder with the made-up filing that the example refers to."""
    pdf("made-up.pdf", [["Cover"], ["Made-up results, Consolidated", "(in thousands)", "2022 2021", "Net loss (1,234) (56)"]])
    return tmp_path


def check(tmp_path, filings, **changes):
    """Check the example after replacing some of its text. Returns the report."""
    words = EXAMPLE.read_text(encoding="utf-8")
    for old, new in changes.values():
        assert words.count(old) == 1
        words = words.replace(old, new)
    path = tmp_path / "evidence.toml"
    path.write_text(words, encoding="utf-8")
    return evidence.check(path, filings)


def test_correct_evidence_passes(tmp_path, filings):
    """Catches a check that reports problems where there are none."""
    assert check(tmp_path, filings) == {"marked": 1, "ready": 1, "quick_check": 1, "problems": []}


def test_text_on_the_wrong_page_is_reported(tmp_path, filings):
    """Catches a wrong page, which would score every correct result as a miss."""
    report = check(tmp_path, filings, page=("pages = [2]", "pages = [1]"))
    assert "EXAMPLE-1, evidence 1: not found on the named pages: text, period, unit, scope, context" in report["problems"]


def test_a_lost_bracket_is_reported(tmp_path, filings):
    """Catches a loss marked as a profit."""
    report = check(tmp_path, filings, text=("Net loss (1,234) (56)", "Net loss 1,234 (56)"))
    assert report["ready"] == 0
    assert any("not found on the named pages: text" in p for p in report["problems"])
    assert any("not inside the marked text: values" in p for p in report["problems"])


def test_a_missing_field_is_named(tmp_path, filings):
    """Catches evidence that cannot be scored, because its period or unit was forgotten."""
    report = check(tmp_path, filings, period=('period = "2022"', 'period = ""'), unit=('unit = "in thousands"', ""))
    assert report["problems"] == ["EXAMPLE-1, evidence 1: missing: period, unit"]


def test_not_stated_is_a_complete_answer(tmp_path, filings):
    """Catches a person forced to invent a scope or unit that the filing does not give."""
    report = check(tmp_path, filings, scope=('"Consolidated"', '"not stated"'), unit=('"in thousands"', '"not stated"'))
    assert report["problems"] == []


def test_a_wrong_page_number_or_file_name_is_reported(tmp_path, filings):
    """Catches a check that stops with a code trace at the first typing mistake."""
    assert check(tmp_path, filings, page=("pages = [2]", "pages = [9]"))["problems"] == [
        "EXAMPLE-1, evidence 1: no such page: pages"]
    assert check(tmp_path, filings, file=('"made-up.pdf"', '"other.pdf"'))["problems"] == [
        "EXAMPLE-1, evidence 1: no such file: file"]


def test_no_evidence_is_ever_printed(tmp_path, filings, capsys):
    """Catches golden figures in output that may be copied into a chat or a report."""
    for changes in ({"text": ("Net loss (1,234) (56)", "Net loss 9,876")}, {"page": ("pages = [2]", "pages = [1]")},
                    {"broken": ("quick_check = true", "quick_check = (1,234) Net loss")}):
        evidence.show(check(tmp_path, filings, **changes))
        printed = capsys.readouterr().out
        assert printed and not any(secret in printed for secret in ("1,234", "9,876", "Net loss", "Made-up", "made-up.pdf"))


def test_the_blank_form_has_25_questions_and_never_replaces_marked_evidence(tmp_path, monkeypatch):
    """Catches a second run of the command that wipes an evening of work."""
    monkeypatch.setattr(paths, "EVIDENCE_FILE", tmp_path / "evidence" / "evidence.toml")
    evidence.make_form()
    assert evidence.check(paths.EVIDENCE_FILE, tmp_path) == {"marked": 0, "ready": 0, "quick_check": 0, "problems": []}
    assert paths.EVIDENCE_FILE.read_text(encoding="utf-8").count("\n[[questions]]") == 25
    paths.EVIDENCE_FILE.write_text("# my work", encoding="utf-8")
    with pytest.raises(SystemExit):
        evidence.make_form()
    assert paths.EVIDENCE_FILE.read_text(encoding="utf-8") == "# my work"
