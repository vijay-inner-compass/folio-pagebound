# Data Model: Folio

**Date**: 2027-01-01 | **Plan**: [plan.md](./plan.md)

Describes what is kept, not its exact layout. Local records are in SQLite, and search history is in a separate file.
All local data stays outside the repository.

## Filing
| Field | Rule |
|---|---|
| file ID | From the file's content, so a new name gives the same ID |
| file names | Every name it was added under. For an upload, the original name and the cleaned name |
| company, filing year, filing date | As found. The filing year is never used as the period of a table. A missing filing year or filing date is "not stated". The company is accepted from the line "Exact name of registrant", or if the first pages and the headings agree on one company and name no other as often. Otherwise the filing goes to `needs review` and nothing is uploaded. A year given only as "FY23" is "not stated" |
| type | From the recognition rules, or "unknown" |
| status | See below |
| active settings version | The version analysts search |

**Status**: `new` → `processing` → `succeeded`, `failed` or `needs review`. `failed` → `processing` on retry. A
skipped run does not change the status. `succeeded` requires sent = confirmed.

## Passage
| Field | Rule |
|---|---|
| record ID | File ID + settings version + position. The same input always gives the same ID |
| original text | Exactly as in the filing. Never edited |
| added text | Labels, repeated headings and moved footnotes, each marked as added |
| embedded text | What was sent to the model, so a result can be explained |
| kind | Table or commentary |
| pages | Every physical page, including heading and footnote pages |
| section path | Main heading and sub-heading |
| heading level | Main, sub or unclear, and what it was based on: numbering, position or font |
| filing year, periods | Two separate facts. Text shows "Filing year". A table shows the periods in its own headings or title. If none is found, or if a year is given only as "FY23", "not stated" and a flag |
| units, scope | Every unit found, and Consolidated, Company or "not stated". "Group" is never Company. Scope is in the embedded text only when stated |
| contains a figure | If yes, currency, unit and scope must be shown, or "not stated" |
| part number | When a table or a long text section is split |
| table ID, `has_footnotes`, footnote page | Tables only |
| parent ID | Parent-child only. Points to a sub-section |

## Table
Title, row and column headings, periods (only from its own headings or title), the main unit, the unit of each row or column and where it was found, currency,
scope and where it was found, footnotes, all pages, parser
used, and both readings when the fallback ran. Values keep brackets and signs as printed. Analysts see the fallback's reading, flagged, or
Docling's if the fallback failed or is also doubtful.

## Sub-section (parent-child only)
ID, heading path, full original text, pages.

## Flag
Filing, page, table ID if any, and one reason:

- two or more amounts in one cell
- heading mixes years or amounts
- number missing from the extracted text
- column headings or period missing
- two units claim the same figure
- unclear link between pages
- page without text

A flag is never removed by the fallback parser.

## Records
| Record | Fields |
|---|---|
| Filing run | File ID, settings version, start time, processing time, result, failure reason |
| Refused upload | Original file name, time, reason. The file itself is not kept |
| Model call | Model, purpose, time, tokens, success |
| Upload | File ID, settings version, sent, confirmed |
| Removal | File ID, time, who asked |
| Saved embedding | Key from model, embedding options (vector size and input type) and exact text; the vector. The settings version is not part of the key |

Logs hold IDs and counts only.

## Search (kept separately from the logs)
Time, question typed, record IDs returned in order, settings version.

## Setup
Settings version, which an approval or the token limit does not change; parsing, chunking and labelling choices for each filing type; recognition rules; scores; approved
by and date. Only an approved setup is offered to analysts.

## Golden question and score
Question ID; answerable or not; marked evidence (text and pages); and for each experiment: completeness, hit,
source accuracy, misleading matches, cause if incomplete, and hand-check result. Parent-child also has a child-only
score. Questions and evidence are never committed.
