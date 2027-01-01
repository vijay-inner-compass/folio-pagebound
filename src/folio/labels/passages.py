"""Build the passages that are searched: the original text, and its labels kept apart from it.

Covers FR-007 to FR-010, FR-018, FR-065 and FR-066, rule III, and data-model.md Passage.
Adapted from the reference project. Changed: a table shows its own periods and text shows the "Filing year", every
unit is listed, and one chunk can carry the labels of several tables.
"""
import re

from ..chunking import even
from ..parsing.doubt import FIGURE
from . import facts as find_facts
from . import units

IN_WORDS = re.compile(r"\d\s?(?:thousand|million|billion|crores?|lakhs?)\b", re.I)
# Who found the company. It is stored and shown with every result, but never embedded (FR-073).
FOUND_BY_FOLIO = "Found by Folio"
CONFIRMED_BY_A_PERSON = "Confirmed by a person"
# Labels must stay shorter than the passage itself, or every passage of a filing would look alike to the model.
LONGEST_TITLE = 160
LONGEST_HEADINGS = 300


def build(blocks: list[dict], facts: dict, file_id: str, settings_version: str, options: dict) -> list[dict]:
    """Return the passages of a filing, in order, with every field that data-model.md asks for.

    Takes the assembled blocks, the facts of the filing, its ID, the settings version, and the settings for its
    type. Raises ValueError if the company is missing, because the filing must then go to a person. Facts that were
    not found stay None or empty, and are shown as "not stated". facts may hold company_source. Without it, Folio found
    the company itself.
    """
    if not facts["company"]:
        raise ValueError("No company was found, so the filing needs review")
    chunking = options["chunking"]
    if chunking["method"] != "even":
        raise NotImplementedError(f"The chunking method {chunking['method']} is not built yet")
    made = []
    for position, chunk in enumerate(even.cut(blocks, chunking["size"], chunking["overlap"]), start=1):
        passage = _describe(chunk, facts)
        passage.update(record_id=f"{file_id}-{settings_version}-{position:05d}", file_id=file_id,
                       settings_version=settings_version, position=position, part=None, parent_id=None)
        passage["embedded_text"] = passage["original_text"]
        if options["labels"]["embedded"]:
            passage["embedded_text"] = f"{passage['added_text']}\n\n{passage['original_text']}"
        made.append(passage)
    return made


def _describe(chunk: dict, facts: dict) -> dict:
    """Return the fields of one passage that come from its text and its source blocks."""
    sources = chunk["sources"]
    tables = [_table_facts(b, facts) for b in sources if b["type"] == "table"]
    texts = [b for b in sources if b["type"] != "table"]
    scopes = [t["scope"] for t in tables] + [find_facts.scope(b)[0] for b in texts]
    found_units = [u for t in tables for u in t["units"]] + units.in_text(" ".join(b["text"] for b in texts))
    notes = [note for b in sources if b["type"] == "table" for note in b["footnotes"]]
    pages = {p for b in sources for p in b["pages"]} | {note["page"] for note in notes}
    passage = {
        "original_text": chunk["text"],
        "kind": "table" if tables else "commentary",
        "pages": sorted(pages),
        "section_path": sources[0]["section_path"],
        "heading_level": sources[0].get("heading_level") or {"level": "unclear", "basis": None},
        "company": facts["company"], "company_source": facts.get("company_source", FOUND_BY_FOLIO),
        "filing_year": facts["filing_year"], "filing_date": facts["filing_date"],
        "currency": facts["currency"],
        "periods": _unique(p for t in tables for p in t["periods"]),
        "units": _unique(found_units), "scope": _unique(s for s in scopes if s),
        "contains_a_figure": bool(FIGURE.search(chunk["text"]) or IN_WORDS.search(chunk["text"])),
        "tables": tables, "table_id": tables[0]["table_id"] if tables else None,
        "has_footnotes": bool(notes), "footnote_pages": sorted({note["page"] for note in notes}),
        "parsers": _unique(b["parser"] for b in sources),
    }
    passage["added_text"] = _labels(passage, bool(texts))
    return passage


def _unique(values) -> list:
    """Return the values without repeats, in their first order."""
    return list(dict.fromkeys(values))


def _table_facts(table: dict, facts: dict) -> dict:
    """Return what a label and a reader need to know about one table."""
    found = table["units"]
    own = []
    for r, row in enumerate(table["rows"]):
        for c in range(1, len(row)):
            unit = units.of(found, r, c)
            if re.search(r"\d", row[c]) and unit != found["main"]:
                column = " ".join(table["columns"][c]) if c < len(table["columns"]) else ""
                own.append({"row": row[0], "column": column, "unit": unit or "not stated"})
    return {"table_id": table["table_id"], "title": table["title"], "periods": find_facts.table_periods(table),
            "main_unit": found["main"], "main_unit_from": found["main_from"], "units": found["found"], "own_units": own,
            "currency": facts["currency"], "scope": find_facts.scope(table)[0], "scope_from": find_facts.scope(table)[1],
            "carried": table.get("carried"), "headings": even.as_text({**table, "carried": None, "rows": []})}


def _labels(passage: dict, has_text: bool) -> str:
    """Return the added text: only facts found in the filing, and "not stated" for the period of a table.

    The filing's year is given only when the passage holds ordinary text. Beside a table of another year, it
    would be read as the period of the figures.
    """
    lines = [f"Company: {passage['company']}"]
    if has_text and passage["filing_year"]:
        lines[0] += f" | Filing year: {passage['filing_year']}"
    if passage["section_path"]:
        lines.append("Section: " + " > ".join(part[:LONGEST_TITLE] for part in passage["section_path"]))
    for table in passage["tables"]:
        title = f"Table: {table['title'][-LONGEST_TITLE:]} | " if table["title"] else ""
        lines.append(f"{title}Table periods: {'; '.join(table['periods']) or 'not stated'}")
        if table["carried"]:
            words = ": ".join(filter(None, (table["carried"]["title"],
                                            table["headings"] if table["carried"]["columns"] else "")))
            lines.append(f"From page {table['carried']['page']}: {words[:LONGEST_HEADINGS]}")
    if passage["units"]:
        lines.append("Units: " + "; ".join(passage["units"]))
    if passage["scope"]:
        lines.append("Scope: " + "; ".join(passage["scope"]))
    return "\n".join(lines)
