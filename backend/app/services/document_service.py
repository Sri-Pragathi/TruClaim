"""Service layer for Claim Document upload, OCR, Gemini extraction, verification, and comparison."""

from __future__ import annotations

from decimal import Decimal
import hashlib
import json
from pathlib import Path
from typing import Any
import uuid

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.engines.documents import (
    OCRExtractionError,
    extract_document_ocr,
    sanitize_text_for_external_ai,
)
from app.engines.documents.comparator import compare_claim_documents
from app.extensions import db
from app.models import (
    ClaimDocument,
    DocumentExtraction,
    DocumentInconsistency,
    DocumentPage,
    ExtractedField,
    HospitalizationClaim,
    User,
)
from app.models.base import utc_now
from app.models.document import DOCUMENT_TYPES
from app.services.ai import AIProviderError, GeminiProvider
from app.services.audit_service import record_audit_event
from app.services.claims_service import ClaimServiceError, _ensure_claim_access
from app.services.notification_service import notify_document_inconsistencies

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_UPLOADS_DIR = REPO_ROOT / "data" / "uploads" / "claims"
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
}


ALLOWED_MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _validate_file_signature(raw_bytes: bytes, ext: str, mime_type: str) -> None:
    """Verify MIME matches extension and file header matches known magic-byte signatures."""
    expected_mime = ALLOWED_MIME_BY_EXTENSION.get(ext)
    if expected_mime != mime_type:
        raise DocumentServiceError(
            f"MIME type '{mime_type}' does not match extension '{ext}'.",
            400,
        )
    if ext == ".pdf" and not raw_bytes.startswith(b"%PDF-"):
        raise DocumentServiceError("File signature does not match PDF format.", 400)
    if ext == ".png" and not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise DocumentServiceError("File signature does not match PNG format.", 400)
    if ext in (".jpg", ".jpeg") and not raw_bytes.startswith(b"\xff\xd8\xff"):
        raise DocumentServiceError("File signature does not match JPEG format.", 400)
    if ext == ".webp" and not (
        len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    ):
        raise DocumentServiceError("File signature does not match WEBP format.", 400)


