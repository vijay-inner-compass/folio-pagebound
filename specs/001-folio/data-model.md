# Data Model: Folio

**Date**: 2027-01-01 | **Plan**: [plan.md](./plan.md)

Describes what is kept, not its exact layout. Local records are in SQLite, and search history is in a separate file.
All local data stays outside the repository.

## Filing
| Field | Rule |
|---|---|
| file ID | From the file's content, so a new name gives the same ID |
| file names | Every name it was added under. For an upload, the original name and the cleaned name |
| company, filing year, filing date | As found. The filing year is never used as the period of a table. A missing filing year or filing date is "not stated". The company is accepted from the line "Exact name of registrant", or if the first pages and the headings agree on one company and name no other as often. Otherwise it stays "not found", the filing goes to `needs review`, and nothing is uploaded until a person confirms the company. A confirmed name is never written here: see Company confirmation. A year given only as "FY23" is "not stated" |
| type | From the recognition rules, or "unknown" |
| status | See below |
| active settings version | The version analysts search |

**Status**: `new` → `processing` → `succeeded`, `failed` or `needs review`. `failed` → `processing` on retry.
`needs review` → `processing` on the next run after a person confirmed the company. Without that, it stays `needs review`. A
skipped run does not change the status. `succeeded` requires sent = confirmed. A removed filing has no status and no active
settings version, and is shown as "Removed". It can be added again.

## Passage
| Field | Rule |
|---|---|
| record ID | File ID + settings version + position. The same input always gives the same ID |
| original text | Exactly as in the filing. Never edited |
| added text | Labels and repeated headings, marked as added. Stands above the original text |
| added below | Footnotes repeated below a part of a split table, marked as added. Otherwise empty |
| embedded text | What was sent to the model, so a result can be explained |
| company, company source | The name, and "Found by Folio" or "Confirmed by a person". The source is stored and shown, but is not in the embedded text |
| kind | Table or commentary |
| pages | Every physical page, including heading and footnote pages |
| section path | Main heading and sub-heading |
| heading level | Main, sub or unclear, and what it was based on: numbering, position or font. There are two levels, so a third level is a sub-heading |
| filing year, periods | Two separate facts. Text shows "Filing year". A table shows the periods in its own headings or title. If none is found, or if a year is given only as "FY23", "not stated" and a flag |
| units, scope | Every unit found, and Consolidated, Company or "not stated". "Group" is never Company. Scope is in the embedded text only when stated |
| contains a figure | If yes, currency, unit and scope must be shown, or "not stated" |
| part number | When a table or a long text section is split |
| unit of every figure | For each table, every figure with the unit that applies to it, or "not stated". Used for scoring |
| table ID, `has_footnotes`, footnote page | Tables only |
| parent ID | Parent-child only. Points to a sub-section |
| shown ID | Parent-child only. Points to what the reader sees: the sub-section, or the part of a long one around this child. Empty if only the child fits |
| cut | Yes, if the reader does not see the whole sub-section |

## Table
Title, row and column headings, periods (only from its own headings or title), the main unit, the unit of each row or column and where it was found, currency,
scope and where it was found, footnotes, all pages, parser
used, and both readings when the fallback ran. Values keep brackets and signs as printed. Analysts see the fallback's reading, flagged, or
Docling's if the fallback failed or is also doubtful.

## Sub-section (parent-child only)
ID, heading path, full original text, pages, and the same labels as a passage. It is stored and shown, and never embedded or searched.
If it is over 2,048 tokens, each part that is shown is stored too, with the numbers of its first and last block in its ID. Its
labels, pages and tables are those of the part, and it is marked as cut.
A result keeps the record ID of the child that was found.

## Flag
Filing, page, table ID if any, and one reason:

- two or more amounts in one cell
- heading mixes years or amounts
- number missing from the extracted text
- column headings or period missing
- two units claim the same figure
- unclear link between pages
- page without text
- table rebuilt by Folio from the words on the page
- unit in the headings is not clear

A flag is never removed, not by the fallback parser and not when a table is rebuilt.

## Records
| Record | Fields |
|---|---|
| Filing run | File ID, settings version, start time, processing time, result, failure reason. Also the file's name in this run, and a number that all files of one start share, so that the page can show the latest run |
| Step | Filing run, number, name, state (running, done, skipped, failed or needs review), progress, main counts, next step, time, processing time. One for each of the 8 steps that a run reached. The command and the page read these |
| Refused upload | Original file name, time, reason. The file itself is not kept |
| Model call | Model, purpose, time, tokens, success |
| Upload | File ID, settings version, sent, confirmed. Confirmed is empty if Pinecone could not be asked |
| Removal | File ID, time, who asked |
| Company confirmation | File ID, company as printed on the page, physical page, who confirmed it, time. Accepted only when the name is on that page. The latest one counts, and earlier ones are kept. It stops counting when the filing is removed |
| Saved embedding | Key from model, embedding options (vector size and input type) and exact text; the vector. The settings version is not part of the key |

**Readings of a flagged table** are kept by file ID, settings version and table ID: the title, what analysts see, and the other
parser's reading if there is one. For a rebuilt table, what was done and the reading before the change. Like passages, they hold filing text and are not one of these records.

Logs hold IDs and counts only. Passages are kept in the same file, but are not one of these records, because they hold
filing text.

## Search (kept separately from the logs)
Time, question typed, record IDs returned in order, settings version, and the namespace that was searched.

## Setup
Settings version, which an approval or the token limit does not change; parsing, chunking and labelling choices for each filing type; recognition rules; scores; approved
by and date. Only an approved setup is offered to analysts.

## Experiment files (private, in `data/experiments/`)
| File | Holds |
|---|---|
| `E1-upload.json` | Passages and their sizes, estimated tokens, tokens paid and time over all runs, and whether each filing is complete |
| `E1.json` | Everything that was shown for each of the 30 questions, and the score of the 25 |
| `E1-quick-check.json` | The same for the five quick-check questions. Never used for a comparison |
| `E1-totals.json` | Only the totals, for the comparison, with a fingerprint of the marked evidence |
| `causes.toml` | Written by Vijay: the cause of each incomplete answer |

Scoring again replaces the JSON files. Notes made by hand belong in a file of their own.

## Golden question and score
Question ID; answerable or not; marked evidence (text and pages), which counts only after a person set `checked = true`; and for each experiment: completeness, hit,
source accuracy, misleading matches, cause if incomplete, and hand-check result. Parent-child also has a child-only
score. Questions and evidence are never committed.
