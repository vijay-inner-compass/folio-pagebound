# Known weaknesses

Where Folio can be wrong or incomplete (FR-050). Always check a figure on its PDF page.

## Most important for analysts

- **Folio always shows three passages, even if none answers the question.** The closest passage is not always a good one.
- **No setup is approved yet.** How often Folio finds complete evidence: to be added after scoring.
- **A table without a flag can still be wrong.** The checks find known kinds of mistakes only. They compare the table with the text
  inside the PDF, so if that text is wrong, nothing is flagged.
- **A table can show a change, but not the reason.** Look for the reason in the text of the filing.

## Filings unlike the 10 supplied ones

The label rules were written for 10 filings. Other filings may use words that the rules do not know. Folio then shows
"not stated", flags the table or sends the filing to review. The cases below are tested in
`tests/test_unfamiliar_filings.py`.

| The filing has | What Folio does | What this costs |
|---|---|---|
| No line "Exact name of registrant" | The company is accepted only if the first three pages and the headings agree on one, and name no other as often. Otherwise the filing needs review | Extracts without a cover page may need a person |
| A company name without an ending such as Inc, Corp, Ltd or Plc, and no registrant line | The name is not recognised, so the filing should need review | **Still a risk:** if the first pages and the headings both name the same customer most often, and that name has such an ending, the customer is taken as the company |
| Short years, such as "FY23" | The table is flagged and its period is "not stated", even for a column with a full year. The filing year is "not stated" if a short year is on the first three pages | Periods that a reader can see are missing from the label |
| Amounts in crore or lakh | Shown as printed, and never converted. Beside thousands, millions or billions for the same figures, the table is flagged | A search for "million" may not find them |
| "Group" instead of "Consolidated" | The scope is "not stated", and never Company | The group's figures are not labelled as Consolidated |
| "₹" or "Rs" | "₹" is INR. "Rs" is INR only if the filing mentions India. Otherwise it is shown as "Rs" | |

Still not recognised:

- Years printed as "2023-24" without "FY" are shown as 2023, without a flag.
- Years printed as "'23" are not read as a period.
- Currency codes in place of signs, such as "INR 1,234" or "USD 1,234", are not counted when finding the currency. In the
  doubt checks, "(INR 1,234)" is read as positive, so a lost bracket may not be flagged.

## A company confirmed by a person

- **The wrong company can be confirmed**, if its name is also on the page given. Folio only checks that the words are
  printed there, so part of a name is accepted too. Every passage is marked "Confirmed by a person", with the page in
  the records, so it can be checked.
- **A name without text cannot be confirmed**, for example a name that is only in a logo or on a scanned page. Choose
  another page where the name is printed as text.

## Chunking and scoring

- **Folio keeps two heading levels.** A third level counts as a sub-heading, so the section path does not show which
  sub-heading it stands under.
- **About one heading in eight is "level unclear"** in the 10 supplied filings (211 of 1,586). Most are bold, at the left
  margin, and either first on a page or in capitals. They can be the title of a statement or a sub-heading. Nothing is
  joined across them, and the main heading above them is not shown.
- **A heading that is found again can hide the main heading above it.** If its level is unclear, the sections after it do not show
  the main heading. This happens on BCB 16 and 17 and in the contracts of Atreca (pages 176 to 196).
- **A title printed at the top of three separate documents counts as a page header**, because its place is the same. The three
  certifications of Atreca (pages 196 to 198) are one example.
- **Parent-child does not show all of a long sub-section.** It shows at most 2,048 tokens around the piece that was found, and
  says so. In the 10 filings this is so for about one piece in five.
- **A heading level can be wrong without a warning.** Large type in a contract or on a signature page counts as a main
  heading, for example. The rule was checked by hand on four pages of two filings only.
