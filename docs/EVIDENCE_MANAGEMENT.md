# TruClaim — Evidence Management

**Phase:** 15 (Investigation Workflow & Evidence Management)
**Model:** `EvidenceRecord` (`backend/app/models/investigation.py`)

## 1. Evidence Integrity & Versioning
- Newly registered evidence starts as `collected` (`is_verified = False`).
- Uploaded evidence files are validated (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.txt`, `.csv`, max 10 MB), hashed with SHA-256, deduplicated per investigation, and stored under gitignored `data/uploads/evidence/inv_<id>/`.
- Original evidence files are never overwritten; updates create a new `EvidenceRecord` with `version = parent.version + 1` and `parent_evidence_id`.

## 2. Review Workflow
- Evidence transitions through `collected` -> `under_review` -> `verified` | `rejected` with required `review_note` for verification/rejection, recording `reviewed_by_id`, `reviewed_at`, timeline activity, and investigator notifications.
