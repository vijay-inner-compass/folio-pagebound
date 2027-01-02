"""Score the passages that were shown for one question against the evidence that a person marked.

Covers FR-030, FR-056, FR-062 and FR-065, and contracts/scoring-rules.md, which was approved before any result.
Adapted from the reference project. Changed: the approved rules, which ask for the figure's own unit, the scope and all
pages. It works on plain data and opens no file, so that it can be tested without the private questions.
"""
import re
from collections import Counter

from ..labels import units
from ..parsing.page_text import PLAIN, SIGN, squash
from .evidence import NOT_STATED, holds

YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
MONTH = re.compile(r"\b(?:jan|feb|mar|apr|may|june?|july?|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
FILING_YEAR = re.compile(r" \| Filing year: [^\n]*")
CELLS = " | "  # between the cells of a row, as even.as_text writes them


def score(question: dict, shown: list[dict], method: str) -> dict:
    """Return the score of one question.

    Takes the question with its marked evidence, the passages that a reader sees in order, and the chunking method.
    Each piece of evidence needs file_id and company beside the fields of the form. The result names missing fields,
    and never their content.
    """
    pieces = question["evidence"]
    missing = []
    for number, piece in enumerate(pieces, start=1):
        lost = _missing(piece, [p for p in shown if p["file_id"] == piece["file_id"]])
        if lost:
            missing.append(f"evidence {number}: {', '.join(lost)}")
    supplying = [p for p in shown if any(_supplies(p, piece) for piece in pieces)]
    misleading = [{"result": place, "reasons": reasons} for place, p in enumerate(shown, start=1)
                  if (reasons := _misleading(p, pieces))]
    return {"id": question["id"], "hit": bool(supplying), "complete": not missing, "missing": missing,
            "pages_right": _pages_right(supplying, pieces), "misleading": misleading,
            "breaks_rules": method == "even" and any(_lost_headings(p, piece) for p in shown for piece in pieces)}


def totals(scores: list[dict]) -> dict:
    """Return the counts for all scored questions. Each score also needs the type of its filing."""
    asked, complete = Counter(s["type"] for s in scores), Counter(s["type"] for s in scores if s["complete"])
    return {"questions": len(scores), "hits": sum(s["hit"] for s in scores), "complete": sum(s["complete"] for s in scores),
            "pages_right": sum(s["pages_right"] for s in scores), "misleading": sum(len(s["misleading"]) for s in scores),
            "breaks_rules": sum(s["breaks_rules"] for s in scores),
            "by_type": {name: {"questions": asked[name], "complete": complete[name]} for name in sorted(asked)}}


# --- Finding words and values ---------------------------------------------------------------------------------

def _states(text: str, words: str) -> bool:
    """Return True if the text holds these words. Spaces may differ, but a number must not be part of a longer one."""
    parts, pattern = words.translate(PLAIN).lower().split(), ""
    for part in parts:
        if pattern:
            pattern += r"\s+" if pattern[-1].isdigit() and part[0].isdigit() else r"\s*"
        pattern += r"\s*".join(map(re.escape, re.findall(r"\d+|\D", part)))
    before = r"(?<![a-z0-9])" if parts and parts[0][0].isalnum() else ""
    after = r"(?![a-z0-9])" if parts and parts[-1][-1].isalnum() else ""
    return bool(parts) and bool(re.search(before + pattern + after, text.translate(PLAIN).lower()))


def _has(text: str, value: str) -> bool:
    """Return True if the text holds the value with its sign and brackets.

    A currency sign is left out on both sides, because a parser may put it in a cell of its own.
    """
    bare = re.sub(rf"{SIGN}\s*", "", value).strip()
    return holds(re.sub(rf"{SIGN}\s*(?:\|\s*)?", "", text), bare) if bare else holds(text, value)


def _stated(words: str) -> bool:
    """Return True unless the form says "not stated"."""
    return words.strip().lower() != NOT_STATED


def _everything(passage: dict) -> str:
    """Return all that a reader sees, with the labels. The filing's year is left out: it is no figure's period."""
    return "\n".join((passage["original_text"], FILING_YEAR.sub("", passage["added_text"]), passage["added_below"]))


# --- Completeness ---------------------------------------------------------------------------------------------

def _supplies(passage: dict, piece: dict) -> bool:
    """Return True for a hit: the right file, and every value of one piece in the original text."""
    return passage["file_id"] == piece["file_id"] and all(_has(passage["original_text"], v) for v in piece["values"])


def _missing(piece: dict, shown: list[dict]) -> list[str]:
    """Return the fields of one piece that the passages from its file do not give together."""
    texts, lost = [_everything(p) for p in shown], []
    if not all(any(_has(p["original_text"], v) for p in shown) for v in piece["values"]):
        lost.append("values")
    if _stated(piece["period"]) and not any(_states(t, piece["period"]) for t in texts):
        lost.append("period")
    if _stated(piece["unit"]) and not all(any(_own_unit(p, v, piece["unit"]) for p in shown) for v in piece["values"]):
        lost.append("unit")
    # Only the scope that was found counts. The word "Company" stands in every label.
    if _stated(piece["scope"]) and not any(squash(s) == squash(piece["scope"]) for p in shown for s in p["scope"]):
        lost.append("scope")
    if not all(any(_states(t, words) for t in texts) for words in piece.get("context") or [] if _stated(words)):
        lost.append("context")
    return lost


def _kinds(words: str) -> set[str]:
    """Return the kinds of unit that some words name, so that "$000s" and "in thousands" are the same."""
    plain = units.EXCEPTION.sub("", words)
    found = {kind for kind, _ in units.kinds(plain)}
    for name in units.SCALES:
        if re.search(rf"\b{name.rstrip('s')}s?\b", plain, re.I):
            found.add(name)
    return found


def _own_unit(passage: dict, value: str, unit: str) -> bool:
    """Return True if the passage shows this unit as the value's own. A list of several units is not enough."""
    if not _has(passage["original_text"], value):
        return False
    wanted = _kinds(unit)
    if wanted and wanted & _kinds(value):
        return True  # the value names its unit itself, such as "5.6%"
    in_tables = [{f["unit"] for f in t["figures"] if _has(f["value"], value)} for t in passage["tables"]]
    in_tables = [found for found in in_tables if found]
    if in_tables:
        # Two units for the same value in one table: nobody can tell which figure was meant.
        return any(len(found) == 1 and _same_unit(unit, wanted, next(iter(found)), passage) for found in in_tables)
    return any(_has(s, value) and (bool(wanted & _kinds(s)) if wanted else _states(s, unit))
               for s in _sentences(passage["original_text"]))


def _same_unit(unit: str, wanted: set[str], own: str, passage: dict) -> bool:
    """Return True if a figure's own unit is the marked one.

    A marked unit without a scale, such as "$", fits only a figure without a scale, in a passage that prints it.
    """
    if wanted:
        return bool(wanted & _kinds(own))
    return _states(own, unit) or (own == NOT_STATED and _states(passage["original_text"], unit))


def _sentences(text: str) -> list[str]:
    """Return the sentences of the ordinary text. Rows of a table are left out, because they are no sentences."""
    lines = ["" if CELLS in line else line for line in text.split("\n")]
    return [s for part in re.split(r"\n\s*\n", "\n".join(lines))
            for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“(])", " ".join(part.split())) if s]


# --- Pages, misleading matches and the evidence rules ------------------------------------------------------------

def _pages_right(supplying: list[dict], pieces: list[dict]) -> bool:
    """Return True if every supplying passage is the right company and page, and no marked page is left out."""
    for passage in supplying:
        if not any(_supplies(passage, piece) and passage["company"] == piece["company"]
                   and set(passage["pages"]) & set(piece["pages"]) for piece in pieces):
            return False
    shown = {(p["file_id"], page) for p in supplying for page in p["pages"]}
    return bool(supplying) and {(piece["file_id"], page) for piece in pieces for page in piece["pages"]} <= shown


def _same_period(one: str, other: str) -> bool:
    """Return True if two periods can be the same. One may be worded longer, and a bare year fits any date in it."""
    if _states(one, other) or _states(other, one):
        return True
    bare = not (MONTH.search(one) and MONTH.search(other))
    return bare and bool(set(YEAR.findall(one)) & set(YEAR.findall(other)))


def _misleading(passage: dict, pieces: list[dict]) -> list[str]:
    """Return why a passage could mislead, as far as a program can tell. A person marks the rest."""
    same = [piece for piece in pieces if piece["company"] == passage["company"]]
    if not same:
        return ["company"]
    reasons = []
    periods = [piece["period"] for piece in same if _stated(piece["period"])]
    if periods and passage["periods"] and not any(_same_period(a, b) for a in periods for b in passage["periods"]):
        reasons.append("period")
    scopes = {squash(piece["scope"]) for piece in same if _stated(piece["scope"])}
    if scopes and passage["scope"] and not scopes & set(map(squash, passage["scope"])):
        reasons.append("scope")
    return reasons


def _lost_headings(passage: dict, piece: dict) -> bool:
    """Return True if a passage gives a marked table value without the headings of its table (plan Q7).

    Headings carried from another page are shown in the label, so they are not lost.
    """
    if passage["file_id"] != piece["file_id"] or not set(passage["pages"]) & set(piece["pages"]):
        return False
    text = passage["original_text"]
    return any(any(_has(f["value"], v) for f in t["figures"]) and not t["carried"]
               and squash(t["headings"]) not in squash(text)
               for v in piece["values"] if _has(text, v) for t in passage["tables"])
