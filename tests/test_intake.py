"""Tests for checking and sorting a filing before it is read.

Covers FR-002 to FR-004, and plan section 1. A filing that Folio cannot handle goes to a person, with the reason.
"""
import pytest
from conftest import annual_report, make_pdf

from folio import messages, settings
from folio.intake import check, sort
from folio.records.store import NO_TEXT

QUARTERLY = ["Quarterly report for the quarterly period ended March 31, 2022 of the company",
             "The results for the three months ended March 31, 2022 and for the three months ended March 31, 2021",
             "are in the table, with the cash at the end of the three months ended March 31, 2022."]


def reason(call, *args):
    """Return why a call sends a filing to review."""
    with pytest.raises(messages.NeedsReview) as sent:
        call(*args)
    return sent.value.problem


def test_a_damaged_pdf_goes_to_review(tmp_path):
    """Catches a damaged file that stops the run, or one that looks processed."""
    path = tmp_path / "bad.pdf"
    path.write_bytes(b"%PDF-1.4 and then nothing useful")
    assert reason(check.check, path) == messages.DAMAGED


def test_a_password_goes_to_review_with_its_own_reason(tmp_path):
    """Catches a locked file called damaged, so that nobody looks for the password."""
    path = make_pdf(tmp_path / "locked.pdf", [["Private"]])
    lock = (b"/Root 1 0 R /ID [<00><00>] /Encrypt << /Filter /Standard /V 1 /R 2 /P -4 /O <" + b"41" * 32
            + b"> /U <" + b"42" * 32 + b"> >>")
    path.write_bytes(path.read_bytes().replace(b"/Root 1 0 R", lock))
    assert reason(check.check, path) == messages.LOCKED


def test_mostly_scanned_goes_to_review_and_half_does_not(tmp_path):
    """Catches a scan that is processed as an almost empty filing, and the limit moved by one page."""
    text = ["Some words on this page of the filing"]
    assert reason(check.check, make_pdf(tmp_path / "scan.pdf", [text, [], []])) == messages.MOSTLY_SCANNED
    found = check.check(make_pdf(tmp_path / "half.pdf", [text, []]))
    assert found["pages"] == 2 and found["blank"] == [2]


def test_a_partly_scanned_filing_is_processed_and_its_blank_pages_are_flagged(desk):
    """Catches pages that were never read, with nobody told."""
    desk.add(pages=annual_report(blank=1))
    assert desk.run()["widgets.pdf"]["result"] == "succeeded"
    assert [(f["page"], f["reason"]) for f in desk.records().all("flag") if f["reason"] == NO_TEXT] == [(3, NO_TEXT)]


def test_types_are_found_from_the_content():
    """Catches a filing read with the settings of another type."""
    rules = settings.load()
    annual = ["\n".join(page) for page in annual_report()]
    assert sort.sort(annual, rules) == "annual report"
    assert sort.sort(["\n".join(QUARTERLY)], rules) == "quarterly report"
    later = annual + ["Our quarterly report for the quarterly period ended March 31, 2022 is on our website."]
    assert sort.sort(annual + ["."] * 3 + later[-1:], rules) == "annual report"  # only named, far from the cover


def test_an_unknown_type_goes_to_review():
    """Catches the nearest type chosen for a document that is not a filing."""
    words = ["The menu of the day is on the wall and it has a soup for all of us to eat at the table in the sun."]
    assert reason(sort.sort, words, settings.load()) == messages.UNKNOWN_TYPE


def test_two_types_that_both_match_go_to_review():
    """Catches the first of two matching types chosen without a reason."""
    rules = settings.load()
    rules["filing_types"]["quarterly report"]["recognition"] = rules["filing_types"]["annual report"]["recognition"]
    assert reason(sort.sort, ["\n".join(p) for p in annual_report()], rules) == messages.UNKNOWN_TYPE


def test_another_language_goes_to_review():
    """Catches a filing that the English rules would read wrongly."""
    words = ["Der Umsatz ist im Jahr gestiegen und die Kosten sind gesunken, weil wir weniger Waren gekauft haben."] * 5
    assert reason(sort.sort, words, settings.load()) == messages.NOT_ENGLISH


def test_without_a_company_nothing_is_embedded_or_uploaded(desk):
    """Catches passages that nobody can trace to a company, or tokens spent on them."""
    desk.add(pages=annual_report(registrant=False))
    run = desk.run()["widgets.pdf"]
    assert run["result"] == "needs review" and run["reason"] == messages.NO_COMPANY.reason
    assert desk.pinecone.embedded == [] and desk.pinecone.data == {} and desk.records().all("upload") == []
