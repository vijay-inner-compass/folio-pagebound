# Contract: Operations workflow

Command names are proposals. Operations never edits code.

| Action | Proposed command | Result |
|---|---|---|
| Add and process filings | On the local page: upload PDFs and press Process | Progress, then the same summary |
| Add and process filings | Put PDFs in the intake folder, then `folio run` | A summary of every file |
| Retry failed files | `folio run` again | Failed files are retried, finished files are skipped |
| Confirm a company that Folio did not find | `folio confirm FILE --company NAME --page N --by PERSON` | The name, page and person are recorded. `folio run` then continues the filing |
| Open the local page | `folio page` | The page opens in the browser, on this computer only. Ctrl+C closes it, and a run continues |
| See status | `folio status` | Each file with its status and reason |
| See flags | `folio flags` | File, page, table and reason |
| See records | `folio records` | Runs, model calls and uploads in plain language |

Only for Engineering:

| Action | Command | Result |
|---|---|---|
| Practise a retry | `folio run --practice-stop N` | Each upload stops after N batches of 50 passages, if any are left, and shows as failed. `folio run` then finishes it |
| Check the filings and save samples | `folio experiment --samples` | Filings without a company are listed and need review. 45 passages are saved in `artifacts/samples/`. Nothing is sent |
| Upload an experiment | `folio experiment E1` | The same steps as `folio run`, in a namespace of its own. Run it again to continue |
| Score an experiment | `folio score E1`, with `--quick-check` for five questions | Totals, and the IDs of incomplete questions with their cause |
| Remove a filing | `folio remove FILE --by PERSON` | Its passages are deleted from Pinecone, and who asked is recorded |

## Run summary

Each file shows one result:

| Result | Also shown |
|---|---|
| Succeeded | Passages sent and confirmed, flags, time taken |
| Skipped | The reason: "Already processed with these settings" |
| Failed | The step where it stopped, the reason and what to do next |
| Needs review | The step where it stopped and the reason. If no company was found, also the command that confirms it |

## Step messages

The command and the page show one message for each step of a filing, with the step number, name and main counts. Both
read the same run records and use the same wording, so they cannot disagree. The steps are those in section 1 of the
[plan](../plan.md).

| Step | Name | Main counts or result | Progress while it runs |
|---|---|---|---|
| 1 | Identify | New file, a retry, or "Known file, new settings" when the settings changed | |
| 2 | Check | Pages, and pages with text | |
| 3 | Sort | Filing type | |
| 4 | Parse | Pages read, tables and flags. Also the pages read only by the fallback parser, if any | "Page 40 of 84" |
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

extract-2022.pdf
Needs review at step 5 of 8, Chunk and label. Reason: No company was found.
Next: check the filing, then use folio confirm.

