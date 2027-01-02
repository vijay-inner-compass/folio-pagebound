"""Suggest values, period, unit and scope for the evidence form, from the words printed on a page.

Covers FR-030, FR-056 and rule V, and the task T093.
It uses only the plain text of the page and the words of the golden dataset. It must never use Folio's parsed tables or
labels: the evidence is what Folio is scored against, so Folio would mark its own work. For the same reason nothing is
guessed. If the page is not clear, there is no suggestion, and a person looks.
"""
import re

from ..parsing.page_text import PLAIN, SIGN, squash

NOT_STATED = "not stated"

_NUMBER = r"\d(?:[.,]?\d)*+"  # never gives back a digit, so that "1,234" cannot be read as "1,23"
# A figure as printed, with its own sign, brackets and %. A dash with a space after it is an empty cell, not a minus.
FIGURE = re.compile(rf"\(\s*(?:{SIGN}\s*)?{_NUMBER}\s*%?\s*\)(?:\s*%)?|(?<![\w.,-])-?(?:{SIGN}\s*)?{_NUMBER}(?:\s*%)?")
_YEAR = r"(?:19|20)\d\d"
YEAR = re.compile(rf"(?<![\d.,]){_YEAR}(?!\d|[.,]\d)")
_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|"
          r"nov(?:ember)?|dec(?:ember)?)\b\.?")
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
DATE = re.compile(rf"\b(?:{_MONTH}\s+(?:{_DAY},?\s+)?{_YEAR}|{_DAY}\s+{_MONTH},?\s+{_YEAR}|"
                  rf"\d{{1,2}}[/.-]\d{{1,2}}[/.-]{_YEAR}|{_YEAR}-\d\d-\d\d)(?!\d)", re.I)
DAY_ONLY = re.compile(rf"\b(?:{_MONTH}\s+{_DAY}|{_DAY}\s+{_MONTH})(?!\w)", re.I)

_SCALE = r"(?:thousands?|millions?|billions?|crores?|lakhs?)"
PER_SHARE = re.compile(r"\bper\s+(?:\w+\s+){0,2}?share\b", re.I)
# Words straight after a figure that are its own unit, as in "5.2 million".
OWN_UNIT = re.compile(rf"\s*(per\s?cent|basis\s+points|{_SCALE}|per\s+(?:\w+\s+){{0,2}}?share)\b", re.I)
PAGE_UNIT = re.compile(rf"\bin\s+(?:[\w.]*[^\w\s()]?\s+)?{_SCALE}\b|{SIGN}\s*'?000'?s?\b|{SIGN}\s*(?:crores?|lakhs?)\b", re.I)

# Words that follow "Company" in the title of a statement. "Company Overview" or "Widgets Company" is not a scope.
_STATEMENT = r"(?:statements?|balance|income|cash|financial|profit|accounts)"
COMPANY = re.compile(rf"^(?:(?:parent|consolidated\s+and|group\s+and)\s+)?company\s+(?:only\s+)?{_STATEMENT}\b|"
                     rf"^company\s+and\s+(?:consolidated|group)\b|\b{_STATEMENT}\b.*[-,(]\s*(?:parent\s+)?company(?:\s+only)?\)?$",
                     re.I)
CONSOLIDATED = re.compile(r"(?<![\w-])consolidated\b(?!.*\b(?:inc|corp|corporation|ltd|limited|plc|llc)\b)", re.I)

# Some filings print titles without capitals, such as "Consolidated balance sheet". Then every word must be one of these,
# because a sentence can begin with the same words.
TITLE_WORDS = set("""consolidated company parent group only notes to the statement statements of balance sheet sheets income
comprehensive cash flow flows financial position profit loss or and other operations changes in equity shareholders stockholders
earnings accounts for year years ended as at continued""".split())


def _key(figure: str) -> tuple[str, bool]:
    """Return a figure without spaces, currency and %, and whether it had a %. Its minus and brackets stay."""
    bare = re.sub(r"\s+", "", re.sub(SIGN, "", figure.translate(PLAIN)))
    return bare.replace("%", ""), "%" in bare


def figures(context: str) -> list[tuple[str, bool]]:
    """Return the figures that the golden dataset names, each as _key gives it. Years and dates are not figures."""
    plain = DAY_ONLY.sub(" ", DATE.sub(" ", context.translate(PLAIN)))
    plain = re.sub(r"(?<=\d)-(?=\d)", " ", plain)  # a range such as "10-20" holds no minus
    found = [_key(m.group(0)) for m in FIGURE.finditer(plain)
             if not re.match(r"-[A-Za-z]|(?:st|nd|rd|th)\b", plain[m.end():])]  # "10-K" and "3rd" are words
    return [f for f in dict.fromkeys(found) if not re.fullmatch(rf"\(?{_YEAR}\)?", f[0])]


def _matches(lines: list[str], context: str) -> tuple[list[tuple[str, re.Match]], bool]:
    """Return (line, place) of each figure in the lines that the context names too, and whether none of them is missing.

    Signs and brackets must be the same. One digit alone, such as the 3 of "Note 3", says too little. It is not
    suggested, and counts as missing, so that a person looks.
    """
    wanted, found, seen = figures(context), [], set()
    for line in lines:
        for match in FIGURE.finditer(line.translate(PLAIN)):
            number, percent = _key(match.group(0))
            same = {w for w in wanted if w[0] == number and (percent or not w[1]) and (len(number) > 1 or w[1])}
            if same:
                found.append((line, match))
                seen |= same
    return found, seen == set(wanted)


