"""Compare both parsers with values that Vijay wrote by hand before seeing any parser output.

Covers FR-027 and FR-061, rule V, and plan section 2 (Parser comparison).
Adapted from the reference project. Changed: reading order, footnotes, continuing tables and heading levels are
compared too, and another page is proposed for testing each fix.

    python -m folio.evaluation.parsers form     makes data/expected/expected.toml, once
    python -m folio.evaluation.parsers check    compares, and saves the result and page images in artifacts/
"""
import re
import sys
import tomllib
from pathlib import Path

from .. import paths, settings
from ..parsing import assemble, readers
from ..parsing.page_text import file_id, squash

RESULT = "parser-check.md"
GUIDE = """# Expected values, written by hand from the PDF pages before seeing any parser output (rule V).
#
#   filing         a word from the file name
#   pages          physical PDF pages, counted from 1
#   reading_order  the first few words of three to five places on the page, in the order a person reads them
#   footnotes      the first few words of each note that belongs to a table
#   continues      only for a table on two pages: "joined" or "flagged"
#   cells          row name, the words above the column, and the value as printed, with its brackets
#   level          "main", "sub" or "unclear"
#
# Choose a cell whose neighbour is very different, so that a mistake cannot hide. Blank places are ignored.
"""


def _form() -> str:
    """Return the form. The values for Medallion 45 and Wheeler 69 were written earlier, in the decision journey."""
    known = {("Medallion", "[45]"): [("Total interest income", '"Consumer Lending", "Home Improvement"', "44,703"),
                                     ("Net income (loss) after taxes", '"Corporate and Other Investments"', "(11,137)"),
                                     ("Total interest income", '"Recreation"', "139,145")],
             ("Wheeler", "[69]"): [("JANAF", '"Initial Cost", "Land"', "8,267"),
                                   ("CDR Total", '"Initial Cost", "Land"', "47,899"),
                                   ("Totals", '"Initial Cost", "Land"', "91,938")]}
    text = GUIDE
    for filing, pages in [("Medallion", "[28]"), ("Medallion", "[45]"), ("Wheeler", "[69]"), ("Incyte", "[42, 43]"),
                          ("Armadale", "[23, 24]"), ("Weis", "[4]")]:
        text += f'\n[[pages]]\nfiling = "{filing}"\npages = {pages}\nreading_order = []\nfootnotes = []\n'
        if "," in pages:
            text += f'continues = "{"flagged" if filing == "Incyte" else ""}"\n'
        for row, column, value in known.get((filing, pages), [("", "", "")] * 3):
            text += f'\n  [[pages.cells]]\n  row = "{row}"\n  column = [{column}]\n  value = "{value}"\n'
    for filing, pages in [("Medallion", "[28, 29]"), ("Armadale", "[32, 33]")]:
        text += f'\n[[headings]]\nfiling = "{filing}"\npages = {pages}\n'
        text += '\n  [[headings.items]]\n  text = ""\n  level = ""\n' * 4
    return text


# --- Comparing ---------------------------------------------------------------

def _value(text: str) -> str:
    """Return a value without spaces, currency and percent signs. Brackets and minus signs stay, because they matter."""
    return re.sub(r"[$%£€]", "", squash(text))


def _column(columns: list[list[str]], words: list[str]) -> int | None:
    """Return the one column whose headings hold all the words, or None if none or several do.

    The first column is skipped. It holds the row names, and its heading often lists the years.
    """
    wanted = [squash(word) for word in words]
    parts = [[squash(part) for part in column] for column in columns]
    exact = [i for i, column in enumerate(parts) if i and all(word in column for word in wanted)]
    loose = [i for i, column in enumerate(parts) if i and all(word in "".join(column) for word in wanted)]
    return next((found[0] for found in (exact, loose) if len(found) == 1), None)


