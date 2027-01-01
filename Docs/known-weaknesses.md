# Known weaknesses

Where Folio can be wrong or incomplete (FR-050). Always check a figure on its PDF page.

This list is not finished. It is completed with the operating guide (T078).

## Filings unlike the 10 supplied ones

The label rules were written for 10 filings. Other filings may use words that the rules do not know. Folio then shows
"not stated", flags the table or sends the filing to review. It does not guess. The cases below are tested in
`tests/test_unfamiliar_filings.py`.

| The filing has | What Folio does | What this costs |
|---|---|---|
| No line "Exact name of registrant" | The filing needs review, even if its name is clear to a reader | UK and Indian reports, and extracts without a cover page, always need a person |
| Headings that name another company as often as its own, or more often | The filing needs review | A filing with many customer names in its headings needs a person |
| Short years, such as "FY23" | The table is flagged and its period is "not stated", even for a column with a full year. The filing year is "not stated" if a short year is on the first three pages | Periods that a reader can see are missing from the label |
| Amounts in crore or lakh | Shown as printed, and never converted. Beside thousands, millions or billions for the same figures, the table is flagged | A search for "million" may not find them |
| "Group" instead of "Consolidated" | The scope is "not stated", and never Company | The group's figures are not labelled as Consolidated |
| "₹" or "Rs" | "₹" is INR. "Rs" is INR only if the filing mentions India. Otherwise it is shown as "Rs" | |

Still not recognised:

- Years printed as "2023-24" without "FY" are shown as 2023, without a flag.
- Years printed as "'23" are not read as a period.
- Currency codes in place of signs, such as "INR 1,234" or "USD 1,234", are not counted when finding the currency. In the
  doubt checks, "(INR 1,234)" is read as positive, so a lost bracket may not be flagged.
