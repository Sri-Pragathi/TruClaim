# TruClaim — Release Notes (v1.0.0-rc1 / Phases 0–25)

**Tagline:** *Intelligence. Integrity. Trust.*

## Highlights
- **Core Platform (Phases 1–8):** Flask + SQLAlchemy + Alembic backend, React + TypeScript + Tailwind + Framer Motion design system, JWT + bcrypt authentication, Admin/Investigator RBAC, Admin & Investigator Dashboards, and Hospitalization Claims Management.
- **Data & 4-Engine AI/FWA Detection (Phases 9–14):** CMS DE-SynPUF + synthetic data engineering pipeline, Rule-Based FWA Detection, Isolation Forest ML Anomaly Detection with SHAP, NetworkX + Cytoscape.js Fraud Network Analysis, Document Intelligence (PyMuPDF + RapidOCR + Gemini privacy gate), and Evidence-Grounded AI Investigation Copilot.
- **Investigations, Intelligence & Operations (Phases 15–22):** Full Investigation & Evidence Management, Unified Fraud Intelligence & Explainability (6-source orchestration), Cross-Claim Case Intelligence & Evidence Correlation, Predictive Insights & Emerging Pattern Discovery, Executive Analytics, PDF/CSV/XLSX Reporting Centre, System Administration, and Real-Time Notification Centre (SSE + polling).
- **Hardening, QA & Release Prep (Phases 23–25):** Security headers, sliding-window rate limiting, magic-byte upload validation, log secret redaction, composite DB indexes, `React.lazy` bundle splitting, E2E integration tests, and platform-independent Docker/production templates.

## Known Limitations
See [KNOWN_ISSUES.md](./KNOWN_ISSUES.md) for remaining `react-router` v6 npm advisories, local `pip-audit` availability, and HIPAA non-certification notice.