def values(lines: list[str], context: str) -> tuple[list[str], bool]:
    """Return the figures that are in the lines and in the context, as printed in the lines, and whether all were found.

    A currency sign before a figure is left out, because it is no part of the sign or brackets.
    """
    found, complete = _matches(lines, context)
    printed = [line[m.start():m.end()] for line, m in found]
    return list(dict.fromkeys(re.sub(rf"^{SIGN}\s*", "", p) for p in printed)), complete


def _printed(pages: list[str], words: str) -> str | None:
    """Return some words as a page prints them, or None. Only spaces, line ends and capitals may differ."""
    letters = re.split(r"\s+", words.strip())
    pattern = re.compile(r"(?<![\w.,])" + r"\s*".join(map(re.escape, letters)) + r"(?!\w|[.,]\d)", re.I)
    for page in pages:
        match = pattern.search(page.translate(PLAIN))  # one character for one, so the place is the same
        if match:
            return " ".join(page[match.start():match.end()].split())
    return None


def periods(pages: list[str], context: str) -> tuple[list[str], bool]:
    """Return the dates and years of the context that are printed on the pages, and whether all were found.

    If a date is not printed as a whole, its year is used, if that is printed. That is common in tables, where the day
    stands above several years. A year that belongs to a date that was found is not given again.
    """
    plain, found, complete = context.translate(PLAIN), [], True
    for date in (m.group(0) for m in DATE.finditer(plain)):
        printed = _printed(pages, date) or _printed(pages, re.search(_YEAR, date).group(0))
        found += [printed] if printed else []
        complete = complete and bool(printed)
    for year in YEAR.findall(DATE.sub(" ", plain)):
        if not any(year in period for period in found):
            printed = _printed(pages, year)
            found += [printed] if printed else []
            complete = complete and bool(printed)
    return list({squash(period): period for period in found}.values()), complete


def unit(pages: list[str], lines: list[str], context: str) -> str | None:
    """Return the one unit of the values, as printed, or None if there is none or it is not clear."""
    text = "\n".join(pages)
    found = [_unit_of(line, match, text) for line, match in _matches(lines, context)[0]]
    return found[0] if found and None not in found and len(set(map(squash, found))) == 1 else None


def _unit_of(line: str, match: re.Match, text: str) -> str | None:
    """Return the unit of one figure: its own, then that of its line, then that of the page. None if it is not clear.

    The unit of a page, such as "in thousands", belongs to its tables. So it is not used for a figure in a sentence.
    """
    if "%" in match.group(0):
        return "%"
    after = line[match.end():]
    if not after.strip():  # a sentence may continue on the next line
        after = text.partition(line)[2].lstrip()
        after = after if after[:1].islower() else ""
    own = OWN_UNIT.match(after)
    if own:
        return " ".join(own.group(1).split())
    if re.match(r"\s*(?:[,;.:]|[A-Za-z])", after):
        return None
    label = FIGURE.sub(" ", line.translate(PLAIN))  # the % of another figure on the line must not count
    if "%" in label:
        return "%"
    share = PER_SHARE.search(line)
    if share:
        return " ".join(share.group(0).split())
    plain = text.translate(PLAIN)
    places = list(PAGE_UNIT.finditer(plain))
    if len({squash(m.group(0)) for m in places}) != 1:
        return None
    # "In thousands, except per share data", or a column of percentages: the figure may be the exception.
    excepted, percentages = re.search(r"\bexcept\b", plain, re.I), "%" in FIGURE.sub(" ", plain)
    if "." in match.group(0) and (excepted or percentages) or excepted and re.search(r"\bshares?\b", line, re.I):
        return None
    return " ".join(text[places[0].start():places[0].end()].split())


def _is_title(line: str) -> bool:
    """Return True if a line looks like a title: short, its long words with a capital, no figures and no end of sentence."""
    bare = re.sub(r"\([^)]*\)", " ", line).strip()
    bare = YEAR.sub(" ", DATE.sub(" ", re.sub(r"^\d{1,3}\s+|\s+\d{1,3}$", "", bare)))  # a page number may stand beside it
    words = re.findall(r"[^\W\d_]+", bare)
    return (0 < len(words) <= 14 and not re.search(r"\d|[.;:,]$", bare.strip()) and words[0].lower() != "see"
            and words[0][0].isupper()
            and (all(word[0].isupper() for word in words if len(word) > 3) or {word.lower() for word in words} <= TITLE_WORDS))


def scope(pages: list[str]) -> str | None:
    """Return "Consolidated" or "Company" if a title on the pages says so, and "not stated" if none does.

    None if titles say both, because then only a person can tell which one the figure belongs to.
    """
    titles = [line.translate(PLAIN).strip() for page in pages for line in page.splitlines() if _is_title(line.translate(PLAIN))]
    found = [name for name, sign in (("Consolidated", CONSOLIDATED), ("Company", COMPANY)) if any(map(sign.search, titles))]
    return None if len(found) > 1 else (found or [NOT_STATED])[0]
