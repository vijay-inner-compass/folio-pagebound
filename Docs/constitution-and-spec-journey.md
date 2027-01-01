# How we built the constitution and spec

**Purpose:** to explain how the constitution and spec were reached, and why each main decision was made. Use it to prepare for the demo questions.

**Status on 2027-01-01:** constitution v1.2.0 with 11 rules; spec with 64 requirements and 13 success criteria. The plan, code and experiments come next, so this document contains no results from Folio Pagebound itself.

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
  F --> G[Plan]
```

| Step | Question we asked | Output |
|---|---|---|
| Understand | What went wrong for the client, and who was affected? | `project-understanding.md` |
| Constitution | What must stay true, whatever tools we use? | 11 rules, each with a reason |
| Spec | What must Folio do, and how will we know it works? | User stories, requirements, success criteria |
| Clarify | What did we leave open? | 14 answers recorded in the spec |
| Check | Do the files agree with each other, and with the client? | Gaps found and fixed |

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

**Decision:** two amounts in one cell make a table doubtful (FR-011). Doubtful tables are flagged, never repaired.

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

More pages will be added in the plan.

## 8. Questions to expect

| Question | Short answer |
|---|---|
| Which rule matters most? | Rule I. Without the year, unit and company, a correct number still misleads |
| Which rules are yours and not the client's? | Rule XI, the near-tie in rule V, approved services in rule IX, and model calls in rule X |
| Did the constitution change? | Yes, three times. Each change has a version and a reason |
| Why write a constitution first? | So that later choices can be checked against rules we agreed before we had results |
| Why does Folio not say "no answer found"? | It cannot know. Scores for answerable and unanswerable questions overlap |
| Why not correct a wrong table automatically? | A wrong repair looks the same as a right one |
| Why show a doubtful table at all? | Hiding it would hide evidence. The flag tells the analyst to check the page |
| Why 18 out of 25? | It is our own target. We set it before our experiments, and we explain any miss |
| What happens if an upload fails? | The file shows as failed, results carry a warning, and a retry adds no duplicates |
| Where does AI make a decision? | It reads tables and turns text into numbers. A person makes every final judgement |
| What leaves this computer? | Folio sends filing text and typed questions only to the approved service. During development, AI coding assistants may also read the 10 supplied public filings |
| How do you handle personal data? | Masking emails and phone numbers in typed questions is optional and not built yet. Until it is, questions are sent and saved as typed. Names would not be detected even with masking, and we say so |
| Which requirement are you least sure about? | Whether the rules will recognise a filing type they have never seen |

## 9. What we do not know yet

- Which parser and chunking method will win on our tests
- Whether we will reach the target of 18
- How Folio handles a filing from outside the 10
- Whether the service allowance covers every planned experiment

The plan and experiments will answer these.
