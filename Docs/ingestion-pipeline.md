# Ingestion pipeline

How a PDF becomes passages that can be searched, what happens when something goes wrong, and where the code is. For
Engineering. How to use it is in the [operating guide](operating-guide.md).

`folio run`, the Process button and the experiments all use the same code: [workflow.py](../src/folio/workflow.py).

## The 8 steps

| Step | What happens | It stops here if |
|---|---|---|
| 1. Identify | The file gets an ID from its content, so a new name does not make it a new filing | It was already processed with these settings: skipped. It cannot be opened: failed |
| 2. Check | Folio opens it and counts the pages with text. It keeps a copy of the PDF | It is not a PDF, is damaged, has a password, or more than half its pages have no text: needs review |
| 3. Sort | Folio finds the type from the content | It is not in English, or the type is not known: needs review |
| 4. Parse | Docling and pdfplumber both read every page. Folio tests each table for doubt, and flags it | pdfplumber cannot read a page with text, so nothing could be checked: failed |
| 5. Chunk and label | The filing is cut into passages. Company, period, unit and scope are added, apart from the original text | No company is found, or not the one that a person confirmed: needs review |
| 6. Embed | Pinecone turns each passage into numbers. Saved ones are used again | A passage is too long, the token limit is reached, or Pinecone fails: failed |
| 7. Upload | Passages are sent in groups of 50. Then each one is read back by its ID | One is missing, or Pinecone fails: failed |
| 8. Finish | Passages from older settings are deleted from Pinecone. Then the filing is marked as succeeded | The deletion fails: failed |

Nothing leaves the computer before step 6. One bad file does not stop the others.

**When a table is doubtful**, Folio tries two things, and the flag always stays:

- It splits merged rows, if every number and sign matches the page. The table also gets the flag "table rebuilt by Folio
  from the words on the page".
- Otherwise it shows pdfplumber's reading, but only if that passes every check.

Both readings are kept for a reviewer.

## Running it again

| Situation | What happens |
|---|---|
| The same file again, also under another name | Skipped. Nothing is added |
| The last run failed | Processed again. Saved pages and embeddings are reused |
| The file needs review | Checked again. It stops at the same place until the cause is solved |
| The settings changed | Processed again. The old passages are deleted only after every new one is confirmed |
| A second run starts during the first | Refused: "A run is in progress. Try again when it finishes." |
| The program or the computer stopped | The filing shows as failed: "Folio stopped unexpectedly." The next run processes it again |

**Why there are no duplicates.** Each passage has an ID made from the file's content, the settings version and its position.
Sending it again replaces the same record.

**Why "succeeded" can be trusted.** A filing succeeds only if every passage sent was read back. Until then it shows as failed or
processing, and search results from it carry a warning.

**When Pinecone is busy**, Folio tries each call up to 6 times and waits longer each time. It does not repeat a call with a
refused key.

## Practising a retry

1. Run `folio run --practice-stop 1`. Each upload stops after 50 passages, and the filing shows as failed.
2. Run `folio run`. It finishes the upload.

A filing with 50 passages or fewer cannot be stopped this way. Vijay Kulkarni did this check with a real filing on 2 January
2027: stop, retry and reuse all worked.

## Where things are kept

Git ignores all of these folders.

| Folder | Holds |
|---|---|
| `data/intake/` | PDFs to process. They stay there, and are skipped next time |
| `data/live/` | Copies of the PDFs, pages read from later filings, the records, the searches and the library log |
| `artifacts/parsed/` | Pages read from the 10 supplied filings |

Pinecone holds the numbers for each passage, its IDs and its pages. It does not hold the text in its records.

## Code and tests

| Part | Code | Tests |
|---|---|---|
| All steps | [workflow.py](../src/folio/workflow.py) | [test_workflow.py](../tests/test_workflow.py), [test_one_filing.py](../tests/test_one_filing.py) |
| Identify, check, sort | [intake/](../src/folio/intake/) | [test_intake.py](../tests/test_intake.py), [test_upload.py](../tests/test_upload.py), [test_confirm.py](../tests/test_confirm.py) |
| Parse | [parsing/](../src/folio/parsing/) | [test_doubt.py](../tests/test_doubt.py), [test_fallback.py](../tests/test_fallback.py), [test_parsing_fixes.py](../tests/test_parsing_fixes.py), [test_headings.py](../tests/test_headings.py) |
| Chunk | [chunking/](../src/folio/chunking/) | [test_even.py](../tests/test_even.py), [test_structure.py](../tests/test_structure.py), [test_parent_child.py](../tests/test_parent_child.py) |
| Label | [labels/](../src/folio/labels/) | [test_passages.py](../tests/test_passages.py), [test_units.py](../tests/test_units.py), [test_periods.py](../tests/test_periods.py), [test_scope.py](../tests/test_scope.py) |
| Embed, upload, remove | [storage/](../src/folio/storage/) | [test_storage.py](../tests/test_storage.py), [test_remove.py](../tests/test_remove.py) |
| Records and lock | [records/](../src/folio/records/) | [test_records.py](../tests/test_records.py), [test_one_run.py](../tests/test_one_run.py) |

**The five silent failures**, each with a test that it is caught:

| Failure | Tests |
|---|---|
| A figure with the wrong year | [test_wrong_year.py](../tests/test_wrong_year.py) |
| Duplicate passages | [test_duplicates.py](../tests/test_duplicates.py), [test_settings_change.py](../tests/test_settings_change.py) |
| An upload that stops halfway | [test_half_upload.py](../tests/test_half_upload.py) |
| A lost minus sign | [test_minus_sign.py](../tests/test_minus_sign.py) |
| A wrong page | [test_wrong_page.py](../tests/test_wrong_page.py) |

The tests use made-up filings and a stand-in for Pinecone. The internet is blocked while they run.

## Measured and not yet measured

Reading the 10 filings (780 pages) during development took about 25 minutes with Docling and 3 minutes with pdfplumber.

Passages, tokens and time for the whole pipeline: **to be added** after the experiments.
