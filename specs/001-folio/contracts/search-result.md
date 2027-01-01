# Contract: Search result

## Every search shows
- "These are the closest passages, not an answer."
- Three passages, closest first. For parent-child, each child's sub-section in the same order.
- A link to the known weaknesses.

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
Open the PDF at the page. See the trace: original text, added labels, pages, parser, settings version. For a
confirmed company, the trace also shows who confirmed it, when, and the page where the name is printed. Reopen an
earlier search. No action changes a passage or a flag.
