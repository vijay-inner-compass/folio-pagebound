# Project understanding

**Project:** Folio, for Marrow Street Research (a fictional client)
**Sources:** Client brief (2 pages) and engagement pack (10 pages)
**Purpose:** What the client told us. The constitution and spec build on this.

## 1. The client and the problem

Marrow Street Research is an equity research firm in Mumbai. It earns fees from sector coverage, morning notes and access to its analysts.

One Monday, an analyst searched a filing for "operating margin" and saw this:

| Search result | | |
|---|---|---|
| Operating margin | 14.2% | 17.6% |

The column headings were on the previous page. The analyst took the first number as the current year. In fact, 14.2% was FY 2024 and 17.6% was FY 2025. The margin had **risen by 3.4 percentage points**, not fallen. By the time the note was corrected, the morning call had started.

**The lesson:** a number without its heading, period, unit or scope is incomplete evidence. It is like a medicine bottle: the contents are not enough without the label.

## 2. Who uses it and what they need

A client question travels from **fund manager → analyst → reviewer → client desk**.

| Person | Needs to |
|---|---|
| **Analyst** (Asha) | Ask a question, read passages in context and open the source page |
| **Reviewer** | Find the exact physical PDF page and any footnote that qualifies the figure |
| **Research Operations** | Add a PDF and run one command, without changing a notebook |
| **Engineering lead** | Understand why each parsing and chunking rule was chosen |

The analyst stays responsible for writing the note. Folio supplies evidence.

## 3. What good evidence looks like

- **A financial figure** keeps its company, period, currency, unit, scope, table heading and relevant footnotes.
- **Every result** links to the exact physical PDF page.
- **An explanation** needs separate evidence. A table can show that a margin changed, but not why. Management's commentary must name the business and the cause.

## 4. What must not change, and what happens when unsure

**Must not change:** the original values, signs, wording, units, periods, table relationships and footnotes.

**May be added:** company, period, section path, table title and column headings. Added information must be clearly marked as added.

**When unsure:**
- Do not guess a missing heading, period, unit or explanation.
- Flag an unreliable table, and send an unknown layout to a person.
- The search returns the three closest passages even when no answer exists. The analyst decides whether they are enough.

## 5. How we compare methods

| Step | What we compare | What we check |
|---|---|---|
| **Parsing** | At least two parsers, on the same pages | Reading order, nested headings, tables, tables that continue on the next page, footnotes |
| **Chunking** | At least three methods: recursive, structure-aware, and semantic or parent-child | Boundaries, token limits, overlap, number and size of chunks |
| **Enrichment** | Chunks with and without added labels | Whether the labels help, and that the source is unchanged |

**To keep it fair:** the embedding model and search settings stay fixed, and each experiment has its own Pinecone namespace.

**Before experimenting:** choose a subset of filings and at least five questions. Mark the pages and the smallest sufficient evidence, and record misleading matches.

**Scoring, with the 30 golden questions:**

| Measure | Question it answers |
|---|---|
| **Hit Rate@3** | For the 25 answerable questions, is at least one relevant passage in the top three? |
| **Completeness** | Do the three together hold every value, period, unit and context needed? |
| **Source accuracy** | Are the company, file name and physical page correct? |
| **Unanswerable cases** | The other five are reviewed separately, and misleading matches are flagged |

## 6. Scope and deliverables

**In scope**
- The 10 Phase 1 PDFs, with text and tables
- Comparing parsers, chunking methods and enrichment
- A pipeline with a versioned manifest, stable IDs, error handling, safe retries and no duplicates on a rerun

**Out of scope**
- Chatbot and generated answers
- Hybrid search and reranking
- Images, which come in a later phase

**Deliverables**

| Deliverable | Contents |
|---|---|
| Classification and configuration strategy | Document classes, matching rules and the manifest |
| Parsing and chunking report | Comparisons, failures, costs and decisions |
| Ingestion pipeline | Runnable code, logs, and a rerun and retry demonstration |
| Retrieval evaluation report | Results for all 30 questions and reasons for misses |
| Operating guide and decision memo | How to run it, supported layouts, limits and cases for manual review |

**The final demo:** Operations adds a PDF the system has never seen and runs it twice. Asha asks a question and traces a figure to its page. Review investigates a misleading match. Engineering recovers a failed run.

## 7. What I don't know yet

*To be written by Vijay.*
