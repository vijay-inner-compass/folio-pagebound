"""Let only one run work at a time, and close the records of a run that stopped without a word.

Covers FR-072 and FR-024. `folio run`, `folio experiment` and the page all use it.
"""
import contextlib
import sqlite3

from .. import messages, paths
from .store import Records


class Busy(RuntimeError):
    """Another run is in progress. Nothing was started."""


@contextlib.contextmanager
def hold(records: Records):
    """Hold the only place for a run while the block works. Raises Busy if another program holds it.

    The lock belongs to an open file and not to a note on disk, so Windows frees it when the program ends, also after
    a crash. That is why any run still marked "processing" here has stopped, and can be recorded as failed.
    """
    path = paths.LIVE / "run.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    held = sqlite3.connect(path, timeout=0, isolation_level=None)
    try:
        try:
            held.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise Busy(messages.BUSY) from None
        records.end_unfinished(messages.STEPS[0], *messages.STOPPED)
        yield
    finally:
        held.close()
