"""Tests for the records of runs, model calls, flags and uploads.

Covers FR-026, FR-034 to FR-036, FR-039, FR-040 and FR-057.
"""
import pytest

from folio.records.store import REASONS, Records


@pytest.fixture
def records(tmp_path):
    """An empty record file in a temporary folder."""
    return Records(tmp_path / "records.sqlite")


def test_status_follows_the_allowed_order(records):
    """Catches a failed file shown as succeeded without being processed again."""
    place = ("abc", "v1", "trial")
    assert records.status(*place) == "new"
    records.set_status(*place, "processing")
    records.set_status(*place, "failed")
    with pytest.raises(ValueError):
        records.set_status(*place, "succeeded")  # a failed file must be processed again first
    records.set_status(*place, "processing")
    records.add_upload(*place, sent=3, confirmed=3)
    records.set_status(*place, "succeeded")
    assert records.status(*place) == "succeeded"


def test_succeeded_needs_every_record_confirmed(records):
    """Catches a half-finished upload shown as succeeded."""
    place = ("abc", "v1", "trial")
    records.set_status(*place, "processing")
    with pytest.raises(ValueError):
        records.set_status(*place, "succeeded")
    records.add_upload(*place, sent=3, confirmed=2)
    with pytest.raises(ValueError):
        records.set_status(*place, "succeeded")


def test_an_old_upload_does_not_count_for_a_new_attempt(records):
    """Catches a new attempt that borrows the confirmation of an earlier one."""
    place = ("abc", "v1", "trial")
    records.set_status(*place, "processing")
    records.add_upload(*place, sent=3, confirmed=3)
    records.set_status(*place, "succeeded")
    records.set_status(*place, "processing")
    with pytest.raises(ValueError):
        records.set_status(*place, "succeeded")


def test_state_is_kept_apart_by_settings_version_and_namespace(records):
    """Catches a trial run that makes a filing look finished in the live area."""
    records.set_status("abc", "v1", "trial", "processing")
    assert records.status("abc", "v2", "trial") == records.status("abc", "v1", "live") == "new"


def test_every_name_is_kept_and_the_id_does_not_change(records):
    """Catches a lost original name, or a renamed file treated as a new one."""
    records.add_name("abc", "first.pdf")
    records.add_name("abc", "second.pdf", original="se:cond.pdf")
    records.add_name("abc", "first.pdf")
    assert records.names("abc") == [("first.pdf", "first.pdf"), ("second.pdf", "se:cond.pdf")]


def test_every_kind_of_record_can_be_written_and_read(records):
    """Catches an action that leaves no record, or a record without its time."""
    run = records.start_run("abc", "v1", "trial")
    records.finish_run(run, "failed", "Pinecone could not be reached", seconds=2.5)
    records.add_refused_upload("notes.txt", "This file is not a PDF")
    records.add_model_call("a model", "labels", tokens=12, success=True, seconds=0.5)
    records.add_model_call("a local model", "finding tables", tokens=None, success=True, seconds=0.5)
    records.add_upload("abc", "v1", "trial", sent=3, confirmed=2)
    records.add_removal("abc", "A Person")
    records.add_flag("abc", "v1", 7, REASONS[0], table_id="p007-b002")
    assert records.all("filing_run")[0]["reason"] == "Pinecone could not be reached"
    assert records.all("refused_upload")[0]["original_name"] == "notes.txt"
    assert [r["tokens"] for r in records.all("model_call")] == ["12", "not applicable"]
    assert (records.all("upload")[0]["sent"], records.all("upload")[0]["confirmed"]) == (3, 2)
    assert records.all("removal")[0]["asked_by"] == "A Person"
    assert records.all("flag")[0]["page"] == 7
    assert all(records.all(name)[0]["time"] for name in
               ("filing_run", "refused_upload", "model_call", "upload", "removal", "flag"))


def test_a_flag_must_have_a_known_reason(records):
    """Catches a flag with a vague reason that a reviewer cannot act on."""
    with pytest.raises(ValueError):
        records.add_flag("abc", "v1", 7, "looks odd")


def test_running_again_does_not_repeat_a_flag(records):
    """Catches a flag list that grows with every run, so real problems are hard to see."""
    for _ in range(2):
        records.add_flag("abc", "v1", 7, REASONS[0], table_id="p007-b002")
    assert len(records.all("flag")) == 1


def test_no_record_holds_a_key_or_full_filing_text(records, monkeypatch):
    """Catches a key or a page of a filing leaking into the records through an error message."""
    monkeypatch.setenv("PINECONE_API_KEY", "made-up-secret-key")
    run = records.start_run("abc", "v1", "trial")
    records.finish_run(run, "failed", "refused: made-up-secret-key was rejected. " + "Revenue rose. " * 200, seconds=1)
    saved = records.all("filing_run")[0]["reason"]
    assert "made-up-secret-key" not in saved and "[key removed]" in saved
    assert len(saved) <= 300
    records.add_refused_upload("made-up-secret-key.pdf", "made-up-secret-key")
    assert "made-up-secret-key" not in str(records.all("refused_upload"))


def test_embeddings_are_found_by_model_options_and_exact_text_only(records):
    """Catches saved numbers reused for a different text, model or use."""
    options = {"dimension": 2, "input_type": "passage"}
    records.save_embeddings("m", options, {"Cash 5": [0.5, 0.25]})
    assert records.embedding("m", options, "Cash 5") == [0.5, 0.25]
    assert records.embedding("m", options, "Cash 6") is None
    assert records.embedding("m", {**options, "input_type": "query"}, "Cash 5") is None
    assert records.embedding("other", options, "Cash 5") is None


def test_the_active_settings_version_is_remembered(records):
    """Catches analysts searching an earlier version after a new one is active."""
    assert records.active_version("abc", "live") is None
    records.set_active_version("abc", "live", "v1")
    records.set_active_version("abc", "live", "v2")
    assert records.active_version("abc", "live") == "v2"
