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

- "Passage" means what the reader sees: the chunk, or the sub-section for parent-child.
- Labels shown with a passage count as context. Values must be in the original text.
- A unit earns credit only if it is shown as the figure's own unit. A label that lists several units is not enough.
- Parent-child also gets each score on the child alone. That score is reported but does not decide the winner.
- **Misleading match**: a passage on the same topic but from the wrong company, period, segment or scope, such as Company
  instead of Consolidated, or a forecast shown for a question about a fact. The program finds wrong company and
  period, and wrong scope when both scopes are stated. A person marks the rest.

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
   structure-aware, parent-child.
4. Record the trade-off and the rejected options.
5. Use a different setup for one filing type only if it leads by more than one question for that type.

Vijay checks a sample of scores by hand: 5 questions in each experiment, chosen at random.
