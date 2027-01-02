"""A form for the evidence that Vijay marks by hand, and a check that it is really on the named pages.

Covers FR-030, FR-056 and rule IX, and contracts/scoring-rules.md.
Adapted from the reference project. Changed: a simpler form, signs and brackets must match, and nothing from the
evidence is printed. Only question IDs and field names are, so that the output can be shared.

Only Vijay runs this on the real evidence, because it opens data/evidence/ and data/golden/:
    python -m folio.evaluation.evidence form       makes the blank form, once
    python -m folio.evaluation.evidence prefill    adds each question of the golden dataset, with suggested lines
    python -m folio.evaluation.evidence check      checks what is filled in so far

A suggestion is never evidence. Each one says checked = false until a person changes it, and until then the question
counts as not marked.
"""
import csv
import json
import re
import sys
import tomllib
from pathlib import Path

from .. import paths
from ..parsing.page_text import CURRENCY_SIGNS, PLAIN, page_texts, squash

QUESTIONS = 25  # the answerable ones; the other 5 have no evidence to mark
NEEDED = ("file", "pages", "text", "values", "period", "unit", "scope")
NOT_STATED = "not stated"
# The columns of the golden dataset that prefill reads, as given by Vijay on 2027-01-02.
ID, FILE, PAGE, CONTEXT = GOLDEN_COLUMNS = ("question_id", "source_document", "source_page", "ground_truth_context")
MOST_LINES = 5  # more than this is no longer a suggestion, but a page to read
BY_HAND = "# look by hand"

GUIDE = """# Marked evidence. Private: never commit, share or paste this file.
#
# Fill in one block for each answerable question. Blocks with a blank id are ignored, so you can stop at any time.
# Mark the five quick-check questions first, and set quick_check = true for them.
#
#   id        the question's ID
#   checked   true only after you have compared this question with the PDF page. Until then it counts as not marked
#   golden_answer_in_doubt   leave "" or say why the filing disagrees
#   file      the PDF's file name, as in data/filings
#   pages     physical PDF pages, counted from 1, such as [42] or [42, 43]. Include heading and footnote pages
#   text      the exact words and figures, between the ''' marks. Each line is looked up on its own. Keep brackets
#   values    the figures that must be found, as printed: ["(1,234)", "5.6%"]. For a question about words, the key words
#   period    as printed, or "not stated"
#   unit      the figure's own unit as printed, such as "in thousands" or "%", or "not stated"
#   scope     "Consolidated", "Company" or "not stated"
#   context   other words that a reader needs, such as a segment or a table title. May stay []
#
# Lines added by prefill are only suggestions. Correct them, fill in the other fields, and then set checked = true.
# If a question needs evidence from two places, copy its [[questions.evidence]] part.
# Check at any time: python -m folio.evaluation.evidence check
"""


def _block(name: str = "", pieces=None) -> str:
    """Return the form's text for one question. pieces holds (file, pages, lines) for each piece of evidence.

    Without arguments it is a blank question. A piece without lines says "look by hand".
    """
    text = f"""
[[questions]]
id = {json.dumps(name)}
quick_check = false
checked = false
golden_answer_in_doubt = ""
"""
    for file, pages, lines in pieces or [("", [], None)]:
        words = "".join(line + "\n" for line in lines or [])
        text += f"""
  [[questions.evidence]]{'  ' + BY_HAND if lines == [] else ''}
  file = {json.dumps(file)}
  pages = {pages}
  text = '''
{words}'''
  values = []
  period = ""
  unit = ""
  scope = ""
  context = []
"""
    return text


def make_form() -> None:
    """Write the blank form to data/evidence/. Stops if the file exists, so that marked evidence is never lost."""
    if paths.EVIDENCE_FILE.exists():
        raise SystemExit("The form already exists. Nothing was changed.")
    paths.EVIDENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    paths.EVIDENCE_FILE.write_text(GUIDE + _block() * QUESTIONS, encoding="utf-8")


