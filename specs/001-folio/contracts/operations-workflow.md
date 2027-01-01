# Contract: Operations workflow

Command names are proposals. Operations never edits code.

| Action | Proposed command | Result |
|---|---|---|
| Add and process filings | On the local page: upload PDFs and press Process | Progress, then the same summary |
| Add and process filings | Put PDFs in the intake folder, then `folio run` | A summary of every file |
| Retry failed files | `folio run` again | Failed files are retried, finished files are skipped |
| See status | `folio status` | Each file with its status and reason |
| See flags | `folio flags` | File, page, table and reason |
| See records | `folio records` | Runs, model calls and uploads in plain language |

## Run summary

Each file shows one result:

| Result | Also shown |
|---|---|
| Succeeded | Passages sent and confirmed, flags, time taken |
| Skipped | The reason: "Already processed with these settings" |
| Failed | The step where it stopped, the reason and what to do next |
| Needs review | The step where it stopped and the reason |

## Step messages

The command and the page show one message for each step of a filing, with the step number, name and main counts. Both
read the same run records and use the same wording, so they cannot disagree. The steps are those in section 1 of the
[plan](../plan.md).

| Step | Name | Main counts or result | Progress while it runs |
|---|---|---|---|
| 1 | Identify | New file, or a retry | |
| 2 | Check | Pages, and pages with text | |
| 3 | Sort | Filing type | |
| 4 | Parse | Pages read, tables and flags | "Page 40 of 84" |
| 5 | Chunk and label | Passages made | |
| 6 | Embed | Passages embedded, and passages reused | "Passage 96 of 310" |
| 7 | Upload | Passages sent and confirmed | "Passage 150 of 310" |
| 8 | Finish | Result and time taken | |

Examples, with made-up names and counts:

```text
widgets-2022.pdf
Step 4 of 8, Parse: Page 40 of 84
Step 4 of 8, Parse: done. 84 pages, 61 tables, 5 flags

gadgets-2022.pdf
Failed at step 7 of 8, Upload. 150 of 310 passages confirmed.
Reason: Pinecone could not be reached.
Next: run again later.

widgets-copy.pdf
Skipped at step 1 of 8, Identify. Reason: Already processed with these settings.
```

- A file that fails, is skipped or needs review shows the steps it reached, and no later ones.
- If a run stops unexpectedly, the file shows as failed at the last step recorded, with "Folio stopped unexpectedly"
  and "Run again".
- **Allowed in a message**: file names, step names, counts, times, results and reasons.
- **Never in a message**: a key, filing text, a question or a golden answer. Reasons come from Folio's own fixed
  wording. A library's error text is never shown, because it can repeat a key or filing text.

## Library messages

Messages from Docling, Pinecone and other libraries do not appear in the command or on the page. They are saved in
`data/live/logs/library.log`, which Git ignores and the AI assistant may not read.

- Each line holds the time, the library, how serious it is, the place in the library's code and the type of error.
- The library's own words are left out. Folio cannot tell whether they contain filing text, and the place in the code
  is enough for Engineering to look the message up.
- Text that a library prints straight to the screen is also held back. The log only notes that it happened.

## Adding filings on the local page

The page saves files to the intake folder and starts the same workflow as `folio run`. There is no second pipeline.

| Case | What the page shows |
|---|---|
| Processing | Each file with its step messages and progress, as above |
| Finished | The same result for each file as the run summary above |
| Not a PDF | Failed: "This file is not a PDF". Not saved |
| Over the size limit of 50 MB | Failed: "This file is too large", with the limit. Not saved |
| Name already used | The new name it was saved under. The existing file is unchanged |
| A run is already in progress | "A run is in progress. Try again when it finishes". Nothing is started |
| Page closed during a run | The run continues. The result is there when the page is opened again |

**Page areas**: Add filings, Search, and Status and flags. The last one shows the same records as `folio status` and
`folio flags`. There are no logins, roles, server hosting or chatbot.

## Messages when Pinecone fails

| Problem | Message says | Next step given |
|---|---|---|
| Service not available | Pinecone could not be reached | Run again later |
| Key refused | Pinecone refused the key. The key is never shown | Ask the key's owner to check or replace it |
| Limit reached | The monthly or per-run limit was reached | Wait for the reset, or ask Engineering |

An unfinished filing shows as failed, and its stored passages carry a warning until the retry succeeds.
