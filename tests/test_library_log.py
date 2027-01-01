"""Tests for keeping messages from libraries off the screen.

Covers FR-039 and FR-041, and "Library messages" in contracts/operations-workflow.md. The key and text are made up.
"""
import logging
import os
import sys
import warnings

import pytest

from folio import library_log

SECRET, TEXT = "made-up-secret-key", "Revenue of the made-up company rose"


def test_a_library_message_reaches_neither_the_screen_nor_the_log_in_words(tmp_path, capfd):
    """Catches a key or filing text that a library repeats in its own message."""
    file = tmp_path / "logs" / "library.log"
    with library_log.hold(file) as screen:
        logging.getLogger("docling.made_up").warning("bad cell: %s %s", TEXT, SECRET)
        try:
            raise ConnectionError(SECRET)
        except ConnectionError:
            logging.getLogger("pinecone").exception(TEXT)
        warnings.warn(TEXT)
        print(SECRET)
        print(TEXT, file=sys.stderr)
        os.write(2, TEXT.encode())  # as a part written in C does, which Python cannot see
        screen.line("Step 1 of 8, Identify")
    shown, log = capfd.readouterr(), file.read_text(encoding="utf-8")
    assert shown.out.strip() == "Step 1 of 8, Identify" and shown.err == ""
    assert SECRET not in log and TEXT not in log
    for expected in ("docling.made_up", "WARNING", "pinecone", "ERROR", "ConnectionError", "UserWarning",
                     "test_library_log.py", "printed to the screen"):
        assert expected in log


def test_the_screen_and_the_loggers_come_back_afterwards(tmp_path, capfd):
    """Catches a screen that stays silent after a run, also after a run that broke."""
    handlers = logging.getLogger().handlers[:]
    with pytest.raises(RuntimeError), library_log.hold(tmp_path / "library.log"):
        raise RuntimeError("stop")
    print("back")
    os.write(1, b"also back")
    assert capfd.readouterr().out.replace("\r", "").split("\n") == ["back", "also back"]
    assert logging.getLogger().handlers == handlers


def test_a_quiet_run_leaves_no_note_about_the_screen(tmp_path):
    """Catches a note that appears every time, and so means nothing."""
    with library_log.hold(tmp_path / "library.log"):
        pass
    assert (tmp_path / "library.log").read_text(encoding="utf-8") == ""
