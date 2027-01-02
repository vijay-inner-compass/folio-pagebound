"""Tests for the experiments: the samples, the uploads, the scores, and every refusal.

Covers FR-028 to FR-031, FR-056, FR-062, FR-072 and FR-073, rules V and IX, and contracts/operations-workflow.md.
The real commands run with the stand-in for Pinecone. Every filing, question and figure is made up.
"""
import csv
import json

import pytest
from conftest import COMPANY, annual_report

from folio import cli, paths, settings
from folio.evaluation import evidence, experiments
from folio.records import lock

SECRET = "How much cash did the widgets hold"  # words that stand only in the questions
METHODS = ("even", "structure", "parent_child")


@pytest.fixture
def lab(desk, monkeypatch):
    """Give a test a desk with three supplied filings, and settings whose sample approval it can change."""
    rules = settings.load()
    monkeypatch.setattr(settings, "load", lambda path=None: rules)
    for number, name in enumerate(("gadgets.pdf", "gizmos.pdf", "widgets.pdf")):
        # Three full pages, and not many short ones: each page is read by both parsers, which takes most of the time.
        more = [[line for n in range(page, page + 3) for line in (f"PART {n}", *(
            f"This is line {k} of part {n}, and it is about the sale of item {number} to the shops." for k in range(11)))]
            for page in (0, 3, 6)]
        desk.add(name, [*annual_report(), *more, *[["NOTES", "These are more of the words that are in the notes."]] * number], paths.FILINGS)
    desk.rules = rules

    def approve(*names):
        """Approve the samples for these experiments, as Vijay does in the settings file."""
        rules["samples_approval"] = {"settings_versions": [settings.version(settings.experiments()[n]) for n in names],
                                     "approved_by": "A Person", "date": "2027-01-02"}

    def ready(*names):
        """Make the samples, approve them and upload the experiments."""
        cli.main(["experiment", "--samples"])
        approve(*names)
        for name in names:
            cli.main(["experiment", name])
    desk.approve, desk.ready = approve, ready
    return desk


def mark(count=25, quick=5, checked=None, value="1,500", total=30):
    """Write made-up questions, and made-up evidence for the first ones. checked is how many a person has checked."""
    paths.QUESTIONS_FILE.parent.mkdir(exist_ok=True)
    with open(paths.QUESTIONS_FILE, "w", newline="", encoding="utf-8") as file:
        rows = csv.writer(file)
        rows.writerow(["question_id", "question"])
        rows.writerows([f"Q{n:02d}", f"{SECRET}, number {n}?"] for n in range(1, total + 1))
    form = ""
    for n in range(1, count + 1):
        form += (f'[[questions]]\nid = "Q{n:02d}"\nquick_check = {str(n <= quick).lower()}\n'
                 f'checked = {str(n <= (count if checked is None else checked)).lower()}\n'
                 "[[questions.evidence]]\nfile = \"widgets.pdf\"\npages = [2]\ntext = 'Cash | 1,500 | (40)'\n"
                 f'values = ["{value}"]\nperiod = "2022"\nunit = "not stated"\nscope = "not stated"\ncontext = []\n')
    paths.EVIDENCE_FILE.parent.mkdir(exist_ok=True)
    paths.EVIDENCE_FILE.write_text(form, encoding="utf-8")


def refused(capfd, *words):
    """Run a command that must be refused, and return what it shows."""
    capfd.readouterr()
    with pytest.raises(SystemExit):
        cli.main(list(words))
    return capfd.readouterr().out


def test_samples_are_saved_and_nothing_is_sent(lab, capfd):
    """Catches a sample check that already costs tokens, or that leaves out a method."""
    lab.pinecone.inference = None  # any call would fail
    cli.main(["experiment", "--samples"])
    files = sorted(f.name for f in (paths.ARTIFACTS / "samples").iterdir())
    assert files == sorted(f"{name}-{method}.txt" for name in ("gadgets", "gizmos", "widgets") for method in METHODS)
    words = {f: (paths.ARTIFACTS / "samples" / f).read_text(encoding="utf-8") for f in files}
    assert all(w.count("=== Passage") == 5 for w in words.values())
    assert all("Added by Folio" in w and "Original text" in w for w in words.values())
    assert lab.pinecone.data == {} and "45 sample passages" in capfd.readouterr().out


