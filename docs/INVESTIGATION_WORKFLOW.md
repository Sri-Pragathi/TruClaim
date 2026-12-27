# TruClaim — Investigation Workflow & Lifecycle

**Phase:** 15 (Investigation Workflow & Evidence Management)
**Service:** `backend/app/services/investigation_service.py`
**UI:** `frontend/src/pages/InvestigationsListPage.tsx`, `InvestigationDetailPage.tsx`

## 1. Supported Statuses & Valid Transitions
- `open` -> `assigned`, `in_progress`, `escalated`, `closed`
- `assigned` -> `in_progress`, `pending_evidence`, `under_review`, `escalated`, `closed`
- `in_progress` -> `pending_evidence`, `pending_review`, `under_review`, `completed`, `escalated`
- `pending_evidence` -> `in_progress`, `under_review`, `escalated`
- `pending_review` -> `under_review`, `in_progress`, `completed`, `escalated`, `closed`
- `under_review` -> `in_progress`, `pending_evidence`, `completed`, `escalated`, `closed`
- `completed` -> `closed`, `under_review`
- `escalated` -> `under_review`, `in_progress`, `completed`, `closed`
- `closed` -> `under_review` (Admin-only reopen with required reason)

## 2. Completion, Due Dates & Workload
- Completing or closing an investigation requires a non-empty `completion_summary`.
- Overdue status is computed dynamically (`due_date < utc_now()` for non-completed/non-closed cases).
- Admins can view per-investigator workload (`/api/v1/investigations/workload`) and reassign cases with documented reasons and automatic notifications.
