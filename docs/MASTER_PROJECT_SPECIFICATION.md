# TruClaim — Master Project Specification

## 1. Project Identity

| Attribute | Value |
| --- | --- |
| **Project Name** | TruClaim |
| **Tagline** | *Intelligence. Integrity. Trust.* |
| **Domain** | Healthcare Insurance Fraud, Waste, and Abuse (FWA) Detection |
| **Scope** | Hospitalization insurance claims exclusively |
| **Target Classification** | Professional academic prototype with a scalable, production-oriented architecture |

### 1.1 Objective

Build an intelligent, explainable, and auditable system that identifies suspicious hospitalization insurance claims, analyzes supporting clinical and billing evidence, uncovers suspicious entity relationships, and assists human investigators in making informed, defensible decisions.

### 1.2 Core Principles

1. **Human-in-the-Loop Decision Making:** AI models, rules, anomaly scores, and graph indicators assist investigators; they never autonomously confirm or adjudicate fraud.
2. **Explainability & Traceability:** Every risk assessment exposes individual engine signals, supporting evidence references, and human-readable explanations.
3. **Hospitalization-Only Scope:** All data models, detection rules, document extraction schemas, and UI workflows are tailored exclusively to inpatient/hospitalization claims (e.g., admission/discharge dates, length of stay, DRG/diagnosis-procedure alignment, room & board, surgical/ancillary itemization).
4. **Role-Enforced Security:** Strict separation between Admin and Investigator capabilities enforced on both frontend and backend.
5. **Privacy & Ethics:** Zero real patient-identifiable information (PII/PHI) in development or demonstration datasets; no hardcoded secrets or credentials.

---

## 2. User Roles & Permissions

All authorization is enforced on both the React frontend (route guards, UI visibility) and the Flask backend (JWT verification + role-based decorators/middleware).

### 2.1 Admin
- Monitor overall application health and operations.
- Manage users and investigator accounts (create, activate/deactivate, assign roles).
- Monitor all claims and active/completed investigations.
- View system-wide analytics and KPIs.
- Monitor AI detection model performance, versioning, and drift/metrics.
- Review escalated investigations.
- Access immutable system audit logs.
- Manage system configurations (e.g., risk thresholds, rule weights, file upload limits).

### 2.2 Investigator
- View claims assigned to them.
- Investigate suspicious hospitalization claims in the Claim Investigation Workspace.
- Examine AI detection results (rules, ML, anomaly, graph signals).
- Review uploaded claim documents, OCR extractions, and side-by-side originals; perform manual verification/correction.
- Explore patient, provider, and claim relationships in the Network Explorer.
- Record investigation notes, evidence links, and findings.
- Generate and export investigation reports.
- Use the AI Investigation Copilot for authorized claim context.

---

## 3. Functional Requirements

### 3.1 Core AI Detection Architecture (4-Engine Approach)
TruClaim combines four independent, auditable detection engines:
1. **Rule-Based Detection:** Duplicate billing, unusual billing amounts, upcoding indicators, unbundling indicators, excessive utilization, suspicious billing patterns, diagnosis/procedure inconsistencies, and other defensible hospitalization FWA rules.
2. **Machine Learning:** Feature engineering on hospitalization claims, supervised classification (when suitable labels exist), model training/validation, model versioning, and evaluation metrics.
3. **Anomaly Detection:** Unsupervised detection (e.g., Isolation Forest) for unusual claim amounts, abnormal provider behavior, billing anomalies, and utilization outliers.
4. **Graph-Based Fraud Analysis:** NetworkX-based analysis of patient-provider, provider-provider, and claim relationships, shared identifiers, and suspicious network structures.

**Strict Constraints:**
- Individual engine results must remain separately inspectable for explanation and auditing.
- Do not blindly combine model outputs or treat suspicious relationships as proof of fraud.

### 3.2 Risk Classification
- **Categories:** `Low`, `Medium`, `High`, `Critical`.
- **Required Output:**
  - Overall risk score (configurable, validated aggregation).
  - Risk category.
  - Model confidence (where applicable; never confused with fraud probability).
  - Individual detection signals from each engine.
  - Human-readable explanation of why the claim was flagged.
  - Supporting evidence references (claim fields, document snippets, network edges).

