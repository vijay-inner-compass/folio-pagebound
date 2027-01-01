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
| Skipped | "Already processed with these settings" |
| Failed | The reason and what to do next |
| Needs review | The reason |

## Adding filings on the local page

The page saves files to the intake folder and starts the same workflow as `folio run`. There is no second pipeline.

| Case | What the page shows |
|---|---|
| Processing | Each file with its current step |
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