def test_samples_say_what_a_filing_does_not_have(lab, capfd):
    """Catches a person who believes that footnotes were checked, when the filing has none."""
    cli.main(["experiment", "--samples"])
    shown = capfd.readouterr().out
    assert "widgets.pdf, structure: no passage with a footnote" in shown
    assert "no passage with a footnote" in (paths.ARTIFACTS / "samples" / "widgets-structure.txt").read_text(encoding="utf-8")


def test_the_same_samples_are_picked_every_time(lab):
    """Catches samples picked by chance, or by the questions."""
    cli.main(["experiment", "--samples"])
    folder = paths.ARTIFACTS / "samples"
    before = {f.name: f.read_bytes() for f in folder.iterdir()}
    mark()
    cli.main(["experiment", "--samples"])
    assert before == {f.name: f.read_bytes() for f in folder.iterdir()}


def test_filings_with_footnotes_are_sampled_first(pdf):
    """Catches samples that can never show a footnote, although other filings have some (T089)."""
    def filing(pages, notes):
        """Return (path, what a check found) for a filing of some length, with or without a footnote."""
        return pdf(f"{pages}-{notes}.pdf", [["A page"]] * pages), ("id", [{"type": "table", "footnotes": notes}], {})
    with_notes = [filing(pages, ["(1) Before tax."]) for pages in (2, 3, 4, 5, 6)]
    without = [filing(pages, []) for pages in (1, 7)]
    assert experiments.three([*without, *with_notes]) == [with_notes[0][0], with_notes[2][0], with_notes[4][0]]
    assert len(experiments.three([*without, *with_notes[:1]])) == 3  # the others fill the empty places
    assert experiments.three(with_notes[:2]) == [with_notes[0][0], with_notes[1][0]]


def test_samples_give_the_versions_to_approve(lab, capfd):
    """Catches an approval that Vijay cannot give, because nothing says for which settings."""
    cli.main(["experiment", "--samples"])
    shown = capfd.readouterr().out
    assert '"samples_approval"' in shown
    assert all(settings.version(setup) in shown for setup in settings.experiments().values())


def test_a_filing_without_a_company_is_listed_and_can_be_confirmed(lab, capfd):
    """Catches an experiment that quietly holds fewer filings than the others (FR-073)."""
    lab.add("gizmos.pdf", [*annual_report("The Maker", registrant=False), ["Cover of Made-up Gizmos, Inc."]], paths.FILINGS)
    assert "gizmos.pdf: Needs review" in refused(capfd, "experiment", "--samples")
    lab.approve("E1")
    assert "gizmos.pdf" in refused(capfd, "experiment", "E1") and lab.pinecone.data == {}
    cli.main(["confirm", "gizmos.pdf", "--company", "Made-up Gizmos, Inc.", "--page", "3", "--by", "A. Person"])
    cli.main(["experiment", "--samples"])
    cli.main(["experiment", "E1"])
    assert "E1 is complete" in capfd.readouterr().out


def test_an_upload_waits_for_the_approval_of_these_very_settings(lab, capfd):
    """Catches tokens spent on passages that nobody has read, or that changed after they were read."""
    cli.main(["experiment", "--samples"])
    assert "not approved" in refused(capfd, "experiment", "E1")
    lab.approve("E2")
    assert "not approved" in refused(capfd, "experiment", "E1")
    lab.approve("E1")
    lab.rules["samples_approval"]["approved_by"] = ""
    assert "not approved" in refused(capfd, "experiment", "E1")
    lab.approve("E1")
    lab.rules["default"]["fallback_parser"] = "another"
    assert "not approved" in refused(capfd, "experiment", "E1") and lab.pinecone.data == {}


def test_an_upload_needs_the_companies_first(lab, capfd):
    """Catches an upload before any filing was checked."""
    lab.approve("E1")
    shown = refused(capfd, "experiment", "E1")
    assert "folio experiment --samples" in shown and "widgets.pdf" in shown and lab.pinecone.data == {}


@pytest.mark.parametrize("words", [["experiment", "E9"], ["experiment"], ["experiment", "E1", "--samples"], ["score", "E9"]])
def test_an_unknown_experiment_is_refused(lab, capfd, words):
    """Catches a typing mistake that fills a namespace of its own."""
    assert "E1, E2, E3, E4" in refused(capfd, *words)


def test_each_experiment_has_its_own_namespace_and_leaves_the_live_one_alone(lab):
    """Catches experiments that are mixed with each other, or that analysts could search."""
    lab.ready("E1", "E2", "E3", "E4")
    assert set(lab.pinecone.data) == {"E1", "E2", "E3", "E4"}
    for name, stored in lab.pinecone.data.items():
        version = settings.version(settings.experiments()[name])
        assert stored and all(f"-{version}-" in record for record in stored)
    assert lab.pinecone.searched == []  # an upload gives no result


