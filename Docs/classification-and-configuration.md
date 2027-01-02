# Classification and configuration

How Folio decides what kind of filing it has, and which settings it then uses. For Engineering, and for anyone who reviews
these choices. The meaning of each setting is in the [settings guide](settings-guide.md).

## The types

| Type | Tested on |
|---|---|
| Annual report | The 10 supplied filings. Folio recognises all 10 |
| Quarterly report | **Made-up text only.** None of the 10 filings is quarterly |
| Anything else | Not processed. A person looks at it |

Filings are sorted by the form of the document, not by industry or company. A bank and a software company both file annual
reports, and the same parser reads both. Decided by Vijay Kulkarni on 1 January 2027 (plan, Q2).

## How a type is recognised

Folio reads the text of the filing. The file name does not count, because anyone can change it.

1. **Is it in English?** At least 15 in 100 words must be common English words. If not, a person looks at it.
2. **Which type fits?** A type fits if every sign it needs is there, and no sign that rules it out.
3. **Does exactly one type fit?** If none fits, or both do, a person looks at it. Folio never picks the nearest type.

| Type | Sign | Needed | Found in the 10 filings |
|---|---|---|---|
| Annual | "annual report" | At least 1 | 1 to 38 |
| Annual | "year ended" or "years ended" | At least 5 | 11 to 136 |
| Annual | "quarterly period ended" on the first 3 pages | None | 0 |
| Annual | "three, six or nine months ended" | Fewer than 20 | 0 to 2 |
| Quarterly | "quarterly report", "quarterly period ended" or "10-Q" on the first 3 pages | At least 1 | 0 or 1 |
| Quarterly | "three, six or nine months ended" | At least 3 | 0 to 2 |

Both quarterly signs are needed. ARCA and Weis name a quarterly report once on their first pages, but they are annual reports.

## Which settings a type gets

Both types use the same settings today:

| Setting | Value | Status |
|---|---|---|
| Parser | Docling | Approved by Vijay Kulkarni on 2 January 2027 |
| Fallback parser | pdfplumber | Approved with the parser |
| Chunking | Even-sized, 512 tokens, 64 overlap | **Starting point only.** The experiments decide |
| Labels | Sent to the model with the text | **Starting point only.** The experiments decide |

A type gets its own settings only if another setup leads for it by more than one question (FR-032). Otherwise a difference
of one question, which may be chance, would decide. With 10 annual reports, the experiments cannot show what is best for
quarterly reports.

**Results by setup: to be added** after scoring.

## Where this is kept

Folio has no separate manifest file. The same information is in two places:

| What | Where |
|---|---|
| The types, their signs and their settings | `config/settings.json`, in Git |
| Each filing: its ID, names, type, company, settings version, status and runs | The records on this computer. See them with `folio status` and `folio records` |

**Settings version.** Folio makes a short code from the rules that shape a passage and from the code behind them. Any change
gives a new version, so every passage shows which rules made it. The version is now `5427c45049`.

**The parsing settings are final since 2 January 2027**, by decision of Vijay Kulkarni. They are frozen until
the experiments are done: anything found is recorded as a known weakness. After that, ask Vijay before any change that gives a new version. It means that every filing is processed again, and that an approval no longer counts.

**Approval.** Until Vijay approves a version, passages go to a place called `trial`, and the page says "Not approved yet. Do not
rely on these results."

## Adding a type later

1. Collect real filings of that type.
2. Write its signs in `config/settings.json`, and explain them in the settings guide.
3. Test that the 10 annual reports are still recognised, and that no filing fits two types.
4. Ask Vijay for approval, because the settings version changes.

## Code and tests

| Part | File |
|---|---|
| Sorting | [sort.py](../src/folio/intake/sort.py), tested in [test_intake.py](../tests/test_intake.py) |
| Settings and version | [settings.py](../src/folio/settings.py), tested in [test_settings.py](../tests/test_settings.py) |
| Types and signs | [settings.json](../config/settings.json) |
