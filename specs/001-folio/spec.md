# Feature Specification: Folio, searchable evidence from company filings

**Feature Branch**: `001-folio`

**Created**: 2027-01-01

**Status**: Draft

**Input**: Feature description supplied by Vijay Kulkarni on 2027-01-01: "Folio turns company filings into
searchable evidence that leads back to its page." Background is in
[project-understanding.md](../../Docs/project-understanding.md). The rules in the
[constitution](../../.specify/memory/constitution.md) (v1.2.0) apply throughout.

**Why this matters**: An analyst at Marrow Street Research searched for "operating margin" and saw 14.2% and
17.6% without their years. The figures were correct, but the analyst read them the wrong way round. A number
without its heading, period, unit or scope is incomplete evidence.

**Terms used here**

- **Passage**: a piece of a filing that can be found by searching.
- **Passage record**: the stored form of a passage, with its original text, added labels and source details.
- **Setup**: one combination of parsing, chunking and labelling choices. Each has a settings version.
- **Doubtful table**: a table in which one cell holds two or more amounts, a heading mixes years or amounts,
  a number on the page is missing from the extracted text, or the column headings or period are missing. A
  missing unit alone does not make a table doubtful.
- **Review**: a person looks at a filing, page or table that Folio could not handle with confidence.

## Clarifications

### Session 2027-01-01

- Q: What is the submission format? → A: The repository, with reports as Markdown.
- Q: How long must records be kept? → A: Until Vijay Kulkarni approves their deletion.
- Q: How quickly must a filing be processed? → A: Before the next morning call. The actual time is measured and
  reported.
- Q: By when must a filing be added to be ready for the next morning call? → A: By 6 pm.
- Q: What makes a table doubtful? (OQ-1) → A: One cell holds two or more amounts, a heading mixes years or
  amounts, a number on the page is missing from the extracted text, or the column headings or period are
  missing. A missing unit is shown as "not stated" but does not make the table doubtful on its own.
- Q: Can a doubtful table be searched before a person checks it? (OQ-2) → A: Yes, with its flag.
- Q: What can a reviewer do with a flagged item? (OQ-3) → A: Compare it with the original page, but not change
  it. Recording a review decision is out of the pilot, except for the company's name (FR-073).
- Q: What happens to a PDF in which only some pages are scanned? (OQ-4) → A: If more than half the pages have no
  text, the filing goes to review. Otherwise it is processed and the pages without text are flagged.
- Q: What happens to old records when the settings change? (OQ-5) → A: New records replace the old ones after the
  new ones are confirmed. An earlier search may then not show the same results.
- Q: What happens if an update with new settings fails partway? → A: This is a known limit. An analyst may see
  the same passage twice until the retry.
- Q: Who names the fixed embedding model? (OQ-6) → A: The plan names it and Vijay Kulkarni approves it.
- Q: Who scores the questions? (OQ-7) → A: A program scores the 25 answerable questions using evidence marked
  before the experiments. Vijay Kulkarni checks a sample by hand.
- Q: May typed questions be sent to an approved service? (OQ-8) → A: Yes, to the approved embedding service,
  because search cannot work without it. They are listed in the data sent.
- Q: How is a filing added by mistake removed? (OQ-9) → A: Out of the pilot. Engineering removes it on request and
  the removal is recorded.
- Q: What if one table correctly uses several units? → A: The label lists every unit found, and each row or column
  keeps its own. Only a real conflict is flagged, where two units claim the same figure. An unclear unit is "not
  stated".
- Q: Is scope part of the searched text? → A: Yes, when the filing states Consolidated or Company. If it does not,
  the scope is "not stated" and is left out of the searched text.
- Q: Can Operations add filings without the command? → A: Yes, by uploading PDFs on the local page. The page starts
  the same workflow as the command, which keeps working. It is built after the command workflow works.
- Q: What happens when Folio cannot find the company, but a person can see it? → A: The person confirms it with one
  command. Folio checks that the name is on the page given, and always shows the name as confirmed by a person. The
  rule for finding a company does not change.

