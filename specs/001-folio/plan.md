# Implementation Plan: Folio, searchable evidence from company filings

**Branch**: `003-build` | **Date**: 2027-01-01 | **Spec**: [spec.md](./spec.md)

**Status**: Approved by Vijay Kulkarni on 2027-01-01. All 21 plan questions are answered. Q22 to Q26
were added the same day, with the tasks. No code until he has reviewed the tasks and given the go-ahead.
FR-073, confirming a company, was added later and approved by him on 2027-01-01 (Q27).

## Summary

Folio reads company PDFs, splits them into passages, adds labels, and stores them so that an analyst can search
and open the exact page. One workflow handles new files, reruns and retries. Four experiments on the same filings
and questions decide which chunking method becomes the default.

The brief contains no contradiction with the constitution or the spec. Where it is narrower than the spec, the
spec is followed:

| Brief | Spec | Plan follows |
|---|---|---|
| The fallback is used when a Docling table is doubtful | FR-060: also when the default parser fails | Both cases |
| Near-tie: choose the simpler method | Rule V: the simpler and more reliable one that meets the evidence rules | The full rule |
| Labels: company, period, section path, table title, unit | FR-015 also shows currency, scope and filing date | Currency and filing date are stored and shown, but not embedded. Scope is embedded when the filing states it (FR-066) |

## Technical Context

**Language/Version**: Python 3.12, one computer (Windows 11)

**Primary Dependencies**: Docling (default parser), pdfplumber (fallback parser and independent page text),
Pinecone (embedding and search), Streamlit (local page on this computer only)

**Storage**: Pinecone index `folio-pagebound`, one namespace per experiment, one called `live`, and
one called `trial` for records made before a setup is approved. SQLite on this
computer holds original text, labels, runs, flags and saved embeddings. Search history is kept in a separate file.

**Testing**: Offline tests with made-up filings and a stand-in for Pinecone, using pytest

**Target Platform**: The same computer. Nothing listens on the network.

**Project Type**: Command-line workflow, plus a local page for Operations, analysts and reviewers

**Performance Goals**: A filing added by 6 pm is ready before the next morning call. Time is measured per filing.

**Constraints**: 5 million embedding tokens a month; 2,048 tokens per input; no key, PDF, question file or golden
data in the repository

**Scale/Scope**: English filings only: 10 supplied, later additions by Operations, 30 questions, 4 experiments

## Constitution Check

*Checked before research and again after design, against constitution v1.2.0. All 11 rules were
rechecked on 2027-01-01 after the changes for units, scope and PDF upload (FR-065 to FR-072), and again after FR-073
(confirming a company).*

| Rule | How the plan meets it | Result |
|---|---|---|
| I. Evidence stays whole | A table stays in one chunk with its headings, periods, units and footnotes. Split parts repeat them. Each row or column keeps its own unit, and a stated scope is in the searched label. Passages are marked "table" or "commentary", so a reason is never taken from a table. A filing without a company is never uploaded, because its figures would lose it. | Pass. Even-sized can be chosen only if no scored table loses its headings (Q7). |
| II. Every result leads to a page | Every passage stores all its physical pages, including heading and footnote pages. A confirmed company has the page where its name is printed. | Pass |
| III. The source never changes | Original text is stored untouched. Labels, repeated headings and moved footnotes are marked as added. A confirmed name is stored as printed, in its own record, and never as found by Folio. | Pass |
| IV. Flag, never guess | Doubt checks run on every table. Headings are carried forward only under the Q3 rule. Unclear heading levels are recorded, not guessed. Real unit conflicts are always flagged. An unclear unit or scope is "not stated". A missing company goes to a person, with the reason. Folio does not suggest a name, and refuses one that is not on the page. | Pass |
| V. Fair choices | Same filings, questions, model and search settings. [Scoring rules](./contracts/scoring-rules.md) approved on 2027-01-01, before any experiment, including the rules for wrong scope and a figure's own unit. Near-tie rule applied in full. Every experiment uses the same confirmed names, which are given before the first upload. | Pass |
| VI. Safe to rerun | Stable IDs, confirmation of every record, and safe retry. The page starts the same workflow as the command, and only one run is in progress at a time. An upload never overwrites a file. Confirming adds no passages, and the same confirmation given twice is kept once. | Pass |
| VII. Operations can run it alone | One workflow, started by one command or on the local page, and an operating guide. Analysts search on the same page, without code. Confirming a company is one command, without an engineer. | Pass |
| VIII. Stay inside the pilot | No chatbot, generated answers, filters, hybrid search, reranking or images. Docling's OCR is on by default and is turned off. PDF upload is a way to add filings, which is in scope. No logins, roles or server hosting. Confirming a company completes a label, which is in scope. Other review decisions stay out. | Pass |
| IX. Keys and client material stay private | Keys come from the environment. Folio sends filing text only to Pinecone, and Docling runs on this computer. Uploaded files stay on this computer, outside the repository. The company's name goes to Pinecone as part of the label, as for any filing. The name of the person who confirmed it stays on this computer. AI coding assistants may read only the 10 supplied filings and output made from them, during development. | Pass |
| X. Every important action leaves a record | Runs, model calls, flags and uploads are recorded with IDs and counts. Refused uploads are recorded too. A confirmation records the name, page, person and time, and is never erased. Search history is separate. | Pass |
| XI. Tests catch silent failures | The ten FR-058 tests, plus tests for heading levels, scoring, footnotes, split tables, several units in one table, scope, uploads and confirming a company. All run offline. | Pass |

