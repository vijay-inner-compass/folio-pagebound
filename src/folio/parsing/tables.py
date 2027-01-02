"""Turn the output of either parser into the same simple blocks of text and tables.

Covers FR-009 and FR-010, rule III, and data-model.md Table.
Adapted from the reference project. Changed: units are found elsewhere, footnotes are linked to their table, pages
with two columns keep the parser's order, a title must look like a title, and boxes are measured the same way for
both parsers.

A block is a dict: id, type (heading, paragraph, table, page_header, page_footer), text, page, pages, position, parser,
box [left, top, right, bottom] from the top of the page, page_height in the same scale, reasons, section_path.
A table also has: table_id, title, before (up to three texts above it, nearest first), title_lines, columns (a list of
heading parts for each column), rows, raw_rows (exactly what the parser gave), footnotes and uncertain_rows.
"""
import re

from .page_text import SIGN, whole_words

YEAR = re.compile(r"\b(?:19|20)\d\d\b")
UNIT_LINE = re.compile(rf"\b(?:in|expressed in)\s+(?:u\.?s\.?\s+|{SIGN}\s*)?(?:dollars|thousands|millions|billions|crores?|lakhs?|lacs)\b"
                       rf"|{SIGN}\s*(?:crores?|lakhs?|lacs)\b|£.?000|\$000", re.I)
PERIOD_LINE = re.compile(r"^\W*(?:as (?:of|at)|at|for the|years?|(?:three|six|nine|twelve) months|(?:fiscal|quarter)\b"
                         r"|december|june|march|september|(?:19|20)\d\d)[^.]{0,80}(?:19|20)\d\d\W*$", re.I)
NOTE = re.compile(r"^(\(\d{1,2}\)|\([a-z]\)|\*{1,3}|\d{1,2}(?=\s))")
# A printed line between a table and its notes, read by the parser as text.
DRAWN_LINE = re.compile(r"[\s_\-‐‑–—―]*(?:[_\-‐‑–—―]\s*){3}")
LONGEST_TITLE = 300
# Docling measures from the bottom of the page. This height is used only if the page does not give its own.
LETTER_HEIGHT = 792.0


def new_block(kind: str, text: str, page: int, position: int, parser: str, box=None) -> dict:
    """Return a block with the fields that every block must have."""
    return {"id": f"p{page:03d}-b{position:03d}", "type": kind, "text": text, "page": page, "pages": [page],
            "position": position, "parser": parser, "box": box, "reasons": [], "section_path": []}


def _new_table(columns, rows, raw_rows, page, position, parser, box) -> dict:
    """Return a table block. The title and footnotes are added later, when the text around it is known."""
    block = new_block("table", "\n".join(" | ".join(row) for row in rows), page, position, parser, box)
    block.update(table_id=block["id"], columns=columns, rows=rows, raw_rows=raw_rows, title="", before=[],
                 title_lines=[], footnotes=[], uncertain_rows=[])
    return block


# --- Cells ---------------------------------------------------------------

def clean_row(cells: list[str]) -> list[str]:
    """Return a row without dot leaders, and with a stray "$" moved to the number after it.

    Dots are only decoration. A "$" left behind on a label would hide the currency of the figure.
    """
    cleaned = [re.sub(r"(?:\s*\.){3,}\s*$|(?:\s\.)+\s*$|^[\s.]+(?=[$(\d-])", "", cell).strip() for cell in cells]
    for i, cell in enumerate(cleaned[:-1]):
        if len(cell) > 1 and cell.endswith("$") and cleaned[i + 1]:
            cleaned[i] = cell[:-1].strip()
            if not cleaned[i + 1].startswith("$"):
                cleaned[i + 1] = "$ " + cleaned[i + 1]
    return cleaned


