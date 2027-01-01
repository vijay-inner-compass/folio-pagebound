"""Tests for the settings and their version.

Covers FR-059, FR-031 and FR-049. Record IDs contain the settings version, so a version that changes too
easily would store every filing again, and one that does not change would hide a new rule.
"""
import copy

import pytest

from folio import settings


@pytest.fixture
def saved():
    """The settings file as it is in the repository."""
    return settings.load()


def test_a_changed_rule_gives_a_new_version(saved):
    """Catches new passages stored under the old version, which would mix two methods."""
    changed = copy.deepcopy(saved)
    changed["default"]["chunking"]["size"] = 400
    assert settings.version(changed) != settings.version(saved)


def test_changed_rule_code_gives_a_new_version(saved, tmp_path):
    """Catches a rule changed in code but not in the settings file, which nobody would notice."""
    for name in settings.rule_files(saved):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((settings.CODE / name).read_bytes())
    before = settings.version(saved, tmp_path)
    assert before == settings.version(saved)
    with open(tmp_path / "parsing" / "doubt.py", "a", encoding="utf-8") as file:
        file.write("\nEXTRA_RULE = True\n")
    assert settings.version(saved, tmp_path) != before


def test_an_approval_or_a_new_token_limit_keeps_the_version(saved):
    """Catches an approval that cancels itself, or a new limit that forces every upload to be repeated."""
    changed = copy.deepcopy(saved)
    changed["approval"] = {"settings_version": "x", "approved_by": "A Person", "date": "2027-01-02"}
    changed["limits"]["tokens_per_run"] = 1
    assert settings.version(changed) == settings.version(saved)


def test_nothing_is_approved_until_a_person_says_so(saved):
    """Catches an old approval used for rules that changed after it was given."""
    assert settings.approved(saved) is None
    version = settings.version(saved)
    saved["approval"] = {"settings_version": version, "approved_by": "A Person", "date": "2027-01-02"}
    assert settings.approved(saved)["approved_by"] == "A Person"
    saved["default"]["chunking"]["size"] = 400  # the approval was for the earlier rules
    assert settings.approved(saved) is None


def test_each_experiment_has_its_own_version_and_differs_only_as_planned():
    """Catches an unfair comparison, where more than the tested choice differs."""
    setups = settings.experiments()
    assert list(setups) == ["E1", "E2", "E3", "E4"]
    assert len({settings.version(s) for s in setups.values()}) == 4
    chunking = {name: s["default"]["chunking"]["method"] for name, s in setups.items()}
    assert chunking == {"E1": "even", "E2": "even", "E3": "structure", "E4": "parent_child"}
    assert [s["default"]["labels"]["embedded"] for s in setups.values()] == [False, True, True, True]
    for setup in setups.values():
        assert setup["embedding"] == setups["E1"]["embedding"] and setup["search"] == setups["E1"]["search"]


def test_every_type_has_a_default_and_a_different_fallback_parser(saved):
    """Catches a filing type whose fallback is missing, or is the same parser again."""
    for name in saved["filing_types"]:
        chosen = settings.for_type(saved, name)
        assert chosen["parser"] and chosen["fallback_parser"] and chosen["parser"] != chosen["fallback_parser"]
