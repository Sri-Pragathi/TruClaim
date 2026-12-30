# TruClaim — Changelog

All notable project milestones and phase completions will be recorded in this file.

## [Unreleased]

### Full Product UI/UX Transformation
- Unified authenticated application shell: `BaseLayout.tsx` now renders role-scoped `AdminLayout` (dark Midnight Navy sidebar) or `InvestigatorLayout` (white sidebar with Midnight Navy icons) across all authenticated workspaces (`/claims`, `/claims/:id`, `/investigations`, `/investigations/:id`, `/network`, `/reports`, `/notifications`) with sticky desktop sidebars, compact mobile headers, and route-derived `Breadcrumbs`.
- Added reusable `Breadcrumbs` (`frontend/src/components/ui/Breadcrumbs.tsx`) and `ToastProvider` / `useToast` (`frontend/src/components/ui/Toast.tsx`) primitives wrapped at the root in `App.tsx`.
- Synced `AdminDashboardPage.tsx` and `InvestigatorDashboardPage.tsx` module state with `?module=` URL search parameters so sidebar navigation works seamlessly from any sub-route.
- Organized `ClaimDetailsPage.tsx` into 4 structured tabs (`Overview & Billing`, `AI & Risk Intelligence`, `Documents & OCR`, `All Sections`) with automatic tab switching on rule/ML evaluation.
- Fixed `ParticleField` CSS positioning in `MotionPrimitives.tsx` so `AuthExecutiveLayout` fits cleanly within a `1440×900` viewport, removed stale Foundation/placeholder links from `AuthExecutiveLayout.tsx` and `LoginPage.tsx`, redirected `/register` straight to `/investigator`, and fixed double-prefixed `/api/v1/api/v1/notifications/stream` URLs in `notificationService.ts` via `buildApiUrl`.

### Product Readiness Remediation (P0–P2)
- Replaced `/` `FoundationPage` root route with role-aware `RootRedirect` (`/admin`, `/investigator`, or `/login`), removed `Phase 1 Foundation` and `Design System` from user-facing navigation, and added automatic post-login redirection in `LoginPage.tsx`.
- Eliminated all placeholder cards in `AdminDashboardPage.tsx` and `InvestigatorDashboardPage.tsx`, wired Admin User Management role/status controls to `/api/v1/admin/users/<id>/{role,status}`, and integrated `NotificationBell`, `PWAControls`, `PWABanner`, and direct workspace links into `AdminLayout` and `InvestigatorLayout`.
- Normalized duplicate `/api/v1` path prefixes in `frontend/src/services/api.ts`.
- Added idempotent operator batch intelligence processor (`batch_processing_service.py`, `flask --app run:app process-intelligence`, and `/api/v1/admin/intelligence/{readiness,process-batch}`) and executed it over all 280 existing claims (`250` CMS DE-SynPUF + `30` synthetic) in `truclaim_dev.db`.
- Added [PRODUCT_READINESS_AUDIT.md](./PRODUCT_READINESS_AUDIT.md) and `backend/tests/test_batch_processing.py`.

### PWA Support — Installable Progressive Web App
- Added `frontend/public/manifest.webmanifest`, PNG app icons (`192x192`, `512x512`, `512x512` maskable), and `frontend/public/offline.html` styled with TruClaim's Midnight Navy and Antique Gold tokens.
- Implemented versioned app-shell Service Worker (`frontend/public/sw.js`) that never caches `/api/` or `Authorization`-bearing requests and cleans obsolete caches on activation.
- Added `usePWA` (`frontend/src/hooks/usePWA.ts`), `PWAControls`, and `PWABanner` (`frontend/src/components/pwa/PWABanner.tsx`) integrated into `BaseLayout.tsx`, plus automated tests (`PWABanner.test.tsx`) and [PWA_IMPLEMENTATION.md](./PWA_IMPLEMENTATION.md).

