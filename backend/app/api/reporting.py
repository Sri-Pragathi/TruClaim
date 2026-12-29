"""Reporting & Export Centre REST API endpoints (Phase 17)."""

from __future__ import annotations

import json
from flask import Blueprint, g, jsonify, request, send_file

from app.auth.rbac import require_auth
from app.utils.rate_limiter import rate_limit
from app.extensions import db
from app.models import ReportTemplate
from app.models.reporting import REPORT_CATEGORIES
from app.services.reporting_service import (
    ADMIN_ONLY_CATEGORIES,
    CATEGORY_TITLES,
    ReportingServiceError,
    build_report_data,
    create_template,
    delete_template,
    duplicate_template,
    generate_and_persist_report,
    get_report_file_for_download,
    list_generated_reports,
    list_templates,
)

reporting_bp = Blueprint("reporting", __name__, url_prefix="/reports")


def _require_reporting_role():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return None, (jsonify({"error": "Insufficient permissions."}), 403)
    return user, None


@reporting_bp.get("/categories")
@require_auth
def reports_categories():
    user, err = _require_reporting_role()
    if err:
        return err
    cats = []
    for cat in REPORT_CATEGORIES:
        if cat in ADMIN_ONLY_CATEGORIES and user.role != "admin":
            continue
        cats.append(
            {
                "id": cat,
                "title": CATEGORY_TITLES[cat],
                "admin_only": cat in ADMIN_ONLY_CATEGORIES,
            }
        )
    return jsonify({"categories": cats, "formats": ["pdf", "csv", "xlsx"]}), 200


@reporting_bp.post("/preview")
@require_auth
def reports_preview():
    user, err = _require_reporting_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        data = build_report_data(
            user,
            category=str(payload.get("category") or ""),
            filters=payload.get("filters") or {},
            sections=payload.get("sections") or [],
        )
        return jsonify(data), 200
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@reporting_bp.post("/generate")
@require_auth
@rate_limit(limit=15, window_seconds=60, scope="report_generate")
def reports_generate():
    user, err = _require_reporting_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    tpl_raw = payload.get("template_id")
    try:
        rec = generate_and_persist_report(
            user,
            category=str(payload.get("category") or ""),
            output_format=str(payload.get("output_format") or "pdf"),
            filters=payload.get("filters") or {},
            sections=payload.get("sections") or [],
            template_id=int(tpl_raw) if tpl_raw else None,
        )
        return jsonify(rec), 201
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid template_id."}), 400
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@reporting_bp.get("/history")
@require_auth
def reports_history():
    user, err = _require_reporting_role()
    if err:
        return err
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(100, int(request.args.get("per_page", 20))))
        return jsonify(list_generated_reports(user, page=page, per_page=per_page)), 200
    except ValueError:
        return jsonify({"error": "Pagination parameters must be integers."}), 400


@reporting_bp.get("/history/<int:report_id>/download")
@require_auth
def reports_download(report_id: int):
    user, err = _require_reporting_role()
    if err:
        return err
    try:
        path, mime_type, filename = get_report_file_for_download(user, report_id)
        return send_file(path, mimetype=mime_type, download_name=filename, as_attachment=True)
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@reporting_bp.get("/templates")
@require_auth
def reports_templates_list():
    user, err = _require_reporting_role()
    if err:
        return err
    return jsonify({"items": list_templates(user)}), 200


@reporting_bp.post("/templates")
@require_auth
def reports_templates_create():
    user, err = _require_reporting_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        tpl = create_template(
            user,
            name=str(payload.get("name") or ""),
            category=str(payload.get("category") or ""),
            output_format=str(payload.get("output_format") or "pdf"),
            description=payload.get("description"),
            filters=payload.get("filters") or {},
            sections=payload.get("sections") or [],
            is_shared=bool(payload.get("is_shared", False)),
        )
        return jsonify(tpl), 201
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@reporting_bp.post("/templates/<int:template_id>/duplicate")
@require_auth
def reports_templates_duplicate(template_id: int):
    user, err = _require_reporting_role()
    if err:
        return err
    try:
        return jsonify(duplicate_template(user, template_id)), 201
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@reporting_bp.post("/templates/<int:template_id>/run")
@require_auth
def reports_templates_run(template_id: int):
    user, err = _require_reporting_role()
    if err:
        return err
    tpl = db.session.get(ReportTemplate, template_id)
    if tpl is None:
        return jsonify({"error": "Template not found."}), 404
    if tpl.created_by_id != user.id and not tpl.is_shared and user.role != "admin":
        return jsonify({"error": "Not authorized to run this template."}), 403
    try:
        rec = generate_and_persist_report(
            user,
            category=tpl.category,
            output_format=tpl.output_format,
            filters=json.loads(tpl.filters_json or "{}"),
            sections=json.loads(tpl.sections_json or "[]"),
            template_id=tpl.id,
        )
        return jsonify(rec), 201
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@reporting_bp.delete("/templates/<int:template_id>")
@require_auth
def reports_templates_delete(template_id: int):
    user, err = _require_reporting_role()
    if err:
        return err
    try:
        return jsonify(delete_template(user, template_id)), 200
    except ReportingServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
