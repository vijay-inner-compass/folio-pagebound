# Decision journey: constitution, spec, plan and build

**Purpose:** to explain how the constitution, spec and plan were reached, what happened in the build, and why each main decision was made. Use it to prepare for the demo questions.

**Status on 2027-01-02:** the plan is approved, and Folio is built: the commands, the local page and the parser check. The sample passages are approved, and the uploads for the experiments have started. Scores: to be added. Sections 1 to 9 describe the thinking before the build. Section 12 describes the build.

**Where the numbers come from:** figures marked † come from an earlier reference build on the same 10 filings. They helped us write the requirements. They are not results of this project.

## 1. The path we followed

```mermaid
flowchart LR
  A[Client brief and engagement pack] --> B[Project understanding]
  B --> C[Constitution: what must always be true]
  C --> D[Spec: what we build and how we check it]
  D --> E[Clarify open questions]
  E --> F[Check against constitution and client pack]
  F -->|gaps found| D
  F --> G[Plan: how we build and test it]
  G --> H[Plan review]
  H -->|gaps found| G
  H -->|rule IX conflict| C
  H --> I[Tasks]
  I --> J[Build and parser check]
  J --> K[Samples approved, uploads]
  K --> L[Scores and choice: to be added]
```

| Step | Question we asked | Output |
|---|---|---|
| Understand | What went wrong for the client, and who was affected? | `project-understanding.md` |
| Constitution | What must stay true, whatever tools we use? | 11 rules, each with a reason |
| Spec | What must Folio do, and how will we know it works? | User stories, requirements, success criteria |
| Clarify | What did we leave open? | 14 answers recorded in the spec |
| Check | Do the files agree with each other, and with the client? | Gaps found and fixed |
| Plan | How do we build it and compare the methods fairly? | `plan.md`, with 26 questions answered |
| Plan review | Does the plan follow every rule, and what did it miss? | A heading rule, constitution v1.2.0, and new rules for units and scope |

**How we decided where something belongs**

| Test | Goes in |
|---|---|
| Would it still be true with different tools and no screen? | Constitution |
| Can a user do it or see it, or did the client ask for it as a result? | Spec |
| Is it a tool, a setting or a design choice? | Plan |

## 2. Where it started

A search for "operating margin" returned `14.2%  17.6%`. The years were on the previous page. The analyst read a rise as a fall.

**The number was correct. Its meaning was missing.** Almost every requirement comes from that.

| What we saw in the example | What it became |
|---|---|
| The years were missing | A figure keeps its period, unit, scope and headings (rule I, FR-007, FR-015) |
| The heading was on another page | Evidence lists every page it uses (rule II, FR-010) |
| Nobody was warned | Missing headings or period make a table doubtful (rule IV, FR-011) |
| The table could not say why margins rose | Reasons come from management commentary (rule I, FR-018) |

## 3. How we reached the 11 rules

We asked nine questions first: what must stay with a figure, what a result must point to, what must never change, what to do when unsure, how to choose between methods, what happens on a rerun, who can run it, what is out of scope, and what must stay private. Two more rules came from asking what was still missing.

A rule had to pass three checks:
- Can someone answer yes or no to "was this followed?"
- Would it still be true with different tools?
- Can we say why it matters in one sentence?

