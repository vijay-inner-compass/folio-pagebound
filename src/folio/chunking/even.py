"""Cut a filing into passages of even size, with some overlap.

Covers FR-013 and plan question Q4. This is the baseline method.
Adapted from the reference project. Changed: headings carried from another page are left out of the original text,
and labels are added elsewhere.

It may cut through a table. That is a known weakness, and the experiments measure it.
"""
from .tokens import count

# Cut at the largest natural break that fits: paragraph, line, sentence, then word.
BREAKS = ("\n\n", "\n", ". ", " ")


def as_text(block: dict) -> str:
    """Return a block as plain text. A table starts with its headings, if they are printed on its own page."""
    if block["type"] != "table":
        return block["text"]
    headings = " | ".join(" ".join(parts) for parts in block["columns"])
    if (block.get("carried") or {}).get("columns") or not headings.strip(" |"):
        headings = ""  # carried headings are added text, and must not look like the original (rule III)
    return "\n".join(filter(None, [headings, *(" | ".join(cell.strip() for cell in row) for row in block["rows"])]))


def content(blocks: list[dict]) -> list[dict]:
    """Return the blocks worth searching, without running headers, footers and empty text."""
    return [b for b in blocks if b["type"] not in ("page_header", "page_footer") and as_text(b).strip()]


def _pieces(text: str, start: int, size: int, breaks=BREAKS) -> list[tuple[int, int]]:
    """Return spans of the text that each fit the size, trying the largest break first.

    One word longer than the size stays whole. The check before sending then stops it, so nothing is cut silently.
    """
    if count(text) <= size or not breaks:
        return [(start, start + len(text))]
    spans, at = [], 0
    parts = text.split(breaks[0])
    for i, part in enumerate(parts):
        piece = part + (breaks[0] if i < len(parts) - 1 else "")
        if piece:
            spans += _pieces(piece, start + at, size, breaks[1:])
        at += len(piece)
    return spans


def cut(blocks: list[dict], size: int, overlap: int) -> list[dict]:
    """Return chunks in order. Each has its text, its span in the filing's text, and its source blocks.

    Takes the blocks, the most tokens in a chunk, and the most tokens repeated from the chunk before.
    """
    text, places = "", []
    for block in content(blocks):
        part = as_text(block) + "\n\n"
        places.append((len(text), len(text) + len(part), block))
        text += part
    chunks, current = [], []

    def size_of(spans) -> int:
        """Return the tokens from the first to the last span. Counted together, so that rounding does not add up."""
        return count(text[spans[0][0]:spans[-1][1]]) if spans else 0

    def close():
        """Save the current chunk, with every block that it touches."""
        start, end = current[0][0], current[-1][1]
        words = text[start:end].strip()
        if words:
            chunks.append({"text": words, "span": [start, end],
                           "sources": [b for s, e, b in places if s < end and e > start]})

    for span in _pieces(text, 0, size) if text else []:
        if current and size_of(current + [span]) > size:
            close()
            while current and (size_of(current) > overlap or size_of(current + [span]) > size):
                current.pop(0)
        current.append(span)
    if current:
        close()
    return chunks
