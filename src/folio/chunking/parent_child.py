"""Search small pieces, and show the whole sub-section around the one that was found.

Covers FR-028, plan section 3 and data-model.md Sub-section.
Adapted from the reference project. Changed: the parent is always the sub-section, a child is one paragraph or one
table, and of a long sub-section only the part around the child is shown.
"""
from .even import as_text
from .split import groups, sections, table_chunks, text_chunks
from .tokens import count


def cut(blocks: list[dict], size: int, longest: int, shown: int) -> tuple[list[dict], dict]:
    """Return (children, what a reader can be shown).

    Takes the blocks, the most tokens in a child of text, the most tokens that the model accepts, and the most tokens
    shown to a reader. Small children are not joined. The heading goes with the first child.

    The second result has each whole sub-section under (number,), and each part of a long one under (number, first
    block, last block). A child has the number of its sub-section in "parent", and in "shown" the key of what its
    reader sees. None means that only the child itself fits.
    """
    children, parents = [], {}
    for number, section in enumerate(sections(blocks)):
        whole = [b for group in groups(section) for b in group]
        texts = ["\n".join([as_text(b).strip(), *(note["text"] for note in b.get("footnotes", []))]) for b in whole]
        parents[number,] = {"text": "\n\n".join(texts), "sources": whole, "path": section["path"]}
        fits, places = count(parents[number,]["text"]) <= shown, {id(b): place for place, b in enumerate(whole)}
        for group in groups(section):
            if group[-1]["type"] == "table":
                made = table_chunks(group, section["path"], longest)
            else:
                lead = 2 if group[0]["type"] == "heading" else 1  # the heading and its first paragraph
                made = [chunk for some in [group[:lead], *([b] for b in group[lead:])]
                        for chunk in text_chunks(some, section["path"], size)]
            for chunk in made:
                key = (number,)
                if not fits:
                    held = [places[id(b)] for b in chunk["sources"]]
                    part = _around(texts, min(held), max(held), shown)
                    key = (number, *part) if part else None
                    if part:
                        first, last = part
                        parents[key] = {"text": "\n\n".join(texts[first:last + 1]), "sources": whole[first:last + 1],
                                        "path": section["path"], "cut": True}
                children.append({**chunk, "parent": number, "shown": key})
    return children, parents


def _around(texts: list[str], first: int, last: int, most: int) -> tuple[int, int] | None:
    """Return the first and last text to show around those of a child, or None if the child's own are too long.

    Whole texts are added in turn, one before and one after, while they fit. A side ends at the first text that does
    not fit, so nothing is left out in between.
    """
    def fits(start: int, end: int) -> bool:
        """Return True if these texts together stay within the limit."""
        return count("\n\n".join(texts[start:end + 1])) <= most

    if not fits(first, last):
        return None
    before = after = True
    while before or after:
        before = before and first > 0 and fits(first - 1, last)
        first -= before
        after = after and last < len(texts) - 1 and fits(first, last + 1)
        last += after
    return first, last
