"""Find the three closest passages to a question, and say everything a reader must know about each.

Covers FR-012 to FR-021, FR-025, FR-028, FR-049, FR-065 and FR-073, and contracts/search-result.md.
Adapted from the reference project: the search itself. Changed: texts, flags and warnings are looked up on this computer at
that moment, units are given for each row, and every search is kept. No filters are used (rule V).
"""
import time

from .. import messages, settings
from ..labels.passages import CONFIRMED_BY_A_PERSON
from ..records.store import Records
from ..storage import embed, index
from .history import History

NOT_STATED = "not stated"
# Characters, about 10 pages. Only a very long sub-section stored before the limit of parent-child reaches it. The reader is told.
LONGEST_SHOWN = 30_000
LONGEST_WAIT = 5  # seconds before each new try. An upload may wait for minutes, but a person in front of a page may not


def pause(seconds: float) -> None:
    """Wait for Pinecone, but not for long. A name of its own, so that tests need not wait."""
    time.sleep(seconds)


def _briefly(seconds: float) -> None:
    """Wait as long as asked, up to LONGEST_WAIT."""
    pause(min(seconds, LONGEST_WAIT))


def search(records: Records, rules: dict, question: str) -> int:
    """Search, keep the search in the history, and return its number for reopen().

    Raises messages.Failed for a question that cannot be searched, before anything is sent, and the errors of
    storage.embed if Pinecone fails. A search that fails is not kept, because it would look like an empty result.
    """
    question, namespace = question.strip(), settings.namespace(rules)
    if not question:
        raise messages.Failed(messages.NO_QUESTION)
    if not any(u["sent"] and u["namespace"] == namespace for u in records.all("upload")):
        raise messages.Failed(messages.NOTHING_TO_SEARCH)
    client = embed.connect()
    try:
        embed.embed(client, records, rules, [question], embed.Budget(rules["limits"]["tokens_per_run"]), use="query",
                    sleep=_briefly)
    except embed.TooLong:
        raise messages.Failed(messages.QUESTION_TOO_LONG) from None
    values = records.embedding(rules["embedding"]["model"], embed.options(rules, "query"), question)
    found = index.closest(index.open_index(client, rules, _briefly), namespace, values, rules["search"]["results"], _briefly)
    return History().add(question, [record for record, _ in found], settings.version(rules), namespace)


def reopen(records: Records, number: int) -> dict:
    """Return a kept search with its results: the same question and passages, with the flags and warnings of today.

    Nothing is sent to Pinecone. An unknown number raises KeyError.
    """
    kept = History().one(number)
    if kept is None:
        raise KeyError(number)
    return {**kept, "results": [describe(records, record, kept["namespace"]) for record in kept["record_ids"]]}


def describe(records: Records, record_id: str, namespace: str) -> dict:
    """Return everything that is shown with one result. A fact that was not found is "not stated".

    If the passage is not on this computer, the result says only that it is missing, so that nobody counts on two
    results in place of three.
    """
    passage = records.shown(record_id)
    if passage is None:
        return {"record_id": record_id, "missing": True}
    tables, text = passage["tables"], passage["original_text"]
    too_long = len(text) > LONGEST_SHOWN
    if too_long:
        text = text[:LONGEST_SHOWN + 1].rpartition("\n")[0] or text[:LONGEST_SHOWN]  # never in the middle of a row
    return {
        "record_id": record_id, "missing": False, "file_id": passage["file_id"],
        "settings_version": passage["settings_version"], "company": passage["company"],
        "confirmed": passage["company_source"] == CONFIRMED_BY_A_PERSON,
        "file": records.names(passage["file_id"])[-1][0], "pages": passage["pages"], "period": _period(passage),
        "filing_date": passage["filing_date"] or NOT_STATED, "figure": passage["contains_a_figure"],
        "currency": passage["currency"] or NOT_STATED, "unit": _unit(passage), "other_units": _other_units(tables),
        "scope": "; ".join(passage["scope"]) or NOT_STATED, "text": text,
        "cut_short": too_long or passage.get("cut", False),
        "added": "\n".join(filter(None, (passage["added_text"], passage["added_below"]))),
        "kind": "Table" if passage["kind"] == "table" else "Commentary", "table_ids": [t["table_id"] for t in tables],
        "flags": _flags(records, passage), "warnings": _warnings(records, passage, namespace)}


def _period(passage: dict) -> str:
    """Return the periods of the tables and, for text, the filing's year under that name. They are never mixed up."""
    parts = []
    if passage["tables"]:
        parts.append("; ".join(passage["periods"]) or NOT_STATED)
    if not passage["tables"]:
        parts.append(f"Filing year {passage['filing_year'] or NOT_STATED}")
    elif " | Filing year: " in passage["added_text"].split("\n")[0]:  # the passage holds ordinary text as well
        parts.append(f"text: Filing year {passage['filing_year']}")
    return ". ".join(parts)


def _unit(passage: dict) -> str:
    """Return the main unit of each table, or the units that the text states."""
    if not passage["tables"]:
        return "; ".join(passage["units"]) or NOT_STATED
    return "; ".join(dict.fromkeys(t["main_unit"] or NOT_STATED for t in passage["tables"]))


def _other_units(tables: list[dict]) -> list[str]:
    """Return the figures with a unit other than the main one, as "unit: row (column), row (column)"."""
    found = {}
    for own in (own for table in tables for own in table["own_units"]):
        place = f"{own['row']} ({own['column']})" if own["column"] else own["row"]
        found.setdefault(own["unit"], {})[place] = True
    return [f"{unit}: {', '.join(places)}" for unit, places in found.items()]


def _flags(records: Records, passage: dict) -> list[str]:
    """Return the flags of the tables in a passage, and those for the whole of one of its pages."""
    tables = {table["table_id"] for table in passage["tables"]}
    # A continued part has the ID of the first part, but its flag has its own. So every flag on its pages counts.
    continued = any(table["carried"] for table in passage["tables"])
    return [f"Page {flag['page']}: {flag['reason']}"
            for flag in records.flags(passage["file_id"], passage["settings_version"])
            if flag["table_id"] in tables or flag["page"] in passage["pages"] and (continued or not flag["table_id"])]


def _warnings(records: Records, passage: dict, namespace: str) -> list[str]:
    """Return the warnings about the whole filing, as they are now."""
    if records.removed(passage["file_id"]):
        return [messages.REMOVED]
    if records.incomplete(passage["file_id"], passage["settings_version"], namespace):
        return [messages.INCOMPLETE_UPLOAD]
    return []
