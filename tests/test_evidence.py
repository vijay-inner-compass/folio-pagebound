"""Tests for the form and check of the marked evidence.

Covers FR-030, FR-056 and rule IX: the check must never print evidence, because its output may be shared. Also covers
the suggestions from the golden dataset (T093). The questions, figures and the CSV are made up.
"""
import csv
import tomllib
from pathlib import Path

import pytest

from folio import paths
from folio.evaluation import evidence

EXAMPLE = Path(__file__).parent / "fixtures" / "evidence_example.toml"


@pytest.fixture
def filings(pdf, tmp_path):
    """A folder with the made-up filing that the example refers to."""
    pdf("made-up.pdf", [["Cover"], ["Made-up Results, Consolidated", "(in thousands)", "2022 2021", "Net loss (1,234) (56)"]])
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
    assert check(tmp_path, filings) == {"marked": 1, "ready": 1, "quick_check": 1, "unchecked": [], "problems": []}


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
    assert evidence.check(paths.EVIDENCE_FILE, tmp_path) == {"marked": 0, "ready": 0, "quick_check": 0, "unchecked": [], "problems": []}
    assert paths.EVIDENCE_FILE.read_text(encoding="utf-8").count("\n[[questions]]") == 25
    paths.EVIDENCE_FILE.write_text("# my work", encoding="utf-8")
    with pytest.raises(SystemExit):
        evidence.make_form()
    assert paths.EVIDENCE_FILE.read_text(encoding="utf-8") == "# my work"


@pytest.mark.parametrize("text, value, expected", [
    ("Cash 1,500 1,400", "1,500", True), ("Cash 1,500 1,400", "1,400", True),  # columns side by side
    ("Cash $ 1,500", "$1,500", True), ("Up 5.6 %", "5.6%", True), ("Loss ( 1,234 )", "(1,234)", True),
    ("Loss (1,234)", "1,234", False), ("Loss ($1,234)", "1,234", False), ("Loss -1,234", "1,234", False),
    ("Cash 1,234", "(1,234)", False), ("Cash 11,500", "1,500", False), ("Cash 1,500,000", "1,500", False),
    ("Cash 12 3", "123", False), ("Cash 1,500.", "1,500", True), ("Cash 1,500.5", "1,500", False)])
def test_a_value_is_found_only_as_printed(text, value, expected):
    """Catches a correct figure refused because of the column beside it, and a figure accepted without its sign."""
    assert evidence.holds(text, value) is expected


# --- Suggestions from the golden dataset (T093) ---------------------------------------------------------------

HEADINGS = ["question_id", "source_document", "source_page", "ground_truth_context", "answerable"]
GOOD = ["Q-1", "made-up.pdf", "2", "The net loss was (1,234) in 2022."]


@pytest.fixture
def prefill(filings, tmp_path, monkeypatch, capsys):
    """Give a test a command: prefill(row, ...) writes a made-up CSV, runs the real command and returns what it prints.

    A row without the last column is answerable. So that a test needs only its own rows, as many rows are expected as it
    gives. The tests of the real number, 25, pass expected=25.
    """
    monkeypatch.setattr(paths, "GOLDEN", tmp_path / "golden")
    monkeypatch.setattr(paths, "FILINGS", filings)
    monkeypatch.setattr(paths, "EVIDENCE_FILE", tmp_path / "evidence" / "evidence.toml")
    paths.GOLDEN.mkdir()

    def run(*rows, headings=HEADINGS, words=("prefill",), expected=None):
        """Type the command after writing these rows."""
        rows = [row if len(row) == len(HEADINGS) else [*row, "TRUE"] for row in rows]
        monkeypatch.setattr(evidence, "QUESTIONS", expected or sum(row[-1].lower() == "true" for row in rows))
        with open(paths.GOLDEN / "made-up.csv", "w", encoding="utf-8-sig", newline="") as file:
            csv.writer(file).writerows([headings, *rows])
        capsys.readouterr()
        evidence.main(list(words))
        return capsys.readouterr().out
    return run


def form():
    """Return the questions in the form, by ID."""
    return {q["id"]: q for q in tomllib.loads(paths.EVIDENCE_FILE.read_text(encoding="utf-8"))["questions"] if q["id"]}


