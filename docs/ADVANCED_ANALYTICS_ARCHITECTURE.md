# TruClaim — Advanced Analytics Architecture

**Phase:** 16 (Advanced Analytics & Fraud Intelligence Dashboard)
**Backend:** `backend/app/services/fraud_analytics_service.py`, `backend/app/api/analytics.py`
**Frontend:** `UnifiedIntelligenceSection.tsx` (Admin), `InvestigatorPersonalAnalyticsSection.tsx` (Investigator)

## 1. Design Principles
- Uses SQL `func.count`, `func.sum`, `func.avg`, `func.max`, and `group_by` aggregations rather than loading full tables into memory.
- Deduplicates repeated claim evaluations via `_latest_assessment_subquery()` (`max(RiskAssessment.id)` per `claim_id`).
- Reuses persisted `GraphAnalysisRun` and `GraphNetworkFinding` records instead of recomputing NetworkX on dashboard loads.
- Strictly enforces RBAC: `/api/v1/analytics/executive` and `/providers` require `Permission.ADMIN_ANALYTICS_VIEW`; `/investigator` is scoped to `assigned_investigator_id == g.current_user.id`.
