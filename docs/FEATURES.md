# parakh.ai features

## Operator CLI

| Command | What it does | Limits |
|---|---|---|
| `parakh inbox --symbol <NSE symbol>` | Sorts one company's filings from `data/inbox/` into `data/raw/<SYMBOL>/` and records each one (source URL, sha256) in `data/manifest.csv`. | Recognises only BSE downloads: March-quarter Integrated Filing (Finance) pages saved from Chrome as "Webpage, Complete", and annual-report PDFs that start with the exchange cover letter. Files for another company, or unrecognised files, stay in the inbox. |
| `parakh ingest` | Loads every file in `data/manifest.csv` into Postgres: a `documents` row each, the XBRL figures into `xbrl_facts`, and annual reports cut into passages (`chunks`), each with its page and section heading; then embeds every passage that has no embedding yet, locally on the iGPU (mxbai-embed-large-v1, 768 dimensions). Safe to re-run: files already loaded (same sha256) are skipped, and embedding carries on where it stopped. | Embedding needs the model exported to `data/models/` first; without it, passages load but stay unembedded. Passages longer than 512 tokens (about 8%) are embedded from their start only. Table layout in the PDFs is lost. XBRL figures broken down by segment or related party are skipped. Companies must be listed in `parakh.ingest.COMPANIES`. Stops if a file no longer matches its manifest sha256. |
| `parakh ask "<question>" [--mode hybrid\|vector]` | Answers a question from the loaded filings with one Gemini call. Prints the answer with `[n]` citations, the XBRL figures it used (in Rs crore), what the filings don't answer, and each cited source: the annual-report page (with the quoted words and a link to `#page=N`) or the XBRL concept and filing. Ends with the model version, tokens and seconds. | Needs `GEMINI_API_KEY`. Companies and years are read from the question by pattern matching: an unusual company name or year format widens the search to everything. Only a fixed set of 33 headline figures is offered; segment figures are not loaded. One call, no checking step: citations are not verified at answer time (`parakh eval` measures them). About 10 s to load the embedding model on each run. |

## Web app

| Page | What it does | Limits |
|---|---|---|
| `/` | Landing page: tagline, question box, link to coverage. | — |
| `/ask?q=<question>` | Asking from the home page glides the question box to the top of the answer page, which stays dark (a lighter dusk). The box stays pinned above the answer while scrolling. Shows an answer: text with numbered citation chips (each opens the quoted passage or XBRL figure and highlights its source card), a figures table (company, FY, standalone/consolidated, item, ₹ crore), a "not found in the filings" list, and the sources. On phones the sources open in a bottom sheet. With no `q`, shows the question box and example questions. | No backend yet: every question gets the one sample answer (TCS and Infosys, FY25–FY26), with a note when the question differs. Citation links open the BSE document, not a page viewer with highlighting. |
| `/coverage` | Lists the 60 filings in `data/manifest.csv` by sector and company, with FY25/FY26 tabs, each linked to its BSE source. | Built from the manifest at build time; a new filing appears only after a rebuild. |