widgets-copy.pdf
Skipped at step 1 of 8, Identify. Reason: Already processed with these settings.
```

- A file that fails, is skipped or needs review shows the steps it reached, and no later ones.
- If a run stops unexpectedly, the file shows as failed at the last step recorded, with "Folio stopped unexpectedly"
  and "Run again".
- **Allowed in a message**: file names, step names, counts, times, results and reasons.
- **Never in a message**: a key, filing text, a question or a golden answer. Reasons come from Folio's own fixed
  wording. A library's error text is never shown, because it can repeat a key or filing text.

## Confirming a company

Only for a filing that needs review because no company was found (FR-073). The person checks the filing first.

```text
folio confirm extract-2022.pdf --company "Made-up Widgets, Inc." --page 12 --by "A. Person"
Recorded: Made-up Widgets, Inc., page 12. Confirmed by A. Person.
Next: folio run
```

| Case | What the command says |
|---|---|
| The name is on the page | Recorded, as above. Nothing is uploaded yet |
| The name is not on the page | Refused: "This name is not printed on page 12" |
| The page has no text | Refused: "Page 12 has no text, so the name cannot be checked" |
| There is no such page | Refused, with the number of pages |
| There is no such file | Refused: "There is no file extract-2022.pdf" |
| The name, page or person is missing | Refused, and says what is missing |
| Folio found a company itself | Refused: "Folio found the company in this filing". The found name does not change |
| The filing needs review for another reason | Refused, with that reason |
| Folio has not checked the filing yet | Refused: "Run folio run first" |
| The same confirmation is given again | "Already recorded". Nothing is added |
| A different name is confirmed before the next run | Recorded. The latest counts, and the earlier one is kept |
| The filing was already uploaded with a confirmed name | Refused: "Ask Engineering to remove the filing first" |

The command never suggests a name and sends nothing to Pinecone. In `folio status`, `folio records` and on the page, the
name is shown as "Confirmed by a person", with the person, time and page. A later run that finds a different company sends the
filing to review again: "Folio found a different company from the one confirmed".

## Experiments

`folio experiment` and `folio score` use the same lock as `folio run`. Each refusal comes before the first call to Pinecone.

| Case | What the command says |
|---|---|
| Another run is in progress | "A run is in progress. Try again when it finishes" |
| A filing has no company, or was not checked yet | Refused, with the file names and the command for the samples |
| The samples are not approved for these exact settings | Refused |
| Fewer than 25 questions are checked and ready | Refused, with the number. The same for the quick check |
| A filing is not complete in this experiment | Refused, with the file names |
| The questions do not fit the marked evidence, or are not 30 | Refused, with the IDs or the number |

The screen never shows a question, a golden answer, a figure or which questions have no answer. The full output is in
`data/experiments/` and must not be shared. Causes are read from `data/experiments/causes.toml`, written by hand:

```text
[E1]
Q7 = "Search"
```

**Samples**: the shortest, the middle and the longest filing among those with a footnote below a table. For each method, the
middle passage with a table, with a footnote and over two pages, and then passages spread evenly.

## Removing a filing

Only for Engineering (FR-040, FR-057). FILE is the name of the PDF or its file ID. The passages are deleted in every namespace
and for every settings version, also in the experiments. The PDF, the passages and the records of the work stay on this
computer.

```text
folio remove widgets-2022.pdf --by "A. Person"
Removed: widgets-2022.pdf. 310 passages deleted from Pinecone.
The PDF, the passages and the records of the work are kept on this computer.
```

| Case | What the command says |
|---|---|
| No person is given | Refused: "Who asked for this?" |
| Folio does not know the file | Refused |
| Several filings were added under this name | Refused, with their file IDs |
| The filing is not stored, or was removed before | Refused: "Nothing was removed" |
| A run is in progress | "A run is in progress. Try again when it finishes" |
| Pinecone fails, or still holds a passage | "Not removed", with the reason. Nothing is recorded. Give the command again |
| The PDF is still in the intake folder | Removed, with a warning: take it out, or the next run adds the filing again |

A confirmed company stops counting, and its record is kept. In `folio status` and on the page, the filing shows as
"Removed", with the time and who asked.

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
| A run is already in progress | "A run is in progress. Try again when it finishes". The files are saved, and nothing is started |
| The file cannot be saved, for example because the disk is full | Failed: "This file could not be saved". Nothing is left behind |
| The run cannot start | "Folio could not start the run", with the next step |
| Page closed during a run | The run continues. The result is there when the page is opened again |

Every refused file is recorded, except a file over 500 MB: the page's own limit stops it before Folio sees it.

An open page looks every second whether a run is in progress. A command therefore waits up to one second for the lock
before it says that a run is in progress.

**Page areas**: Add filings, Search, and Status and flags. The last one shows the same records as `folio status` and
`folio flags`. There are no logins, roles, server hosting or chatbot.

## Messages when Pinecone fails

| Problem | Message says | Next step given |
|---|---|---|
| Service not available | Pinecone could not be reached | Run again later |
| Key refused | Pinecone refused the key. The key is never shown | Ask the key's owner to check or replace it |
| Limit of the Pinecone plan reached | The limit of the Pinecone plan was reached | Wait for the reset, or ask Engineering |
| Folio's own limit for one run reached | The token limit for one run was reached. Everything so far is saved | Run again to continue, or ask Engineering |
| Key not set | The Pinecone key is not set in this window | Set the key, and run again |
| Any other error | Pinecone returned an error | Run again. If it fails again, ask Engineering |

An unfinished filing shows as failed, and its stored passages carry a warning until the retry succeeds.
