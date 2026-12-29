# TruClaim — API Documentation (Phases 1–8)

Base URL prefix: `/api/v1`

## 1. Health & Readiness
- `GET /api/v1/health` — Application status, API version, DB connectivity, environment.
- `GET /api/v1/health/ready` — Readiness probe (`200` when DB responds to `SELECT 1`, else `503`).

## 2. Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Public registration (locked to `investigator` role; returns `201` + JWT).
- `POST /api/v1/auth/login` — Authenticate with email/password (`200` + JWT).
- `GET /api/v1/auth/me` — Return active authenticated user and DB-derived permissions.
- `POST /api/v1/auth/logout` — Revoke active JWT `jti`.

## 3. Admin & Dashboards (`/api/v1/admin`, `/api/v1/investigator`)
- `GET /api/v1/admin/users`, `POST /api/v1/admin/users`, `PATCH /api/v1/admin/users/<id>/status`, `PATCH /api/v1/admin/users/<id>/role`
- `GET /api/v1/admin/audit-logs`
- `GET /api/v1/admin/dashboard?range=7d|30d|90d|all`
- `GET /api/v1/investigator/dashboard` (strictly scoped to `g.current_user.id`)

## 4. Hospitalization Claims Management (`/api/v1/claims`)

| Method & Path | Permissions | Description |
| --- | --- | --- |
| `GET /api/v1/claims` | `claims:all:view` (Admin) or `claims:assigned:view` (Investigator, scoped to assigned claims) | List, search (`search`), filter (`status`, `risk_category`, `hospital_id`, `provider_id`, `date_from`, `date_to`), sort (`sort_by`, `sort_dir`), and paginate (`page`, `per_page`). |
| `GET /api/v1/claims/metadata` | Same as above | Reference lists (hospitals, providers, statuses; plus patients/policies/investigators for Admin). |
| `GET /api/v1/claims/<id>` | Same + assignment check for Investigators | Complete 12-section claim workspace payload. |
| `GET /api/v1/claims/<id>/history` | Same + assignment check | Chronological `ClaimStatusHistory` entries. |
| `GET /api/v1/claims/<id>/items` | Same + assignment check | Itemized `ClaimItem` rows. |
| `GET /api/v1/claims/<id>/documents` | Same + assignment check | Non-deleted `ClaimDocument` metadata. |
| `POST /api/v1/claims` | `claims:create` (Admin) | Create hospitalization claim (`discharge_date >= admission_date`, non-negative `Numeric(12,2)` amounts, duplicate protection `409`, initial `ClaimStatusHistory` + `AuditLog`). |
| `PATCH /api/v1/claims/<id>` | `claims:edit` (Admin) | Update permitted clinical/billing fields; rejects protected fields (`id`, `claim_number`, `status`, `created_at`, `updated_at`, `is_synthetic`). |
| `POST /api/v1/claims/<id>/status` | `claims:status:update` + assignment check | Validated lifecycle transition (`submitted`, `under_review`, `flagged`, `escalated`, `approved`, `rejected`, `closed`). Investigators are restricted to `under_review`, `flagged`, `escalated`. Requires `reason` and records `ClaimStatusHistory` + `AuditLog`. |
| `POST /api/v1/claims/<id>/assign` | `claims:assign` (Admin) | Assign or reassign an active `investigator` user; updates `Investigation`, `InvestigationAssignment`, `InvestigationActivity`, `Notification`, and `AuditLog`. |

## 5. Rule-Based Detection (`/api/v1/rules`, `/api/v1/claims/<id>/evaluate`)
- `GET /api/v1/rules` — List all registered FWA rules, categories, thresholds, and versions.
- `POST /api/v1/claims/<id>/evaluate` — Execute enabled rules on a claim (Admin or assigned Investigator); prevents duplicate signals on unchanged claim data (`reused_existing`), preserves assessment history, and logs `claim.rule_evaluated`.
- `GET /api/v1/claims/<id>/risk-assessment` — Retrieve latest `RiskAssessment`, `DetectionSignal`s, and `history_count`.

