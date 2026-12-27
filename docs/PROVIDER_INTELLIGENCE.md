# TruClaim — Provider Intelligence

**Phase:** 16 (Advanced Analytics)
**Endpoint:** `GET /api/v1/analytics/providers`

Aggregates `HealthcareProvider` -> `ClaimProviderLink` -> `HospitalizationClaim` using SQL `COUNT(DISTINCT claim_id)`, `COUNT(DISTINCT patient_id)`, `SUM(total_billed_amount)`, `AVG(total_billed_amount)`, and high-value claim count (`total_billed_amount >= $25,000.00`). High claim concentration reflects billing volume only and never constitutes an accusation of fraud.
