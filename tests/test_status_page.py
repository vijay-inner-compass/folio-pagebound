"""Tests for the Status and flags area of the page.

Covers FR-011, FR-038, FR-054, FR-060, FR-071 and FR-073. All filings are made up.
"""
from conftest import annual_report, docling_document, shown

from folio import cli, messages
from folio.parsing import readers

AREA = "Status and flags"


def folio(capfd, *words):
    """Type a folio command, and return the lines it shows."""
    capfd.readouterr()
    cli.main(list(words))
    return [line.strip() for line in capfd.readouterr().out.replace("\r", "").strip().split("\n")]


def test_an_empty_desk_gives_help(page):
    """Catches an empty page that looks like a fault."""
    assert "No files yet" in shown(page.show(AREA))


def test_every_status_shows_its_word_and_the_words_of_the_command(page, capfd):
    """Catches a status by colour alone, and a page that tells another story than `folio status`."""
    page.add()
    page.run()
    page.add("nameless.pdf", annual_report(registrant=False, company="the writer"))
    (page.paths.INTAKE / "bad.pdf").write_bytes(b"%PDF-1.4")
    page.add("stopped.pdf", annual_report(company="Other Made-up, Inc."))
    page.pinecone.failures, page.pinecone.code = 99, 401
    page.run()
    words = shown(page.show(AREA))
    for line in folio(capfd, "status"):
        assert line in words
    assert all(word in words for word in ("Succeeded", "Failed", "Needs review", "folio confirm"))
    assert "Next: " + messages.SERVICE["key refused"].next in words


def test_a_confirmed_company_shows_who_confirmed_it(page):
    """Catches a name given by a person that nobody can trace."""
    page.add("nameless.pdf", annual_report(registrant=False, company="the writer"))
    page.run()
    cli.main(["confirm", "nameless.pdf", "--company", "made-up report", "--page", "1", "--by", "A. Person"])
    page.run()
    assert "Confirmed by a person: A. Person" in shown(page.show(AREA))


def test_a_run_that_stopped_shows_as_failed(page):
    """Catches a file that is "Processing" for ever on the page."""
    records = page.records()
    records.add_name("abc", "stopped.pdf")
    records.start_run("abc", "v1", "trial")
    records.set_status("abc", "v1", "trial", "processing")
    assert "stopped.pdf: Failed at step 1 of 8" in shown(page.show(AREA))


def doubtful(page, monkeypatch):
    """Process a filing with one doubtful table. Docling puts two amounts in one cell, and pdfplumber does not."""
    def read(path, number):
        """Stand in for Docling."""
        if number == 1:
            return docling_document(("text", "MADE-UP WIDGETS, INC."), ("text", "(Exact name of registrant)"))
        return docling_document(("heading", "RESULTS"), ("table", [["Item", "2022", "2021"]], [["Cash", "1,500 (40)", ""]]))
    monkeypatch.setitem(readers.READERS, "docling", lambda: read)
    page.add()
    return page.run()["widgets.pdf"]


def test_a_flag_is_shown_beside_its_page_with_the_readings(page, monkeypatch):
    """Catches a flag that a reviewer cannot judge, because the page or what was read is missing (FR-011, FR-054)."""
    doubtful(page, monkeypatch)
    at = page.show(AREA)
    words = shown(at)
    flag = page.records().all("flag")[0]
    assert flag["reason"] in words and ">Flag<" in "".join(h.value for h in at.html) and len(at.image) == 1
    table = next(f for f in page.records().all("flag") if f["table_id"])
    at.selectbox(key="flag").select(f"Page {table['page']}, table {table['table_id']}: {table['reason']}").run()
    assert not at.exception and "1,500 (40)" in shown(at) and "docling" in shown(at)


def test_a_rebuilt_table_says_what_was_done(page, monkeypatch):
    """Catches a repair that a reviewer cannot see."""
    doubtful(page, monkeypatch)
    records = page.records()
    flag = next(f for f in records.all("flag") if f["table_id"])
    place = (flag["file_id"], flag["settings_version"], flag["table_id"])
    records.save_reading(*place, {**records.reading(*place), "changed": "2 rows were split into 3"})
    at = page.show(AREA)
    at.selectbox(key="flag").select(f"Page {flag['page']}, table {flag['table_id']}: {flag['reason']}").run()
    assert not at.exception and "Rebuilt by Folio: 2 rows were split into 3" in shown(at)


def test_every_flag_of_the_command_is_on_the_page(page, monkeypatch, capfd):
    """Catches a doubtful table that only the command shows."""
    doubtful(page, monkeypatch)
    at = page.show(AREA)
    on_page = {f"widgets.pdf, {words[0].lower()}{words[1:]}" for words in at.selectbox(key="flag").options}
    assert on_page == set(folio(capfd, "flags"))


def test_both_readings_are_kept_when_the_fallback_ran(desk):
    """Catches a second reading that was made and then thrown away (FR-060)."""
    from folio.chunking.even import as_text
    from folio.workflow import reading
    table = {"type": "table", "title": "Made-up", "parser": "pdfplumber", "columns": [["Item"], ["2022"]], "rows": [["Cash", "(40)"]],
             "other_reading": {"parser": "docling", "columns": [["Item"], ["2022"]], "rows": [["Cash", "40"]], "raw_rows": []}}
    found = reading(table)
    assert found == {"title": "Made-up", "shown": {"parser": "pdfplumber", "text": as_text(table)},
                     "other": {"parser": "docling", "text": "Item | 2022\nCash | 40"}}
    assert reading({**table, "other_reading": None})["other"] is None


def test_no_flags_says_so(page):
    """Catches an empty part that leaves a reviewer in doubt."""
    page.add()
    run = page.run()["widgets.pdf"]
    with page.records().db as db:
        db.execute("DELETE FROM flag WHERE file_id = ?", (run["file_id"],))
    assert "No flags." in shown(page.show(AREA))


def test_the_records_are_the_same_as_in_the_command(page, capfd):
    """Catches runs, model calls or refusals that the page leaves out (FR-038)."""
    page.add()
    page.run()
    page.records().add_refused_upload("notes.txt", messages.NOT_A_PDF.reason)
    words = shown(page.show(AREA))
    for line in folio(capfd, "records"):
        assert line in words
