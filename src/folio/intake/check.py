"""Check that a file can be read before any work is done on it.

Covers FR-004 and plan section 1, step 2.
"""
from pathlib import Path

from .. import messages
from ..parsing.page_text import page_texts

# A page number or a stamp is not the text of a page.
SHORTEST_TEXT = 20


def check(path: Path) -> dict:
    """Return the number of pages, the text of each page, and the pages without text.

    Raises NeedsReview if the file is not a PDF, is damaged, has a password, or has text on less than half its pages.
    """
    with path.open("rb") as file:
        if b"%PDF-" not in file.read(1024):  # the PDF standard allows a few other bytes first
            raise messages.NeedsReview(messages.NOT_A_PDF)
    try:
        texts = page_texts(path)
    except Exception as error:  # a broken PDF can raise almost anything
        # pdfplumber puts the real error inside its own.
        names = [type(e).__name__ for e in (error, error.__context__, *error.args)]
        locked = any("Password" in name or "Encryption" in name for name in names)
        raise messages.NeedsReview(messages.LOCKED if locked else messages.DAMAGED) from None
    if not texts:
        raise messages.NeedsReview(messages.DAMAGED)
    blank = [page for page, text in enumerate(texts, start=1) if len(text.strip()) < SHORTEST_TEXT]
    if len(blank) * 2 > len(texts):
        raise messages.NeedsReview(messages.MOSTLY_SCANNED)
    return {"pages": len(texts), "texts": texts, "blank": blank}
