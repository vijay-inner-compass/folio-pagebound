"""Identify a file by its content, and read the plain text of each physical page.

Covers FR-010 (physical pages) and FR-023 (the same content is the same file).
Adapted from the reference project. Changed: words are kept apart at a tighter spacing, one page can be read
without the others, and nothing is saved here.
"""
import hashlib
import re
import sys
import unicodedata
from pathlib import Path

import pdfplumber

# pdfplumber joins letters that are closer than this many points. Its default of 3 glues words together in
# tightly set filings ("Netinterestincome"), which would make true text look as if it were missing.
LETTER_GAP = 1.5

# Every character that Unicode calls a currency sign, so that no currency is forgotten.
CURRENCY_SIGNS = "".join(c for c in map(chr, range(sys.maxunicode + 1)) if unicodedata.category(c) == "Sc")
# One sign as printed: "$", "₹", "US$", "Rs" or "Rs.". It is part of larger patterns, so it has no group of its own.
SIGN = rf"(?:(?<![A-Za-z])Rs\.?|(?:(?<![A-Za-z])[A-Z]{{1,3}})?[{re.escape(CURRENCY_SIGNS)}])"

DOT_LEADERS = re.compile(r"(?:\s?\.){4,}")
PLAIN = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-", "‐": "-", "‑": "-", "−": "-"})


def file_id(path: Path) -> str:
    """Return the file ID: 12 characters made from the content only, so that a new name gives the same ID.

    A missing file raises FileNotFoundError.
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def page_texts(path: Path) -> list[str]:
    """Return the text of every page. Item 0 is physical page 1. A page without text gives "".

    A damaged or password-protected file raises an error from pdfplumber. The caller sends it to review.
    """
    texts = []
    with pdfplumber.open(path) as document:
        for page in document.pages:
            texts.append(page.extract_text(x_tolerance=LETTER_GAP) or "")
            page.close()  # frees memory, which matters for filings with hundreds of pages
    return texts


def text_on_page(path: Path, page: int) -> str:
    """Return the text of one physical page, counted from 1. Raises ValueError if there is no such page."""
    with pdfplumber.open(path) as document:
        if not 1 <= page <= len(document.pages):
            raise ValueError(f"There is no page {page}. The file has {len(document.pages)} pages")
        return document.pages[page - 1].extract_text(x_tolerance=LETTER_GAP) or ""


def squash(text: str) -> str:
    """Return text without spaces, dot leaders and case, and with plain quotes and dashes, for comparing.

    Parsers place spaces differently, so spaces cannot be compared. Brackets and signs are kept, because
    losing one changes the meaning of a figure.
    """
    return re.sub(r"\s+", "", DOT_LEADERS.sub(" ", text.translate(PLAIN))).lower()


def whole_words(text: str, longest: int, end: bool = False) -> str:
    """Return at most this many characters, without a piece of a word. end=True keeps the end and not the start.

    A single word that is longer than the limit is cut, because there is no better place.
    """
    if len(text) <= longest:
        return text
    if end:
        kept = text[-longest:]
        return (kept if text[-longest - 1].isspace() else (kept.split(maxsplit=1)[1:] or [kept])[0]).strip()
    kept = text[:longest]
    return (kept if text[longest].isspace() else (kept.rsplit(maxsplit=1)[:-1] or [kept])[0]).strip()
