"""The words that Operations sees while a filing is processed, for the command and the page alike.

Covers FR-005, FR-039, FR-041, FR-063 and FR-073, and "Step messages" in contracts/operations-workflow.md.
Everything here is fixed wording with counts. A library's error text is never used, because it can repeat a key or
filing text.
"""
import json
from typing import NamedTuple

from .labels.passages import CONFIRMED_BY_A_PERSON, FOUND_BY_FOLIO

STEPS = ("Identify", "Check", "Sort", "Parse", "Chunk and label", "Embed", "Upload", "Finish")


class Problem(NamedTuple):
    """Why a filing stopped, and what to do next. next is None if there is nothing to do."""
    reason: str
    next: str | None = None


ALREADY_DONE = Problem("Already processed with these settings.")

# Reasons to send a filing to a person.
NOT_A_PDF = Problem("This file is not a PDF.", "add the filing as a PDF.")
DAMAGED = Problem("This file is damaged and cannot be opened.", "ask for a new copy of the filing.")
LOCKED = Problem("This file has a password.", "ask for a copy without a password.")
MOSTLY_SCANNED = Problem("More than half the pages have no text. They are probably scanned.",
                         "ask for a copy with text.")
NOT_ENGLISH = Problem("The filing does not seem to be in English.", "check the filing, and ask Engineering.")
UNKNOWN_TYPE = Problem("The type of filing is not known. Folio knows annual and quarterly reports.",
                       "check the filing, and ask Engineering.")
NO_COMPANY = Problem("No company was found.", "check the filing, then use folio confirm.")
DIFFERENT_COMPANY = Problem("Folio found a different company from the one confirmed.",
                            "check the filing, and ask Engineering.")

# Reasons for a failure.
NOT_OPENED = Problem("This file could not be opened.", "close it in other programs, and run again.")
PAGE_UNREADABLE = Problem("A page with text could not be read.", "ask Engineering.")
TOO_LONG = Problem("A passage is too long for the model. Nothing was cut or sent.", "ask Engineering.")
NOT_CONFIRMED = Problem("Not every passage was confirmed by Pinecone.", "run again later.")
PRACTICE_STOP = Problem("The upload was stopped on purpose, for practice.", "run again, without the practice stop.")
NOT_SAVED = Problem("This file could not be saved.", "check that the disk is not full, and add it again.")
CANNOT_START = Problem("Folio could not start the run.", "press Process again. If it fails again, ask Engineering.")
NOT_REMOVED = Problem("Pinecone did not delete every passage. Nothing was recorded as removed.",
                      "give the same command again later.")
STOPPED = Problem("Folio stopped unexpectedly.", "run again. If it stops again, ask Engineering.")

# By kind of storage.embed.ServiceFailed, and "run limit" for LimitReached.
SERVICE = {
    "key missing": Problem("The Pinecone key is not set in this window.", "set PINECONE_API_KEY, and run again."),
    "key refused": Problem("Pinecone refused the key.", "ask the key's owner to check or replace it."),
    "unavailable": Problem("Pinecone could not be reached.", "run again later."),
    "monthly limit": Problem("The limit of the Pinecone plan was reached.",
                     "wait until the limit is reset, or ask Engineering."),
    "run limit": Problem("The token limit for one run was reached. Everything so far is saved.",
                         "run again to continue, or ask Engineering."),
    "wrong index": Problem("The Pinecone index has the wrong size. Nothing was changed.", "ask Engineering."),
    "other": Problem("Pinecone returned an error.", "run again. If it fails again, ask Engineering."),
}


# Reasons that a search cannot be done. Nothing was sent.
NO_QUESTION = Problem("There is no question.", "type a question, and search again.")
QUESTION_TOO_LONG = Problem("The question is too long. Nothing was cut or sent.", "make it shorter, and search again.")
NOTHING_TO_SEARCH = Problem("No filing can be searched yet.", "add filings first.")

NO_RECORD = Problem("There is no record with this ID on this computer.", "copy the ID from a search result.")

# Shown with a search or a result, as contracts/search-result.md says.
CLOSEST = "These are the closest passages, not an answer."
NOT_APPROVED = "Not approved yet. Do not rely on these results."
CUT_SHORT = "This passage has been cut short."
NO_REASON = "A table can show a change, not the reason."
NOT_HERE = "This result is not in the records on this computer. Ask Engineering."
REMOVED = "This filing was removed. New searches no longer find it."
NO_READING = "What the parsers read was not kept for this table. Process the filing again to see it."
NO_PAGE = "The original page cannot be shown. Ask Engineering."

BUSY = "A run is in progress. Try again when it finishes."
# Shown with every result from a file whose upload failed, until the retry succeeds (FR-025).
INCOMPLETE_UPLOAD = "The upload of this filing is not complete. Some of its passages may be missing."


def too_large(limit: int) -> Problem:
    """Return the problem of a file over the limit, which is given in megabytes."""
    return Problem(f"This file is too large. The limit is {limit} MB.", "ask for a smaller copy, or ask Engineering.")


class Ended(Exception):
    """A filing cannot continue. problem holds the fixed words for it."""

    def __init__(self, problem: Problem):
        """Take the problem to show."""
        super().__init__(problem.reason)
        self.problem = problem


class NeedsReview(Ended):
    """A person must look at the filing. Running it again would change nothing."""


class Failed(Ended):
    """Something went wrong that may go right in the next run."""


