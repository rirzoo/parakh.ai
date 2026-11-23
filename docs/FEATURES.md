# parakh.ai features

## Operator CLI

| Command | What it does | Limits |
|---|---|---|
| `parakh inbox --symbol <NSE symbol>` | Sorts one company's filings from `data/inbox/` into `data/raw/<SYMBOL>/` and records each one (source URL, sha256) in `data/manifest.csv`. | Recognises only BSE downloads: March-quarter Integrated Filing (Finance) pages saved from Chrome as "Webpage, Complete", and annual-report PDFs that start with the exchange cover letter. Files for another company, or unrecognised files, stay in the inbox. |

## Web app

| Page | What it does | Limits |
|---|---|---|
| `/` | Landing page: tagline, question box, link to coverage. | — |
| `/ask?q=<question>` | Asking from the home page glides the question box to the top of the answer page, which stays dark (a lighter dusk). The box stays pinned above the answer while scrolling. Shows an answer: text with numbered citation chips (each opens the quoted passage or XBRL figure and highlights its source card), a figures table (company, FY, standalone/consolidated, item, ₹ crore), a "not found in the filings" list, and the sources. On phones the sources open in a bottom sheet. With no `q`, shows the question box and example questions. | No backend yet: every question gets the one sample answer (TCS and Infosys, FY25–FY26), with a note when the question differs. Citation links open the BSE document, not a page viewer with highlighting. |
| `/coverage` | Lists the 60 filings in `data/manifest.csv` by sector and company, with FY25/FY26 tabs, each linked to its BSE source. | Built from the manifest at build time; a new filing appears only after a rebuild. |

