# Parsing and chunking report

This report is not finished. T075 completes it. Pages are physical PDF pages. No figures from the filings are given here.

## The heading rule (T053)

*To be written by Vijay Kulkarni: how the rule works, in their own words.* An AI assistant wrote the rule. It gives the
expected level for all 12 headings written down by hand for Medallion 28-29 and Armadale 32-33.

## The parsers

**Decision by Vijay Kulkarni on 2 January 2027 (T055):** Docling is the default parser, and pdfplumber is the fallback.

Values written down by hand that each parser read correctly:

| Page | Docling | pdfplumber |
|---|---|---|
| Medallion 45 | 3 of 3 | 2 of 3 |
| Wheeler 69 | 0 of 3 | 0 of 3 |
| Incyte 42-43 | 1 of 1 | 0 of 1 |
| Armadale 23 | 1 of 1 | 1 of 1 |
| Armadale 24 | 1 of 1 | 1 of 1 |
| Weis 4 | 2 of 3 | 0 of 3 |
| **Total** | **8 of 12** | **4 of 12** |

Both parsers also read the two footnotes written down for Medallion 45. Reading order and the table on Medallion 28 were not
compared, because no expected values were written down.

The parser check gave the same result for every value before and after the fix below.

## Two parsing failures (T055 and T056)

Rules set before the work: one attempt for each failure; every value comes from the page's own text; a changed table keeps its
flag; a fix that fails on its test page or harms another page is undone.

| | Failure 1 | Failure 2 |
|---|---|---|
| Shown on | Wheeler 69 | Weis 4 |
| What goes wrong | Docling merges printed rows, so several amounts share one cell | pdfplumber reads each shaded row as a table of its own, without headings |
| Fix tried | Split the row into its printed lines, if every word and number fits | Join the shaded rows into one table |
| On its test page | CSG 19: passed | BCB 8: failed. Two tables were made, and the second had no headings |
| On other pages | Also correct on BCB 8, BCB 11 and Trinity 51. No page was harmed | Harmed BCB 25, BCB 27 and Atreca 85 |
| On the page where it was found | Not solved: Docling lost currency signs there, so not every word fits | Solved, but the fix was undone |
| **Result** | **Kept** | **Undone. Known weakness** |

**Decision by Vijay Kulkarni on 2 January 2027:** no second attempt. Both stay known weaknesses, and the parsing settings are
final.

## Flags before and after

| Filing | Before | After | New flags |
|---|---|---|---|
| ARCA | 20 | 20 | |
| Armadale | 6 | 6 | |
| Atreca | 9 | 9 | |
| BCB | 39 | 41 | Rebuilt: pages 8 and 11 |
| CSG | 6 | 7 | Rebuilt: page 19 |
| Incyte | 9 | 9 | |
| Medallion | 33 | 33 | |
| Trinity | 10 | 11 | Rebuilt: page 51 |
| Weis | 4 | 4 | |
| Wheeler | 32 | 32 | |
| **Total** | **168** | **172** | **4** |

No flag was removed. No table changed without the flag "table rebuilt by Folio from the words on the page".
