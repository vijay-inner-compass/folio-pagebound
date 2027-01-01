"""A form for the evidence that Vijay marks by hand, and a check that it is really on the named pages.

Covers FR-030, FR-056 and rule IX, and contracts/scoring-rules.md.
Adapted from the reference project. Changed: a simpler form, signs and brackets must match, and nothing from the
evidence is printed. Only question IDs and field names are, so that the output can be shared.

Only Vijay runs this on the real evidence, because it opens data/evidence/:
    python -m folio.evaluation.evidence form     makes the blank form, once
    python -m folio.evaluation.evidence check    checks what is filled in so far
"""
import re
import sys
import tomllib
from pathlib import Path

from .. import paths
from ..parsing.page_text import page_texts, squash

QUESTIONS = 25  # the answerable ones; the other 5 have no evidence to mark
NEEDED = ("file", "pages", "text", "values", "period", "unit", "scope")
NOT_STATED = "not stated"

GUIDE = """# Marked evidence. Private: never commit, share or paste this file.
#
# Fill in one block for each answerable question. Blocks with a blank id are ignored, so you can stop at any time.
# Mark the five quick-check questions first, and set quick_check = true for them.
#
#   id        the question's ID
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
# If a question needs evidence from two places, copy its [[questions.evidence]] part.
# Check at any time: python -m folio.evaluation.evidence check
"""
BLANK = """
[[questions]]
id = ""
quick_check = false
golden_answer_in_doubt = ""

  [[questions.evidence]]
  file = ""
  pages = []
  text = '''
'''
  values = []
  period = ""
  unit = ""
  scope = ""
  context = []
"""


def make_form() -> None:
    """Write the blank form to data/evidence/. Stops if the file exists, so that marked evidence is never lost."""
    if paths.EVIDENCE_FILE.exists():
        raise SystemExit("The form already exists. Nothing was changed.")
    paths.EVIDENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    paths.EVIDENCE_FILE.write_text(GUIDE + BLANK * QUESTIONS, encoding="utf-8")


def _empty(value) -> bool:
    """Return True if a field was left out or left blank."""
    return not (value.strip() if isinstance(value, str) else value)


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
    marked = "".join(lines)
    # "1,234" is also inside "(1,234)", so a value without its bracket must be looked for with care.
    if any(not re.search(rf"(?<![\d(.,-]){re.escape(squash(v))}(?![\d)])", marked) for v in item["values"]):
        found.append("not inside the marked text: values")
    return found


def check(path: Path, filings: Path) -> dict:
    """Check the form against the filings. Return how many questions are marked and ready, and the problems.

    Blank questions are ignored. A form that cannot be read gives one problem with its line number, and never the
    line itself. "Ready" means that the words are on the page. It does not prove that the meaning is right.
    """
    report = {"marked": 0, "ready": 0, "quick_check": 0, "problems": []}
    try:
        questions = tomllib.loads(path.read_text(encoding="utf-8")).get("questions", [])
    except tomllib.TOMLDecodeError as error:
        line = re.search(r"line (\d+)", str(error))
        report["problems"].append("The form cannot be read. Look at " + (f"line {line.group(1)}" if line else "its end"))
        return report
    texts, seen = {}, set()
    for question in questions:
        name = str(question.get("id", "")).strip()
        if not name:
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
    for problem in report["problems"]:
        print(f"  {problem}")


def main() -> None:
    """Run "form" or "check". Anything else prints how to use it."""
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    if action == "form":
        make_form()
        print("The blank form is data/evidence/evidence.toml.")
    elif action == "check":
        if not paths.EVIDENCE_FILE.exists():
            raise SystemExit("There is no form yet. Run: python -m folio.evaluation.evidence form")
        show(check(paths.EVIDENCE_FILE, paths.FILINGS))
    else:
        raise SystemExit("Use: python -m folio.evaluation.evidence form, or check")


if __name__ == "__main__":
    main()