def test_an_upload_stopped_by_the_limit_continues_and_adds_up(lab, capfd):
    """Catches tokens paid twice, or a total that only counts the last run."""
    cli.main(["experiment", "--samples"])
    lab.approve("E1")
    enough = lab.rules["limits"]["tokens_per_run"]
    lab.rules["limits"]["tokens_per_run"] = 1500
    assert "E1 is not complete" in refused(capfd, "experiment", "E1")
    lab.rules["limits"]["tokens_per_run"] = enough
    cli.main(["experiment", "E1"])
    saved = json.loads((paths.EXPERIMENT_RESULTS / "E1-upload.json").read_text(encoding="utf-8"))
    calls = [int(c["tokens"]) for c in lab.records().all("model_call") if c["tokens"].isdigit()]
    assert saved["tokens_paid"] == sum(calls) and len(calls) >= 2 and len(set(lab.pinecone.embedded)) == len(lab.pinecone.embedded)
    assert saved["passages"] == len(lab.pinecone.data["E1"]) and set(saved["filings"]) == {"gadgets.pdf", "gizmos.pdf", "widgets.pdf"}
    assert saved["smallest"] <= saved["middle"] <= saved["largest"] <= 512 and saved["tokens_in_passages"] > 0


@pytest.mark.parametrize("words", [["experiment", "E1"], ["experiment", "--samples"], ["score", "E1"]])
def test_experiments_use_the_same_lock(lab, capfd, words):
    """Catches an experiment that writes while another run does."""
    lab.ready("E1")
    mark()
    with lock.hold(lab.records()):
        assert "A run is in progress" in refused(capfd, *words)


@pytest.mark.parametrize("marks, words", [
    ({"count": 24}, "24 of 25"), ({"checked": 24}, "24 of 25"), ({"value": "9,999"}, "0 of 25"),
    ({"total": 24}, "Q25"), ({"total": 29}, "29")])
def test_scoring_waits_for_all_marked_questions(lab, capfd, marks, words):
    """Catches results that can still change what counts as right (rule V)."""
    lab.ready("E1")
    mark(**marks)
    for command in (["score", "E1"], ["score", "E1", "--quick-check"]):
        assert words in refused(capfd, *command)
    assert lab.pinecone.searched == []


def test_scoring_waits_for_every_filing(lab, capfd):
    """Catches a method that loses only because part of its filings is missing."""
    lab.ready("E1")
    mark()
    assert "widgets.pdf" in refused(capfd, "score", "E2")
    lab.add("late.pdf", [*annual_report(), ["One more page."]], paths.FILINGS)
    assert "late.pdf" in refused(capfd, "score", "E1") and lab.pinecone.searched == []


def test_scoring_without_a_form_or_questions_says_so(lab, capfd):
    """Catches a code trace in place of an answer."""
    lab.ready("E1")
    assert "no form" in refused(capfd, "score", "E1")
    mark()
    paths.QUESTIONS_FILE.write_text("id,text\nQ01,What?\n", encoding="utf-8")
    assert "question_id, question" in refused(capfd, "score", "E1")


def test_all_questions_are_searched_and_the_marked_ones_scored(lab, capfd):
    """Catches unanswerable questions that are never searched, or that count in the score."""
    lab.ready("E4")
    mark()
    cli.main(["score", "E4"])
    assert lab.pinecone.searched == ["E4"] * 30
    full = json.loads((paths.EXPERIMENT_RESULTS / "E4.json").read_text(encoding="utf-8"))
    assert len(full["questions"]) == 30 and sum(q["score"] is not None for q in full["questions"]) == 25
    assert all(len(q["results"]) == 3 for q in full["questions"])
    assert all(q["child_score"] is not None for q in full["questions"] if q["score"])
    totals = json.loads((paths.EXPERIMENT_RESULTS / "E4-totals.json").read_text(encoding="utf-8"))
    assert totals["questions"] == 25 and totals["child"]["questions"] == 25 and totals["method"] == "parent_child"
    assert totals["by_type"]["annual report"]["questions"] == 25


