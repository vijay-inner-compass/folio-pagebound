"""Find the unit of every figure in a table, and notice when two units claim the same figure.

Covers FR-012, FR-065 and SC-014, and the unit rules in plan section 4. No AI model is used.

A unit has a kind, used for comparing ("thousands", "%"), and the words that the filing prints ("in thousands").
"""
import re

INDIAN = ("crore", "lakh")  # 10 million and 100,000. They are never turned into millions or thousands.
SCALES = ("thousands", "millions", "billions", *INDIAN)
RUPEES = r"(?:₹|(?<![a-z])rs\.?|\binr\b|\brupees\b)"


def _indian(words: str) -> re.Pattern:
    """Return the pattern of a unit such as "in crore", "₹ in crore" or "(crore)".

    "₹500 crore" is an amount and not the unit of a table, so a number in between does not match.
    """
    return re.compile(rf"(?:{RUPEES}\s*)?\bin\s+(?:{RUPEES}\s*)?(?:{words})\b|{RUPEES}\s*(?:{words})\b"
                      rf"|(?<=\()(?:{words})(?=\))", re.I)


# The order matters: the first kind that fits a row or column is used, so the most specific comes first.
KINDS = [
    ("per share", re.compile(r"\bper\s+(?:\w+\s+){0,3}?shares?\b|\bpence per\b", re.I)),
    ("%", re.compile(r"%|\bper\s?cent(?:age)?s?\b", re.I)),
    ("crore", _indian("crores?|cr")),
    ("lakh", _indian("lakhs?|lacs")),
    ("thousands", re.compile(r"(?:(?:u\.?s\.?\s+)?(?:dollars|amounts|figures)\s+)?(?:expressed\s+)?in\s*thousands"
                             r"|[$£€]\s?['’]?000s?\b|['’]000s?\b|\bthousands? of (?:dollars|pounds)", re.I)),
    ("millions", re.compile(r"(?:(?:u\.?s\.?\s+)?(?:dollars|amounts|figures)\s+)?(?:expressed\s+)?in\s*millions"
                            r"|[$£€]\s?m(?:illions?)?\b|\bmillions? of (?:dollars|pounds)", re.I)),
    ("billions", re.compile(r"(?:dollars\s+|amounts\s+)?in\s*billions|[$£€]\s?bn\b", re.I)),
    ("shares", re.compile(r"\bin shares\b|\b(?:number of|weighted[- ]average)\s+(?:\w+\s+){0,3}shares\b"
                          r"|\bshares (?:outstanding|issued|granted)\b", re.I)),
]
# "In thousands, except per share data": the exception is not the unit of the other figures.
EXCEPTION = re.compile(r",?\s*\bexcept\b.*", re.I | re.S)
# Half a unit at the end or the start of a heading: "(In" or "(Dollars in", and "Thousands)" or "millions, except ...)".
OPENS = re.compile(r"\((?:[\w.$£€₹]+\s+){0,3}in\s*$", re.I)
CLOSES = re.compile(r"^([^()]*?)\b((?:thousands|millions|billions|crores?|lakhs?|lacs)\b[^()]*\))", re.I)
CHANGE = re.compile(r"change|variance|increase|decrease|growth", re.I)
BASIC = re.compile(r"^\W*(?:basic|diluted)\b", re.I)


def kinds(text: str) -> list[tuple[str, str]]:
    """Return (kind, printed words) for each unit that a heading, title or row name states."""
    found = []
    for kind, pattern in KINDS:
        match = pattern.search(text)
        if match:
            found.append((kind, "%" if kind == "%" else "per share" if kind == "per share"
                          else "shares" if kind == "shares" else match.group(0).strip()))
    return found


def in_text(text: str) -> list[str]:
    """Return the units that ordinary text states, in a fixed order. Empty if there are none."""
    found = [printed for _, printed in kinds(text)]
    for word in ("thousand", "million", "billion", *INDIAN):
        if re.search(rf"\d\s?{word}{'s?' if word in INDIAN else ''}\b", text, re.I):
            found.insert(0, word)
    return list(dict.fromkeys(found))


def _mixed(found) -> bool:
    """Return True if crore or lakh stands among these kinds together with any other scale."""
    scales = {kind for kind in found if kind in SCALES}
    return len(scales) > 1 and bool(scales & set(INDIAN))


def _scales_in(text: str) -> list[str]:
    """Return the kind of every scale that a text states, without its exceptions."""
    return [kind for kind, _ in kinds(EXCEPTION.sub("", text)) if kind in SCALES]


def _scale(text: str) -> tuple[str, str] | None:
    """Return the scale that a title or sentence states for the whole table, without its exceptions."""
    return next((pair for pair in kinds(EXCEPTION.sub("", text)) if pair[0] in SCALES), None)


def _signs(cells: list[str]) -> tuple[str, str] | None:
    """Return "%" if most of the filled cells show it. One stray sign proves nothing about the others."""
    filled = [cell for cell in cells if re.search(r"\d", cell)]
    return ("%", "%") if filled and sum("%" in cell for cell in filled) * 2 > len(filled) else None


def _rows(table: dict) -> list:
    """Return the own unit of each row: a (kind, words) pair, None for no own unit, or "unclear"."""
    result, group = [], None
    for row in table["rows"]:
        label, values = row[0] if row else "", row[1:]
        own = next(iter(kinds(label)), None) or _signs(values)
        if not any(re.search(r"\d", cell) for cell in values):
            group = own  # a heading inside the table, such as "Loss per share:"
            result.append(own)
        elif own:
            result.append(own)
        elif BASIC.match(label):
            # "Basic" means per share or a number of shares. Without its heading, that is not clear.
            result.append(group or "unclear")
        else:
            group = None  # any other row ends the group, so its unit does not spread to unrelated rows
            result.append(None)
    return result


