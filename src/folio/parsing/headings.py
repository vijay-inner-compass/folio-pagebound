"""Decide whether a heading is a main heading or a sub-heading.

Covers FR-027 (nested headings), plan section 2 and plan question Q16, and data-model.md Passage.heading level.

Docling finds headings but gives them all the same level. This rule adds the level from numbering, position and font.
**The rule itself is written by Vijay (T053).** Until then, every heading level is "unclear", and nothing is guessed.
"""


def level(heading: dict) -> tuple[str, str | None]:
    """Return the level of one heading and what it was based on.

    Takes a dict with:
      text        the heading as printed, with its numbering, such as "Item 7. Results" or "(a) Leases"
      page        the physical page, counted from 1
      first       True if it is the first text on the page, apart from running headers
      left, right, page_width   the position across the page, in points
      size        the font size, in points, or None if the heading was not found in the page text
      bold        True if the font is bold
      body_size   the usual font size of ordinary text in this filing

    Returns ("main" or "sub", "numbering", "position" or "font"). If nothing decides it, returns ("unclear", None).
    An unclear level is a correct answer: the section path then says "level unclear" (rule IV).
    """
    raise NotImplementedError("T053: the heading rule is written by Vijay")
