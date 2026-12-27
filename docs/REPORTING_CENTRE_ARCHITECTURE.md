# TruClaim — Reporting Centre Architecture

**Phase:** 17 (Advanced Reporting & Export Centre)
**Backend:** `backend/app/services/reporting_service.py`, `reporting_exporters.py`, `backend/app/api/reporting.py`, `backend/app/models/reporting.py`
**Frontend:** `frontend/src/pages/ReportingCentrePage.tsx` (`/reports`)

## 1. Separation of Concerns
- **Data Retrieval (`reporting_service.py`):** Queries SQLAlchemy models with RBAC scoping (`admin` vs investigator-assigned claims), validates filters, enforces `MAX_EXPORT_ROWS = 5000`, and persists `GeneratedReport` metadata.
- **Formatting & Export (`reporting_exporters.py`):** Pure export formatters for **PDF** (`PyMuPDF`), **CSV** (UTF-8 BOM), and **Excel XLSX** (`openpyxl` multi-sheet workbooks with `Summary` and `Report_Data` auto-filter).

## 2. Retention Policy
Generated report files are stored outside source directories under gitignored `data/reports/user_<id>/` with `expires_at` set to 7 days (`RETENTION_DAYS = 7`) and are never exposed via public static URLs.
