# TruClaim — Case Intelligence, Cross-Claim Correlation & Investigation Decision Support (Phase 21)

## Overview
Phase 21 extends TruClaim's investigation workflow with multi-claim Case Intelligence, Cross-Claim Evidence Correlation, an interactive Cytoscape.js Evidence Relationship Explorer, Case-Level Risk Intelligence, AI-Assisted Case Summaries, and Consolidated Case Reports.

## Relational Schema (`094dd1110c9b`)
- `investigation_case_claims`: Associates multiple related `HospitalizationClaim` records with an `Investigation` (`uq_inv_case_claim`) while preserving the existing primary `Investigation.claim_id` relationship.
- `case_objectives`: Tracks structured investigation objectives and completion status (`pending`, `in_progress`, `completed`, `blocked`).
- `evidence_correlations`: Stores deduplicated (`correlation_uid`) cross-claim correlations (`shared_provider`, `shared_hospital`, `shared_patient_policy`, `repeated_diagnosis_procedure`, `similar_hospitalization`, `financial_pattern`, `document_similarity`, `graph_network_cluster`) with `verification_status` (`unverified`, `verified`, `dismissed`).
- `case_risk_assessments`: Append-only, versioned case-level risk assessments (`uq_case_risk_inv_version`, methodology `case-unified-v1.0`).

## Integrity, Security & RBAC
- Every `/api/v1/investigations/<inv_id>/*` endpoint enforces `_get_authorized_investigation`: Admins access all cases; Investigators access only cases assigned to them (`assigned_investigator_id == user.id`), and cross-claim correlation/linking only reads claims authorized for the caller.
- Analytical correlations and shared attributes are explicitly presented as investigative leads requiring human verification, never as proof of fraud.
- AI case summaries reuse `detect_prompt_injection`, `sanitize_user_question`, and `GeminiProvider` with deterministic fallback separating `Verified Facts`, `AI-Generated Hypotheses`, and `Recommendations`.
