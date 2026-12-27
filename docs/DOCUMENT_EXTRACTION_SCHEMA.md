# TruClaim — Document Extraction Schema

**Phase:** 13 (Document Intelligence)
**Schema:** `backend/app/services/ai/schemas.py` (`StructuredDocumentExtraction`)

## Sections & Fields
- **Patient:** `patient_reference`, `age`, `admission_date`, `discharge_date`
- **Hospitalization:** `hospital_name`, `admission_date`, `discharge_date`, `diagnosis`, `procedures`, `length_of_stay_days`
- **Billing:** `bill_number`, `billing_date`, `total_amount`, `room_charges`, `medication_charges`, `procedure_charges`, `other_charges`, `line_items[]`
- **Provider:** `provider_name`, `hospital_association`, `provider_identifier`
- **Policy:** `policy_number`, `coverage_information`, `hospitalization_limit`

Every field records `value` (`null` when absent), `source_page`, `ocr_confidence`, `extraction_confidence`, and `verification_status` (`pending` | `verified` | `corrected` | `rejected`).
