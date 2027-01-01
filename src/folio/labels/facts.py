"""Find the facts that a label needs: company, filing year, filing date, currency, periods and scope.

Covers FR-007, FR-012, FR-016, FR-066 and SC-015, and data-model.md Filing and Passage.
Adapted from the reference project. Changed: the company keeps the filing's spelling, the filing's year and a table's
periods are separate facts, and a fact that is not found is None. No AI model is used, so nothing can be invented.
"""
import re
from collections import Counter

from ..parsing.page_text import CURRENCY_SIGNS

MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE = rf"(?:{MONTH}\s+\d{{1,2}},?\s+(?:19|20)\d\d|\d{{1,2}}\s+{MONTH},?\s+(?:19|20)\d\d)"
COMPANY = re.compile(r"([A-Z][\w&.,'’ -]{1,60}?(?:,?\s(?:Inc|INC|Corp|CORP|Ltd|LTD)\b\.?|\s(?:Corporation|CORPORATION"
                     r"|Plc|PLC|plc|Limited|LIMITED|LLC|N\.V\.)))(?!\w)")
YEAR_END = re.compile(rf"(?:year|period|quarter)\s+ended:?\s+(?:{MONTH}\s+\d{{1,2}},?|\d{{1,2}}\s+{MONTH},?)\s+((?:19|20)\d\d)", re.I)
SIGNED_ON = re.compile(rf"\bdated?:?\s*({DATE})", re.I)

LENGTH = r"(?:(?:for\s+the\s+)?(?:(?:three|six|nine|twelve)\s+months|(?:52|53)\s+weeks|(?:fiscal\s+)?years?|quarters?|period)\s+ended\s+)"
# A year in the name of a loan or a plan is not the period of the figures ("2029 Notes", "due 2031").
PERIOD = re.compile(rf"(?<!due )(?<!due in )({LENGTH}?(?:{MONTH}\s+\d{{1,2}},?\s+|\d{{1,2}}\s+{MONTH},?\s+)?"
                    rf"(?:\b(?:fiscal|FY|Q[1-4])\s?|\b)(?:19|20)\d\d)\b(?!\s+(?:\w+\s+)?(?:Notes?|Plan|Credit|Loan|Bonds?)\b)", re.I)
# "FY23", "Q4FY23" or "FY2023-24". Which months it covers is not said, so it is never turned into a full year.
SHORT_YEAR = re.compile(r"FY\s?['’]?(?:\d\d(?!\d)|(?:19|20)\d\d\s?[-–/]\s?\d\d(?!\d))", re.I)


def filing_facts(blocks: list[dict]) -> dict:
    """Return company, filing_year, filing_date and currency from the filing's own words. None means not found.

    The caller must send a filing without a company to review (data-model.md).
    """
    return {"company": find_company(blocks)[0], "filing_year": _filing_year(blocks), "filing_date": _filing_date(blocks),
            "currency": _currency(" ".join(b["text"] for b in blocks))}


def find_company(blocks: list[dict]) -> tuple[str | None, str]:
    """Return the company's name as the filing spells it, and why. None means that the filing needs review.

    There are two ways to be sure. The name stands just above "Exact name of registrant", as on a US cover page. Or
    the first three pages and the headings both name the same company more often than any other. A name that is only
    used often may be a customer or a bank, so anything else goes to a person.
    """
    for place, block in enumerate(blocks):
        cue = re.search(r"\(?exact name of (?:the )?registrant", block["text"], re.I)
        if cue:
            above = block["text"][:cue.start()].strip() or (blocks[place - 1]["text"].strip() if place else "")
            name = above.split("\n")[-1].strip()
            if name and len(name) <= 100:
                return name, "registrant line"
    early = [b for b in blocks if b["page"] <= 3 and b["type"] != "table"]
    headings = [b for b in blocks if b["type"] in ("heading", "page_header")]
    name, heading = _leader(companies_in(early)), _leader(companies_in(headings))
    if not name or not heading:
        return None, f"no company is named most often {'in the headings' if name else 'on the first pages'}"
    if _core(name) != _core(heading):
        return None, "the first pages and the headings name different companies"
    if len({id(b) for b in early + headings if any(_same(n, name) for n in COMPANY.findall(b["text"]))}) < 2:
        return None, "only one heading names the company"  # it cannot agree with itself
    return name, "first pages and headings agree"


def companies_in(blocks: list[dict]) -> dict[str, int]:
    """Return each company named in the blocks and how often, the most used first. Other spellings count as the same.

    "To the Shareholders of Halden Foods Ltd" counts for "Halden Foods Ltd" if that name also stands alone.
    """
    counts = Counter()
    for name in sorted((n.strip() for b in blocks for n in COMPANY.findall(b["text"])), key=len):
        counts[next((known for known in counts if _same(name, known)), name)] += 1
    return dict(counts.most_common())


def _same(text: str, name: str) -> bool:
    """Return True if the text is the name in any spelling, or ends with it after a joining word such as "of"."""
    endings = [text[word.end():] for word in re.finditer(r"\b(?:of|and|the|by|for|to|with|between)\s+", text, re.I)]
    return _core(name) in map(_core, [text, *endings])


def _leader(names: dict[str, int]) -> str | None:
    """Return the company named most often. None if there is none, or if another is named as often."""
    ranked = [*names.items()]
    return ranked[0][0] if ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]) else None


def _core(name: str) -> str:
    """Return a name without case, spaces, punctuation and its ending, for comparing "Foods, Inc." with "FOODS INC"."""
    name = re.sub(r",?\s(?:inc|corp|ltd|corporation|plc|limited|llc|n\.v)\.?\s*$", "", name.strip(), flags=re.I)
    return re.sub(r"[\W_]+", "", name).lower()