def _cell(blocks: list[dict], cell: dict) -> str:
    """Return "ok" or what is wrong with one expected cell. The best answer over all tables on the page counts."""
    answers = []
    for table in (b for b in blocks if b["type"] == "table"):
        place = _column(table["columns"], cell["column"])
        for row in table["rows"]:
            if row and squash(row[0]) == squash(cell["row"]):
                if place is None or place >= len(row):
                    answers.append("column unclear")
                elif _value(row[place]) == _value(cell["value"]):
                    return "ok"
                else:
                    answers.append(f"wrong value: {row[place]}")
    return next((a for a in answers if a.startswith("wrong")), answers[0] if answers else "row not found")


def _order(blocks: list[dict], places: list[str]) -> str:
    """Return "ok", or the first place that is missing or comes too early."""
    text = "\n".join(squash(" ".join(" ".join(c) for c in b["columns"]) + b["text"] if b["type"] == "table" else b["text"])
                     for b in blocks)
    lost = [place for place in places if squash(place) not in text]
    if lost:
        return f"not found: {lost[0]}"
    at = -1
    for place in places:
        found = text.find(squash(place), at + 1)
        if found < 0:
            return f"wrong order: {place}"
        at = found
    return "ok"


def compare(blocks: list[dict], expected: dict) -> list[dict]:
    """Return one result for each thing that was written down for a page: check, what and result.

    The result is "ok" or says what is wrong. Blank places in the form are skipped, so that it can be filled in steps.
    """
    found = []
    if expected.get("reading_order"):
        found.append({"check": "reading order", "what": f"{len(expected['reading_order'])} places",
                      "result": _order(blocks, expected["reading_order"])})
    for cell in expected.get("cells", []):
        if cell["row"] and cell["value"]:
            found.append({"check": "cell", "what": f"{cell['row']} | {', '.join(cell['column'])}", "result": _cell(blocks, cell)})
    linked = [squash(note["text"]) for b in blocks if b["type"] == "table" for note in b["footnotes"]]
    for note in expected.get("footnotes", []):
        good = any(text.startswith(squash(note)) for text in linked)
        found.append({"check": "footnote", "what": note, "result": "ok" if good else "not linked to a table"})
    return found


def compare_headings(blocks: list[dict], expected: list[dict]) -> list[dict]:
    """Return one result for each expected heading. Before T053 every level is "unclear", which is reported as such."""
    levels = {squash(b["text"]): b["heading_level"]["level"] for b in blocks if b["type"] == "heading"}
    found = []
    for item in expected:
        if item["text"]:
            level = levels.get(squash(item["text"]))
            found.append({"check": "heading level", "what": item["text"], "result":
                          "not found" if level is None else "ok" if level == item["level"] else f"wrong level: {level}"})
    return found


def propose(flags: dict[str, list[dict]], reason: str, failed: tuple[str, int]) -> list[tuple[str, int]]:
    """Return up to three other (file, page) pairs with the same problem, for testing a fix. Vijay approves one.

    Other filings come first. A fix that works only in the filing it was made for proves little.
    """
    others = {(file, flag["page"]) for file, found in flags.items() for flag in found if flag["reason"] == reason} - {failed}
    return sorted(others, key=lambda pair: (pair[0] == failed[0], pair))[:3]


# --- Running it on the saved pages ----------------------------------------------

def _filing(word: str) -> Path | None:
    """Return the supplied filing whose name holds the word, or None."""
    return next((p for p in sorted(paths.FILINGS.glob("*.pdf")) if word.lower() in p.name.lower()), None)


def _image(path: Path, page: int) -> Path:
    """Save a picture of one page, so that a person can compare it with the result. Return where it is."""
    import pdfplumber
    target = paths.PAGE_IMAGES / f"{file_id(path)}-p{page:04d}.png"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with pdfplumber.open(path) as document:
            document.pages[page - 1].to_image(resolution=110).save(target)
    return target


