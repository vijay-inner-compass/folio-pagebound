"""Tests for choosing a setup from the totals.

Covers FR-031 to FR-033, rule V and "Choosing" in contracts/scoring-rules.md. All totals are made up.
"""
import json

import pytest

from folio import paths, settings
from folio.evaluation import compare

METHODS = {"E1": ("even", False), "E2": ("even", True), "E3": ("structure", True), "E4": ("parent_child", True)}


def results(complete, breaks=(), types=None):
    """Return made-up totals. complete gives the complete answers of E1 to E4, and types those of each filing type."""
    made = {}
    for name, number in zip(METHODS, complete):
        by_type = {t: {"questions": 12, "complete": counts[name]} for t, counts in (types or {}).items()}
        made[name] = {"experiment": name, "settings_version": f"v-{name}", "evidence": "same", "method": METHODS[name][0],
                      "labels_embedded": METHODS[name][1], "questions": 25, "complete": number, "hits": number,
                      "pages_right": number, "misleading": 0, "breaks_rules": int(name in breaks),
                      "by_type": by_type or {"annual report": {"questions": 25, "complete": number}}}
    return made


@pytest.mark.parametrize("complete, chosen", [
    ((10, 12, 20, 15), "E3"),  # a clear lead
    ((10, 12, 19, 20), "E3"),  # within one question: the simpler one
    ((10, 19, 20, 20), "E2"),  # every setup within one of the best is tied, and not only the top two
    ((10, 18, 19, 20), "E3"),  # two questions behind the best is no tie
    ((18, 19, 10, 10), "E2"),  # both even-sized: the more complete one
    ((19, 19, 10, 10), "E1"),  # equal: without embedded labels
    ((19, 18, 20, 10), "E1"),
])
def test_the_near_tie_rule(complete, chosen):
    """Catches a complicated setup chosen for a lead that is only chance."""
    assert compare.choose(results(complete))["chosen"] == chosen


def test_a_setup_that_breaks_the_evidence_rules_cannot_win():
    """Catches the most complete setup chosen although it gives figures without their headings."""
    made = compare.choose(results((20, 25, 21, 15), breaks=["E2"]))
    assert made["chosen"] == "E1" and "E2" not in made["ranking"]
    assert "evidence rules" in made["rejected"]["E2"]


def test_no_setup_is_chosen_if_all_break_the_rules():
    """Catches a choice that is made only because something must be chosen."""
    made = compare.choose(results((20, 21, 22, 23), breaks=list(METHODS)))
    assert made["chosen"] is None and len(made["rejected"]) == 4


def test_every_rejected_option_has_its_reason():
    """Catches a report that cannot say why the others were not taken."""
    made = compare.choose(results((10, 19, 20, 20)))
    assert set(made["rejected"]) == {"E1", "E3", "E4"}
    assert "fewer" in made["rejected"]["E1"] and "simpler" in made["rejected"]["E3"]


@pytest.mark.parametrize("lead, reported", [(1, {}), (2, {"quarterly report": "E4"})])
def test_a_type_gets_its_own_setup_only_with_a_lead_of_more_than_one(lead, reported):
    """Catches extra settings for one filing type that one question would have changed."""
    types = {"annual report": {"E1": 5, "E2": 6, "E3": 12, "E4": 5},
             "quarterly report": {"E1": 2, "E2": 3, "E3": 6, "E4": 6 + lead}}
    assert compare.choose(results((7, 9, 20, 13), types=types))["types"] == reported


@pytest.mark.parametrize("change, words", [
    (lambda made: made.pop("E4"), "E4 has no score"),
    (lambda made: made["E2"].update(evidence="other"), "different marked evidence"),
    (lambda made: made["E3"].update(questions=5), "different numbers of questions"),
])
def test_an_unfair_comparison_is_refused(change, words):
    """Catches a winner that was scored on other questions or other evidence, or without every rival."""
    made = results((10, 12, 20, 15))
    change(made)
    with pytest.raises(compare.Unfair, match=words):
        compare.choose(made)


@pytest.fixture
def saved(tmp_path, monkeypatch):
    """Save made-up totals for the settings in use, and return their folder."""
    monkeypatch.setattr(paths, "EXPERIMENT_RESULTS", tmp_path)
    for name, totals in results((10, 12, 20, 15)).items():
        totals["settings_version"] = settings.version(settings.experiments()[name])
        (tmp_path / f"{name}-totals.json").write_text(json.dumps(totals), encoding="utf-8")
    return tmp_path


def test_the_command_shows_the_choice_and_says_who_decides(saved, capsys):
    """Catches a program that seems to approve a setup by itself."""
    compare.main()
    shown = capsys.readouterr().out
    assert "By the rules: E3" in shown and "E4" in shown and "Vijay decides" in shown


def test_a_score_from_older_settings_is_refused(saved):
    """Catches a choice based on passages that no longer exist."""
    path = saved / "E2-totals.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "settings_version": "old"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="E2 was scored with other settings"):
        compare.main()
