"""Find tables that a person should check, and give the reason.

Covers FR-011 and FR-012, and data-model.md Flag.
Adapted from the reference project. Changed: the reasons are a fixed list, a lost sign counts as a missing number,
and each table is compared only with the page words inside its own area.

Nothing here repairs a table. A wrong repair would look the same as a correct figure. See repair.py for the one case
in which a table is rebuilt, always with a flag.
"""
import re
from collections import Counter

from ..records.store import MISSING_NUMBER, MIXED_HEADING, NO_HEADING, TWO_AMOUNTS
from .page_text import DOT_LEADERS, SIGN, squash

AMOUNT = re.compile(rf"[(-]?\s?{SIGN}?\s?\(?\d[\d,]*(?:\.\d+)?\s?\)?")
FIGURE = re.compile(rf"(?:{SIGN}|[%(])\s?\d|\d\s?%|\d,\d{{3}}|\d\.\d")  # a figure, not a page number or a list number
RANGE = re.compile(rf"\d\s*(?:-|–|—|to|/)\s*{SIGN}?\s*\d")  # "10.01 - 15.00" is one entry, not two amounts
TWO_YEARS = re.compile(r"\b(?:19|20)\d\d\s+(?:19|20)\d\d\b")
AMOUNT_IN_HEADING = re.compile(rf"{SIGN}\s*\d|\d,\d{{3}}")
SIGNED = re.compile(rf"(?<![\w.,])(\(|-)?{SIGN}?(-)?(\d[\d,]*(?:\.\d+)?)")
# How far a word may be outside the table's area, in points. Parsers draw the edge slightly differently.
EDGE = 1.0


def numbers(text: str) -> Counter:
    """Return every number in a text with its sign, and how often it appears.

    "(1,234)" and "-1,234" both become "-1234", so a loss never equals a profit with the same digits.
    The same holds with any currency sign, as in "(₹1,234)" and "-Rs. 1,234".
    """
    text = DOT_LEADERS.sub(" ", text)  # dots that touch a bracket would hide it
    text = re.sub(rf"[−–](?=(?:{SIGN}\s?)?\d)", "-", text)
    text = re.sub(rf"(\(|{SIGN})\s+(?={SIGN}|[(\d])", r"\1", text)  # parsers put spaces after a bracket or sign
    text = re.sub(rf"{SIGN}\(", " (", text)
    return Counter(("-" if opened or minus else "") + value.replace(",", "").rstrip(".")
                   for opened, minus, value in SIGNED.findall(text))


def table_text(table: dict) -> str:
    """Return all text of a table, with its headings, and cells kept apart."""
    return "\n".join([" | ".join(" ".join(parts) for parts in table["columns"]),
                      *(" | ".join(row) for row in table["rows"])])


def holds_figures(table: dict) -> bool:
    """Return True if the table has real figures. Contents pages and lists do not need a period."""
    return any(FIGURE.search(cell) for row in table["rows"] for cell in row[1:])


def merged_rows(table: dict) -> list[int]:
    """Return the numbers of the rows in which a value cell holds two or more amounts: rows or columns were merged."""
    notes = {match.group(0) for note in table["footnotes"] for match in [re.match(r"\(\d{1,2}\)", note["text"])] if match}
    found = []
    for number, row in enumerate(table["rows"]):
        for cell in row[1:]:
            mark = re.search(r"\s*(\(\d{1,2}\))$", cell)
            if mark and mark.group(1) in notes and mark.start():
                cell = cell[:mark.start()]  # the number of a note that the table really has
            cell = re.sub(SIGN, " ", cell)  # the letters of "Rs" and "US$" do not make the cell a text
            if not re.search(r"[A-Za-z]", cell) and not RANGE.search(cell) and len(AMOUNT.findall(cell)) > 1:
                found.append(number)
                break
    return found


def _mixed_heading(table: dict) -> bool:
    """Return True if a column heading holds an amount, or two years that could both be the column's year."""
    for parts in table["columns"][1:]:
        if any(TWO_YEARS.search(part) or AMOUNT_IN_HEADING.search(part) for part in parts):
            return True
        if len({part for part in parts if re.fullmatch(r"(?:19|20)\d\d", part.strip())}) > 1:
            return True
    return False


def _no_heading(table: dict) -> bool:
    """Return True if a column of figures has no heading, or if the table states no clear period.

    A short year such as "FY23" is not a clear period, and is flagged even if the table holds only small numbers.
    """
    from ..labels.facts import short_years, table_periods  # imported here, because labels also use this file
    if short_years(table) and any(re.search(r"\d", cell) for row in table["rows"] for cell in row[1:]):
        return True
    if not holds_figures(table):
        return False
    for c, parts in enumerate(table["columns"]):
        if c and not parts and any(re.search(r"\d", row[c]) for row in table["rows"] if c < len(row)):
            return True
    return not any(table["columns"][1:]) or not table_periods(table)


def _inside(box: list[float], words: list[dict]) -> str:
    """Return the page words whose middle is inside the box, in order."""
    left, top, right, bottom = box
    return " ".join(w["text"] for w in words
                    if left - EDGE <= (w["x0"] + w["x1"]) / 2 <= right + EDGE
                    and top - EDGE <= (w["top"] + w["bottom"]) / 2 <= bottom + EDGE)


def check(table: dict, words: list[dict] | None = None) -> list[str]:
    """Return the reasons to doubt a table. An empty list means that no check found a problem.

    words are the page's words with positions, read separately by pdfplumber. Without words or a box, the
    comparison of numbers is skipped, and the other checks still run.
    """
    reasons = []
    if merged_rows(table) or table.get("uncertain_rows"):
        reasons.append(TWO_AMOUNTS)
    if _mixed_heading(table):
        reasons.append(MIXED_HEADING)
    if words and table["box"] and numbers(_inside(table["box"], words)) - numbers(table_text(table)):
        reasons.append(MISSING_NUMBER)
    if _no_heading(table):
        reasons.append(NO_HEADING)
    return reasons


def table_as_text(text: str) -> bool:
    """Return True if a paragraph is really a table that the parser did not recognise.

    Its figures have lost their rows and columns, so nobody can tell which year or heading they belong to. The sign
    is many figures among few words. Ordinary sentences with figures have many more words.
    """
    parts = text.split()
    figures = [p for p in parts if re.fullmatch(rf"(?:{SIGN}|[(\-])*\d[\d,.]*[)%]*", p)]
    return len(figures) >= 6 and len(figures) >= 0.4 * len(parts)


def lost_from_page(blocks: list[dict], page_text: str) -> list[str]:
    """Return the numbers on the page that are in no block at all.

    One- and two-digit numbers are left out: page numbers and note marks would hide the real losses. Spaces are
    ignored, because parsers split numbers differently.
    """
    found = " ".join(table_text(b) if b["type"] == "table" else b["text"] for b in blocks)
    known, squashed = {n.lstrip("-") for n in numbers(found)}, squash(found).replace(",", "")
    return sorted({n.lstrip("-") for n in numbers(page_text)
                   if len(n.lstrip("-")) > 2 and n.lstrip("-") not in known and n.lstrip("-") not in squashed})
