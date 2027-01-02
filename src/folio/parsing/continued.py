"""Join a table that continues on the next page, but only when the link is clear.

Covers FR-010 and FR-011, and plan question Q3.
Adapted from the reference project. Changed: the same layout is no longer enough. The second part must repeat the
title or say "continued". Without that, both parts are flagged and nothing is carried forward.
"""
import re
from collections import defaultdict

from ..records.store import UNCLEAR_LINK
from .page_text import squash

CONTINUED = re.compile(r"\W*\b(?:continued|cont['’]?d|cont\.)\W*", re.I)


# A page header stands in the top or bottom fifth of a page, and moves by less than 4% of the height between pages.
EDGE = 0.2
NEARLY = 0.04
HEADER_PAGES = 3


def mark_headers(pages: list[list[dict]]) -> None:
    """Mark each heading that is printed in nearly the same place, at the top or bottom, on three or more pages.

    Sets repeated on those blocks only. They name the section or the filing, not a table. The same words in another
    place are a real heading. Without a known place, a heading is not marked, because that would be a guess.

    An ordinary line on three or more pages is marked wherever it stands. "See the notes" follows each table, at any
    height, and is never the title of a section.
    """
    seen, lines = defaultdict(list), defaultdict(list)
    for number, page in enumerate(pages):
        for block in page:
            if block["type"] not in ("heading", "page_header", "paragraph") or len(block["text"]) >= 160:
                continue
            lines[squash(block["text"])].append((number, block))
            if not block.get("box"):
                continue
            top, bottom = (block["box"][edge] / block["page_height"] for edge in (1, 3))
            if top <= EDGE:
                seen[squash(block["text"]), "top"].append((top, number, block))
            elif bottom >= 1 - EDGE:
                seen[squash(block["text"]), "bottom"].append((bottom, number, block))
    for found in seen.values():
        for lowest, _, _ in found:
            near = [(number, block) for place, number, block in found if 0 <= place - lowest <= NEARLY]
            if len({number for number, _ in near}) >= HEADER_PAGES:
                for _, block in near:
                    block["repeated"] = True
    for found in lines.values():
        if len({number for number, _ in found}) >= HEADER_PAGES:
            for _, block in found:
                if block["type"] != "heading":
                    block["repeated"] = True


def _headers(page: list[dict]) -> set[str]:
    """Return the words on a page that are repeated on other pages, as mark_headers() found them."""
    return {squash(b["text"]) for b in page if b.get("repeated")}


def _content(page: list[dict]) -> list[dict]:
    """Return a page without repeated headers and lines, footers and page numbers."""
    return [b for b in page if b["type"] == "table" or (
        b["type"] not in ("page_header", "page_footer") and not b.get("repeated")
        and not re.fullmatch(r"\W*(?:page\s*)?(?:[A-Z]-?)?\d{0,3}\W*", b["text"], re.I))]


def _plain(title: str) -> str:
    """Return a title without "continued", for comparing."""
    return squash(CONTINUED.sub(" ", title))


def link(pages: list[list[dict]]) -> None:
    """Join or flag the last table of each page and the first table of the next. Changes the tables in place.

    Takes the blocks of every page in order. A joined part lists both pages and says what was carried. A part that
    may continue, but does not say so, gets a flag and keeps only what its own page shows.
    """
    mark_headers(pages)
    for before, after in zip(pages, pages[1:]):
        first, second = _content(before), _content(after)
        tables = [b for b in second if b["type"] == "table"]
        if not first or first[-1]["type"] != "table" or not tables:
            continue
        old, new = first[-1], tables[0]
        if len(second[:second.index(new)]) > 3:
            continue  # too much text before the table for it to be the next part
        title = "" if squash(new["title"]) in _headers(after) else new["title"]
        own = (old.get("carried") or {}).get("title") or ("" if squash(old["title"]) in _headers(before) else old["title"])
        repeated = bool(title) and _plain(title) == _plain(own)
        marked = bool(CONTINUED.search(title)) and (repeated or not _plain(title))
        starts_page = second[0] is new or repeated
        if repeated or marked:
            if len(old["columns"]) == len(new["columns"]):
                _carry(old, new, own)
            else:
                _flag(old, new)
        elif starts_page and not title:
            _flag(old, new)


def _flag(old: dict, new: dict) -> None:
    """Flag both parts, because a reader of either one may miss the other."""
    for part in (old, new):
        if UNCLEAR_LINK not in part["reasons"]:
            part["reasons"].append(UNCLEAR_LINK)


def _carry(old: dict, new: dict, title: str) -> None:
    """Copy the title and any missing headings to the second part, and record the page they came from.

    "carried" lets the label show them as added text, because they are not printed on the second page.
    """
    missing = not any(new["columns"])
    new["carried"] = {"page": old["pages"][0], "title": title, "columns": missing}
    if missing:
        new["columns"] = old["columns"]
    new["title_lines"] = list(dict.fromkeys(new.get("title_lines", []) + old.get("title_lines", [])))
    new["pages"] = sorted({*old["pages"], *new["pages"]})
    new["table_id"] = old.get("table_id", old["id"])
