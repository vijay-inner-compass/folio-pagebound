"""Tests for adding filings on the page.

Covers FR-067 to FR-070, FR-072, SC-016 and SC-017, and quickstart checks 15 to 17. All files are made up.
"""
import subprocess
import sys
import threading
import time

import pytest
from conftest import annual_report, make_pdf, shown

from folio import cli, messages, paths, settings
from folio.intake import upload
from folio.page import run_process
from folio.records import lock

PDF = "application/pdf"


@pytest.fixture
def made(tmp_path):
    """Give a test the content of a made-up annual report."""
    return make_pdf(tmp_path / "made.pdf", annual_report()).read_bytes()


def save(desk, name, content, limit=50):
    """Save one upload as the page does. Return (the name it was saved under, the problem)."""
    return upload.save(desk.records(), name, content, limit)


def saved():
    """Return the names of everything in the intake folder, also hidden and unfinished files."""
    return sorted(p.name for p in paths.INTAKE.iterdir())


# --- Saving one file ------------------------------------------------------------------------------------------

def test_a_file_that_is_not_a_pdf_is_refused_and_recorded(desk):
    """Catches a text file renamed to .pdf that enters the workflow."""
    name, problem = save(desk, "notes.pdf", b"just words")
    assert name is None and problem == messages.NOT_A_PDF and saved() == []
    refused = desk.records().all("refused_upload")
    assert [(r["original_name"], r["reason"]) for r in refused] == [("notes.pdf", messages.NOT_A_PDF.reason)]


def test_a_file_over_the_limit_is_refused_by_folio_with_the_limit(desk, made):
    """Catches a large file that disappears without a record."""
    exact = made + b" " * (1024 * 1024 - len(made))
    assert save(desk, "fits.pdf", exact, limit=1)[0] == "fits.pdf"
    name, problem = save(desk, "large.pdf", exact + b" ", limit=1)
    assert name is None and "1 MB" in problem.reason and saved() == ["fits.pdf"]
    assert desk.records().all("refused_upload")[0]["original_name"] == "large.pdf"


@pytest.mark.parametrize("given, clean", [
    ("../../windows/evil.pdf", "evil.pdf"), (r"C:\Users\x\evil.pdf", "evil.pdf"), ("a<b>:c?.pdf", "a_b__c_.pdf"),
    ("con.pdf", "_con.pdf"), ("LPT1.2022.pdf", "_LPT1.2022.pdf"), ("report. .pdf", "report.pdf"), ("..", "filing.pdf"),
    (".hidden.pdf", "hidden.pdf"), ("report.part", "report.part.pdf"), ("report", "report.pdf"),
    ("Report.PDF", "Report.pdf"), ("line\nbreak\x00.pdf", "linebreak.pdf"), ("fdp\u202e.pdf", "fdp.pdf"),
    ("", "filing.pdf"), ("Société 2022.pdf", "Société 2022.pdf")])
def test_unsafe_names_are_cleaned(given, clean):
    """Catches a name that leaves the intake folder, that Windows refuses, or that a run would overlook."""
    assert upload.clean(given) == clean


def test_a_very_long_name_is_cut():
    """Catches a name that Windows cannot save."""
    assert len(upload.clean("x" * 400 + ".pdf")) < 130 and upload.clean("x" * 400 + ".pdf").endswith(".pdf")


def test_a_name_already_used_gets_a_number_and_changes_nothing(desk, made):
    """Catches an upload that overwrites an earlier filing. Windows sees no difference in capitals."""
    other = made.replace(b"1,500", b"1,600")
    names = [save(desk, name, content)[0] for name, content in
             (("a.pdf", made), ("a.pdf", other), ("A.pdf", made))]
    assert names == ["a.pdf", "a (2).pdf", "A (3).pdf"]
    assert (paths.INTAKE / "a.pdf").read_bytes() == made and (paths.INTAKE / "a (2).pdf").read_bytes() == other


def test_the_original_name_is_recorded(desk, made):
    """Catches a cleaned name that nobody can connect to the file they uploaded."""
    save(desk, r"C:\in\my?file.pdf", made)
    found = desk.run()["my_file.pdf"]
    assert desk.records().names(found["file_id"]) == [("my_file.pdf", r"C:\in\my?file.pdf")]


def test_a_half_saved_file_is_never_processed_and_leaves_nothing(desk, made, monkeypatch):
    """Catches half a filing that a run picks up, or that stays behind after a full disk."""
    seen = []

    def full(number):
        """Stand in for a disk that is full while the file is being saved."""
        seen.append([p.name for p in upload.files(paths.INTAKE)])
        raise OSError("no space")
    monkeypatch.setattr(upload.os, "fsync", full)
    name, problem = save(desk, "a.pdf", made)
    assert seen == [[]], "a run must not see the file before it is whole"
    assert name is None and problem == messages.NOT_SAVED and saved() == []
    assert desk.records().all("refused_upload")[0]["reason"] == messages.NOT_SAVED.reason


# --- The page -------------------------------------------------------------------------------------------------

def press(at, *files):
    """Choose files on the page, and press Process."""
    if files:
        at.file_uploader[0].set_value([(name, content, PDF) for name, content in files])
    next(b for b in at.button if b.label == "Process").click().run()
    assert not at.exception
    return at


