# TruClaim — Document Intelligence Architecture

**Phase:** 13 (OCR + Gemini AI Document Intelligence)
**Backend Modules:** `backend/app/engines/documents/`, `backend/app/services/ai/`, `backend/app/services/document_service.py`
**Frontend Module:** `frontend/src/components/documents/DocumentIntelligencePanel.tsx`

## 1. End-to-End Pipeline
1. **Secure Upload:** Validates file extension (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`), MIME type, 10 MB size cap, SHA-256 duplicate check, and stores files under gitignored `data/uploads/claims/claim_<id>/<uuid>.<ext>`.
2. **Local OCR:** Extracts page-level text, tables, and confidence scores using `PyMuPDF` (`fitz`) and `RapidOCR` (`rapidocr-onnxruntime` PaddleOCR ONNX models), storing `DocumentPage` and `DocumentExtraction`.
3. **Privacy Gate & PII Redaction:** Redacts SSNs, emails, phone numbers, street addresses, labeled patient names, DOBs, and MRNs locally before any external Gemini call.
4. **Gemini Structured Extraction:** Calls `GeminiProvider` (`google-genai`) with `response_schema=StructuredDocumentExtraction` (`null` for missing values).
5. **Human Verification:** All extracted fields start as `pending` (`unverified`) and require investigator verification, rejection, or audited correction (`original_value` preserved).
6. **Cross-Document Comparison:** `compare_claim_documents` detects date, patient reference, hospital identity, billing total, duplicate charge, and missing document inconsistencies.