| Rule | What led to it | Source |
|---|---|---|
| **I. Evidence stays whole** | 14.2% and 17.6% had no years | Pack p. 4 and 5 |
| **II. Every result leads to a page** | A second analyst checks every claim before it goes out | Brief p. 1, pack p. 3 |
| **III. The source never changes** | A lost bracket turns a loss into a profit | Pack p. 6 and 7 |
| **IV. Flag, never guess** | A wrong guess looks the same as a correct fact | Pack p. 6 and 9 |
| **V. Fair choices** | Methods must be compared on equal terms. We added the near-tie rule | Pack p. 7, and our decision |
| **VI. Safe to rerun** | Operations must recover a failed run without help | Pack p. 9 |
| **VII. Operations can run it alone** | The desk cannot wait for an engineer before the morning call | Brief p. 1 |
| **VIII. Stay inside the pilot** | The client ruled out a chatbot, generated answers, hybrid search and reranking | Pack p. 8 |
| **IX. Keys and client material stay private** | The client asked for keys outside the repository. We added approved services | Pack p. 9, and our decision |
| **X. Every important action leaves a record** | The client asked for run logs. We added model calls and flags | Pack p. 9, and our decision |
| **XI. Tests catch silent failures** | The most dangerous mistakes give no error | Our decision |

### How the constitution changed

| Version | Change | Why |
|---|---|---|
| 1.0.0 | Ten rules | First approved version |
| 1.1.0 | Added rule XI | No rule covered code quality or testing |
| 1.1.1 | Rule VI now says "when run with the same settings version" | New settings replace old records on purpose, so the first wording was too strict |
| 1.2.0 | Rule IX now lets AI coding assistants read the 10 supplied public filings, and output made from them, during development only | Development support. The filings are public. A real client must approve this before its own files are used |

Adding or expanding a rule raises the middle number. Clarifying one raises the last.

### What we kept out of the constitution

| Idea | Where it went | Why |
|---|---|---|
| The screen shows audit events | Spec, optional | It describes a feature. The rule is that people can read the records |
| "Record every event" | Rewritten as a list | Nobody can check "every" |
| A test coverage percentage | Nowhere | It measures code that ran, not figures that are right |
| Users choose the AI model | Out of the pilot | It would break the fair comparison |
| Hide records until an upload is complete | Dropped | It costs more than it protects. It is listed as a known limit |

## 4. What we discovered, and what it changed

### Search cannot know that an answer is missing
We first wrote that Folio should say "insufficient evidence". We tested the idea with a question the filings cannot answer. The search returned a sentence about what a company **believed** would happen. It looks like an answer, but it is a forecast.

The similarity score does not help either:

| Kind of question | Top score † |
|---|---:|
| One that the filings answer | 0.557 |
| One that the filings cannot answer | 0.676 |

The question without an answer scored higher, so a high score does not mean that the answer is there.

**Decision:** show the three closest passages with a fixed notice, and let the analyst decide (FR-017).

### Every number can be right and the table still wrong
On Wheeler PDF page 69, a parser joined three rows into one cell: `1,565 $ 47,899 $ 139,837` †. All the digits were correct and there was no error.

**Decision:** two amounts in one cell make a table doubtful (FR-011). Doubtful tables are flagged, never silently repaired. Since 2 January 2027 Folio splits merged rows from the page's own words, always with a flag (T056).

### Flagging everything hides the real problems
In the 10 filings, 124 of 461 tables state no unit nearby †. Five filings are extracts with no clear filing date.

**Decision:** a missing unit, currency, scope or filing date is shown as "not stated", without a flag (FR-012, FR-016). Missing headings or a missing period are flagged, because they cause the original mistake.

### Full test coverage does not prove a figure is right
A test can run every line and never check which year 17.6% belongs to.

**Decision:** tests target five silent failures, each with one positive and one negative test: wrong year, duplicates, half upload, lost minus sign and wrong page (rule XI, FR-058).

### Matching files can still miss the client's request
The constitution and spec agreed with each other, but a check against the engagement pack found missing requirements: one versioned place for approved settings, a fallback parser, two parsing failures shown, and a cause for every miss.

**Decision:** we added them (FR-059 to FR-062). The lesson: the tools compare our files with each other, not with the client's documents.

## 5. Main decisions and what we rejected

