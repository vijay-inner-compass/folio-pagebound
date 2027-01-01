"""Sort a filing into a type by what it says, never by its file name.

Covers FR-002, FR-003 and plan section 1, step 3. The rules for each type are in config/settings.json, and are
explained in Docs/settings-guide.md. They were written from the 10 supplied filings.
"""
import re

from .. import messages

# The most used short words of English. They make up about 3 in 10 words of every supplied filing. Other languages
# share only a few of them, such as "in" and "was" in German.
ENGLISH = set("the of and to in a for is on that by with as are was at from or an be".split())
LEAST_ENGLISH = 0.15


def sort(texts: list[str], settings: dict) -> str:
    """Return the one filing type whose rules match the page texts.

    Raises NeedsReview if the text is not English, if no type matches, or if more than one does. The nearest type is
    never chosen, because the filing would be read with settings made for something else.
    """
    words = re.findall(r"[^\W\d_]+", " ".join(texts).lower())
    if sum(word in ENGLISH for word in words) < LEAST_ENGLISH * max(len(words), 1):
        raise messages.NeedsReview(messages.NOT_ENGLISH)
    found = [name for name, choice in settings["filing_types"].items() if _matches(texts, choice["recognition"])]
    if len(found) != 1:
        raise messages.NeedsReview(messages.UNKNOWN_TYPE)
    return found[0]


def _matches(texts: list[str], rules: dict | None) -> bool:
    """Return True if every sign in "needs" is there, and none in "never". A type without rules never matches."""
    return bool(rules) and all(_there(texts, sign) for sign in rules["needs"]) and not any(
        _there(texts, sign) for sign in rules["never"])


def _there(texts: list[str], sign: dict) -> bool:
    """Return True if a pattern appears often enough, in the first pages or in the whole filing."""
    text = "\n".join(texts[:sign["first_pages"]])  # first_pages is None for the whole filing
    return len(re.findall(sign["pattern"], text, re.I)) >= sign["at_least"]
