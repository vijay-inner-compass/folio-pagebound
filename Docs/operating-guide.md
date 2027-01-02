# Operating guide and decision memo

Part 1 is for Research Operations: no code is needed. Part 2 is the decision memo for the pilot.

# Part 1: Operating guide

## Before you start

1. Open PowerShell 7 in the Folio folder, and type `.venv\Scripts\Activate.ps1`.
2. Set the Pinecone key. What you type is not shown, and the key is kept only in this window:

   ```powershell
   $env:PINECONE_API_KEY = Read-Host "Pinecone key" -MaskInput
   ```

3. Open the page with `folio page`. Keep the window open. Ctrl+C closes the page, and a run in progress continues.

The page opens only on this computer. It has no login, so anyone who can use this computer can use it.

## Adding filings

| On the page | With commands |
|---|---|
| Open "Add filings", choose one or more PDFs and press Process | Put the PDFs in `data/intake/`, then type `folio run` |

Both do the same work. Files that failed or are still waiting are processed too. The largest file the page accepts is 50 MB.
If a name is already used, the page saves the file under a new name.

**The cut-off is 6 pm.** A filing added by 6 pm must be ready before the next morning call. Check the result the same evening,
so that there is time to solve a problem.

| Time | Measured |
|---|---|
| Reading the pages only, for one filing of 31 to 198 pages | 1 to 5 minutes |
| Everything, for each filing | **To be added** after the live run (T073) |

## Reading the result

See it on the page under "Status and flags", or type `folio status`.

| Result | Meaning | What to do |
|---|---|---|
| Succeeded | Every passage was sent and confirmed | Look at the flags |
| Skipped | Already processed with these settings | Nothing |
| Failed | It stopped, and may work next time | Follow the line "Next", then run again |
| Needs review | A person must look at the filing | See "Needs review" below |

**Flags** mark a page or table that may be wrong. See them on the page beside the original, or type `folio flags`. A flag does
not stop the filing. It tells the analyst to check the PDF.

## Running again

Type `folio run`, or press Process. This is always safe: finished filings are skipped, and nothing is added twice. Folio
continues from what it saved. Until a failed upload is finished, its search results carry a warning.

Leave a failed PDF in `data/intake/`. Folio can only process files that are there.

## Needs review

| Reason | What to do |
|---|---|
| This file is not a PDF | Add the filing as a PDF |
| This file is damaged and cannot be opened | Ask for a new copy |
| This file has a password | Ask for a copy without one |
| More than half the pages have no text | It is probably scanned. Ask for a copy with text |
| The filing does not seem to be in English | Check it, and ask Engineering |
| The type of filing is not known | Check it, and ask Engineering. Folio knows annual and quarterly reports |
| No company was found | Confirm the company, as below |
| Folio found a different company from the one confirmed | Check it, and ask Engineering |

### Confirming a company

1. Open the PDF and find a page where the company's name is printed as text. **Check that it is the company that made the
   filing**, and not a customer or an auditor. Folio only checks that the name is on the page.
2. Type the command. N is the page of the PDF, counted from 1, not the number printed on the page:

   ```text
   folio confirm "widgets-2022.pdf" --company "Made-up Widgets, Inc." --page 2 --by "Your Name"
   ```

3. Type `folio run`.

Results then say "Confirmed by a person". If you made a mistake, confirm again before the next run. After an upload, ask
Engineering to remove the filing first.

## When Folio shows a problem

| Message | What to do |
|---|---|
| A run is in progress | Wait until it finishes |
| This file could not be opened | Close it in other programs, and run again |
| The Pinecone key is not set in this window | Set the key, as in "Before you start" |
| Pinecone refused the key | Ask the key's owner to check or replace it |
| Pinecone could not be reached | Run again later |
| The limit of the Pinecone plan was reached | Wait until it is reset, or ask Engineering |
| The token limit for one run was reached | Run again. Folio continues where it stopped |
| Not every passage was confirmed by Pinecone | Run again later |
| Folio stopped unexpectedly | Run again. If it stops again, ask Engineering |
| A page with text could not be read, or a passage is too long | Ask Engineering |

