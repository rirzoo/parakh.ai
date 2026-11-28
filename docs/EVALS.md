# parakh.ai evals

Scores for every eval run used to justify a PR or a release. Rows are appended, never edited; failures stay in.

## How to run
From `backend/`, with Postgres up and the filings ingested:
```
uv run parakh eval --subset smoke                    # 9 questions, one Gemini call each
uv run parakh eval                                   # all 30
uv run parakh eval --retrieval-only --mode vector    # passage retrieval only, no Gemini calls
uv run parakh eval --subset smoke --engine agent --wait-for-quota   # the ADK agent (Phase 4)
```
`--engine` picks the answerer: `rag` (the default, one Gemini call over fixed retrieval) or `agent` (the ADK agent, about 2 calls per question). `--wait-for-quota` makes a run that hits the free tier's daily limit sleep until it resets (00:05 Pacific) and carry on, so one run can span two days and still print one row.
`--mode` picks the passage search (`hybrid`, the default, or `vector`). The command prints one line per question and, last, a table row to paste below. Each full run also writes every answer to `data/evals/<time>-<subset>-<engine>-<mode>.jsonl` (gitignored), for reading the failures.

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
- **citation support:** of all citations in all answers, the share that check out in code: a passage's quote appears in that passage (spacing, case and quote marks ignored); a figure's value appears in the answer text; an id the model was never given counts as a failure, and so does an agent claim that names no source (plain RAG has no claims, so it can't fail this way).
- **refusal:** `refuse` questions answered "not found".
- **false refusal:** answerable questions answered with no source cited.
- **retrieval hit@10:** `passage` questions with a gold page among the 10 passages retrieved. Doesn't need Gemini.
- **p50 s / p95 s:** seconds per question, retrieval and the Gemini call included (the embedding model is loaded once per run, outside this).
- **tokens/q:** mean prompt + output (including thinking) tokens per question.
- **engine:** `rag` (plain RAG, `answer.py`) or `agent` (the ADK agent, `agent.py`). Rows before Phase 4 are all `rag`.
- **model:** the model version Gemini reported.
- **n:** questions run. "(k errors)" means Gemini kept failing on k of them (still overloaded after the client's retries and two more tries two minutes apart); each counts as a wrong answer.
- Cost is not a column yet: runs use the free tier. Token counts are kept so it can be computed.
- **Free-tier limit:** 20 Gemini requests per model per day, so a day allows two smoke runs; the full 30 needs a paid key or two days.

## Runs

| date | commit | subset | engine | search | n | numeric | passage | citation support | refusal | false refusal | retrieval hit@10 | p50 s | p95 s | tokens/q | model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-24 | `de5e27d` | smoke | rag | hybrid | 9 | 100% (5/5) | 100% (2/2) | 100% (14/14) | 100% (2/2) | 0% (0/7) | 100% (2/2) | 7.5 | 14.2 | 8886 | gemini-3.5-flash-lite |
| 2026-11-24 | `d009fef` | all | rag | vector | 30 | - | - | - | - | - | 88% (7/8) | - | - | - | - |
| 2026-11-24 | `d009fef` | all | rag | hybrid | 30 | - | - | - | - | - | 88% (7/8) | - | - | - | - |
| 2026-11-24 | `e739b56` | smoke | agent | hybrid | 9 | 100% (5/5) | 50% (1/2) | 90% (9/10) | 100% (2/2) | 0% (0/7) | 100% (2/2) | 18.0 | 266.3 | 6576 | gemini-3.5-flash-lite |
| 2026-11-24 | `e739b56` | smoke | rag | hybrid | 9 | 100% (5/5) | 50% (1/2) | 100% (13/13) | 100% (2/2) | 0% (0/7) | 100% (2/2) | 9.0 | 42.0 | 8881 | gemini-3.5-flash-lite |
| 2026-11-24 | `e38a2cc` | smoke | multi | hybrid | 9 | 100% (5/5) | 50% (1/2) | 100% (9/9) | 100% (2/2) | 0% (0/7) | 100% (2/2) | 15.2 | 58.3 | 2199 | gemini-3.5-flash-lite |
| 2026-11-25 | `9129bd7` | smoke | multi | hybrid | 9 | 100% (5/5) | 50% (1/2) | 100% (8/8) | 100% (2/2) | 0% (0/7) | 100% (2/2) | 8.7 | 35.1 | 2191 | gemini-3.5-flash-lite |
| 2026-11-28 | `74e8fb7` | smoke | multi | hybrid | 9 | 100% (5/5) | 50% (1/2) | 100% (8/8) | 100% (2/2) | 0% (0/7) | 100% (2/2) | 2.6 | 18.0 | 2800 | gemini-3.5-flash-lite |

### Notes on the runs
- **2026-11-24, Phase 3 baseline (plain RAG, one Gemini call).**
  - **Smoke, hybrid (`de5e27d`):** the first answer baseline. It was scored with the looser passage rule (a gold page cited was enough). psg-02 passed that way while its answer said the sources don't cover how the Nexperia freeze affected Hero, only that the industry was short of chips. `d009fef` now fails such answers. Re-scored from the saved answers under the new rule, passage is **50% (1/2)**; every other column is unchanged.
  - **Why only smoke:** the free tier allows 20 Gemini requests per model per day. `gemini-3.5-flash` used its 20 on the first attempts (all 6 figure questions it answered were right). `gemini-3.7-flash` and `gemini-3.8-flash` answered 503 "high demand" for minutes at a time. Two flash-lite smoke runs were lost to an iGPU crash (fixed in `de5e27d`: questions now embed on the CPU). The full 30, and an answer-level vector vs hybrid comparison, wait for a paid key or another day's quota.
  - **Retrieval, vector vs hybrid (`d009fef`):** tied at 7/8. Both miss psg-05 (Wipro's voluntary attrition: the figure sits in a table of numbers on page 58). In one earlier hybrid run psg-01 (TCS attrition) also fell out of the top 10: with OR matching and no IDF, words found in every TCS chunk ("TCS", "services") swamp the rare one ("attrition"). Moving full text to BM25 is the next lever.
  - **Speed:** p50 7.5 s and p95 14.2 s per question, mostly the Gemini call; about 8,900 tokens per question, mostly the numbered sources (10 passages plus 33 headline figures per company and year named).
- **2026-11-24, Phase 4: the ADK agent against plain RAG (`e739b56`).** Both smoke runs used the same day's quota, the same model and the same code.
  - **Answers:** a tie on numbers (5/5), passages (1/2) and refusals (2/2), with no false refusals. Both fail psg-02 the same way: they cite the right page but say the report doesn't give the Nexperia freeze's effect on Hero itself.
  - **Citations:** the agent is worse, 9/10 against 13/13. Its one failure is a psg-02 passage quote that isn't word for word in the passage. Every agent claim named a source (no uncited claims) and no id was invented.
  - **Speed:** agent p50 18.0 s against 9.0 s, from at least two model calls per question instead of one. The p95 values (266 s and 42 s) are mostly the client's backoff on per-minute 429s: fig-01 and fig-02 waited in the agent run.
  - **Tokens:** the agent used fewer, 6,576 a question against 8,881. It fetches only the figures it asks for, about 4,500 tokens for a figure question, where RAG sends all 33 headline figures. Passage questions cost it more (8,500 to 16,300), because the second call resends the passages.
  - **Default:** `parakh ask` and `parakh eval` stay on `--engine rag`. The agent doesn't beat it on any score, and its citations are slightly worse. Phase 5's critic (check each quote and number in code, then retry) targets exactly that gap.
  - **Calls:** no question hit the cap of 5 model calls. The log doesn't count calls per question yet. The whole agent run fit in one day's free quota.
- **2026-11-24, Phase 5: the multi-agent workflow (`e38a2cc`).** Same day, model and eval set as the Phase 4 rows above; a separate run, not interleaved with them.
  - **Answers:** the same as both Phase 4 engines: numbers 5/5, passages 1/2, refusals 2/2, no false refusals. psg-02 fails the same way again: right page cited, but the answer lists the Nexperia freeze's effect on Hero itself under not_found.
  - **Citations:** 9/9, against the agent's 9/10 and RAG's 13/13. Every quote was word for word, and no claim was uncited or cited an invented id.
  - **Critic:** it sent no draft back. Every first draft passed `critic.check()`, so this run doesn't show the retry loop changing an answer; the score gain over the agent comes from the answerer's single, tool-free call over a numbered source list. The loop is covered by `tests/test_multi_agent.py`.
  - **Calls:** 1.8 model calls per question (the log now records them): 2 for each of the 7 answerable questions, 1 for each refusal, since the planner put Reliance and the share-price forecast under not_found and no lookup ran.
  - **Tokens:** 2,199 a question, against 6,576 (agent) and 8,881 (RAG). A figure question takes about 1,300 tokens: the planner names only the figures needed and neither call resends tool results. A passage question takes about 5,700 (10 passages).
  - **Speed:** p50 15.2 s against the agent's 18.0 s and RAG's 9.0 s: two calls in sequence. p95 58.3 s is fig-02 waiting out a per-minute 429.
  - **Default:** stays `--engine rag`. Multi ties RAG on every score and uses a quarter of the tokens, but takes longer per question. The Phase 4 caveat holds: all three engines ran on the weakest free model.
- **2026-11-25, Phase 6: the same multi-agent run, now traced (`9129bd7`).** Same model and eval set as the Phase 5 row, the next day's quota. Every question's steps went to the `spans` table, and `parakh stats` read the numbers below from there.
  - **Answers:** unchanged by tracing: numbers 5/5, passages 1/2 (psg-02 fails as before), refusals 2/2, no false refusals. Citations 8/8 against 9/9: one fewer citation was made, and every one passed.
  - **Speed:** p50 8.7 s and p95 35.1 s, against 15.2 s and 58.3 s the day before. Tracing adds no model calls, so this is Gemini's latency on the day. The traces show where a slow question spends its time: in psg-01's trace, 10.1 of 13.1 s is the `retrieve` node, the embedding model loading on the run's first passage lookup; its two model calls took 1.6 s and 1.4 s.
  - **From the traces (`parakh stats`, smoke questions plus single `parakh ask` runs):**

    | engine | questions | p50 s | p95 s | calls/q | tokens/q | out tokens/s | $/q |
    |---|---|---|---|---|---|---|---|
    | multi | 9 | 8.7 | 35.1 | 1.78 | 2191 | 23 | 0.0011 |
    | agent | 1 | 3.2 | 3.2 | 2.00 | 4431 | 34 | 0.0016 |
    | rag | 1 | 19.0 | 19.0 | 1.00 | 8373 | 9 | 0.0028 |

    Cost is Gemini's paid list price ($0.30 in, $2.50 out per million tokens); the free key cost nothing. A multi answer costs about a third of a RAG answer, because it sends a quarter of the tokens. Output tokens per second are low on every engine because answers are short (100-150 tokens) and most of a call's time is reading the prompt. The agent and RAG rows are one question each: not a comparison.

- **2026-11-28, Phase 5 after review fixes (`74e8fb7`).** The critic reads a figure by its magnitude, `find_figures` reads no companies or years as all, the answerer's `not_found` is kept beside the planner's, and the draft count resets per question. Scores are unchanged: numbers 5/5, passages 1/2 (psg-02 fails as before), citations 8/8, refusals 2/2. The critic sent a draft back for the first time in an eval: der-01 and psg-02 took 3 model calls each (2.0 calls a question in all), which is most of the rise to 2,800 tokens a question (psg-02 alone 10,523). der-01 passed after its retry; psg-02 still fails as above. p50 2.6 s against 15.2 s is the day's Gemini latency.
