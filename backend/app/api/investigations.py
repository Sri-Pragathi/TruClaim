"""Investigation Workflow, Evidence, Findings, Notes, and Report REST APIs."""

from __future__ import annotations

import io
from flask import Blueprint, g, jsonify, request, send_file

from app.auth.rbac import require_auth
from app.services.investigation_service import (
    InvestigationServiceError,
    add_investigation_note,
    build_investigation_report,
    create_finding,
    create_investigation,
    get_evidence_file_path,
    get_investigation_detail,
    get_investigator_workload,
    list_investigations,
    reassign_investigation,
    register_evidence,
    render_investigation_report_pdf,
    review_evidence,
    review_finding,
    transition_investigation_status,
)

investigations_bp = Blueprint("investigations", __name__, url_prefix="/investigations")


def _require_inv_role():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return None, (jsonify({"error": "Insufficient permissions."}), 403)
    return user, None


@investigations_bp.get("")
@require_auth
def investigations_list():
    user, err = _require_inv_role()
    if err:
        return err
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(100, int(request.args.get("per_page", 20))))
        return (
            jsonify(
                list_investigations(
                    user,
                    status=request.args.get("status") or None,
                    priority=request.args.get("priority") or None,
                    overdue_only=request.args.get("overdue_only") == "true",
                    unassigned_only=request.args.get("unassigned_only") == "true",
                    search=request.args.get("search") or None,
                    page=page,
                    per_page=per_page,
                )
            ),
            200,
        )
    except ValueError:
        return jsonify({"error": "Invalid pagination parameter."}), 400


@investigations_bp.post("")
@require_auth
def investigation_create():
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        claim_id = int(payload.get("claim_id"))
        inv_id_raw = payload.get("assigned_investigator_id")
        assigned_id = int(inv_id_raw) if inv_id_raw is not None else None
        result = create_investigation(
            user,
            claim_id=claim_id,
            priority=str(payload.get("priority") or "medium"),
            due_date=payload.get("due_date"),
            assigned_investigator_id=assigned_id,
        )
        return jsonify(result), 201
    except (TypeError, ValueError):
        return jsonify({"error": "Valid claim_id is required."}), 400
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.get("/workload")
@require_auth
def investigations_workload():
    user, err = _require_inv_role()
    if err:
        return err
    try:
        return jsonify(get_investigator_workload(user)), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.get("/<int:inv_id>")
@require_auth
def investigation_detail(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    try:
        return jsonify(get_investigation_detail(user, inv_id)), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/status")
@require_auth
def investigation_status_update(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("status") or "").strip()
    try:
        return (
            jsonify(
                transition_investigation_status(
                    user,
                    inv_id,
                    new_status=new_status,
                    reason=payload.get("reason"),
                    completion_summary=payload.get("completion_summary"),
                )
            ),
            200,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/assign")
@require_auth
def investigation_assign(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        investigator_id = int(payload.get("investigator_id"))
        return (
            jsonify(
                reassign_investigation(
                    user,
                    inv_id,
                    investigator_id=investigator_id,
                    reason=payload.get("reason"),
                )
            ),
            200,
        )
    except (TypeError, ValueError):
        return jsonify({"error": "Valid investigator_id is required."}), 400
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/evidence")
@require_auth
def investigation_evidence_create(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form
        file_storage = request.files.get("file")
    else:
        data = request.get_json(silent=True) or {}
        file_storage = None

    doc_raw = data.get("document_id")
    parent_raw = data.get("parent_evidence_id")
    try:
        result = register_evidence(
            user,
            inv_id,
            evidence_type=str(data.get("evidence_type") or "documentary"),
            title=str(data.get("title") or ""),
            summary=str(data.get("summary") or ""),
            source_reference=data.get("source_reference"),
            document_id=int(doc_raw) if doc_raw else None,
            parent_evidence_id=int(parent_raw) if parent_raw else None,
            file_storage=file_storage,
        )
        return jsonify(result), 201
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric ID in evidence payload."}), 400
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.get("/<int:inv_id>/evidence/<int:ev_id>/file")
@require_auth
def investigation_evidence_file(inv_id: int, ev_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    try:
        path, mime_type, filename = get_evidence_file_path(user, inv_id, ev_id)
        return send_file(path, mimetype=mime_type, download_name=filename, as_attachment=True)
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/evidence/<int:ev_id>/review")
@require_auth
def investigation_evidence_review(inv_id: int, ev_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                review_evidence(
                    user,
                    inv_id,
                    ev_id,
                    new_status=str(payload.get("evidence_status") or ""),
                    review_note=payload.get("review_note"),
                )
            ),
            200,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/findings")
@require_auth
def investigation_finding_create(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        result = create_finding(
            user,
            inv_id,
            title=str(payload.get("title") or ""),
            finding_category=str(payload.get("finding_category") or "billing_anomaly"),
            severity=str(payload.get("severity") or "Medium"),
            disposition=str(payload.get("disposition") or "substantiated_concern"),
            rationale=str(payload.get("rationale") or ""),
            supporting_evidence_ids=[int(x) for x in (payload.get("supporting_evidence_ids") or [])],
            related_signal_ids=[int(x) for x in (payload.get("related_signal_ids") or [])],
            submit_for_review=bool(payload.get("submit_for_review", False)),
        )
        return jsonify(result), 201
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid ID list in finding payload."}), 400
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/findings/<int:finding_id>/review")
@require_auth
def investigation_finding_review(inv_id: int, finding_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                review_finding(
                    user,
                    inv_id,
                    finding_id,
                    finding_status=str(payload.get("finding_status") or ""),
                    review_reason=str(payload.get("review_reason") or ""),
                )
            ),
            200,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.post("/<int:inv_id>/notes")
@require_auth
def investigation_note_create(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    parent_raw = payload.get("parent_note_id")
    try:
        return (
            jsonify(
                add_investigation_note(
                    user,
                    inv_id,
                    content=str(payload.get("content") or ""),
                    note_type=str(payload.get("note_type") or "general"),
                    is_internal=bool(payload.get("is_internal", True)),
                    parent_note_id=int(parent_raw) if parent_raw else None,
                )
            ),
            201,
        )
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid parent_note_id."}), 400
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.get("/<int:inv_id>/report")
@require_auth
def investigation_report_json(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    try:
        return jsonify(build_investigation_report(user, inv_id)), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@investigations_bp.get("/<int:inv_id>/report/pdf")
@require_auth
def investigation_report_pdf(inv_id: int):
    user, err = _require_inv_role()
    if err:
        return err
    try:
        report = build_investigation_report(user, inv_id)
        pdf_bytes = render_investigation_report_pdf(report)
        filename = f"truclaim_investigation_{inv_id}_report.pdf"
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            download_name=filename,
            as_attachment=True,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