No rule is broken, so there is nothing to justify under Complexity Tracking.

**Rule IX, rechecked against v1.2.0.** What AI coding assistants may and may not read:

| Material | May assistants read it? |
|---|---|
| The 10 supplied filings, and parsed pages, tables and passages made from them | Yes, during development only |
| Golden dataset, question files and marked evidence | No |
| Experiment output that contains a question, golden answer or marked evidence | No. They may see only what Vijay shares: totals, scores by question ID and causes of a miss |
| Filings added later, including the unseen one for the demo | No |
| Keys, and search history with typed questions | No |

So a person checks and marks the evidence, reviews the 5 unanswerable questions and records the cause of each
incomplete answer. Scoring code is built and tested with made-up questions.

**Before this approval**, AI assistants had already read filing pages, and an assistant had read the golden dataset
while building the reference project. Version 1.2.0 does not cover that earlier use. It is disclosed in the README
and listed in section 10.

**Breach after the approval.** After v1.2.0 was approved, an AI assistant searched the golden dataset by script and
opened part of the reference project's marked evidence. This broke rule IX, and was stopped. The "Pass" above is for
the design from here on. It does not cover this breach, which is listed in section 10.

**Blocking.** The golden dataset is kept in `data/golden/`, question files in `data/questions/` and marked evidence in
`data/evidence/`. Git ignores all three. `.claude/settings.json` denies Claude Code's file tools access to them, and to
the reference project's `Questions` folder. In its `Reference` folder, only `src`, `tests` and `config` stay readable,
for code reuse. Everything else there is denied, including `experiments` (which holds its marked evidence), `reports`,
`specs` and `artifacts`. The first build tasks add `data/intake/`, `data/live/`, `data/experiments/` and `.env`, before
those folders hold anything (Q26). The setting does not stop:

- a script that opens the files itself
- other AI tools
- Claude Code sessions opened in another project

So AI assistants MUST NOT run a script that opens these folders. Vijay runs the experiments and the scoring program
himself, and shares only totals, scores by question ID and causes of a miss.

## Design

### 1. Workflow for one filing

1. **Identify** the file by its content. Same content and same settings version: skip.
2. **Check** that it opens, has no password, and has text on at least half its pages. Otherwise send to review.
3. **Sort** it by content into a type, based on its document form. Unknown type, or not in English: send to a
   person with the reason.
4. **Parse** with Docling, test every table for doubt, and use pdfplumber where needed.
5. **Chunk** and **label** using the approved settings for that type. If no company is found, or it is not
   certain (section 4), send to review with the reason. Nothing is uploaded, because every result must name its company (rule II).
   If a person has confirmed the company (FR-073), that name is used and the filing continues.
6. **Embed**, reusing saved embeddings.
7. **Upload**, then confirm every record by its ID.
8. **Finish**: mark as succeeded only when sent equals confirmed. Then remove records from the old settings.