## User Scenarios & Testing *(mandatory)*

Stories 1 to 5 are all required. Story 6 is optional. The priority shows order of importance, not whether a
story can be dropped.

### User Story 1 - Find evidence and check it on the page (Priority: P1)

An analyst types a question about a figure, or the reason for a change. Folio shows the three closest
passages with their context. The analyst opens the original PDF page, checks the evidence and decides whether
it is enough. The analyst remains responsible for the note.

**Why this priority**: This is the purpose of Folio and prevents the misreading that started the project.

**Independent Test**: With one filing already stored, ask for a known figure. Check that its company, period,
unit and headings are shown, and that the named page in the PDF holds the same figure.

**Acceptance Scenarios**:

1. **Given** a stored filing that reports operating margin for two years, **When** the analyst searches for
   operating margin, **Then** each figure shown keeps its own period, unit, scope and headings.
2. **Given** a search result, **When** the analyst opens its source, **Then** they reach the named file and
   physical PDF page, and the figure there matches.
3. **Given** a question about why a figure changed, **When** a reason is shown, **Then** it comes from
   management commentary and not from a table.
4. **Given** any search, **When** the results appear, **Then** they include the words "These are the closest
   passages, not an answer."
5. **Given** a passage too long to show in full, **When** it appears, **Then** Folio says clearly that it has
   been cut short.
6. **Given** a question the filings cannot answer, **When** the analyst searches, **Then** the three closest
   passages appear with the same notice, and Folio does not claim to have found an answer.
7. **Given** an earlier search, **When** the analyst reopens it, **Then** they see its question and results
   and can continue from there. If the filing has since been processed with new settings, the results may
   differ.
8. **Given** a table that holds thousands, percentages and per-share amounts, **When** a figure from it is shown,
   **Then** it has the unit of its own row or column, and the table is not flagged for having several units.
9. **Given** two almost identical statements, one Consolidated and one Company, **When** either appears in the
   results, **Then** its own scope is shown.

---

### User Story 2 - Add a new filing (Priority: P2)

Research Operations adds a PDF, by command or on the local page, and runs one documented workflow. Folio sorts the filing by its content,
processes it, and shows what succeeded, was skipped, failed or needs review. No code or notebook is edited.

**Why this priority**: Analysts can only search filings that Operations can add, and the desk cannot wait for
an engineer before the morning call.

**Independent Test**: A member of Operations, using only the operating guide, adds a PDF from outside the 10
supplied filings and can say what happened to it.

**Acceptance Scenarios**:

1. **Given** a readable filing of a known type, **When** Operations runs the workflow, **Then** it is
   processed and shown as succeeded only after all its passage records are confirmed.
2. **Given** a filing of an unknown type or layout, **When** the workflow runs, **Then** it is sent to a
   person with the reason.
3. **Given** a corrupted or password-protected PDF, or one in which more than half the pages have no text,
   **When** the workflow runs, **Then** it is not processed and is sent to review with the reason.
4. **Given** several PDFs in one run, **When** the run ends, **Then** every file is shown as succeeded,
   skipped, failed or needing review.
5. **Given** a PDF in which half the pages or fewer have no text, **When** the workflow runs, **Then** it is
   processed and each page without text is flagged.
6. **Given** one or more PDFs, **When** Operations uploads them on the local page and presses Process, **Then** they
   see the progress and the result for each file, with the reason for a failure or review.
7. **Given** the same filing and settings version, **When** it is added on the page or by the command, **Then** the
   result is the same.
8. **Given** a file that is not a PDF or is over the size limit, **When** it is uploaded, **Then** it is not saved,
   and it shows as failed with the reason.
9. **Given** an upload with the same name as a file already in the intake folder, **When** it is saved, **Then** the
   existing file is unchanged.
10. **Given** a filing that needs review because no company was found, **When** a person confirms the name and the page
    where it is printed, **Then** the next run processes the filing normally, and its results say "Confirmed by a
    person".