def test_a_found_figure_scores_as_complete(lab, monkeypatch):
    """Catches a score that is always zero, because the search and the evidence never meet."""
    lab.ready("E2")
    mark()
    records = lab.records()
    target = next(r for r in lab.pinecone.data["E2"] if "1,500" in records.passage(r)["original_text"]
                  and records.names(records.passage(r)["file_id"])[-1][0] == "widgets.pdf")
    lab.pinecone.query = lambda vector, top_k, namespace: type("R", (), {"matches": [
        type("M", (), {"id": target, "score": 0.9})]})
    cli.main(["score", "E2"])
    totals = json.loads((paths.EXPERIMENT_RESULTS / "E2-totals.json").read_text(encoding="utf-8"))
    assert totals["complete"] == totals["hits"] == totals["pages_right"] == 25 and totals["misleading"] == 0


def test_the_screen_shows_only_totals_and_incomplete_ids(lab, capfd):
    """Catches a question, a golden figure or an unanswerable question in output that may be shared."""
    lab.ready("E1")
    mark()
    lab.pinecone.query = lambda vector, top_k, namespace: type("R", (), {"matches": []})
    capfd.readouterr()
    cli.main(["score", "E1"])
    shown = capfd.readouterr().out
    assert "Q01" in shown and "Q25" in shown and "0 of 25" in shown
    assert not any(words in shown for words in (SECRET, "1,500", "Q26", "Q30", "30", "answerable"))


def test_the_cause_of_each_incomplete_answer_is_shown(lab, capfd):
    """Catches a report without causes, or a cause that is not one of the five (FR-062)."""
    lab.ready("E1")
    mark()
    lab.pinecone.query = lambda vector, top_k, namespace: type("R", (), {"matches": []})
    (paths.EXPERIMENT_RESULTS / "causes.toml").write_text('[E1]\nQ01 = "Search"\nQ02 = "1,500 is odd"\n', encoding="utf-8")
    cli.main(["score", "E1"])
    shown = capfd.readouterr().out
    assert "Q01: Search" in shown and "Q02: cause not recognised" in shown and "Q03: no cause recorded" in shown
    assert "is odd" not in shown
    (paths.EXPERIMENT_RESULTS / "causes.toml").write_text("[E1\n", encoding="utf-8")
    cli.main(["score", "E1"])
    assert "causes.toml cannot be read" in capfd.readouterr().out


def test_the_quick_check_takes_five_and_does_not_replace_the_score(lab, capfd):
    """Catches a comparison made from five questions."""
    lab.ready("E1")
    mark()
    cli.main(["score", "E1", "--quick-check"])
    assert len(lab.pinecone.searched) == 5 and "of 5" in capfd.readouterr().out
    assert not (paths.EXPERIMENT_RESULTS / "E1-totals.json").exists()
    assert (paths.EXPERIMENT_RESULTS / "E1-quick-check.json").exists()
    mark(quick=4)
    assert "4 of 5" in refused(capfd, "score", "E1", "--quick-check")


def test_scoring_again_costs_no_tokens(lab):
    """Catches questions that are paid for in every experiment."""
    lab.ready("E1")
    mark()
    cli.main(["score", "E1"])
    paid = len(lab.pinecone.embedded)
    cli.main(["score", "E1"])
    assert len(lab.pinecone.embedded) == paid
    assert lab.pinecone.parameters[-1]["input_type"] == "query"


def test_the_marked_evidence_is_named_by_a_fingerprint(lab):
    """Catches experiments compared although the evidence changed between them."""
    lab.ready("E1")
    mark()
    path = paths.EXPERIMENT_RESULTS / "E1-totals.json"
    cli.main(["score", "E1"])
    before = json.loads(path.read_text(encoding="utf-8"))["evidence"]
    words = paths.EVIDENCE_FILE.read_text(encoding="utf-8")
    paths.EVIDENCE_FILE.write_text("# only a comment\n" + words, encoding="utf-8")
    cli.main(["score", "E1"])
    assert json.loads(path.read_text(encoding="utf-8"))["evidence"] == before
    paths.EVIDENCE_FILE.write_text(words.replace('period = "2022"', 'period = "2021"', 1), encoding="utf-8")
    cli.main(["score", "E1"])
    assert json.loads(path.read_text(encoding="utf-8"))["evidence"] != before


def test_the_made_up_evidence_is_really_ready(lab):
    """Catches refusal tests that pass only because their own evidence is broken."""
    mark()
    report = evidence.check(paths.EVIDENCE_FILE, paths.FILINGS)
    assert (report["ready"], report["problems"]) == (25, []) and COMPANY
