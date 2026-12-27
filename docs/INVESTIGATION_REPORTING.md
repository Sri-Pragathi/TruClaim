# TruClaim — Investigation Reporting

**Phase:** 15 (Investigation Workflow & Evidence Management)

## Report Contents & Export
`GET /api/v1/investigations/<inv_id>/report` (and `/report/pdf` via `PyMuPDF`) compiles:
1. Investigation overview, claim summary (non-PII), and assignment history.
2. Chronological activity timeline.
3. Verified evidence records and formal findings with review statuses.
4. Phase 10 Rule signals, Phase 11 ML anomaly results, Phase 12 Graph leads, and Phase 13 Document Intelligence results.
5. Phase 14 AI-generated hypotheses and recommendations, explicitly separated from verified evidence.

Every report includes a mandatory integrity notice confirming no automated fraud determination was made.
