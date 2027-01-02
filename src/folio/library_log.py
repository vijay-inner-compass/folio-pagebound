"""Keep what libraries say off the screen, and note in a file only that they said something.

Covers FR-039 and FR-041, and "Library messages" in contracts/operations-workflow.md.
Messages from Docling or Pinecone can repeat filing text or a key, and Folio cannot tell. So their words are never
kept. The place in the library's code is enough for Engineering to look a message up.
"""
import contextlib
import logging
import os
import sys
import tempfile
import traceback
import warnings
from pathlib import Path


class Screen:
    """The real screen, for Folio's own lines only."""

    def __init__(self, stream):
        """Take the stream that leads to the real screen."""
        self.stream, self.open_line = stream, 0

    def line(self, text: str, passing: bool = False) -> None:
        """Show one line. A passing line, such as progress, is replaced by the next one on a real screen."""
        start = "\r" + " " * self.open_line + "\r" if self.open_line else ""
        passing = passing and self.stream.isatty()  # in a file or another program, every line is kept
        self.open_line = len(text) if passing else 0
        self.stream.write(start + text + ("" if passing else "\n"))
        self.stream.flush()


class _Note(logging.Handler):
    """Writes one line for each library message: time, library, severity, place and type of error."""

    def __init__(self, file):
        """Take the open log file. Messages below a warning are not noted."""
        super().__init__(logging.WARNING)
        self.file = file

    def emit(self, record: logging.LogRecord) -> None:
        """Note one log message without its words."""
        place, number, kind = record.pathname, record.lineno, "-"
        if record.exc_info and record.exc_info[0]:
            kind = record.exc_info[0].__name__
            trace = traceback.extract_tb(record.exc_info[2])
            if trace:
                place, number = trace[-1].filename, trace[-1].lineno
        self.write(record.name, record.levelname, place, number, kind)

    def warning(self, message, category, filename, lineno, file=None, line=None) -> None:
        """Note one Python warning without its words. The arguments are those of warnings.showwarning."""
        parts = Path(filename).parts
        library = parts[parts.index("site-packages") + 1] if "site-packages" in parts[:-1] else "python"
        self.write(library, "WARNING", filename, lineno, category.__name__)

    def write(self, library: str, severity: str, place: str, number: int, kind: str) -> None:
        """Write one line. Only the last parts of the place are kept, without the folders of this computer."""
        time = logging.Formatter().formatTime(logging.makeLogRecord({}), "%Y-%m-%dT%H:%M:%S")
        self.file.write(f"{time} {library} {severity} {'/'.join(Path(place).parts[-2:])}:{number} {kind}\n")
        self.file.flush()


def listen(log: Path) -> None:
    """Note library messages in the log for as long as this program runs. Calling it again changes nothing.

    For the page, which keeps running. What it prints is held back by the command that started it.
    """
    root = logging.getLogger()
    if not any(isinstance(handler, _Note) for handler in root.handlers):
        log.parent.mkdir(parents=True, exist_ok=True)
        root.addHandler(_Note(log.open("a", encoding="utf-8")))


@contextlib.contextmanager
def hold(log: Path):
    """Hold back everything that libraries print or log inside the block, and give a Screen for Folio's own lines.

    Text printed by a part written in C goes around Python, so the two outputs of the whole program are redirected.
    What was printed goes to a temporary file that is never read, only measured, and is deleted at the end.
    """
    log.parent.mkdir(parents=True, exist_ok=True)
    root, encoding = logging.getLogger(), getattr(sys.stdout, "encoding", None) or "utf-8"
    before = (sys.stdout, sys.stderr, root.handlers[:], warnings.showwarning)
    for stream in before[:2]:
        stream.flush()
    saved = os.dup(1), os.dup(2)
    with log.open("a", encoding="utf-8") as file, tempfile.TemporaryFile(dir=log.parent) as held, \
            open(os.dup(saved[0]), "w", encoding=encoding, errors="replace") as real:
        note = _Note(file)
        fake = open(os.dup(held.fileno()), "w", encoding="utf-8", errors="replace")
        try:
            os.dup2(held.fileno(), 1)
            os.dup2(held.fileno(), 2)
            sys.stdout = sys.stderr = fake
            root.handlers[:] = [note]
            warnings.showwarning = note.warning
            yield Screen(real)
        finally:
            fake.close()
            sys.stdout, sys.stderr, root.handlers[:], warnings.showwarning = before
            for number, original in enumerate(saved, start=1):
                os.dup2(original, number)
                os.close(original)
            if os.fstat(held.fileno()).st_size:
                note.write("unknown", "NOTE", "screen", 0, "printed to the screen")