11. **Given** the same filing, **When** nobody has confirmed the name, or the name is not on the page given, **Then** the
    filing still needs review and nothing is uploaded.

---

### User Story 3 - Rerun and retry safely (Priority: P3)

Research Operations can run the same file again without creating duplicates, and can retry a failed file.

**Why this priority**: Uploads and runs will sometimes fail. Operations must be able to retry without fear of
damaging the evidence.

**Independent Test**: Run one file twice and compare the number of passage records. Then force a failure
partway through an upload, retry, and compare again.

**Acceptance Scenarios**:

1. **Given** a filing that succeeded, **When** the same unchanged file is run again with the same settings
   version, **Then** it is skipped and no passage records are added.
2. **Given** the same file under a new name, **When** it is run, **Then** Folio recognises its content, skips
   it and adds no passage records.
3. **Given** an upload that stops halfway, **When** Operations looks at the file, **Then** it shows as failed
   with the reason.
4. **Given** that failed file, **When** one of its passages appears in a search before the retry, **Then** the
   result carries a warning.
5. **Given** that failed file, **When** Operations retries it successfully, **Then** all its passage records
   are confirmed, there are no duplicates and the warning is gone.
6. **Given** a filing that succeeded, **When** it is run with a new settings version, **Then** the new passage
   records replace the old ones only after all the new ones are confirmed.

---

### User Story 4 - Choose methods from fair comparisons (Priority: P4)

Engineering compares parsing, chunking and labelling on the same documents and questions, chooses a default
setup, and records why. A type of filing gets a different setup only when the evidence is clear.

**Why this priority**: The quality of the evidence in Story 1 depends on these choices, and the engineering
lead must be able to understand each one.

**Independent Test**: Read the comparison records and confirm that each choice can be explained from scores
produced with the same documents, questions, retrieval settings and scoring rules.

**Acceptance Scenarios**:

1. **Given** no experiment has started, **When** Engineering prepares, **Then** the scoring rules, a subset of
   filings and at least five questions with marked evidence are recorded first.
2. **Given** two setups to compare, **When** they are scored, **Then** only the choice being tested differs.
3. **Given** two methods within one question of each other, **When** one is chosen, **Then** it is the simpler
   and more reliable one that meets the evidence rules, and the trade-off is recorded.
4. **Given** a chosen setup that has not been approved, **When** analysts want to rely on it, **Then** it is
   not available to them for that purpose until Vijay Kulkarni approves it.

---

### User Story 5 - Trace a result and see doubtful tables (Priority: P5)

A reviewer takes any result and follows it back to its original text, added labels, page and settings version.
The reviewer can also see every doubtful table and the reason it was flagged.

**Why this priority**: It lets someone other than the analyst check the evidence, including misleading matches.

**Independent Test**: Choose one result at random and trace it to its source without an engineer. Then open the
flags and find the page and reason for each doubtful table.

**Acceptance Scenarios**:

1. **Given** any result, **When** the reviewer traces it, **Then** they see its original text, added labels,
   page or pages, file and settings version.
2. **Given** a passage with added labels, **When** the reviewer looks at it, **Then** the labels are clearly
   marked as added and separate from the original text.
3. **Given** a doubtful table, **When** the reviewer looks at the flags, **Then** they see its page and the
   reason, and the table has not been silently repaired.
4. **Given** a table that continues on the next page, **When** the reviewer checks it, **Then** it keeps its
   headings and lists all its pages, or it is flagged.
5. **Given** a flagged item, **When** the reviewer checks it, **Then** they can compare it with the original page
   but cannot change it.

---

### User Story 6 - See audit and AI use in one place (Priority: P6, optional)

Operations and reviewers can open one read-only area, "Audit and AI use", to see the settings in use, the AI models and
all recorded activity.

**Why this priority**: It is convenient, but the same records must be readable without it. Runs, failures and flags are
already part of the required local page (FR-071).

**Independent Test**: After one search, one successful run and one failed run, open the area. Find all three, newest
first, with the settings in use and every AI model.

**Acceptance Scenarios**:

