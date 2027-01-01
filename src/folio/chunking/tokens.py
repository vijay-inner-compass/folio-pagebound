"""Estimate tokens before text is sent, without a download and without the internet.

Covers FR-048 and plan question Q12.
Adapted from the reference project. Changed: a margin is added, because an estimate that is too low would let a
text pass that the model then refuses.

llama-text-embed-v2 splits digits into groups of up to three, and long words into pieces. Pinecone reports the real
number, and each upload compares the two.
"""
import math
import re

PIECE = re.compile(r"\d{1,3}|[^\W\d_]+|[^\w\s]+|_+|\n+")
MARGIN = 1.1


def count(text: str) -> int:
    """Return the estimated number of tokens in a text, rounded up. Empty text gives 0."""
    total = 0
    for piece in PIECE.findall(text):
        # Common short words are one token. Longer words are split about every seven letters.
        total += 1 + (len(piece) - 1) // 7 if piece[0].isalpha() else 1
    return math.ceil(total * MARGIN)
