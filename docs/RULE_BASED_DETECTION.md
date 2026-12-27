# TruClaim — Rule-Based FWA Detection Engine

Implemented in `backend/app/engines/rules/` and `backend/app/services/detection_service.py`.

## 1. Architecture

- **Rule Contract (`base.py`):** Each `RuleDefinition` encapsulates `rule_id`, `name`, `description`, `category`, `severity`, `version`, `enabled`, `thresholds`, and an isolated `evaluator(RuleContext, thresholds) -> RuleHit | None`.
- **Rule Registry (`registry.py`):** `RuleRegistry` manages rule registration and executes all enabled rules without coupling business logic to persistence.
- **Detection Service (`detection_service.py`):** Builds validated `RuleContext` from SQLAlchemy records, prevents duplicate signals on unchanged claim data via a SHA-256 `claim_fingerprint`, preserves prior `RiskAssessment` history on re-evaluation, and records `claim.rule_evaluated` in `AuditLog`.

## 2. Implemented Rules (v1.0.0)

| Rule ID | Category | Severity | Default Thresholds & Trigger |
| --- | --- | --- | --- |
| `RULE_BILL_HIGH_AMOUNT` | `billing_anomaly` | `High` | `total_billed_amount > $50,000.00` or `daily_rate > $12,000.00/day` |
| `RULE_BILL_DUPLICATE_ITEMS` | `billing_anomaly` | `High` | Repeated identical `(item_code, unit_price, quantity)` within a claim or overlapping patient stays |
| `RULE_BILL_ITEM_TOTAL_MISMATCH` | `data_inconsistency` | `Medium` | `abs(total_billed_amount - sum(items)) > $1.00` when itemized lines exist |
| `RULE_HOSP_EXTENDED_LOS` | `hospitalization_anomaly` | `Medium` | `length_of_stay_days > 10` |
| `RULE_HOSP_FREQUENT_READMISSION` | `hospitalization_anomaly` | `Medium` | `>= 2` inpatient admissions for the same patient within 30 days |
| `RULE_HOSP_UNBUNDLED_SURGERY` | `hospitalization_anomaly` | `High` | `>= 2` separate `surgery` line items on a single stay |
| `RULE_PROV_HIGH_CLAIM_FREQUENCY` | `provider_anomaly` | `Medium` | Linked provider has `>= 5` inpatient claims in 30 days |
| `RULE_PROV_HIGH_VALUE_CONCENTRATION` | `provider_anomaly` | `High` | Linked provider has `>= 3` claims and `>= 60%` `>= $40,000.00` |
| `RULE_PROV_SHARED_ENTITY_CLUSTER` | `provider_anomaly` | `Medium` | Patient shares `shared_contact_hash` with `>= 3` synthetic patient records |
| `RULE_DATA_INCONSISTENCY` | `data_inconsistency` | `High` | Missing `primary_diagnosis_code`, `discharge < admission`, or `length_of_stay_days` mismatch |

## 3. Integrity & Limitations

- Triggered rules indicate **potential anomalies for human review**, never confirmed fraud.
- No rules depend on unavailable data (e.g., clinical notes or OCR documents, which arrive in Phase 13).