def _empty(value) -> bool:
    """Return True if a field was left out or left blank."""
    return not (value.strip() if isinstance(value, str) else value)


def holds(text: str, value: str) -> bool:
    """Return True if the text holds a value exactly as printed, with its sign and brackets.

    Spaces may differ, because PDFs place them differently, but never between two digits: "12 3" is two columns and
    not 123. "1,234" is not found inside "(1,234)", "-1,234" or "1,234,000", because those are other figures.
    """
    def tidy(words: str) -> str:
        """Return text with plain signs, and with brackets, currency signs and % close to their number."""
        words = re.sub(rf"(?<=[({re.escape(CURRENCY_SIGNS)}])\s+", "", words.translate(PLAIN).lower())
        return re.sub(r"\s+(?=[)%])", "", words)

    letters = re.sub(r"\s+", " ", tidy(value).strip())
    pattern = re.escape(letters[:1])
    for before, letter in zip(letters, letters[1:]):
        number = all(c.isdigit() or c in ",." for c in (before, letter))
        pattern += (r"\s*" if letter != " " and not number else "") + (r"\s*" if letter == " " else re.escape(letter))
    signs = re.escape(CURRENCY_SIGNS)
    return bool(letters and re.search(rf"(?<![\d(.,-])(?<![(-][{signs}]){pattern}(?!\d|[.,]\d|\))", tidy(text)))


def _problems(item: dict, texts: list[str] | None) -> list[str]:
    """Return what is wrong with one piece of evidence, in field names only.

    texts holds the text of every page of its filing, or is None if there is no such file.
    """
    missing = [name for name in NEEDED if _empty(item.get(name))]
    if missing:
        return ["missing: " + ", ".join(missing)]
    if texts is None:
        return ["no such file: file"]
    if any(not isinstance(p, int) or not 1 <= p <= len(texts) for p in item["pages"]):
        return ["no such page: pages"]
    page = "\n".join(squash(texts[p - 1]) for p in item["pages"])
    lines = [squash(line) for line in item["text"].splitlines() if line.strip()]
    wanted = {"text": lines, "period": [item["period"]], "unit": [item["unit"]], "scope": [item["scope"]],
              "context": item.get("context") or []}
    lost = [name for name, words in wanted.items()
            if any(squash(w) not in page for w in words if w.strip().lower() != NOT_STATED)]
    found = ["not found on the named pages: " + ", ".join(lost)] if lost else []
    if any(not holds(item["text"], value) for value in item["values"]):
        found.append("not inside the marked text: values")
    return found


class Unreadable(ValueError):
    """The form is not valid TOML. The message gives a line number, and never the line itself."""


