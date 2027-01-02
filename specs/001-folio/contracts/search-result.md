# Contract: Search result

## Every search shows
- "These are the closest passages, not an answer."
- Three passages, closest first. For parent-child, each child's sub-section in the same order, at most 2,048 tokens of it.
- The known weaknesses, in a section that opens on click.
- "Not approved yet. Do not rely on these results.", until the setup is approved.

## Every passage shows
| Item | If missing |
|---|---|
| Company, file name, physical page or pages | Never missing |
| "Confirmed by a person", beside the company, when Folio did not find it itself | Nothing shown. Folio found the company |
| Period: a table shows its own periods, and text shows "Filing year" | "not stated", with the flag for tables |
| Filing date | "not stated", no flag |
| Currency, unit and scope, when it contains a figure. Each figure has the unit of its own row or column | "not stated", no flag for this alone. Easy to see |
| Original text | In full, or "This passage has been cut short" |
| Added labels | Marked "Added by Folio" |
| Kind: table or commentary | Tables add: "A table can show a change, not the reason" |
| Flag and its reason, including two units that claim the same figure | Nothing shown |
| Warning that the filing's upload is incomplete | Nothing shown |

## Actions
See the original page: a picture of it stands beside the passage. If there are several pages, the reader chooses one. The PDF
itself is not opened. See the trace: original text, added labels, pages, parser, settings version. For a
confirmed company, the trace also shows who confirmed it, when, and the page where the name is printed. Reopen an
earlier search. No action changes a passage or a flag.

## When a search or a result cannot be shown
| Case | What the page shows |
|---|---|
| No question, a question that is too long, or no filing stored yet | The reason and the next step. Nothing is sent or cut |
| Pinecone fails | The messages in [operations-workflow.md](operations-workflow.md), after about 25 seconds at most |
| The result is not in the records on this computer | A warning with the record ID. The other results still show |
| The original page cannot be drawn | A warning. The passage still shows |
| The filing of an earlier search was removed | A warning beside the result |