def _whole_headings(columns: list[list[str]]) -> tuple[list[str], bool]:
    """Return the words of each heading, with a unit that was split over neighbouring columns joined again.

    One closing half can stand above several columns, as the parser repeats it. Also returns True if a half is left
    without its other half. Nothing is guessed for it. The headings of the table itself stay as printed.
    """
    columns, left = [list(parts) for parts in columns], False

    def closing(c: int) -> int | None:
        """Return which part of a heading is a closing half, or None. A whole unit in one heading is not a half."""
        if c >= len(columns):
            return None
        return next((n for n, part in enumerate(columns[c])
                     if CLOSES.match(part) and not (n and OPENS.search(columns[c][n - 1]))), None)

    for c in range(len(columns)):
        if columns[c] and OPENS.search(columns[c][-1]):
            opening, place = columns[c][-1], closing(c + 1)
            if place is None:
                left = True
                continue
            half = CLOSES.match(columns[c + 1][place])[2]
            unit, after = f"{OPENS.search(opening)[0].strip()} {half}", c + 1
            columns[c][-1] = f"{opening} {half}"
            while (place := closing(after)) is not None and CLOSES.match(columns[after][place])[2] == half:
                columns[after][place] = CLOSES.sub(lambda found: found[1] + unit, columns[after][place])
                after += 1
        elif closing(c) is not None:
            left = True
    return [" ".join(parts) for parts in columns], left


def find(table: dict) -> dict:
    """Return the units of a table.

    The result has: main (words or None) and main_from ("title", "sentence before" or "headings"), columns and rows
    (own units), found (every unit, as printed), conflict (True if two units claim the same figure) and unclear (True
    if the headings hold only half a unit, and the table does not state it elsewhere).
    """
    headings, half = _whole_headings(table["columns"])
    columns = [next(iter(kinds(text)), None) if i else None for i, text in enumerate(headings)]
    for c in range(1, len(columns)):
        columns[c] = columns[c] or _signs([row[c] for row in table["rows"] if c < len(row)])

    # A scale in the first heading, or shared by every column, describes the table and not one column.
    shared = _scale(headings[0]) if headings else None
    values = columns[1:]
    if not shared and len(values) > 1 and values[0] and values[0][0] in SCALES and len({v and v[0] for v in values}) == 1:
        shared = values[0]
        columns = [None] * len(columns)

    lines = table.get("title_lines") or []
    title = _scale(table["title"]) or next((s for s in map(_scale, lines) if s), None)
    others = [text for text in table["before"] if text != table["title"] and text not in lines]
    sentence = next((s for s in map(_scale, others) if s), None)
    main, source = next(((unit, name) for unit, name in
                         ((title, "title"), (shared, "headings"), (sentence, "sentence before")) if unit), (None, None))
    conflict = bool(title and sentence and title[0] != sentence[0])
    if shared and (title or sentence) and shared[0] != (title or sentence)[0]:
        main, source, conflict = None, None, True  # neither can be trusted over the other
    above = [_scales_in(text) for text in [table["title"], *lines, *others, *headings[:1]]]
    if any(map(_mixed, above)):
        main, source = None, None  # "₹ in crore, US$ in millions" does not say which figures are which
    conflict = conflict or _mixed(kind for found in above for kind in found)

    rows, clashes = _rows(table), set()
    for r, row_unit in enumerate(rows):
        for c, column_unit in enumerate(columns):
            filled = c and c < len(table["rows"][r]) and re.search(r"\d", table["rows"][r][c])
            if not filled:
                continue
            if column_unit and row_unit and row_unit != "unclear" and _clash(row_unit, column_unit, headings[c]):
                clashes.add((r, c))
            own = _scales_in(headings[c]) + _scales_in(table["rows"][r][0])
            if _mixed(own + ([main[0]] if main and own else [])):
                clashes.add((r, c))
    used = [main] + [u for u in columns if u] + [u for u in rows if u and u != "unclear"]
    return {"main": main[1] if main else None, "main_from": source, "columns": columns, "rows": rows,
            "found": list(dict.fromkeys(u[1] for u in used if u)), "clashes": clashes,
            "conflict": conflict or bool(clashes), "unclear": half and not main}


def _clash(row: tuple, column: tuple, heading: str) -> bool:
    """Return True if a row and its column state different units for the same figure."""
    if row[0] == column[0]:
        return False
    if column[0] == "%" and (CHANGE.search(heading) or row[0] in ("per share", "shares")):
        return False  # "% change" of a per-share figure is a percentage, and the row only says of what
    # Shares can be counted in thousands or in crore. Every other pair is a real conflict.
    return {row[0], column[0]} not in [{"shares", scale} for scale in ("thousands", "millions", *INDIAN)]


def of(found: dict, row: int, column: int) -> str | None:
    """Return the unit of one figure as the filing prints it, or None if it is not stated or not clear."""
    if (row, column) in found["clashes"]:
        return None
    row_unit = found["rows"][row]
    column_unit = found["columns"][column] if column < len(found["columns"]) else None
    if column_unit:
        return column_unit[1]
    if row_unit == "unclear":
        return None
    return row_unit[1] if row_unit else found["main"]
