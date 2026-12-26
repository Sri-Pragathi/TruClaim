# TruClaim — Development Roadmap (Phases 0–20)

Every phase follows the mandatory workflow in [GITHUB_WORKFLOW.md](./GITHUB_WORKFLOW.md) and concludes with a verified **GitHub checkpoint**.

---

### Phase 0: Project Specification and Development Rules
- **Objective:** Establish complete project blueprint, architecture, UI/UX specs, AI/ML design, security standards, and roadmap without writing application code or installing packages.
- **Features:** Master specification, architecture, tech stack, preliminary DB design, UI/UX spec, AI/ML spec, security/testing standards, roadmap, workflow, changelog, updated README.
- **Dependencies:** Connected GitHub repository (`Sri-Pragathi/TruClaim`).
- **Expected Files/Modules:** `docs/*.md`, `README.md`.
- **Testing Requirements:** Documentation consistency review and repository status check.
- **Acceptance Criteria:** All 10 docs + `README.md` complete, consistent with approved specs, zero premature code/packages/secrets.
- **GitHub Checkpoint:** Approved commit & push of Phase 0 documentation to `main`.

---

### Phase 1: Environment and Project Foundation
- **Objective:** Scaffold backend (Flask) and frontend (React + TypeScript + Tailwind) project structures, virtual environments, `.gitignore`, `.env.example`, and test runners.
- **Features:** Health check API endpoint, frontend shell, linting/formatting, Pytest & frontend test runner setup.
- **Dependencies:** Phase 0.
- **Expected Files/Modules:** `backend/`, `frontend/`, `.gitignore`, `.env.example`.
- **Testing Requirements:** Backend health endpoint Pytest; frontend build & sample unit test pass.
- **Acceptance Criteria:** Clean dev servers start locally; tests pass; `.env` ignored by Git.
- **GitHub Checkpoint:** Commit & push Phase 1 foundation.

---

### Phase 2: TruClaim Brand Identity and Design System
- **Objective:** Implement the *Golden Intelligence + Blue Horizon* design system, typography (`Sora`, `Inter`), color tokens, reusable UI primitives, and custom Signature Shield SVG logo (Shape D, Gold Finish B, Direction A) with particle formation animation.
- **Features:** Tailwind theme tokens, Signature Shield SVG component, particle animation component, shared cards/buttons/badges.
- **Dependencies:** Phase 1.
- **Expected Files/Modules:** `frontend/src/styles/`, `frontend/src/components/brand/`, `frontend/src/components/ui/`.
- **Testing Requirements:** Component render tests; TypeScript check; production build check.
- **Acceptance Criteria:** Approved brand tokens, fonts, and animated SVG logo render cleanly without console errors.
- **GitHub Checkpoint:** Commit & push Phase 2 design system.

---

