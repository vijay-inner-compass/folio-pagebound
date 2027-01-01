"""Tests for the wording that the command and the page share.

Covers FR-005, FR-039, FR-041 and FR-063, and "Step messages" in contracts/operations-workflow.md.
"""
import json

import pytest

from folio import messages


def step(number, state="done", done=None, total=None, next_step=None, **counts):
    """Return a step as the records hold it."""
    return {"number": number, "name": messages.STEPS[number - 1], "state": state, "done": done, "total": total,
            "counts": json.dumps(counts), "next_step": next_step}


def test_progress_and_finished_steps_are_worded_as_in_the_contract():
    """Catches a message that differs from the one Operations was promised."""
    assert messages.step_line(step(4, "running", 40, 84)) == "Step 4 of 8, Parse: Page 40 of 84"
    assert messages.step_line(step(6, "running", 96, 310)) == "Step 6 of 8, Embed: Passage 96 of 310"
    assert messages.step_line(step(4, pages=84, tables=61, flags=5)) == (
        "Step 4 of 8, Parse: done. 84 pages, 61 tables, 5 flags")
    assert messages.step_line(step(2, pages=1, with_text=1)) == "Step 2 of 8, Check: done. 1 page, 1 page with text"
    assert messages.step_line(step(3, type="annual report")) == "Step 3 of 8, Sort: done. Annual report"
    assert messages.company("Made-up Widgets, Inc.", None) == "Company: Made-up Widgets, Inc. | Found by Folio"


def test_each_ending_says_where_why_and_what_next():
    """Catches a failure that leaves Operations without a next step."""
    failed = {"result": "failed", "reason": messages.SERVICE["unavailable"].reason}
    assert messages.ending(failed, [step(7, "failed", next_step="run again later.", confirmed=150, total=310)]) == [
        "Failed at step 7 of 8, Upload. 150 of 310 passages confirmed.",
        "Reason: Pinecone could not be reached.", "Next: run again later."]
    skipped = {"result": "skipped", "reason": messages.ALREADY_DONE.reason}
    assert messages.ending(skipped, [step(1, "skipped")]) == [
        "Skipped at step 1 of 8, Identify. Reason: Already processed with these settings."]
    review = {"result": "needs review", "reason": messages.NO_COMPANY.reason}
    assert messages.ending(review, [step(5, "needs review", next_step=messages.NO_COMPANY.next)]) == [
        "Needs review at step 5 of 8, Chunk and label. Reason: No company was found.",
        "Next: check the filing, then use folio confirm."]


@pytest.mark.parametrize("kind", ["key missing", "key refused", "unavailable", "monthly limit", "run limit"])
def test_every_service_problem_has_a_reason_and_a_next_step(kind):
    """Catches a service problem that is shown as an unknown error."""
    problem = messages.SERVICE[kind]
    assert problem.reason.endswith(".") and problem.next.endswith(".")


def test_the_summary_shows_every_file_with_its_result():
    """Catches a file that is missing from the summary, or a success without its counts."""
    done = {"result": "succeeded", "reason": None, "seconds": 40.2}
    steps = [step(4, pages=2, tables=1, flags=5), step(7, sent=310, confirmed=310), step(8)]
    assert messages.summary("widgets.pdf", done, steps) == (
        "widgets.pdf: Succeeded. 310 passages sent, 310 confirmed, 5 flags, 40 seconds")
    failed = {"result": "failed", "reason": "Pinecone could not be reached.", "seconds": 1}
    assert messages.summary("gadgets.pdf", failed, [step(7, "failed")]) == (
        "gadgets.pdf: Failed at step 7 of 8, Upload. Pinecone could not be reached.")
