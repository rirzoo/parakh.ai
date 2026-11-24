# parakh.ai features

## Operator CLI

| Command | What it does | Limits |
|---|---|---|
| `parakh inbox --symbol <NSE symbol>` | Sorts one company's filings from `data/inbox/` into `data/raw/<SYMBOL>/` and records each one (source URL, sha256) in `data/manifest.csv`. | Recognises only BSE downloads: March-quarter Integrated Filing (Finance) pages saved from Chrome as "Webpage, Complete", and annual-report PDFs that start with the exchange cover letter. Files for another company, or unrecognised files, stay in the inbox. |
| `parakh ingest` | Loads every file in `data/manifest.csv` into Postgres: a `documents` row each, the XBRL figures into `xbrl_facts`, and annual reports cut into passages (`chunks`), each with its page and section heading; then embeds every passage that has no embedding yet, locally on the iGPU (mxbai-embed-large-v1, 768 dimensions). Safe to re-run: files already loaded (same sha256) are skipped, and embedding carries on where it stopped. | Embedding needs the model exported to `data/models/` first; without it, passages load but stay unembedded. Passages longer than 512 tokens (about 8%) are embedded from their start only. Table layout in the PDFs is lost. XBRL figures broken down by segment or related party are skipped. Companies must be listed in `parakh.ingest.COMPANIES`. Stops if a file no longer matches its manifest sha256. |
