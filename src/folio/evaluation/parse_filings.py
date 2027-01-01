"""Read the supplied filings with one parser, for the parser comparison and for development.

Covers FR-027 and FR-035, and rule IX: only filings in data/filings/ are read, and nothing goes to data/live/.

    python -m folio.evaluation.parse_filings docling
    python -m folio.evaluation.parse_filings pdfplumber

The two can run at the same time. Each page is saved when it is done, so a stopped run continues where it was.
"""
import json
import sys

from .. import paths
from ..parsing import readers
from ..records.store import Records


def run(parser: str, reader=None, say=print) -> None:
    """Read every supplied filing with one parser, and save the time for each.

    reader replaces the real parser in tests. Failed pages are named and can be tried again with a second run. The
    time adds up over runs, because a run that only skips finished pages says nothing about the parser.
    """
    records, file = Records(paths.DEVELOPMENT_RECORDS), paths.ARTIFACTS / f"parse-times-{parser}.json"
    times = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    reader = reader or readers.READERS[parser]()  # made once, because loading Docling's models is slow
    for path in sorted(paths.FILINGS.glob("*.pdf")):
        result = readers.save_pages(path, parser, paths.PARSED, records, reader=reader, say=say)
        before = times.get(path.name, {"seconds": 0.0})
        times[path.name] = {"pages": readers.page_count(path), "failed": result["failed"],
                            "seconds": round(before["seconds"] + result["seconds"], 1)}
        file.write_text(json.dumps(times, indent=1), encoding="utf-8")
        say(f"{path.name}: {result['saved']} pages read, {result['already']} already done, {len(result['failed'])} failed")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in readers.READERS:
        raise SystemExit("Use: python -m folio.evaluation.parse_filings docling, or pdfplumber")
    run(sys.argv[1])
