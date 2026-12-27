# TruClaim — Analytics Metric Definitions

**Phase:** 16 (Advanced Analytics & Fraud Intelligence Dashboard)

| Metric | Source Tables | Calculation | Date Field | Permission |
|---|---|---|---|---|
| `total_claims_processed` | `claims` | `COUNT(id)` within window | `claims.created_at` | `admin:analytics:view` |
| `claims_delta_pct` | `claims` | `((current - prior) / prior) * 100` (null if `prior == 0`) | `claims.created_at` | `admin:analytics:view` |
| `risk_category_breakdown` | `risk_assessments`, `claims` | `COUNT(latest RiskAssessment.id)` per `risk_category` | `claims.created_at` | `admin:analytics:view` |
| `signals_by_engine` | `detection_signals`, `risk_assessments` | `COUNT(DetectionSignal.id)` grouped by `engine_type` on latest assessment per claim | Latest assessment | `admin:analytics:view` |
| `investigation_completion_rate` | `investigations` | `(completed + closed) / total * 100` | Current state | `admin:analytics:view` |
| `overdue_investigations` | `investigations` | `due_date < utc_now()` and status not in `('completed', 'closed')` | `due_date` | `admin:analytics:view` / Investigator (assigned) |
| `pending_field_verifications` | `extracted_fields` | `COUNT(id)` where `verification_status == 'pending'` | Current state | `admin:analytics:view` / Investigator (assigned) |

**Limitations:** CMS DE-SynPUF has no confirmed fraud labels; missing outcomes are never treated as confirmed non-fraud.
