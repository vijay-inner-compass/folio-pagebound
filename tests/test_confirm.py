"""Tests for a company that a person confirms.

Covers FR-073 and SC-018, and "Confirming a company" in contracts/operations-workflow.md. All filings are made up.
Results and the trace (T043 to T049) and `folio experiment` (T064) are not built yet, so the stored passages and the
records that they will show are tested here.
"""
import pytest
from conftest import annual_report

from folio import cli, messages, paths, settings
from folio.intake import sort
from folio.labels import facts

NAME, PERSON, FILE = "Made-up Widgets, Inc.", "A. Person", "extract.pdf"


@pytest.fixture
def folio(desk, capfd):
    """Give a test a desk with one filing without a company, already run once, and a way to type commands."""
    desk.add(FILE, annual_report(registrant=False))
    desk.run()

    def typed(*words):
        """Type a command, and return (what it shows, whether it was refused)."""
        capfd.readouterr()
        refused = False
        try:
            cli.main(list(words))
        except SystemExit as stop:
            refused = bool(stop.code)
        return capfd.readouterr().out.replace("\r", "").strip(), refused
    desk.type = typed
    desk.confirm = lambda name=NAME, page="2", by=PERSON, file=FILE: typed(
        "confirm", file, *(["--company", name] if name else []), *(["--page", page] if page else []),
        *(["--by", by] if by else []))
    return desk


def confirmations(desk):
    """Return every confirmation that was ever recorded."""
    return desk.records().all("company_confirmation")


def refused(desk, words, **given):
    """Check that a confirmation is refused with these words, and changes nothing."""
    before = confirmations(desk), desk.records().all("state")
    shown, stopped = desk.confirm(**given)
    assert stopped and words in shown, shown
    assert (confirmations(desk), desk.records().all("state")) == before


# --- Accepted ---------------------------------------------------------------

def test_a_name_on_the_page_is_recorded_as_printed(folio):
    """Catches a name kept as typed, or a record that does not say who, when and on which page."""
    shown, stopped = folio.confirm("MADE-UP  widgets, inc.")
    assert not stopped and shown.split("\n") == [
        "Recorded: Made-up Widgets, Inc., page 2. Confirmed by A. Person.", "Next: folio run"]
    record = confirmations(folio)[0]
    assert (record["company"], record["page"], record["confirmed_by"]) == (NAME, 2, PERSON) and record["time"]
    assert folio.pinecone.embedded == [] and folio.pinecone.data == {}  # nothing happens before the next run


def test_the_next_run_succeeds_and_says_who_confirmed(folio):
    """Catches a confirmed filing that stays in review, or a name shown as if Folio had found it."""
    folio.confirm()
    run, records = folio.run()[FILE], folio.records()
    upload = records.all("upload")[0]
    assert run["result"] == "succeeded" and upload["sent"] == upload["confirmed"] > 0
    kept = records.passages(run["file_id"], run["settings_version"])
    assert {(p["company"], p["company_source"]) for p in kept} == {(NAME, "Confirmed by a person")}
    assert all(f"Company: {NAME}" in p["embedded_text"] for p in kept)
    assert records.all("filing")[0]["company"] is None  # Folio itself found none
    for command in ("status", "records"):
        shown = folio.type(command)[0]
        assert all(word in shown for word in ("Confirmed by a person", PERSON, "page 2"))


def test_a_company_that_folio_found_says_so(folio):
    """Catches a source that is always the same."""
    folio.add("found.pdf")
    run = folio.run()["found.pdf"]
    assert {p["company_source"] for p in folio.records().passages(run["file_id"], run["settings_version"])} == {
        "Found by Folio"}


def test_it_holds_under_a_new_name_and_with_new_settings(folio):
    """Catches a person asked again for the same content."""
    folio.confirm()
    (paths.INTAKE / FILE).rename(paths.INTAKE / "renamed.pdf")
    assert folio.run()["renamed.pdf"]["result"] == "succeeded"
    rules = settings.load()
    rules["default"]["chunking"]["size"] = 400
    assert folio.run(rules)["renamed.pdf"]["result"] == "succeeded"


def test_a_correction_counts_and_the_earlier_one_is_kept(folio):
    """Catches a mistake that cannot be corrected, or that disappears from the records."""
    folio.confirm("Widgets, Inc.", by="B. Person")
    folio.confirm()
    assert [c["company"] for c in confirmations(folio)] == ["Widgets, Inc.", NAME]
    assert folio.confirm()[0].startswith("Already recorded") and len(confirmations(folio)) == 2
    run = folio.run()[FILE]
    assert folio.records().passages(run["file_id"], run["settings_version"])[0]["company"] == NAME


def test_a_supplied_filing_can_be_named_too(folio):
    """Catches a supplied filing that must first be copied to the intake folder."""
    (paths.INTAKE / FILE).rename(paths.FILINGS / FILE)
    assert not folio.confirm()[1]


# --- Refused ------------------------------------------------------------------

