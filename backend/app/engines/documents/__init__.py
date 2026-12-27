"""TruClaim Document Intelligence engines: OCR, Privacy Gate, and Comparison."""

from app.engines.documents.ocr import (
    DocumentOCRResult,
    OCRExtractionError,
    PageOCRResult,
    extract_document_ocr,
    normalize_ocr_text,
)
from app.engines.documents.privacy import (
    PrivacyGateConfig,
    SanitizedTextResult,
    sanitize_text_for_external_ai,
)

__all__ = [
    "DocumentOCRResult",
    "OCRExtractionError",
    "PageOCRResult",
    "PrivacyGateConfig",
    "SanitizedTextResult",
    "extract_document_ocr",
    "normalize_ocr_text",
    "sanitize_text_for_external_ai",
]
