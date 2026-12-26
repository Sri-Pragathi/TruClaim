# TruClaim — Database Design

## 1. Architecture Overview

TruClaim uses a normalized, modular SQLAlchemy schema (`backend/app/models/`) managed via Alembic/Flask-Migrate (`backend/migrations/`). The schema is tailored exclusively to **hospitalization insurance claims**, with strict separation between verified evidence, audit trails, and AI-generated hypotheses.

- **Development Database:** SQLite (`data/truclaim_dev.db`) with `PRAGMA foreign_keys=ON` enforced on every connection.
- **Production Target:** PostgreSQL (Phase 20), enabled by using strictly portable SQLAlchemy column types (`Integer`, `String`, `Text`, `Boolean`, `Date`, `DateTime(timezone=True)`, `Numeric`).
- **Monetary Precision:** All currency amounts (`coverage_limit`, `deductible_amount`, `total_billed_amount`, `approved_amount`, `unit_price`, `total_price`) use `Numeric(12, 2)`—never floating-point.

---

## 2. Domain Modules & Tables (25 Tables)

| Domain | Tables |
| --- | --- |
| **Identity & Security** | `users`, `revoked_tokens`, `audit_logs`, `system_probes` |
| **Healthcare Entities** | `patients`, `hospitals`, `healthcare_providers`, `insurance_policies` |
| **Hospitalization Claims** | `claims`, `claim_items`, `claim_provider_links`, `claim_status_history` |
| **Document Intelligence** | `claim_documents`, `document_extractions` |
| **Investigation Management** | `investigations`, `investigation_assignments`, `evidence_records`, `investigation_findings`, `investigation_notes`, `investigation_activities` |
| **AI & Risk Intelligence** | `ml_models`, `risk_assessments`, `detection_signals`, `graph_relationship_refs`, `ai_hypotheses` |
| **Communication** | `notifications` |

For full entity relationships and column-level definitions, see:
- [Entity Relationship Design](./ENTITY_RELATIONSHIP_DESIGN.md)
- [Data Dictionary](./DATA_DICTIONARY.md)

---

## 3. Indexing, Constraints & Integrity Strategy

- **Foreign Keys & Cascades:**
  - `RESTRICT` on core clinical/financial references (`patients -> claims`, `hospitals -> claims`, `healthcare_providers -> claim_provider_links`, `users -> investigation_assignments`) to prevent orphaned or silently deleted audit-critical records.
  - `CASCADE` on claim-owned children (`claim_items`, `claim_provider_links`, `claim_status_history`, `claim_documents`, `risk_assessments`, `investigations`) and investigation-owned children.
  - `SET NULL` on optional actor/reviewer references (`changed_by_id`, `verified_by_id`, `actor_id`) so historical logs survive user deactivation or cleanup.
- **Check Constraints:** Enforce non-negative monetary values, `length_of_stay_days >= 0`, `quantity > 0`, `file_size_bytes > 0`, `ocr_confidence` in `[0, 1]`, `overall_score` in `[0, 100]`, `model_confidence` in `[0, 1]`, and validated sets for `status`, `risk_category` (`Low`, `Medium`, `High`, `Critical`), `engine_type` (`rule`, `ml`, `anomaly`, `graph`), and `entry_type` (`hypothesis`, `recommendation`).
- **Unique Constraints & Indexes:** Unique business keys (`users.email`, `patients.external_patient_ref`, `hospitals.hospital_code`, `healthcare_providers.provider_code`, `insurance_policies.policy_number`, `claims.claim_number`, `investigations.claim_id`), composite uniqueness on `(claim_id, provider_id, provider_role)` and `(model_name, version)`, and indexes on all foreign keys and high-frequency filters (`status`, `risk_category`, `engine_type`, `sha256_hash`, `is_read`).

---

## 4. Data Privacy & PostgreSQL Migration Considerations

- **Zero Real PII:** `patients` stores de-identified synthetic references (`external_patient_ref`, `age_band`, `gender`, `region`, `shared_contact_hash`) and exposes `to_safe_dict()` for serializers.
- **Evidence vs. AI Separation:** Verified evidence (`evidence_records`) and AI-generated hypotheses/recommendations (`ai_hypotheses`) live in separate tables with explicit `requires_verification` flags.
- **PostgreSQL Cutover (Phase 20):**
  - Alembic migrations (`8a452f11b0ad` → `197d046efd43` → `ce3e4f99d998` → `53707bf94093`) use standard SQLAlchemy types compatible with PostgreSQL `NUMERIC`, `TIMESTAMPTZ`, `BOOLEAN`, and `VARCHAR`/`TEXT`.
  - Downgrading `53707bf94093` drops the Phase 5 domain tables while preserving `users`, `revoked_tokens`, `audit_logs`, and `system_probes` (irreversible for data inside dropped Phase 5 tables if run on a populated DB).
