# Contract: Scoring rules

**Status**: Approved by Vijay Kulkarni on 2027-01-01, before any experiment (rule V, FR-030). The rules for wrong scope and for a
figure's own unit were added and approved the same day, also before any experiment. Any change after the first
experiment means scoring every experiment again.

## Before scoring
The golden dataset gives source pages and a summary of the evidence, not the exact text. So, for each of the 25
answerable questions, a person checks the filing and marks the smallest sufficient evidence: the exact text and figures, with
company, file, pages, period, the figure's own unit, and scope when the filing states it.

## Measures for the 25 answerable questions
| Measure | Scored yes when |
|---|---|
| Hit Rate@3 | At least one of the three passages contains a marked piece of evidence from the right file |
| Evidence completeness | The three together contain every marked value, period, unit and context item. Signs and brackets must match |
| Source-page accuracy | Company, file and pages match the marked evidence for every passage that supplies it |

- "Passage" means what the reader sees: the chunk, or for parent-child the sub-section, up to 2,048 tokens of it.
- **Parent-child, long sub-sections** (approved by Vijay Kulkarni on 2027-01-02, before any score): at most 2,048 tokens are shown,
  around the child that was found. The cut is between paragraphs or tables, and never inside a table. A table and its
  footnotes stay together. The reader is told that it is cut. Text that is not shown earns no credit. Tokens are Folio's own
  estimate, and the labels are not counted.
- Labels shown with a passage count as context. Values must be in the original text.
- A unit earns credit only if it is shown as the figure's own unit. A label that lists several units is not enough.
- Parent-child also gets each score on the child alone. That score is reported but does not decide the winner.
- **Misleading match**: a passage on the same topic but from the wrong company, period, segment or scope, such as Company
  instead of Consolidated, or a forecast shown for a question about a fact. The program finds wrong company and
  period, and wrong scope when both scopes are stated. A person marks the rest.

### How the program applies these rules
Approved by Vijay Kulkarni on 2027-01-02, before any scoring: most with the build plan, and the last five the same day.

- **Contains a piece of evidence** (a hit): a passage from the right file whose original text holds every value of one
  marked piece, with the same signs and brackets.
- **Complete**: every value, period, unit, scope and context item of every piece is found in the passages from the right file.
  "Not stated" needs nothing.
- **Own unit**: the unit of the value's row or column, or else the table's main unit. In text, the unit must stand in the
  same sentence. The same value with two units in one table earns no credit.
- **Source pages**: every passage that contains a piece has the right company and at least one marked page, and together
  they cover all marked pages.
- **Misleading, found by the program**: a company that is not in the evidence; the right company with stated periods, none
  of which match; or another scope when both are stated.
- **Breaks the evidence rules** (plan Q7): an even-sized passage gives a marked table value, on a marked page, without the
  headings of that table.
- "Filing year" in a label earns no credit for a period, because it is not the period of the figure.
- The word "Company" in a label earns no credit for the scope. Only the scope that Folio found does.
- A currency sign is not part of a value, because a parser may put it in a cell of its own. "$(5)" and
  "(5)" are the same, and "(5)" and "5" are not.
- "In thousands" and "$000s" are the same unit. A unit without a scale, such as "$", fits only a figure
  without a scale.
- A period may be worded longer or shorter. A bare year matches any date in that year, when looking for
  misleading periods.

## The 5 unanswerable questions
A person reviews the three passages and records misleading matches. These are reported separately.

## Cause of every incomplete answer
| Cause | Use when |
|---|---|
| Parsing | The evidence is wrong or missing in the parsed text |
| Chunking | It was parsed correctly, but split or separated from its context |
| Labelling | A label is wrong or missing |
| Search | A complete passage exists, but was not in the top three |
| Golden answer in doubt | The filing disagrees with the golden answer. Vijay confirms |

Check in this order and record the first that applies, except that a doubtful golden answer is checked first.

## Choosing
1. Remove any setup that breaks the evidence rules (plan Q7).
2. Rank by completeness.
3. If the top two are within one question, choose the simpler and more reliable. Simplest first: even-sized,
   structure-aware, parent-child. Every setup within one question of the best counts as tied. Between the two even-sized
   setups, the more complete one is chosen, and if they are equal, the one without embedded labels.
4. Record the trade-off and the rejected options.
5. Use a different setup for one filing type only if it leads by more than one question for that type.

Vijay checks a sample of scores by hand: 5 questions in each experiment, chosen at random.
