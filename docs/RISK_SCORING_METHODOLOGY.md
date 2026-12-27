# TruClaim — Risk Scoring Methodology (Phase 10 Rule Aggregation)

## 1. Transparent Rule Score Aggregation

Each triggered rule emits a deterministic score contribution:
- `RULE_BILL_HIGH_AMOUNT`: `45.00` (or `60.00` if `> 2x` total threshold)
- `RULE_BILL_DUPLICATE_ITEMS`: `50.00`
- `RULE_HOSP_UNBUNDLED_SURGERY`: `45.00`
- `RULE_DATA_INCONSISTENCY`: `45.00`
- `RULE_PROV_HIGH_VALUE_CONCENTRATION`: `40.00`
- `RULE_BILL_ITEM_TOTAL_MISMATCH`: `30.00`
- `RULE_HOSP_EXTENDED_LOS`, `RULE_HOSP_FREQUENT_READMISSION`, `RULE_PROV_HIGH_CLAIM_FREQUENCY`, `RULE_PROV_SHARED_ENTITY_CLUSTER`: `25.00`

The rule-based `overall_score` is `min(100.00, sum(triggered_signal_scores))`.

## 2. Risk Category Thresholds

| Score Range | Risk Category |
| --- | --- |
| `0.00 – 19.99` | `Low` |
| `20.00 – 44.99` | `Medium` |
| `45.00 – 74.99` | `High` |
| `75.00 – 100.00` | `Critical` |

## 3. Explainability & Human Oversight

- `model_confidence` remains `null` for deterministic rule-only assessments (never conflating rule hits with ML probability).
- Every `RiskAssessment` preserves an explicit `explanation_summary` listing all triggered rules and stating that rule signals do not constitute confirmed fraud.
