# TruClaim — Database Design (Preliminary)

## 1. Design Principles

- **ORM-First Portability:** All tables, relationships, constraints, and migrations are defined via SQLAlchemy (with Alembic for schema migrations starting in Phase 5) to ensure compatibility between SQLite (development) and PostgreSQL (production).
- **Immutability for Evidence & Audits:** Audit logs, original uploaded document metadata/hashes, and historical model/risk assessments are append-only or versioned—never silently overwritten.
- **Hospitalization Claim Focus:** Schema models inpatient-specific attributes (admission/discharge timestamps, length of stay, diagnosis/procedure codes, itemized billing lines).

---

## 2. Core Entities & Relationships

```mermaid
erDiagram
    USERS ||--o{ INVESTIGATIONS : "assigned_to"
    USERS ||--o{ AUDIT_LOGS : "performs"
    PATIENTS ||--o{ CLAIMS : "subject_of"
    PROVIDERS ||--o{ CLAIMS : "submits"
    CLAIMS ||--o{ CLAIM_ITEMS : "contains"
    CLAIMS ||--o{ RISK_ASSESSMENTS : "evaluated_by"
    RISK_ASSESSMENTS ||--o{ DETECTION_SIGNALS : "composed_of"
    CLAIMS ||--o{ DOCUMENTS : "supported_by"
    DOCUMENTS ||--o{ DOCUMENT_EXTRACTIONS : "produces"
    CLAIMS ||--o{ INVESTIGATIONS : "triggers"
    INVESTIGATIONS ||--o{ INVESTIGATION_NOTES : "records"
    INVESTIGATIONS ||--o{ INVESTIGATION_REPORTS : "generates"
    ML_MODELS ||--o{ RISK_ASSESSMENTS : "scores"
```

---

## 3. Preliminary Entity Definitions

| Entity | Purpose & Key Attributes (Preliminary) |
| --- | --- |
| `users` | System accounts (`id`, `email`, `full_name`, `password_hash`, `role` [`admin` \| `investigator`], `is_active`, `created_at`, `last_login_at`). |
| `patients` | Synthetic/de-identified beneficiary records (`id`, `external_patient_ref`, `age_band`, `gender`, `region`, `shared_contact_hash`). No real PII. |
| `providers` | Hospital/facility and attending provider entities (`id`, `provider_code`, `name`, `facility_type`, `region`, `specialty`, `risk_tier`). |
| `claims` | Hospitalization insurance claims (`id`, `claim_number`, `patient_id`, `provider_id`, `admission_date`, `discharge_date`, `length_of_stay`, `primary_diagnosis_code`, `procedure_codes`, `total_billed_amount`, `approved_amount`, `status`, `created_at`). |
| `claim_items` | Itemized hospitalization charges (`id`, `claim_id`, `item_code`, `category`, `description`, `quantity`, `unit_price`, `total_price`). |
| `risk_assessments` | Per-claim aggregated risk snapshot (`id`, `claim_id`, `overall_score`, `risk_category` [`Low` \| `Medium` \| `High` \| `Critical`], `model_confidence`, `ml_model_id`, `explanation_summary`, `assessed_at`). |
| `detection_signals` | Individual engine outputs (`id`, `risk_assessment_id`, `engine_type` [`rule` \| `ml` \| `anomaly` \| `graph`], `signal_code`, `signal_name`, `score`, `confidence`, `severity`, `explanation`, `evidence_ref_json`). |
| `documents` | Uploaded claim documents (`id`, `claim_id`, `uploaded_by`, `document_type`, `original_filename`, `storage_path`, `mime_type`, `file_size_bytes`, `sha256_hash`, `uploaded_at`). |
| `document_extractions` | OCR & structured extraction results (`id`, `document_id`, `ocr_engine`, `raw_text`, `structured_json`, `ocr_confidence`, `discrepancies_json`, `verification_status`, `verified_by`, `verified_at`). |
| `investigations` | Claim investigation cases (`id`, `claim_id`, `assigned_investigator_id`, `status`, `priority`, `escalated_to_admin`, `opened_at`, `closed_at`). |
| `investigation_notes` | Chronological investigator notes & evidence links (`id`, `investigation_id`, `author_id`, `note_type`, `content`, `evidence_refs_json`, `created_at`). |
| `investigation_reports` | Generated investigation summaries (`id`, `investigation_id`, `generated_by`, `report_format`, `summary_content`, `ai_assisted`, `created_at`). |
| `ml_models` | Model registry (`id`, `model_name`, `version`, `algorithm`, `metrics_json`, `is_active`, `trained_at`). |
| `audit_logs` | Immutable security & operational trail (`id`, `actor_id`, `actor_role`, `action`, `resource_type`, `resource_id`, `details_json`, `ip_address`, `created_at`). |
| `system_configs` | Admin-managed thresholds & rules config (`id`, `config_key`, `config_value_json`, `updated_by`, `updated_at`). |

---

## 4. SQLite to PostgreSQL Migration Notes

- Avoid SQLite-specific types or syntax; use SQLAlchemy portable types (`String`, `Integer`, `Numeric`, `DateTime(timezone=True)`, `JSON` / `Text` abstraction).
- Use `Numeric(12, 2)` for currency amounts rather than floating-point types to prevent rounding drift.
- Full schema normalization, indexing strategy, and Alembic migration scripts will be implemented in **Phase 5**, with PostgreSQL cutover and verification in **Phase 20**.
