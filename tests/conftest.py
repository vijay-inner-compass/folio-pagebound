"""Shared stand-ins for all tests.

Covers FR-058 and rule XI: no test may reach Pinecone or the internet, and every figure is made up.
Adapted from the reference project: the Pinecone stand-in. Changed: it can also read back, delete, hide
records and fail with a chosen code. The PDF maker and the page makers are new.
"""
import hashlib
import socket
from types import SimpleNamespace as Thing

import pytest

LOCAL = {"127.0.0.1", "::1", "localhost"}


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    """Block every connection to another computer. A test that tries one fails, so no test can cost money."""
    real = socket.socket.connect

    def connect(self, address):
        """Stand in for the real connect. Allows this computer, because Python on Windows uses it internally."""
        if isinstance(address, tuple) and address[0] not in LOCAL:
            raise AssertionError(f"A test tried to reach {address[0]}")
        return real(self, address)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.delenv("PINECONE_API_KEY", raising=False)


class FakePinecone:
    """Behaves like the few Pinecone calls Folio uses, and remembers what it was sent."""

    def __init__(self, fail_first=0, dimension=1024, code=429):
        """Takes how many calls should fail first, the index size to report, and the error code to fail with."""
        self.data, self.made, self.embedded = {}, [], []
        self.failures, self.dimension, self.code = fail_first, dimension, code
        self.parameters, self.hidden = [], set()
        self.inference = Thing(embed=self._embed)

    def _embed(self, model, inputs, parameters):
        """Return made-up numbers for each text, or fail while failures are left."""
        if self.failures:
            self.failures -= 1
            error = RuntimeError("busy")
            error.status_code = self.code
            raise error
        self.embedded += inputs
        self.parameters.append(parameters)

        class Reply(list):
            """A list that also carries the token count, like the real reply."""
            usage = Thing(total_tokens=10 * len(inputs))
        return Reply(Thing(values=[hashlib.sha256(t.encode()).digest()[i % 32] / 255
                                   for i in range(parameters["dimension"])]) for t in inputs)

    def has_index(self, name):
        """True once an index was made, or when a test asks for an index of the wrong size."""
        return bool(self.made) or self.dimension != 1024

    def create_index(self, **settings):
        """Remember the settings of the new index."""
        self.made.append(settings)

    def describe_index(self, name):
        """Report the index size and a made-up address."""
        return Thing(dimension=self.dimension, host="fake")

    def Index(self, host):
        """Return this same stand-in, which also plays the index. The real client uses this name."""
        return self

    def upsert(self, vectors, namespace):
        """Store records by ID, so that the same ID replaces the earlier record, as in Pinecone."""
        self.data.setdefault(namespace, {}).update({v["id"]: v for v in vectors})

    def fetch(self, ids, namespace):
        """Return the records that exist. Hidden ones are left out, to imitate a record that did not arrive."""
        held = self.data.get(namespace, {})
        return Thing(vectors={i: held[i] for i in ids if i in held and i not in self.hidden})

    def delete(self, ids, namespace):
        """Remove records by ID. An unknown ID is ignored, as in Pinecone."""
        for record in ids:
            self.data.get(namespace, {}).pop(record, None)


@pytest.fixture
def pinecone():
    """Give a test a new, empty stand-in for Pinecone."""
    return FakePinecone()


def make_pdf(path, pages):
    """Write a small real PDF and return its path. Each page is a list of lines, or of (x, y, size, text)."""
    objects, kids = ["<< /Type /Catalog /Pages 2 0 R >>", None,
                     "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"], []
    for lines in pages:
        placed = [line if isinstance(line, tuple) else (72, 740 - 20 * i, 11, line) for i, line in enumerate(lines)]
        text = "\n".join("BT /F1 {} Tf {} {} Td ({}) Tj ET".format(
            size, x, y, words.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)"))
            for x, y, size, words in placed)
        number = len(objects) + 1
        kids.append(f"{number} 0 R")
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents "
                       f"{number + 1} 0 R /Resources << /Font << /F1 3 0 R >> >> >>")
        objects.append(f"<< /Length {len(text)} >>\nstream\n{text}\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    body, places = "%PDF-1.4\n", []
    for number, item in enumerate(objects, start=1):
        places.append(len(body))
        body += f"{number} 0 obj\n{item}\nendobj\n"
    start = len(body)
    body += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{p:010d} 00000 n \n" for p in places)
    body += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF"
    path.write_bytes(body.encode("latin-1"))
    return path


@pytest.fixture
def pdf(tmp_path):
    """Give a test a maker: pdf('name.pdf', [[line, line], [line]]) returns the path of a new PDF."""
    return lambda name, pages: make_pdf(tmp_path / name, pages)


def docling_document(*items):
    """Return one page as Docling gives it. Items are (kind, words) or ('table', header rows, rows)."""
    labels = {"heading": "section_header", "text": "text", "footer": "page_footer", "header": "page_header"}
    texts, tables, order, top = [], [], [], 740
    for item in items:
        if item[0] == "table":
            _, header, rows = item
            cells = [{"text": text, "start_row_offset_idx": r, "end_row_offset_idx": r + 1,
                      "start_col_offset_idx": c, "end_col_offset_idx": c + 1, "column_header": r < len(header)}
                     for r, row in enumerate(header + rows) for c, text in enumerate(row)]
            height = 14 * len(header + rows)
            found = {"self_ref": f"#/tables/{len(tables)}", "label": "table", "children": [],
                     "prov": [{"bbox": {"l": 60, "r": 560, "t": top, "b": top - height}}],
                     "data": {"table_cells": cells, "num_rows": len(header + rows),
                              "num_cols": max(len(r) for r in header + rows)}}
            tables.append(found)
        else:
            height = 12
            found = {"self_ref": f"#/texts/{len(texts)}", "label": labels[item[0]], "text": item[1], "children": [],
                     "prov": [{"bbox": {"l": 72, "r": 540, "t": top, "b": top - height}}]}
            texts.append(found)
        order.append(found)
        top -= height + 8
    return {"texts": texts, "tables": tables,
            "body": {"children": [{"$ref": i["self_ref"]} for i in order if i["label"] not in ("page_footer", "page_header")]}}


def plumber_page(text="", words=None, tables=(), lines=()):
    """Return one page as readers.py saves it from pdfplumber. Anything not given is empty."""
    return {"text": text, "words": words or [], "tables": list(tables), "lines": list(lines),
            "width": 612, "height": 792}


def table(columns, rows, title="", before=(), **more):
    """Return a table as tables.py makes it. columns holds one list of heading parts for each column."""
    return {"id": "p001-b001", "type": "table", "text": "\n".join(" | ".join(r) for r in rows), "page": 1,
            "position": 1, "parser": "docling", "box": None, "columns": columns, "rows": rows, "raw_rows": rows,
            "title": title, "before": list(before) or ([title] if title else []), "footnotes": [], "reasons": [],
            "section_path": [], "pages": [1], **more}