def run(expected: dict) -> str:
    """Compare every page in the form with the saved pages, and return the result as Markdown.

    Pages that are not parsed yet are named and skipped. The text holds figures from the filings, so it belongs in
    artifacts/, which is never committed.
    """
    choice, lines, built = settings.load()["default"], ["# Parser check", ""], {}

    def whole(path: Path) -> dict:
        """Return the assembled filing, and build each filing only once."""
        if path not in built:
            built[path] = assemble.build(lambda parser, page: readers.load(path, parser, page, paths.PARSED),
                                         readers.page_count(path), choice)
        return built[path]

    for entry in expected.get("pages", []):
        path = _filing(entry["filing"])
        name = f"{entry['filing']} {'-'.join(map(str, entry['pages']))}"
        lines += [f"## {name}", ""]
        if not path or any(readers.load(path, p, n, paths.PARSED) is None for p in assemble.READ for n in entry["pages"]):
            lines += ["Not parsed yet, or one parser failed on it.", ""]
            continue
        lines += [f"Page images: {', '.join(_image(path, n).name for n in entry['pages'])}", "",
                  "| Check | What | " + " | ".join(assemble.READ) + " |", "|---|---|" + "---|" * len(assemble.READ)]
        found = [compare([b for n in entry["pages"] for b in read(readers.load(path, parser, n, paths.PARSED), n)], entry)
                 for parser, read in assemble.READ.items()]
        lines += [f"| {row[0]['check']} | {row[0]['what'].replace('|', '/')} | " + " | ".join(r["result"] for r in row) + " |"
                  for row in zip(*found)]
        flags = [f for f in whole(path)["flags"] if f["page"] in entry["pages"]]
        if entry.get("continues"):
            joined = any(b.get("carried") for b in whole(path)["blocks"] if b["page"] == entry["pages"][-1])
            flagged = any("between pages" in f["reason"] for f in flags)
            result = "joined" if joined else "flagged" if flagged else "neither"
            lines.append(f"| continues | expected {entry['continues']} | Folio: {result} | |")
        lines += ["", "Flags by Folio: " + ("; ".join(sorted({f"p.{f['page']} {f['reason']}" for f in flags})) or "none"), ""]
        everything = {p.name: whole(p)["flags"] for p in built}
        for flag in {f["reason"]: f for f in flags}.values():
            pages = propose(everything, flag["reason"], (path.name, flag["page"]))
            lines.append(f"- To test a fix for \"{flag['reason']}\": " + (", ".join(f"{f} p.{n}" for f, n in pages) or "no page found yet"))
        lines.append("")
    for entry in expected.get("headings", []):
        path = _filing(entry["filing"])
        if path and readers.load(path, choice["parser"], entry["pages"][0], paths.PARSED):
            blocks = [b for b in whole(path)["blocks"] if b["page"] in entry["pages"]]
            lines += [f"## Headings, {entry['filing']} {'-'.join(map(str, entry['pages']))}", "", "| Heading | Result |", "|---|---|"]
            lines += [f"| {r['what'].replace('|', '/')} | {r['result']} |" for r in compare_headings(blocks, entry["items"])] + [""]
    return "\n".join(lines)


def main() -> None:
    """Run "form" or "check". Anything else prints how to use it."""
    form, action = paths.EXPECTED / "expected.toml", sys.argv[1] if len(sys.argv) == 2 else ""
    if action == "form":
        if form.exists():
            raise SystemExit("The form already exists. Nothing was changed.")
        form.parent.mkdir(parents=True, exist_ok=True)
        form.write_text(_form(), encoding="utf-8")
        print("The form is data/expected/expected.toml.")
    elif action == "check":
        text = run(tomllib.loads(form.read_text(encoding="utf-8")))
        (paths.ARTIFACTS / RESULT).write_text(text, encoding="utf-8")
        print(f"Saved in artifacts/{RESULT}.")
    else:
        raise SystemExit("Use: python -m folio.evaluation.parsers form, or check")


if __name__ == "__main__":
    main()
