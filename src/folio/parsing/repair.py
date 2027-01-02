"""Split table rows that Docling merged, using the words printed on the page.

Covers FR-011, FR-012, FR-060 and FR-061, and rules III and IV. It is the fix for one of the two failures approved by Vijay
Kulkarni in T055: printed rows are merged, so that several amounts share one cell.

Nothing is calculated or guessed here. Every word comes from the page with its position. If one word does not fit,
the table is left exactly as the parser gave it. A changed table says so under "rebuilt", and assemble.py flags it.
"""
from .doubt import EDGE, merged_rows, numbers
from .page_text import squash

LONGEST_ROW = 4    # printed lines that one row of a table may take


def _middle(word: dict) -> float:
    """Return the height of the middle of a word on the page."""
    return (word["top"] + word["bottom"]) / 2


def _lines(words: list[dict], box: list[float]) -> list[list[dict]]:
    """Return the words inside a box as printed lines, from top to bottom and from left to right."""
    left, top, right, bottom = box
    inside = [w for w in words if left - EDGE <= (w["x0"] + w["x1"]) / 2 <= right + EDGE
              and top - EDGE <= _middle(w) <= bottom + EDGE]
    lines = []
    for word in sorted(inside, key=_middle):
        if lines and _middle(word) - _middle(lines[-1][0]) <= (word["bottom"] - word["top"]) / 2:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _text(words: list[dict]) -> str:
    """Return words as one text."""
    return " ".join(w["text"] for w in words)


def split_rows(table: dict, words: list[dict]) -> dict | None:
    """Return the table with its merged rows split into the lines that are printed, or None if that is not certain.

    The rows that agree with the page show where each column stands. Only the lines between two such rows are used for
    a merged row, and together they must hold exactly the same numbers and signs.
    """
    bad = set(merged_rows(table))
    if not bad or not table["box"]:
        return None
    lines, rows = _lines(words, table["box"]), table["rows"]
    place, start = {}, 0  # row number -> its first printed line, and the line after it
    for number, row in enumerate(rows):
        wanted = squash("".join(row))
        found = next(((i, i + n) for i in range(start, len(lines)) for n in range(1, LONGEST_ROW + 1)
                      if number not in bad and wanted and squash("".join(map(_text, lines[i:i + n]))) == wanted), None)
        if found:
            place[number], start = found, found[1]
    zones = _zones([(rows[n], lines[end - 1]) for n, (_, end) in place.items()], len(table["columns"]))
    if not zones:
        return None

    made, split, number = [], [], 0
    while number < len(rows):
        if number in place:
            made.append(rows[number])
            number += 1
            continue
        last = number
        while last < len(rows) and last not in place:
            last += 1
        group = rows[number:last]
        if bad & set(range(number, last)):
            if number == 0:  # the lines above could be headings
                return None
            upto = place[last][0] if last in place else len(lines)
            printed = [_by_zone(line, zones) for line in lines[place[number - 1][1]:upto]]
            if None in printed or not all(any(row[1:]) for row in printed) or _numbers(printed) != _numbers(group):
                return None
            made += printed
            split.append(f"{len(group)} row{'s were' if len(group) > 1 else ' was'} split into {len(printed)}")
        else:
            made += group
        number = last
    result = {**table, "rows": made, "text": "\n".join(" | ".join(row) for row in made)}
    return {**result, "rebuilt": "; ".join(split) + ", as printed on the page"} if not merged_rows(result) else None


def _numbers(rows: list[list[str]]):
    """Return every number in some rows, with its sign."""
    return numbers("\n".join(" | ".join(row) for row in rows))


def _zones(matched: list[tuple[list[str], list[dict]]], width: int) -> list[tuple[float, float]] | None:
    """Return where each value column stands, from rows that agree with their printed line, or None if it is unclear."""
    edges = [[] for _ in range(width)]
    for row, line in matched:
        left = list(line)
        for c in range(len(row) - 1, 0, -1):
            taken = []
            while left and len(squash(_text(taken))) < len(squash(row[c])):
                taken.insert(0, left.pop())
            if squash("".join(w["text"] for w in taken)) != squash(row[c]):
                break  # the values of this row are not all on one line
            if taken:
                edges[c].append((taken[0]["x0"], taken[-1]["x1"]))
    if width < 2 or not all(edges[1:]):
        return None
    zones = [(min(a for a, _ in e), max(b for _, b in e)) for e in edges[1:]]
    return zones if all(a[1] < b[0] for a, b in zip(zones, zones[1:])) else None


def _by_zone(line: list[dict], zones: list[tuple[float, float]]) -> list[str] | None:
    """Return a printed line as a row, or None if a word stands between the columns."""
    cells = [[] for _ in range(len(zones) + 1)]
    for word in line:
        middle = (word["x0"] + word["x1"]) / 2
        place = next((c for c, (a, b) in enumerate(zones, start=1) if a - EDGE <= middle <= b + EDGE), None)
        if place is None and middle >= zones[0][0]:
            return None
        cells[place or 0].append(word)
    row = [_text(cell) for cell in cells]
    if row[0].endswith("$") and row[1]:  # printed so close to the label that it was read as part of it
        row[0], row[1] = row[0][:-1].strip(), f"$ {row[1]}"
    return row
