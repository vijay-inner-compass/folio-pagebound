"""Search small pieces, and show the whole sub-section around the one that was found.

Covers FR-028, plan section 3 and data-model.md Sub-section.
Adapted from the reference project. Changed: the parent is always the sub-section, however long it is, and a child is
one paragraph or one table.
"""
from .even import as_text
from .split import groups, sections, table_chunks, text_chunks


def cut(blocks: list[dict], size: int, longest: int) -> tuple[list[dict], list[dict]]:
    """Return (children, sub-sections). Each child has the number of its sub-section in "parent", counted from 0.

    Takes the blocks, the most tokens in a child of text, and the most tokens that the model accepts. Small children
    are not joined. The heading goes with the first child.
    """
    children, parents = [], []
    for number, section in enumerate(sections(blocks)):
        whole = [b for group in groups(section) for b in group]
        words = "\n\n".join("\n".join([as_text(b).strip(), *(note["text"] for note in b.get("footnotes", []))])
                            for b in whole)
        parents.append({"text": words, "sources": whole, "path": section["path"]})
        for group in groups(section):
            if group[-1]["type"] == "table":
                made = table_chunks(group, section["path"], longest)
            else:
                lead = 2 if group[0]["type"] == "heading" else 1  # the heading and its first paragraph
                made = [chunk for some in [group[:lead], *([b] for b in group[lead:])]
                        for chunk in text_chunks(some, section["path"], size)]
            children += [{**chunk, "parent": number} for chunk in made]
    return children, parents
