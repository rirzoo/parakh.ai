# parakh.ai features

## Operator CLI

| Command | What it does | Limits |
|---|---|---|
| `parakh inbox --symbol <NSE symbol>` | Sorts one company's filings from `data/inbox/` into `data/raw/<SYMBOL>/` and records each one (source URL, sha256) in `data/manifest.csv`. | Recognises only BSE downloads: March-quarter Integrated Filing (Finance) pages saved from Chrome as "Webpage, Complete", and annual-report PDFs that start with the exchange cover letter. Files for another company, or unrecognised files, stay in the inbox. |
| `parakh ingest` | Loads every file in `data/manifest.csv` into Postgres: a `documents` row each, and the XBRL figures into `xbrl_facts`. Safe to re-run: files already loaded (same sha256) are skipped. | Annual reports are not loaded yet. XBRL figures broken down by segment or related party are skipped. Companies must be listed in `parakh.ingest.COMPANIES`. Stops if a file no longer matches its manifest sha256. |
