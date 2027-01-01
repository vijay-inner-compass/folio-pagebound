"""Tests for embedding and storing passages, with a stand-in for Pinecone.

Covers FR-026, FR-035, FR-042 and FR-048, and rules VI, IX and X. No test reaches the internet.
"""
import pytest
from conftest import FakePinecone

from folio import settings
from folio.records.store import Records
from folio.storage import embed, index


@pytest.fixture
def records(tmp_path):
    """A new, empty record file."""
    return Records(tmp_path / "records.sqlite")


@pytest.fixture
def rules():
    """The settings of the repository."""
    return settings.load()


def quiet(*_, **__):
    """Stand in for waiting, so that tests do not wait."""


def run(client, records, rules, texts, budget=None):
    """Embed texts as passages without waiting."""
    return embed.embed(client, records, rules, texts, budget or embed.Budget(500_000), sleep=quiet)


def passage(number, text="Made-up words"):
    """Return the fields of a passage that storage needs."""
    return {"record_id": f"abc-v1-{number:05d}", "file_id": "abc", "settings_version": "v1", "position": number,
            "kind": "table", "pages": [4, 5], "has_footnotes": True, "footnote_pages": [5],
            "original_text": text, "embedded_text": text, "company": "Made-up Inc."}


def test_the_same_text_is_paid_for_once(pinecone, records, rules):
    """Catches a rerun that pays for every passage again."""
    assert run(pinecone, records, rules, ["A", "B", "A"])["new"] == 2
    again = run(pinecone, records, rules, ["A", "B"])
    assert again == {"new": 0, "reused": 2, "tokens": 0} and sorted(pinecone.embedded) == ["A", "B"]


def test_long_text_is_an_error_and_is_never_cut(pinecone, records, rules):
    """Catches the end of a table lost without a word."""
    with pytest.raises(embed.TooLong):
        run(pinecone, records, rules, ["short", "1 " * 2100])
    assert pinecone.embedded == []
    run(pinecone, records, rules, ["short"])
    assert pinecone.parameters == [{"input_type": "passage", "truncate": "NONE", "dimension": 1024}]


def test_the_token_limit_stops_before_it_is_passed_and_keeps_the_work(pinecone, records, rules):
    """Catches a run that uses up the monthly allowance, or that loses what it already paid for."""
    texts = [f"Text {n}" for n in range(200)]  # three calls; the stand-in reports 10 tokens for each text
    with pytest.raises(embed.LimitReached):
        run(pinecone, records, rules, texts, embed.Budget(1_000))
    assert len(pinecone.embedded) == 96
    run(pinecone, records, rules, texts)
    assert len(pinecone.embedded) == 200  # the second run sent only the rest


def test_a_busy_service_is_tried_again_and_each_call_is_recorded(records, rules):
    """Catches a run that fails at the first "busy", and AI use without a record."""
    run(FakePinecone(fail_first=2), records, rules, ["A"])
    calls = records.all("model_call")
    assert [c["success"] for c in calls] == [0, 0, 1] and calls[-1]["tokens"] == "10"
    assert {c["model"] for c in calls} == {"llama-text-embed-v2"}


def test_a_refused_key_stops_at_once_with_a_plain_message(records, rules, monkeypatch):
    """Catches a wrong key tried again and again, or shown in a message."""
    monkeypatch.setenv("PINECONE_API_KEY", "made-up-secret")
    client = FakePinecone(fail_first=1, code=401)
    with pytest.raises(embed.ServiceFailed) as failed:
        run(client, records, rules, ["A"])
    assert "key" in str(failed.value) and "made-up-secret" not in str(failed.value) and client.failures == 0


def test_the_words_of_the_library_are_never_repeated(records, rules):
    """Catches filing text or a key that Pinecone's own message contains, shown to Operations."""
    with pytest.raises(embed.ServiceFailed) as failed:
        run(FakePinecone(fail_first=1, code=400), records, rules, ["A"])  # the stand-in says "busy"
    assert "busy" not in str(failed.value) and failed.value.kind == "other"


def test_a_limit_is_told_apart_from_a_service_that_is_away(records, rules):
    """Catches "run again later" when waiting a little cannot help."""
    for code, kind in ((429, "monthly limit"), (503, "unavailable"), (403, "key refused")):
        with pytest.raises(embed.ServiceFailed) as failed:
            run(FakePinecone(fail_first=99, code=code), records, rules, ["A"])
        assert failed.value.kind == kind


def test_a_missing_key_is_explained():
    """Catches a code trace in place of an instruction."""
    with pytest.raises(embed.ServiceFailed, match="PINECONE_API_KEY"):
        embed.connect()


def test_uploading_twice_adds_nothing(pinecone, records, rules):
    """Catches duplicate records after a rerun."""
    rows = [passage(n, f"Text {n}") for n in range(1, 121)]
    run(pinecone, records, rules, [r["embedded_text"] for r in rows])
    target = index.open_index(pinecone, rules, sleep=quiet)
    for _ in range(2):
        assert index.upload(target, "trial", rows, records, rules, sleep=quiet) == 120
    assert len(pinecone.data["trial"]) == 120


def test_pinecone_metadata_holds_no_filing_text(pinecone, records, rules):
    """Catches a second copy of the filing stored in an outside service."""
    rows = [passage(1, "Made-up words")]
    run(pinecone, records, rules, ["Made-up words"])
    index.upload(index.open_index(pinecone, rules, sleep=quiet), "trial", rows, records, rules, sleep=quiet)
    stored = pinecone.data["trial"]["abc-v1-00001"]["metadata"]
    assert "Made-up words" not in str(stored) and stored["pages"] == ["4", "5"] and stored["has_footnotes"] is True


def test_records_are_confirmed_by_id(pinecone, records, rules):
    """Catches a filing marked complete because the count looked right while one record was missing."""
    rows = [passage(n, f"Text {n}") for n in (1, 2, 3)]
    run(pinecone, records, rules, [r["embedded_text"] for r in rows])
    target = index.open_index(pinecone, rules, sleep=quiet)
    index.upload(target, "trial", rows, records, rules, sleep=quiet)
    ids = [r["record_id"] for r in rows]
    assert index.missing(target, "trial", ids, sleep=quiet) == []
    pinecone.hidden.add(ids[1])
    assert index.missing(target, "trial", ids, sleep=quiet) == [ids[1]]


def test_an_index_of_the_wrong_size_is_refused(rules):
    """Catches vectors sent to an index that was made for another model."""
    with pytest.raises(embed.ServiceFailed, match="768"):
        index.open_index(FakePinecone(dimension=768), rules, sleep=quiet)


def test_the_index_is_created_as_the_settings_say(pinecone, rules):
    """Catches an index in another region or with another way to measure closeness."""
    index.open_index(pinecone, rules, sleep=quiet)
    made = pinecone.made[0]
    assert (made["name"], made["dimension"], made["metric"]) == ("folio-pagebound", 1024, "cosine")