1. **Given** recorded activity, **When** a person opens the area, **Then** they see searches, runs, uploads, model calls,
   flags, removals, refused uploads and company confirmations, newest first.
2. **Given** a search in the list, **When** a person looks at it, **Then** the typed question is not shown. No entry
   shows a key or full filing text.
3. **Given** an approved setup, **When** a person opens the area, **Then** they see its settings version, who approved it
   and when. Without an approval, they see "Not approved yet".
4. **Given** the AI models in use, **When** a person opens the area, **Then** they see each model's name, purpose, where
   it runs and what it receives, and the sentence "No AI model writes, explains or judges a figure".
5. **Given** the area is open, **When** a person uses it, **Then** they cannot change anything.

---

### Edge Cases

| Case | What happens |
|---|---|
| Corrupted or password-protected PDF | Not processed. Sent to review with the reason. |
| More than half the pages have no text, such as a scanned PDF | Not processed. Sent to review with the reason. |
| Half the pages or fewer have no text | Processed. The pages without text are flagged. |
| Unchanged file run with a new settings version | New passage records replace the old ones after the new ones are confirmed. |
| Same file under a new name | Recognised by its content and skipped. No passage records are added. |
| Several filings for the same company and year, including a newer version | All stay searchable. Each result shows its filing date and file name. |
| No filing date found | The result shows "not stated". This alone does not flag the filing. |
| Unknown type or layout | Sent to a person with the reason. |
| No company found | Sent to review with the reason. Nothing is uploaded until a person confirms the name. |
| A person confirms a name that is not on the page given, or a page without text | Refused with the reason. Nothing is recorded as confirmed. |
| A person confirms a company for a filing in which Folio found one, or which needs review for another reason | Refused with the reason. |
| Folio finds a different company later, after a person confirmed one | The filing needs review again. Neither name is chosen. |
| Table that continues on the next page | Kept with its headings and all its pages, or flagged. |
| Table with missing column headings or period | Flagged as doubtful. |
| Table with a missing unit | The unit is shown as "not stated". This alone does not make the table doubtful. |
| Figure with a missing currency or scope | It is shown as "not stated". This alone is not flagged. |
| Upload that stops halfway | The file shows as failed. Its stored passages stay searchable, with a warning, until the retry. |
| Question the filings cannot answer | The three closest passages appear with the standard notice. |
| Table that correctly uses several units | Each row or column keeps its own unit. Not flagged for this. |
| Two units that claim the same figure | The table is flagged with the reason. |
| Uploaded file that is not a PDF, or is over the size limit | Not saved. Shown as failed with the reason. |
| Uploaded file with the same name as an existing file | Saved under a new name. The existing file is unchanged. |
| A run is started while another is in progress | It does not start. Folio says that a run is in progress. |
| The page is closed during a run | The run continues. Its result is shown when the page is opened again. |

## Requirements *(mandatory)*

### Functional Requirements

**Adding and sorting filings**

- **FR-001**: Operations MUST be able to add a PDF and run one documented workflow without editing code or
  notebooks.
- **FR-002**: Folio MUST sort each filing by its content, not by its file name.
- **FR-003**: Folio MUST send an unknown type or layout to a person, with the reason.
- **FR-004**: Folio MUST NOT process a corrupted or password-protected PDF, or one in which more than half the
  pages have no text, and MUST send it to review with the reason. If half the pages or fewer have no text,
  Folio MUST process the filing and flag each page without text.
- **FR-005**: After each run, Folio MUST show every file as succeeded, skipped, failed or needing review, with
  the reason for a failure or review.
- **FR-006**: A filing added by 6 pm MUST be ready before the next morning call. The actual time MUST be
  measured and reported.

**Keeping evidence whole**

- **FR-007**: Every figure MUST keep its company, period, currency, unit, scope, table title, row and column
  headings, qualifying footnotes and physical PDF pages.
- **FR-008**: The original wording, values, signs, units, periods, table relationships and footnotes MUST stay
  as in the filing.
