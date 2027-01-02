"""Cut a filing along its own structure: each sub-heading starts a new passage, and each table stays whole.

Covers FR-009, FR-010 and FR-028, and plan section 3.
Adapted from the reference project. Changed: very small pieces join only under the same main heading, and never across
a heading with an unclear level.
"""
from .split import groups, sections, table_chunks, text_chunks
from .tokens import count


def cut(blocks: list[dict], size: int, very_small: int, longest: int) -> list[dict]:
    """Return the chunks in order, as described in split.py.

    Takes the blocks, the most tokens in a passage of text, the size below which a piece is very small, and the most
    tokens that the model accepts, which only a table may come near.
    """
    chunks, before = [], None  # before is the section of the last chunk, if that chunk is text and may be joined
    for section in sections(blocks):
        for group in groups(section):
            if group[-1]["type"] == "table":
                chunks += table_chunks(group, section["path"], longest)
                before = None
                continue
            for made in text_chunks(group, section["path"], size):
                last = chunks[-1] if before else None
                if last and _may_join(before, section) and min(count(last["text"]), count(made["text"])) < very_small \
                        and last["part"] is made["part"] is None \
                        and count(f"{last['text']}\n\n{made['text']}") <= size:
                    last["text"] += f"\n\n{made['text']}"
                    last["sources"] = last["sources"] + made["sources"]
                    last["path"] = [a for a, b in zip(last["path"], made["path"]) if a == b]  # only what both share
                else:
                    chunks.append(made)
                before = section
    return chunks


def _may_join(before: dict, section: dict) -> bool:
    """Return True if both sections are surely under the same main heading."""
    return bool(before["clear"] and section["clear"] and section["main"] and before["main"] == section["main"]
                and not section["starts_main"])