- **Even-sized passages can lose the headings of a table**, because they may cut through it. Scoring reports each case.
- **A filing of 50 passages or fewer cannot be stopped halfway** with the practice stop, because it is sent in one batch.
- **A score does not check the company on its own.** The form has no field for the company, so a passage is compared with
  the company in Folio's own records for that file. A person must notice a company that is wrong there.
- **The program checks the value and the period separately, so a value under the wrong year can count as complete.** Vijay
  checks this by hand, in five questions chosen at random in each experiment (T069).

## The page

- **A file over 500 MB is refused but not recorded**, because the page's own limit stops it before Folio sees it. Folio
  refuses and records every other file over 50 MB.
- **The original page is shown as a picture.** Its text cannot be searched or copied there. Open the PDF for that.
- **Very long passages are cut short on the page**, after 30,000 characters. The page says so.
- **The two readings of a flagged table are missing for filings processed before this was added.** They appear after the
  filing is processed again.
- **A removed filing comes back at the next run** if its PDF is still in the intake folder. `folio remove` says so.

## Reading tables

- **A shaded table can be unreadable for the fallback parser (Weis 4).** pdfplumber reads each shaded row as a table of its
  own, without headings, so it cannot help when Docling is doubtful. One fix was tried and undone: it failed on its test
  page (BCB 8), and on other pages it lost dates and units from headings (BCB 25 and 27) and cut row names in half
  (Atreca 85). The table stays flagged. On 2 January 2027 Vijay Kulkarni decided not to try again.
- **Heading lines can be mixed into the first row (Weis 4).** That row then has the wrong name, so a search for it may fail.
  The table is flagged.
- **A percentage, a price, a number of years or an area can be shown in thousands.** This happens if neither its row nor its column
  names a unit that Folio knows. An example is "Return on average equity: 26.83". In the 10 filings it happens in BCB 3; CSG 46;
  Incyte 44; Medallion 3, 8, 9, 10, 11, 12, 16, 33, 39, 41, 45, 46, 47 and 52; Weis 25; Wheeler 49. **Read the unit on the PDF page.**
- **An exception other than shares or percentages is not applied to its column.** Wheeler 52 says "in thousands, except monthly
  payment", and the monthly payments are still shown in thousands. CSG 9 does the same with "except DBOs", a number of days.
- **One fix for both was tried on 2 January 2027 and undone.** It showed "not stated" for figures with decimals beside whole large
  amounts, and for columns that the exception names. It corrected most of these figures, but it also took the correct unit from
  six figures on Medallion 52: "$0.0 - 79.5" is in thousands there, because other pages give the same value as $79,500.
  The settings are frozen until the experiments are done.
- **The unit of the income statement on BCB 9 is "not stated".** The parser lost the first half of "(In Thousands". The table is
  flagged.
- **The amount of common or preferred stock on a balance sheet is often "not stated".** The row's name holds a par value and a number of
  shares, so Folio does not decide what the figure is.
- **Merged rows are not always split (Wheeler 69).** Folio splits them only if every word fits. On this page Docling lost
  some currency signs, so the last three rows, with two totals, stay merged. The table is flagged. Vijay decided the same here.
- **A heading over several columns can be cut in two (Wheeler 69).** The figures are right, but the heading of each column is
  incomplete.
- **A page that is printed sideways is not read correctly (Medallion 26).** The table is flagged.

## Types of filing

- Folio knows annual and quarterly reports. Any other type goes to a person.
- None of the 10 supplied filings is a quarterly report, so that rule was tested only with made-up text.
- An annual report with many quarterly tables may go to a person, because both types could fit.

- Scanned pages are not read. A filing with text on at least half its pages is processed, and each page without text is
  flagged.
- Only English filings are processed.

## The pilot

- **The setups are compared on the same 10 filings for which the rules were written.** New filings may give lower scores.
- **The page has no login.** Anyone who can use this computer can add filings and search.
- **Searching and adding filings need Pinecone.** Without it, only earlier searches, statuses, flags and records can be seen.
