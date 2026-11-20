# Inadequacies

Known limits. Each says what would fix it. Fixed items move to DECISIONS.

| Limit | What would fix it |
|---|---|
| No data yet: the schema exists but nothing is loaded. | Phase 1 (download) and Phase 2 (ingestion). |
| No access control: anyone who can reach the database sees every company. | Per-user company access in Phase 7. |
| No defence yet against instructions hidden inside filings (prompt injection). Filing text will reach the model as plain context. | Critic checks in Phase 5 and the security suite in Phase 9. |
| Local DB password lives in a plain `.env` file. | Fine for local dev. Hosted uses Secret Manager (Phase 7). |
