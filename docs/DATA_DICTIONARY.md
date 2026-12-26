# TruClaim — Data Dictionary

All timestamps are stored in UTC (`DateTime(timezone=True)`). All monetary values use `Numeric(12, 2)`.

## 1. Identity & Security

| Table | Key Columns | Constraints / Notes |
| --- | --- | --- |
| `users` | `id`, `email` (unique, idx), `full_name`, `password_hash`, `role`, `is_active`, `created_at`, `last_login_at` | `role` in `('admin', 'investigator')`; `password_hash` never serialized. |
| `revoked_tokens` | `id`, `jti` (unique, idx), `revoked_at` | Stores invalidated JWT IDs on logout. |
| `audit_logs` | `id`, `actor_id` (FK `users.id`), `actor_role`, `action` (idx), `resource_type`, `resource_id`, `details_json`, `ip_address`, `created_at` | Append-only security and admin trail. |
| `system_probes` | `id`, `probe_key` (unique), `created_at` | Phase 1 connectivity/migration probe table. |

## 2. Healthcare Entities

| Table | Key Columns | Constraints / Notes |
| --- | --- | --- |
| `patients` | `id`, `external_patient_ref` (unique, idx), `age_band`, `gender`, `region` (idx), `shared_contact_hash` (idx), `is_deleted`, `created_at`, `updated_at` | Synthetic/de-identified only; soft-delete supported. |
| `hospitals` | `id`, `hospital_code` (unique, idx), `name`, `facility_type`, `city`, `region` (idx), `bed_capacity`, `is_active`, `created_at`, `updated_at` | `bed_capacity > 0` when provided. |
| `healthcare_providers` | `id`, `provider_code` (unique, idx), `full_name`, `specialty`, `license_ref`, `hospital_id` (FK `hospitals.id`), `risk_tier`, `is_active`, `created_at`, `updated_at` | `risk_tier` in `('Low', 'Medium', 'High', 'Critical')`. |
| `insurance_policies` | `id`, `policy_number` (unique, idx), `patient_id` (FK `patients.id`), `insurer_name`, `plan_type`, `coverage_limit`, `deductible_amount`, `effective_from`, `effective_to`, `status`, `created_at`, `updated_at` | Monetary fields `>= 0`. |

## 3. Hospitalization Claims

| Table | Key Columns | Constraints / Notes |
| --- | --- | --- |
| `claims` | `id`, `claim_number` (unique, idx), `patient_id`, `hospital_id`, `policy_id`, `admission_date`, `discharge_date`, `length_of_stay_days`, `admission_type`, `primary_diagnosis_code` (idx), `secondary_diagnosis_codes_json`, `procedure_codes_json`, `total_billed_amount`, `approved_amount`, `status` (idx), `is_synthetic`, `created_at`, `updated_at` | `status` in `('submitted', 'under_review', 'flagged', 'escalated', 'approved', 'rejected', 'closed')`; `length_of_stay_days >= 0`; amounts `>= 0`. |
| `claim_items` | `id`, `claim_id` (FK `claims.id`), `item_code`, `category`, `description`, `quantity`, `unit_price`, `total_price`, `created_at` | `quantity > 0`; prices `>= 0`. |
| `claim_provider_links` | `id`, `claim_id` (FK `claims.id`), `provider_id` (FK `healthcare_providers.id`), `provider_role` | Unique on `(claim_id, provider_id, provider_role)`. |
| `claim_status_history` | `id`, `claim_id` (FK `claims.id`), `previous_status`, `new_status`, `changed_by_id` (FK `users.id`), `reason`, `changed_at` | `new_status` validated against `CLAIM_STATUSES`. |

## 4. Document Intelligence

