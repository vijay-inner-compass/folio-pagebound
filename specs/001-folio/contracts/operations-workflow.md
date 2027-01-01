# Contract: Operations workflow

Command names are proposals. Operations never edits code.

| Action | Proposed command | Result |
|---|---|---|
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

## Messages when Pinecone fails

| Problem | Message says | Next step given |
|---|---|---|
| Service not available | Pinecone could not be reached | Run again later |
| Key refused | Pinecone refused the key. The key is never shown | Ask the key's owner to check or replace it |
| Limit reached | The monthly or per-run limit was reached | Wait for the reset, or ask Engineering |

An unfinished filing shows as failed, and its stored passages carry a warning until the retry succeeds.
