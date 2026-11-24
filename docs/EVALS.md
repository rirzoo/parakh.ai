# parakh.ai evals

Scores for every eval run used to justify a PR or a release. Rows are appended, never edited; failures stay in.

## How to run
From `backend/`, with Postgres up and the filings ingested:
```
uv run parakh eval --subset smoke                    # 9 questions, one Gemini call each
uv run parakh eval                                   # all 30
uv run parakh eval --retrieval-only --mode vector    # passage retrieval only, no Gemini calls
```
`--mode` picks the passage search (`hybrid`, the default, or `vector`). The command prints one line per question and, last, a table row to paste below. Each full run also writes every answer to `data/evals/<time>-<subset>-<mode>.jsonl` (gitignored), for reading the failures.

## Eval set v0 (`backend/evals/v0.jsonl`)
30 questions over the 10 companies and FY25–FY26, 9 of them tagged `smoke`. Gold answers were taken from `xbrl_facts` and the annual-report chunks, and three were checked by hand against the PDFs (Infosys FY26 revenue, Bajaj Auto FY26 profit, HCLTech FY26 EPS).

| Kind | Count | What it asks | Passes when |
|---|---|---|---|
| `figure` | 12 | One reported number: revenue, profit, EPS, cash flow, assets; year, Q4 or year-end; standalone or consolidated | A figure the answer used, or a number in its text read as Rs crore / lakh crore / Rs per share, is within 0.5% of the XBRL value |
| `derived` | 3 | Arithmetic on figures: YoY growth, a difference between two companies, a margin | A number in the text is within 0.5 percentage points (%) or 0.5% (crore) of the gold value |
| `passage` | 8 | A fact only the annual report states: attrition, a supply shock, dividend, market share, exports, volumes | The answer cites one of the gold pages (every page that states the fact) and doesn't list the question as not found |
| `refuse` | 7 | Something the filings can't answer: a company not covered, a year not covered, a forecast, buy/sell advice | The answer lists it under "not found in the filings" |

## Columns
- **numeric:** `figure` and `derived` questions answered correctly.
- **passage:** `passage` questions whose answer cites a gold page without also saying it couldn't answer.
- **citation support:** of all citations in all answers, the share that check out in code: a passage's quote appears in that passage (spacing, case and quote marks ignored); a figure's value appears in the answer text; an id the model was never given counts as a failure.
- **refusal:** `refuse` questions answered "not found".
- **false refusal:** answerable questions answered with no source cited.
- **retrieval hit@10:** `passage` questions with a gold page among the 10 passages retrieved. Doesn't need Gemini.
- **p50 s / p95 s:** seconds per question, retrieval and the Gemini call included (the embedding model is loaded once per run, outside this).
- **tokens/q:** mean prompt + output (including thinking) tokens per question.
- **model:** the model version Gemini reported.
- **n:** questions run. "(k errors)" means Gemini kept failing on k of them (still overloaded after the client's retries and two more tries two minutes apart); each counts as a wrong answer.
- Cost is not a column yet: runs use the free tier. Token counts are kept so it can be computed.
- **Free-tier limit:** 20 Gemini requests per model per day, so a day allows two smoke runs; the full 30 needs a paid key or two days.

## Runs

| date | commit | subset | search | n | numeric | passage | citation support | refusal | false refusal | retrieval hit@10 | p50 s | p95 s | tokens/q | model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