## 6. Machine Learning & Anomaly Detection (`/api/v1/ml`, `/api/v1/claims/<id>/anomaly-*`)
- `GET /api/v1/ml/models` — List registered Isolation Forest models, versions, and training stats.
- `POST /api/v1/ml/models/train` — Admin-only (`admin:config:manage`) controlled training of Isolation Forest; persists artifact under `data/models/` with SHA-256 checksum and logs `ml_model.trained`.
- `POST /api/v1/claims/<id>/anomaly-evaluate` — Run Isolation Forest + SHAP evaluation on a claim (Admin or assigned Investigator); preserves existing rule signals and logs `claim.anomaly_evaluated`.
- `GET /api/v1/claims/<id>/anomaly-assessment` — Retrieve latest ML anomaly score, classification, model version, and top contributing features.

## Phase 12 Graph-Based Fraud Network Endpoints
- `GET /api/v1/graph/overview` — RBAC-scoped graph summary (Admin: full graph; Investigator: assigned claims subgraph).
- `GET /api/v1/graph/networks` — Paginated connected clusters (`page`, `per_page`, `min_risk`).
- `GET /api/v1/graph/networks/<cluster_id>` — Cytoscape-ready `elements` (`nodes`, `edges`) and findings for a connected cluster.
- `GET /api/v1/graph/entities/<entity_type>/<entity_id>` — 2-hop Cytoscape ego-graph neighborhood (`patient`, `provider`, `hospital`, `policy`, `claim`).
- `POST /api/v1/graph/analyze` — Admin-only (`admin:config:manage`) NetworkX analysis execution with fingerprint deduplication and `graph.analysis_run` audit logging.
- `GET /api/v1/graph/findings` — Paginated persisted network findings (`risk_category`, `pattern_type`), scoped by investigator assignments.
- `GET /api/v1/graph/findings/<finding_id>` — Retrieve finding details with RBAC check and `graph.finding_viewed` audit logging.