- **FR-009**: Added labels MUST be stored separately from the original text and marked as added.
- **FR-010**: Evidence that spans pages MUST list every page, including pages that hold headings or footnotes.
- **FR-011**: Folio MUST flag a doubtful table with its page and the reason, and MUST NOT silently repair it. A
  table is doubtful when one cell holds two or more amounts, a heading mixes years or amounts, a number on the
  page is missing from the extracted text, or the column headings or period are missing.
- **FR-012**: Folio MUST NOT guess a missing heading, period, unit, filing date or explanation. A missing unit
  MUST be shown as "not stated" and does not make a table doubtful on its own. A missing currency or scope MUST
  be shown as "not stated" and MUST NOT be flagged on its own.

**Searching and checking**

- **FR-013**: Analysts MUST be able to search and open the source page without an engineer or code.
- **FR-014**: Each search MUST show the three closest passages in full, or say clearly when one is cut short.
- **FR-015**: Each result MUST show its company, period, file name, filing date, physical PDF page or pages, and
  any flag. When the passage contains a figure, the result MUST also show its currency, unit and scope.
- **FR-016**: If no filing date is found, the result MUST show "not stated". The filing MUST NOT be flagged for
  this alone.
- **FR-017**: Each search MUST show "These are the closest passages, not an answer."
- **FR-018**: A reason for a change MUST come from management commentary, not from a table.
- **FR-019**: A doubtful table MUST stay searchable, and a result that includes one MUST show that it is flagged.
- **FR-020**: All filings for the same company and year MUST stay searchable.
- **FR-021**: Folio MUST record the time, the question typed and the record IDs returned for every search, so
  that an analyst can return to an earlier search and continue from it.
- **FR-022**: Search history MUST be kept separate from the logs, on the same computer, and MUST NOT be
  published.
- **FR-054**: Reviewers MUST be able to compare a flagged item with its original page, and MUST NOT be able to
  change it.

**Rerunning and retrying**

- **FR-023**: Folio MUST recognise an unchanged file by its content, even under a new name, and MUST NOT add
  passage records for it when the settings version is the same.
- **FR-024**: A failed file MUST show as failed with the reason and MUST be safe to retry.
- **FR-025**: Until a failed upload is retried successfully, results from that file MUST carry a warning.
- **FR-026**: A filing MUST NOT be marked as succeeded until every passage record sent is confirmed.
- **FR-055**: When an unchanged file is run with a new settings version, the new passage records MUST replace the
  old ones, and only after all the new ones are confirmed.

**Comparing and choosing**

- **FR-027**: At least two parsers MUST be compared on the same pages, covering reading order, nested headings,
  tables, tables that continue on the next page, and footnotes.
- **FR-028**: At least three chunking methods MUST be compared: recursive, structure-aware, and semantic or
  parent-child.
- **FR-029**: Results MUST be compared with and without added labels.
- **FR-030**: Before any experiment, the scoring rules, a subset of filings and at least five questions with
  their evidence marked MUST be recorded.
- **FR-031**: All comparisons MUST use the same documents, questions, embedding model and retrieval settings,
  and experiments MUST be kept apart from one another.
- **FR-032**: One default setup MUST be chosen. A different setup for a type of filing MUST be used only when
  the evidence is clear, which at least means a lead of more than one question.
- **FR-033**: Each choice and its trade-off MUST be recorded so that the engineering lead can understand it.
  Rejected options MUST be reported along with the chosen one.
- **FR-056**: A program MUST score the 25 answerable questions using evidence marked before the experiments.
  Vijay Kulkarni MUST check a sample by hand.
- **FR-059**: Approved parsing, chunking and labelling settings for each type of filing MUST be kept together in
  one versioned place, with the rules for recognising that type.
- **FR-060**: Each type of filing MUST have a default parser and a fallback parser. The fallback MUST be used when
  the default parser fails or produces a doubtful table, and the parser used MUST be recorded. A table that was
  doubtful with the default parser MUST stay flagged, even if the fallback reads it without a problem.