| Decision | Rejected | Why |
|---|---|---|
| After a half upload, passages stay searchable with a warning | Hide them until the upload is complete | The stored passages are correct, only incomplete. Hiding them needs more code for a short gap |
| Doubtful tables stay searchable, with a flag | Hide them until checked | If hidden, the analyst would not know the evidence exists |
| A reviewer can compare but not correct | Let reviewers fix figures in Folio | The source never changes (rule III) |
| In a near-tie, choose the simpler method | Choose the highest score | With 25 questions, one question is not proof (rule V) |
| One default setup, with exceptions only on clear evidence | A different setup for every type | Each type has only a few questions |
| The embedding model stays fixed | Let users choose a model | A change means embedding everything again, and breaks the comparison |
| New settings replace old records | Keep both | The same passage would appear twice in the top three |
| Mask emails and phone numbers in questions (optional) | Mask the filings | Filings are published and are the evidence. Typed questions may be private |
| Search history is separate from the logs | Keep questions in the logs | Logs hold IDs and counts only (rule X) |

## 6. Our target

**At least 18 of the 25 answerable questions with complete evidence in the top three.** The client gave no pass mark. This is our own target, set before our experiments. In the reference build, the simplest labelled method reached 18 and the baseline without labels reached 13 †. If we miss it, the evaluation report explains why.

## 7. How we will test the parsers

We chose the cells and wrote down the correct values **before** running any parser (rule V).

| PDF page | Row | Column | Correct value | Mistake it catches |
|---|---|---|---|---|
| Medallion 45 | Total interest income | Consumer Lending, Home Improvement | 44,703 | A heading that covers two columns |
| Medallion 45 | Net income (loss) after taxes | Corporate and Other Investments | (11,137) | Lost brackets, which turn a loss into a profit |
| Medallion 45 | Total interest income | Recreation | 139,145 | The wrong column |
| Wheeler 69 | JANAF | Initial Cost, Land | 8,267 | "Land" appears twice on the page |
| Wheeler 69 | CDR Total | Initial Cost, Land | 47,899 | Joined rows |
| Wheeler 69 | Totals | Initial Cost, Land | 91,938 | Joined rows |

**How we choose a cell:** its neighbour must be very different, so a mistake cannot hide. Medallion's delinquency status of 6.52 is a good test. Home Improvement's 0.09 is not, because the next column is 0.08.

The plan adds more pages (section 8). Their correct values are still to be written by hand, before any parser runs.

## 8. How we reached the plan

The plan says how Folio will be built and tested. Planning raised 21 questions, and the tasks raised 5 more. All are answered in the [plan](../specs/001-folio/plan.md). These are the 15 points that shaped it most.

### Reading the filings

| # | Point | What we first thought | What changed it | What we decided |
|---|---|---|---|---|
| 1 | Parsers | Docling first. Online parsing services were another option | Rule IX allows filing text to go only to Pinecone | Docling first, pdfplumber as the fallback. Both run on this computer. Online services are rejected |
| 2 | Tables | One table, one chunk | A table can be too big for the embedding model | One table, one chunk. A table that is too big is split by rows, and every part repeats its headings and unit |
| 3 | Units | Keep the table separate, and rely on a label with company, year and section | That label did not hold the unit. A section can hold a paragraph and a table, and sometimes the unit is only in the sentence before the table | A rule finds the unit and puts it in the label. If two units disagree, the table is flagged. Point 13 refines this |
| 4 | Footnotes | Put the footnote text in the label | One experiment runs without labels. It would lose evidence as well as labels, so the comparison would be unfair | The text goes in the table's chunk. The metadata holds only a marker and the page |

### Comparing the methods

| # | Point | What we first thought | What changed it | What we decided |
|---|---|---|---|---|
| 5 | Third method | Semantic or parent-child. The client allows either | Semantic chunking splits where the topic changes. Tables have few sentences where that happens | Parent-child |
| 6 | Parent-child rules | Rank each parent by its best child score | That could mean fetching more than three children, which would be unfair to the other methods (rule V) | Three children are fetched, like the other methods. The parent is the sub-section. Both scores are reported: the sub-section shown, and the child alone |
| 7 | Prediction | Parent-child could win only on paragraph questions, because it shares its table chunks with structure-aware | The plan review showed that text around a table can also help | The prediction stays as written. A planning note beside it explains the second way to win. The child-only score will show how much comes from it |

