"""Tests for the commands that Operations uses.

Covers FR-001, FR-005, FR-038, FR-039 and FR-041, and contracts/operations-workflow.md.
"""
import pytest

from folio import cli, messages, paths

KEY = "made-up-secret-key"


def folio(capfd, *words):
    """Type a folio command, and return the lines it shows."""
    capfd.readouterr()
    cli.main(list(words))
    return capfd.readouterr().out.replace("\r", "").strip().split("\n")


def test_a_normal_run_shows_all_8_steps_in_order(desk, capfd):
    """Catches a step that is done without being shown, or a run that looks frozen."""
    desk.add()
    shown = folio(capfd, "run")
    done = [line for line in shown if ": done." in line]
    assert shown[0] == "widgets.pdf"
    assert [line.split(":")[0] for line in done] == [f"Step {n} of 8, {name}" for n, name in enumerate(messages.STEPS, 1)]
    assert "Step 4 of 8, Parse: Page 1 of 2" in shown and shown[-1].startswith("widgets.pdf: Succeeded. ")


def test_what_is_shown_comes_from_the_records(desk, capfd):
    """Catches a command and a page that could tell different stories."""
    desk.add()
    shown, records = folio(capfd, "run"), desk.records()
    run = records.all("filing_run")[0]
    written = messages.lines("widgets.pdf", records.run(run["id"]), records.steps(run["id"]))
    assert [line for line in shown if line in written] == written


def test_a_failed_run_shows_the_step_the_reason_and_what_next_without_the_key(desk, capfd, monkeypatch):
    """Catches a key or a library's words on the screen or in the records, and a failure nobody can act on."""
    monkeypatch.setenv("PINECONE_API_KEY", KEY)

    def broken(**_):
        """Stand in for an upload that fails with the key and filing text in its message."""
        raise ValueError(f"bad request with {KEY} and Sales rose")
    monkeypatch.setattr(desk.pinecone, "upsert", broken)
    desk.add()
    shown = folio(capfd, "run")
    place = next(i for i, line in enumerate(shown) if line.startswith("Failed at step 7 of 8, Upload. 0 of "))
    assert shown[place + 1].startswith("Reason: ") and shown[place + 2].startswith("Next: ")
    everything = "\n".join(shown + folio(capfd, "status") + folio(capfd, "records")) + str(desk.records().all("filing_run"))
    everything += paths.LIBRARY_LOG.read_text(encoding="utf-8")
    assert KEY not in everything and "Sales rose" not in everything and "bad request" not in everything


def test_status_flags_and_records_are_readable_without_an_engineer(desk, capfd):
    """Catches a record that exists but that Operations cannot see."""
    from conftest import annual_report
    desk.add(pages=annual_report(blank=1))
    (paths.INTAKE / "bad.pdf").write_bytes(b"%PDF-1.4")
    folio(capfd, "run")
    status = folio(capfd, "status")
    assert any("widgets.pdf" in line and "Succeeded" in line for line in status)
    assert any("bad.pdf" in line and "Needs review" in line and messages.DAMAGED.reason in line for line in status)
    assert any("widgets.pdf" in line and "page 3" in line and "page without text" in line for line in folio(capfd, "flags"))
    records = "\n".join(folio(capfd, "records"))
    assert all(word in records for word in ("Runs", "AI model calls", "llama-text-embed-v2", "Uploads", "confirmed"))


def test_empty_folders_give_a_helpful_message(desk, capfd):
    """Catches an empty screen that looks like a fault."""
    assert "intake folder is empty" in folio(capfd, "run")[0]
    for command in ("status", "flags", "records"):
        assert folio(capfd, command)[0].startswith("No ")


def test_an_unknown_command_explains_itself(desk, capfd):
    """Catches a code trace in place of help."""
    with pytest.raises(SystemExit):
        cli.main(["rnu"])
    assert "run" in capfd.readouterr().err


def test_the_page_shows_the_same_messages_as_the_command(page, capfd):
    """Catches a page with a second wording, or a file that the page leaves out (SC-016)."""
    from conftest import annual_report, shown
    page.add()
    page.add("unknown.pdf", annual_report(registrant=False, company="the writer"))
    (paths.INTAKE / "bad.pdf").write_bytes(b"%PDF-1.4")
    command = folio(capfd, "run")
    words, records = shown(page.show()), page.records()
    for run in records.all("filing_run"):
        name = records.names(run["file_id"])[-1][0]
        given = (name, records.run(run["id"]), records.steps(run["id"]))
        for line in [*messages.lines(*given), messages.summary(*given)]:
            assert line in command and line in words


def test_two_names_for_one_file_are_both_shown(page, capfd):
    """Catches a copy that is shown under the name of the other file."""
    from conftest import shown
    page.add("a.pdf")
    page.add("b.pdf")
    folio(capfd, "run")
    words = shown(page.show())
    assert "a.pdf: Succeeded." in words and "b.pdf: Skipped." in words


def test_a_file_in_work_shows_its_progress_and_the_others_wait(page):
    """Catches a page that looks frozen, or that hides what is still to come."""
    from conftest import shown

    from folio.records import lock
    page.add("later.pdf")
    records = page.records()
    with lock.hold(records):
        records.add_name("abc", "busy.pdf")
        run = records.start_run("abc", "v1", "trial", "busy.pdf", records.new_batch())
        records.start_step(run, 4, "Parse")
        records.set_progress(run, 4, 40, 84)
        words = shown(page.show())
    assert "Step 4 of 8, Parse: Page 40 of 84" in words and "Processing" in words
    assert "later.pdf" in words and "Waiting" in words


def test_an_experiment_is_not_shown_as_an_added_filing(page):
    """Catches experiment uploads that look like the work of Operations."""
    from conftest import shown
    records = page.records()
    records.add_name("abc", "supplied.pdf")
    run = records.start_run("abc", "v1", "E1", "supplied.pdf", records.new_batch())
    records.start_step(run, 1, "Identify")
    records.finish_run(run, "failed", "made-up reason", 1)
    assert "supplied.pdf" not in shown(page.show())