### Phase 3: Login Experience and Authentication Foundation
- **Objective:** Build the Executive Split login page (`"Your intelligence workspace awaits."`) and backend JWT + bcrypt authentication API.
- **Features:** Floating login card, particle & glow effects, `/api/auth/login`, `/api/auth/me`, token refresh/logout handling.
- **Dependencies:** Phase 2.
- **Expected Files/Modules:** `backend/app/auth/`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/context/AuthContext.tsx`.
- **Testing Requirements:** Pytest for login success/failure, bcrypt hashing, JWT validation; frontend login form tests.
- **Acceptance Criteria:** Valid users authenticate and receive JWT; invalid credentials return 401; responsive Executive Split UI verified.
- **GitHub Checkpoint:** Commit & push Phase 3 authentication.

---

### Phase 4: Role-Based Access Control (RBAC)
- **Objective:** Enforce strict `Admin` and `Investigator` role separation across backend endpoints and frontend routes/navigation.
- **Features:** Role decorators/middleware, protected route guards, user management API (Admin-only), unauthorized access audit logging.
- **Dependencies:** Phase 3.
- **Expected Files/Modules:** `backend/app/auth/rbac.py`, `backend/app/api/users.py`, `frontend/src/routes/ProtectedRoute.tsx`.
- **Testing Requirements:** Pytest verifying 403 Forbidden for cross-role access; frontend route guard tests.
- **Acceptance Criteria:** Investigators cannot access Admin endpoints/pages; all role checks enforced server-side.
- **GitHub Checkpoint:** Commit & push Phase 4 RBAC.

---

### Phase 5: Database Architecture
- **Objective:** Implement SQLAlchemy models, relationships, and Alembic migrations using SQLite for development while maintaining PostgreSQL compatibility.
- **Features:** All core tables (`users`, `patients`, `providers`, `claims`, `claim_items`, `risk_assessments`, `detection_signals`, `documents`, `document_extractions`, `investigations`, `investigation_notes`, `investigation_reports`, `ml_models`, `audit_logs`, `system_configs`), seed script for dev roles.
- **Dependencies:** Phase 4.
- **Expected Files/Modules:** `backend/app/models/`, `backend/migrations/`, `backend/scripts/seed_dev.py`.
- **Testing Requirements:** Migration up/down tests, model constraint & relationship tests in Pytest.
- **Acceptance Criteria:** Migrations run cleanly on fresh SQLite DB; `Numeric` used for currency; portable types only.
- **GitHub Checkpoint:** Commit & push Phase 5 database schema.

---

### Phase 6: Admin Dashboard
- **Objective:** Build the Admin Dashboard (Main Direction A, Sidebar A dark navy + gold active indicator, Visual Sophistication A+C+D, Balanced light analytics).
- **Features:** Overview, Claims Analytics, Risk Distribution, Investigation Monitoring, User Management, AI Insights, System Activity, Audit Logs, Settings.
- **Dependencies:** Phase 4, Phase 5.
- **Expected Files/Modules:** `frontend/src/layouts/AdminLayout.tsx`, `frontend/src/pages/admin/*`, `backend/app/api/admin.py`.
- **Testing Requirements:** Admin API Pytest suite; frontend dashboard & module render tests.
- **Acceptance Criteria:** All 9 Admin modules accessible, responsive, backed by real DB queries/APIs.
- **GitHub Checkpoint:** Commit & push Phase 6 Admin Dashboard.

---

### Phase 7: Investigator Dashboard
- **Objective:** Build the Investigator Dashboard (Main Direction D: Unified Investigator Command Centre, Sidebar B white + navy icons, Visual Sophistication B).
- **Features:** Overview, My Assigned Claims, Investigations, Evidence Review, Documents, Network Explorer, AI Copilot, My Reports, Profile and Settings.
- **Dependencies:** Phase 4, Phase 5.
- **Expected Files/Modules:** `frontend/src/layouts/InvestigatorLayout.tsx`, `frontend/src/pages/investigator/*`, `backend/app/api/investigator.py`.
- **Testing Requirements:** Investigator API Pytest (scoped to authorized claims); frontend module tests.
- **Acceptance Criteria:** All 9 Investigator modules implemented and data-scoped to the logged-in investigator.
- **GitHub Checkpoint:** Commit & push Phase 7 Investigator Dashboard.

---

### Phase 8: Claims Management
- **Objective:** Implement hospitalization claim ingestion, listing, filtering, search, assignment to investigators, and status lifecycle APIs/UI.
- **Features:** Claims CRUD/read APIs, pagination/filtering by risk/status/date, Admin assignment workflow, two-column Claim Information view.
- **Dependencies:** Phase 5, Phase 6, Phase 7.
- **Expected Files/Modules:** `backend/app/api/claims.py`, `backend/app/services/claims_service.py`, `frontend/src/components/claims/`.
- **Testing Requirements:** Pytest for claim validation, filtering, assignment, and access isolation.
- **Acceptance Criteria:** Hospitalization claims can be ingested, filtered, assigned, and viewed with zero PII leakage.
- **GitHub Checkpoint:** Commit & push Phase 8 Claims Management.

---

### Phase 9: Dataset Acquisition and Data Engineering
- **Objective:** Evaluate CMS DE-SynPUF (fields, suitability, docs, licensing, limitations) and build a reproducible synthetic hospitalization FWA data generator.
- **Features:** CMS DE-SynPUF evaluation report, synthetic generator for normal claims, duplicate billing, unusual amounts, provider anomalies, document inconsistencies, and network patterns; DB loader.
- **Dependencies:** Phase 5, Phase 8.
- **Expected Files/Modules:** `docs/DATASET_EVALUATION.md`, `backend/app/data_engineering/`.
- **Testing Requirements:** Pytest for synthetic data schema, determinism, and absence of real PII.
- **Acceptance Criteria:** Reproducible dataset pipeline populates realistic hospitalization claims and scenarios.
- **GitHub Checkpoint:** Commit & push Phase 9 data engineering.

---

### Phase 10: Rule-Based FWA Detection
- **Objective:** Implement Engine A (deterministic hospitalization FWA rules) with configurable thresholds and evidence pointers.
- **Features:** Rules for duplicate billing, unusual amounts, upcoding, unbundling, excessive utilization, diagnosis/procedure inconsistencies.
- **Dependencies:** Phase 8, Phase 9.
- **Expected Files/Modules:** `backend/app/engines/rules/`, `backend/tests/test_rules_engine.py`.
- **Testing Requirements:** Pytest covering positive/negative cases for every rule and edge cases.
- **Acceptance Criteria:** Rules emit individual `detection_signals` with clear explanations and evidence references.
- **GitHub Checkpoint:** Commit & push Phase 10 Rule Engine.

---

### Phase 11: Machine Learning and Anomaly Detection
- **Objective:** Implement Engine B (supervised ML classification + model versioning) and Engine C (Isolation Forest anomaly detection).
- **Features:** Pandas/NumPy feature engineering, Scikit-learn training/validation pipeline, model registry (`ml_models`), Isolation Forest anomaly scorer.
- **Dependencies:** Phase 9, Phase 10.
- **Expected Files/Modules:** `backend/app/engines/ml/`, `backend/app/engines/anomaly/`, `backend/models_store/`.
- **Testing Requirements:** Pytest for feature pipeline, training reproducibility, model versioning, and inference latency/accuracy.
- **Acceptance Criteria:** Models train, version, and score hospitalization claims independently without overwriting rule signals.
- **GitHub Checkpoint:** Commit & push Phase 11 ML & Anomaly Detection.

---

### Phase 12: Explainable AI and Risk Assessment
- **Objective:** Integrate SHAP explanations and build the configurable, validated Risk Aggregator producing `Low`, `Medium`, `High`, and `Critical` assessments.
- **Features:** SHAP feature attribution service, configurable risk aggregation engine, Risk Assessment API, confidence vs. probability separation.
- **Dependencies:** Phase 10, Phase 11.
- **Expected Files/Modules:** `backend/app/engines/explainability/`, `backend/app/services/risk_aggregator.py`.
- **Testing Requirements:** Pytest for SHAP output structure, risk category boundaries, and config validation.
- **Acceptance Criteria:** Every assessed claim has an overall score, category, confidence, individual signals, and human-readable explanation.
- **GitHub Checkpoint:** Commit & push Phase 12 Explainable AI & Risk.

---

### Phase 13: Document Intelligence
- **Objective:** Build secure document upload, OCR evaluation (PaddleOCR vs. Tesseract) & extraction, structured parsing, cross-document inconsistency checks, and manual verification.
- **Features:** File type/size/hash validation, immutable storage, OCR + confidence scoring, side-by-side original viewer, manual correction with audit trail, low-confidence guardrail.
- **Dependencies:** Phase 8, Phase 12.
- **Expected Files/Modules:** `backend/app/services/documents/`, `frontend/src/components/documents/`.
- **Testing Requirements:** Pytest for upload security, OCR confidence guardrail (low confidence never triggers severe fraud alone), and audit history.
- **Acceptance Criteria:** Documents upload securely, extract with confidence scores, flag inconsistencies safely, and preserve originals.
- **GitHub Checkpoint:** Commit & push Phase 13 Document Intelligence.

---

### Phase 14: Fraud Network Intelligence
- **Objective:** Build Engine D using NetworkX (backend) and Cytoscape.js (frontend) for interactive patient-provider-claim relationship analysis.
- **Features:** Graph construction, shared identifier/loop/centrality detection, graph API, interactive Cytoscape.js Network Explorer with plain-language explanations.
- **Dependencies:** Phase 9, Phase 12.
- **Expected Files/Modules:** `backend/app/engines/graph/`, `frontend/src/components/network/`.
- **Testing Requirements:** Pytest for graph metrics and relationship explanations; frontend Cytoscape component tests.
- **Acceptance Criteria:** Interactive graph renders relationships and explains structural anomalies without treating links as proof of fraud.
- **GitHub Checkpoint:** Commit & push Phase 14 Fraud Network Intelligence.

---

### Phase 15: Claim Investigation Workspace
- **Objective:** Assemble the approved Hybrid Intelligence Workspace (Layout D) with all 5 tabs and approved sub-components.
- **Features:** Tabs (`Overview`, `AI Detection`, `Documents`, `Network`, `Findings`), Premium Intelligence Card (Option C), Compact Indicators (Option A), Combined Progress Tracker + Timeline (Option C), Two-Column Claim Info (Option B), Floating AI Copilot shell (Option B).
- **Dependencies:** Phase 7, Phase 12, Phase 13, Phase 14.
- **Expected Files/Modules:** `frontend/src/pages/investigator/ClaimWorkspace.tsx`, `frontend/src/components/workspace/`.
- **Testing Requirements:** Frontend integration tests across all 5 tabs; backend workspace aggregation API Pytest.
- **Acceptance Criteria:** All approved workspace layouts and 5 tabs function seamlessly with auditable activity recording.
- **GitHub Checkpoint:** Commit & push Phase 15 Claim Investigation Workspace.

---

### Phase 16: Investigation Management
- **Objective:** Complete end-to-end investigation lifecycle: notes, evidence linking, escalations to Admin, Admin escalation review, and closure workflows.
- **Features:** Investigation state machine, evidence attachment, Admin escalation queue, immutable timeline & audit logging.
- **Dependencies:** Phase 6, Phase 15.
- **Expected Files/Modules:** `backend/app/api/investigations.py`, `frontend/src/components/investigations/`.
- **Testing Requirements:** Pytest for state transitions, RBAC on escalation/closure, and audit log generation.
- **Acceptance Criteria:** Full investigation lifecycle works end-to-end with complete auditability.
- **GitHub Checkpoint:** Commit & push Phase 16 Investigation Management.

---

### Phase 17: AI Investigation Copilot and Reports
- **Objective:** Implement the AI Investigation Copilot (with authorized context assembly + external LLM adapter via env vars) and Investigation Report generation.
- **Features:** Claim summaries, risk explanations, document comparisons, network explanations, report drafting/export, explicit Verified Facts vs. AI Hypotheses separation.
- **Dependencies:** Phase 15, Phase 16.
- **Expected Files/Modules:** `backend/app/services/copilot/`, `backend/app/services/reports/`, `frontend/src/components/copilot/`.
- **Testing Requirements:** Pytest for RBAC context filtering, prompt injection/data isolation checks, and report generation.
- **Acceptance Criteria:** Copilot respects role permissions, distinguishes facts from hypotheses, and drafts auditable reports with no hardcoded secrets.
- **GitHub Checkpoint:** Commit & push Phase 17 Copilot & Reports.

---

### Phase 18: Advanced Analytics and Notifications
- **Objective:** Enhance Admin & Investigator dashboards with trend analytics, model performance monitoring, and in-app alert/notification workflows.
- **Features:** Provider risk trends, model drift/accuracy dashboards, high/critical claim & escalation notifications.
- **Dependencies:** Phase 6, Phase 7, Phase 16.
- **Expected Files/Modules:** `backend/app/api/analytics.py`, `backend/app/services/notifications.py`, `frontend/src/components/analytics/`.
- **Testing Requirements:** Pytest for analytics aggregations and notification triggers; frontend chart tests.
- **Acceptance Criteria:** Analytics and notifications update accurately and respect role boundaries.
- **GitHub Checkpoint:** Commit & push Phase 18 Analytics & Notifications.

---

### Phase 19: Complete Testing and Security Audit
- **Objective:** Execute comprehensive end-to-end testing, RBAC penetration verification, upload abuse testing, secret scanning, and documentation sync.
- **Features:** Full regression suite, security checklist verification, performance/load smoke tests, accessibility & responsiveness check.
- **Dependencies:** Phase 18.
- **Expected Files/Modules:** `backend/tests/security/`, `docs/SECURITY_AUDIT_REPORT.md`.
- **Testing Requirements:** 100% pass on backend Pytest and frontend test suites; zero critical/high security findings.
- **Acceptance Criteria:** All security and testing standards in `SECURITY_AND_TESTING_STANDARDS.md` verified.
- **GitHub Checkpoint:** Commit & push Phase 19 Audit & Test Sign-off.

---

### Phase 20: PostgreSQL Migration and Deployment
- **Objective:** Migrate from SQLite to PostgreSQL via SQLAlchemy/Alembic, finalize production configuration, backup/recovery runbooks, and deployment verification.
- **Features:** PostgreSQL migration verification, production WSGI/server config, backup/restore scripts, deployment guide.
- **Dependencies:** Phase 19.
- **Expected Files/Modules:** `docs/DEPLOYMENT_GUIDE.md`, `backend/scripts/backup_restore.md`, production config templates.
- **Testing Requirements:** Full Pytest suite executed against PostgreSQL; smoke tests on deployed build.
- **Acceptance Criteria:** Application runs cleanly on PostgreSQL with verified migrations, backups, and zero committed secrets.
- **GitHub Checkpoint:** Final production-ready commit & push to `main`.