| Table | Key Columns | Constraints / Notes |
| --- | --- | --- |
| `claim_documents` | `id`, `claim_id` (FK `claims.id`), `uploaded_by_id` (FK `users.id`), `document_type`, `original_filename`, `storage_path`, `mime_type`, `file_size_bytes`, `sha256_hash` (idx), `processing_status` (idx), `is_deleted`, `created_at`, `updated_at` | `file_size_bytes > 0`; `processing_status` in `('uploaded', 'queued', 'ocr_completed', 'extracted', 'verified', 'failed')`. |
| `document_extractions` | `id`, `document_id` (FK `claim_documents.id`), `ocr_engine`, `raw_text`, `structured_json`, `ocr_confidence` (`Numeric(5,4)`), `discrepancies_json`, `verification_status`, `verified_by_id` (FK `users.id`), `verified_at`, `created_at`, `updated_at` | `ocr_confidence` in `[0, 1]` when present. |

## 5. Investigation Management

| Table | Key Columns | Constraints / Notes |
| --- | --- | --- |
| `investigations` | `id`, `claim_id` (unique FK `claims.id`), `assigned_investigator_id` (FK `users.id`), `status` (idx), `priority`, `escalated_to_admin`, `opened_at`, `closed_at`, `created_at`, `updated_at` | `status` in `('open', 'in_progress', 'pending_review', 'escalated', 'closed')`; `priority` in `('low', 'medium', 'high', 'critical')`. |
| `investigation_assignments` | `id`, `investigation_id`, `investigator_id`, `assigned_by_id`, `is_active`, `assigned_at`, `unassigned_at` | Tracks investigator assignment history. |
| `evidence_records` | `id`, `investigation_id`, `document_id`, `recorded_by_id`, `evidence_type`, `title`, `summary`, `source_reference`, `is_verified`, `created_at` | Stores verified evidence only (separated from `ai_hypotheses`). |
| `investigation_findings` | `id`, `investigation_id`, `author_id`, `finding_category`, `disposition`, `rationale`, `approved_by_id`, `approved_at`, `created_at`, `updated_at` | Human-reviewed conclusion and disposition. |
| `investigation_notes` | `id`, `investigation_id`, `author_id`, `note_type`, `content`, `created_at`, `updated_at` | Investigator working notes. |
| `investigation_activities` | `id`, `investigation_id`, `actor_id`, `activity_type`, `description`, `metadata_json`, `created_at` | Chronological activity timeline. |

## 6. AI & Risk Intelligence & Communication

| Table | Key Columns | Constraints / Notes |
| --- | --- | --- |
| `ml_models` | `id`, `model_name`, `version`, `algorithm`, `metrics_json`, `is_active`, `trained_at` | Unique on `(model_name, version)`. |
| `risk_assessments` | `id`, `claim_id`, `ml_model_id`, `overall_score` (`Numeric(6,4)`), `risk_category` (idx), `model_confidence` (`Numeric(5,4)`), `explanation_summary`, `assessed_at` | `overall_score` in `[0, 100]`; `risk_category` in `('Low', 'Medium', 'High', 'Critical')`; `model_confidence` in `[0, 1]`. |
| `detection_signals` | `id`, `risk_assessment_id`, `engine_type` (idx), `signal_code`, `signal_name`, `score`, `confidence`, `severity`, `explanation`, `evidence_ref_json`, `created_at` | `engine_type` in `('rule', 'ml', 'anomaly', 'graph')`; `severity` in `RISK_CATEGORIES`. |
| `graph_relationship_refs` | `id`, `claim_id`, `risk_assessment_id`, `source_entity_type`, `source_entity_id`, `target_entity_type`, `target_entity_id`, `relationship_type`, `weight`, `explanation`, `created_at` | Links NetworkX/Cytoscape graph edges to claims. |
| `ai_hypotheses` | `id`, `claim_id`, `investigation_id`, `entry_type`, `content`, `confidence_note`, `requires_verification`, `created_at` | `entry_type` in `('hypothesis', 'recommendation')`. |
| `notifications` | `id`, `recipient_id` (FK `users.id`), `claim_id`, `notification_type`, `title`, `message`, `is_read` (idx), `read_at`, `created_at` | In-app notification & read-status tracking. |
