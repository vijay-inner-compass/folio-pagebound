"""Record the company of a filing that a person has checked, when Folio could not find it.

Covers FR-073, plan section 4 and "Confirming a company" in contracts/operations-workflow.md.
The name must be printed on the page that the person gives. Folio never suggests one, and sends nothing outside.
"""
import re
from pathlib import Path

from .. import messages, paths
from ..parsing.page_text import PLAIN, file_id, squash, text_on_page
from ..records.store import Records


class Refused(ValueError):
    """The confirmation is not accepted, and nothing was recorded. The message says why."""


def confirm(records: Records, file: str, name: str | None, page: str | None, person: str | None) -> tuple[dict, bool]:
    """Record the company of a file. Return the confirmation that counts now, and whether it is new.

    Takes what the person typed: the file's name, the company, the physical page and their own name. Raises Refused
    with the reason. Only a filing whose latest result is "no company was found" can be confirmed.
    """
    missing = [option for option, value in (("--company", re.search(r"\w", name or "")), ("--page", page),
                                            ("--by", (person or "").strip())) if not value]
    if missing:
        raise Refused(f"Missing: {', '.join(missing)}.")
    if not page.strip().isdecimal():
        raise Refused("The page must be a number: the page of the PDF, counted from 1.")
    number, person = int(page), " ".join(person.split())
    path = _find(file)
    identity = file_id(path)
    earlier = records.confirmation(identity)
    if earlier and (squash(earlier["company"]), earlier["page"], earlier["confirmed_by"]) == (
            squash(name), number, person):
        return earlier, False
    _check_result(records, identity, earlier)
    records.add_confirmation(identity, _as_printed(path, number, name), number, person)
    return records.confirmation(identity), True


def _find(file: str) -> Path:
    """Return the path of a file in the intake folder, or among the supplied filings. Raises Refused if not there."""
    for folder in (paths.INTAKE, paths.FILINGS):
        path = folder / file
        if path.parent == folder and path.is_file():  # a name only, never a way into another folder
            return path
    raise Refused(f"There is no file {file} in the intake folder or among the supplied filings.")


def _check_result(records: Records, identity: str, earlier: dict | None) -> None:
    """Raise Refused unless the latest result of the filing is a review because no company was found."""
    last = records.last_run(identity)
    if not last or last["result"] == "processing":
        raise Refused("Folio has not checked this filing yet. Run folio run first.")
    if any(f["company"] for f in records.all("filing") if f["file_id"] == identity):
        raise Refused("Folio found the company in this filing.")
    if earlier and any(u["file_id"] == identity and u["sent"] and u["time"] >= earlier["time"]
                       for u in records.all("upload")):
        raise Refused("This filing was already uploaded with a confirmed name. "
                      "Ask Engineering to remove the filing first.")
    if last["reason"] != messages.NO_COMPANY.reason:
        raise Refused(f"This filing did not stop because of its company. Latest result: {last['result']}. "
                      f"{last['reason']}")


def _as_printed(path: Path, page: int, name: str) -> str:
    """Return the name with the spelling of the page. Raises Refused if the name is not printed there.

    Spaces and capitals may differ, because PDFs place spaces differently. Words and punctuation must be the same,
    and the name must not begin or end inside a longer word, such as "idgets" or the "up" of "Made-up".
    """
    try:
        text = text_on_page(path, page)
    except ValueError as error:  # the words are Folio's own, and give the number of pages
        raise Refused(f"{error}.") from None
    if not text.strip():
        raise Refused(f"Page {page} has no text, so the name cannot be checked.")
    letters = re.sub(r"\s+", "", name.translate(PLAIN))
    pattern = r"(?<!\w)(?<!\w[-'])" + r"\s*".join(map(re.escape, letters)) + r"(?!\w|[-']\w)"
    plain = text.translate(PLAIN)  # one character for one, so a place in it is the same place on the page
    found = re.search(pattern, plain) or re.search(pattern, plain, re.I)  # the same capitals are the better match
    if not found:
        raise Refused(f"This name is not printed on page {page}.")
    return " ".join(text[found.start():found.end()].split())