Steps 4 to 7 can fail. The file then shows as failed with the reason, and a retry starts safely.

### 2. Parsing

- **Docling** is the default. OCR is off. It uses layout and table-structure models on this computer; these are
  listed in the AI model list. They are downloaded once, and no filing text leaves the computer.
- **pdfplumber** is the fallback when Docling fails or a table is doubtful. The parser used is recorded. The flag
  stays, even if the fallback reads the table.
- **Doubt checks** (FR-011): two or more amounts in one cell; a heading that mixes years or amounts; a number on
  the page missing from the extracted table; missing column headings or period. The third check compares the
  table with page text read separately by pdfplumber, including brackets and minus signs. A table that the parser
  reads as plain text has lost its headings, so its page is flagged as "column headings or period missing".
- **Merged rows** (T056): when Docling merges printed rows, Folio splits them into the lines on the page. It uses only the
  words that pdfplumber reads there, and only if the numbers and signs are exactly the same. Otherwise the table stays as
  it was. A split table keeps its flag, gets a second flag that says it was rebuilt, and its first reading is kept.
- **Tables that continue**: headings and units are carried forward only when the second part is on the next
  page, has the same number of columns, and has a repeated title or a "continued" mark. Every page is listed.
  Otherwise the table is flagged. Incyte 42-43 has neither mark, so its expected result is a flag.
- **Repeated page headers** (2027-01-02): a heading is a repeated header only if it is printed in nearly the same place at the
  top or bottom of the page, on at least three pages. The place may differ by 4% of the page height, within the top or
  bottom fifth. The same words in another place are a real heading.
- **Footnotes below a line**: a line of only underscores or dashes between a table and its notes does not separate them.
- **Heading levels**: Docling gives main headings and sub-headings the same level. A separate rule finds the level
  from numbering, position and font in the PDF. If the level is unclear, that is recorded and not guessed. Folio
  keeps two levels, so a third level counts as a sub-heading. By Vijay's decision of 2027-01-02, the assistant writes this rule, and Vijay reviews and explains it. It is tested on Medallion 28-29 and Armadale 32-33.

**Parser comparison**, both parsers on the same pages:

| Filing | Pages |
|---|---|
| Medallion | 28, 45 |
| Wheeler | 69 |
| Incyte | 42-43 |
| Armadale | 23-24 |
| Weis | 4 |

Each page is checked for reading order, nested headings, tables, tables that continue and footnotes. Vijay writes
the expected values by hand first. Values for Medallion 45 and Wheeler 69 are already in
[the decision journey](../../Docs/decision-journey.md); **Medallion 28, Incyte 42-43, Armadale 23-24
and Weis 4 are still needed**. Vijay also writes the expected heading levels for Medallion 28-29 and Armadale 32-33
by hand first. At least two failures are shown beside the original page outside the repository, and
each fix is tested on a different page that Engineering proposes and Vijay approves.

### 3. Chunking

| | Even-sized | Structure-aware | Parent-child |
|---|---|---|---|
| New chunk starts | At 512 tokens, with 64 overlap | At each sub-heading | At each paragraph or table |
| Pieces under 50 tokens | Not applicable | Joined only under the same main heading | Not joined |
| Tables | May be cut | One table, one chunk | One table, one child |
| Searched | Chunk | Chunk | Child |
| Shown | Chunk | Chunk | The child's sub-section, at most 2,048 tokens of it |

In structure-aware and parent-child:

- Paragraphs and tables in one section are separate chunks with the same section label.
- A text section over the token limit is split between paragraphs. Every part repeats the label and keeps the same
  parent. A single paragraph over the limit is split between sentences, with the same label and parent.
- A heading with an unclear level starts a new chunk. The section path shows "level unclear", and nothing is joined
  across it.
- A table too big for the model is split by rows. Every part repeats the title, headings, periods and units, and
  keeps the table ID and pages.
- Footnote text goes in the table's chunk, below the table. Metadata holds only `has_footnotes` and the page. A
  split part carries the footnotes its rows use, or all of them if that is unclear.

In parent-child, a sub-section over 2,048 tokens is not shown whole (approved by Vijay on 2027-01-02, before any score):

