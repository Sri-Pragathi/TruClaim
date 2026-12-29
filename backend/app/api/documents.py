"""Document Intelligence REST API endpoints (OCR, Gemini Extraction, Verification, Comparison)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request, send_file

from app.auth.rbac import require_auth
from app.utils.rate_limiter import rate_limit
from app.services.ai import GeminiProvider
from app.services.document_service import (
    DocumentServiceError,
    correct_extracted_field,
    get_claim_document_detail,
    get_document_file_path,
    list_claim_documents,
    list_claim_inconsistencies,
    mark_document_reviewed,
    resolve_inconsistency,
    run_cross_document_comparison,
    run_document_ai_extraction,
    run_document_ocr,
    upload_claim_document,
    verify_extracted_field,
)

documents_bp = Blueprint("documents", __name__)


def _require_claim_role():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return None, (jsonify({"error": "Insufficient permissions."}), 403)
    return user, None


@documents_bp.get("/documents/ai-status")
@require_auth
def document_ai_status():
    user, err = _require_claim_role()
    if err:
        return err
    return jsonify(GeminiProvider().configuration_status()), 200


@documents_bp.get("/claims/<int:claim_id>/documents")
@require_auth
def claim_documents_list(claim_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(100, int(request.args.get("per_page", 20))))
        return jsonify(list_claim_documents(user, claim_id, page=page, per_page=per_page)), 200
    except ValueError:
        return jsonify({"error": "Pagination parameters must be integers."}), 400
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents")
@require_auth
@rate_limit(limit=20, window_seconds=60, scope="document_upload")
def claim_document_upload(claim_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    file_storage = request.files.get("file")
    document_type = (request.form.get("document_type") or "other").strip()
    try:
        result = upload_claim_document(
            user,
            claim_id,
            file_storage,
            document_type=document_type,
        )
        return jsonify(result), 201
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.get("/claims/<int:claim_id>/documents/<int:doc_id>")
@require_auth
def claim_document_detail(claim_id: int, doc_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        return jsonify(get_claim_document_detail(user, claim_id, doc_id)), 200
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.get("/claims/<int:claim_id>/documents/<int:doc_id>/file")
@require_auth
def claim_document_file(claim_id: int, doc_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        path, mime_type, filename = get_document_file_path(user, claim_id, doc_id)
        return send_file(path, mimetype=mime_type, download_name=filename, as_attachment=False)
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents/<int:doc_id>/ocr")
@require_auth
@rate_limit(limit=15, window_seconds=60, scope="document_ocr")
def claim_document_ocr(claim_id: int, doc_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        return jsonify(run_document_ocr(user, claim_id, doc_id)), 200
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents/<int:doc_id>/extract")
@require_auth
@rate_limit(limit=15, window_seconds=60, scope="document_extract")
def claim_document_extract(claim_id: int, doc_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        return jsonify(run_document_ai_extraction(user, claim_id, doc_id)), 200
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents/<int:doc_id>/review")
@require_auth
def claim_document_review(claim_id: int, doc_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        return jsonify(mark_document_reviewed(user, claim_id, doc_id)), 200
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents/fields/<int:field_id>/verify")
@require_auth
def claim_document_field_verify(claim_id: int, field_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action") or "verify").strip()
    reason = payload.get("reason")
    try:
        return (
            jsonify(
                verify_extracted_field(
                    user, claim_id, field_id, action=action, reason=reason
                )
            ),
            200,
        )
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.patch("/claims/<int:claim_id>/documents/fields/<int:field_id>")
@require_auth
def claim_document_field_correct(claim_id: int, field_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    corrected_value = payload.get("corrected_value")
    reason = str(payload.get("reason") or "")
    try:
        return (
            jsonify(
                correct_extracted_field(
                    user,
                    claim_id,
                    field_id,
                    corrected_value=(
                        str(corrected_value) if corrected_value is not None else None
                    ),
                    reason=reason,
                )
            ),
            200,
        )
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents/compare")
@require_auth
def claim_documents_compare(claim_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        return jsonify(run_cross_document_comparison(user, claim_id)), 200
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.get("/claims/<int:claim_id>/documents/inconsistencies")
@require_auth
def claim_documents_inconsistencies(claim_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    try:
        return jsonify(list_claim_inconsistencies(user, claim_id)), 200
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@documents_bp.post("/claims/<int:claim_id>/documents/inconsistencies/<int:inc_id>/resolve")
@require_auth
def claim_document_inconsistency_resolve(claim_id: int, inc_id: int):
    user, err = _require_claim_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    status = str(payload.get("resolution_status") or "resolved").strip()
    note = payload.get("resolution_note")
    try:
        return (
            jsonify(
                resolve_inconsistency(
                    user,
                    claim_id,
                    inc_id,
                    resolution_status=status,
                    resolution_note=note,
                )
            ),
            200,
        )
    except DocumentServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
