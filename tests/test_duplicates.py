"""Tests that running a file again adds nothing.

Covers FR-023, FR-058 and SC-005: two of the ten tests for silent failures.
"""
from folio import messages, paths


def test_a_new_file_adds_records(small):
    """Catches a run that says it succeeded but stores nothing."""
    small.add()
    run = small.run()["widgets.pdf"]
    assert run["result"] == "succeeded" and len(small.stored()) > 1


def test_a_second_run_or_a_new_name_adds_nothing(small):
    """Catches the same figure stored twice, which would fill two of the three results."""
    path = small.add()
    small.run()
    before, paid = small.stored(), len(small.pinecone.embedded)
    again = small.run()["widgets.pdf"]
    path.rename(paths.INTAKE / "renamed.pdf")
    renamed = small.run()["renamed.pdf"]
    for run in (again, renamed):
        assert (run["result"], run["reason"]) == ("skipped", messages.ALREADY_DONE.reason)
    assert small.stored() == before and len(small.pinecone.embedded) == paid
    assert len(small.records().all("upload")) == 1
