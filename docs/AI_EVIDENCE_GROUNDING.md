# TruClaim — AI Evidence Grounding & Citation Validation

**Phase:** 14 (AI Investigation Copilot)
**Implementation:** `backend/app/services/copilot_grounding.py`

## 1. Integrity Rule
> "The AI must never invent facts, fabricate evidence, or present unverified assumptions as confirmed findings."

## 2. Retrieval & Citation Validation
1. `retrieve_claim_evidence_context(claim)` builds a claim-scoped JSON bundle and a `valid_source_keys` set of exact database IDs across `claim`, `risk_assessment`, `detection_signal`, `document`, `extracted_field`, `document_inconsistency`, `graph_finding`, `evidence_record`, and `investigation_activity`.
2. `validate_and_ground_response(response, context)` checks every citation in `verified_facts`, `hypotheses`, and `recommendations` against `valid_source_keys`.
3. Any `VerifiedFactItem` lacking at least one valid retrieved citation is **removed from `verified_facts`** and logged in `evidence_gaps`, setting `citations_validated = False`.
4. When `verified_facts` is empty, `insufficient_evidence` is set to `True`.
