# TruClaim — System Administration & Audit Intelligence

**Phase:** 18 (System Administration, Configuration & Audit Intelligence)
**Backend:** `backend/app/services/system_admin_service.py`, `backend/app/api/system_admin.py`, `backend/app/models/admin_config.py`
**Frontend:** `frontend/src/components/admin/SystemAdminPanel.tsx` (inside Admin Dashboard `Settings`)

## 1. Subsystem Health Monitoring
`GET /api/v1/admin/system-health` performs real checks (Database `SELECT 1`, Gemini configuration check without exposing keys, OCR imports, ML artifact SHA-256 verification, NetworkX run status, and claim counts) and reports `Healthy`, `Degraded`, `Unavailable`, or `Not Configured`.

## 2. Detection Rule & ML Model Governance
- **Rule Management:** Admins can search rules, toggle `enabled`, adjust non-negative thresholds, inspect `RuleConfigurationHistory`, and roll back to any prior `config_version` without altering historical assessments.
- **ML Model Lifecycle:** Admins can verify SHA-256 artifact integrity, activate verified models (`422` if missing/corrupted), deactivate, or retire models.

## 3. Operational Settings & Audit Intelligence
- `system_settings` blocks secret-like keys (`SECRET`, `API_KEY`, `PASSWORD`, `TOKEN`, `PRIVATE_KEY`).
- Audit logs remain strictly append-only (`GET /api/v1/admin/audit-intelligence` and CSV export).
