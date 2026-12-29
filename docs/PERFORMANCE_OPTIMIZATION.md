# TruClaim — Performance Optimization Report (Phase 23)

## Backend Optimizations
1. **Composite Database Indexes (`c2f66625c45b`):**
   - Added `ix_notifications_recipient_dismiss_read` on `notifications (recipient_id, is_dismissed, is_read)` to accelerate Notification Centre inbox counts and SSE snapshots.
   - Added `ix_risk_assessments_claim_assessed` on `risk_assessments (claim_id, assessed_at)` to accelerate latest-assessment lookups across dashboards, unified intelligence, and predictive analytics.
2. **N+1 Query Elimination (`backend/app/services/document_service.py`):**
   - Updated `list_claim_documents` to batch-load the latest `DocumentExtraction` records for all paginated document IDs in a single `IN (...)` query rather than querying per document inside `_serialize_document`.

## Frontend Optimizations
1. **Route-Level Code Splitting (`frontend/src/App.tsx`):**
   - Converted heavy route pages (`AdminDashboardPage`, `InvestigatorDashboardPage`, `ClaimDetailsPage`, `ClaimsListPage`, `NetworkExplorerPage`, `ReportingCentrePage`, `InvestigationDetailPage`, `InvestigationsListPage`, `NotificationsPage`, `DesignSystemPage`) to `React.lazy` with `<Suspense>` fallback, splitting the monolithic 1.3 MB bundle into on-demand route chunks.
