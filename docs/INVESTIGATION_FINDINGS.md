# TruClaim — Investigation Findings & Notes

**Phase:** 15 (Investigation Workflow & Evidence Management)

## 1. Structured Findings
- Creating an `InvestigationFinding` requires at least one valid `supporting_evidence_id` belonging to the investigation.
- Findings follow `draft` -> `under_review` -> `confirmed` | `dismissed`.
- Only Admins can confirm or dismiss formal findings, and a `review_reason` is mandatory.
- A confirmed finding is a human-reviewed investigative conclusion, never an automated fraud verdict.

## 2. Immutable Notes & Activity Timeline
- `InvestigationNote` supports `is_internal` visibility and immutable revisions (`revision_number`, `parent_note_id`).
- `InvestigationActivity` logs cannot be edited or deleted and distinguish `is_system_generated` events from investigator actions.
