"""Store passage records in Pinecone, confirm each one by its ID, and find the closest ones.

Covers FR-026 and rule VI, and plan section 5.
Adapted from the reference project, written for Pinecone 11.1.0. Changed: no filing text in the metadata, records
are confirmed by ID and not by a count, and the index settings come from the settings file.
"""
import time

from ..records.store import Records
from .embed import ServiceFailed, options, patiently

UPSERT_BATCH = 50  # about 1.4 MB at most; Pinecone accepts 2 MB in one call
FETCH_BATCH = 100  # IDs travel in the web address, which has a limited length
LOOKS = 12  # new records can take up to about a minute to appear


def open_index(client, settings: dict, sleep=time.sleep):
    """Return the index, and create it the first time. Raises ServiceFailed if it has the wrong vector size.

    An index of the wrong size is left alone, because it may belong to something else.
    """
    place, size = settings["index"], settings["embedding"]["dimension"]
    if not patiently(lambda: client.has_index(place["name"]), sleep):
        from pinecone import ServerlessSpec
        patiently(lambda: client.create_index(name=place["name"], dimension=size, metric=place["metric"],
                                              spec=ServerlessSpec(cloud=place["cloud"], region=place["region"])), sleep)
    found = patiently(lambda: client.describe_index(place["name"]), sleep)
    if found.dimension != size:
        raise ServiceFailed(f"Index {place['name']} has {found.dimension} dimensions, not {size}. Nothing was changed.",
                            "wrong index")
    return client.Index(host=found.host)


def metadata(passage: dict) -> dict:
    """Return what Pinecone keeps beside the vector: IDs, pages and markers only.

    The text, labels and flags stay on this computer and are looked up by record ID, so that they are always
    current. Pinecone accepts only text in a list, so page numbers are sent as text.
    """
    return {"file_id": passage["file_id"], "settings_version": passage["settings_version"],
            "position": passage["position"], "kind": passage["kind"], "pages": [str(p) for p in passage["pages"]],
            "has_footnotes": passage["has_footnotes"], "footnote_pages": [str(p) for p in passage["footnote_pages"]]}


def upload(index, namespace: str, passages: list[dict], records: Records, settings: dict, sleep=time.sleep,
           progress=lambda done, total: None) -> int:
    """Send the passages to a namespace and return how many were sent.

    Every passage must be embedded first; if one is not, KeyError names its record ID. The same record ID replaces
    the earlier record, so a rerun adds nothing. Sent is not confirmed: call missing() next. progress is called after
    each batch with the number sent, and how many there are.
    """
    model, choice = settings["embedding"]["model"], options(settings)
    for start in range(0, len(passages), UPSERT_BATCH):
        vectors = []
        for passage in passages[start:start + UPSERT_BATCH]:
            values = records.embedding(model, choice, passage["embedded_text"])
            if values is None:
                raise KeyError(f"{passage['record_id']} has no embedding yet")
            vectors.append({"id": passage["record_id"], "values": values, "metadata": metadata(passage)})
        patiently(lambda: index.upsert(vectors=vectors, namespace=namespace), sleep)
        progress(start + len(vectors), len(passages))
    return len(passages)


def delete(index, namespace: str, record_ids: list[str], sleep=time.sleep) -> None:
    """Delete records by ID. An ID that is not there is ignored, so this can safely be done twice."""
    for start in range(0, len(record_ids), FETCH_BATCH):
        part = record_ids[start:start + FETCH_BATCH]
        patiently(lambda: index.delete(ids=part, namespace=namespace), sleep)


def remaining(index, namespace: str, record_ids: list[str], sleep=time.sleep) -> int:
    """Return how many of these records are still there after a deletion. It can take a moment, so it looks several times."""
    for look in range(LOOKS):
        left = sum(len(patiently(lambda: index.fetch(ids=record_ids[start:start + FETCH_BATCH], namespace=namespace),
                                 sleep).vectors) for start in range(0, len(record_ids), FETCH_BATCH))
        if not left or look == LOOKS - 1:
            return left
        sleep(5)


def closest(index, namespace: str, values: list[float], number: int, sleep=time.sleep) -> list[tuple[str, float]]:
    """Return (record ID, similarity) of the closest records to a question, closest first. No filters are used.

    Fewer come back if the namespace holds fewer. The texts are looked up on this computer, by record ID.
    """
    reply = patiently(lambda: index.query(vector=values, top_k=number, namespace=namespace), sleep)
    return [(match.id, match.score) for match in reply.matches]


def confirmed_now(index, namespace: str, record_ids: list[str]) -> int | None:
    """Return how many records Pinecone gives back in one look, or None if it does not answer.

    Used after an upload that failed. It does not wait, because the filing has failed already.
    """
    try:
        return sum(len(index.fetch(ids=record_ids[start:start + FETCH_BATCH], namespace=namespace).vectors)
                   for start in range(0, len(record_ids), FETCH_BATCH))
    except Exception:  # any answer but a count means that the number is not known
        return None


def missing(index, namespace: str, record_ids: list[str], sleep=time.sleep) -> list[str]:
    """Return the record IDs that Pinecone does not give back, after looking several times. Empty means confirmed."""
    waiting = list(record_ids)
    for look in range(LOOKS):
        found = set()
        for start in range(0, len(waiting), FETCH_BATCH):
            part = waiting[start:start + FETCH_BATCH]
            found |= set(patiently(lambda: index.fetch(ids=part, namespace=namespace), sleep).vectors)
        waiting = [record for record in waiting if record not in found]
        if not waiting:
            break
        if look < LOOKS - 1:
            sleep(5)
    return waiting
