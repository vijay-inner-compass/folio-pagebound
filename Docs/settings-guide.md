# Settings guide

This guide explains the files in `config/`. JSON files cannot hold comments, so the reasons are here. A test fails if a
main setting is missing from this guide.

## Before you change anything

- Folio makes a **settings version** from the rules that affect passages, and from the code for those rules. A new
  version means that every filing is processed again, and new records replace the old ones.
- **The parsing settings are final since 2 January 2027** (version `5427c45049`, after the changes that Vijay approved when reading the samples). They are frozen until the experiments are done: anything found is recorded as a known weakness. After that, ask Vijay Kulkarni before any change that gives a
  new version.
- A new version is not approved. Analysts cannot rely on it until Vijay Kulkarni approves it (FR-049).
- `approval`, `samples_approval`, `limits`, `index` and `search` do not change the version, because they do not change any passage.

## `settings.json`

| Setting | Meaning | Why this value |
|---|---|---|
| `embedding` | The model that turns text into numbers, the size of its output, and the most tokens it takes | Approved on 2027-01-01. It must stay the same in every experiment (FR-048). Longer text gives an error, so nothing is cut silently |
| `index` | The Pinecone index: name, how closeness is measured, and where it is | `us-east-1` is the only region on the free plan |
| `search` | How many passages a search shows | Three, by rule VIII |
| `limits` | `tokens_per_run` stops a run before it uses too much of the monthly allowance. `upload_megabytes` is the largest file the page accepts | 500,000 until E1 is measured (Q5). 50 MB, because the largest supplied filing is 1.6 MB (Q21) |
| `approval` | Who approved which settings version, and when. `null` means "Not approved yet" | Only Vijay fills this in: `settings_version`, `approved_by` and `date`. It stops counting when a rule changes |
| `samples_approval` | Who read and approved the sample passages, and for which settings versions. `null` means that no experiment may be uploaded | Only Vijay fills this in: `settings_versions`, `approved_by` and `date`. `folio experiment --samples` shows the versions. It stops counting when a rule changes |
| `default` | The parser, the fallback parser, the chunking method and the labels for every filing | Even-sized with labels, until the experiments show what is better |
| `filing_types` | For each type: `recognition`, the rules that recognise it, and `different_settings`, if it needs any | A type gets different settings only if they lead by more than one question (FR-032). See "Inside `recognition`" |

### Inside `default`

| Setting | Meaning | Why this value |
|---|---|---|
| `parser`, `fallback_parser` | Who reads the pages first, and who reads them if that fails or a table is doubtful | Docling, then pdfplumber. Approved by Vijay on 2027-01-02 (T055) |
| `chunking.method` | `even`, `structure` or `parent_child` | See plan section 3 |
| `chunking.size` | The most tokens in a passage of text | 512 (Q4) |
| `chunking.overlap` | Tokens repeated from the passage before. Only for `even` | 64 (Q4), so that a sentence at a cut is whole in one of the two |
| `chunking.very_small` | Pieces below this size are joined, but only under the same main heading. Only for `structure` | 50 (Q4) |
| `chunking.shown` | The most tokens of a sub-section that a reader sees, around the piece that was found. Only for `parent_child` | 2,048. Approved by Vijay on 2027-01-02, before any score. The longest sub-section had 7,671 |
| `labels.embedded` | Whether the labels are sent to the model with the text. They are always stored and shown | `false` only in E1, to measure what labels add (FR-029) |

### Inside `recognition`

A filing has a type if every sign in `needs` is there, and none in `never`. If no type fits, or both do, a person looks
at it. Each sign has a `pattern` (the words to look for), `first_pages` (`null` means the whole filing) and `at_least`
(how often the words must appear). Changing a sign gives a new settings version.

| Type | Sign | Why this value |
|---|---|---|
| Annual | "annual report" once | It is in all 10 supplied filings |
| Annual | "year ended" 5 times | The lowest count in the 10 filings is 11 |
| Annual, never | "quarterly period ended" on the first 3 pages | The cover of a quarterly report says this. None of the 10 does |
| Annual, never | "three, six or nine months ended" 20 times | The highest count in the 10 filings is 2 |
| Quarterly | "quarterly report", "quarterly period ended" or "10-Q" on the first 3 pages | Annual reports rarely name one so early. Two of the 10 do, so the next sign is needed too |
| Quarterly | "three, six or nine months ended" 3 times | **Tested only with made-up text.** None of the 10 filings is quarterly |

## `.streamlit/config.toml`

The settings of the local page: its address, its own upload limit and its colours. The reasons are in the file, because it can
hold comments. These settings do not change the settings version. Keep the address `127.0.0.1`, so that only this
computer can open the page (FR-044).

## `experiments.json`

Each experiment uses `settings.json`, with its own `chunking` and `labels` in place of the default. Nothing else may
differ, so that the comparison is fair (FR-031). Each has its own settings version.

| Experiment | What it is | Compared with |
|---|---|---|
| `E1` | Even-sized, labels not embedded | The baseline |
| `E2` | Even-sized, labels embedded | E1, to show the effect of labels |
| `E3` | Structure-aware, labels embedded | E2, to show the effect of structure |
| `E4` | Parent-child, labels embedded | E2 and E3, to show the effect of searching small and showing more |
