"""Save a PDF from the page into the intake folder, or refuse it and record that.

Covers FR-067 to FR-070 and plan section 7, and data-model.md: Filing file names, and Refused upload.
Adapted from the reference project. Changed: a name already used gets a number and is not refused, the size has a limit,
names that Windows reserves are changed, and every refusal is recorded.
"""
import os
import re
import unicodedata
import uuid
from pathlib import Path

from .. import messages, paths
from ..parsing.page_text import file_id
from ..records.store import Records
from .check import is_pdf

MEGABYTE = 1024 * 1024
LONGEST = 120  # characters. Windows allows about 260 for the folder and the name together
# Windows keeps these names for devices, with any ending. A file with such a name cannot be opened.
RESERVED = re.compile(r"(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³])(?:\s*\..*)?", re.I)


def files(folder: Path) -> list[Path]:
    """Return the files in a folder that a run processes, by name. Hidden and half-saved files are left out."""
    if not folder.exists():
        return []
    return sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".") and p.suffix != ".part")


def clean(name: str) -> str:
    """Return a safe file name that ends in .pdf: no folders, and nothing that Windows does not allow."""
    last = re.split(r"[\\/]", unicodedata.normalize("NFC", name))[-1]
    # Invisible characters go too. One of them can show a name backwards.
    kept = "".join(c for c in last if unicodedata.category(c)[0] != "C")
    kept = re.sub(r"\.pdf$", "", re.sub(r'[<>:"|?*]', "_", kept), flags=re.I)
    stem = kept.strip(" .")[:LONGEST].rstrip(" .") or "filing"  # a run overlooks a name that starts with a dot
    return f"{'_' if RESERVED.fullmatch(stem) else ''}{stem}.pdf"


def save(records: Records, name: str, content: bytes, limit: int) -> tuple[str | None, messages.Problem | None]:
    """Save one upload. Return (the name it was saved under, None), or (None, the problem) if it was refused.

    limit is the largest size in megabytes. The file has its final name only when it is whole, and never takes the
    place of another file. The original name is recorded, also for a refused file.
    """
    problem = None
    if not is_pdf(content[:1024]):
        problem = messages.NOT_A_PDF
    elif len(content) > limit * MEGABYTE:
        problem = messages.too_large(limit)
    else:
        try:
            return _save(records, name, content), None
        except OSError:  # a full disk, or a folder that cannot be written
            problem = messages.NOT_SAVED
    records.add_refused_upload(name, problem.reason)
    return None, problem


def _save(records: Records, name: str, content: bytes) -> str:
    """Write the file, and return its final name. Raises OSError, and leaves nothing behind, if that fails."""
    paths.INTAKE.mkdir(parents=True, exist_ok=True)
    part = paths.INTAKE / f".{uuid.uuid4().hex}.part"
    try:
        with part.open("wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        wanted = clean(name)
        target, number = paths.INTAKE / wanted, 1
        while True:
            if not target.exists():
                # Before the file is there, because a run in progress could pick it up and record only the new name.
                records.add_name(file_id(part), target.name, name)
                try:
                    part.rename(target)  # on Windows this fails if the name was taken in the meantime
                    return target.name
                except FileExistsError:
                    pass
            number += 1
            target = paths.INTAKE / f"{wanted[:-4]} ({number}).pdf"
    finally:
        part.unlink(missing_ok=True)