- Folio starts with the paragraph or table of the child, and adds the one before and the one after in turn, while they fit.
- It cuts only between paragraphs or tables. A table and its footnotes stay together.
- Labels, pages and flags are those of the part shown, and the reader is told that it is cut.
- If the child's own paragraph or table is over the limit, only the child is shown. None of the 10 filings has such a case.

Every experiment records chunk count, sizes, overlap and any cut-off text. Pinecone cuts long input silently by
default, so the plan sets it to return an error instead.

### 4. Labels and units

- Fixed rules write the labels: company, period, section path, table title, units, and scope when stated. No AI
  model is used.
- Labels are embedded with the text, and also stored separately and marked as added. A long title is cut at a whole word.
- **A unit split over neighbouring column headings**, such as "(In" and "Thousands)", is joined. If one half has no other
  half, and the table states no unit elsewhere, the table is flagged. The headings stay as printed.
- **Company**: taken from the line "Exact name of registrant". Without that line, it is accepted only if the first three
  pages and the headings agree on one company, and no other company is named as often. Otherwise the filing needs review.
- **Company confirmed by a person** (FR-073): `folio confirm FILE --company NAME --page N --by PERSON`.
  - FILE is the name of a PDF in the intake folder or among the supplied filings. Folio then works with its content, not
    its name.
  - It is accepted only if the filing's latest result, from `folio run` or `folio experiment --samples`, is "needs review" because no company was found. Any other reason
    for review is not changed by it.
  - Folio compares the name with pdfplumber's text of that physical page. Spaces and capital letters are ignored, but
    the words and punctuation must match, and the name must not begin or end inside a longer word. The spelling on the
    page is the one that is kept.
  - The confirmation belongs to the file ID, so it also holds under a new file name and with a new settings version. A
    new version of the filing has other content, and needs its own.
  - The command only records the name. The next `folio run` or `folio experiment` continues the filing, so there is no
    second pipeline and the one-run lock still holds.
  - Folio still looks for the company in every run. If it finds the same company, it shows its own result. If it finds
    a different one, the filing needs review again.
  - The searched label says "Company: NAME", as for any filing, so that a confirmed filing is not harder or easier to
    find. "Confirmed by a person" is stored beside it and shown, but not embedded.
  - **Correcting a mistake**: before the next run, confirm again. The latest one counts, and the earlier one is kept.
    After an upload, Engineering removes the filing first. The removal ends its confirmation but keeps the record.
- **Periods**: two separate facts are kept, the filing's year and the periods of each table.
  - A table's label uses the periods in its own headings or title. A table is never labelled with only the filing's year.
  - Text keeps the filing's year, worded as "Filing year", so that it is not read as the period of every figure in it.
  - If a table's period is not found, the table is flagged (FR-011). The filing's year is not used in its place.
  - A short year such as "FY23" is "not stated" and the table is flagged. It is never turned into 2023.
- **Units** (FR-065): the label lists every unit found.
  - Each row or column keeps its own unit, taken from its heading, its row name or the signs in its cells, such as %
    or $.
  - A figure with no unit of its own takes the table's main unit, from the title or the sentence just before. The main
    unit is never applied to a row or column that shows a different one.
  - **"In thousands, except per share data"** (approved by Vijay on 2027-01-02): "in thousands" is the main unit, wherever it is
    printed: title, column heading, first heading or sentence before. The exception is never the unit of other figures.
  - A row is "per share" only if the row or the heading above it says so, and its figures fit. Par values, and figures inside
    a row's name such as "4.5% notes", do not count. If that is unclear, the unit is "not stated".
  - In such a table, a row with decimals among whole amounts is "not stated" if nothing names its unit.
  - "$" and "in thousands" belong together. One is the currency and the other the scale, so they are not a conflict.
  - **Real conflict**: two units claim the same figure, such as a row that says % under a column that says thousands,
    or a title and the sentence before it that disagree. Always flagged. If the title and the sentence disagree, the
    title's unit is shown with the flag. In any other conflict the unit is shown as "not stated".
  - Crore and lakh are units of their own. Beside thousands, millions or billions for the same figures, they are a real
    conflict. They are never converted.
  - An unclear unit is "not stated".
- **Scope** (FR-066): Consolidated or Company is added to the searched label when the filing states it for that
  statement or section. Otherwise it is stored as "not stated", left out of the searched text, and not guessed.
  "Group" is never shown as Company. If both are named, the scope is "not stated".