def join_dollar_columns(columns: list[list[str]], rows: list[list[str]]):
    """Return columns and rows with a column of lone currency signs joined to the numbers beside it.

    It is done only when no row has a real value in both columns, so that two figures can never be merged.
    """
    columns, rows = [list(c) for c in columns], [list(r) for r in rows]
    c = 1
    while c < len(columns) - 1:
        pairs = [(row[c].strip(), row[c + 1].strip()) for row in rows]
        lone = any(re.fullmatch(SIGN, left) for left, _ in pairs)
        clash = any(left and not re.fullmatch(SIGN, left) and right for left, right in pairs)
        # Different headings mean different columns, even if one of them holds only signs.
        same = not columns[c] or not columns[c + 1] or columns[c] == columns[c + 1]
        if lone and not clash and same:
            columns[c:c + 2] = [columns[c] or columns[c + 1]]
            for row in rows:
                row[c:c + 2] = [" ".join(filter(None, (row[c].strip(), row[c + 1].strip())))]
        c += 1
    return columns, rows


def _years_to_headings(columns, rows):
    """Return columns and rows with a first row of years moved into the headings, if there are no headings."""
    if rows and not any(columns[1:]):
        values = [cell for cell in rows[0][1:] if cell]
        if values and all(YEAR.fullmatch(value) for value in values):
            return [[cell] if cell else [] for cell in rows[0]], rows[1:]
    return columns, rows


# --- Text around a table ---------------------------------------------------

def _title_from(block: dict) -> str:
    """Return the title that a text above a table gives, or "" if it does not look like a title."""
    text = block["text"].strip()
    if block["type"] == "heading":
        return whole_words(text, LONGEST_TITLE, end=True)
    last = re.split(r"(?<=[.;])\s+(?=[A-Z])", text)[-1]  # only the last sentence can introduce the table
    introduces = last.endswith(":") or re.search(r"following table|table below|as follows", last, re.I)
    short = len(text) <= 160 and not text.endswith(".")
    return whole_words(last, LONGEST_TITLE, end=True) if introduces or short else ""


def _describe(block: dict, earlier: list[dict]) -> None:
    """Add the title and the texts just above a table, looking back no further than the table before it."""
    near = []
    for item in reversed(earlier):
        if item["type"] == "table" or len(near) == 3:
            break
        if item["type"] in ("heading", "paragraph") and item["text"].strip():
            near.append(item)
    block["before"] = [item["text"].strip() for item in near]
    for place, item in enumerate(near):
        text = item["text"].strip()
        if len(text) < 120 and (UNIT_LINE.search(text) or PERIOD_LINE.search(text)):
            continue  # a unit or a date printed under the title is not the title
        block["title"] = _title_from(item)
        if block["title"]:
            # Lines between the title and the table belong to the title: "Balance sheet / December 31, 2022".
            block["title_lines"] = [block["title"]] + [n["text"].strip() for n in reversed(near[:place])]
        break
    if not block["title"]:
        block["title_lines"] = [n["text"].strip() for n in reversed(near)
                                if len(n["text"]) < 120 and (UNIT_LINE.search(n["text"]) or PERIOD_LINE.search(n["text"]))]


def _link_footnotes(blocks: list[dict]) -> None:
    """Add to each table the notes printed directly below it, but only those whose mark the table uses.

    A numbered paragraph that follows a table can be an ordinary one, so its number alone proves nothing. A drawn line
    above the notes does not end the search. It then belongs to the notes, and is no passage of its own.
    """
    for place, block in enumerate(blocks):
        if block["type"] != "table":
            continue
        used = " ".join([block["title"], *(" ".join(c) for c in block["columns"]),
                         *(cell for row in block["rows"] for cell in row if not NOTE.fullmatch(cell.strip()))])
        lines = []
        for item in blocks[place + 1:]:
            if item["type"] == "paragraph" and DRAWN_LINE.fullmatch(item["text"]):
                lines.append(item)
                continue
            mark = NOTE.match(item["text"].strip()) if item["type"] == "paragraph" else None
            if not mark:
                break
            bare = mark.group(1).strip("()")
            if mark.group(1) in used or (bare.isdigit() and re.search(rf"[A-Za-z]{bare}\b", used)):
                block["footnotes"].append({"text": item["text"].strip(), "page": item["page"]})
                for part in (*lines, item):
                    part["footnote_of"] = block["id"]


