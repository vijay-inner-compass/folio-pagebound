# Tasks: Folio, searchable evidence from company filings

**Input**: Design documents from `specs/001-folio/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Status**: Draft for Vijay's review. No code until he says "go ahead". One go-ahead covers one phase, unless he says
it covers more.

**Tests**: Required by rule XI and FR-058. All run offline with made-up filings.

**Organization**: Tasks are grouped by user story. The order follows Vijay's request: the command workflow, then the
page with upload, search and status. Required work is in Phases 1 to 9. Optional work is in
Phase 10. Phase 11 is the deletion after the assessment.

## Format: `- [ ] ID [P?] [Story?] Description` and a mark

- **[P]**: can run at the same time as its neighbours. Different files, and nothing unfinished that it needs.
- **[US1]** to **[US6]**: the user story in the spec.
- IDs follow the order of work, except T089 to T093. They were added later, so that no other ID changes. T090 and T091
  come after T029. T092 and T089 come before T065.
- The mark at the end says who does it, how long it takes and, for Vijay, which day.

| Mark | Meaning |
|---|---|
| **Hand** | Vijay does it himself. The time is his |
| **Reused** | The AI assistant adapts code from the reference project. The code must meet this spec and has its own tests here |
| **New** | The AI assistant writes it for this project |

**How the times were estimated**

- **Hand**: a count times a rate, such as 25 questions at about 3.5 minutes each. These are guesses until the first
  few are done.
- **AI**: **the minimum**. It is the assistant's own time to write the code and run its tests once, rounded up to a
  whole minute. It does not include fixing problems or waiting for a go-ahead, so the real time will be longer.
- **Computer**: installing, parsing and embedding. **Not estimated**, because nothing has been measured on this
  computer. T013, T030, T065 and T066 measure it.

## Rules for every task

- **Versions**: Python 3.12, `docling==2.159.2`, `pdfplumber==0.11.10`, `pinecone==11.1.0`, `streamlit==1.69.0`.
- **REF** means `C:\GitHub\Project-folio\Reference`. Only `src`, `tests` and `config` may be read. Copy no real
  figures from its tests and no settings tuned on the 30 questions.
- **Live commands are Vijay's.** He sets the key in his own terminal and runs anything that calls Pinecone or opens
  questions or evidence. The assistant never sees the key.
- **The assistant must not open** `data/golden/`, `data/questions/`, `data/evidence/`, `data/experiments/` or
  `data/live/`, or run a script that does.
- **No search or scoring of real filings until all 25 answerable questions are marked** (T061), so that results cannot
  influence the evidence. Uploads may run before any evidence is marked, because an upload shows no results (decided by Vijay on
  2027-01-02). Offline tests are not affected.
- Write each test first and see it fail. Commit only when Vijay asks.

**Code and documentation** (added by Vijay on 2027-01-01)

- Every file starts with a short description: what it does, and which requirements it covers.
- Every function and class has a docstring in plain English: what it does, what it takes and returns, and what happens
  when something is missing or wrong.
- Comments explain why, not what. Always explain the reason behind a rule, a limit or a pattern.
- Every test says which mistake it catches.
- Settings files have a short guide in `Docs/`, because JSON cannot hold comments.
- Update the documentation in the same step as the code.
- Code adapted from the reference project says "Adapted from the reference project", and what changed.
- Do not name any AI tool in code, comments, tests or commit messages.
- A test fails if a file, function or class has no docstring: `tests/test_documentation.py`.

**Folders that Git ignores**

| Folder | Holds | May the assistant read it? |
|---|---|---|
| `data/filings/` | The 10 supplied PDFs | Yes |
| `data/expected/` | Vijay's expected values and heading levels for the parser pages | Yes |
| `artifacts/` | Parsed pages, samples and page images of the 10 supplied filings only. Nothing from any other filing | Yes |
| `data/intake/`, `data/live/` | Waiting filings, records, saved originals, parsed pages of later filings, search history | No |
| `data/golden/`, `data/questions/`, `data/evidence/`, `data/experiments/` | Questions, evidence, full scoring output | No |

## Shortest path to a working demo

The demo must show four things (FR-052). This is the least work that shows all four:

| Step | Tasks | What works at the end |
|---|---|---|
| 1. Base | T001-T006, T008-T012, T014-T022 | One filing can be read, checked, cut, labelled and stored |
| 2. Command workflow | T024-T030, T032-T034 | **Operations adds a PDF and runs it twice. Engineering recovers a failed run** |
| 3. Search | T036, T041-T045 | **An analyst traces a figure to its page** |
| 4. Trace | T047-T049 | **A reviewer investigates a misleading match** |

**Time**: at least 52 min of AI work and 15 minutes by hand, plus reviews, installing and processing.

- Steps 3 and 4 search real filings, so they also wait for T061.
- It uses even-sized chunks with labels, because that method does not need the heading rule.
- It is a **rehearsal, not the final demo**. Until Vijay approves a setup, records go to a namespace called `trial`,
  and the page says "Not approved yet. Do not rely on these results" (FR-049).
- The final demo needs the experiments, the approval and the live setup as well: T052-T073.
- Upload on the page (T037-T040) is required for submission, but the rehearsal can use the command.

---

## Phase 1: Setup

**Purpose**: a project that installs, and folders that are safe to use.

- [X] T001 Create the folders in the plan, `pyproject.toml` with the four exact versions above plus pytest, and the `folio` command entry point. Write the full list of installed versions to `requirements.lock`. **New · AI 1 min**
- [X] T002 Check that `.gitignore` covers `data/` and `artifacts/`, and add deny rules to `.claude/settings.json` for `data/intake/`, `data/live/`, `data/experiments/` and `.env`. Approved by Vijay on 2027-01-01. Do this before the folders hold anything. **New · AI 1 min**
- [X] T003 [P] Create `src/folio/paths.py` with every folder in one place. **Reused (REF `paths.py`) · AI 1 min**
- [X] T004 [P] Create `tests/conftest.py`: a stand-in for Pinecone, made-up filings and pages, and a block on all internet access except this computer (FR-058). **Reused (ideas from REF `tests/test_pipeline.py`) · AI 2 min**
- [X] T005 Install the packages, download the Docling models once, and confirm that Docling then works with the internet off. Record each model's name in `research.md` (FR-046). **New · AI 1 min, plus computer**
- [x] T006 After T002, put the 10 PDFs in `data/filings/`, the golden dataset in `data/golden/` and the question files in `data/questions/`. None of these folders exists yet. Then set `PINECONE_API_KEY` in your own terminal, never in a file in the repository (FR-041, FR-042). **Hand · 1 Jan · 10 min**

**Checkpoint**: `pytest` starts, and nothing private can be committed.

---

## Phase 2: Foundation

**Purpose**: everything that both the workflow and the experiments need. Blocks all stories.

**Vijay's page work, which can start at once**

- [X] T007 [P] Write the expected values for Medallion 28, Incyte 42-43, Armadale 23-24 and Weis 4, and the expected heading levels for Medallion 28-29 and Armadale 32-33, in `data/expected/expected.toml`, a form that is already made. Do this before seeing any parser output. 4 tables at 5 min and 2 heading sets at 5 min. **Hand · 1 Jan · 30 min**

**Settings and records**

- [X] T008 [P] Create `config/settings.json` and `src/folio/settings.py`: for each filing type, its recognition rules, default parser, fallback parser, chunking and labels (FR-059). Implement `data-model.md` `Setup.settings version`, which changes when a rule or its code changes but not when an approval or the token limit changes, and `Setup.approved by and date`. Define E1 to E4 in `config/experiments.json`, each with its own settings version. Test in `tests/test_settings.py`: a changed rule gives a new version; an approval or a new token limit does not. Use the sizes in the plan, not those in REF. **New · AI 2 min**
- [X] T009 Create `src/folio/records/store.py` in SQLite, with every table in `data-model.md` Records: `Filing run`, `Refused upload`, `Model call`, `Upload`, `Removal` and `Saved embedding`. Add `Filing.file names`, `Filing.status`, `Filing.active settings version` and `Flag.reason`. Keep state by file ID, settings version and namespace, and allow only the status changes listed (FR-034 to FR-036, FR-040). Test in `tests/test_records.py`, including that no record holds a key or full filing text (FR-039). **Reused (REF `pipeline.py` Ledger) · AI 2 min**

**Reading pages**

- [X] T010 [P] Create `src/folio/parsing/page_text.py`: the file ID from content (`data-model.md` `Filing.file ID`), and each page's text by pdfplumber. REF uses a different library here, so change it. Test in `tests/test_page_text.py` that a renamed file keeps its ID and that page numbers are the physical ones. **Reused (REF `pdf_text.py`) · AI 1 min**
- [X] T011 [P] Create `src/folio/parsing/readers.py`: Docling with OCR off, and pdfplumber. Save each page when it is done, so that a stopped run continues. The caller says where: only the 10 supplied filings may be saved in `artifacts/parsed/`, and every other filing in `data/live/`. Record each call to Docling's two models as a `data-model.md` `Model call`, with tokens "not applicable", in the record file that the caller names (FR-035). Test both in `tests/test_readers.py`. **Reused (REF `parse_pages.py`) · AI 2 min**
- [X] T012 Create `src/folio/parsing/tables.py`: turn both parsers' output into the fields of `data-model.md` Table, in page order. Keep brackets and signs as printed (`Table.Values`) and link footnotes to their table. Test in `tests/test_tables.py`. **Reused (REF `blocks.py`) · AI 2 min**
- [x] T013 Parse the 10 supplied filings with both parsers into `artifacts/parsed/` with `src/folio/evaluation/parse_filings.py`, in the background. Record the time for each filing, and the model calls in `artifacts/development.sqlite`, not in `data/live/`, which the assistant must not open. This can run overnight on 1 January. **New · AI 1 min, plus computer**

**Doubt, units and scope**

- [X] T014 [P] Write `tests/test_wrong_year.py` (a year stays with its figure; missing headings are flagged) and `tests/test_minus_sign.py` (made-up (1,234) keeps its brackets; 1,234 without brackets is not accepted). Four of the ten FR-058 tests. **New · AI 1 min**
- [X] T015 Create `src/folio/parsing/doubt.py` with the checks in plan section 2 and the fixed reasons in `data-model.md` `Flag.reason` (FR-011, FR-012). Compare with the pdfplumber page text, including brackets and minus signs. Test every check in `tests/test_doubt.py`, with one table that is flagged and one that is not: two amounts in a cell, a heading that mixes years or amounts, a missing number, and a missing heading or period. **Reused (REF `quality.py`) · AI 2 min**
- [X] T016 Create `src/folio/parsing/continued.py`: join two parts only on the next page, with the same number of columns, and a repeated title or a "continued" mark. Otherwise flag. REF joins without a title or mark, so that rule must change. Test in `tests/test_continued.py` (FR-010). **Reused (REF `continuation.py`) · AI 1 min**
- [X] T017 Create `src/folio/labels/units.py` with the unit rules in plan section 4, for `Table.main unit` and the unit of each row or column. Test in `tests/test_units.py`: thousands, % and per-share together are not flagged; two units for one figure are flagged; an unclear unit is "not stated" (FR-065, SC-014). **New · AI 2 min**
- [X] T018 Create `src/folio/labels/facts.py`: company, filing year, filing date, currency and scope as found. If no company is found, report that, so that the filing goes to review. Any other missing item is "not stated" (`data-model.md` `Filing.company`, `Filing.filing year`, `Filing.filing date`, `Passage.units, scope`). Keep the periods of a table as a separate fact, taken only from its own headings or title (`Passage.filing year, periods`). Never use the filing year in their place. Test in `tests/test_periods.py`: a 2021 table inside a 2022 filing is labelled 2021, and a table with no period is flagged. Test in `tests/test_scope.py`: two statements that differ only in scope, and one with no scope (FR-016, FR-066, SC-015). **Reused (REF `enrich.py`) · AI 1 min**

**Passages and storage**

- [X] T019 Create `src/folio/parsing/assemble.py`: run the default parser, test each table, use the fallback where needed, and record the parser used and both readings (`Table.parser used`). The flag stays. Follow plan Q6 for the reading that analysts see (FR-060). Until T053 is written, every heading level is "unclear". Test in `tests/test_fallback.py`. **Reused (REF `document.py`, in part) · AI 2 min**
- [X] T020 Create `src/folio/chunking/tokens.py` and `src/folio/chunking/even.py`: 512 tokens, 64 overlap, with a cautious token estimate. Test in `tests/test_even.py`. **Reused (REF `tokens.py`, `chunk.py`) · AI 1 min**
- [X] T021 Create `src/folio/labels/passages.py`: build each passage with every field in `data-model.md` Passage. Keep `Passage.original text` untouched, `Passage.added text` separate and marked as added, and `Passage.embedded text` saved. Label a table with its own periods, and text with "Filing year". Set `Passage.record ID`, `Passage.kind`, `Passage.pages` and `Passage.contains a figure` (FR-007 to FR-010, FR-018). Test in `tests/test_passages.py`. **Reused (REF `enrich.py`, `experiments.py`) · AI 2 min**
- [X] T022 Create `src/folio/storage/embed.py` and `src/folio/storage/index.py`: saved embeddings, batches, the token limit for each run, an error instead of cut text, retry when Pinecone is busy, upload, and confirmation by record ID. Use index `folio-pagebound`. Record each call (FR-026, FR-035, FR-048). Test in `tests/test_storage.py`. **Reused (REF `store.py`, written for Pinecone 11.1.0) · AI 2 min**
- [x] T023 Review Phases 1 and 2: read the test results and skim the doubt and unit rules in `src/folio/`. Give the go-ahead for Phases 3, 4 and 8, so that the work is ready for the morning. **Hand · 1 Jan · 10 min**

**Checkpoint**: one made-up filing goes from PDF to confirmed records in the stand-in.

---

## Phase 3: User Story 2, by command - Add a new filing (Priority: P2)

**Goal**: Operations puts a PDF in the intake folder and runs one command.

**Independent test**: run the command on a made-up readable filing, a damaged one, a scanned one and one of unknown
type. Each shows the correct result and reason.

- [x] T024 [P] [US2] Write `tests/test_intake.py`: damaged, password-protected, mostly scanned, partly scanned (processed, blank pages flagged), unknown type, not in English, and no company found (needs review with the reason, and nothing uploaded) (FR-002 to FR-004). **Reused (ideas from REF `tests/test_rules.py`) · AI 1 min**
- [x] T025 [P] [US2] Write `tests/test_workflow.py`: every file ends as succeeded, skipped, failed or needs review; one bad file does not stop the others; success needs sent equal to confirmed (FR-005, FR-026, SC-007). **Reused (ideas from REF `tests/test_pipeline.py`) · AI 1 min**
- [x] T026 [US2] Create `src/folio/intake/check.py` and `src/folio/intake/sort.py`, and write the recognition rules by document form in `config/settings.json` (`data-model.md` `Filing.type`). REF sorts by other classes and its evidence is blocked, so write these rules new from the 10 filings. **New · AI 2 min**
- [x] T027 [US2] Create `src/folio/messages.py`: plain messages for no service, a refused key and a reached limit, each with a next step and never the key. Also write here, once for the command and the page, the wording of the 8 steps, progress, failures, reviews and skipped files, as in "Step messages" in `contracts/operations-workflow.md`. It takes run records and returns the lines to show. Every reason comes from Folio's own fixed wording, never from a library's error text, which can repeat a key or filing text. Test in `tests/test_messages.py` (FR-005, FR-039, FR-041, FR-063). **New · AI 1 min**
- [x] T028 [US2] Create `src/folio/workflow.py` with the 8 steps in plan section 1. Record the current step, the times and the flags. For each step, save its number, name, main counts, progress and result in the run records: add this record to `src/folio/records/store.py` and to Records in `data-model.md`. Update progress after each page or batch. Keep library messages from Docling and Pinecone off the screen, and save them in `data/live/logs/library.log` as the contract's "Library messages" says. Test in `tests/test_library_log.py`: a library message that holds a made-up key and made-up filing text does not reach the screen, and the log holds neither. Send a filing with no company to review before anything is embedded. Keep parsed pages and originals of filings in `data/live/`; reuse `artifacts/parsed/` only to read the 10 supplied filings. Save records to `trial` until a setup is approved, then to `live` (FR-034, FR-039, FR-041, FR-049). **Reused (REF `pipeline.py`) · AI 2 min**
- [x] T029 [US2] Create `src/folio/cli.py` with `folio run`, `folio status`, `folio flags` and `folio records`, worded as in `contracts/operations-workflow.md`. `folio run` shows each step and its progress while it works, read from the run records and worded by `src/folio/messages.py`. Test in `tests/test_run_messages.py`: a normal run shows all 8 steps in order, and a failed run shows the step where it stopped, the reason and what to do next, and does not show a made-up key that the error contains (FR-001, FR-005, FR-038, FR-039, FR-041). **Reused (REF `cli.py`) · AI 1 min**
- [x] T090 [US2] Write `tests/test_confirm.py` with made-up filings (FR-073, SC-018), and see it fail. FR-073 is approved, but the code waits for T023 and the go-ahead for Phase 3. **New · AI 1 min**
  - Positive: a name on the page is recorded as printed, with the page, person and time; the next run then succeeds with sent equal to confirmed; results, trace and status say "Confirmed by a person"; it still holds under a new file name and with a new settings version; a corrected confirmation counts and the earlier one is kept.
  - Negative: without a confirmation, nothing is embedded or uploaded, by `folio run` or `folio experiment`; each "Refused" line of "Confirming a company" in `contracts/operations-workflow.md` is refused, records nothing and leaves the status unchanged; part of a longer word is not the name; another file with the same company still needs review; `find_company` gives the same result before and after; a confirmation does not hide another reason for review; a different company found later sends the filing to review again; after a removal the confirmation no longer counts; and the person's name is in no embedded text and no log.
- [x] T091 [US2] After T028, T029 and T090, add the `Company confirmation` record of `data-model.md` Records to `src/folio/records/store.py`, create `src/folio/intake/confirm.py` with the page check in plan section 4, and add `folio confirm` to `src/folio/cli.py`, with its messages in `src/folio/messages.py`. Use the confirmed name in `src/folio/workflow.py` only when `find_company` finds none, and store `Passage.company source`, which is not embedded. Do not change the rule in `src/folio/labels/facts.py`. Add the two limits of FR-073 to `Docs/known-weaknesses.md` (FR-073). **New · AI 2 min**
- [ ] T030 [US2] Copy one supplied filing from `data/filings/` to `data/intake/` and run it for real with `folio run`, and send one test input to confirm the 2,048-token limit. Share the messages, time and token count, not the key. Record them in `research.md`. **Hand · 2 Jan · 5 min**

**Checkpoint**: quickstart check 2 passes with a real filing.

---

## Phase 4: User Story 3 - Rerun and retry safely (Priority: P3)

**Goal**: running again never creates duplicates, and a failed file can be retried.

**Independent test**: run a file twice and compare the counts. Stop an upload halfway, retry, and compare again.

- [X] T031 [P] [US3] Write `tests/test_settings_change.py`: new records replace the old ones only after all are confirmed, and a failure partway leaves the old ones in place (FR-055). **Reused (ideas from REF `tests/test_pipeline.py`) · AI 1 min**
- [X] T032 [P] [US3] Write `tests/test_duplicates.py` (a new file adds records; a second run, or a new name, adds zero) and `tests/test_half_upload.py` (before the retry the file shows failed and its results carry a warning; the retry confirms all records). Four of the ten FR-058 tests (FR-023 to FR-025, SC-005, SC-006). **Reused (ideas from REF `tests/test_pipeline.py`) · AI 1 min**
- [X] T033 [US3] Add skip, retry, replacement after confirmation, and a practice stop partway through an upload to `src/folio/workflow.py` and `src/folio/cli.py`. The practice stop is for Engineering and the demo. **Reused (REF `pipeline.py`, `store.py`) · AI 1 min**
- [X] T034 [US3] Create `src/folio/records/lock.py`: one run at a time, from the page or the command. `folio experiment` uses the same lock. A run that stopped unexpectedly shows as failed and does not block the next one. Test in `tests/test_one_run.py` (FR-072). **New · AI 1 min**
- [X] T035 [US3] Do quickstart checks 2, 3 and 9 with a real filing. Stop an upload halfway and retry it, without searching. The search part of check 4 is in T046. Then review Phases 3 and 4 in `src/folio/workflow.py` and give the go-ahead for the page. **Hand · 2 Jan · 10 min**

**Checkpoint**: the command workflow works. **The page must not start before this.**

**Accepted by Vijay on 2027-01-02**: Phases 3 and 4. In T035 the practice stop, the retry and the reuse of embeddings all worked.

---

## Phase 5: User Story 2, on the page - Upload filings (Priority: P2)

**Goal**: Operations uploads PDFs and sees the progress and the result.

**Independent test**: upload two PDFs and press Process, then run `folio run`. Both are skipped and nothing is added.

- [X] T036 [US2] Create the page in `src/folio/page/app.py` with the three areas, and `.streamlit/config.toml` for this computer only with usage reporting off. Add `folio page` to `src/folio/cli.py`. Keep Streamlit's own upload limit above 50 MB, so that Folio itself refuses a file over 50 MB and records it (FR-069). Put the plan's "Page design" colours in the theme settings, with as little custom CSS as possible. Create `src/folio/page/status_label.py`, the only place that draws a status, a warning or a flag. Test in `tests/test_status_label.py` that **the status word always appears with its colour**, for all five pairs, and that no other page file uses the status colours (FR-044, FR-071). **Reused (REF `viewer.py` layout) · AI 2 min**
- [X] T037 [P] [US2] Write `tests/test_upload.py`: not a PDF, over 50 MB (refused and recorded by Folio, not by Streamlit), unsafe names, a name already used, half-saved files, and a second start during a run (FR-069, FR-070, FR-072, SC-017). Also check that the page and the command give the same result (SC-016). **Reused (ideas from REF `tests/test_viewer.py`) · AI 1 min**
- [X] T038 [US2] Create `src/folio/intake/upload.py`: check content and size, clean the name, never overwrite, give the final name only when fully saved, and record the original name and every `Refused upload` (`data-model.md` `Filing.file names`). REF refuses a used name, so change it to add a number. **Reused (REF `viewer_data.py`) · AI 1 min**
- [X] T039 [US2] Create `src/folio/page/run_process.py`: start `folio run` as a separate process that continues when the page closes, and read the steps and progress from the run records, the same ones that the command reads. Do not show or save the screen output of that process, because the records already hold every message. If the process cannot start, say so on the page with a next step. REF keeps its output in the page, so this part is new (FR-039, FR-067, FR-068). **New · AI 1 min**
- [X] T040 [US2] Build the Add filings area in `src/folio/page/add_filings.py`, with the wording in `contracts/operations-workflow.md`. Show the same step, progress, failure and skipped messages as the command, from `src/folio/messages.py`, and write no second wording here. Add to `tests/test_run_messages.py`: for the same run records, the page shows the same messages as the command (SC-016). Follow the plan's "Page design": one main button, status by `src/folio/page/status_label.py`, and a helpful message when there are no files yet and while a file is processing. **New · AI 1 min**

**Checkpoint**: quickstart checks 15 to 17 pass offline.

---

## Phase 6: User Story 1 - Find evidence and check it on the page (Priority: P1)

**Goal**: an analyst searches and opens the exact page.

**Independent test**: with one filing stored, search for a known figure. Its company, period, unit and headings show,
and the named page holds the same figure.

- [X] T041 [P] [US1] Write `tests/test_wrong_page.py`: the named page contains the figure, and a page without it is not accepted. The last two of the ten FR-058 tests (SC-013). **New · AI 1 min**
- [X] T042 [P] [US1] Write `tests/test_search.py` for every line of `contracts/search-result.md`: three results, the notice, "not stated", "Confirmed by a person" shown only for a confirmed company, the cut-short message, flags, the incomplete-upload warning, and two filings for the same year (FR-014 to FR-020, FR-025). **New · AI 1 min**
- [X] T043 [US1] Create `src/folio/search/search.py`: embed the question, fetch the three closest, and look up text, flags and warnings on this computer at that moment. No filters. **Reused (REF `pipeline.py` search) · AI 1 min**
- [X] T044 [US1] Create `src/folio/search/history.py`: save and reopen searches in a separate file in `data/live/`, with the fields in `data-model.md` Search. Test in `tests/test_history.py` (FR-021, FR-022, SC-010). **New · AI 1 min**
- [X] T045 [US1] Build the Search area in `src/folio/page/search.py`: results, the original page shown beside each one, and earlier searches. Create `Docs/known-weaknesses.md` from the known limits in the spec and show it, and "Not approved yet" until a setup is approved (FR-013, FR-049, FR-050). Follow the plan's "Page design": one card for each result, flags above the passage, everything FR-015 requires visible without a click, labels and trace in a section that opens on click, numbers right-aligned, and signs and brackets as in the filing. Test the card in `tests/test_search_page.py`. **Reused (REF `viewer.py`, `viewer_data.py` page image) · AI 2 min**
- [ ] T046 [US1] After T061 is finished, and between experiment uploads because only one run is allowed, search for a figure, check it on its page, and reopen the search: quickstart checks 6 and 8. Stop an upload halfway and search, to see the warning, then retry: check 4. Note any problem in `Docs/known-weaknesses.md`. **Hand · 2 Jan · 5 min**

**Checkpoint**: an analyst can trace a figure to its page.

---

## Phase 7: User Story 5 - Trace a result and see status and flags (Priority: P5)

**Goal**: a reviewer follows any result to its source and sees every doubtful table.

**Independent test**: trace one result chosen at random, then find the page and reason for each flag.

- [X] T047 [P] [US5] Write `tests/test_trace.py`: a trace shows original text, added labels marked as added, pages, parser and settings version, and nothing can be changed. For a confirmed company it also shows the person, time and page (FR-037, FR-054, FR-073, SC-009). **Reused (ideas from REF `tests/test_viewer.py`) · AI 1 min**
- [X] T048 [US5] Create `src/folio/search/trace.py`. **Reused (REF `pipeline.py` trace) · AI 1 min**
- [X] T049 [US5] Build the Status and flags area in `src/folio/page/status.py`: runs, failures, flags, a flagged item beside its original page with both readings, the trace, and the details of a confirmed company or the command that confirms one (FR-011, FR-038, FR-071, FR-073). Follow the plan's "Page design", with status by `src/folio/page/status_label.py` and a message when there is nothing to show yet. Test in `tests/test_status_page.py` that every status, warning and flag shows its word. **Reused (REF `viewer.py`) · AI 2 min**
- [X] T050 [US5] Add `folio remove` for Engineering to `src/folio/cli.py`: delete a filing's records and record the `Removal` in `data-model.md` Records. It asks who requested it. It ends a `Company confirmation` but keeps its record. Needed for the deletion after assessment. Test in `tests/test_remove.py` (FR-040, FR-057). **New · AI 1 min**
- [ ] T051 [US5] After T061 is finished, review Phases 5 to 7 by using the page from `folio page`, and trace one result chosen at random. **Hand · 2 Jan · 10 min**

**Checkpoint**: the rehearsal demo works from start to finish.

---

## Phase 8: User Story 4 - Choose methods from fair comparisons (Priority: P4)

**Goal**: choose the parser and the default setup from fair scores.

**Independent test**: each choice can be explained from scores made with the same filings, questions, settings and
scoring rules.

**This phase needs Phase 2, not the page.** Vijay can mark evidence and write the heading rule while the assistant
builds Phases 3 to 7.

**Parsers and headings**

- [X] T052 [P] [US4] Write `tests/test_headings.py` with made-up headings: main, sub and unclear, each with its basis of numbering, position or font (`data-model.md` `Passage.heading level`). Add an empty function for Vijay to fill in `src/folio/parsing/headings.py`. **New · AI 1 min**
- [ ] T053 [US4] The heading rule in `src/folio/parsing/headings.py`, checked against the expected levels for Medallion 28-29 and Armadale 32-33. **Written by the assistant, by Vijay's decision of 2027-01-02. All 12 expected levels pass.** Still open: Vijay reviews it and explains how it works in his own words in a new `Docs/parsing-and-chunking-report.md`. The README then says so (T080). **Hand · 2 Jan · 45 min**
- [X] T054 [US4] Create `src/folio/evaluation/parsers.py`: compare both parsers with Vijay's expected values on the plan's pages, for reading order, headings, tables, continuing tables and footnotes (FR-027). Save page images in `artifacts/`. Propose a different page to test each fix (FR-061). Test in `tests/test_parser_check.py`, with made-up pages, that a wrong value, a lost sign and a wrong order are all reported. Run the heading part again after T053. **Reused (REF `parser_check.py`) · AI 2 min**
- [X] T055 [US4] Choose the two parsing failures to show, approve the test pages for their fixes, and confirm the default parser. Record it in `Docs/parsing-and-chunking-report.md`. **Hand · 2 Jan · 10 min**
- [X] T056 [US4] Fix the two failures in `src/folio/parsing/` and test each fix on its approved page. Add an offline test with made-up figures in `tests/test_parsing_fixes.py`. **New · AI 2 min**
  - Result on 2027-01-02: the fix for merged rows is kept. The fix for shaded tables failed, and was undone. See `Docs/parsing-and-chunking-report.md`.

**Chunking**

- [X] T057 [P] [US4] Write `tests/test_structure.py`: split tables repeat headings, periods and units; footnotes stay with their rows; small pieces join only under the same main heading; nothing joins across an unclear level; long paragraphs split between sentences; and no text is lost. **Reused (ideas from REF `tests/test_chunks.py`) · AI 1 min**
- [X] T058 [US4] Create `src/folio/chunking/structure.py` and `src/folio/chunking/split.py` as in plan section 3 (`data-model.md` `Passage.section path`, `Passage.part number`, `Passage.table ID`, `Passage.has_footnotes`, `Passage.footnote page`). **Reused (REF `chunk.py`) · AI 2 min**
- [X] T059 [US4] Create `src/folio/chunking/parent_child.py` with `data-model.md` Sub-section and `Passage.parent ID`, and show the sub-section in search. Test in `tests/test_parent_child.py` (FR-028). **Reused (REF `chunk.py`) · AI 1 min**

**Evidence and scoring**

- [X] T060 [P] [US4] Create `src/folio/evaluation/evidence.py`: a simple form for the marked evidence, with a made-up example in `tests/fixtures/evidence_example.toml`. The form is TOML, not JSON, because exact text with quotes and several lines can be pasted without changes, and a check that the marked text is on the named page. It prints only question IDs and the names of missing fields. Test in `tests/test_evidence.py`: text on the wrong page, a lost bracket and a missing field are reported, and no evidence text is printed. **Build this first in Phase 8**, because T061 needs the form. **Reused (REF `evidence.py`) · AI 1 min**
- [X] T093 [P] [US4] Add `python -m folio.evaluation.evidence prefill` to `src/folio/evaluation/evidence.py`. It adds each question of the golden dataset to the form with its ID, file and page, and suggests lines from that page, or says "look by hand". Every suggestion stays `checked = false` until Vijay changes it, and an unchecked question counts as not marked. Only Vijay runs it. Test with a made-up CSV in `tests/test_evidence.py`. Added on 2027-01-02 to save typing in T061. **New · AI 1 min**
  - Improved on 2027-01-02 at Vijay's request: only the 25 rows with `answerable` = true, and suggestions for values, period, unit and scope from the printed page text only (`src/folio/evaluation/fields.py`, tested in `tests/test_fields.py`). What is not clear stays blank and says "look by hand".
- [ ] T061 [US4] **Start tonight, after T060.** Check the golden dataset against the filings, and mark the evidence for the 25 answerable questions in `data/evidence/`: exact text, pages, period, the figure's own unit and any stated scope. Record any golden answer in doubt. **Mark the five quick-check questions first**, and record which filings they use (FR-030). 25 at about 3.5 min: about 20 tonight, and the rest on 2 January while the uploads run. All 25 must be marked before any search or scoring (FR-030, FR-056). **Hand · 1 Jan · 70 min, 2 Jan · 20 min**
- [X] T062 [P] [US4] Write `tests/test_scoring.py` with made-up questions for every rule in `contracts/scoring-rules.md`, including wrong scope, a figure's own unit, and brackets. **New · AI 1 min**
- [X] T063 [US4] Create `src/folio/evaluation/score.py`: hit, completeness, source accuracy, misleading matches, and the child-only score (`data-model.md` Golden question and score). REF scores by other rules, so follow the contract. **Reused (REF `score.py`) · AI 1 min**
- [X] T064 [US4] Create `src/folio/evaluation/experiments.py` and add two separate commands to `src/folio/cli.py`. `folio experiment` only uploads, from the setups in `config/experiments.json` and with the lock from T034: a namespace for each experiment, runs that continue, and chunk counts, sizes, time and tokens. `folio experiment --samples` saves the passages for T089 on this computer and sends nothing. It picks them by a fixed rule, not by the questions, shows the added labels separately, and says so if a filing has no footnote or no section over two pages. Both commands use the confirmed companies from T091. `folio experiment --samples` checks every filing first, lists those without a company and records them as needing review, and `folio experiment` does not start while one is missing, so that every experiment holds the same filings. `folio experiment` refuses to upload until Vijay has approved the samples for the current settings version. `folio score` searches and scores. It refuses to start until all 25 questions are marked and every filing in that experiment is complete. Full output goes to `data/experiments/`. The screen shows only totals and the IDs of incomplete questions. It adds the cause of each after T070 (FR-031). Test every refusal, and that saving samples calls nothing outside, in `tests/test_experiments.py`. **Reused (REF `experiments.py`, `evaluate.py`) · AI 3 min**

**Uploading. May run before or while Vijay marks evidence, once T053 to T056 are finished and the sample passages are approved**

Decided by Vijay on 2027-01-02: no question needs to be marked before an upload, because an upload shows no results. All 25 must still be marked before any search or score (T061).

- [X] T092 [US4] **Before T089 and any experiment upload**, confirm the company of BCB and Incyte with `folio confirm`, after checking each PDF. `folio experiment --samples` lists them first and sends nothing. Needs T064 and T091. Make the samples again afterwards (FR-073). **Hand · 2 Jan · 5 min**
- [X] T089 [US4] **Before any experiment upload**, save and read the sample passages in `artifacts/samples/`: 5 passages from each of 3 filings for each of the three chunking methods, 45 in all, made by T064. For each filing and method they include a table, a footnote and a section that runs over two pages. Compare them with the PDF pages: nothing lost or mixed, headings, units and signs kept, pages correct. Then approve the upload. If something is wrong, it is fixed and the samples are made again. No search, no Pinecone call and no tokens. Needs T057 to T059 and T092. *First reading on 2027-01-02: not approved. Vijay found five faults; they were changed the same day, and new samples were made. **Approved by Vijay on 2027-01-02** for the settings versions `63e04d2d32`, `5427c45049`, `4103cc2c36` and `3eda72c5ff`, recorded in `config/settings.json`.* **Hand · 2 Jan · 10 min**
- [ ] T065 [US4] Upload E1 with `folio experiment` until every filing is complete. Do not search. Share the total tokens and time, then set the new token limit in `config/settings.json`. **Hand · 2 Jan · 5 min, plus computer**
- [ ] T066 [US4] Upload E2, E3 and E4 with `folio experiment`, one after another. Do not search. Needs T058 and T059. **Hand · 2 Jan · 5 min, plus computer**

**Searching, scoring and choosing. Only after all 25 questions are marked**

- [ ] T067 [US4] After all 25 questions are marked, run the quick check on the five questions with `folio score` and look for obvious faults. Then score all four experiments. E1 against E2 shows the effect of labels (FR-029). If the quick check finds a fault in the passages, fix it and upload every affected experiment again. **Hand · 2 Jan · 15 min, plus computer**
- [ ] T068 [US4] Review the three passages for each of the 5 unanswerable questions in each experiment, and record misleading matches in `data/experiments/`. 20 reviews at 1 min (SC-001). **Hand · 2 Jan · 20 min**
- [ ] T069 [US4] Hand-check 5 questions chosen at random in each experiment, and record the result in `data/experiments/`. 20 checks at 1.5 min. **Hand · 3 Jan · 30 min**
- [ ] T070 [US4] Record the cause of every incomplete answer, and any misleading match the program cannot find, in `data/experiments/`. `folio score` can then show each ID with its cause, for the report. The number is unknown until scoring. This assumes about 30 items at 1 min (FR-062). **Hand · 3 Jan · 30 min**
- [X] T071 [P] [US4] Create `src/folio/evaluation/compare.py`: rank the setups by the contract, apply the near-tie rule, remove a setup that breaks the evidence rules, and check whether any filing type leads by more than one question (FR-032). Test in `tests/test_compare.py`. **Reused (REF `compare.py`) · AI 1 min**
- [ ] T072 [US4] Choose the default setup and write the trade-off in your own words. Approve it with your name and the date in `config/settings.json` (FR-033, FR-049, SC-002). **Hand · 3 Jan · 10 min**

**Checkpoint**: one approved setup, with its reasons.

---

## Phase 9: Live setup, reports and demo (required)

**Purpose**: the five deliverables (FR-051), the four demo scenes (FR-052) and the final checks.

- [ ] T073 Copy the 10 PDFs from `data/filings/` to `data/intake/`, then run `folio run` with the approved setup. It fills the `live` namespace from the saved embeddings. Record the time for each filing (FR-006) in `Docs/operating-guide.md`. **Hand · 3 Jan · 5 min, plus computer**
- [X] T074 [P] Write `Docs/classification-and-configuration.md`: the filing types, how each is recognised, its settings, and why. **New · AI 1 min**
- [ ] T075 [P] Complete `Docs/parsing-and-chunking-report.md`, keeping Vijay's own notes from T053 and T055: both parsers on the same pages, the two failures with file name and page number only, the fixes, the three chunking methods, and rejected options. **New · AI 1 min**
  - Written on 2027-01-02. Still open: Vijay's own explanation of the heading rule (T053) and the scores.
- [X] T076 [P] Write `Docs/ingestion-pipeline.md`: the 8 steps, rerun and retry, and where the code and tests are. **New · AI 1 min**
- [ ] T077 Write `Docs/retrieval-evaluation-report.md` from the totals and causes that Vijay shares: all four experiments, with and without labels, tokens, time, misleading matches and rejected options (SC-003, SC-004). Include every disclosure in plan section 9. List question IDs only for incomplete answers, so the list does not show which questions have no answer. **New · AI 1 min**
- [X] T078 [P] Write `Docs/operating-guide.md` with the decision memo: adding filings, results, retry, confirming a company, messages, replacing a leaked key, records, and the 6 pm cut-off. Finish `Docs/known-weaknesses.md` (FR-001, FR-045, FR-050). **New · AI 1 min**
- [X] T079 [P] Write `Docs/ai-model-list.md`: each model, its purpose, where it runs and what it receives, and each outside service. State that no model writes, explains or judges a figure (FR-043, FR-046, FR-047, SC-012). **New · AI 1 min**
- [ ] T080 Update `README.md`: install, run, results, and the disclosures in plan section 9, including who finished the heading rule. Update `Docs/decision-journey.md` with what happened in the build. **New · AI 1 min**
  - Written on 2027-01-02. Still open: the scores, the chosen setup, and a check of the README after T053.
- [ ] T081 Read and correct the reports in `Docs/` and the README. They go out under your name. Check that all five deliverables are there (FR-051). 6 documents at 5 min. **Hand · 3 Jan · 30 min**
- [ ] T082 Search only the files tracked by Git, and the Git history, for keys, PDFs and question files. Do not search the whole folder, because that would open `data/golden/`, `data/questions/` and `data/evidence/`. Run all tests with the internet off, and record the result in `README.md` (FR-042, SC-011, SC-013). Searching the logs in `data/live/` is part of T083. **New · AI 1 min**
- [ ] T083 Do the rest of `quickstart.md` by hand, including a search of the logs in `data/live/` for your key. Choose an unseen public filing in English and do not show it to the assistant (SC-008). **Hand · 3 Jan · 15 min**
- [ ] T084 Rehearse and give the demo, using the scenes in `spec.md` FR-052: an unseen PDF run twice, a figure traced to its page, a misleading match investigated, and a failed run recovered. **Hand · 3 Jan · 20 min**
- [ ] T085 Commit and merge to `main`. Make the zip with `git archive` from `main`, and save it outside the repository. List its contents and check that it holds no PDF, key, `.env`, question file, golden dataset or marked evidence, and nothing from `data/` or `artifacts/`. Unpack it in an empty folder, check that `README.md` and the five deliverables are there, then submit. **Delete nothing from Pinecone yet**: see T088. **Hand · 3 Jan · 15 min**

**Checkpoint**: ready to submit.

---

## Phase 10: Optional. Only after everything above is finished

- [ ] T086 [P] [US6] Add the read-only "Audit and AI use" area in `src/folio/page/audit.py` (FR-053), following the plan's "Page design". Show the settings in use, the AI models from `Docs/ai-model-list.md` with the sentence "No AI model writes, explains or judges a figure", and all activity from the existing records, newest first. Add no new records. Test in `tests/test_audit_page.py`: every record type appears, newest first; "Not approved yet" shows without an approval; nothing can be changed; and no key, full filing text or typed question is shown. **New · AI 2 min**
- [ ] T087 [P] Mask email addresses and phone numbers in typed questions in `src/folio/search/search.py`, tell the user, and save only the masked version. Test in `tests/test_masking.py` (FR-064). **New · AI 1 min**

---

## Phase 11: After the assessment

Required, but not before submission.

- [ ] T088 Only when the assessment is **confirmed as finished**, approve the deletion and remove the filings from Pinecone with `folio remove` from `src/folio/cli.py`. Check that each removal is recorded (FR-040, FR-057). **Hand · Later · 5 min**

---

## Time

| Who | When | Work | Time available | Spare |
|---|---|---|---|---|
| Vijay, by hand | 1 January | 2 h 00 min | 2 h 00 min | 0 min |
| Vijay, by hand | 2 January | 2 h 45 min | 3 h 00 min | 15 min |
| Vijay, by hand | 3 January | 2 h 35 min | 3 h 00 min | 25 min |
| **Vijay, before submission** | | **7 h 20 min** | **8 h 00 min** | **40 min** |
| Vijay, by hand | After the assessment | 5 min | | |
| AI assistant, required work | In between | at least 1 h 26 min | | |
| AI assistant, optional work | Last | at least 3 min | | |
| Computer | In the background | Not known until T013, T030, T065 and T066 | | |

**The work fits, but only just.** Tonight has no spare time, so any evidence left over moves to 2 January. The largest
unknown is the upload time. If the uploads do not finish on 2 January, T067 and T068 (35 min) move to 3 January, and
that day is then 10 minutes over.

**Risk accepted by Vijay on 2027-01-01.** T046, T083 and T089 are tight, and reviewing the heading rule is not counted
if the assistant finishes it. T068 stays on 2 January. If he runs late, it moves to 3 January, which then has 5
minutes spare.

**1 January, tonight.** This needs the go-ahead for Phases 1 and 2, and for T052, T054 and T060. T053 is
the first task on 2 January, and it needs T052.

| Order | Task | Why then |
|---|---|---|
| 1 | T006 | The filings and questions must be in place. T002 comes first |
| 2 | T007 | The heading rule and parser comparison need it in the morning |
| 3 | T061, first part | The five quick-check questions first, then as many as possible |
| 4 | T023 | The review. Parsing (T013) then runs overnight |

**2 January**

| Order | Task | Why then |
|---|---|---|
| 1 | T053, T055 | The uploads wait for the heading rule and the parser choice |
| 2 | T030, T035 | Short checks that the command workflow is real |
| 3 | T092 | BCB and Incyte cannot be uploaded until their company is confirmed |
| 4 | T089 | Read and approve the sample passages |
| 5 | T065, T066 | Start the uploads |
| 6 | T061, the rest | Mark evidence while the uploads run |
| 7 | T046, T051 | Search is allowed once all 25 are marked. Do T046 between uploads |
| 8 | T067, T068 | As soon as the uploads finish |

**If time runs out**

- Cut nothing from E1 to E4. FR-027 to FR-029 need all of them.
- Drop Phase 10 first. It is optional.
- These two could be smaller, but only if Vijay changes the approved documents **before T067**: hand-check only the top
  two setups (T069, saves about 15 min), and record causes only for the top two setups (T070, saves about 15 min).

## Dependencies & Execution Order

```mermaid
flowchart LR
    P1[Phase 1 Setup] --> P2[Phase 2 Foundation]
    P2 --> P3[Phase 3 Command: add]
    P3 --> P4[Phase 4 Command: rerun, retry]
    P4 --> P5[Phase 5 Page: upload]
    P5 --> P6[Phase 6 Page: search]
    P6 --> P7[Phase 7 Page: status, trace]
    P2 --> P8[Phase 8 Experiments and choice]
    P7 --> P9[Phase 9 Live, reports, demo]
    P8 --> P9
    P9 --> P10[Phase 10 Optional]