def test_prefill_suggests_lines_from_the_named_page_and_checks_nothing(prefill):
    """Catches a suggestion that counts as a person's work, or a line that is not as printed."""
    prefill(GOOD)
    question = form()["Q-1"]
    piece, = question["evidence"]
    assert question["checked"] is False and question["quick_check"] is False
    assert (piece["file"], piece["pages"]) == ("made-up.pdf", [2])
    assert "Net loss (1,234) (56)" in piece["text"].splitlines() and "Cover" not in piece["text"]
    assert (piece["values"], piece["period"], piece["unit"], piece["scope"], piece["context"]) == (
        ["(1,234)"], "2022", "in thousands", "Consolidated", [])


def test_a_suggestion_counts_only_after_a_person_changes_it(prefill):
    """Catches unchecked suggestions that let scoring start."""
    prefill(GOOD)
    report = evidence.check(paths.EVIDENCE_FILE, paths.FILINGS)
    assert (report["marked"], report["ready"], report["unchecked"], report["problems"]) == (0, 0, ["Q-1"], [])
    words = paths.EVIDENCE_FILE.read_text(encoding="utf-8")
    assert words.count("\nchecked = false\n") == 1
    paths.EVIDENCE_FILE.write_text(words.replace("\nchecked = false\n", "\nchecked = true\n"), encoding="utf-8")
    report = evidence.check(paths.EVIDENCE_FILE, paths.FILINGS)
    assert (report["marked"], report["ready"], report["unchecked"], report["problems"]) == (1, 1, [], [])


@pytest.mark.parametrize("line", ["", "checked = false", 'checked = "true"'])
def test_only_a_plain_true_counts_as_checked(tmp_path, filings, line):
    """Catches a question without the line, or with a typing mistake, that counts as marked."""
    report = check(tmp_path, filings, checked=("\nchecked = true\n", f"\n{line}\n"))
    assert (report["marked"], report["ready"], report["quick_check"], report["unchecked"]) == (0, 0, 0, ["EXAMPLE-1"])


@pytest.mark.parametrize("row", [
    ["Q-2", "made-up.pdf", "2", "Zebras sleep standing"],            # nothing on the page is like it
    ["Q-2", "made-up.pdf", "2", "1,234"],                            # the page has (1,234), which is not the same
    ["Q-2", "made-up.pdf", "9", "Net loss (1,234)"],                 # no such page
    ["Q-2", "made-up.pdf", "see the notes", "Net loss (1,234)"],     # no page number
    ["Q-2", "other.pdf", "2", "Net loss (1,234)"],                   # no such file
    ["Q-2", "../filings/made-up.pdf", "2", "Net loss (1,234)"]])     # not a plain file name
def test_when_nothing_is_found_it_says_look_by_hand(prefill, row):
    """Catches a guess where the page gives nothing, or a question that is silently left out."""
    shown = prefill(row)
    assert "  Q-2: " in shown and "text, values" in shown and "# look by hand" in paths.EVIDENCE_FILE.read_text(encoding="utf-8")
    assert form()["Q-2"]["evidence"][0]["text"].strip() == "" and form()["Q-2"]["checked"] is False


def test_prefill_never_changes_what_is_already_in_the_form(prefill):
    """Catches a second run that wipes, doubles or edits an evening of work."""
    evidence.make_form()
    mine = EXAMPLE.read_text(encoding="utf-8").replace("EXAMPLE-1", "Q-1")
    paths.EVIDENCE_FILE.write_text(mine, encoding="utf-8")
    prefill(GOOD, ["Q-3", *GOOD[1:]])
    words = paths.EVIDENCE_FILE.read_text(encoding="utf-8")
    assert words.startswith(mine) and list(form()) == ["Q-1", "Q-3"] and form()["Q-1"]["checked"] is True
    prefill(GOOD, ["Q-3", *GOOD[1:]])
    assert paths.EVIDENCE_FILE.read_text(encoding="utf-8") == words


def test_several_rows_and_pages_stay_with_their_question(prefill):
    """Catches the second source of a question that is lost, or a range of pages read as one page."""
    prefill(GOOD, ["Q-1", "made-up", "1-2", "Made-up results"])
    first, second = form()["Q-1"]["evidence"]
    assert first["pages"] == [2] and second["pages"] == [1, 2] and second["file"] == "made-up.pdf"