### Phase 25 — Deployment Preparation & Final Release
- Hardened `ProductionConfig` (`backend/app/config/settings.py`) with `SESSION_COOKIE_SECURE`, `SESSION_COOKIE_HTTPONLY`, `SESSION_COOKIE_SAMESITE`, `PREFERRED_URL_SCHEME`, `MAX_CONTENT_LENGTH`, and `RATE_LIMIT_ENABLED`, plus [backend/.env.production.example](../backend/.env.production.example).
- Created platform-independent container & SPA artifacts: [backend/Dockerfile](../backend/Dockerfile), [frontend/Dockerfile](../frontend/Dockerfile), [frontend/nginx.conf](../frontend/nginx.conf), [docker-compose.yml](../docker-compose.yml), and [.dockerignore](../.dockerignore).
- Added [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md), [PRODUCTION_CONFIGURATION.md](./PRODUCTION_CONFIGURATION.md), [DATABASE_BACKUP_AND_RECOVERY.md](./DATABASE_BACKUP_AND_RECOVERY.md), [FINAL_RELEASE_CHECKLIST.md](./FINAL_RELEASE_CHECKLIST.md), and [RELEASE_NOTES.md](./RELEASE_NOTES.md), and updated [README.md](../README.md).

### Phase 24 — End-to-End Testing & Quality Assurance
- Upgraded `react-router-dom` from `6.28.0` to `6.30.6`, resolving `@remix-run/router` advisories (`npm audit --omit=dev` reduced from 3 high to 1 high + 1 moderate in `react-router` v6).
- Added full end-to-end backend integration test (`backend/tests/test_e2e_integration.py`) and frontend routing/lazy-load test (`frontend/src/App.routing.test.tsx`).
- Added [END_TO_END_TEST_PLAN.md](./END_TO_END_TEST_PLAN.md), [QUALITY_ASSURANCE_REPORT.md](./QUALITY_ASSURANCE_REPORT.md), and [KNOWN_ISSUES.md](./KNOWN_ISSUES.md), and updated [README.md](../README.md).
- Fixed `ClaimDocument.sha256_hash` attribute reference in `case_intelligence_service.py` discovered during E2E testing.

### Phase 23 — Security Hardening & Performance Optimization
- Added HTTP security headers (`backend/app/__init__.py`), defensive log secret redaction (`backend/app/utils/logging.py`), and sliding-window rate limiting (`backend/app/utils/rate_limiter.py`) across auth, document/OCR/Gemini, Copilot, reporting, graph, ML, and Admin rule endpoints.
- Hardened document upload validation (`document_service.py`) with magic-byte signature verification (`%PDF-`, PNG, JPEG, WEBP) and strict extension-to-MIME consistency checks.
- Added composite database indexes (`c2f66625c45b`), eliminated N+1 `DocumentExtraction` queries in `list_claim_documents`, and implemented `React.lazy` + `Suspense` route-level code splitting in `frontend/src/App.tsx`.
- Added [SECURITY_AUDIT.md](./SECURITY_AUDIT.md) and [PERFORMANCE_OPTIMIZATION.md](./PERFORMANCE_OPTIMIZATION.md).

### Phase 22 — Advanced AI Intelligence & Predictive Insights
- Added `EmergingPattern` model (`c286b96045c0`) with `pattern_uid` deduplication and verification status.
- Implemented `predictive_intelligence_service.py` and `/api/v1/predictive/*` endpoints for predictive risk & anomaly trends, provider/hospital behavioural profiles, emerging pattern discovery, transparent investigation prioritization, grounded AI predictive narratives, and Admin model governance/drift indicators.
- Built `PredictiveIntelligencePanel` integrated into `AdminDashboardPage` (`ai-insights`) and `InvestigatorDashboardPage` (`overview`).
- Added [PREDICTIVE_INTELLIGENCE.md](./PREDICTIVE_INTELLIGENCE.md).

