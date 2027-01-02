"""Build one filing from the saved pages of both parsers.

Covers FR-009 to FR-011, FR-027 and FR-060, and plan questions Q6 and Q16.
Adapted from the reference project, in part. Changed: a doubtful table is read again by the fallback parser, both
readings are kept, and heading levels come from a separate rule and not from a list of known headings.
"""
from collections import Counter

from ..labels import units
from ..records.store import MISSING_NUMBER, NO_HEADING, NO_TEXT, REBUILT, TWO_AMOUNTS, UNIT_CONFLICT, UNIT_UNCLEAR
from . import continued, doubt, headings, repair, tables
from .page_text import squash

READ = {"docling": tables.from_docling, "pdfplumber": tables.from_pdfplumber}


def build(load, page_count: int, choice: dict) -> dict:
    """Return the blocks of a filing in order, and its flags.

    Takes load(parser, page), which returns a saved page or None if that parser failed; the number of pages; and
    the settings for the filing type, which name the parser and the fallback. Each flag has page, table_id and reason.
    """
    flags, pages, saved = [], [], []
    for number in range(1, page_count + 1):
        plumber = load("pdfplumber", number)  # always needed: its words are compared with every table
        first = plumber if choice["parser"] == "pdfplumber" else load(choice["parser"], number)
        found = READ[choice["parser"]](first, number) if first else []
        if not found:
            other = load(choice["fallback_parser"], number)
            found = READ[choice["fallback_parser"]](other, number) if other else []
        if not any(b["text"].strip() for b in found):
            flags.append({"page": number, "table_id": "", "reason": NO_TEXT})
        elif plumber and doubt.lost_from_page(found, plumber["text"]):
            flags.append({"page": number, "table_id": "", "reason": MISSING_NUMBER})
        if any(b["type"] == "paragraph" and doubt.table_as_text(b["text"]) for b in found):
            flags.append({"page": number, "table_id": "", "reason": NO_HEADING})
        pages.append(found)
        saved.append(plumber)
    continued.link(pages)  # before the checks, so that carried headings are not reported as missing
    for number, page in enumerate(pages, start=1):
        words = saved[number - 1]["words"] if saved[number - 1] else None
        for place, block in enumerate(page):
            if block["type"] == "table":
                page[place] = _settle(block, words, load, number, choice)
                flags += [{"page": number, "table_id": block["id"], "reason": r} for r in page[place]["reasons"]]
    _add_sections(pages, saved)
    return {"blocks": [block for page in pages for block in page], "flags": flags}


def _settle(table: dict, words, load, page: int, choice: dict) -> dict:
    """Return the reading of a table that analysts see, with its reasons, units and the other reading.

    The fallback's reading is shown only if it passes every check. If not, the default's is shown. The reasons stay
    in both cases, because a second parser that looks right is not proof.

    Merged rows are split first, because that changes the least. A reading that was rebuilt gets a flag that says so, and
    the reading before the change is kept as the other one.
    """
    doubts = doubt.check(table, words)
    shown, table["other_reading"] = table, None
    split = repair.split_rows(table, words) if TWO_AMOUNTS in doubts and words else None
    remaining = doubt.check(split, words) if split else []
    if split and not set(remaining) <= set(doubts) - {TWO_AMOUNTS}:
        split = None
    if split:
        shown = {**split, "other_reading": {key: table[key] for key in ("parser", "columns", "rows", "raw_rows")}}
    if doubts and not (split and not remaining) and table["parser"] != choice["fallback_parser"]:
        other = _same_place(table, load(choice["fallback_parser"], page), page, choice["fallback_parser"])
        if other:
            if table.get("carried", {}).get("columns") and not any(other["columns"]):
                other["columns"] = table["columns"]
            # Compare over the whole area of both readings. Half a table can look clean within its own edges.
            whole = {**other, "box": _around(table["box"], other["box"])}
            kept = {key: table[key] for key in ("parser", "columns", "rows", "raw_rows")}
            second = {key: other[key] for key in ("parser", "columns", "rows", "raw_rows", "text", "uncertain_rows")}
            if doubt.check(whole, words):
                table["other_reading"] = {key: second[key] for key in kept}
            else:
                shown = {**table, **second, "other_reading": kept}
    found = units.find(shown)
    shown["units"] = found
    shown["reasons"] = list(dict.fromkeys(
        shown["reasons"] + doubts + ([UNIT_CONFLICT] if found["conflict"] else [])
        + ([UNIT_UNCLEAR] if found["unclear"] else []) + ([REBUILT] if shown.get("rebuilt") else [])))
    return shown