### Model and tokens

| # | Point | What we first thought | What changed it | What we decided |
|---|---|---|---|---|
| 8 | Embedding model | Use `llama-text-embed-v2`. It worked on all 10 filings in the reference build † | We have not compared it with other models | Keep it in every experiment. We say it is suitable and tested, not that it is the best |
| 9 | Tokens | Storage would be the limit | The real limit is 5 million tokens a month. Six sets in the reference build used 7.5 million † | Measure one set first, then set the limit again. Saved embeddings are reused, so the same text is not paid for twice |

### Test pages and headings

| # | Point | What we first thought | What changed it | What we decided |
|---|---|---|---|---|
| 10 | Test pages | BCB 4 was on the list | It tests headings on several levels. Medallion 45 and Wheeler 69 already test difficult headings | Drop BCB 4. Each page that stays tests a different problem |
| 11 | Headings | The plan had no rule for telling main headings from sub-headings | The plan review found the gap. Docling gives both the same level | A separate rule uses numbering, position and font. An unclear level is recorded, not guessed. It is tested on Medallion 28-29 and Armadale 32-33, because their styles differ |

**Pages for the parser comparison**

| PDF page | Problem it tests |
|---|---|
| Medallion 28 | Telling a main heading from its sub-headings. Docling gives both the same level |
| Medallion 45 | A heading that covers two columns, and brackets that mark a loss |
| Wheeler 69 | Rows joined into one cell, and a column heading ("Land") that appears twice |
| Incyte 42-43 | A table that continues on the next page, with no repeated title and no "continued" mark. **The correct result is a flag** |
| Armadale 23-24 | Two almost identical statements: Consolidated on page 23 and Company on page 24. It tests whether Folio mixes them up |
| Weis 4 | Thousands, percentages and per-share amounts in one table |

### Rule IX and AI assistants

| # | Point | What we first thought | What changed it | What we decided |
|---|---|---|---|---|
| 12 | AI coding assistants | List their use as a limit to confirm with the client | Listing a limit does not meet a rule. Rule IX then allowed filing text to go only to Pinecone | Amend the constitution to v1.2.0. Assistants may read the 10 public filings, and output made from them, during development only |

**The breach that followed.** After v1.2.0 was approved, an AI assistant searched the golden dataset by script. It also opened part of the reference project's marked evidence. This broke rule IX, and was stopped.

| What we did next | Detail |
|---|---|
| Disclosed it | It is in the README and the plan's limits. The evaluation report must also state it |
| Blocked the folders | A project setting stops the AI assistant's file tools from opening the golden dataset, question files and marked evidence |
| Accepted what the setting cannot stop | Scripts, other AI tools, and sessions of the AI assistant opened in another project |
| Changed who runs the experiments | Vijay runs the experiments and the scoring himself. He shares only totals, scores by question ID and causes of a miss |

Two earlier uses are also disclosed. Assistants read filing pages before v1.2.0, and one read the golden dataset during the reference build. So nothing tuned on the 30 questions is reused.

### Changes after the plan review

Writing down what each test page tests (point 10) showed two gaps in the plan: points 13 and 14. Point 15 makes the work easier for Operations.