class DocumentServiceError(Exception):
    """Domain error for document intelligence operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_json_safe(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _get_authorized_claim(user: User, claim_id: int) -> HospitalizationClaim:
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise DocumentServiceError("Claim not found.", 404)
    try:
        _ensure_claim_access(claim, user)
        return claim
    except ClaimServiceError as exc:
        raise DocumentServiceError(exc.message, exc.status_code) from exc


def _get_authorized_document(user: User, claim_id: int, doc_id: int) -> ClaimDocument:
    _get_authorized_claim(user, claim_id)
    doc = ClaimDocument.query.filter_by(
        id=doc_id, claim_id=claim_id, is_deleted=False
    ).first()
    if doc is None:
        raise DocumentServiceError("Document not found for this claim.", 404)
    return doc


def _serialize_field(field: ExtractedField) -> dict[str, Any]:
    return {
        "id": field.id,
        "document_id": field.document_id,
        "extraction_id": field.extraction_id,
        "field_category": field.field_category,
        "field_name": field.field_name,
        "extracted_value": field.extracted_value,
        "original_value": field.original_value,
        "source_page": field.source_page,
        "ocr_confidence": float(field.ocr_confidence) if field.ocr_confidence is not None else None,
        "extraction_confidence": (
            float(field.extraction_confidence)
            if field.extraction_confidence is not None
            else None
        ),
        "verification_status": field.verification_status,
        "verified_by_id": field.verified_by_id,
        "verified_at": field.verified_at.isoformat() if field.verified_at else None,
        "correction_reason": field.correction_reason,
    }


def _serialize_document(
    doc: ClaimDocument,
    *,
    include_details: bool = False,
    latest_extraction: DocumentExtraction | None = None,
    extraction_preloaded: bool = False,
) -> dict[str, Any]:
    if not extraction_preloaded:
        latest_extraction = (
            DocumentExtraction.query.filter_by(document_id=doc.id)
            .order_by(DocumentExtraction.id.desc())
            .first()
        )
    payload: dict[str, Any] = {
        "id": doc.id,
        "claim_id": doc.claim_id,
        "document_type": doc.document_type,
        "original_filename": doc.original_filename,
        "mime_type": doc.mime_type,
        "file_size_bytes": doc.file_size_bytes,
        "sha256_hash": doc.sha256_hash,
        "page_count": doc.page_count,
        "processing_status": doc.processing_status,
        "reviewed_by_id": doc.reviewed_by_id,
        "reviewed_at": doc.reviewed_at.isoformat() if doc.reviewed_at else None,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "latest_extraction": (
            {
                "id": latest_extraction.id,
                "ocr_engine": latest_extraction.ocr_engine,
                "ocr_confidence": (
                    float(latest_extraction.ocr_confidence)
                    if latest_extraction.ocr_confidence is not None
                    else None
                ),
                "verification_status": latest_extraction.verification_status,
                "structured_data": _parse_json_safe(latest_extraction.structured_json, {}),
                "discrepancies": _parse_json_safe(latest_extraction.discrepancies_json, {}),
                "created_at": (
                    latest_extraction.created_at.isoformat()
                    if latest_extraction.created_at
                    else None
                ),
            }
            if latest_extraction
            else None
        ),
    }
    if include_details:
        pages = DocumentPage.query.filter_by(document_id=doc.id).order_by(
            DocumentPage.page_number.asc()
        ).all()
        fields = ExtractedField.query.filter_by(document_id=doc.id).order_by(
            ExtractedField.id.asc()
        ).all()
        payload["pages"] = [
            {
                "id": p.id,
                "page_number": p.page_number,
                "ocr_engine": p.ocr_engine,
                "normalized_text": p.normalized_text,
                "tables": _parse_json_safe(p.tables_json, []),
                "ocr_confidence": (
                    float(p.ocr_confidence) if p.ocr_confidence is not None else None
                ),
            }
            for p in pages
        ]
        payload["fields"] = [_serialize_field(f) for f in fields]
    return payload


def _serialize_inconsistency(inc: DocumentInconsistency) -> dict[str, Any]:
    return {
        "id": inc.id,
        "finding_uid": inc.finding_uid,
        "claim_id": inc.claim_id,
        "finding_category": inc.finding_category,
        "severity": inc.severity,
        "documents_involved": _parse_json_safe(inc.documents_involved_json, []),
        "page_references": _parse_json_safe(inc.page_references_json, []),
        "conflicting_values": _parse_json_safe(inc.conflicting_values_json, []),
        "explanation": inc.explanation,
        "supporting_evidence": _parse_json_safe(inc.supporting_evidence_json, []),
        "resolution_status": inc.resolution_status,
        "resolved_by_id": inc.resolved_by_id,
        "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
        "resolution_note": inc.resolution_note,
        "created_at": inc.created_at.isoformat() if inc.created_at else None,
    }


def list_claim_documents(
    user: User, claim_id: int, *, page: int = 1, per_page: int = 20
) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)
    query = ClaimDocument.query.filter_by(
        claim_id=claim_id, is_deleted=False
    ).order_by(ClaimDocument.created_at.desc(), ClaimDocument.id.desc())
    total = query.count()
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    doc_ids = [d.id for d in items]
    ext_map: dict[int, DocumentExtraction] = {}
    if doc_ids:
        for ext in (
            DocumentExtraction.query.filter(DocumentExtraction.document_id.in_(doc_ids))
            .order_by(DocumentExtraction.document_id.asc(), DocumentExtraction.id.desc())
            .all()
        ):
            ext_map.setdefault(ext.document_id, ext)
    return {
        "items": [
            _serialize_document(
                doc,
                latest_extraction=ext_map.get(doc.id),
                extraction_preloaded=True,
            )
            for doc in items
        ],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
    }


def upload_claim_document(
    user: User,
    claim_id: int,
    file_storage: FileStorage | None,
    *,
    document_type: str,
    uploads_dir: Path | None = None,
) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)

    if document_type not in DOCUMENT_TYPES:
        raise DocumentServiceError(
            f"Invalid document_type '{document_type}'. Allowed: {', '.join(DOCUMENT_TYPES)}.",
            400,
        )
    if file_storage is None or not file_storage.filename:
        raise DocumentServiceError("A valid file upload is required.", 400)

    safe_name = secure_filename(file_storage.filename)
    if not safe_name:
        raise DocumentServiceError("Invalid filename.", 400)

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentServiceError(
            f"Unsupported file extension '{ext}'. Allowed: PDF, PNG, JPG, JPEG, WEBP.",
            400,
        )

    mime_type = (file_storage.mimetype or "").lower().split(";")[0].strip()
    if mime_type not in ALLOWED_MIME_TYPES:
        raise DocumentServiceError(
            f"Unsupported MIME type '{mime_type}'.",
            400,
        )

    raw_bytes = file_storage.read()
    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise DocumentServiceError("Uploaded file is empty.", 400)
    if size_bytes > MAX_DOCUMENT_BYTES:
        raise DocumentServiceError("Uploaded file exceeds 10 MB limit.", 400)

    _validate_file_signature(raw_bytes, ext, mime_type)

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    duplicate = ClaimDocument.query.filter_by(
        claim_id=claim_id, sha256_hash=sha256_hash, is_deleted=False
    ).first()
    if duplicate is not None:
        raise DocumentServiceError(
            f"Duplicate document detected (matches '{duplicate.original_filename}').",
            409,
        )

    base_dir = (uploads_dir or DEFAULT_UPLOADS_DIR).resolve()
    claim_dir = (base_dir / f"claim_{claim_id}").resolve()
    if not str(claim_dir).startswith(str(base_dir)):
        raise DocumentServiceError("Unsafe storage path rejected.", 400)
    claim_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{ext}"
    stored_path = (claim_dir / stored_filename).resolve()
    stored_path.write_bytes(raw_bytes)

    doc = ClaimDocument(
        claim_id=claim_id,
        uploaded_by_id=user.id,
        document_type=document_type,
        original_filename=safe_name,
        storage_path=str(stored_path),
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        processing_status="uploaded",
    )
    db.session.add(doc)
    db.session.commit()

    record_audit_event(
        action="document.uploaded",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim_document",
        resource_id=str(doc.id),
        details={
            "claim_id": claim_id,
            "document_type": document_type,
            "filename": safe_name,
            "size_bytes": size_bytes,
        },
    )

    return _serialize_document(doc, include_details=True)


def get_claim_document_detail(user: User, claim_id: int, doc_id: int) -> dict[str, Any]:
    doc = _get_authorized_document(user, claim_id, doc_id)
    return _serialize_document(doc, include_details=True)


def get_document_file_path(user: User, claim_id: int, doc_id: int) -> tuple[Path, str, str]:
    doc = _get_authorized_document(user, claim_id, doc_id)
    path = Path(doc.storage_path).resolve()
    if not path.exists() or not path.is_file():
        raise DocumentServiceError("Stored document file is missing.", 404)
    return path, doc.mime_type, doc.original_filename


def run_document_ocr(user: User, claim_id: int, doc_id: int) -> dict[str, Any]:
    doc = _get_authorized_document(user, claim_id, doc_id)
    file_path = Path(doc.storage_path).resolve()

    try:
        ocr_result = extract_document_ocr(file_path, doc.mime_type)
    except OCRExtractionError as exc:
        doc.processing_status = "failed"
        db.session.commit()
        raise DocumentServiceError(str(exc), 422) from exc

    DocumentPage.query.filter_by(document_id=doc.id).delete()
    for page_res in ocr_result.pages:
        db.session.add(
            DocumentPage(
                document_id=doc.id,
                page_number=page_res.page_number,
                ocr_engine=page_res.ocr_engine,
                raw_text=page_res.raw_text,
                normalized_text=page_res.normalized_text,
                tables_json=json.dumps(page_res.tables),
                ocr_confidence=Decimal(str(page_res.confidence)),
            )
        )

    extraction = DocumentExtraction(
        document_id=doc.id,
        ocr_engine=ocr_result.ocr_engine,
        raw_text=ocr_result.combined_text,
        ocr_confidence=Decimal(str(ocr_result.overall_confidence)),
        verification_status="pending",
    )
    db.session.add(extraction)

    doc.page_count = ocr_result.page_count
    doc.processing_status = "ocr_completed"
    db.session.commit()

    record_audit_event(
        action="document.ocr_completed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim_document",
        resource_id=str(doc.id),
        details={
            "claim_id": claim_id,
            "ocr_engine": ocr_result.ocr_engine,
            "page_count": ocr_result.page_count,
            "ocr_confidence": ocr_result.overall_confidence,
        },
    )

    return _serialize_document(doc, include_details=True)


def run_document_ai_extraction(
    user: User,
    claim_id: int,
    doc_id: int,
    *,
    provider: GeminiProvider | None = None,
) -> dict[str, Any]:
    doc = _get_authorized_document(user, claim_id, doc_id)
    latest_extraction = (
        DocumentExtraction.query.filter_by(document_id=doc.id)
        .order_by(DocumentExtraction.id.desc())
        .first()
    )
    if latest_extraction is None or not latest_extraction.raw_text:
        raise DocumentServiceError(
            "Run OCR on this document before Gemini structured extraction.",
            400,
        )

    sanitized = sanitize_text_for_external_ai(latest_extraction.raw_text)
    if not sanitized.gate_passed:
        raise DocumentServiceError(
            sanitized.blocked_reason or "Privacy gate blocked external AI extraction.",
            403,
        )

    gemini = provider or GeminiProvider()
    try:
        structured = gemini.extract_structured_document(
            sanitized_text=sanitized.sanitized_text,
            document_type=doc.document_type,
        )
    except AIProviderError as exc:
        raise DocumentServiceError(exc.message, exc.status_code) from exc

    structured_dict = structured.model_dump()
    latest_extraction.structured_json = json.dumps(structured_dict)
    latest_extraction.discrepancies_json = json.dumps(
        {
            "privacy_redactions": sanitized.redaction_summary,
            "redaction_count": sanitized.redaction_count,
            "ai_model": gemini.model_name,
            "verification_note": "Extracted fields are AI-generated and unverified until reviewed by an investigator.",
        }
    )

    ExtractedField.query.filter_by(extraction_id=latest_extraction.id).delete()
    ocr_conf = latest_extraction.ocr_confidence

    sections = (
        ("patient", structured.patient),
        ("hospitalization", structured.hospitalization),
        ("billing", structured.billing),
        ("provider", structured.provider),
        ("policy", structured.policy),
    )
    for category, section_obj in sections:
        for fname, fval in section_obj.model_dump().items():
            if fname == "line_items" or not isinstance(fval, dict):
                continue
            raw_val = fval.get("value")
            ext_conf = fval.get("confidence")
            db.session.add(
                ExtractedField(
                    document_id=doc.id,
                    extraction_id=latest_extraction.id,
                    field_category=category,
                    field_name=fname,
                    extracted_value=str(raw_val) if raw_val is not None else None,
                    original_value=str(raw_val) if raw_val is not None else None,
                    source_page=fval.get("source_page"),
                    ocr_confidence=ocr_conf,
                    extraction_confidence=(
                        Decimal(str(round(float(ext_conf), 4)))
                        if ext_conf is not None
                        else None
                    ),
                    verification_status="pending",
                )
            )

    doc.processing_status = "extracted"
    db.session.commit()

    record_audit_event(
        action="document.ai_extracted",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim_document",
        resource_id=str(doc.id),
        details={
            "claim_id": claim_id,
            "model": gemini.model_name,
            "redaction_count": sanitized.redaction_count,
        },
    )

    return _serialize_document(doc, include_details=True)


def verify_extracted_field(
    user: User,
    claim_id: int,
    field_id: int,
    *,
    action: str,
    reason: str | None = None,
) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)
    field = (
        ExtractedField.query.join(ClaimDocument)
        .filter(
            ExtractedField.id == field_id,
            ClaimDocument.claim_id == claim_id,
            ClaimDocument.is_deleted.is_(False),
        )
        .first()
    )
    if field is None:
        raise DocumentServiceError("Extracted field not found for this claim.", 404)
    if action not in ("verify", "reject"):
        raise DocumentServiceError("Action must be 'verify' or 'reject'.", 400)

    field.verification_status = "verified" if action == "verify" else "rejected"
    field.verified_by_id = user.id
    field.verified_at = utc_now()
    if reason:
        field.correction_reason = reason.strip()
    db.session.commit()

    record_audit_event(
        action=f"document.field_{field.verification_status}",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="extracted_field",
        resource_id=str(field.id),
        details={"claim_id": claim_id, "field_name": field.field_name},
    )
    return _serialize_field(field)


def correct_extracted_field(
    user: User,
    claim_id: int,
    field_id: int,
    *,
    corrected_value: str | None,
    reason: str,
) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)
    if not reason or not reason.strip():
        raise DocumentServiceError("A reason is required when correcting an extracted field.", 400)

    field = (
        ExtractedField.query.join(ClaimDocument)
        .filter(
            ExtractedField.id == field_id,
            ClaimDocument.claim_id == claim_id,
            ClaimDocument.is_deleted.is_(False),
        )
        .first()
    )
    if field is None:
        raise DocumentServiceError("Extracted field not found for this claim.", 404)

    if field.original_value is None:
        field.original_value = field.extracted_value
    previous = field.extracted_value
    field.extracted_value = corrected_value
    field.verification_status = "corrected"
    field.verified_by_id = user.id
    field.verified_at = utc_now()
    field.correction_reason = reason.strip()
    db.session.commit()

    record_audit_event(
        action="document.field_corrected",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="extracted_field",
        resource_id=str(field.id),
        details={
            "claim_id": claim_id,
            "field_name": field.field_name,
            "previous_value": previous,
            "original_value": field.original_value,
            "corrected_value": corrected_value,
            "reason": field.correction_reason,
        },
    )
    return _serialize_field(field)


def mark_document_reviewed(user: User, claim_id: int, doc_id: int) -> dict[str, Any]:
    doc = _get_authorized_document(user, claim_id, doc_id)
    doc.processing_status = "verified"
    doc.reviewed_by_id = user.id
    doc.reviewed_at = utc_now()
    db.session.commit()

    record_audit_event(
        action="document.reviewed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim_document",
        resource_id=str(doc.id),
        details={"claim_id": claim_id},
    )
    return _serialize_document(doc, include_details=True)


def run_cross_document_comparison(user: User, claim_id: int) -> dict[str, Any]:
    claim = _get_authorized_claim(user, claim_id)
    docs = ClaimDocument.query.filter_by(claim_id=claim_id, is_deleted=False).all()

    docs_payload: list[dict[str, Any]] = []
    for doc in docs:
        latest_ext = (
            DocumentExtraction.query.filter_by(document_id=doc.id)
            .order_by(DocumentExtraction.id.desc())
            .first()
        )
        structured = _parse_json_safe(latest_ext.structured_json if latest_ext else None, {})
        line_items = (
            structured.get("billing", {}).get("line_items", [])
            if isinstance(structured, dict)
            else []
        )
        fields = ExtractedField.query.filter_by(document_id=doc.id).all()
        docs_payload.append(
            {
                "id": doc.id,
                "original_filename": doc.original_filename,
                "document_type": doc.document_type,
                "fields": [
                    {
                        "field_name": f.field_name,
                        "extracted_value": f.extracted_value,
                        "source_page": f.source_page,
                    }
                    for f in fields
                ],
                "line_items": line_items if isinstance(line_items, list) else [],
            }
        )

    candidates = compare_claim_documents(
        claim_number=claim.claim_number,
        claim_total_billed=claim.total_billed_amount,
        documents=docs_payload,
    )

    DocumentInconsistency.query.filter_by(claim_id=claim_id).delete()
    created: list[DocumentInconsistency] = []
    for cand in candidates:
        inc = DocumentInconsistency(
            finding_uid=cand.finding_uid,
            claim_id=claim_id,
            finding_category=cand.finding_category,
            severity=cand.severity,
            documents_involved_json=json.dumps(cand.documents_involved),
            page_references_json=json.dumps(cand.page_references),
            conflicting_values_json=json.dumps(cand.conflicting_values),
            explanation=cand.explanation,
            supporting_evidence_json=json.dumps(cand.supporting_evidence),
            resolution_status="open",
        )
        db.session.add(inc)
        created.append(inc)
    db.session.commit()

    record_audit_event(
        action="document.cross_compared",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim",
        resource_id=str(claim_id),
        details={"documents_compared": len(docs), "inconsistency_count": len(created)},
    )

    if created:
        severity_rank = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
        top_severity = max(
            (i.severity for i in created),
            key=lambda s: severity_rank.get(s, 0),
            default="High",
        )
        notify_document_inconsistencies(
            claim,
            inconsistency_count=len(created),
            max_severity=top_severity if top_severity in severity_rank else "High",
        )

    return {
        "claim_id": claim_id,
        "documents_compared": len(docs),
        "items": [_serialize_inconsistency(i) for i in created],
        "disclaimer": "Cross-document inconsistencies are investigative leads requiring human review, not confirmed fraud.",
    }


def list_claim_inconsistencies(user: User, claim_id: int) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)
    items = (
        DocumentInconsistency.query.filter_by(claim_id=claim_id)
        .order_by(DocumentInconsistency.id.desc())
        .all()
    )
    return {
        "claim_id": claim_id,
        "items": [_serialize_inconsistency(i) for i in items],
    }


def resolve_inconsistency(
    user: User,
    claim_id: int,
    inc_id: int,
    *,
    resolution_status: str,
    resolution_note: str | None = None,
) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)
    if resolution_status not in ("resolved", "dismissed"):
        raise DocumentServiceError("resolution_status must be 'resolved' or 'dismissed'.", 400)
    inc = DocumentInconsistency.query.filter_by(id=inc_id, claim_id=claim_id).first()
    if inc is None:
        raise DocumentServiceError("Inconsistency finding not found for this claim.", 404)

    inc.resolution_status = resolution_status
    inc.resolved_by_id = user.id
    inc.resolved_at = utc_now()
    if resolution_note:
        inc.resolution_note = resolution_note.strip()
    db.session.commit()

    record_audit_event(
        action="document.inconsistency_resolved",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="document_inconsistency",
        resource_id=str(inc.id),
        details={"claim_id": claim_id, "resolution_status": resolution_status},
    )
    return _serialize_inconsistency(inc)