- An even-sized chunk can touch more than one table or statement. Its label lists each unit and scope found.
- Currency and filing date are stored and shown as found, or "not stated". They are not embedded.

### 5. Embedding and Pinecone

- **Model**: `llama-text-embed-v2`, hosted by Pinecone, in every experiment. Approved by Vijay Kulkarni on
  2027-01-01 because it fits the largest table by estimate, keeps filings inside Pinecone, and worked on all 10
  filings in the reference project. It has not been compared with other models.
- **Saved embeddings** are keyed by model, embedding options (vector size and input type) and exact text,
  not by settings version. Structure-aware and parent-child use the same
  table chunks, so those are embedded once.
- **Token control**: 500,000 tokens per run until E1 is measured, then set again. E1 may need several runs. Each run
  continues from the saved embeddings, so nothing is embedded twice. A filing cut off by the limit is not marked
  complete, and E1 is scored only when every filing is complete and all 25 questions are marked. The report gives the total tokens and time for
  E1 across all its runs. The limit is then set again. Tokens are estimated cautiously
  before sending, kept below 2,048 per input, and checked against Pinecone's reported use.
- **Record IDs** come from the file's content, settings version and position in the filing. Uploading again
  overwrites the same records and adds none.
- **Confirmation** reads records back by ID. A total count is not enough, and new records can take a moment to
  appear.
- **Settings version** changes whenever a rule that affects passages changes, including the code for that rule. An
  approval or a new token limit does not change it.
- **Warnings and flags** are looked up on this computer at search time, so they are always current.

### 6. Experiments

| Set | Chunking | Labels embedded | Compared with | Shows |
|---|---|---|---|---|
| E1 | Even-sized | No | - | Baseline |
| E2 | Even-sized | Yes | E1 | Effect of labels |
| E3 | Structure-aware | Yes | E2 | Effect of structure |
| E4 | Parent-child | Yes | E2, E3 | Effect of searching small and showing more |

- Same filings, questions, model and search settings. Plain similarity, top three, no filters, hybrid search or
  reranking.
- Parent-child fetches the three closest children and shows their sub-sections in that order. If two share a
  sub-section, nothing extra is fetched, but it is counted.
- Parent-child has an official score on the sub-section shown, and a second score on the child alone.
- **Upload and scoring are separate.** Uploading is preparation: it searches nothing and gives no result. It may run once
  the parser and heading rule are settled and the samples are approved. An experiment starts with its first search.
  - **Decided by Vijay on 2027-01-02:** uploads may run before any evidence is marked, because an upload shows no results.
    This replaces the earlier condition that the five quick-check questions are marked first.
  - **Unchanged:** all 25 answerable questions must be marked before any search or score.
- **Sample check before any experiment upload**: Vijay reads 5 passages from each of 3 filings for each chunking method
  on this computer, and approves the upload. It uses no search and no tokens. **Approved by Vijay on 2027-01-02**, after five
  changes, for the settings versions `63e04d2d32` (E1), `5427c45049` (E2), `4103cc2c36` (E3) and `3eda72c5ff` (E4).
- A quick check on five questions comes first. Then all 30 are run in every experiment: 25 scored by program, 5
  reviewed by hand. Vijay runs these himself, because the programs open the question files and marked evidence.
- Reported: evidence completeness, Hit Rate@3, source-page accuracy, misleading matches, processing time, tokens,
  the cause of every incomplete answer, and rejected options.
- Reports and tests in the repository MUST NOT show golden answers, or figures listed by question ID. A report may
  give a question's ID with its score and the cause of a miss. It lists IDs only for incomplete answers, because a full list would show which questions have no
  answer. Full details stay in `data/`.
- Target: complete evidence for at least 18 of 25 (SC-002).

**Vijay's prediction, written before any results:**

> Parent-child first, structure-aware second, even-sized last. A small piece covers one topic, so it should match a
> question more closely. I may be wrong: the top two methods use the same table chunks, so parent-child can only win
> on paragraph questions, and two children from one section can use up two of the three places.