## Phase 13 Document Intelligence Endpoints
- `GET /api/v1/documents/ai-status` — Safe Gemini configuration status without exposing `GEMINI_API_KEY`.
- `GET /api/v1/claims/<claim_id>/documents` — Paginated list of claim documents.
- `POST /api/v1/claims/<claim_id>/documents` — Multipart upload (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`, max 10 MB, SHA-256 duplicate check).
- `GET /api/v1/claims/<claim_id>/documents/<doc_id>` — Document details, page-level OCR, and extracted fields.
- `GET /api/v1/claims/<claim_id>/documents/<doc_id>/file` — Authorized document file retrieval.
- `POST /api/v1/claims/<claim_id>/documents/<doc_id>/ocr` — Run local PyMuPDF + RapidOCR extraction.
- `POST /api/v1/claims/<claim_id>/documents/<doc_id>/extract` — Run PII redaction gate + Gemini structured JSON extraction.
- `POST /api/v1/claims/<claim_id>/documents/<doc_id>/review` — Mark document as reviewed (`verified`).
- `POST /api/v1/claims/<claim_id>/documents/fields/<field_id>/verify` — Verify or reject an extracted field.
- `PATCH /api/v1/claims/<claim_id>/documents/fields/<field_id>` — Correct an extracted field with required reason and preserved `original_value`.
- `POST /api/v1/claims/<claim_id>/documents/compare` — Run cross-document inconsistency comparison.
- `GET /api/v1/claims/<claim_id>/documents/inconsistencies` — List cross-document inconsistencies.
- `POST /api/v1/claims/<claim_id>/documents/inconsistencies/<inc_id>/resolve` — Resolve or dismiss an inconsistency.

## Phase 15 Investigation Workflow, Evidence & Notification Endpoints
- `GET /api/v1/investigations` — Paginated, RBAC-scoped investigation queue (`status`, `priority`, `overdue_only`, `unassigned_only`, `search`).
- `POST /api/v1/investigations` — Admin-only open investigation for a claim.
- `GET /api/v1/investigations/workload` — Admin-only investigator workload distribution.
- `GET /api/v1/investigations/<inv_id>` — Investigation detail (overview, assignments, evidence, findings, notes, timeline).
- `POST /api/v1/investigations/<inv_id>/status` — Validated lifecycle status transition (requires `completion_summary` for `completed`/`closed`; Admin-only reopen).
- `POST /api/v1/investigations/<inv_id>/assign` — Admin-only assignment/reassignment with reason and notification.
- `POST /api/v1/investigations/<inv_id>/evidence` — Register evidence with optional file upload, SHA-256 deduplication, and versioning.
- `GET /api/v1/investigations/<inv_id>/evidence/<ev_id>/file` — Authorized evidence file download.
- `POST /api/v1/investigations/<inv_id>/evidence/<ev_id>/review` — Review evidence (`under_review`, `verified`, `rejected`).
- `POST /api/v1/investigations/<inv_id>/findings` — Create finding linked to supporting evidence.
- `POST /api/v1/investigations/<inv_id>/findings/<finding_id>/review` — Admin-only confirm/dismiss finding with required reason.
- `POST /api/v1/investigations/<inv_id>/notes` — Add internal note or immutable revision.
- `GET /api/v1/investigations/<inv_id>/report` and `/report/pdf` — Structured JSON report and PDF export.
- `GET /api/v1/notifications` and `POST /api/v1/notifications/<notif_id>/read` — User-scoped notifications and read tracking.

## Phase 16 Unified Fraud Intelligence Analytics Endpoints
- `GET /api/v1/analytics/executive` — Admin-only (`admin:analytics:view`) SQL-aggregated executive analytics (`range`: `7d|30d|90d|12m|custom|all`, `start_date`, `end_date`, `risk_category`, `hospital_id`, `engine`).
- `GET /api/v1/analytics/providers` — Admin-only paginated provider claim concentration and billing analytics.
- `GET /api/v1/analytics/investigator` — Investigator-scoped personal assigned-claim, overdue, and evidence/document review analytics.

## Phase 17 Reporting & Export Centre Endpoints
- `GET /api/v1/reports/categories` — List report categories authorized for the current user and supported export formats (`pdf`, `csv`, `xlsx`).
- `POST /api/v1/reports/preview` — Return live structured report preview JSON.
- `POST /api/v1/reports/generate` — Generate, persist, and audit-log a PDF, CSV, or XLSX report.
- `GET /api/v1/reports/history` — Paginated report generation history scoped by ownership/Admin role.
- `GET /api/v1/reports/history/<report_id>/download` — Authorized file download with `report.downloaded` audit logging.
- `GET/POST /api/v1/reports/templates` — List and save reusable report templates.
- `POST /api/v1/reports/templates/<template_id>/duplicate`, `/run`, and `DELETE .../templates/<template_id>` — Duplicate, re-run, or delete saved templates.

## Phase 18 System Administration & Audit Intelligence Endpoints (Admin-Only)
- `GET /api/v1/admin/system-health` — Live subsystem health checks (`Healthy`, `Degraded`, `Unavailable`, `Not Configured`).
- `GET /api/v1/admin/rules`, `PATCH /api/v1/admin/rules/<rule_id>`, `GET .../history`, `POST .../rollback` — Rule configuration management with immutable version history and rollback.
- `GET /api/v1/admin/ml-models`, `POST /api/v1/admin/ml-models/<model_id>/lifecycle` — ML model inventory, SHA-256 integrity verification, activation, deactivation, and retirement.
- `GET/PUT /api/v1/admin/settings` — Non-secret operational configuration store.
- `GET /api/v1/admin/audit-intelligence` and `/export` — Paginated audit search/filtering and formula-safe CSV export.

## Phase 19 Notification Centre & Real-Time Stream Endpoints
- `GET /api/v1/notifications` — Paginated user-scoped notifications with `status` (`all`, `unread`, `read`) and `severity` (`Critical`, `High`, `Medium`, `Low`, `Informational`) filters.
- `POST /api/v1/notifications/<id>/read` — Mark a specific notification owned by the current user as read.
- `POST /api/v1/notifications/read-all` — Mark all unread, non-dismissed notifications for the current user as read.
- `POST /api/v1/notifications/<id>/dismiss` — Soft-dismiss a notification owned by the current user.
- `GET /api/v1/notifications/stream` — Authenticated user-scoped SSE (`text/event-stream`) notification snapshot stream.

## Phase 20 Unified Fraud Intelligence & Explainability Endpoints
- `POST /api/v1/claims/<claim_id>/intelligence/assess` — Generate a versioned consolidated intelligence assessment (supports `use_ai` for grounded Gemini narrative).
- `GET /api/v1/claims/<claim_id>/intelligence/latest` — Retrieve the latest unified assessment for an authorized claim.
- `GET /api/v1/claims/<claim_id>/intelligence/history` — List all historical unified assessments for an authorized claim.
- `GET /api/v1/claims/<claim_id>/intelligence/compare?v1=<int>&v2=<int>` — Compare two assessment versions (score delta, category change, newly detected & resolved factors).
- `GET/PUT /api/v1/admin/intelligence/config` — Admin-only retrieval and versioned update of aggregation weights, thresholds, and engine statistics.
- `POST /api/v1/admin/intelligence/config/rollback` — Admin-only rollback to a prior `IntelligenceConfig` version.

## Phase 21 Case Intelligence & Evidence Correlation Endpoints
- `GET /api/v1/investigations/<inv_id>/case-intelligence` — Consolidated case overview, linked claims, entities, objectives, correlations, and case risk history.
- `POST /api/v1/investigations/<inv_id>/case-claims` — Link an authorized related claim to an investigation case.
- `POST/PATCH /api/v1/investigations/<inv_id>/objectives[/<obj_id>]` — Create and update case investigation objectives.
- `POST /api/v1/investigations/<inv_id>/correlations/run` and `.../correlations/<corr_id>/verify` — Run deduplicated cross-claim evidence correlation and verify/dismiss findings.
- `GET /api/v1/investigations/<inv_id>/relationship-graph` — Filtered Cytoscape.js graph of authorized case entities and evidence links.
- `POST /api/v1/investigations/<inv_id>/case-risk/assess` — Generate versioned case-level risk assessment.
- `POST /api/v1/investigations/<inv_id>/ai-summary` — Grounded AI case investigation summary (`Verified Facts`, `AI-Generated Hypotheses`, `Recommendations`).
- `GET /api/v1/investigations/<inv_id>/case-report` and `.../export?format=pdf|csv|xlsx` — Consolidated case report JSON and secure PDF/CSV/XLSX exports.

## Phase 22 Predictive Intelligence & Model Governance Endpoints
- `GET /api/v1/predictive/dashboard` — Predictive risk trends, provider/hospital profiles, emerging patterns, prioritized queue, and (Admin-only) model governance.
- `POST /api/v1/predictive/patterns/discover` — Discover and persist deduplicated emerging patterns across authorized claims.
- `POST /api/v1/predictive/patterns/<pattern_id>/verify` — Verify or dismiss an emerging pattern with audit logging.
- `POST /api/v1/predictive/narrative` — Grounded Gemini predictive narrative (`Verified Facts`, `AI-Generated Hypotheses`, `Recommendations`) with prompt-injection defense.
- `GET /api/v1/predictive/admin/model-governance` — Admin-only ML model inventory, SHA-256 integrity, and historical anomaly drift indicators.

## Security Headers & Rate Limiting (Phase 23)
- Sensitive endpoints (`/auth/login`, `/auth/register`, document upload/OCR/extract, Copilot, report generation, graph analysis, ML training, Admin rule updates) enforce sliding-window rate limits returning HTTP `429` with `Retry-After`.
- All API responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, and `Cache-Control: no-store` (except SSE).
