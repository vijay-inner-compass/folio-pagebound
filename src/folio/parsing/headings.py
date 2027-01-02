"""Decide whether a heading is a main heading or a sub-heading.

Covers FR-027 (nested headings), plan section 2 and plan question Q16, and data-model.md Passage.heading level.

Docling finds headings but gives them all the same level. This rule adds the level from numbering, position and font.
It knows no company and no heading by name. Folio keeps two levels, so a third level counts as a sub-heading.

The signs are tried in this order, and the first one that decides is used:
  1. Numbering   "Item 7", "Note 3" or a bold "3." is main. "3.1." or "(a)" is sub.
  2. Position    Centred as the first text of a page is main. Indented from the left margin is sub.
  3. Font        Clearly larger than ordinary text is main. Bold or italic at the ordinary size is sub.
If none decides, or if the signs could mean either, the level is "unclear".
"""
import re

# A word that names a main part, with its number. The number may be Roman.
NAMED = re.compile(r"(?:part|items?|note|chapter|appendix|annex|exhibit|schedule)\s+(?:\d{1,2}[A-Z]?|[IVX]{1,5})\b"
                   # "Section 99(b) compliance" names a law, so a full stop or colon must follow the number.
                   r"|(?:section|article)\s+(?:\d{1,2}|[IVX]{1,5})[.:](?!\d)", re.I)
# "3.1." or "3.1.2". A capital must follow, because "3.5 million" is an amount.
DECIMAL = re.compile(r"\d{1,2}(?:\.\d{1,2})+\.?\s+[A-Z]")
# "(a)", "b)" or "(iv)". Not "(In thousands)".
LETTER = re.compile(r"\(?(?:[a-z]|[ivx]{1,5})\)\s*\S", re.I)
# "3." or "(3)". At most two digits, because "2022." is a year.
SINGLE = re.compile(r"(?:\d{1,2}\.|\(\d{1,2}\))\s*[A-Z]")

LARGER = 1.15        # times the ordinary size. Less than this can be rounding
INDENT = 10          # points from the margin. Less than this can be a slightly uneven print
DEEPEST = 0.3        # of the page width. Text that starts further right is a column, not an indented heading
OFF_CENTRE = 0.03    # of the page width, between the middle of the heading and the middle of the page
CENTRED_FROM = 0.1   # of the page width. Centred text starts at least this far from the margin; a full line does not


def level(heading: dict) -> tuple[str, str | None]:
    """Return the level of one heading and what it was based on.

    Takes a dict with:
      text        the heading as printed, with its numbering
      first       True if it is the first text on the page, apart from running headers
      left, right, page_width   the position across the page, in points, or None if it is not known
      margin      where the text on this page starts at the left, in points, or None
      size        the font size, in points, or None if the heading was not found in the page text
      bold, italic   True if the font is
      body_size   the usual font size of ordinary text in this filing

    Returns ("main" or "sub", "numbering", "position" or "font"). If nothing decides it, returns ("unclear", None).
    An unclear level is a correct answer: the section path then says "level unclear" (rule IV).
    """
    text = heading["text"].strip()
    larger = bool(heading["size"] and heading["body_size"] and heading["size"] >= LARGER * heading["body_size"])
    place = _place(heading)

    if NAMED.match(text):
        return "main", "numbering"
    if DECIMAL.match(text) or LETTER.match(text):
        return "sub", "numbering"
    # A single number can also be an item of a list, so the heading must stand out and must not be indented.
    if SINGLE.match(text) and (heading["bold"] or larger) and place != "indented":
        return "main", "numbering"

    if text.startswith("("):  # a caption such as "(In thousands)", which belongs to what stands around it
        return "unclear", None
    if place == "centred" and heading["first"]:
        return "main", "position"
    if larger:
        return "main", "font"
    if place == "centred":  # lower on a page it can be the title of a statement, or of a part of a note
        return "unclear", None
    if place == "indented":
        return "sub", "position"

    if heading["bold"] or heading["italic"]:
        # These two can also be the title of a statement that is not centred, so the font does not decide.
        if heading["first"] or text.isupper():
            return "unclear", None
        return "sub", "font"
    return "unclear", None


def _place(heading: dict) -> str | None:
    """Return "centred", "indented", or None if the heading is at the margin or its position is not known."""
    left, right, margin, width = (heading[name] for name in ("left", "right", "margin", "page_width"))
    if None in (left, right, margin, width):
        return None
    if abs((left + right) / 2 - width / 2) <= OFF_CENTRE * width and left - margin >= CENTRED_FROM * width:
        return "centred"
    return "indented" if left - margin >= INDENT and left <= DEEPEST * width else None
