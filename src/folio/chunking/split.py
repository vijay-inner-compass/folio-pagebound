"""What the structure-aware and parent-child methods share: sections, whole tables, and cuts that lose nothing.

Covers FR-009, FR-010, FR-013 and plan section 3, with questions Q15 and Q16.
Adapted from the reference project. Changed: headings and footnotes repeated in a part are kept apart from the
original text, a footnote goes only to the rows that use it, and an unclear heading always starts a new section.

Both methods cut a table here, so they make exactly the same passages of it, and each is embedded only once.

A chunk is a dict: text (original words only), sources (its blocks), path (its section), part (1, 2, ... or None). A
chunk of a table also has rows (which rows it holds), above (headings repeated) and below (footnotes moved).
"""
import re

from ..parsing.tables import NOTE
from .even import BREAKS, _pieces, as_text, content
from .tokens import count

# Room for the labels of a table. They are bounded in labels/passages.py, apart from a long list of periods.
LABEL_ROOM = 500


def sections(blocks: list[dict]) -> list[dict]:
    """Return the sections in order. Each has its heading block or None, its body, main, starts_main and clear.

    Every heading starts a section. main is the main heading above it, or None if the level does not say. A footnote is
    left out of the body, because it travels with its table.
    """
    found = []
    for block in content(blocks):
        if block.get("footnote_of"):
            continue
        heading = block["type"] == "heading"
        if heading or not found or found[-1]["path"] != block["section_path"]:
            level = (block.get("heading_level") or {}).get("level", "unclear")
            path = block["section_path"]
            known = level == "main" or (level == "sub" and len(path) == 2)
            found.append({"heading": block if heading else None, "body": [], "path": path, "clear": level != "unclear",
                          "main": path[0] if known and path else None, "starts_main": heading and level == "main"})
        if not heading:
            found[-1]["body"].append(block)
    return found


def groups(section: dict) -> list[list[dict]]:
    """Return the body as groups: each table alone, and the paragraphs between tables together.

    The heading goes with the first group, so that it is never a passage without the words it introduces. A section
    that is only a heading gives one group with the heading.
    """
    result = []
    for block in section["body"]:
        if block["type"] == "table" or not result or result[-1][-1]["type"] == "table":
            result.append([])
        result[-1].append(block)
    if section["heading"]:
        result = [[section["heading"], *result[0]], *result[1:]] if result else [[section["heading"]]]
    return result


def text_chunks(blocks: list[dict], path: list[str], size: int) -> list[dict]:
    """Return chunks of paragraphs up to the size. A paragraph that is too long is cut between its sentences."""
    pieces = []
    for place, block in enumerate(blocks):
        # Room for the heading just above, so that it does not become a passage of its own.
        before = count(blocks[place - 1]["text"]) if place and blocks[place - 1]["type"] == "heading" else 0
        words, room = block["text"].strip(), size - before if before < size // 2 else size
        for start, end in _pieces(words, 0, room, BREAKS):
            pieces.append((words[start:end], block, "" if start else "\n\n"))
    parts, current = [], []

    def joined(some) -> str:
        """Return pieces as one text, with the same breaks as in the filing."""
        return "".join((gap if n else "") + words for n, (words, _, gap) in enumerate(some)).strip()

    for piece in pieces:
        if current and count(joined([*current, piece])) > size:
            parts.append(current)
            current = []
        current.append(piece)
    parts.append(current)
    return [{"text": joined(part), "sources": list({id(b): b for _, b, _ in part}.values()), "path": path,
             "part": number if len(parts) > 1 else None} for number, part in enumerate(parts, start=1)]


def _uses(rows: list[list[str]], note: str) -> bool:
    """Return True if one of the rows shows the mark of a footnote, such as "(1)" or "Cash1"."""
    mark, text = NOTE.match(note).group(1), " ".join(cell for row in rows for cell in row)
    bare = mark.strip("()")
    return mark in text or (bare.isdigit() and bool(re.search(rf"[A-Za-z]{bare}\b", text)))


def table_chunks(blocks: list[dict], path: list[str], longest: int) -> list[dict]:
    """Return a table as one chunk, or as several by rows if it is too long for the model.

    Takes the table, with the heading just above it if there is one. One row is never cut. If it is too long alone,
    the check before sending stops it, so nothing is cut silently.
    """
    table, limit = blocks[-1], longest - LABEL_ROOM
    above = "\n\n".join(b["text"].strip() for b in blocks[:-1])
    notes, rows = [note["text"] for note in table["footnotes"]], table["rows"]
    chunk = {"sources": blocks, "path": path}

    def first(words: str) -> str:
        """Return the words with the heading of the section above them."""
        return "\n\n".join(filter(None, (above, words)))

    whole = first("\n".join([as_text(table), *notes]))
    if count(whole) <= limit:
        return [{**chunk, "text": whole, "part": None, "rows": range(len(rows)), "above": "", "below": ""}]
    headings = as_text({**table, "rows": []})
    fixed = count("\n".join([first(headings), *notes]))
    parts, start = [], 0
    for end in range(1, len(rows) + 1):
        if end == len(rows) or fixed + count(as_text({**table, "columns": [], "rows": rows[start:end + 1]})) > limit:
            parts.append(range(start, end))
            start = end
    used = {note: [part for part in parts if _uses([rows[r] for r in part], note)] for note in notes}
    made = []
    for number, part in enumerate(parts, start=1):
        words = as_text({**table, "columns": [], "rows": [rows[r] for r in part]})
        # A footnote that no row names may belong to the title or to all rows, so every part carries it.
        below = "\n".join(note for note in notes if part in used[note] or not used[note])
        made.append({**chunk, "text": first("\n".join(filter(None, (headings, words)))) if number == 1 else words,
                     "sources": blocks if number == 1 else [table], "part": number, "rows": part,
                     "above": headings if number > 1 else "", "below": below})
    return made