### Phase 21 — Advanced Fraud Investigation, Case Intelligence & Evidence Correlation
- Added `InvestigationCaseClaim`, `CaseObjective`, `EvidenceCorrelation`, and `CaseRiskAssessment` models (`094dd1110c9b`).
- Implemented `case_intelligence_service.py` and `/api/v1/investigations/<inv_id>/*` endpoints for multi-claim case management, deduplicated cross-claim evidence correlation, Cytoscape.js relationship explorer, versioned case-level risk intelligence, grounded AI case summaries, and PDF/CSV/XLSX case reports.
- Built `CaseIntelligenceWorkspace` integrated into `InvestigationDetailPage`.
- Added [CASE_INTELLIGENCE_ARCHITECTURE.md](./CASE_INTELLIGENCE_ARCHITECTURE.md).

### Phase 20 — Advanced Fraud Intelligence, Explainability & Investigation Decision Support
- Added `IntelligenceConfig` and append-only `UnifiedIntelligenceAssessment` models (`14ce0b834e0b`) for versioned multi-engine risk orchestration.
- Implemented `unified_intelligence_service.py` and `/api/v1/claims/<id>/intelligence/*` + `/api/v1/admin/intelligence/config*` endpoints combining Rules, ML Anomaly, Graph, Document OCR, Data Validation, and Investigation History with missing-engine exclusion, overlap dampening, factor ranking, and version comparison.
- Extended `GeminiProvider` with `generate_unified_risk_explanation` enforcing `Verified Facts`, `AI-Generated Hypotheses`, and `Recommendations` separation with deterministic fallback.
- Built `UnifiedIntelligenceSection` inside `ClaimDetailsPage` and `IntelligenceConfigTab` ("Unified Scoring") inside `SystemAdminPanel`.
- Added [UNIFIED_FRAUD_INTELLIGENCE.md](./UNIFIED_FRAUD_INTELLIGENCE.md).

### Phase 19 — Notifications, Alerts & Real-Time Intelligence
- Extended `Notification` model (`6e5625be8433`) with `investigation_id`, `severity` (`Critical`, `High`, `Medium`, `Low`, `Informational`), `target_url`, `dedup_key`, and `is_dismissed`.
- Implemented centralized deduplicated event engine (`notification_service.py`) hooked into `detection_service.py` (High/Critical risk alerts with Low/Medium noise suppression), `document_service.py` (cross-document inconsistencies), and `graph_service.py` (High/Critical graph leads).
- Extended `/api/v1/notifications/*` with status/severity filtering, pagination, mark-read, mark-all-read, soft dismiss, and authenticated SSE `/api/v1/notifications/stream`.
- Built `NotificationBell` (header badge + dropdown) and `NotificationsPage` (`/notifications`) with SSE + polling fallback.
- Added [NOTIFICATIONS_ARCHITECTURE.md](./NOTIFICATIONS_ARCHITECTURE.md).

### Phase 18 — System Administration, Configuration & Audit Intelligence
- Added `SystemSetting`, `RuleConfiguration`, and `RuleConfigurationHistory` models plus `ml_models.lifecycle_status` (`b29e2ee787d7`).
- Implemented `system_admin_service.py` and Admin-only `/api/v1/admin/*` endpoints for honest subsystem health checks, versioned rule threshold updates & rollback, ML model SHA-256 verification & lifecycle controls, non-secret operational settings, and append-only Audit Intelligence search + CSV export.
- Integrated `SystemAdminPanel` into `AdminDashboardPage` (`Settings` module) with confirmation dialogs.
- Added [SYSTEM_ADMINISTRATION.md](./SYSTEM_ADMINISTRATION.md).

