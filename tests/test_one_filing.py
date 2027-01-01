"""The checkpoint for Phase 2: one made-up filing goes from a PDF to confirmed records.

Covers FR-001, FR-010, FR-026 and rule VI. The PDF is real but small. Docling and Pinecone are stand-ins.
"""
from conftest import docling_document

from folio import settings
from folio.labels import facts, passages
from folio.parsing import assemble, readers
from folio.parsing.page_text import file_id
from folio.records.store import Records
from folio.storage import embed, index


def test_from_pdf_to_confirmed_records(pdf, tmp_path, pinecone):
    """Catches parts that pass their own tests but do not fit together."""
    path = pdf("made-up.pdf", [["Made-up Widgets, Inc.", "(Exact name of registrant)", "For the fiscal year ended December 31, 2022"],
                               ["Made-up cash", "Item 2022 2021", "Cash 1,500 (40)"]])
    parsed = {1: docling_document(("heading", "Made-up Widgets, Inc."), ("text", "(Exact name of registrant)"),
                                 ("text", "For the fiscal year ended December 31, 2022")),
              2: docling_document(("heading", "Made-up cash"), ("table", [["Item", "2022", "2021"]], [["Cash", "1,500", "(40)"]]))}
    records, rules = Records(tmp_path / "records.sqlite"), settings.load()
    folder, identity, version = tmp_path / "live", file_id(path), settings.version(rules)
    readers.save_pages(path, "docling", folder, records, reader=lambda _, page: parsed[page])
    readers.save_pages(path, "pdfplumber", folder, records)

    choice = settings.for_type(rules, "annual report")
    built = assemble.build(lambda parser, page: readers.load(path, parser, page, folder), 2, choice)
    found = facts.filing_facts(built["blocks"])
    assert found["company"] == "Made-up Widgets, Inc." and found["filing_year"] == "2022" and built["flags"] == []
    rows = passages.build(built["blocks"], found, identity, version, choice)
    assert rows[0]["pages"] == [1, 2] and "(40)" in rows[0]["original_text"]

    place = (identity, version, "trial")
    records.set_status(*place, "processing")
    embed.embed(pinecone, records, rules, [r["embedded_text"] for r in rows], embed.Budget(1000))
    target = index.open_index(pinecone, rules)
    sent = index.upload(target, "trial", rows, records, rules)
    confirmed = sent - len(index.missing(target, "trial", [r["record_id"] for r in rows]))
    records.add_upload(*place, sent, confirmed)
    records.set_status(*place, "succeeded")
    assert records.status(*place) == "succeeded" and len(pinecone.data["trial"]) == len(rows)
