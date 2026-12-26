# TruClaim — Entity Relationship Design

## 1. Mermaid Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ AUDIT_LOGS : "performs"
    USERS ||--o{ INVESTIGATIONS : "assigned_to"
    USERS ||--o{ INVESTIGATION_ASSIGNMENTS : "assigned_in"
    USERS ||--o{ NOTIFICATIONS : "receives"

    PATIENTS ||--o{ INSURANCE_POLICIES : "holds"
    PATIENTS ||--o{ CLAIMS : "subject_of"
    HOSPITALS ||--o{ HEALTHCARE_PROVIDERS : "affiliates"
    HOSPITALS ||--o{ CLAIMS : "treats_at"
    INSURANCE_POLICIES ||--o{ CLAIMS : "covers"

    CLAIMS ||--o{ CLAIM_ITEMS : "itemizes"
    CLAIMS ||--o{ CLAIM_PROVIDER_LINKS : "links"
    HEALTHCARE_PROVIDERS ||--o{ CLAIM_PROVIDER_LINKS : "participates_in"
    CLAIMS ||--o{ CLAIM_STATUS_HISTORY : "tracks"

    CLAIMS ||--o{ CLAIM_DOCUMENTS : "supported_by"
    CLAIM_DOCUMENTS ||--o{ DOCUMENT_EXTRACTIONS : "produces"

    CLAIMS ||--o| INVESTIGATIONS : "opens"
    INVESTIGATIONS ||--o{ INVESTIGATION_ASSIGNMENTS : "records"
    INVESTIGATIONS ||--o{ EVIDENCE_RECORDS : "collects"
    INVESTIGATIONS ||--o{ INVESTIGATION_FINDINGS : "concludes"
    INVESTIGATIONS ||--o{ INVESTIGATION_NOTES : "annotates"
    INVESTIGATIONS ||--o{ INVESTIGATION_ACTIVITIES : "logs"

    ML_MODELS ||--o{ RISK_ASSESSMENTS : "scores"
    CLAIMS ||--o{ RISK_ASSESSMENTS : "evaluated_by"
    RISK_ASSESSMENTS ||--o{ DETECTION_SIGNALS : "emits"
    CLAIMS ||--o{ GRAPH_RELATIONSHIP_REFS : "maps"
    CLAIMS ||--o{ AI_HYPOTHESES : "suggests"
```

---

## 2. Cardinality Summary

| Relationship | Cardinality | Delete Policy | Rationale |
| --- | --- | --- | --- |
| `patients` → `claims` | `1 : N` | `RESTRICT` | Prevents orphaned hospitalization claims. |
| `hospitals` → `claims` | `1 : N` | `RESTRICT` | Preserves facility provenance on claims. |
| `patients` → `insurance_policies` | `1 : N` | `RESTRICT` | Preserves policy history. |
| `claims` → `claim_items` | `1 : N` | `CASCADE` | Line items belong exclusively to parent claim. |
| `claims` ↔ `healthcare_providers` | `M : N` via `claim_provider_links` | `CASCADE` (claim) / `RESTRICT` (provider) | Models attending, surgical, referring, and billing roles per claim. |
| `claims` → `investigations` | `1 : 0..1` | `CASCADE` | Enforces one investigation case per claim (`unique=True` on `claim_id`). |
| `claim_documents` → `document_extractions` | `1 : N` | `CASCADE` | Preserves OCR extraction versions per uploaded document. |
| `risk_assessments` → `detection_signals` | `1 : N` | `CASCADE` | Keeps Rule, ML, Anomaly, and Graph signals independently auditable. |
| `users` → `audit_logs` | `1 : N` | `SET NULL` | Audit history remains intact even if a user record is archived. |