### Phase 17 — Advanced Reporting & Export Centre
- Added `ReportTemplate` and `GeneratedReport` models (`dccebe81a0a3`) with 7-day file retention under gitignored `data/reports/`.
- Implemented `reporting_exporters.py` (`PyMuPDF` PDF with confidentiality labels & page numbers, UTF-8 BOM CSV, `openpyxl` multi-sheet XLSX with auto-filter, and CSV/Excel formula-injection protection) and `reporting_service.py` covering all 10 report categories.
- Added `/api/v1/reports/*` endpoints and `ReportingCentrePage` (`/reports`) with category cards, filter builder, live preview, template management, and authorized download history.
- Added [REPORTING_CENTRE_ARCHITECTURE.md](./REPORTING_CENTRE_ARCHITECTURE.md), [REPORT_TEMPLATES.md](./REPORT_TEMPLATES.md), [REPORT_EXPORT_SECURITY.md](./REPORT_EXPORT_SECURITY.md), and [REPORT_DATA_TRACEABILITY.md](./REPORT_DATA_TRACEABILITY.md).

### Phase 16 — Advanced Analytics & Fraud Intelligence Dashboard
- Implemented SQL-aggregated unified analytics (`backend/app/services/fraud_analytics_service.py`, `backend/app/api/analytics.py`) with date-range presets (`7d`, `30d`, `90d`, `12m`, `custom`, `all`), period-over-period comparisons, deduplicated claim risk counts, provider billing concentration, and assignment-scoped investigator analytics.
- Enhanced `AdminDashboardPage` with `UnifiedIntelligenceSection` (Recharts engine breakdown, provider table, drill-down links) and `InvestigatorDashboardPage` with `InvestigatorPersonalAnalyticsSection`.
- Added [ADVANCED_ANALYTICS_ARCHITECTURE.md](./ADVANCED_ANALYTICS_ARCHITECTURE.md), [ANALYTICS_METRIC_DEFINITIONS.md](./ANALYTICS_METRIC_DEFINITIONS.md), [PROVIDER_INTELLIGENCE.md](./PROVIDER_INTELLIGENCE.md), [RISK_INTELLIGENCE.md](./RISK_INTELLIGENCE.md), and [INVESTIGATION_ANALYTICS.md](./INVESTIGATION_ANALYTICS.md).

### Phase 15 — Investigation Workflow & Evidence Management
- Extended `Investigation`, `InvestigationAssignment`, `EvidenceRecord`, `InvestigationFinding`, `InvestigationNote`, and `InvestigationActivity` (`f6b529a9e8ad`) with full lifecycle transitions, due dates/overdue tracking, SHA-256 evidence versioning, finding review dispositions, and immutable note revisions.
- Implemented `investigation_service.py`, `notification_service.py`, `/api/v1/investigations/*`, `/api/v1/notifications/*`, structured JSON reporting, and `PyMuPDF` PDF report export.
- Built `InvestigationsListPage` (`/investigations`) and `InvestigationDetailPage` (`/investigations/:invId`) integrated into `BaseLayout`.
- Added [INVESTIGATION_WORKFLOW.md](./INVESTIGATION_WORKFLOW.md), [EVIDENCE_MANAGEMENT.md](./EVIDENCE_MANAGEMENT.md), [INVESTIGATION_FINDINGS.md](./INVESTIGATION_FINDINGS.md), and [INVESTIGATION_REPORTING.md](./INVESTIGATION_REPORTING.md).

### Phase 14 — AI Investigation Copilot
- Implemented claim-scoped evidence retrieval, PII privacy gating, prompt-injection defense, and citation validation (`backend/app/services/copilot_grounding.py`, `copilot_service.py`, `copilot_schemas.py`).
- Extended `GeminiProvider` with `generate_copilot_response` enforcing `Verified Facts`, `AI-Generated Hypotheses`, and `Recommendations` separation.
- Added `CopilotConversation` and `CopilotMessage` models (`c924e9c04f0d`), `/api/v1/claims/<id>/copilot/*` endpoints, and audit logging.
- Implemented approved Floating AI Copilot — Option B (`FloatingCopilotAssistant.tsx`) inside `ClaimDetailsPage` with clickable section citations, suggested questions, conversation history, and structured summary generation.
- Added [AI_COPILOT_ARCHITECTURE.md](./AI_COPILOT_ARCHITECTURE.md), [AI_COPILOT_SECURITY.md](./AI_COPILOT_SECURITY.md), [AI_EVIDENCE_GROUNDING.md](./AI_EVIDENCE_GROUNDING.md), and [AI_COPILOT_API.md](./AI_COPILOT_API.md).

