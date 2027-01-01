# Quickstart: checking that Folio works

For use after building. Commands are the proposals in the
[workflow contract](./contracts/operations-workflow.md).

## Before you start
- Python 3.12, with Folio and the Docling models installed
- The Pinecone key set in the environment, never in a file that is committed
- Filings in the intake folder, outside the repository

## Checks

| # | Do this | Expect | Covers |
|---|---|---|---|
| 1 | Turn the internet off and run the tests | All pass, including the ten FR-058 tests | SC-013 |
| 2 | Run one supplied filing | Succeeded, with sent equal to confirmed | SC-007 |
| 3 | Run it again, then again under a new name | Skipped both times, zero records added | SC-005 |
| 4 | Stop an upload halfway, search, then retry | Failed with a warning on results, then complete with no duplicates | SC-006 |
| 5 | Run a filing from outside the 10 | Processed, or sent to review with a clear reason | SC-008 |
| 6 | Search for a figure and open its page | The page holds the same figure, period and sign | User Story 1 |
| 7 | Pick a result at random and trace it | Original text, labels, page and settings version | SC-009 |
| 8 | Reopen an earlier search | Same question and results | SC-010 |
| 9 | Use a wrong key | A plain message that does not show the key | FR-063 |
| 10 | Search the repository, its history and the logs | No key, PDF or question file | SC-011 |
| 11 | Compare models in use with the list in [research.md](./research.md) | Every model is listed | SC-012 |
| 12 | Read the evaluation report | All 30 questions in all four sets, with and without labels | SC-001 to SC-004 |