- **FR-061**: At least two parsing failures MUST be shown beside the original page, and each fix MUST be tested
  on a different page. Page images MUST be kept out of the repository. The committed report MUST give only the
  file name and page number.
- **FR-062**: Each of the 25 answerable questions that is not completely answered MUST have a recorded cause:
  parsing, chunking, labelling, search, or golden answer in doubt. Vijay Kulkarni MUST confirm any golden answer
  in doubt.

**Keeping records**

- **FR-034**: Each filing run MUST record the file ID, settings version, start time, result and failure reason.
- **FR-035**: Each model call MUST record the model, purpose, time, tokens and success.
- **FR-036**: Each flag MUST record the page and reason. Each upload MUST record how many passage records were
  sent and confirmed.
- **FR-037**: Any result MUST be traceable to its original text, added labels, page and settings version.
- **FR-038**: Operations and reviewers MUST be able to read the records without an engineer.
- **FR-039**: Logs MUST NOT hold keys or full filing text.
- **FR-040**: Records MUST be kept until Vijay Kulkarni approves their deletion.
- **FR-057**: When Engineering removes a filing, the removal MUST be recorded.

**Security and privacy**

- **FR-041**: Keys MUST come from the environment and MUST NOT appear on screen, in errors, in logs or in the
  repository.
- **FR-042**: Supplied PDFs, question files and the golden dataset MUST NOT be published or committed.
- **FR-043**: Folio MUST send filing text and typed questions only to approved services, and each service MUST be
  named with what it receives. Typed questions are sent to the approved embedding service so that search can work.
- **FR-044**: Folio MUST run on one computer and MUST NOT be open to the network.
- **FR-045**: The operating guide MUST explain how a key's owner replaces it after a leak.
- **FR-063**: When an outside service fails, refuses a key or reaches its limit, Folio MUST show a plain message
  saying what failed and what the user can do next. It MUST NOT show the key.

**AI governance**

- **FR-046**: Every AI model used MUST be listed with its purpose, where it runs and what data it receives.
- **FR-047**: No AI model may write, explain or judge a financial figure.
- **FR-048**: The embedding model MUST stay fixed. Changing it means embedding every filing again and repeating
  the evaluation. The plan MUST name the model, and Vijay Kulkarni MUST approve it.
- **FR-049**: Analysts MUST NOT rely on a setup until it has been scored and approved by Vijay Kulkarni. Scoring
  on the 10 supplied filings is allowed before approval.
- **FR-050**: Known weaknesses MUST be written down and shown to users.

**Tests**

- **FR-058**: Each of these five silent failures MUST have at least one positive and one negative test. Tests
  MUST run without live Pinecone calls, paid requests or internet access.

| Silent failure | Positive test | Negative test |
|---|---|---|
| A figure with the wrong year | The year stays with its figure | Missing headings are flagged |
| Duplicate records | A new file adds records | A second run adds zero |
| An upload that stops halfway | The retry confirms all records | Before the retry, the file shows failed and its results carry a warning |
| A lost minus sign | (1,234) keeps its brackets | 1,234 without brackets is not accepted |
| A wrong page | The named page contains the figure | A page without the figure is not accepted |

**Deliverables**

- **FR-051**: The pilot MUST deliver these five items in the repository, with reports as Markdown:
  classification and configuration strategy; parsing and chunking report; ingestion pipeline; retrieval
  evaluation report; and operating guide with decision memo.
- **FR-052**: The final demo MUST show four things: Operations adds an unseen PDF and runs it twice; an analyst
  traces a figure to its page; a reviewer investigates a misleading match; and Engineering recovers a failed
  run.

**Optional**

- **FR-053**: Folio MAY provide one read-only area on the local page, called "Audit and AI use". If it does, the area MUST
  show:
  - the settings version in use, and who approved it and when, or "Not approved yet"
  - each AI model's name, purpose, where it runs and what it receives, with the sentence "No AI model writes, explains or
    judges a figure"
  - searches, runs, uploads, model calls, flags, removals, refused uploads and company confirmations, newest first, from
    the existing records

  It MUST NOT show keys, full filing text or typed questions.
