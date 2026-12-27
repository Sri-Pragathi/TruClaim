# TruClaim — Changelog

All notable project milestones and phase completions will be recorded in this file.

## [Unreleased]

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
