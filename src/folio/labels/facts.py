"""Find the facts that a label needs: company, filing year, filing date, currency, periods and scope.

Covers FR-007, FR-012, FR-016, FR-066 and SC-015, and data-model.md Filing and Passage.
Adapted from the reference project. Changed: the company keeps the filing's spelling, the filing's year and a table's
periods are separate facts, and a fact that is not found is None. No AI model is used, so nothing can be invented.
"""
import re
from collections import Counter

MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE = rf"(?:{MONTH}\s+\d{{1,2}},?\s+(?:19|20)\d\d|\d{{1,2}}\s+{MONTH},?\s+(?:19|20)\d\d)"
COMPANY = re.compile(r"([A-Z][\w&.,'’ -]{1,60}?(?:,?\s(?:Inc|INC|Corp|CORP|Ltd|LTD)\b\.?|\s(?:Corporation|CORPORATION"
                     r"|Plc|PLC|plc|Limited|LIMITED|LLC|N\.V\.)))(?!\w)")
YEAR_END = re.compile(rf"(?:year|period|quarter)\s+ended:?\s+(?:{MONTH}\s+\d{{1,2}},?|\d{{1,2}}\s+{MONTH},?)\s+((?:19|20)\d\d)", re.I)
SIGNED_ON = re.compile(rf"\bdated?:?\s*({DATE})", re.I)

LENGTH = r"(?:(?:for\s+the\s+)?(?:(?:three|six|nine|twelve)\s+months|(?:52|53)\s+weeks|(?:fiscal\s+)?years?|quarters?|period)\s+ended\s+)"
# A year in the name of a loan or a plan is not the period of the figures ("2029 Notes", "due 2031").
PERIOD = re.compile(rf"(?<!due )(?<!due in )({LENGTH}?(?:{MONTH}\s+\d{{1,2}},?\s+|\d{{1,2}}\s+{MONTH},?\s+)?"
                    rf"(?:\b(?:fiscal|FY|Q[1-4])\s?)?\b(?:19|20)\d\d)\b(?!\s+(?:\w+\s+)?(?:Notes?|Plan|Credit|Loan|Bonds?)\b)", re.I)


def filing_facts(blocks: list[dict]) -> dict:
    """Return company, filing_year, filing_date and currency from the filing's own words. None means not found.

    The caller must send a filing without a company to review (data-model.md).
    """
    return {"company": _company(blocks), "filing_year": _filing_year(blocks), "filing_date": _filing_date(blocks),
            "currency": _currency(" ".join(b["text"] for b in blocks))}


def _company(blocks: list[dict]) -> str | None:
    """Return the company's name as the filing spells it.

    A US cover page prints the name just above "Exact name of registrant", which is the surest place. Otherwise the
    name used most often in headings is taken, because a name used once may be a customer or a bank.
    """
    for place, block in enumerate(blocks):
        cue = re.search(r"\(?exact name of (?:the )?registrant", block["text"], re.I)
        if cue:
            above = block["text"][:cue.start()].strip() or (blocks[place - 1]["text"].strip() if place else "")
            name = above.split("\n")[-1].strip()
            if name and len(name) <= 100:
                return name
    names = Counter(match.group(1).strip() for b in blocks if b["type"] in ("heading", "page_header")
                    for match in [COMPANY.search(b["text"])] if match)
    if not names:
        names = Counter(m.strip() for b in blocks if b["type"] == "paragraph" and b["page"] <= 3
                        for m in COMPANY.findall(b["text"]))
    spellings = Counter()
    for name, count in names.items():
        spellings[name.lower()] += count  # the same name in capitals is the same company
    if not spellings:
        return None
    best = spellings.most_common(1)[0][0]
    return max((n for n in names if n.lower() == best), key=lambda n: names[n])


def _filing_year(blocks: list[dict]) -> str | None:
    """Return the year that the filing covers: from its first pages if stated there, or else the year named most."""
    for group in ([b for b in blocks if b["page"] <= 3], blocks):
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

    "$" is called USD only if the filing mentions the United States, because other countries use "$" too.
    """
    signs = Counter({sign: text.count(sign) for sign in "$£€"})
    (first, most), (_, second) = signs.most_common(2)
    if not most or most < 2 * second:
        return None
    if first == "$":
        return "USD" if re.search(r"united states|u\.\s?s\.", text, re.I) else "$"
    return {"£": "GBP", "€": "EUR"}[first]


def table_periods(table: dict) -> list[str]:
    """Return the periods of a table as printed, from its own headings or title. An empty list means not found.

    Headings come first, then the title, then years that are row names. The filing's year is never used here: a
    filing for 2022 also holds tables for 2021.
    """
    places = ([" ".join(parts) for parts in table["columns"]],
              [table["title"], *table.get("title_lines", [])],
              [row[0] for row in table["rows"] if row and re.fullmatch(r"\W*(?:19|20)\d\d\W*", row[0])])
    for texts in places:
        found = list(dict.fromkeys(re.sub(r"\s+", " ", match).strip() for text in texts for match in PERIOD.findall(text)))
        if found:
            # Leave out a bare year that a fuller period already names.
            return [p for p in found if not (len(p) == 4 and any(p in other and p != other for other in found))]
    return []


CONSOLIDATED = re.compile(r"\bconsolidated\b", re.I)
COMPANY_ONLY = re.compile(r"\b(?:parent\s+)?company(?:[- ]only)?\s+(?:statements?|balance\s+sheets?|income\s+statement)\b"
                          r"|\b(?:parent|company)[- ](?:company[- ])?only\b", re.I)


def scope_in(text: str) -> str | None:
    """Return "Consolidated" or "Company" if the text states one of them. None if it states neither, or both."""
    group, company = CONSOLIDATED.search(text), COMPANY_ONLY.search(text)
    if bool(group) == bool(company):
        return None
    return "Consolidated" if group else "Company"


def scope(block: dict) -> tuple[str | None, str | None]:
    """Return the scope of a table or text, and where it was stated: "title" or "section". Both None if not stated.

    The nearest statement counts: first the title, then the sub-heading, then the main heading.
    """
    for text in [block.get("title", ""), *block.get("title_lines", [])]:
        if CONSOLIDATED.search(text) or COMPANY_ONLY.search(text):
            found = scope_in(text)
            return (found, "title") if found else (None, None)
    for text in reversed(block.get("section_path", [])):
        if CONSOLIDATED.search(text) or COMPANY_ONLY.search(text):
            found = scope_in(text)
            return (found, "section") if found else (None, None)
    return None, None