@pytest.mark.parametrize("given, words", [
    ({"name": "Gadgets, Inc."}, "This name is not printed on page 2"),
    ({"name": "Made-up Widgets Inc."}, "This name is not printed on page 2"),  # the comma is missing
    ({"name": "idgets, Inc."}, "This name is not printed on page 2"),          # part of a longer word
    ({"name": "up Widgets, Inc."}, "This name is not printed on page 2"),      # part of "Made-up"
    ({"page": "3"}, "The file has 2 pages"), ({"page": "0"}, "The file has 2 pages"),
    ({"page": "two"}, "The page must be a number"),
    ({"name": None}, "--company"), ({"page": None}, "--page"), ({"by": None}, "--by"), ({"by": " "}, "--by"),
    ({"name": "."}, "--company"), ({"file": "other.pdf"}, "There is no file other.pdf"),
])
def test_what_is_wrong_is_refused_and_changes_nothing(folio, given, words):
    """Catches a wrong name accepted, or a refusal that leaves a record."""
    refused(folio, words, **given)


def test_a_page_without_text_is_refused(folio):
    """Catches a name accepted because it could not be checked."""
    folio.add(FILE, annual_report(registrant=False, blank=1))
    folio.run()
    refused(folio, "Page 3 has no text, so the name cannot be checked", page="3")


def test_a_company_that_folio_found_is_not_replaced(folio):
    """Catches a person who overrules the filing."""
    folio.add("found.pdf")
    folio.run()
    refused(folio, "Folio found the company in this filing", file="found.pdf")


def test_another_reason_for_review_is_not_changed(folio):
    """Catches a confirmation used to push any filing through."""
    (paths.INTAKE / "bad.pdf").write_bytes(b"%PDF-1.4")
    folio.run()
    refused(folio, messages.DAMAGED.reason, file="bad.pdf")


def test_a_filing_that_was_not_checked_is_refused(folio):
    """Catches a name given before Folio looked for it."""
    folio.add("new.pdf", annual_report("Gadgets, Inc.", registrant=False))
    refused(folio, "Run folio run first", file="new.pdf")


def test_a_filing_that_was_uploaded_is_refused(folio):
    """Catches stored passages with another company than the records."""
    folio.confirm()
    folio.run()
    refused(folio, "Ask Engineering to remove the filing first", name="Widgets, Inc.")
    folio.run()  # a skipped run must not change that
    refused(folio, "Ask Engineering to remove the filing first", name="Widgets, Inc.")


# --- What a confirmation must not do ---------------------------------------------

def test_without_a_confirmation_nothing_leaves_this_computer(folio):
    """Catches a second run that lets the filing through."""
    assert folio.run()[FILE]["result"] == "needs review"
    assert folio.pinecone.embedded == [] and folio.pinecone.data == {} and folio.records().all("upload") == []


def test_another_file_of_the_same_company_still_needs_review(folio):
    """Catches a confirmation that spreads to files nobody checked."""
    folio.confirm()
    folio.add("second.pdf", [*annual_report(registrant=False), ["One more page with other words on it"]])
    assert folio.run()["second.pdf"]["result"] == "needs review"


def test_the_rule_for_finding_a_company_does_not_learn(folio):
    """Catches a confirmed name that changes what Folio finds by itself."""
    blocks = [{"text": "MADE-UP REPORT", "type": "heading", "page": 1},
              {"text": f"The results of {NAME}", "type": "paragraph", "page": 2}]
    before = facts.find_company(blocks)
    folio.confirm()
    folio.run()
    assert facts.find_company(blocks) == before and before[0] is None


def test_another_reason_for_review_still_counts_after_a_confirmation(folio, monkeypatch):
    """Catches a confirmation that switches off the other checks."""
    folio.confirm()

    def unknown(*_):
        """Stand in for a filing that no longer matches one type."""
        raise messages.NeedsReview(messages.UNKNOWN_TYPE)
    monkeypatch.setattr(sort, "sort", unknown)
    assert folio.run()[FILE]["reason"] == messages.UNKNOWN_TYPE.reason and folio.pinecone.data == {}


@pytest.mark.parametrize("found, result", [("Gadgets, Inc.", "needs review"), ("MADE-UP WIDGETS INC", "succeeded")])
def test_what_folio_finds_later_is_compared(folio, monkeypatch, found, result):
    """Catches a person's name kept quietly when the filing names another company."""
    folio.confirm()
    monkeypatch.setattr(facts, "find_company", lambda blocks: (found, "registrant line"))
    run = folio.run()[FILE]
    assert run["result"] == result
    if result == "needs review":
        assert run["reason"] == messages.DIFFERENT_COMPANY.reason and folio.pinecone.data == {}
    else:
        kept = folio.records().passages(run["file_id"], run["settings_version"])
        assert (kept[0]["company"], kept[0]["company_source"]) == (found, "Found by Folio")


def test_after_a_removal_it_no_longer_counts(folio):
    """Catches a removed filing that comes back with an old decision."""
    folio.confirm()
    run = folio.run()[FILE]
    folio.records().add_removal(run["file_id"], "A. Person")
    assert folio.records().confirmation(run["file_id"]) is None and len(confirmations(folio)) == 1
    rules = settings.load()
    rules["default"]["chunking"]["size"] = 400
    assert folio.run(rules)[FILE]["reason"] == messages.NO_COMPANY.reason


def test_the_name_of_the_person_stays_out_of_embedded_text_and_logs(folio):
    """Catches a person's name sent to an outside service."""
    folio.confirm()
    folio.type("run")
    assert folio.pinecone.embedded and PERSON not in str(folio.pinecone.embedded) + str(folio.pinecone.data)
    assert PERSON not in paths.LIBRARY_LOG.read_text(encoding="utf-8")