*Planning note, not part of the prediction:* under the official score, parent-child can also win on table
questions. It shows the sub-section, up to 2,048 tokens, so text around the table may complete the evidence. The child-only score
will show how much of any lead comes from that.

### 7. Local page

One page with three areas: **Add filings**, **Search**, and **Status and flags**. It is clean and consistent, and uses
plain wording. It is built after the command workflow works.

**Add filings** (FR-067 to FR-072)

1. Operations chooses one or more PDFs and presses Process.
2. Folio checks each file's content, not only its name, and its size, up to 50 MB (Q21). A refused file is not saved. It shows as
   failed with the reason, and its name, time and reason are recorded.
3. The file name is cleaned: no folder parts, and no characters or names that Windows does not allow. If the name is
   taken, a number is added. The original name is recorded.
4. The file is saved to the intake folder, outside the repository. It gets its final name only when it is fully saved,
   so a run never picks up half a file.
5. The page starts the same workflow as `folio run`, as a separate process. Closing the page does not stop it. Like the
   command, it also processes other waiting files and retries failed ones.
6. Progress and results are read from the run records, so the page and the command show the same thing.

Only one run is in progress at a time. A second start is refused with a plain message. If a run stops unexpectedly, the
file shows as failed and can be retried.

A PDF that is corrupted or password-protected is saved and then goes to review, as with the command (FR-004).

**Status and flags** shows runs, failures and flags, and a flagged item beside its original page. For a filing without a
company, it gives the command that confirms one, and after that who confirmed it, when and the page. There is no button
for it.

**Audit and AI use** (FR-053) is an optional, read-only fourth area. It is built only after all the required work. It shows:

- the settings in use: version, and who approved it and when, or "Not approved yet"
- the AI models, read from the same list as the report, with the sentence "No AI model writes, explains or judges a
  figure"
- all activity from the existing records, newest first. A search shows its time, settings version and record IDs, but not
  the typed question

It adds no new records, and shows no keys or full filing text.

**Search.** Each search shows three passages, the standard notice, known weaknesses, and everything in the
[result contract](./contracts/search-result.md). A reviewer can trace a result to its original text, labels, page
and settings version, and open the PDF, but cannot change anything. Only an approved setup is offered to analysts,
from the `live` namespace. Before that, records go to `trial` and the page says "Not approved yet. Do not rely on these
results".

The page accepts connections from this computer only, and its usage reporting is turned off. It has no logins, roles,
server hosting or chatbot. These are out of scope for the pilot.

#### Page design

**Colours**, in a light theme:

| Use | Colour |
|---|---|
| Page | #F6F8FA |
| Cards | #FFFFFF |
| Text | #1F2937 |
| Muted text | #556070 |
| Buttons and links | #1F5F7A, with white button text |

| Status | Text | Background |
|---|---|---|
| Succeeded | #1E6B4A | #E6F3EC |
| Warning or flag | #7A4F00 | #FFF3D6 |
| Failed | #9B2C22 | #FCEBE9 |
| Needs review | #4B4A8F | #ECECF8 |
| Skipped | #4B5563 | #EDF0F3 |

The status word is always shown too, never colour alone (FR-071).

- **Layout**: one clear font, body text of at least 16px, generous spacing, and one main button in each area.
- **Search results**: each result is a card, in this order:
  1. Company, period and page. File name and filing date go just below. A confirmed company has "Confirmed by a person"
     beside it.
  2. Any flag or warning.
  3. The passage. When it contains a figure, its currency, unit and scope are shown with it.
  4. A section that opens on click, with the added labels and the trace.

  Everything FR-015 requires stays visible without a click.
- **Tables**: numbers are right-aligned. Signs and brackets stay exactly as in the filing.
- **Messages**: a helpful message when there is nothing to show yet, and while a file is processing.
- **Styling**: Streamlit's own theme settings first, with as little custom CSS as possible. No animations, gradients or
  decorative charts.

### 8. When an outside service fails

Folio says what failed and what to do next, for a service failure, a refused key and a reached limit. Messages and
logs never include the key. An unfinished filing shows as failed and can be retried.

### 9. Reused code and AI assistance

- Tested code from Vijay's reference project is reused where it fits. Each reused part must meet this spec and have
  its own tests here. Results and settings from that project are not reused as evidence.
