# parakh.ai features

## Operator CLI

| Command | What it does | Limits |
|---|---|---|
| `parakh inbox --symbol <NSE symbol>` | Sorts one company's filings from `data/inbox/` into `data/raw/<SYMBOL>/` and records each one (source URL, sha256) in `data/manifest.csv`. | Recognises only BSE downloads: March-quarter Integrated Filing (Finance) pages saved from Chrome as "Webpage, Complete", and annual-report PDFs that start with the exchange cover letter. Files for another company, or unrecognised files, stay in the inbox. |
| `parakh ingest` | Loads every file in `data/manifest.csv` into Postgres: a `documents` row each, the XBRL figures into `xbrl_facts`, and annual reports cut into passages (`chunks`), each with its page and section heading. Safe to re-run: files already loaded (same sha256) are skipped. | Passages are not embedded yet, so only full-text search works on them. Table layout in the PDFs is lost. XBRL figures broken down by segment or related party are skipped. Companies must be listed in `parakh.ingest.COMPANIES`. Stops if a file no longer matches its manifest sha256. |
