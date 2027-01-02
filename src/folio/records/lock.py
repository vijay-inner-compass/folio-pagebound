"""Let only one run work at a time, and close the records of a run that stopped without a word.

Covers FR-072 and FR-024, and the progress on the page (FR-067). `folio run`, `folio experiment` and the page all use it.
"""
import contextlib
import sqlite3

from .. import messages, paths
from .store import Records


class Busy(RuntimeError):
    """Another run is in progress. Nothing was started."""


@contextlib.contextmanager
def hold(records: Records, patience: float = 1):
    """Hold the only place for a run while the block works. Raises Busy if another program holds it.

    patience is how many seconds to wait first. An open page looks every second whether a run is in progress, and holds
    the lock for a moment to do so. Without patience, that look could refuse a run that is just starting.

    The lock belongs to an open file and not to a note on disk, so Windows frees it when the program ends, also after
    a crash. That is why any run still marked "processing" here has stopped, and can be recorded as failed.
    """
    path = paths.LIVE / "run.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    held = sqlite3.connect(path, timeout=patience, isolation_level=None)
    try:
        try:
            held.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise Busy(messages.BUSY) from None
        records.end_unfinished(messages.STEPS[0], *messages.STOPPED)
        yield
    finally:
        held.close()


def in_progress(records: Records) -> bool:
    """Return True if a run is in progress. If not, a run that stopped without a word is recorded as failed."""
    try:
        with hold(records, patience=0):
            return False
    except Busy:
        return True