```

- **US2 by command** needs only the foundation.
- **US3** needs US2 by command, because there must be a run to repeat.
- **US2 on the page** needs US3. Its page frame (T036) is also used by US1 and US5.
- **US1** needs stored filings and T036.
- **US5** needs US1, because a trace starts from a result.
- **US4 uploads** (T065, T066) need T030, T053 to T059, the companies confirmed (T092) and the samples
  approved (T089). They do not need marked evidence. A later parser or heading change would mean uploading again. The uploads and `folio run` share one lock.
- **US4 search and scoring** (T067) need the uploads and all 25 questions marked (T061). T060 comes before T061.
- **US6** is optional. It needs US1, US5 and the AI model list (T079).

The order matches the plan's order of work, including Q22 to Q27.

## Parallel Examples

| Story | Can run at the same time |
|---|---|
| Foundation | T007 (Vijay) with T008, T010, T011 and T014 |
| US2 by command | T024 and T025 |
| US3 | T031 and T032 |
| US2 on the page | T037 while T036 is built |
| US1 | T041 and T042 |
| US5 | T047 while Phase 6 is reviewed |
| US4 | T052, T057, T060 and T062. Then T061 (Vijay) with Phases 2 to 4, and with the uploads T065 and T066 |
| Reports | T074, T075, T076, T078 and T079 |

## Implementation Strategy

1. **Smallest useful version**: Phases 1 to 4. Operations can add, rerun and retry by command. US1 has the highest
   priority in the spec, but it needs stored filings first.
2. **Rehearsal demo**: add search and trace. All four scenes can be shown, marked "Not approved yet".
3. **Fair choice**: finish Phase 8 and approve a setup.
4. **Submit**: Phase 9. Then Phase 10, only if time is left.

Stop at every checkpoint. If something fails, fix it before the next phase.

## The ten FR-058 tests

| Silent failure | File | Task |
|---|---|---|
| A figure with the wrong year | `tests/test_wrong_year.py` | T014 |
| A lost minus sign | `tests/test_minus_sign.py` | T014 |
| Duplicate records | `tests/test_duplicates.py` | T032 |
| An upload that stops halfway | `tests/test_half_upload.py` | T032 |
| A wrong page | `tests/test_wrong_page.py` | T041 |

Each file has one positive and one negative test.

## Decisions by Vijay on these tasks

Answered on 2027-01-01.

| # | Question | Decision |
|---|---|---|
| D1 | Extra hand time | 2 hours on the evening of 1 January, and 3 hours on 3 January |
| D2 | May records go to a `trial` namespace before a setup is approved? | Yes, with "Not approved yet" on the page |
| D3 | May the command workflow start before the parser comparison is finished? | Yes. The comparison still finishes before the E1 upload |
| D4 | May the report list question IDs only for incomplete answers? | Yes. A full list of 25 would show which 5 have no answer |
| D5 | May `data/intake/`, `data/live/`, `data/experiments/` and `.env` be blocked for the assistant? | Yes, in T002 |