### 3.3 Document Intelligence
- Secure document uploads (type/size validated, safe storage).
- OCR-based text extraction (PaddleOCR or Tesseract, evaluated in Phase 13).
- AI-assisted structured data extraction:
  - Patient and provider information.
  - Bill and treatment line items.
  - Admission and discharge information.
- Cross-document inconsistency detection (e.g., discharge summary vs. itemized bill vs. claim form).
- Per-field/per-page OCR confidence scores.
- Original document viewing alongside extracted fields.
- Manual verification and correction with preserved original files and full audit history.
- **Safety Rule:** Low-confidence OCR results must not independently trigger severe fraud assessments.

### 3.4 Fraud Network Intelligence
- Interactive graph module using **NetworkX** (backend analysis) and **Cytoscape.js** (frontend visualization).
- Capabilities: patient-provider relationships, provider-claim relationships, shared identifiers (addresses, phones, bank/tax IDs where synthetic), repeated billing relationships, unusual network patterns, related claim exploration, and plain-language relationship explanations.

### 3.5 AI Investigation Copilot
- Capabilities: claim summaries, risk explanation, document comparisons, evidence summaries, investigation assistance, network relationship explanations, and investigation report drafting.
- **Output Categories (Must Be Explicitly Separated):**
  1. **Verified Facts:** Statements directly traceable to actual claim records, uploaded documents, or validated system evidence.
  2. **AI-Generated Hypotheses:** Analytical interpretations or potential patterns clearly labelled as hypotheses that require investigator verification.
  3. **Recommendations:** Advisory next-step suggestions for the investigator, never automatic decisions.
- **AI Integrity & Governance Rules:**
  - **Integrity Rule:** "The AI must never invent facts, fabricate evidence, or present unverified assumptions as confirmed findings."
  - The AI must disclose when information is missing, uncertain, or insufficient.
  - Investigators retain full responsibility for investigation conclusions and claim-related decisions.
  - Uses only authorized application data respecting the caller's role and claim access.
  - External LLM API integration is deferred to the Copilot phase (Phase 17); no API keys or secrets in Phase 0.

---

## 4. Non-Functional Requirements

- **Security:** bcrypt password hashing, JWT authentication, backend-enforced RBAC, input validation, SQL injection protection via SQLAlchemy ORM, safe file handling, environment-based secrets, immutable audit logging.
- **Data Privacy:** Synthetic and public de-identified datasets only (evaluating CMS DE-SynPUF + synthetic hospitalization claims).
- **Maintainability:** Modular architecture, SQLAlchemy abstraction (SQLite in dev, PostgreSQL migration in Phase 20), versioned ML models, automated Pytest and frontend test suites.
- **Usability:** Responsive, high-craft light enterprise UI ("Golden Intelligence + Blue Horizon") with role-tailored Admin and Investigator experiences.

---

## 5. Documented Assumptions & Open Decisions

1. **Public Dataset Suitability:** CMS DE-SynPUF is an initial candidate for hospitalization/inpatient claims, but it does not contain confirmed ground-truth fraud labels. Phase 9 will formally evaluate its fields/licensing and pair it with synthetic FWA scenarios.
2. **OCR Engine Choice:** Both PaddleOCR and Tesseract are candidates; final selection will be benchmarked in Phase 13 on sample hospitalization bills and discharge summaries.
3. **LLM Provider for Copilot:** External LLM provider selection (and local/fallback behavior) is deferred to Phase 17; architecture will define a clean provider adapter interface.
4. **Frontend Testing Stack:** React + TypeScript testing tools (e.g., Vitest + React Testing Library) will be finalized in Phase 1 alongside project scaffolding.
5. **Risk Score Aggregation Weights:** Exact numeric thresholds for `Low`, `Medium`, `High`, and `Critical` and engine weights will be configurable by Admins and calibrated in Phase 12.
