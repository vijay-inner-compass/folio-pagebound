# folio-pagebound

Folio turns company filings into searchable evidence that leads back to its page. An analyst types a question, sees
the three closest passages with their company, period and unit, and opens the exact PDF page to check them. Folio
finds evidence. It does not write answers.

It is a pilot for Marrow Street Research, a fictional client, using 10 public company filings in English.

**Status on 2 January 2027:** the command workflow, the local page, the parser check and the documents are built.
The experiments have not been run yet, so there are no scores and no setup is approved.

| Document | What it holds |
|---|---|
| [Constitution](.specify/memory/constitution.md) | The 11 rules that must always be true |
| [Spec](specs/001-folio/spec.md) | What Folio must do, and how we will know it works |
| [Plan](specs/001-folio/plan.md) | How it will be built and tested |
| [Decision journey](Docs/decision-journey.md) | Why the main decisions were made |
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

Filings, question files, the golden dataset and keys are not stored in this repository.
