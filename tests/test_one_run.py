"""Tests that only one run is in progress at a time, and that a stopped run blocks nothing.

Covers FR-072 and quickstart check 17.
"""
import subprocess
import sys

import pytest

from folio import cli, messages, paths
from folio.records import lock


def test_a_second_start_is_refused_with_a_plain_message(desk, capfd):
    """Catches two runs that write the same records at the same time."""
    desk.add()
    with lock.hold(desk.records()):
        with pytest.raises(SystemExit):
            cli.main(["run"])
    assert capfd.readouterr().out.strip() == "A run is in progress. Try again when it finishes."
    assert desk.records().all("filing_run") == [] and desk.pinecone.data == {}


def test_the_lock_is_free_again_after_a_run_and_after_an_error(desk):
    """Catches a folder that can never be processed again."""
    desk.add()
    desk.run()
    with pytest.raises(ZeroDivisionError), lock.hold(desk.records()):
        1 / 0
    with lock.hold(desk.records()):
        pass


def test_a_program_that_dies_does_not_keep_the_lock(desk):
    """Catches a lock that stays behind after a power cut or a closed window."""
    code = ("import os, pathlib, sys; from folio import paths; paths.LIVE = pathlib.Path(sys.argv[1]);"
            "from folio.records import lock, store; held = lock.hold(store.Records(paths.LIVE / 'folio.sqlite'));"
            "held.__enter__(); print('held', flush=True); sys.stdin.read(1); os._exit(1)")
    other = subprocess.Popen([sys.executable, "-c", code, str(paths.LIVE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert other.stdout.readline().strip() == b"held"
        with pytest.raises(lock.Busy), lock.hold(desk.records()):
            pass
    finally:
        other.communicate(b"x", timeout=30)
    with lock.hold(desk.records()):
        pass


@pytest.mark.parametrize("steps", [0, 1, 4])
def test_a_run_that_stopped_shows_as_failed_and_can_be_retried(desk, capfd, steps):
    """Catches a file that says "Processing" for ever, or a stopped run that blocks the next one."""
    desk.add()
    place = ("abc", "v1", "trial")
    records = desk.records()
    records.add_name("abc", "stopped.pdf")
    run = records.start_run(*place)
    records.set_status(*place, "processing")
    for number, name in enumerate(messages.STEPS[:steps], start=1):
        records.start_step(run, number, name)
    cli.main(["status"])
    shown = capfd.readouterr().out
    assert f"stopped.pdf: Failed at step {max(steps, 1)} of 8" in shown and messages.STOPPED.reason in shown
    assert desk.records().status(*place) == "failed"
    assert desk.run()["widgets.pdf"]["result"] == "succeeded"


def test_status_does_not_call_a_working_run_stopped(desk, capfd):
    """Catches a healthy run that another window marks as failed."""
    records = desk.records()
    with lock.hold(records):
        records.add_name("abc", "busy.pdf")
        run = records.start_run("abc", "v1", "trial")
        records.start_step(run, 1, "Identify")
        cli.main(["status"])
    assert "busy.pdf: Processing" in capfd.readouterr().out and records.run(run)["result"] == "processing"
