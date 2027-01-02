"""Tests for an upload that stops halfway.

Covers FR-024 to FR-026, FR-058 and SC-006: two of the ten tests for silent failures. The stop is the practice stop,
which Engineering also uses in the demo.
"""
import pytest

from folio import cli, messages


def test_before_the_retry_the_file_shows_failed_and_its_results_carry_a_warning(small, capfd):
    """Catches half a filing that looks whole to an analyst."""
    small.add()
    cli.main(["run", "--practice-stop", "2"])
    shown, records = capfd.readouterr().out, small.records()
    run = records.all("filing_run")[0]
    total = len(records.passages(run["file_id"], run["settings_version"]))
    assert run["result"] == "failed" and len(small.stored()) == 2 < total
    assert f"Failed at step 7 of 8, Upload. 2 of {total} passages confirmed." in shown
    assert messages.PRACTICE_STOP.reason in shown and "Next: run again" in shown
    assert records.incomplete(run["file_id"], run["settings_version"], "trial")
    assert "may be missing" in messages.INCOMPLETE_UPLOAD


def test_the_retry_confirms_all_records_without_duplicates(small):
    """Catches a retry that leaves a gap, stores something twice or pays twice."""
    small.add()
    cli.main(["run", "--practice-stop", "2"])
    paid = len(small.pinecone.embedded)
    cli.main(["run"])
    records = small.records()
    run = records.all("filing_run")[-1]
    upload = records.all("upload")[-1]
    assert run["result"] == "succeeded" and upload["sent"] == upload["confirmed"] == len(small.stored())
    assert small.stored() == {p["record_id"] for p in records.passages(run["file_id"], run["settings_version"])}
    assert len(small.pinecone.embedded) == paid
    assert not records.incomplete(run["file_id"], run["settings_version"], "trial")


def test_a_stop_after_the_last_passage_is_not_a_failure(small):
    """Catches a practice stop that marks a complete filing as failed."""
    small.add()
    cli.main(["run", "--practice-stop", "999"])
    assert small.records().all("filing_run")[0]["result"] == "succeeded"


@pytest.mark.parametrize("number", ["0", "-1", "two"])
def test_the_practice_stop_needs_a_number_of_batches(small, number):
    """Catches a typing mistake that quietly starts a full run."""
    small.add()
    with pytest.raises(SystemExit):
        cli.main(["run", "--practice-stop", number])
    assert small.records().all("filing_run") == []
