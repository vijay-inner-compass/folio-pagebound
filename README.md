# folio-pagebound

Folio turns company filings into searchable evidence that leads back to its page. An analyst types a question, sees
the three closest passages with their company, period and unit, and opens the exact PDF page to check them. Folio
finds evidence. It does not write answers.

It is a pilot for Marrow Street Research, a fictional client, using 10 public company filings in English.

**Status on 2 January 2027:** the command workflow, the local page and the parser check are built. Vijay Kulkarni approved
the sample passages, and the uploads for the experiments have started. Nothing has been searched or scored for the
experiments, so there are no scores and no setup is approved.

## Results

Each experiment changes one thing. The target is complete evidence for at least 18 of the 25 answerable questions.

| Experiment | How filings are cut | Labels searched | Complete evidence, of 25 | Hit Rate@3 | Source pages right |
|---|---|---|---|---|---|
| E1 | Even-sized passages | No | To be added | To be added | To be added |
| E2 | Even-sized passages | Yes | To be added | To be added | To be added |
| E3 | Along headings and tables | Yes | To be added | To be added | To be added |
| E4 | Small pieces, shown with the text around them | Yes | To be added | To be added | To be added |

**Chosen setup:** to be added. All 25 questions must be marked with their evidence before any search or score.

**Parser check:** Docling read 8 of 12 checked values correctly, and pdfplumber 4. Docling is the default, and pdfplumber is
the fallback.

## Install

You need Windows, PowerShell 7, Python 3.12 and a Pinecone key. In the folder of this repository:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
```

Then download the two models that read the pages. This is needed once. Folio itself never downloads them.

```powershell
hf download docling-project/docling-layout-heron
hf download docling-project/docling-models --revision v2.3.0
```

## Run

Set the key in each new window. What you type is not shown, and the key is not saved in a file:

```powershell
$env:PINECONE_API_KEY = Read-Host "Pinecone key" -MaskInput
```

| To do this | Type |
|---|---|
| Open the local page, to add filings, search and see results | `folio page` |
| Process every PDF in `data/intake/` | `folio run` |
| See each file with its result | `folio status` |
| See the pages and tables to check | `folio flags` |
| See runs, AI model calls and uploads | `folio records` |
| Give the company of a filing in which Folio found none | `folio confirm FILE --company NAME --page N --by PERSON` |
| Delete a filing from Pinecone | `folio remove FILE --by PERSON` |
| Save sample passages to read. Nothing is sent | `folio experiment --samples` |
| Upload one experiment | `folio experiment E1` |
| Search and score one experiment | `folio score E1` |

`folio score` refuses to start until all 25 questions are marked. The [operating guide](Docs/operating-guide.md) explains each
result and what to do next.

## Test

```powershell
python -m pytest
```

The tests use made-up filings and temporary folders. They need no key and block the internet. The result of the final test run:
to be added.

## Documents

| Document | What it holds |
|---|---|
| [Constitution](.specify/memory/constitution.md) | The 11 rules that must always be true |
| [Spec](specs/001-folio/spec.md) | What Folio must do, and how we will know it works |
| [Plan](specs/001-folio/plan.md) | How it will be built and tested |
| [Tasks](specs/001-folio/tasks.md) | What is done and what is still open |
| [Project understanding](Docs/project-understanding.md) | The client's problem, in our own words |
| [Decision journey](Docs/decision-journey.md) | Why the main decisions were made, and what happened in the build |
| [Classification and configuration](Docs/classification-and-configuration.md) | The types of filing, and their settings |
| [Parsing and chunking report](Docs/parsing-and-chunking-report.md) | How filings are read and cut, and what was rejected |
| [Ingestion pipeline](Docs/ingestion-pipeline.md) | The 8 steps from PDF to searchable passages |
| [Retrieval evaluation report](Docs/retrieval-evaluation-report.md) | The experiments. Not finished, because there are no scores yet |
| [Operating guide and decision memo](Docs/operating-guide.md) | Daily use, and the decision to make |
| [AI model list](Docs/ai-model-list.md) | Each model, what it does and what it receives |
| [Settings guide](Docs/settings-guide.md) | What each setting means |
| [Known weaknesses](Docs/known-weaknesses.md) | Where Folio can be wrong or incomplete |

## Use of AI assistants

AI coding assistants are used in development. Since constitution v1.2.0 (1 January 2027), they may read the 10 supplied
public filings, and output made from them, during development only. Three uses fall outside that approval:

- AI assistants read filing pages before the approval was given.
- An AI assistant read the golden dataset (the 30 test questions and answers) while building an earlier reference
  project.
- After v1.2.0 was approved, an AI assistant also searched the golden dataset by script and opened part of the
  reference project's marked evidence. This broke rule IX, and was stopped.

For this reason, nothing that was tuned on the 30 questions is reused from the reference project.

The plan said that Vijay Kulkarni would write the heading rule, which tells main headings from sub-headings. On
2 January 2027 Vijay decided that an AI assistant writes it ([headings.py](src/folio/parsing/headings.py)). Vijay reviews it
and explains it in their own words in `Docs/parsing-and-chunking-report.md`.

## Code reused from the reference project

Vijay Kulkarni built an earlier reference project on the same 10 filings. Tested code from it was adapted for these parts. The
top of each file says what was changed.

| Part | Adapted from the reference project | Written new |
|---|---|---|
| Reading pages | Parsers, tables, continued tables, doubt checks | Heading rule, splitting of merged rows |
| Cutting into passages | All three methods, and the token estimate | |
| Labels | Company, years, periods and the label text | Unit rules |
| Pinecone and records | Embedding, index, run history | One-run lock, removal of a filing |
| Workflow and commands | Steps of a run, command line, saving an uploaded file | File checks, sorting by type, company confirmation |
| Search and page | Search, trace, layout of the page, page picture | Search history, adding filings on the page |
| Experiments | Parser check, evidence form, scoring, running experiments | Comparison of the setups, suggestions for evidence fields |

Every reused part has its own tests here. Results and settings of the reference project are not used as evidence, and none of
its real figures were copied into the tests.

## What is not stored here

Filings, question files, the golden dataset and keys are not stored in this repository.