# --- Docling ---------------------------------------------------------------

def from_docling(document: dict, page: int) -> list[dict]:
    """Return the blocks of one page read by Docling, from top to bottom. An empty page gives an empty list."""
    lookup = {item["self_ref"]: item
              for group in ("texts", "tables", "groups", "pictures") for item in document.get(group, [])}
    size = next(iter((document.get("pages") or {}).values()), {}).get("size") or {}
    height = size.get("height") or LETTER_HEIGHT
    ordered = []

    def walk(refs):
        """Collect items in Docling's order, including items inside a list or a picture."""
        for ref in refs:
            item = lookup.get(ref["$ref"])
            if item:
                ordered.append(item)
                walk(item.get("children", []))

    walk(document["body"]["children"])
    ordered = _page_order([i for i in ordered if not i["self_ref"].startswith(("#/groups", "#/pictures"))])
    seen = {item["self_ref"] for item in ordered}
    # Running headers are outside the body. They are kept, because on some pages only they name the company.
    ordered += [item for item in document["texts"] if item["self_ref"] not in seen]

    kinds = {"section_header": "heading", "title": "heading", "page_header": "page_header", "page_footer": "page_footer"}
    blocks = []
    for item in ordered:
        found = item["prov"][0]["bbox"] if item.get("prov") else None
        box = [round(v, 1) for v in (found["l"], height - found["t"], found["r"], height - found["b"])] if found else None
        position = len(blocks) + 1
        if item["self_ref"].startswith("#/tables"):
            blocks.append(_docling_table(item, page, position, box))
            continue
        mark, text = (item.get("marker") or "").strip(), item["text"]
        if mark and not text.startswith(mark):
            text = f"{mark} {text}"  # Docling keeps "(1)" apart from its text, which would lose the note number
        blocks.append(new_block(kinds.get(item["label"], "paragraph"), text, page, position, "docling", box))
    for place, block in enumerate(blocks):
        block["page_height"] = height
        if block["type"] == "table":
            _describe(block, blocks[:place])
    _link_footnotes(blocks)
    return blocks


def _page_order(items: list[dict]) -> list[dict]:
    """Return items from top to bottom, because Docling sometimes lists a title after its table.

    A page with two columns keeps Docling's order. Sorting it would mix the left and right columns.
    """
    if any(not item.get("prov") for item in items):
        return items
    wide = [b for b in (i["prov"][0]["bbox"] for i in items if not i["self_ref"].startswith("#/tables"))
            if b["r"] - b["l"] > 120 and abs(b["t"] - b["b"]) > 30]  # ignores short labels that happen to be level
    beside = sum(1 for n, a in enumerate(wide) for b in wide[n + 1:]
                 if min(a["t"], b["t"]) - max(a["b"], b["b"]) > 20 and (a["r"] < b["l"] or b["r"] < a["l"]))
    return items if beside >= 2 else sorted(items, key=lambda item: -item["prov"][0]["bbox"]["t"])


def _docling_table(item: dict, page: int, position: int, box) -> dict:
    """Return a table from Docling's cells. A "table" without any number is returned as a paragraph."""
    data = item["data"]
    grid = [["" for _ in range(data["num_cols"])] for _ in range(data["num_rows"])]
    is_header = [False] * data["num_rows"]
    for cell in data["table_cells"]:
        rows = range(cell["start_row_offset_idx"], cell["end_row_offset_idx"])
        columns = range(cell["start_col_offset_idx"], cell["end_col_offset_idx"])
        if not cell["column_header"] and len(columns) > 1:
            # A heading covers all its columns. A value does not: repeating it would invent figures. Figures are
            # aligned to the right, and words to the left.
            columns = columns[-1:] if re.search(r"\d", cell["text"]) and columns[0] > 0 else columns[:1]
        for r in rows:
            is_header[r] = is_header[r] or cell["column_header"]
            for c in columns:
                grid[r][c] = cell["text"]
    headings = []
    for c in range(data["num_cols"]):
        parts = []
        for r in range(data["num_rows"]):
            if is_header[r] and grid[r][c] and grid[r][c] not in parts:
                parts.append(grid[r][c])
        headings.append(parts)
    raw = [row for r, row in enumerate(grid) if not is_header[r]]
    headings, rows = _years_to_headings(headings, [clean_row(row) for row in raw])
    headings, rows = join_dollar_columns(headings, rows)
    if not re.search(r"\d", " ".join(" ".join(row) for row in grid)):
        text = "\n".join(" | ".join(filter(None, row)) for row in grid)
        return new_block("paragraph", text, page, position, "docling", box)
    return _new_table(headings, rows, raw, page, position, "docling", box)