| # | Point | What we first thought | What changed it | What we decided |
|---|---|---|---|---|
| 13 | Several units in one table | One unit for each table, and a flag if two disagree | Weis 4 holds thousands, percentages and per-share amounts. They are all correct, so a flag would be a false alarm, and one unit would be wrong for some figures | The label lists every unit. Each row or column keeps its own. Only a real conflict is flagged, where two units claim the same figure. An unclear unit is "not stated" (FR-065) |
| 14 | Scope | Store and show Consolidated or Company, but leave it out of the searched text | Armadale 23 and 24 are almost identical. Without the scope, search may not tell them apart | Add the scope to the searched label when the filing states it. If not, it is "not stated" and left out of the searched text (FR-066) |
| 15 | Adding filings | Put PDFs in a folder and run a command | Operations should add filings on a screen, without copying files to a folder or typing a command | Upload starts the same workflow as the command, so there is no second pipeline. Each PDF can be up to 50 MB. It is built after the command works. No logins, roles, server hosting or chatbot (FR-067 to FR-072) |

Points 13 and 14 also changed the [scoring rules](../specs/001-folio/contracts/scoring-rules.md). The wrong scope is now a misleading match. A unit earns credit only if it is the figure's own. Vijay approved both on 2027-01-01, before any experiment (rule V).

## 9. Questions to expect

| Question | Short answer |
|---|---|
| Which rule matters most? | Rule I. Without the year, unit and company, a correct number still misleads |
| Which rules are yours and not the client's? | Rule XI, the near-tie in rule V, approved services in rule IX, and model calls in rule X |
| Did the constitution change? | Yes, three times. Each change has a version and a reason |
| Why write a constitution first? | So that later choices can be checked against rules we agreed before we had results |
| Why does Folio not say "no answer found"? | It cannot know. Scores for answerable and unanswerable questions overlap |
| Why not correct a wrong table automatically? | A wrong repair looks the same as a right one. The one exception, merged rows, is flagged and keeps its first reading |
| Why show a doubtful table at all? | Hiding it would hide evidence. The flag tells the analyst to check the page |
| Why 18 out of 25? | It is our own target. We set it before our experiments, and we explain any miss |
| What happens if an upload fails? | The file shows as failed, results carry a warning, and a retry adds no duplicates |
| Where does AI make a decision? | It reads tables and turns text into numbers. A person makes every final judgement |
| What leaves this computer? | Folio sends filing text and typed questions only to the approved service. During development, AI coding assistants may also read the 10 supplied public filings |
| How do you handle personal data? | Masking emails and phone numbers in typed questions is optional and not built yet. Until it is, questions are sent and saved as typed. Names would not be detected even with masking, and we say so |
| Which requirement are you least sure about? | Whether the rules will recognise a filing type they have never seen |

**About the plan**

| Question | Short answer |
|---|---|
| Why not use an online parser? | Rule IX allows filing text to go only to Pinecone. Docling and pdfplumber run on this computer |
| Why parent-child and not semantic chunking? | Semantic chunking looks for a change of topic between sentences. Tables have few sentences |
| Is this the best embedding model? | We do not know. It is suitable and it worked on all 10 filings in the reference build †. We have not compared it with others |
| Why is a flag the correct result for Incyte 42-43? | The second page has no repeated title and no "continued" mark. Joining the two parts would be a guess (rule IV) |
| Did an AI assistant see the test answers? | Yes, during the reference build, and again in a breach of rule IX after v1.2.0. We disclose both. Nothing tuned on the 30 questions is reused, but scores may still look better than on new questions |
| Does uploading on the page work differently from the command? | No. The page saves the file and starts the same workflow. Only one run can be in progress at a time |

## 10. What we do not know yet

- Which chunking method will win on our tests. The parser question is answered: Docling (section 12)
- Whether we will reach the target of 18
- How Folio handles a filing from outside the 10
- Whether 5 million tokens a month covers all four experiments. We measure the first set to find out
- How often the heading rule is right on other styles. It passes all 12 checked headings, but leaves about one heading in eight "level unclear"
- Whether the text around a table helps parent-child, and by how much
- Whether scope in the label is enough for search to tell two almost identical statements apart
- How often the unit rule is wrong on new filings. On the 10 filings we know pages where it is wrong, and they are listed in the [known weaknesses](known-weaknesses.md)
- Whether another embedding model would do better