- Some tests in the reference project contain real figures from the filings. Those figures MUST NOT be copied. Tests
  here use made-up ones.
- Nothing that was tuned on the 30 questions is reused, such as search or scoring settings. The evaluation report
  MUST say this, and say that:
  - an AI assistant read the golden dataset during the reference project
  - after v1.2.0 was approved, an AI assistant searched the golden dataset by script and opened part of the reference
    project's marked evidence, which broke rule IX and was stopped
- The assistant writes the heading rule, and Vijay reviews it and explains it in a report. This replaces the first plan,
  in which Vijay wrote it (decided by Vijay on 2027-01-02).
- The README MUST state:
  - which parts were reused from the reference project
  - that AI coding assistants were used in development
  - that an AI assistant wrote the heading rule, and that Vijay reviews and explains it
  - that AI assistants read filing pages before the approval in constitution v1.2.0
  - that an assistant also read the golden dataset while building the reference project
  - the rule IX breach after v1.2.0 was approved

### 10. Limits to confirm with the client

Client confirmation of US storage and AI assistants is needed before any real client use. It does not block the
pilot.

| Limit | Status |
|---|---|
| Filing text and typed questions are stored or processed by Pinecone in the United States | Accepted by Vijay for this pilot on 2027-01-01. Client confirmation needed before any real client use |
| AI coding assistants were used in development and may read filing pages | Allowed for the 10 supplied public filings by rule IX (v1.2.0). Client confirmation needed before any real client use |
| AI assistants read filing pages before the approval in v1.2.0 | Disclosed in the README. To be told to the client |
| An AI assistant read the golden dataset while building the reference project | Disclosed in the README and in the evaluation report. Nothing tuned on the 30 questions is reused. Some influence may remain, so scores may look better than on new questions |
| After v1.2.0 was approved, an AI assistant searched the golden dataset by script and opened part of the reference project's marked evidence | This broke rule IX, and was stopped. Disclosed in the README and in the evaluation report. To be told to the client. Access is now denied in `.claude/settings.json`, within the limits given under the Constitution Check |
| The blocking setting does not stop scripts, other AI tools, or Claude Code sessions opened in another project | Accepted by Vijay on 2027-01-01, with no extra check. AI assistants must not run a script that opens the blocked folders. Vijay runs the experiments and the scoring program himself |
| The filings are public but include names of directors and officers | Stored in Pinecone in the US for this pilot only, and deleted only after the assessment is confirmed as finished. Vijay approves the deletion (FR-040) and it is recorded (FR-057). A real client needs a privacy review first |
| The local page has no login, so anyone who can use this computer can add filings and search | Known limit of the pilot. Logins and roles are out of scope |
| A person could confirm the wrong company, if its name is also on the page | Accepted by Vijay on 2027-01-01. Every result says "Confirmed by a person", and its trace gives the page, so it can be checked |
| English filings only | Other languages need approval (rule VIII) |

## Project Structure

### Documentation (this feature)

```text
specs/001-folio/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── operations-workflow.md
│   ├── search-result.md
│   └── scoring-rules.md
└── checklists/requirements.md
```

### Source Code (repository root, proposed)

```text
config/            # Settings and recognition rules for each filing type, in one versioned place (FR-059)
src/folio/
├── intake/        # Identify, check and sort filings
├── parsing/       # Docling, pdfplumber, doubt checks
├── chunking/      # Three methods
├── labels/        # Labels and units
├── storage/       # Embeddings, Pinecone, confirmation
├── search/        # Search, results, history
├── page/          # Local page: add filings, search, status and flags
├── records/       # Runs, model calls, flags, uploads
└── evaluation/    # Experiments and scoring
tests/             # Offline tests with made-up filings
Docs/              # Reports, AI model list, operating guide, decision memo
data/, artifacts/  # Filings, questions, marked evidence, page images and records. Never committed
```

**Structure Decision**: one Python project, because one computer and one workflow need nothing more.

## Order of work

Each step ends with something Vijay can check. Tasks come later, from `/speckit-tasks`.

1. Write the expected values. The plan was approved on 2027-01-01.
2. Parser comparison, heading rule and parser choice.
3. Workflow for one filing, with reruns, retries and the ten tests. It may start before step 2 is finished, using the
   default parser (Q23).
