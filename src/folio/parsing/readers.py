"""Read pages with Docling or pdfplumber, and save each page as soon as it is read.

Covers FR-060 (default and fallback parser), FR-035 (a record of each model call) and rules VIII and IX.
Adapted from the reference project. Changed: folders go by file ID, model calls are recorded, a filing that
was not supplied for the pilot cannot be saved where assistants may read, and word and line positions are kept.
"""
import json
import os
import time
from collections import Counter
from pathlib import Path

import pdfplumber

from .. import paths
from ..records.store import Records
from .page_text import LETTER_GAP, file_id

# Both run on this computer. They find where things are. They do not write or judge any figure.
DOCLING_MODELS = {"docling-layout-heron": "finding headings, paragraphs and tables",
                  "docling-tableformer v2.3.0": "finding table rows and columns"}


class ParserFailed(RuntimeError):
    """A parser could not read a page. The message names the parser and the page."""


def docling_options():
    """Return Docling's settings.

    OCR is on by default, and is turned off because rule VIII requires approval for it. Cell matching takes the
    text of each cell from the PDF itself, so that no figure comes from a model.
    """
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    options = PdfPipelineOptions()
    options.do_ocr = False
    options.table_structure_options.do_cell_matching = True
    return options


def docling_reader():
    """Return a function that reads one page with Docling. Loading the models is slow, so make it once.

    Needs the models on this computer. If they are missing, reading fails and nothing is downloaded, because
    a run must work without the internet.
    """
    os.environ["HF_HUB_OFFLINE"] = "1"  # must be set before Docling is imported to have any effect
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter, PdfFormatOption
    converter = DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=docling_options())})

    def read(path: Path, page: int) -> dict:
        """Return Docling's own output for one page. An unreadable page raises an error."""
        found = converter.convert(path, page_range=(page, page)).document.export_to_dict()
        for table in found.get("tables", []):
            table["data"].pop("grid", None)  # repeats the cells, and doubles the size of the file
        return found
    return read


def pdfplumber_reader():
    """Return a function that reads one page with pdfplumber: text, words, lines with their font, and tables."""

    def read(path: Path, page: int) -> dict:
        """Return one page as plain values that can be saved as JSON."""
        with pdfplumber.open(path) as document:
            found = document.pages[page - 1]
            words = [{"text": w["text"], "x0": round(w["x0"], 1), "x1": round(w["x1"], 1),
                      "top": round(w["top"], 1), "bottom": round(w["bottom"], 1)}
                     for w in found.extract_words(x_tolerance=LETTER_GAP)]
            tables = [{"box": [round(v, 1) for v in table.bbox],
                       "rows": table.extract(x_tolerance=LETTER_GAP)} for table in found.find_tables()]
            return {"text": found.extract_text(x_tolerance=LETTER_GAP) or "", "words": words,
                    "lines": [_line(line) for line in found.extract_text_lines(x_tolerance=LETTER_GAP)],
                    "tables": tables, "width": float(found.width), "height": float(found.height)}
    return read


def _line(line: dict) -> dict:
    """Return one line of text with its position, and the font size and name used by most of its letters."""
    fonts = Counter((round(c["size"], 1), c["fontname"]) for c in line["chars"] if c["text"].strip())
    size, name = fonts.most_common(1)[0][0] if fonts else (0.0, "")
    return {"text": line["text"], "x0": round(line["x0"], 1), "x1": round(line["x1"], 1),
            "top": round(line["top"], 1), "bottom": round(line["bottom"], 1), "size": size, "font": name}


READERS = {"docling": docling_reader, "pdfplumber": pdfplumber_reader}


def page_count(path: Path) -> int:
    """Return the number of physical pages. A damaged or locked file raises an error."""
    with pdfplumber.open(path) as document:
        return len(document.pages)


def _place(identity: str, parser: str, page: int, folder: Path) -> Path:
    """Return where one page of one parser is saved."""
    return folder / identity / parser / f"p{page:04d}.json"


def _check_folder(identity: str, folder: Path) -> None:
    """Raise PermissionError if a filing that was not supplied would be saved where assistants may read.

    Rule IX lets assistants read only the 10 supplied filings. A later filing belongs to the client.
    """
    if folder.resolve() != paths.PARSED.resolve():
        return
    supplied = {file_id(path) for path in paths.FILINGS.glob("*.pdf")}
    if identity not in supplied:
        raise PermissionError("Only the supplied filings may be saved in the development folder")


def save_pages(path: Path, parser: str, folder: Path, records: Records, reader=None, pages=None,
               stop_on_error: bool = False, say=lambda text: None) -> dict:
    """Read every page that is not saved yet, and save it. Return counts, failed pages and seconds.

    Takes the PDF, the parser's name, the folder to save in and where to record model calls. reader replaces
    the real parser in tests. A page that cannot be read is listed under "failed", so that the fallback can be
    used. With stop_on_error, it raises ParserFailed instead.
    """
    identity = file_id(path)
    _check_folder(identity, folder)
    result = {"saved": 0, "already": 0, "failed": [], "seconds": 0.0}
    for page in pages or range(1, page_count(path) + 1):
        target = _place(identity, parser, page, folder)
        if target.exists():
            result["already"] += 1
            continue
        reader = reader or READERS[parser]()
        start, error = time.perf_counter(), None
        try:
            found = reader(path, page)
        except Exception as problem:  # any page can break a parser; the other pages must still be read
            error = problem
        seconds = round(time.perf_counter() - start, 2)
        result["seconds"] += seconds
        if parser == "docling":
            for model, purpose in DOCLING_MODELS.items():
                records.add_model_call(model, purpose, tokens=None, success=error is None, seconds=seconds)
        if error:
            if stop_on_error:
                raise ParserFailed(f"{parser} could not read page {page}: {type(error).__name__}") from error
            result["failed"].append(page)
            say(f"  page {page}: {parser} failed ({type(error).__name__})")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")  # a stopped run must never leave half a page that looks whole
        part.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
        part.replace(target)
        result["saved"] += 1
    return result


def load(path: Path, parser: str, page: int, folder: Path) -> dict | None:
    """Return one saved page, or None if the parser failed on it or has not read it."""
    target = _place(file_id(path), parser, page, folder)
    return json.loads(target.read_text(encoding="utf-8")) if target.exists() else None