def test_uploading_shows_every_file_with_its_result(page, made):
    """Catches a file that is accepted or refused without a word."""
    at = press(page.show(), ("widgets.pdf", made), ("notes.pdf", b"just words"))
    words = shown(at)
    assert "widgets.pdf: Succeeded." in words and messages.NOT_A_PDF.reason in words and "notes.pdf" in words
    assert saved() == ["widgets.pdf"] and len(page.started) == 1


def test_the_page_and_the_command_give_the_same_result(page, made, capfd):
    """Catches a second pipeline: after the page, the command skips the file and adds nothing."""
    press(page.show(), ("widgets.pdf", made))
    before = dict(page.pinecone.data["trial"])
    capfd.readouterr()
    cli.main(["run"])
    assert "widgets.pdf: Skipped. Already processed with these settings." in capfd.readouterr().out
    assert page.pinecone.data["trial"] == before
    assert "widgets.pdf: Skipped. Already processed with these settings." in shown(page.show())


def test_a_second_start_during_a_run_is_refused(page, made):
    """Catches two runs at once. The file is kept, so that it need not be chosen again."""
    at = page.show()
    with lock.hold(page.records()):
        press(at, ("widgets.pdf", made))
        assert messages.BUSY in shown(at)
    assert page.started == [] and page.records().all("filing_run") == [] and saved() == ["widgets.pdf"]
    assert "widgets.pdf: Succeeded." in shown(press(page.show()))


def test_only_refused_files_start_no_run(page):
    """Catches a run that hides the refusal behind a list of skipped files."""
    page.add()
    press(page.show(), ("notes.pdf", b"just words"))
    assert page.started == []


def test_nothing_chosen_and_nothing_waiting_gives_help(page):
    """Catches a button that seems broken."""
    at = page.show()
    assert "No filings yet" in shown(at)
    assert "Choose one or more PDFs" in shown(press(at)) and page.started == []


def test_a_run_that_cannot_start_says_so(page, made, monkeypatch):
    """Catches a page that waits for ever for a run that never began."""
    def broken(*_, **__):
        """Stand in for a computer that refuses to start the program."""
        raise OSError("made-up secret words")
    monkeypatch.setattr(run_process.subprocess, "Popen", broken)
    words = shown(press(page.show(), ("widgets.pdf", made)))
    assert messages.CANNOT_START.reason in words and "Next: " + messages.CANNOT_START.next in words
    assert "secret" not in words


def test_a_run_that_ends_before_its_first_file_says_so(page, made, monkeypatch):
    """Catches a program that starts and breaks at once, without a record."""
    monkeypatch.setattr(run_process.subprocess, "Popen", lambda *_, **__: type("Dead", (), {"poll": lambda self: 1})())
    assert messages.CANNOT_START.reason in shown(press(page.show(), ("widgets.pdf", made)))


# --- The separate program -------------------------------------------------------------------------------------

def test_the_page_starts_the_same_command_and_keeps_none_of_its_output(page, made):
    """Catches a second pipeline, and screen output that could hold filing text."""
    press(page.show(), ("widgets.pdf", made))
    command, given = page.started[0]
    assert command == [sys.executable, "-m", "folio.cli", "run"] and given["cwd"] == paths.ROOT
    assert given["stdout"] == given["stderr"] == given["stdin"] == subprocess.DEVNULL


def test_the_run_continues_when_the_page_is_closed(desk, tmp_path):
    """Catches a run that dies with the window of the page, halfway through an upload."""
    mark = tmp_path / "finished.txt"
    child = f"import time, pathlib; time.sleep(1.5); pathlib.Path({str(mark)!r}).write_text('yes')"
    code = ("import sys, os; from folio import paths; from folio.page import run_process; from folio.records.store import Records;"
            "import pathlib; paths.LIVE = pathlib.Path(sys.argv[1]);"
            f"run_process.RUN = [sys.executable, '-c', {child!r}];"
            "run_process.Runner().start(Records(paths.LIVE / 'folio.sqlite')); os._exit(0)")
    subprocess.run([sys.executable, "-c", code, str(paths.LIVE)], check=True, timeout=60)
    assert not mark.exists(), "the page must have ended first"
    until = time.monotonic() + 20
    while not mark.exists() and time.monotonic() < until:
        threading.Event().wait(0.1)  # a test desk switches time.sleep off
    assert mark.read_text() == "yes"


def test_looking_whether_a_run_is_in_progress_never_refuses_a_start(desk):
    """Catches a page that asks every second, and so makes a run that is just starting stop with "in progress"."""
    desk.add()
    stop = threading.Event()

    def look():
        """Ask again and again, as several open pages would."""
        records = desk.records()
        while not stop.is_set():
            lock.in_progress(records)
    others = [threading.Thread(target=look) for _ in range(2)]
    for other in others:
        other.start()
    try:
        for _ in range(20):
            with lock.hold(desk.records()):
                assert lock.in_progress(desk.records())
    finally:
        stop.set()
        for other in others:
            other.join()
    assert not lock.in_progress(desk.records())


def test_the_limit_comes_from_the_settings(page, made, monkeypatch):
    """Catches a limit that is written in two places."""
    rules = settings.load()
    rules["limits"]["upload_megabytes"] = 0
    monkeypatch.setattr(settings, "load", lambda path=None: rules)
    assert "0 MB" in shown(press(page.show(), ("widgets.pdf", made)))