# --- pdfplumber ------------------------------------------------------------

def from_pdfplumber(saved: dict, page: int) -> list[dict]:
    """Return the blocks of one page read by pdfplumber. Text outside the tables is one block for each line.

    pdfplumber does not recognise headings, so a page read only by pdfplumber has none.
    """
    boxes = [found["box"] for found in saved["tables"]]
    placed = [(line["top"], "paragraph", line) for line in saved["lines"]
              if not any(b[1] <= (line["top"] + line["bottom"]) / 2 <= b[3] for b in boxes)]
    placed += [(found["box"][1], "table", found) for found in saved["tables"]]
    blocks = []
    for _, kind, found in sorted(placed, key=lambda item: item[0]):
        position = len(blocks) + 1
        if kind == "table":
            blocks.append(_plumber_table(found, page, position))
        else:
            box = [found["x0"], found["top"], found["x1"], found["bottom"]]
            blocks.append(new_block("paragraph", found["text"], page, position, "pdfplumber", box))
    for place, block in enumerate(blocks):
        block["page_height"] = saved["height"]
        if block["type"] == "table":
            _describe(block, blocks[:place])
    _link_footnotes(blocks)
    return blocks


def _plumber_table(found: dict, page: int, position: int) -> dict:
    """Return a table from pdfplumber's rows. The rows above the first figure are the headings."""
    rows = [[(cell or "").replace("\n", " ").strip() for cell in row] for row in found["rows"]]
    years_only = re.compile(r"[\s\d]*(?:19|20)\d\d[\s\d]*")
    first = next((i for i, row in enumerate(rows) if row[0] and re.search(r"\d", " ".join(row[1:]))
                  and not years_only.fullmatch(" ".join(row[1:]).strip())), 0)
    columns, body, uncertain = _line_up(rows[:first], rows[first:])
    block = _new_table(columns, body, rows, page, position, "pdfplumber", found["box"])
    block["uncertain_rows"] = uncertain
    return block


def _line_up(header: list[list[str]], body: list[list[str]]):
    """Return headings, rows and uncertain row numbers, after rejoining pieces such as "(6,474" and ")".

    Values are matched to headings by order, and only when the counts agree. Otherwise the row is left as one
    text and reported as uncertain. Nothing is guessed.
    """
    def squeeze(row):
        """Return a row without empty cells, and with each bracket or "$" joined to its number."""
        cells = []
        for cell in (c for c in row[1:] if c):
            if cells and (re.fullmatch(r"[)%\s]+", cell) or re.fullmatch(SIGN, cells[-1])):
                cells[-1] += cell
            else:
                cells.append(cell)
        return [row[0]] + cells

    pieces = any(re.fullmatch(rf"(?:{SIGN}|[)%])+|\([\d,.]+", cell) for row in body for cell in row)
    if not pieces:  # already one value in each cell
        width = max(map(len, header + body), default=0)
        return [[row[c] for row in header if c < len(row) and row[c]] for c in range(width)], body, []
    named = [row for row in header if sum(bool(cell) for cell in row[1:]) > 1]
    names = squeeze(named[-1]) if named else [""]
    rows, uncertain = [], []
    for number, row in enumerate(squeeze(r) for r in body):
        if len(row) not in (1, len(names)):
            uncertain.append(number)
            row = [" ".join(row)]
        rows.append(row + [""] * (len(names) - len(row)))
    return [[name] if name else [] for name in names], rows, uncertain
