# TruClaim — Changelog

All notable project milestones and phase completions will be recorded in this file.

## [Unreleased]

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