def load(path: Path) -> list[dict]:
    """Return every question in the form, also blank and unchecked ones. Raises Unreadable if it cannot be read."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8")).get("questions", [])
    except tomllib.TOMLDecodeError as error:
        line = re.search(r"line (\d+)", str(error))
        raise Unreadable("The form cannot be read. Look at " + (f"line {line.group(1)}" if line else "its end")) from None


def check(path: Path, filings: Path) -> dict:
    """Check the form against the filings. Return how many questions are marked and ready, and the problems.

    Blank questions are ignored. A question without checked = true is not marked: only its ID is
    given. A form that cannot be read gives one problem with its line number, and never the line itself. "Ready" means that the words are on the page. It does not prove that the meaning is right.
    """
    report = {"marked": 0, "ready": 0, "quick_check": 0, "unchecked": [], "problems": []}
    try:
        questions = load(path)
    except Unreadable as error:
        report["problems"].append(str(error))
        return report
    texts, seen = {}, set()
    for question in questions:
        name = str(question.get("id", "")).strip()
        if not name:
            continue
        if question.get("checked") is not True:  # only a plain true, so that a typing mistake cannot count
            report["unchecked"].append(name)
            continue
        report["marked"] += 1
        report["quick_check"] += bool(question.get("quick_check"))
        problems = ["used twice: id"] if name in seen else []
        seen.add(name)
        pieces = question.get("evidence", [])
        if not pieces:
            problems.append("missing: evidence")
        for number, item in enumerate(pieces, start=1):
            file = str(item.get("file", ""))
            if file and file not in texts:
                source = filings / file
                texts[file] = page_texts(source) if source.is_file() else None
            problems += [f"evidence {number}: {problem}" for problem in _problems(item, texts.get(file))]
        report["ready"] += not problems
        report["problems"] += [f"{name}, {problem}" for problem in problems]
    return report


def show(report: dict) -> None:
    """Print the report. It holds only counts, question IDs, field names and line numbers."""
    print(f"Marked: {report['marked']} of {QUESTIONS}. Ready: {report['ready']}. Quick check: {report['quick_check']} of 5.")
    if report["unchecked"]:
        print(f"Not checked yet, so not marked: {', '.join(report['unchecked'])}")
    for problem in report["problems"]:
        print(f"  {problem}")


# --- Suggestions from the golden dataset ----------------------------------------------------------------------

class MissingColumn(ValueError):
    """A CSV file lacks a column. The message names it, and nothing from the file."""


def rows_of(source: Path, columns: tuple[str, ...]) -> list[dict]:
    """Return these columns of every row in a CSV file. Raises MissingColumn if one is not there.

    A similar column is never used in its place, because a wrong page would look like a right one.
    """
    data = source.read_bytes()
    try:
        words = data.decode("utf-8-sig")
    except UnicodeDecodeError:  # saved by a spreadsheet on Windows
        words = data.decode("cp1252", errors="replace")
    reader = csv.DictReader(words.splitlines(keepends=True))
    missing = [name for name in columns if name not in (reader.fieldnames or [])]
    if missing:
        raise MissingColumn(f"The CSV has no column {', '.join(missing)}.")
    return [{name: (row[name] or "").strip() for name in columns} for row in reader]


def _pages(words: str) -> list[int]:
    """Return the pages that a cell names, such as "42", "42-43" or "p. 42, 45". Empty if it is not clear."""
    plain = re.sub(r"\b(?:pages?|pp?)\b\.?|\.0\b", " ", words.translate(PLAIN), flags=re.I)
    pages = []
    for part in re.split(r"[,;&]|\band\b", plain):
        found = re.fullmatch(r"\s*(\d{1,4})\s*(?:-\s*(\d{1,4})\s*)?", part)
        if not found or not 0 <= int(found.group(2) or found.group(1)) - int(found.group(1)) <= 20:
            return []
        pages += range(int(found.group(1)), int(found.group(2) or found.group(1)) + 1)
    return sorted(set(pages))


def suggest(text: str, context: str) -> list[str]:
    """Return up to five lines of a page, as printed and in order, that are most like the context. Empty if none is.

    A line is like it if it holds one of its figures, with the same sign and brackets, or enough of its words. A year
    counts as a word only, because it stands on almost every page.
    """
    signless = re.sub(rf"[{re.escape(CURRENCY_SIGNS)}]\s*", "", context.translate(PLAIN))
    numbers = {n.rstrip(".,") for n in re.findall(r"\(\d[\d,.]*%?\)|(?<![\w.,-])-?\d[\d,.]*%?", signless)}
    figures = {n for n in numbers if len(n) > 1 and not re.fullmatch(r"\(?(?:19|20)\d\d\)?", n)}
    words = {w for w in re.findall(r"[a-z]{4,}", context.lower())} - {"that", "with", "from", "were", "this", "which"}
    enough, ranked = min(3, (len(words) + 1) // 2), []
    for place, line in enumerate(text.splitlines()):
        if "'''" in line or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", line):
            continue  # the form could not hold it as printed
        plain = re.sub(rf"[{re.escape(CURRENCY_SIGNS)}]\s*", "", line)
        same_figures = sum(holds(plain, figure) for figure in figures)
        same_words = len(words & set(re.findall(r"[a-z]{4,}", line.lower())))
        if same_figures or (words and same_words >= enough):
            ranked.append((-same_figures, -same_words, place, line))
    return [line for *_, line in sorted(sorted(ranked)[:MOST_LINES], key=lambda found: found[2])]


def _piece(row: dict, texts: dict) -> tuple[str, list[int], list[str]]:
    """Return (file, pages, suggested lines) for one row. texts keeps the pages of each filing that was read."""
    name = row[FILE]
    path = next((path for path in (paths.FILINGS / name, paths.FILINGS / f"{name}.pdf")
                 if name and path.parent == paths.FILINGS and path.is_file()), None)  # never a way to another folder
    pages = _pages(row[PAGE])
    if not path:
        return name, pages, []
    if path not in texts:
        texts[path] = page_texts(path)
    if not pages or not all(1 <= page <= len(texts[path]) for page in pages):
        return path.name, pages, []
    return path.name, pages, suggest("\n".join(texts[path][page - 1] for page in pages), row[CONTEXT])


def prefill(source: Path) -> dict:
    """Add each question of the golden dataset to the end of the form. Return the counts, and the IDs to do by hand.

    Nothing that is in the form already is changed, and an ID that is there is not added again. A row without any
    source is left out, because it has nothing to mark.
    """
    exists = paths.EVIDENCE_FILE.exists()
    try:
        known = {str(q.get("id", "")).strip() for q in load(paths.EVIDENCE_FILE)} if exists else set()
    except Unreadable as error:
        raise SystemExit(f"{error}. Nothing was written.") from None
    try:
        rows = rows_of(source, GOLDEN_COLUMNS)
    except MissingColumn as error:
        raise SystemExit(f"{error} Nothing was written.") from None
    groups, texts, no_source = {}, {}, 0
    for row in rows:
        if all(row[name].lower() in ("", "-", "none", "n/a", "na") for name in (FILE, PAGE)):
            no_source += 1
        elif row[ID]:
            groups.setdefault(row[ID], []).append(row)
    made = {name: [_piece(row, texts) for row in rows] for name, rows in groups.items() if name not in known}
    if made:
        paths.EVIDENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(paths.EVIDENCE_FILE, "a", encoding="utf-8") as form:
            form.write(("" if exists else GUIDE) + "".join(_block(name, pieces) for name, pieces in made.items()))
    return {"added": len(made), "already": len(groups) - len(made), "no_source": no_source,
            "by_hand": [name for name, pieces in made.items() if not all(lines for *_, lines in pieces)]}


def _golden_file() -> Path:
    """Return the only CSV in data/golden/. Stops if there are none or several, because a guess could be wrong."""
    found = sorted(paths.GOLDEN.glob("*.csv"))
    if len(found) != 1:
        raise SystemExit(f"data/golden/ holds {len(found)} CSV files. Use: python -m folio.evaluation.evidence prefill PATH")
    return found[0]


def main(words: list[str] | None = None) -> None:
    """Run "form", "prefill" or "check". Anything else prints how to use it. Takes the words typed after the name."""
    action, *rest = (sys.argv[1:] if words is None else words) or [""]
    if action == "form" and not rest:
        make_form()
        print("The blank form is data/evidence/evidence.toml.")
    elif action == "prefill" and len(rest) < 2:
        source = Path(rest[0]) if rest else _golden_file()
        if not source.is_file():
            raise SystemExit("There is no such CSV file. Nothing was written.")
        done = prefill(source)
        print(f"Added: {done['added']}. Already in the form: {done['already']}. Rows without a source: {done['no_source']}.")
        if done["by_hand"]:
            print(f"Look by hand: {', '.join(done['by_hand'])}")
        print("Each one counts as not marked until you check it and set checked = true.")
    elif action == "check" and not rest:
        if not paths.EVIDENCE_FILE.exists():
            raise SystemExit("There is no form yet. Run: python -m folio.evaluation.evidence form")
        show(check(paths.EVIDENCE_FILE, paths.FILINGS))
    else:
        raise SystemExit("Use: python -m folio.evaluation.evidence form, prefill or check")


if __name__ == "__main__":
    main()