### Phase 13 — Document Intelligence (OCR + Gemini AI Extraction)
- Evaluated OCR engines on Windows Python 3.12 and implemented local multi-page PDF/image OCR using `PyMuPDF` (`pymupdf==2.3`) and `RapidOCR` (`rapidocr-onnxruntime==1.4.4`, PaddleOCR ONNX).
- Implemented configurable PII redaction and external-AI privacy gate (`backend/app/engines/documents/privacy.py`) plus `GeminiProvider` adapter (`backend/app/services/ai/gemini_provider.py`, `google-genai==3.12.0`).
- Extended `ClaimDocument`, added `DocumentPage`, `ExtractedField`, and `DocumentInconsistency` models, and applied Alembic migration `7ffa7f4c87b8`.
- Added `/api/v1/claims/<id>/documents/*` REST APIs, cross-document comparison engine (`comparator.py`), and Section 10 `DocumentIntelligencePanel` in `ClaimDetailsPage`.
- Added [DOCUMENT_INTELLIGENCE_ARCHITECTURE.md](./DOCUMENT_INTELLIGENCE_ARCHITECTURE.md), [OCR_ENGINE_EVALUATION.md](./OCR_ENGINE_EVALUATION.md), [GEMINI_INTEGRATION.md](./GEMINI_INTEGRATION.md), [DOCUMENT_EXTRACTION_SCHEMA.md](./DOCUMENT_EXTRACTION_SCHEMA.md), [CROSS_DOCUMENT_VALIDATION.md](./CROSS_DOCUMENT_VALIDATION.md), and [HEALTHCARE_DATA_PRIVACY.md](./HEALTHCARE_DATA_PRIVACY.md).

### Phase 12 — Graph-Based Fraud Network Analysis
- Implemented NetworkX graph engine (`backend/app/engines/graph/`) with typed entities (`patient`, `provider`, `hospital`, `policy`, `claim`), database provenance, connected components, centrality with large-graph pivot safeguard, greedy modularity communities, and 6 suspicious pattern detectors.
- Added `GraphAnalysisRun` and `GraphNetworkFinding` models, extended `GraphRelationshipRef`, and generated Alembic migration `d90df7c7e49b`.
- Added RBAC-scoped `/api/v1/graph/*` REST endpoints (`graph_service.py`, `graph.py`) with fingerprint deduplication and audit logging.
- Built interactive Cytoscape.js **Fraud Network Explorer** (`/network`, `NetworkExplorerPage.tsx`, `CytoscapeNetworkCanvas.tsx`) with entity inspection, legend, and cluster highlighting.
- Added [GRAPH_ANALYSIS_ARCHITECTURE.md](./GRAPH_ANALYSIS_ARCHITECTURE.md), [NETWORK_DETECTION_PATTERNS.md](./NETWORK_DETECTION_PATTERNS.md), and [GRAPH_RISK_SCORING.md](./GRAPH_RISK_SCORING.md).

### Phase 11 — Machine Learning & Anomaly Detection
- Implemented PII-free, leakage-free feature engineering (`backend/app/engines/anomaly/features.py`, `FEATURE_SCHEMA_VERSION = "1.0.0"`).
- Implemented reproducible Isolation Forest training, SHA-256 verified artifact persistence (`data/models/`), `MLModelRegistry` versioning, and SHAP `TreeExplainer` explanations (`model.py`, `anomaly_service.py`).
- Added `/api/v1/ml/models`, `/api/v1/ml/models/train`, `/api/v1/claims/<id>/anomaly-evaluate`, and `/api/v1/claims/<id>/anomaly-assessment` + Claim Details ML Anomaly Assessment UI.
- Added [ML_ANOMALY_DETECTION.md](./ML_ANOMALY_DETECTION.md), [FEATURE_ENGINEERING.md](./FEATURE_ENGINEERING.md), and [MODEL_TRAINING_AND_EVALUATION.md](./MODEL_TRAINING_AND_EVALUATION.md).