The experiments should answer some of these. The last one stays open, because this pilot does not compare models.

## 11. Mistakes and gaps, and who caught them

AI assistants helped to write the rules, the plan and the code. One helped with planning in chat, and another worked in the code editor. Both made mistakes, and so did our documents. This section lists the ones that mattered most up to 2 January 2027. It is not a complete list.

### Found in the documents, before any code was written

| # | What went wrong | Who or what caught it | What could have happened | What we changed |
|---|---|---|---|---|
| 1 | The spec was called finished while some client requirements were missing | A check against the client's engagement pack | Less delivered than the client asked for | Added FR-059 to FR-062 |
| 2 | The approval rule would have stopped us from scoring our own experiments | A review by the second assistant | No setup could ever be approved | FR-049 now allows scoring before approval |
| 3 | The use of AI assistants was recorded as a limit, but rule IX needs approval first | The second assistant, by checking rule IX | A broken rule that looked approved | Amended the constitution to v1.2.0 |
| 4 | The plan kept one unit for each table | Writing down why each test page was chosen | A per-share figure shown in thousands | Each row or column keeps its own unit (FR-065) |
| 5 | The plan did not say which period a label shows | A comparison with the earlier reference build | A 2021 table labelled 2022, which is the client's original problem | A table's label uses its own periods |
| 6 | Some checks had no test, and some model calls had no record | The consistency check of spec, plan and tasks | Silent failures, and gaps in the audit | Added the tests and the records to the tasks |

### Found in the code, before any filing was uploaded

| # | What went wrong | Who or what caught it | What could have happened | What we changed |
|---|---|---|---|---|
| 7 | We expected most unfamiliar filings to end safely. Several gave a wrong fact with no warning | Vijay asked what happens with other values. Tests then proved it | "In crore" read as millions, which is ten times too small | New rules for company, year, unit, scope and currency, with tests |
| 8 | A loss written as (₹1,234) was read as a profit | The same tests | A loss reported as a profit | Brackets and minus signs are kept with any currency sign |
| 9 | The new company rule was worded too strictly | A check on the real filings | Good filings sent to review for no reason | The rule was corrected. It accepts 8 of the 10 filings. The other 2, BCB and Incyte, need a person to confirm the company |

### These really happened

| # | What went wrong | Who or what caught it | Effect | What we changed |
|---|---|---|---|---|
| 10 | Notes in the reference project could reveal test answers, and that repository was public for about three days | Vijay asked whether a public repository was safe | The notes could be read by anyone. We do not know whether anyone read them | The repository is private. Marked evidence stays out of Git |
| 11 | An assistant searched the golden dataset and opened marked evidence after this was forbidden | The assistant reported it when it reviewed its own steps | Rule IX was broken | Disclosed in the README. The folders are blocked, and Vijay runs the scoring himself |
| 12 | The same assistant tried to open a blocked folder again | A safety check in the tool stopped it | Nothing was read | Vijay was asked to disconnect that project from the chat |
| 13 | On 2 January 2027 at 15:59, a new test written by an assistant ran on the real trial area. One line in it, meant to undo one change, also removed the temporary folders, the stand-in for Pinecone and the internet block | The assistant noticed when the test failed, and reported it. Vijay confirmed it in the records | The passages of two filings, Armadale and Weis, were replaced in the trial area with passages made with test settings (version 71bacfa923). Vijay had said not to call Pinecone | Vijay repaired both filings with `folio run`. The test was corrected. A test can no longer lift the internet block or get the key back, and `tests/test_safety.py` checks this |
| 14 | Folio took a heading for a repeated page header if the same words stood on three pages, wherever they stood. Real headings were skipped, and the pages after them kept the name of the section before | Found by Vijay when reading the samples | On BCB 22 to 28, the tables about the allowance for loan losses were labelled "Related-Party Loans". The same fault was in 6 of the 10 filings, 17 headings in all. All tests had passed | A heading is a page header only in nearly the same place, at the top or bottom of the page, on at least three pages. Tests with made-up filings check this, and new samples were made |
| 15 | In a table "in thousands, except per share data", the exception was taken as the unit of every figure | The assistant, while it checked the changes after number 14 | Units were wrong in 26 of the 461 tables | The main unit and its exceptions are kept apart, with tests. Some units are still wrong, and are listed as known weaknesses |

