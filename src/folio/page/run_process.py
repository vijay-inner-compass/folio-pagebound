"""Start `folio run` as a program of its own, which goes on when the page is closed.

Covers FR-039, FR-044, FR-067, FR-068 and FR-072, and plan section 7.
What the program prints is not shown or kept, because the records already hold every message.
"""
import subprocess
import sys

from .. import paths
from ..records import lock
from ..records.store import Records

RUN = [sys.executable, "-m", "folio.cli", "run"]
# The address is also in .streamlit/config.toml. It is repeated, because a setting of this computer could replace that one.
PAGE = [sys.executable, "-m", "streamlit", "run", str(paths.ROOT / "src" / "folio" / "page" / "app.py"),
        "--server.address=127.0.0.1"]
ADDRESS = "http://127.0.0.1:8501"


class CannotStart(RuntimeError):
    """The computer refused to start the program."""


class Runner:
    """Starts one run at a time, and knows whether one is in progress. All open pages share it."""

    def __init__(self):
        """Begin without a program."""
        self.process, self.before = None, 0

    def start(self, records: Records) -> None:
        """Start a run. Raises lock.Busy if one is in progress, and CannotStart if the program does not start."""
        if self.working(records):
            raise lock.Busy
        self.before = records.last_batch()
        # A window and a group of its own, so that closing the page, or Ctrl+C in its window, does not stop the run.
        apart = ({"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
                 if sys.platform == "win32" else {"start_new_session": True})
        nothing = subprocess.DEVNULL
        try:
            self.process = subprocess.Popen(RUN, cwd=paths.ROOT, stdin=nothing, stdout=nothing, stderr=nothing, **apart)
        except OSError:
            self.process = None
            raise CannotStart from None

    def working(self, records: Records) -> bool:
        """Return True while any run is in progress, also one from the command or from an earlier page."""
        return self._alive() or lock.in_progress(records)

    def _alive(self) -> bool:
        """Return True while the program that this page started has not ended. It needs a moment before it takes the lock."""
        return self.process is not None and self.process.poll() is None

    def starting(self, records: Records) -> bool:
        """Return True if the run was started, and has not reached its first file yet."""
        return self._alive() and records.last_batch() == self.before

    def broke(self, records: Records) -> bool:
        """Return True if the last run that this page started ended with an error before its first file."""
        return bool(self.process and self.process.poll()) and records.last_batch() == self.before
