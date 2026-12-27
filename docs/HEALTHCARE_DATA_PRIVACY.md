# TruClaim — Healthcare Data Privacy & Gemini Safeguards

**Phase:** 13 (Document Intelligence)
**Implementation:** `backend/app/engines/documents/privacy.py`

## 1. Mandatory Safeguards
- **Synthetic Data Only (Development):** Only synthetic hospitalization documents are used during development and testing.
- **Local OCR First:** Documents are never sent directly as raw files to external LLMs; OCR runs locally first.
- **PII Redaction Gate (`sanitize_text_for_external_ai`):** Redacts SSNs (`[REDACTED_SSN]`), emails (`[REDACTED_EMAIL]`), phone numbers (`[REDACTED_PHONE]`), street addresses (`[REDACTED_ADDRESS]`), labeled patient names (`[REDACTED_NAME]`), DOBs (`[REDACTED_DOB]`), and MRNs (`[REDACTED_MRN]`).
- **Configurable Blocking:** `GEMINI_PRIVACY_ALLOW_EXTERNAL=false` or unredacted PII remaining post-redaction blocks external API calls (`403`).

## 2. Regulatory Limitations
- Pseudonymization and regex/pattern redaction do **not** guarantee full anonymization on arbitrary unstructured clinical text.
- Do **not** use free/unpaid Gemini tiers for sensitive or confidential real-world data.
- TruClaim does **not** claim HIPAA compliance; enabling billing or API keys does not constitute regulatory approval.
