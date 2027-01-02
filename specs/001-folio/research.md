# Research: Folio

**Date**: 2027-01-01 | **Plan**: [plan.md](./plan.md)

Service facts come from Pinecone and Docling documentation, found by web search on 2027-01-01. Check them again
when building starts, because limits change. All plan questions are answered in the plan.
Filings are in English only.

## Decided by Vijay Kulkarni

| Decision | Reason | Alternatives |
|---|---|---|
| Docling default, pdfplumber fallback | FR-060 needs two parsers. The comparison tests the choice | Either parser alone |
| `llama-text-embed-v2` | Fits the largest table by estimate, hosted by Pinecone, worked in the reference project | Not compared, by decision |
| Rule-based labels | Repeatable, and no AI model can invent a label | Labels written by an AI model |
| Even-sized, structure-aware, parent-child | Meets FR-028 | Semantic chunking |
| Separate index, one namespace per experiment | Keeps experiments apart (FR-031) | One shared namespace |

## Findings that shape the design

### Embedding model
- **Decision**: make over-long input an error, never a silent cut.
- **Rationale**: the limit is 2,048 tokens per input, and by default the end is cut without an error. A cut table
  would lose rows unnoticed.
- **Note**: one Pinecone article says 1,024 tokens. The product documentation says 2,048. Confirm with one test
  input before E1.
- **Also**: at most 96 inputs per call. Sizes offered are 384 to 2,048 numbers per vector; the default, 1,024, is
  used in every experiment, with cosine similarity.
- Source: [index configuration](https://docs.pinecone.io/guides/index-data/index-configuration),
  [model details](https://docs.pinecone.io/reference/api/2026-04/inference/describe_model)

### Service allowance
- **Decision**: measure E1, then decide whether all four sets fit.
- **Rationale**: the free plan allows 5 million tokens a month for each model, which matches the brief. A temporary
  10 million allowance ended on 2026-12-31. No estimate of Folio's use exists yet.
- **Also**: the free plan allows 5 indexes and 100 namespaces, in one US region (us-east-1). Filing text is
  therefore stored in the United States. Vijay accepted this for the pilot on 2027-01-01. It is a limit to confirm
  with the client.
- Source: [rate limits](https://docs.pinecone.io/reference/api/database-limits/rate-limits),
  [object limits](https://docs.pinecone.io/reference/api/database-limits/object-limits)

### Confirming uploads
- **Decision**: read every record back by ID before marking a filing complete.
- **Rationale**: new records can take a moment to appear, and a total count can hide a missing record.
- **Alternatives**: counting records only.
- Source: [data freshness](https://docs.pinecone.io/guides/data/check-data-freshness)

### Docling
- **Decision**: turn OCR off, download the models once, and run from the local copy.
- **Rationale**: OCR is on by default, and rule VIII requires approval for it. Local models keep filings on this
  computer and let it run without the internet.
- **Also**: the table model can use the PDF's own text for cell contents. Use that setting, so that figures come
  from the filing and not from a model. Confirmed in version 2.159.2: `do_ocr` is off, and
  `table_structure_options.do_cell_matching` is on.
- **Checked on 2027-01-01**: with the models on this computer and every outside connection blocked, Docling read a
  made-up PDF page. It read a small table without lines as plain text, so Folio now flags such a page.
- Source: [pipeline options](https://docling-project.github.io/docling/reference/pipeline_options),
  [advanced options](https://docling-project.github.io/docling/usage/advanced_options)

### Heading levels
- **Decision**: a separate rule uses numbering, position and font from the PDF.
- **Rationale**: Docling gives main headings and sub-headings the same level, as Vijay found. The section path,
  structure-aware chunks and parent sub-sections all depend on the level.
- **If unclear**: recorded, never guessed.
- **Found later**: Docling 2.159.2 has its own option for heading levels, from bookmarks, numbering and font. It is off
  by default and stays off, because Folio has a rule of its own that a person can read and explain.

### Independent number check
- **Decision**: compare each Docling table with page text read by pdfplumber.
- **Rationale**: a check that uses the same reading would miss the same mistakes.
- **Limit**: if the text inside the PDF is wrong, both will be wrong. This goes in the list of known weaknesses.

### PDF upload on the local page
- **Decision**: Folio checks the file's content itself, cleans the name, and saves the file to the intake folder.
- **Rationale**: a file name does not prove that a file is a PDF.
- **Also**: Streamlit allows 200 MB per file by default, and the limit can be changed. It stays above 50 MB, so that
  Folio itself refuses a larger file and records it (Q21, FR-069).
  The largest supplied filing is 1.6 MB.
- Source: [file uploader](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader)

## AI model list (FR-046)

| Model | Purpose | Runs | Receives |
|---|---|---|---|
| `llama-text-embed-v2` | Turns passages and questions into numbers for search | Pinecone | Passage text, labels, typed questions |
| Docling layout model, `docling-layout-heron` | Finds headings, paragraphs and tables | This computer | PDF pages |
| Docling table model, `docling-tableformer` v2.3.0, from `docling-models` | Finds table rows and columns | This computer | PDF pages |

AI coding assistants are used in development, not by Folio. Under rule IX (v1.2.0) they may read the
10 supplied public filings, and output made from them, during development only. They must not read the golden
dataset, question files, keys or any other client file.

Docling's models do not count tokens, so their call records show "not applicable" for tokens (FR-035).
