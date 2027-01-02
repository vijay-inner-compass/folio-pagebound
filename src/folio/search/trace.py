"""Follow a result back to its source: text, labels, pages, parser and settings. Nothing can be changed here.

Covers FR-037, FR-054, FR-073 and SC-009.
Adapted from the reference project. Changed: the added labels are shown apart, and a confirmed company has its person.
"""
from .. import messages
from ..labels.passages import CONFIRMED_BY_A_PERSON
from ..records.store import Records


def trace(records: Records, record_id: str) -> dict:
    """Return where a result comes from. It is a copy, so a change to it changes no record.

    sub_section is the text that a reader saw around a small piece, or None. confirmation is who gave the company, or
    None if Folio found it. Raises messages.Failed if there is no such record on this computer.
    """
    passage = records.passage(record_id)
    if passage is None:
        raise messages.Failed(messages.NO_RECORD)
    confirmation = None
    if passage["company_source"] == CONFIRMED_BY_A_PERSON:
        # One that has ended still explains this passage. The latest with this name is the one that was used.
        confirmation = next((c for c in reversed(records.all("company_confirmation"))
                             if (c["file_id"], c["company"]) == (passage["file_id"], passage["company"])), None)
    return {"record_id": record_id, "file_id": passage["file_id"], "file": records.names(passage["file_id"])[-1][0],
            "company": passage["company"], "pages": passage["pages"], "parsers": passage["parsers"],
            "settings_version": passage["settings_version"], "original_text": passage["original_text"],
            "added_text": passage["added_text"], "added_below": passage["added_below"],
            "searched_text": passage["embedded_text"], "confirmation": confirmation, "kind": passage["kind"],
            "sub_section": records.shown(record_id)["original_text"] if passage["parent_id"] else None}