### Phase 10 — Rule-Based FWA Detection Engine
- Implemented extensible `RuleRegistry` and 10 hospitalization FWA rules across Billing, Hospitalization, Provider, and Data Inconsistency categories (`backend/app/engines/rules/`).
- Implemented `detection_service.py` with SHA-256 fingerprint duplicate-signal prevention, assessment history preservation, explainable risk aggregation, and audit logging.
- Added `/api/v1/rules`, `/api/v1/claims/<id>/evaluate`, and `/api/v1/claims/<id>/risk-assessment`, plus Claim Details UI integration.
- Added [RULE_BASED_DETECTION.md](./RULE_BASED_DETECTION.md) and [RISK_SCORING_METHODOLOGY.md](./RISK_SCORING_METHODOLOGY.md).

### Phase 9 — Dataset Acquisition & Data Engineering
- Evaluated CMS DE-SynPUF Sample 1 Inpatient Claims (`66,773` rows, `81` columns) and documented suitability/limitations in [DATASET_EVALUATION.md](./DATASET_EVALUATION.md).
- Acquired official CMS Sample 1 Inpatient Claims ZIP (`data/raw/cms_desynpuf/`, gitignored via `data/`) with SHA-256 manifest.
- Implemented 8-stage data engineering pipeline (`backend/app/data_engineering/pipeline.py`), seeded synthetic hospitalization generator (`synthetic_generator.py`), and post-load quality verification (`quality.py`).
- Added [DATA_ENGINEERING_PIPELINE.md](./DATA_ENGINEERING_PIPELINE.md) and [SYNTHETIC_DATA_STRATEGY.md](./SYNTHETIC_DATA_STRATEGY.md).

### Phase 8 — Claims Management Module
- Extended RBAC permissions (`claims:all:view`, `claims:create`, `claims:edit`, `claims:status:update`, `claims:assign`).
- Implemented `/api/v1/claims` REST endpoints, lifecycle state machine, duplicate protection, assignment/reassignment, and audit logging.
- Built `ClaimsListPage` (`/claims`), `ClaimDetailsPage` (`/claims/:claimId`), and `ClaimFormModal` with RBAC-scoped UI controls.
- Added [API_DOCUMENTATION.md](./API_DOCUMENTATION.md).

### Phase 7 — Investigator Dashboard
- `24ac3ee` — Unified Investigator Command Centre (`Sidebar B`), assignment-scoped `/api/v1/investigator/dashboard`, and cross-investigator isolation tests.

### Phase 6 — Admin Dashboard
- `c71ab85` — Admin Dashboard (`Sidebar A`), Recharts analytics, and `/api/v1/admin/dashboard`.

### Phase 5 — Complete Database Architecture
- `f0473cb` — Normalized 25-table SQLAlchemy schema, Alembic migration `53707bf94093`, `ENTITY_RELATIONSHIP_DESIGN.md`, and `DATA_DICTIONARY.md`.

### Phase 4 — Role-Based Access Control
- `b8bdbc5` — Centralized permission matrix, `@require_permissions` / `@require_roles`, `AuditLog`, and frontend `ProtectedRoute`.

### Phase 3 — Login Experience & Authentication Foundation
- `90cbf69` — Executive Split Login/Register UI, `User`, `RevokedToken`, `bcrypt`, and HS256 JWT auth.

### Phase 2 — Brand Identity & Design System
- `93bbe76` — Design tokens, `Sora`/`Inter` typography, Signature Shield SVG, motion system, and 15 UI primitives.

### Phase 1 — Environment & Project Foundation
- `9df1e38` — Flask app factory, SQLite + Flask-Migrate, React + Vite + Tailwind foundation.

### Phase 0 — Master Project Specification & Blueprint
- `ca77e9d` — Initial `docs/` specification suite and updated `README.md`.