- **FR-064**: Before a typed question is sent to an outside service, Folio MAY mask email addresses and phone
  numbers in it. If it does, it MUST tell the user and save only the masked version in the search history, in
  place of the question typed (FR-021).

**Units and scope** (added after the plan review)

- **FR-065**: When a table uses several units, its label MUST list every unit found, and each row or column MUST keep
  its own unit, taken from its heading, its row name or the signs in its cells. The table's main unit MUST NOT be
  applied to a row or column that shows a different one. A table MUST be flagged for its units only when two units
  claim the same figure. A figure whose unit is unclear MUST show "not stated".
- **FR-066**: When the filing states that a statement is Consolidated or Company, that scope MUST be part of the
  label that is searched. When it does not, the scope MUST be stored as "not stated", MUST be left out of the
  searched text, and MUST NOT be guessed.

**Adding filings on the local page** (added after the plan review)

- **FR-067**: Operations MUST be able to upload one or more PDFs on the local page, press Process, and see the
  progress and the result for each file: succeeded, skipped, failed or needs review, with the reason.
- **FR-068**: The page MUST save uploaded files to the intake folder and start the same workflow as the command.
  There MUST NOT be a second pipeline, and the command MUST keep working.
- **FR-069**: The page MUST accept only files whose content is a PDF and whose size is within the limit set in the
  plan. Any other file MUST NOT be saved, MUST show as failed with the reason, and MUST be recorded.
- **FR-070**: The page MUST clean each file name before saving, MUST record the original name, and MUST NOT overwrite
  an existing file.
- **FR-071**: The local page MUST have three areas: Add filings, Search, and Status and flags. The
  optional area in FR-053 MAY join them. The page MUST be clean and
  consistent, and use plain wording. Status MUST NOT be shown by colour
  alone.
- **FR-072**: Only one run MUST be in progress at a time, whether it was started on the page or by the command.

**Confirming a company** (added after the check on the 10 filings)

- **FR-073**: When a filing needs review because Folio did not find its company, a person MUST be able to confirm the
  name with one command, after checking the filing.
  - The person MUST give the name, their own name, and the physical PDF page where the company's name is printed.
  - Folio MUST check that the name is printed on that page. If it is not, or if the page has no text, Folio MUST refuse
    with the reason, and the filing still needs review.
  - Folio MUST record the company's name as printed, who confirmed it, when, and the page. A later confirmation MUST NOT
    erase an earlier one.
  - The name MUST be shown as "Confirmed by a person", apart from what Folio found.
  - A confirmation MUST apply only to the file with that content. It MUST NOT change the rule for finding a company, and
    MUST NOT replace a company that Folio found.
  - After that, the filing MUST continue through the normal workflow, with every other check. Without a confirmation,
    nothing from the filing MUST be uploaded, in an experiment or for analysts.

### Key Entities

- **Filing**: a company's PDF. Has a file ID based on its content, file name, company, period, filing date (or
  "not stated"), type and status.
- **Passage record**: original text, added labels kept separately, source pages, its filing and its settings
  version.
- **Table**: title, row and column headings, the unit of each row or column, scope, periods, footnotes and all pages it covers. May be flagged.
- **Flag**: a page, a reason and the filing or table it concerns.
- **Filing run**: one attempt to process a file, with its settings version, start time, result and any failure
  reason.
- **Upload**: the numbers of passage records sent and confirmed for a filing.
- **Search**: time, question typed and record IDs returned. Kept in the search history, not in the logs.
- **Setup**: the parsing, chunking and labelling choices under one settings version, with its scores and
  approval.
- **Golden question**: one of 30 supplied questions. 25 are answerable and 5 are not.
- **Company confirmation**: the company's name that a person confirmed for one file, with the page, the person and the
  time.
- **AI model entry**: a model's purpose, where it runs and what data it receives.

## Success Criteria *(mandatory)*

### Measurable Outcomes

**Evidence quality**

