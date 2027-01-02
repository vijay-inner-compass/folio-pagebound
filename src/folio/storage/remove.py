"""Remove a filing from Pinecone, and record who asked for it. Only Engineering uses this.

Covers FR-040, FR-057 and FR-073, and data-model.md Removal.
Only the records in Pinecone are deleted, in every namespace and for every settings version. The PDF, the passages and all
records of the work stay on this computer until Vijay Kulkarni approves their deletion.
"""
import time

from .. import messages, paths
from ..intake import upload
from ..parsing.page_text import file_id
from ..records import lock
from ..records.store import Records
from . import embed, index


class Refused(ValueError):
    """Nothing was removed. The message says why."""


def wait(seconds: float) -> None:
    """Wait for Pinecone. A name of its own, so that tests need not wait."""
    time.sleep(seconds)


def remove(records: Records, rules: dict, file: str, person: str | None) -> dict:
    """Remove one filing. Return its name, how many passages were deleted, and whether its PDF still waits in the intake folder.

    file is a file name or a file ID. Raises Refused before anything is deleted, lock.Busy during a run, and Failed or
    ServiceFailed if Pinecone did not delete everything. Then nothing is recorded, and the command can be repeated.
    """
    person = " ".join((person or "").split())
    if not person:
        raise Refused('Who asked for this? Add: --by "PERSON".')
    identity = _find(records, file)
    with lock.hold(records):
        places = records.places(identity)
        if not places:
            raise Refused(f"{file} is not stored. Nothing was removed.")
        held = {}
        for version, namespace in places:
            held.setdefault(namespace, set()).update(p["record_id"] for p in records.passages(identity, version))
        sent = any(u["sent"] for u in records.all("upload") if u["file_id"] == identity)
        if sent:  # a filing that never got that far has nothing in Pinecone
            target = index.open_index(embed.connect(), rules, wait)
            for namespace, ids in held.items():
                index.delete(target, namespace, sorted(ids), wait)
            if any(index.remaining(target, namespace, sorted(ids), wait) for namespace, ids in held.items()):
                raise messages.Failed(messages.NOT_REMOVED)
        records.add_removal(identity, person)
    return {"name": records.names(identity)[-1][0], "passages": sum(map(len, held.values())) if sent else 0,
            "waiting": any(file_id(path) == identity for path in upload.files(paths.INTAKE))}


def _find(records: Records, file: str) -> str:
    """Return the file ID for a file name or an ID. Raises Refused if it is not known, or if two files had that name."""
    if records.names(file):
        return file
    found = sorted({row["file_id"] for row in records.all("file_name") if row["name"] == file})
    if not found:
        raise Refused(f"Folio does not know {file}.")
    if len(found) > 1:
        raise Refused(f"Several filings were added as {file}. Give the file ID: {', '.join(found)}.")
    return found[0]