@pytest.mark.parametrize("word", ["FALSE", "false", "", "yes"])
def test_only_answerable_rows_are_filled_in(prefill, word):
    """Catches an unanswerable question in the form, or its ID on the screen."""
    shown = prefill(GOOD, ["Q-9", *GOOD[1:], word])
    assert list(form()) == ["Q-1"] and "Q-9" not in shown and "Rows left out: 1" in shown


@pytest.mark.parametrize("word", ["true", "True", " TRUE "])
def test_capitals_in_answerable_do_not_matter(prefill, word):
    """Catches questions lost because a spreadsheet writes TRUE."""
    prefill([*GOOD, word], expected=1)
    assert list(form()) == ["Q-1"]


@pytest.mark.parametrize("number", [24, 26])
def test_any_other_number_than_25_stops_before_writing(prefill, number):
    """Catches a wrong or cut CSV, which would leave a question out of every score."""
    with pytest.raises(SystemExit, match=f"{number} rows"):
        prefill(*[[f"Q-{n}", *GOOD[1:]] for n in range(number)], expected=25)
    assert not paths.EVIDENCE_FILE.exists()


def test_25_answerable_rows_are_all_added_unchecked(prefill):
    """Catches a question lost on the way, or one that starts as checked or as a quick check."""
    shown = prefill(*[[f"Q-{n}", *GOOD[1:]] for n in range(25)], ["Q-99", "", "", "", "False"], expected=25)
    assert len(form()) == 25 and all(f"  Q-{n}: " in shown for n in range(25))
    assert not any(q["checked"] or q["quick_check"] for q in form().values())


def test_an_answerable_row_without_a_source_or_id_is_not_lost(prefill):
    """Catches a question that silently disappears because the CSV gives no file, page or ID."""
    assert "  Q-5: file, pages, text, values, period, unit, scope" in prefill(["Q-5", "", "", "Net loss"])
    with pytest.raises(SystemExit, match="question_id"):
        prefill(["", *GOOD[1:]])


def test_the_screen_names_only_the_fields_that_need_a_person(prefill, pdf):
    """Catches a blank or doubtful field that is not reported, now or when the command is given again."""
    pdf("plain.pdf", [["Results", "Revenue 1,500 1,400", "2022 2021"]])
    row = ["Q-2", "plain.pdf", "1", "Revenue was 1,500 and costs 900 in 2022, and 1,400 in 2021"]
    shown = prefill(GOOD, row)
    assert "  Q-1: nothing is blank" in shown and "  Q-2: values, period, unit\n" in shown
    words = paths.EVIDENCE_FILE.read_text(encoding="utf-8")
    assert "not every figure" in words and "the page prints 2022 and 2021" in words
    assert form()["Q-2"]["evidence"][0]["values"] == ["1,500", "1,400"] and form()["Q-2"]["evidence"][0]["scope"] == "not stated"
    assert "  Q-2: period, unit\n" in prefill(GOOD, row)


def test_prefill_prints_no_evidence(prefill):
    """Catches golden answers or figures in output that may be copied into a chat."""
    shown = prefill(GOOD, ["Q-2", "other.pdf", "2", "Secret words 9,876"])
    assert shown and not any(s in shown for s in ("1,234", "9,876", "Net loss", "net loss", "Secret", "made-up.pdf", "other"))


def test_prefill_stops_before_it_writes_anything_wrong(prefill):
    """Catches a wrong column used in place of a missing one, a broken form made worse, or the wrong CSV."""
    with pytest.raises(SystemExit, match="source_page"):
        prefill(GOOD, headings=["question_id", "source_document", "page", "ground_truth_context", "answerable"])
    assert not paths.EVIDENCE_FILE.exists()
    paths.EVIDENCE_FILE.parent.mkdir()
    paths.EVIDENCE_FILE.write_text("[[questions]]\nid = (1,234)\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="line 2") as stopped:
        prefill(GOOD)
    assert "1,234" not in str(stopped.value)
    assert paths.EVIDENCE_FILE.read_text(encoding="utf-8") == "[[questions]]\nid = (1,234)\n"
    (paths.GOLDEN / "second.csv").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="prefill PATH"):
        prefill(GOOD)
