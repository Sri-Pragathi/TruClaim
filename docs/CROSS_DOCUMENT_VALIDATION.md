# TruClaim — Cross-Document Validation

**Phase:** 13 (Document Intelligence)
**Engine:** `backend/app/engines/documents/comparator.py`

## Detected Inconsistency Categories
- `conflicting_admission_date` (High): Different admission dates across claim documents.
- `conflicting_discharge_date` (High): Different discharge dates across claim documents.
- `patient_reference_mismatch` (Critical): Conflicting patient references across documents.
- `hospital_identity_inconsistency` (High): Conflicting hospital names across documents.
- `billing_total_discrepancy` (High): Differing billing totals across documents or vs `HospitalizationClaim.total_billed_amount`.
- `duplicate_charge` (High): Identical itemized description + amount appearing multiple times.
- `missing_supporting_document` (Medium): Itemized bill uploaded without an accompanying discharge summary.

Inconsistencies are persisted in `document_inconsistencies` as investigative leads (`open` | `resolved` | `dismissed`) and never automatically label a claim as fraud.
