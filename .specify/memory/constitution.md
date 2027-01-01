<!--
Sync Impact Report (temporary: remove before committing)
- Version change: 1.0.0 → 1.1.0 (MINOR: one principle added)
- Reason for the amendment: security, code quality
- Modified principles: none (I to X unchanged)
- Added sections: Principle XI, Tests catch silent failures
- Removed sections: none
- Follow-up TODOs: none
-->

# Folio Pagebound Constitution

## Core Principles

### I. Evidence stays whole

- Every financial figure MUST keep its company, period, currency, unit, scope, table title, row and
  column headings, and qualifying footnotes.
- A reason for a change MUST come from management commentary, not from the table.

**Why:** 14.2% and 17.6% were correct, but without their years they were misread.

### II. Every result leads to a page

- Every result MUST name the company, file and exact physical PDF page.
- Evidence that spans pages MUST list all of them, including pages that hold headings or footnotes.

**Why:** a reviewer must be able to check it.

### III. The source never changes

- Wording, values, signs, units, periods, table relationships and footnotes MUST stay as in the filing.
- Added information MUST be stored separately and marked as added.

**Why:** a changed sign or unit changes the meaning.

### IV. Flag, never guess

- Folio MUST NOT guess a missing heading, period, unit or explanation.
- Doubtful tables and unknown layouts MUST go to a person, with the reason.

**Why:** a wrong guess looks the same as a correct fact.

### V. Fair choices

- Methods MUST be compared on the same documents, questions and retrieval settings.
- Scoring rules MUST be written before results are seen.
- If two methods score within one question of each other, we MUST choose the simpler and more reliable
  one that meets the evidence rules, and record the trade-off.

**Why:** with 25 answerable questions, one question is not proof.

### VI. Safe to rerun

- The same unchanged file MUST NOT create duplicate records when run with the same settings version.
- A failed run MUST record the file and reason and be safe to retry.
- A filing MUST NOT be marked complete until all its records are confirmed.

**Why:** Operations must be able to retry without fear.

### VII. Operations can run it alone

- Staff MUST be able to add a PDF and run one documented workflow without editing notebooks or code.
- Analysts MUST be able to search and check results themselves.

**Why:** the desk cannot wait for an engineer before the morning call.

### VIII. Stay inside the pilot

- In scope: PDF ingestion, parsing, chunking, labels, retrieval with three results, and evaluation.
- Out of scope: chatbot, generated answers, hybrid search, reranking, and images in this phase.
- OCR, other languages and production integrations need approval first.

**Why:** extra features take time from evidence quality.

### IX. Keys and client material stay private

- API keys MUST be read from environment variables and MUST NOT appear in code, logs or the repository.
- Supplied PDFs, question files and the golden dataset MUST NOT be committed.
- Filing text MUST go only to approved services; for this pilot that is Pinecone.
- A new service MUST be approved and added here first.

**Why:** a leaked key or client file cannot be taken back.

### X. Every important action leaves a record

- Filing runs, model calls, flags and uploads MUST be recorded.
  - A run records the file ID, settings version, start time, result and failure reason.
  - A model call records the model, purpose, time, tokens and success.
  - A flag records the page and reason.
  - An upload records how many were sent and confirmed.
- Logs MUST hold IDs and counts, never keys or full filing text.
- Operations and reviewers MUST be able to read them without an engineer.

**Why:** if a result looks wrong, we must find out what happened without guessing.

### XI. Tests catch silent failures

- Any code that affects financial accuracy, source traceability, retrieval quality, or data integrity
  MUST have a test that verifies the expected behaviour and catches silent failures.
- Tests MUST run without live Pinecone calls, paid API requests, or internet access.
- Code MUST be simple enough that another engineer can understand, test, and maintain it easily.

**Why:** Folio must deliver trustworthy financial evidence, and automated tests must catch errors before
analysts make decisions using incorrect information.

## Governance

- **Owner:** Vijay Kulkarni.
- A change needs a reason and a new version number.
- Versions follow MAJOR.MINOR.PATCH: MAJOR removes or redefines a principle, MINOR adds or expands
  one, PATCH clarifies wording.
- Every feature plan is checked against these principles before work starts.

**Version**: 1.1.1 | **Ratified**: 2027-01-01 | **Last Amended**: 2027-01-01