## Replacing a leaked key

The key's owner does this. Do it at once, even if you are not sure that the key was seen. Deleting the message or file that
showed the key is not enough.

1. In the Pinecone console, **delete the old key**. Do not wait for a run to finish. It will fail safely and can be continued.
2. Make a new key for the same project.
3. Close every window where the old key was set, and the page. Open a new window and set the new key.
4. Process a new filing, or search on the page. If it works, the new key is right. A run that only skips files does not use the
   key.
5. Check the usage in the Pinecone console for anything that you did not do. Tell Vijay Kulkarni about the leak.

Never put a key in a file, a message, a screenshot or Git. Folio does not show or save it.

## Records

Type `folio records` to see every run, AI model call, upload, refused file, confirmed company and removal. It shows no key, no
typed question and no full text of a filing.

- Searches are kept in a file of their own, because a typed question is private. They are on the page under "Earlier searches".
- **Delete no records.** They are kept until Vijay Kulkarni approves their deletion.

## For Engineering

| Task | Command |
|---|---|
| Practise a failed upload | `folio run --practice-stop 1`, then `folio run` |
| Remove a filing from Pinecone | `folio remove "widgets-2022.pdf" --by "Who asked"` |

Before removing a filing, take its PDF out of `data/intake/`. Otherwise the next run adds it again. The removal is recorded, and
the PDF and the records stay on this computer.

Details that libraries report are in `data/live/logs/library.log`: where and what kind of error, without the library's words.

# Part 2: Decision memo

**Date:** 2 January 2027. **Decision owner:** Vijay Kulkarni. **Status: no setup is approved yet.**

## The decision to make

Which chunking method and labels should Folio use for analysts?

| Setup | Complete evidence, of 25 | Hit Rate@3 | Source pages right |
|---|---|---|---|
| E1: even-sized, without labels | To be added | To be added | To be added |
| E2: even-sized, with labels | To be added | To be added | To be added |
| E3: structure-aware, with labels | To be added | To be added | To be added |
| E4: parent-child, with labels | To be added | To be added | To be added |

- **Target:** complete evidence for at least 18 of 25 questions.
- **Recommendation and trade-off:** to be added by Vijay after scoring (T072).
- **Until then:** analysts must not rely on the results. The page says so.

## Already decided

| Decision | Why | Date |
|---|---|---|
| Docling reads first, and pdfplumber is the fallback | Docling read 8 of 12 checked values correctly, and pdfplumber 4 | 2 January 2027 |
| Merged table rows are split, always with a flag | It worked on the test page and harmed no other page | 2 January 2027 |
| Shaded tables are not repaired | The fix failed on its test page and harmed three others | 2 January 2027 |
| The sample passages are approved | Vijay Kulkarni read 45 passages from 3 filings. The first reading led to five changes, and the new samples were approved | 2 January 2027 |
| Experiment uploads may run before the evidence is marked | An upload shows no results. All 25 questions must be marked before any search or score | 2 January 2027 |
| The parsing settings are final | The samples and the experiments must use the same rules | 2 January 2027 |
| `llama-text-embed-v2` turns text into numbers | It takes the largest tables, by estimate, and keeps filings in one outside service. It was not compared with other models | 1 January 2027 |
| A person confirms a company that Folio cannot find | Every result must name its company, and a guess could be wrong | 1 January 2027 |

## What Folio supports

- Annual reports in English, as PDFs with text. Tested on 10.
- Extracts from annual reports. If no company is found, a person confirms it.
- Quarterly reports, but tested only with made-up text.

A person is needed for scanned files, other languages, other types of filing, a missing company and every flagged table.

Folio finds passages. It does not write answers, and it shows the three closest passages even if none of them answers the
question. Its limits are in the [known weaknesses](known-weaknesses.md).

## Before real client use

1. The client agrees that the text of filings and typed questions go to Pinecone in the United States.
2. The client is told how AI coding assistants were used in development, including the breach described in the
   [README](../README.md).
3. A privacy review looks at the names of people in the filings.
4. The client decides whether the page needs logins. They are not part of the pilot.
5. Folio is tested on real quarterly reports, if the client needs them.
