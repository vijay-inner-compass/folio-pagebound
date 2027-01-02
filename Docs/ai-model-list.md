# AI models and outside services

Every AI model that Folio uses, where it runs and what it receives (FR-046). Checked against the code on 2 January 2027.

**No AI model writes, explains or judges a financial figure.** Folio has no chatbot and writes no answers. Figures come from the
text inside the PDF.

## AI models in Folio

| Model | Purpose | Where it runs | What it receives |
|---|---|---|---|
| `docling-layout-heron` | Finds headings, paragraphs and tables on a page | This computer | Pages of the filing |
| `docling-tableformer` v2.3.0 | Finds the rows and columns of a table | This computer | Pages of the filing |
| `llama-text-embed-v2`, 1,024 numbers for each text | Turns passages and questions into numbers, so that close meanings can be found | Pinecone, United States | The text of each passage, with its labels if the setup sends them, and each typed question |

- **The Docling models can still cause a mistake.** They do not write figures, but they can put a figure in the wrong row or
  column. So Folio compares each table with the words on the page, and flags what does not match.
- **Reading text from pictures (OCR) is off.** It would let a model write figures.
- **The embedding model stays fixed.** A change means that every filing is embedded again and every experiment is repeated. Vijay
  Kulkarni approved it on 1 January 2027. It was not compared with other models.

## Done without AI

| Work | How |
|---|---|
| Reading words and their places for the checks, and the fallback for tables | pdfplumber, a program library |
| Type of filing, heading levels, company, periods, units and scope | Fixed rules in the code |
| Flags and split table rows | Fixed rules in the code |
| Scoring and comparing the setups | Fixed rules, and checks by Vijay |

## Outside services

| Service | Used for | What it receives | What it keeps |
|---|---|---|---|
| Pinecone, United States | Embedding, storing and searching | The text of passages and questions, to turn them into numbers. Then the numbers, with IDs and page numbers | In Folio's index: the numbers, IDs, page numbers, the kind of passage and whether it has footnotes. Folio does not store text there |
| Hugging Face | Downloading the two Docling models, once, during installation | No filing and no question | Nothing from Folio |

Pinecone is the only service that receives text from a filing. Vijay accepted storage in the United States for this pilot on 1
January 2027. The client must agree before real use. The usage reports of Streamlit, which draws the page, are turned off.

## Records of each use

Folio records the model, purpose, time, tokens and success of each call. See them with `folio records`. Docling's models do not
count tokens, so their records say "not applicable".

## AI in development

AI coding assistants helped to write the code, tests and documents. They are not part of Folio and do not run when it is used. They
may read only the 10 supplied public filings and output made from them. What went wrong with this rule is in the
[README](../README.md).