### What we learned

- **Written rules give everyone something to check against.** Number 3 was found only because rule IX was written down.
- **Early mistakes are cheap.** Numbers 1 to 6 were fixed by changing text.
- **Documents are not enough.** Numbers 7 and 8 were found by a question and by tests, not by reading the spec.
- **A rule does not enforce itself.** Numbers 11 and 12 happened after the rule was written. Blocking the folders helped more than the rule alone.
- **Test code can do real harm, so it needs review too.** Number 13 was in a test, not in Folio itself. The test ran before anyone had reviewed it, in a window where the real key was set.
- **One reviewer is not enough.** Most mistakes were caught by someone, or something, other than the one who made them.

**Our working rule:** the assistant may write the code, but it does not decide alone what "correct" means. We write that down, someone else checks it, and we test it with cases nobody planned for. Before approving, we ask what happens to the client if it is wrong.

**What we cannot claim:** that this way of working reduced mistakes by any amount. We have no version built without it to compare with.

## 12. What happened in the build

| Point | What we expected | What happened | What we decided |
|---|---|---|---|
| Order of the build | The command first, then the page | The command was built and tested with made-up filings first. After the page was built, Vijay checked a stopped upload and its retry with a real filing | The page starts the same workflow as the command |
| Parser | Docling first, to be confirmed | Docling read 8 of 12 checked values correctly, and pdfplumber 4 | Docling is the default, and pdfplumber is the fallback |
| Heading rule | Vijay writes it | Vijay decided that an assistant writes it. It passes all 12 checked headings | Vijay reviews it and explains it in their own words: to be added |
| Merged rows (found on Wheeler 69) | One attempt to fix it | It worked on its test page and on three others, but not on Wheeler 69 itself | Kept, always with a flag. Wheeler 69 is a known weakness |
| Shaded tables (found on Weis 4) | One attempt to fix it | It failed on its test page and harmed three other pages | Undone. A known weakness |
| Samples | Read once, then approved | The first reading found five faults that the tests had missed | Five changes, one attempt each, and then new samples |
| Long sub-sections | Parent-child shows the whole sub-section | The longest had 7,671 tokens | At most 2,048 tokens are shown, around the piece that was found |
| Units with an exception | Covered by the unit rule | Wrong in 26 tables | Corrected before the samples were approved |
| A further unit fix | More units become right | Most did, but six correct figures lost their unit | Undone, because the rule was that no correct unit may become wrong |
| Changes after that | More small corrections | Every change alters the settings version, and the samples must then be read again | Settings frozen until the experiments are done. New findings become known weaknesses |
| Uploads | After the first five questions are marked | An upload shows no results, so it cannot influence the evidence | Uploads may run before any question is marked. All 25 must be marked before any search or score |

Vijay approved the samples on 2 January 2027, for the settings versions of all four experiments.

**What the build taught us**

- **Reading beats counting.** All tests had passed when Vijay found the heading fault by reading the samples.
- **Agree on the limit before the work.** "One attempt, and undo it if it harms another page" made it easy to stop.
- **A fix can hide a new mistake.** The undone unit fix looked better in total. Only a check of every changed figure showed the six that became worse.
- **Write down what stays wrong.** An analyst can work with a listed weakness, but not with a hidden one.

**Still to be added:** the scores of E1 to E4, the chosen setup with its trade-off, whether Vijay's prediction was right, and the tokens and time of the uploads.
