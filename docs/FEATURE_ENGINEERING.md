# TruClaim — Feature Engineering Specification

Implemented in `backend/app/engines/anomaly/features.py` (`FEATURE_SCHEMA_VERSION = "1.0.0"`).

## 1. Feature Definitions

| Feature | Calculation & Source |
| --- | --- |
| `total_billed_amount` | Non-negative float of `claims.total_billed_amount` |
| `length_of_stay_days` | Non-negative integer of `claims.length_of_stay_days` |
| `billed_per_day` | `total_billed_amount / max(1, length_of_stay_days)` |
| `claim_item_count` | Count of `claim_items` rows for the claim |
| `item_total_mean` | Mean `total_price` across `claim_items` (`0.0` if unitemized) |
| `item_total_std` | Standard deviation of `claim_items.total_price` (`0.0` if `< 2` items) |
| `item_total_max` | Maximum `claim_items.total_price` (`0.0` if unitemized) |
| `surgical_item_count` | Count of `claim_items` with `category == "surgery"` |
| `secondary_diagnosis_count` | Length of `secondary_diagnosis_codes_json` array |
| `procedure_count` | Length of `procedure_codes_json` array |
| `provider_claims_30d` | Max 30-day claim count across linked `healthcare_providers` |
| `patient_admissions_30d` | Patient inpatient admission count in the 30 days ending at `admission_date` |

## 2. Privacy & Leakage Controls

- **Zero PII:** Patient references, contact hashes, names, and claim numbers are excluded.
- **Zero Target Leakage:** `status`, `approved_amount`, `risk_assessments`, and rule hits are excluded.
- **Consistent Preprocessing:** Both training and inference use `build_feature_dataframe` / `extract_claim_feature_dict` and the persisted `SimpleImputer` + `StandardScaler` pipeline.