# What each count in the records is called: one, and more than one.
COUNTS = {"pages": ("page", "pages"), "with_text": ("page with text", "pages with text"), "tables": ("table", "tables"),
          "flags": ("flag", "flags"), "passages": ("passage", "passages"), "sent": ("passage sent", "passages sent"),
          "fallback": ("page read only by the fallback parser", "pages read only by the fallback parser"),
          "embedded": ("passage embedded", "passages embedded"), "reused": ("passage reused", "passages reused"),
          "confirmed": ("confirmed", "confirmed")}


def _count(name: str, value) -> str:
    """Return one count in words, such as "1 page" or "61 tables". A value that is already words is returned as it is."""
    return value if isinstance(value, str) else f"{value:,} {COUNTS[name][value != 1]}"


def duration(seconds: float) -> str:
    """Return a time in words, in seconds up to two minutes and in minutes after that."""
    number, word = (round(seconds), "second") if seconds < 120 else (round(seconds / 60), "minute")
    return f"{number} {word}{'' if number == 1 else 's'}"


def _place(step: dict) -> str:
    """Return where a step is, such as "step 4 of 8, Parse"."""
    return f"step {step['number']} of {len(STEPS)}, {step['name']}"


def step_line(step: dict) -> str:
    """Return the line for one step from the records: its progress while it runs, or its counts when it is done."""
    place = "S" + _place(step)[1:]
    if step["state"] == "running":
        unit = "Page" if step["name"] == "Parse" else "Passage"
        return f"{place}: {unit} {step['done']} of {step['total']}" if step["done"] else place
    counts = ", ".join(_count(*pair) for pair in json.loads(step["counts"]).items())
    return f"{place}: done. {counts[:1].upper()}{counts[1:]}"


def ending(run: dict, steps: list[dict]) -> list[str]:
    """Return the lines that say how a run ended: where, why and what to do next. None are needed for a success."""
    if run["result"] in ("succeeded", "processing"):
        return []
    last = steps[-1]
    first = f"{run['result'].capitalize()} at {_place(last)}."
    after = [f"Next: {last['next_step']}"] if last["next_step"] else []
    if run["result"] != "failed":
        return [f"{first} Reason: {run['reason']}", *after]
    counts = json.loads(last["counts"])
    if counts.get("confirmed") is not None:
        first += f" {counts['confirmed']:,} of {last['total']:,} passages confirmed."
    elif last["name"] == "Upload" and last["done"]:
        first += f" {last['done']:,} of {last['total']:,} passages sent, and not confirmed."
    return [first, f"Reason: {run['reason']}", *after]


def lines(name: str, run: dict, steps: list[dict]) -> list[str]:
    """Return everything to show for one file: its name, a line for each step that is done, and how it ended."""
    return [name, *(step_line(s) for s in steps if s["state"] in ("done", "running")), *ending(run, steps)]


def summary(name: str, run: dict, steps: list[dict]) -> str:
    """Return one line for a file: its result, with the counts of a success or the reason for anything else."""
    if run["result"] == "succeeded":
        counts = {key: value for step in steps for key, value in json.loads(step["counts"]).items()}
        shown = [_count(key, counts[key]) for key in ("sent", "confirmed", "flags") if key in counts]
        return f"{name}: Succeeded. " + ", ".join([*shown, duration(run["seconds"])])
    if run["result"] == "skipped":
        return f"{name}: Skipped. {run['reason']}"
    if run["result"] == "processing":
        return f"{name}: Processing. {step_line(steps[-1])}" if steps else f"{name}: Processing."
    line = f"{name}: {run['result'].capitalize()} at {_place(steps[-1])}. {run['reason']}"
    if run["reason"] == NO_COMPANY.reason:
        line += f" Check the filing, then: folio confirm \"{name}\" --company \"NAME\" --page N --by \"PERSON\""
    return line


def in_words(problem: Problem) -> str:
    """Return a problem as one line: the reason, and what to do next."""
    return problem.reason + (f" Next: {problem.next}" if problem.next else "")


def refused(name: str, problem: Problem) -> str:
    """Return the line for a file that the page refused."""
    return f"{name}: Not saved. {in_words(problem)}"


def saved(original: str, name: str) -> str:
    """Return the line for a file that the page saved, with its new name if that had to change."""
    return f"{name}" if name == original else f"{original}: saved under the name {name}"


def removed(name: str, record: dict) -> str:
    """Return the line for a filing that was removed: when, and who asked for it."""
    return f"{name}: Removed. {record['time']}, asked by {record['asked_by']}."


def upload(record: dict) -> str:
    """Return the counts of one upload record. A count that is not known is never shown as zero."""
    confirmed = "confirmed: not known" if record["confirmed"] is None else _count("confirmed", record["confirmed"])
    return f"{_count('sent', record['sent'])}, {confirmed} ({record['namespace']})"


def confirmation(record: dict) -> str:
    """Return what a person confirmed: the company, the page, the person and the time."""
    return (f"{record['company']} | {CONFIRMED_BY_A_PERSON}: {record['confirmed_by']}, {record['time']}, "
            f"page {record['page']}.")


def recorded(record: dict, new: bool) -> list[str]:
    """Return the answer to folio confirm: what is recorded, and what to do next."""
    first = "Recorded" if new else "Already recorded"
    person = record["confirmed_by"].rstrip(".")
    return [f"{first}: {record['company']}, page {record['page']}. Confirmed by {person}.", "Next: folio run"]


def company(found: str | None, confirmed: dict | None) -> str | None:
    """Return the line that names a filing's company and who found it. None if nobody has."""
    if found:
        return f"Company: {found} | {FOUND_BY_FOLIO}"
    return f"Company: {confirmation(confirmed)}" if confirmed else None