4. From the evening of 1 January 2027, Vijay checks the golden dataset against the filings by hand, and marks the exact
   evidence text, pages, periods, units and stated scope. The five quick-check questions come first. It is kept in
   `data/evidence/`, which Git ignores. Any golden answer in doubt is recorded.
5. Once step 2 is finished, Vijay confirms the company of any filing in which Folio found none (FR-073) and approves the
   samples. Then he uploads E1, in several runs if needed, and reports its total
   tokens and time. Then he uploads E2, E3 and E4. This may run before or while he marks the evidence (Q24). Nothing is searched.
6. After all 25 questions are marked, Vijay runs the quick check and scores E1 to E4. Compare the results and choose a
   default.
7. Local page (upload, search, status and flags). It is built only after the command workflow in step 3 works, and may
   be built during steps 4 to 6.
8. Approval, live setup, operating guide, reports and demo.

## Decisions on the plan questions

Answered by Vijay Kulkarni on 2027-01-01.

| # | Question | Decision |
|---|---|---|
| Q1 | How analysts search | A page on this computer only |
| Q2 | Sorting filings into types | By document form, such as annual or quarterly report |
| Q3 | Clear link between two parts of a table | Next page, same number of columns, and a repeated title or a "continued" mark. Otherwise flag |
| Q4 | Sizes | 512 tokens, 64 overlap. Under 50 tokens is "very small" |
| Q5 | Token limit per run | 500,000 until E1 is measured, then set again. E1 may take several runs, each continuing from the saved embeddings |
| Q6 | Version of a doubtful table that analysts see | The fallback's, flagged, with Docling's kept for review. Docling's if the fallback fails or is also doubtful |
| Q7 | Can even-sized be chosen? | Yes, if no scored table loses its headings |
| Q8 | Live search | A new "live" namespace, reusing saved embeddings |
| Q9 | Pages that test parsing fixes | Engineering proposes, Vijay approves |
| Q10 | Supporting tools | SQLite, pytest and Streamlit |
| Q11 | Optional activity page and masking | Left out until the required work is done. Runs, flags and failures are now on the required local page, so only the "Audit and AI use" area (FR-053) and masking stay optional |
| Q12 | Counting tokens before sending | A cautious estimate, checked against Pinecone's reported use |
| Q13 | Golden dataset | It has source pages and a summary of the evidence, not exact text. Vijay checks and marks the evidence by hand from the evening of 1 January 2027, before any search or scoring (Q24) |
| Q14 | May AI coding assistants read filing pages? | Yes, within rule IX (v1.2.0): the 10 supplied filings and output made from them, during development only |
| Q15 | One paragraph over the token limit | Split between sentences, with the same label and parent |
| Q16 | Heading with an unclear level | Start a new chunk, show "level unclear", and never join across it |
| Q17 | Pages that test the heading rule | Medallion 28-29 and Armadale 32-33. Vijay writes the expected heading levels by hand |
| Q18 | Several units in one table | The label lists every unit. Each row or column keeps its own. Flag only a real conflict. Unclear is "not stated" |
| Q19 | Scope in the searched label | Yes, when the filing states Consolidated or Company. Otherwise "not stated", left out of the searched text |
| Q20 | Adding filings on the local page | Yes, by PDF upload that starts the same workflow. Built after the command workflow works. No logins, roles, server hosting or chatbot |
| Q21 | Size limit for one uploaded PDF | 50 MB. The largest supplied filing is 1.6 MB |
| Q22 | Records made before a setup is approved | A `trial` namespace, with "Not approved yet" on the page |
| Q23 | Start the command workflow before the parser comparison is finished? | Yes. The comparison still finishes before the E1 upload |
| Q24 | Upload the experiments while evidence is being marked? | Yes, and also before any is marked, because an upload shows no results (decided by Vijay on 2027-01-02). The parser and heading rule must be settled and the samples approved. No search or scoring until all 25 are marked |
| Q25 | Question IDs in the report | Only for incomplete answers |
| Q26 | More blocked paths | `data/intake/`, `data/live/`, `data/experiments/` and `.env` |
| Q27 | Company that Folio cannot find | A person confirms it with one command (FR-073). Decided by Vijay on 1 January 2027, with the details in section 4 |
