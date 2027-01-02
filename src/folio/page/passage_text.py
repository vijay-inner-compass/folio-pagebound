"""Turn words of a filing into safe HTML: tables with their numbers on the right, and everything else as it is.

Covers FR-014 and "Page design" in the plan. Signs and brackets stay as in the filing. All words are escaped, so a PDF can
never act as code of the page, and a lone "$" never turns into a formula.
"""
from html import escape
from itertools import groupby

CELL = "padding:4px 12px;border-bottom:1px solid #D5DBE1;vertical-align:top"


def plain(lines: list[str]) -> str:
    """Return lines of words as they are."""
    return '<div style="overflow-wrap:anywhere">' + "<br>".join(map(escape, lines)) + "</div>"


def facts(pairs: dict[str, str]) -> str:
    """Return names with their values, side by side while there is room."""
    return '<div style="display:flex;flex-wrap:wrap;gap:4px 28px">' + "".join(
        f'<div><span style="color:#556070">{escape(name)}</span><br><b style="overflow-wrap:anywhere">{escape(value)}</b></div>'
        for name, value in pairs.items()) + "</div>"


def html(text: str, table: bool) -> str:
    """Return the text of a passage. table says whether it holds a table. Its rows have " | " between the cells."""
    made = []
    for is_row, lines in groupby(text.split("\n"), key=lambda line: table and " | " in line):
        made.append(_table(list(lines)) if is_row else plain(list(lines)))
    return "".join(made)


def _table(rows: list[str]) -> str:
    """Return rows as a table: the first cell on the left, all others on the right. A wide one can be scrolled."""
    body = "".join("<tr>" + "".join(
        f'<td style="{CELL};text-align:{"right;white-space:nowrap" if place else "left"}">{escape(cell)}</td>'
        for place, cell in enumerate(row.split(" | "))) + "</tr>" for row in rows)
    return ('<div style="overflow-x:auto;margin:8px 0"><table style="border-collapse:collapse;'
            f'font-variant-numeric:tabular-nums">{body}</table></div>')
