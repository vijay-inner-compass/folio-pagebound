"""Tests for an unchanged file that is run again with new settings.

Covers FR-055 and rule VI: the new records replace the old ones, but only after every new one is confirmed.
"""
import copy

from folio import messages


def newer(rules, size=60):
    """Return the same settings with another passage size, which makes a new settings version."""
    changed = copy.deepcopy(rules)
    changed["default"]["chunking"]["size"] = size
    return changed


def test_new_records_replace_the_old_ones(small):
    """Catches a figure that is found twice, once for each settings version."""
    small.add()
    old = small.run()["widgets.pdf"]
    before = small.stored()
    new = small.run(newer(small.rules))["widgets.pdf"]
    records = small.records()
    assert new["result"] == "succeeded" and before and not before & small.stored()
    assert small.stored() == {p["record_id"] for p in records.passages(new["file_id"], new["settings_version"])}
    assert records.active_version(new["file_id"], "trial") == new["settings_version"]
    assert records.passages(old["file_id"], old["settings_version"])  # an earlier search can still be explained


def test_a_failure_partway_leaves_the_old_records_in_place(small, monkeypatch):
    """Catches a filing that disappears from search because its replacement did not finish."""
    small.add()
    old = small.run()["widgets.pdf"]
    before, real = small.stored(), small.pinecone.upsert

    def fail_after_one(vectors, namespace):
        """Store the first new batch, and then refuse the rest."""
        if small.stored() - before:
            raise RuntimeError("broken")
        real(vectors, namespace)
    monkeypatch.setattr(small.pinecone, "upsert", fail_after_one)
    new = small.run(newer(small.rules))["widgets.pdf"]
    records = small.records()
    assert new["result"] == "failed" and before < small.stored()
    assert records.active_version(new["file_id"], "trial") == old["settings_version"]
    assert not records.incomplete(old["file_id"], old["settings_version"], "trial")


def test_old_records_that_cannot_be_deleted_are_deleted_by_the_retry(small, monkeypatch):
    """Catches a success while old records still answer searches."""
    small.add()
    small.run()
    before, real = small.stored(), small.pinecone.delete
    monkeypatch.setattr(small.pinecone, "delete", lambda ids, namespace: 1 / 0)
    assert small.run(newer(small.rules))["widgets.pdf"]["result"] == "failed"
    monkeypatch.setattr(small.pinecone, "delete", real)
    assert small.run(newer(small.rules))["widgets.pdf"]["result"] == "succeeded" and not before & small.stored()


def test_going_back_to_earlier_settings_stores_the_records_again(small):
    """Catches a filing skipped as done although its records were replaced since."""
    small.add()
    small.run()
    before = small.stored()
    small.run(newer(small.rules))
    paid = len(small.pinecone.embedded)
    assert small.run()["widgets.pdf"]["result"] == "succeeded" and small.stored() == before
    assert len(small.pinecone.embedded) == paid  # the saved embeddings are used again


def test_another_namespace_is_left_alone(small):
    """Catches a replacement in one place that deletes records somewhere else."""
    small.add()
    small.run()
    small.pinecone.data["E1"] = dict(small.pinecone.data["trial"])
    small.run(newer(small.rules))
    assert small.stored("E1")  # untouched by the run in "trial"


def test_step_1_says_why_a_known_file_is_processed_again(small):
    """Catches a filing called new, or a retry, when only the settings changed."""
    def first_step(rules=None, **options):
        """Run once, and return the line of step 1 that the reader sees."""
        run = small.run(rules, **options)["widgets.pdf"]
        return messages.lines("widgets.pdf", run, small.records().steps(run["id"]))[1]
    small.add()
    assert first_step() == "Step 1 of 8, Identify: done. New file"
    assert first_step(newer(small.rules)) == "Step 1 of 8, Identify: done. Known file, new settings"
    assert first_step() == "Step 1 of 8, Identify: done. Known file, new settings"  # back to the earlier settings


def test_a_retry_with_new_settings_is_still_called_a_retry(small, monkeypatch):
    """Catches a failed filing whose retry looks like another change of settings."""
    small.add()
    small.run()
    with monkeypatch.context() as broken:  # never undo(), which would also take away the stand-ins and folders of the desk
        broken.setattr(small.pinecone, "upsert", lambda vectors, namespace: 1 / 0)
        assert small.run(newer(small.rules))["widgets.pdf"]["result"] == "failed"
    run = small.run(newer(small.rules))["widgets.pdf"]
    assert small.records().steps(run["id"])[0]["counts"] == '{"kind": "a retry"}'
