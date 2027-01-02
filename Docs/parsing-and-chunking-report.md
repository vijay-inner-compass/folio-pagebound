# Parsing and chunking report

This report explains how Folio reads a filing and cuts it into passages, what was compared, and what was rejected. Pages are
physical PDF pages. No figures from the filings are given here.

**Status on 2 January 2027.** Two parts are still to be added:

- Vijay Kulkarni's own explanation of the heading rule
- the scores of the chunking methods, after all 25 answerable questions are marked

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
| File | `Wheeler_REIT_Annual_Report.pdf` | `Weis_Markets_Financial_Research_Extract_source_pages_13-43.pdf` |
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

## Changes after the first reading of the samples

Vijay Kulkarni read the samples on 2 January 2027, did not approve them, and approved five changes before any experiment upload or
score. Each had one attempt. The parser check gives the same results as before.

| Change | What it does | Effect on the 10 filings |
|---|---|---|
| Repeated headings | A heading is a page header only in nearly the same place, at the top or bottom, on three or more pages | 17 headings are sections again, in ARCA, Armadale, Atreca, BCB, Medallion and Trinity |
| Line above footnotes | A line of underscores or dashes does not part a table from its notes | 24 footnotes linked to 11 tables of BCB |
| Split unit | "(In" and "Thousands)" in neighbouring headings are joined | BCB 29 now shows "In Thousands". BCB 9 has only the second half, so it is flagged |
| Long sub-sections | At most 2,048 tokens are shown, around the piece that was found | See below |
| Long titles | Cut at a whole word | Labels no longer start in the middle of a word |

Flags: 172 before and 173 after. The new one is BCB 9, "unit in the headings is not clear". No flag was removed.

**Units with an exception** (approved the same day, after a fault found while checking the changes above): in "in thousands,
except per share data", the exception was taken as the unit of every figure. The units changed in 26 of the 461 tables:
ARCA 52, 53, 54; Armadale 41; Atreca 82, 83, 85, 103; BCB 8, 9, 11, 18; CSG 19, 34, 41; Incyte 17, 18, 21, 50; Medallion 12, 42;
Trinity 19, 48; Weis 15; Wheeler 37, 39. Flags went from 173 to 169. Four flags "two units claim the same figure" are gone
(ARCA 52 and 53, BCB 9 and 11), because the wrong unit had caused them. BCB 9 keeps its flag about the unit headings.
The parser check gives the same results.

**A further fix was tried and undone.** It showed "not stated" for figures with decimals beside whole large amounts, and for columns
that the exception names. It changed 320 figures in 22 tables. Most had a wrong unit before, but six on Medallion 52 had the correct one.
Vijay's rule was to undo the fix if it makes any correct unit wrong. The pages are listed in the
[known weaknesses](known-weaknesses.md).

**Approval.** Vijay Kulkarni approved the new samples on 2 January 2027, for the four settings versions in the table below. The
settings are frozen until the experiments are done. Anything found later is recorded as a known weakness.

## The three chunking methods

A filing is too long to search as one text, so it is cut into passages. Each method cuts it in another way.

| | Even-sized | Structure-aware | Parent-child |
|---|---|---|---|
| A new passage starts | After 512 tokens, with 64 tokens repeated | At each heading or table | At each paragraph or table |
| Small pieces, under 50 tokens | Not treated apart | Joined, but only under the same main heading | Not joined |
| Tables | Can be cut | Kept whole | Kept whole |
| What is searched | The passage | The passage | One paragraph or table |
| What the reader sees | The same passage | The same passage | The sub-section around it, up to 2,048 tokens |
| Strength | Simple, and the baseline to compare with | A table keeps its headings, units and footnotes | Exact search, with more text around the result |
| Cost | A figure can lose its headings | More passages, of very different sizes | Most passages, and the most text to read |

Structure-aware and parent-child share these rules:

- **Tables** are split only if they are too large for the embedding model, and then by rows. Each part repeats the headings and
  keeps the footnotes that its rows use.
- **Long text** is split between paragraphs, and a single long paragraph between sentences.
- **A heading with an unclear level** starts a new passage, and nothing is joined across it.
- **Table passages are the same** in both methods, so the scores differ only through the text and what is shown.

Labels such as company, period, unit and section are added to each passage and kept apart from the original text.

**The four experiments.** Each changes one thing, so that its effect can be seen:

| Experiment | Method | Labels searched | Settings version | Complete evidence, of 25 |
|---|---|---|---|---|
| E1 | Even-sized | No | `63e04d2d32` | To be added |
| E2 | Even-sized | Yes | `5427c45049` | To be added |
| E3 | Structure-aware | Yes | `4103cc2c36` | To be added |
| E4 | Parent-child | Yes | `3eda72c5ff` | To be added |

**Tokens shown to the reader**, as Folio estimates them, without labels. Each passage that a search can find counts once:

| Method | Passages | Average | Largest |
|---|---|---|---|
| Even-sized (E1 and E2) | 1,769 | 430 | 512 |
| Structure-aware (E3) | 2,831 | 256 | 1,545 |
| Parent-child (E4) | 5,864 | 941 | 2,048 |
| Parent-child before the limit | 5,864 | 1,294 | 7,671 |

With the limit, 1,185 of the 5,864 pieces show only a part of their sub-section.

## Rejected options

| Option | Why it was rejected |
|---|---|
| An online parser | Filing text may go only to Pinecone (rule IX) |
| pdfplumber as the default parser | It read 4 of the 12 checked values correctly, and Docling read 8 |
| Reading text from pictures (OCR) | Outside the pilot. Pages without text are flagged |
| Correcting a doubtful table without saying so | A wrong repair looks the same as a right one. Split rows are always flagged |
| Joining the shaded rows of a table | It failed on its test page and harmed three other pages |
| Joining tables on two pages because they look alike | It would be a guess. Folio needs a repeated title or the word "continued" |
| "Not stated" for more unclear units | It took the correct unit from six figures |
| Semantic chunking | It cuts where the topic changes between sentences, and tables have few sentences |
| Showing the whole sub-section, however long | The longest had 7,671 tokens, too much to check quickly |
| Joining small pieces across an unclear heading | Text from two sections could be mixed |

The chosen chunking method, and why the others were not chosen: to be added after scoring.