- **SC-001**: In every experiment, all 30 golden questions are scored the same way: 25 for Hit Rate@3,
  completeness and source accuracy, and 5 reviewed by hand.
- **SC-002**: The chosen setup has complete evidence in the top three passages for at least 18 of the 25
  answerable questions. This is the project's own target, not a client pass mark. If it is missed, the
  evaluation report explains why.
- **SC-003**: Hit Rate@3 and source accuracy are reported for every experiment. No target is set for them.
- **SC-004**: The evaluation report shows results with and without added labels.

**Reliable processing**

- **SC-005**: A second run of an unchanged file with the same settings version adds zero passage records.
- **SC-006**: After a forced failure and a retry, the filing is complete with zero duplicates.
- **SC-007**: For every succeeded filing, passage records sent equal passage records confirmed.
- **SC-008**: A filing from outside the 10 is processed, or sent to review with a clear reason.

**Trust and traceability**

- **SC-009**: One result, chosen at random, can be traced to its page and settings version.
- **SC-010**: An analyst can reopen an earlier search and see its question and results, as long as the filings
  have not since been processed with new settings.
- **SC-011**: A search of the repository and logs finds no key, supplied PDF or question file.
- **SC-012**: Every AI model in use appears in the model list.
- **SC-013**: All ten tests listed under FR-058 pass.

**Units, scope and uploads**

- **SC-014**: In a test table with several units, every figure shows its own unit and the table is not flagged for its
  units. In a test table with a real conflict, it is flagged.
- **SC-015**: For two test statements that differ only in scope, each passage has the correct scope in its searched
  label. With no scope stated, the searched label has none.
- **SC-016**: The same file added on the page and by the command gives the same result, and the second run adds zero
  passage records.
- **SC-017**: In tests, no upload overwrites an existing file, and no file that is not a PDF or is over the size limit
  is saved.

**Confirming a company**

- **SC-018**: In tests, a filing without a company adds zero passage records until a person confirms a name that is on
  the page given. After that it succeeds, and every result from it says "Confirmed by a person".

**Measures**: Hit Rate@3 asks whether at least one relevant passage is in the top three. Completeness asks
whether the three together hold every value, period, unit and context needed. Source accuracy asks whether the
company, file name and physical page are correct.

## Assumptions

**Scope**

- The pilot covers the 10 supplied Phase 1 PDFs, including text and tables, and PDFs that Operations adds later.
- Not in the pilot: chatbot, generated answers, hybrid search, reranking, images, comparing embedding models,
  separate user roles, logins, hosting on a server, budget alerts, and recording a review decision other than the
  company's name (FR-073).
- Staff cannot remove a filing themselves in the pilot. They ask Engineering to remove it.
- Reading scanned pages, other languages and production integrations need approval first.

**Dependencies**

- The 10 PDFs and the 30 golden questions are supplied by the client and kept outside the repository.
- Pinecone is the only service to which the constitution currently allows Folio to send filing text. Another
  service needs a constitution change first.
- We assume the golden answers are correct. If one is wrong, a good result is scored as a miss.
- We assume the service allowance covers all planned experiments. If not, we run fewer experiments and
  say so, but never fewer than FR-027 to FR-029 require.
- We assume the supplied filings are published documents with no confidential content. If not, they must not be
  sent to an outside service.

**Known limits**

- After an upload stops halfway, its stored passages stay searchable until the retry. The file shows as failed
  and its results carry a warning.
- After a filing is processed with new settings, an earlier search may not show the same results.
- After a failed update with new settings, an analyst may see the same passage twice until the retry.
- The local page has no login. Anyone who can use this computer can add filings and search.
- Folio cannot check who a person is, so the name of the person who confirms a company is as they typed it.
- Folio checks that a confirmed name is on the page, not that it is the right company. A customer's name can be on the
  page too. That judgement is the person's.
- Names and other personal details in typed questions are not detected. Filing text is not masked, because the
  source never changes.

**Interpretation**

- "Zero records added" refers to passage records. The second run itself is still recorded as a run.