def _around(a: list[float], b: list[float]) -> list[float]:
    """Return the smallest box that holds both boxes."""
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _same_place(table: dict, saved: dict | None, page: int, parser: str) -> dict | None:
    """Return the fallback's table that covers most of the same area, or None if there is none.

    It takes over the title, the texts above and the notes, because those were found with the headings in place.
    """
    if not saved or not table["box"]:
        return None
    best, most = None, 0.5  # less than half in common is probably another table
    for other in (b for b in READ[parser](saved, page) if b["type"] == "table" and b["box"]):
        a, b = table["box"], other["box"]
        shared = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
        smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
        if shared / smaller > most:
            best, most = other, shared / smaller
    return best and {**best, **{key: table[key] for key in ("title", "before", "title_lines", "footnotes")}}


# --- Sections --------------------------------------------------------------

def _add_sections(pages: list[list[dict]], saved: list[dict | None]) -> None:
    """Give every block its section path and heading level. Changes the blocks in place.

    The first time a repeated page header appears, it is a real heading. After that it only repeats, and would cut a
    section into pieces at every page. continued.link() has marked them.
    """
    used = set()
    body_size = _body_size(saved)
    main = sub = None
    current = {"level": "unclear", "basis": None}
    for page, plumber in zip(pages, saved):
        for place, block in enumerate(page):
            text = squash(block["text"])
            if block["type"] == "heading" and block.get("repeated") and text in used:
                block["type"] = "page_header"
            elif block["type"] == "heading":
                used.add(text)
                block["first"] = not any(b["type"] in ("heading", "paragraph", "table") for b in page[:place])
                level, basis = _level(block, plumber, body_size)
                current = {"level": level, "basis": basis}
                if level == "main":
                    main, sub = block["text"], None
                elif level == "sub":
                    sub = block["text"]
                else:
                    # The sections around an unclear heading are unclear too, so no main heading is shown (Q16).
                    main, sub = None, f"{block['text']} (level unclear)"
            block["section_path"] = [part for part in (main, sub) if part]
            block["heading_level"] = current


def _body_size(saved: list[dict | None]) -> float | None:
    """Return the font size used by most of the text in the filing, or None if no text was found."""
    sizes = Counter()
    for page in saved:
        for line in (page or {}).get("lines", []):
            sizes[line["size"]] += len(line["text"])
    return sizes.most_common(1)[0][0] if sizes else None


def _level(block: dict, plumber: dict | None, body_size: float | None) -> tuple[str, str | None]:
    """Return the level from the heading rule, with the position and font that pdfplumber found for the heading.

    Docling's own position is not used. It can have another scale than the page, which would look like an indent.
    """
    wanted = squash(block["text"])
    line = next((item for item in (plumber or {}).get("lines", [])
                 if len(squash(item["text"])) > 2 and wanted.startswith(squash(item["text"]))), None)
    font = line["font"].lower() if line else ""
    return headings.level({
        "text": block["text"], "first": block["first"], "left": line["x0"] if line else None,
        "right": line["x1"] if line else None, "margin": _margin(plumber), "page_width": (plumber or {}).get("width"),
        "size": line["size"] if line else None, "bold": "bold" in font, "italic": "italic" in font or "oblique" in font,
        "body_size": body_size})


def _margin(plumber: dict | None) -> float | None:
    """Return where the text of a page starts at the left: the leftmost place where two or more lines begin.

    One line alone can be a page number or a mark outside the text.
    """
    starts = Counter(round(line["x0"]) for line in (plumber or {}).get("lines", []))
    return min((x for x, count in starts.items() if count > 1), default=None)
