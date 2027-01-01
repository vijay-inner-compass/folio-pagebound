"""Turn text into embeddings with Pinecone, without paying twice and without cutting any text.

Covers FR-026, FR-035, FR-042 and FR-048, and plan sections 5 and 8.
Adapted from the reference project, written for Pinecone 11.1.0. Changed: a token limit for each run, a record of
every call, saved embeddings in the record file, and plain messages when the service fails.

Filing text goes only to Pinecone (rule IX). The key is read from PINECONE_API_KEY and is never printed or saved.
"""
import os
import time
from collections import deque

from ..chunking.tokens import count
from ..records.store import Records

BATCH_TEXTS = 96  # Pinecone accepts no more texts in one call for this model
BATCH_TOKENS = 40_000
TOKENS_A_MINUTE = 230_000  # the free plan allows 250,000; this leaves room for a low estimate
TRIES = 6
BUSY = (408, 429, 500, 502, 503, 504)


class ServiceFailed(RuntimeError):
    """Pinecone could not do what was asked.

    kind is a key of messages.SERVICE, which holds the words that Operations sees. The library's own words are in
    neither, because they can repeat the key or filing text.
    """

    def __init__(self, message: str, kind: str = "other"):
        """Take a message for Engineering, and the kind of problem."""
        super().__init__(message)
        self.kind = kind


class TooLong(ValueError):
    """A text is too long for the model. It is an error, because cut text would lose evidence silently."""


class LimitReached(RuntimeError):
    """The next call would pass the token limit of this run. Everything embedded so far is saved."""


class Budget:
    """The tokens that one run may use, shared by all its filings."""

    def __init__(self, limit: int):
        """Start with nothing used. Takes limits.tokens_per_run from the settings."""
        self.limit, self.used = limit, 0


def connect():
    """Return a Pinecone client. Raises ServiceFailed with an instruction if the key is not set."""
    key = os.environ.get("PINECONE_API_KEY", "").strip()
    if not key:
        raise ServiceFailed("PINECONE_API_KEY is not set in this window. Set it, and run the command again.",
                            "key missing")
    from pinecone import Pinecone  # imported here, so that everything offline works without it
    return Pinecone(api_key=key)


def patiently(call, sleep=time.sleep, after_failure=lambda: None):
    """Return the result of a call to Pinecone. Waits and tries again while Pinecone is busy.

    A refused key, or any other error, is not tried again, because waiting would not help. after_failure runs
    after each failed try, so that it can be recorded. Raises ServiceFailed with a plain message.
    """
    for attempt in range(1, TRIES + 1):
        try:
            return call()
        except Exception as error:  # the client has many error types; the code tells them apart
            after_failure()
            code = getattr(error, "status_code", None) or getattr(error, "status", None)
            name = type(error).__name__
            if code in (401, 403):
                raise ServiceFailed("Pinecone refused the key. Check PINECONE_API_KEY, and run again.",
                                    "key refused") from None
            if not (code in BUSY or "Connection" in name or "Timeout" in name):
                raise ServiceFailed(f"Pinecone returned an error ({code or name}).") from None
            if attempt == TRIES:
                raise ServiceFailed(f"Pinecone was not available after {TRIES} tries ({code or name}). "
                                    "Nothing is lost. Run again later.",
                                    "monthly limit" if code == 429 else "unavailable") from None
            sleep(15 * attempt)


def options(settings: dict, use: str = "passage") -> dict:
    """Return the embedding options. They are part of the key of a saved embedding. use is "passage" or "query"."""
    # NONE makes Pinecone return an error for long text. Its default cuts the end off without a word.
    return {"input_type": use, "truncate": "NONE", "dimension": settings["embedding"]["dimension"]}


def _batches(texts: dict[str, int]):
    """Yield groups of texts that fit one call, each with its estimated tokens."""
    group, used = [], 0
    for text, size in texts.items():
        if group and (len(group) == BATCH_TEXTS or used + size > BATCH_TOKENS):
            yield group, used
            group, used = [], 0
        group.append(text)
        used += size
    if group:
        yield group, used


def embed(client, records: Records, settings: dict, texts: list[str], budget: Budget, use: str = "passage",
          clock=time.monotonic, sleep=time.sleep, progress=lambda done, total: None) -> dict:
    """Embed the texts that are not saved yet. Return how many were new and reused, and the tokens used.

    Raises TooLong before anything is sent if one text is too long, and LimitReached before the call that would
    pass the limit. Each batch is saved at once, so that the next run continues where this one stopped. progress is
    called after each batch with the number of texts that are ready, and how many there are.
    """
    model, choice = settings["embedding"]["model"], options(settings, use)
    wanted = list(dict.fromkeys(texts))
    new = {t: count(t) for t in wanted if records.embedding(model, choice, t) is None}
    longest = settings["embedding"]["max_input_tokens"]
    too_long = [n for n, text in enumerate(texts, start=1) if new.get(text, 0) > longest]
    if too_long:
        raise TooLong(f"Passage {too_long[0]} has more than {longest} tokens. Nothing was sent and nothing was cut.")
    # Texts of similar length go together. Short texts sent with long ones are padded, and padding costs tokens.
    new = dict(sorted(new.items(), key=lambda pair: pair[1]))
    result, recent = {"new": 0, "reused": len(wanted) - len(new), "tokens": 0}, deque()
    for group, estimate in _batches(new):
        if budget.used + estimate > budget.limit:
            raise LimitReached(f"The limit of {budget.limit:,} tokens for one run is reached. "
                               "Everything so far is saved. Run again to continue.")
        while recent and sum(tokens for _, tokens in recent) + estimate > TOKENS_A_MINUTE:
            sleep(max(0, 60 - (clock() - recent[0][0])))
            recent.popleft()
        start = time.perf_counter()

        def failed():
            """Record a try that failed. Its tokens are 0, because Pinecone reports none."""
            records.add_model_call(model, f"embedding ({use})", 0, False, round(time.perf_counter() - start, 2))

        reply = patiently(lambda: client.inference.embed(model=model, inputs=group, parameters=choice), sleep, failed)
        vectors = [list(item.values) for item in reply]
        if len(vectors) != len(group) or any(len(v) != choice["dimension"] for v in vectors):
            raise ServiceFailed("Pinecone returned a different number or size of embeddings than expected.")
        tokens = reply.usage.total_tokens
        records.save_embeddings(model, choice, dict(zip(group, vectors)))
        records.add_model_call(model, f"embedding ({use})", tokens, True, round(time.perf_counter() - start, 2))
        recent.append((clock(), max(estimate, tokens)))
        budget.used += tokens
        result["tokens"] += tokens
        result["new"] += len(group)
        progress(result["reused"] + result["new"], len(wanted))
    return result