def _filing_year(blocks: list[dict]) -> str | None:
    """Return the year that the filing covers: from its first pages if stated there, or else the year named most.

    None if only a short year such as "FY23" says what the filing covers. A full year beside it may be an earlier one.
    """
    for group in ([b for b in blocks if b["page"] <= 3], blocks):
        if any(SHORT_YEAR.search(b["text"]) for b in group if b["type"] != "table"):
            return None
        years = Counter(year for b in group if b["type"] != "table" for year in YEAR_END.findall(b["text"]))
        if years:
            return years.most_common(1)[0][0]
    return None


def _filing_date(blocks: list[dict]) -> str | None:
    """Return the date beside the signatures. None if there is no date, or if the dates differ."""
    pages = {b["page"] for b in blocks if re.search(r"\bsignatures?\b", b["text"], re.I)}
    dates = {re.sub(r"\s+", " ", date) for b in blocks if b["page"] in pages for date in SIGNED_ON.findall(b["text"])}
    return dates.pop() if len(dates) == 1 else None


def _currency(text: str) -> str | None:
    """Return the main currency. None if no sign is found, or if no sign is clearly used most.

    "$" is called USD only if the filing mentions the United States, and "Rs" is called INR only if it mentions India,
    because other countries use them too. A sign without a known name is returned as printed.
    """
    signs = Counter(c for c in text if c in CURRENCY_SIGNS)
    signs["Rs"] = len(re.findall(r"(?<![A-Za-z])Rs(?![A-Za-z])", text))
    if signs["₹"] or re.search(r"\bIndian?\b", text, re.I):
        signs["₹"] += signs.pop("Rs")  # both are Indian rupees
    (first, most), (_, second) = [*signs.most_common(2), ("", 0), ("", 0)][:2]
    if not most or most < 2 * second:
        return None
    if first == "$":
        return "USD" if re.search(r"united states|u\.\s?s\.", text, re.I) else "$"
    return {"£": "GBP", "€": "EUR", "₹": "INR"}.get(first, first)


def _year_rows(table: dict) -> list[str]:
    """Return the row names that are only a year, such as "2023" or "FY23"."""
    return [row[0] for row in table["rows"] if row and (re.fullmatch(r"\W*(?:19|20)\d\d\W*", row[0])
                                                        or SHORT_YEAR.fullmatch(row[0].strip()))]


def short_years(table: dict) -> bool:
    """Return True if the table gives a period only as a short year, such as "FY23".

    A short year in the title does not count if the headings give full years.
    """
    headings, title = " ".join(" ".join(parts) for parts in table["columns"]), [table["title"], *table.get("title_lines", [])]
    if SHORT_YEAR.search(" ".join([headings, *_year_rows(table)])):
        return True
    return bool(SHORT_YEAR.search(" ".join(title))) and not PERIOD.search(headings)


def table_periods(table: dict) -> list[str]:
    """Return the periods of a table as printed, from its own headings or title. An empty list means not found.

    Headings come first, then the title, then years that are row names. The filing's year is never used here: a
    filing for 2022 also holds tables for 2021. With a short year such as "FY23", no period is given at all: a full
    year beside it would look like the period of every figure.
    """
    if short_years(table):
        return []
    places = ([" ".join(parts) for parts in table["columns"]],
              [table["title"], *table.get("title_lines", [])],
              _year_rows(table))
    for texts in places:
        found = list(dict.fromkeys(re.sub(r"\s+", " ", match).strip() for text in texts for match in PERIOD.findall(text)))
        if found:
            # Leave out a bare year that a fuller period already names.
            return [p for p in found if not (len(p) == 4 and any(p in other and p != other for other in found))]
    return []


CONSOLIDATED = re.compile(r"\bconsolidated\b", re.I)
COMPANY_ONLY = re.compile(r"\b(?:parent\s+)?company(?:[- ]only)?\s+(?:statements?|balance\s+sheets?|income\s+statement)\b"
                          r"|\b(?:parent|company)[- ](?:company[- ])?only\b", re.I)


GROUP = re.compile(r"\bgroup\b", re.I)


def scope_in(text: str) -> str | None:
    """Return "Consolidated" or "Company" if the text states one of them. None if it states neither, or both.

    "Group" is never the company alone, so a text that names both the group and the company gives None.
    """
    group, company = CONSOLIDATED.search(text), COMPANY_ONLY.search(text)
    if bool(group) == bool(company) or (company and GROUP.search(text)):
        return None
    return "Consolidated" if group else "Company"


def scope(block: dict) -> tuple[str | None, str | None]:
    """Return the scope of a table or text, and where it was stated: "title" or "section". Both None if not stated.

    The nearest statement counts: first the title, then the sub-heading, then the main heading. Once "Group" is
    named, a "Company" further away is not used. Columns for both the group and the company give no single scope.
    """
    parts = {re.sub(r"^the\s+", "", part.strip().lower()) for column in block.get("columns", []) for part in column}
    if {"group", "company"} <= parts:
        return None, None
    group_named = "group" in parts
    places = [(text, "title") for text in [block.get("title", ""), *block.get("title_lines", [])]]
    places += [(text, "section") for text in reversed(block.get("section_path", []))]
    for text, place in places:
        group_named = group_named or bool(GROUP.search(text))
        if CONSOLIDATED.search(text) or COMPANY_ONLY.search(text):
            found = scope_in(text)
            return (found, place) if found and not (found == "Company" and group_named) else (None, None)
    return None, None
