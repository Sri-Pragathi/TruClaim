"""Admin-only System Administration, Rule Config, ML Registry, and Audit Intelligence APIs."""

from __future__ import annotations

import io
from flask import Blueprint, g, jsonify, request, send_file

from app.auth.permissions import Permission
from app.auth.rbac import require_permissions
from app.utils.rate_limiter import rate_limit
from app.services.system_admin_service import (
    SystemAdminError,
    export_audit_logs_csv,
    get_rule_history,
    get_system_health_status,
    list_managed_rules,
    list_ml_models_admin,
    list_system_settings,
    query_audit_logs,
    rollback_rule_configuration,
    transition_ml_model_lifecycle,
    update_rule_configuration,
    upsert_system_setting,
)

system_admin_bp = Blueprint("system_admin", __name__, url_prefix="/admin")


@system_admin_bp.get("/system-health")
@require_permissions(Permission.ADMIN_SYSTEM_VIEW)
def admin_system_health():
    return jsonify(get_system_health_status()), 200


@system_admin_bp.get("/rules")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_rules_list():
    enabled_raw = request.args.get("enabled")
    enabled_val = None
    if enabled_raw in ("true", "false"):
        enabled_val = enabled_raw == "true"
    items = list_managed_rules(
        category=request.args.get("category") or None,
        severity=request.args.get("severity") or None,
        enabled=enabled_val,
        search=request.args.get("search") or None,
    )
    return jsonify({"items": items}), 200


@system_admin_bp.patch("/rules/<string:rule_id>")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
@rate_limit(limit=20, window_seconds=60, scope="admin_rule_update")
def admin_rule_update(rule_id: str):
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                update_rule_configuration(
                    g.current_user,
                    rule_id,
                    enabled=payload.get("enabled"),
                    thresholds=payload.get("thresholds"),
                    reason=payload.get("reason"),
                )
            ),
            200,
        )
    except SystemAdminError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@system_admin_bp.get("/rules/<string:rule_id>/history")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_rule_history(rule_id: str):
    return jsonify({"items": get_rule_history(rule_id)}), 200


@system_admin_bp.post("/rules/<string:rule_id>/rollback")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
@rate_limit(limit=10, window_seconds=60, scope="admin_rule_rollback")
def admin_rule_rollback(rule_id: str):
    payload = request.get_json(silent=True) or {}
    try:
        target_version = int(payload.get("target_version"))
        return (
            jsonify(
                rollback_rule_configuration(
                    g.current_user,
                    rule_id,
                    target_version=target_version,
                    reason=payload.get("reason"),
                )
            ),
            200,
        )
    except (TypeError, ValueError):
        return jsonify({"error": "target_version must be an integer."}), 400
    except SystemAdminError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@system_admin_bp.get("/ml-models")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_ml_models_list():
    return jsonify({"items": list_ml_models_admin()}), 200


@system_admin_bp.post("/ml-models/<int:model_id>/lifecycle")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_ml_model_lifecycle(model_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                transition_ml_model_lifecycle(
                    g.current_user,
                    model_id,
                    action=str(payload.get("action") or ""),
                )
            ),
            200,
        )
    except SystemAdminError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@system_admin_bp.get("/settings")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_settings_list():
    return jsonify({"items": list_system_settings()}), 200


@system_admin_bp.put("/settings")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_settings_upsert():
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                upsert_system_setting(
                    g.current_user,
                    setting_key=str(payload.get("setting_key") or ""),
                    setting_value=str(payload.get("setting_value") or ""),
                    value_type=str(payload.get("value_type") or "string"),
                    description=payload.get("description"),
                )
            ),
            200,
        )
    except SystemAdminError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@system_admin_bp.get("/audit-intelligence")
@require_permissions(Permission.ADMIN_AUDIT_VIEW)
def admin_audit_intelligence():
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(100, int(request.args.get("per_page", 25))))
        return (
            jsonify(
                query_audit_logs(
                    search=request.args.get("search") or None,
                    role=request.args.get("role") or None,
                    action=request.args.get("action") or None,
                    start_date=request.args.get("start_date") or None,
                    end_date=request.args.get("end_date") or None,
                    page=page,
                    per_page=per_page,
                )
            ),
            200,
        )
    except ValueError:
        return jsonify({"error": "Pagination parameters must be integers."}), 400
    except SystemAdminError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@system_admin_bp.get("/audit-intelligence/export")
@require_permissions(Permission.ADMIN_AUDIT_VIEW)
def admin_audit_export():
    csv_bytes = export_audit_logs_csv(
        g.current_user,
        search=request.args.get("search") or None,
        role=request.args.get("role") or None,
    )
    return send_file(
        io.BytesIO(csv_bytes),
        mimetype="text/csv; charset=utf-8",
        download_name="truclaim_audit_logs.csv",
        as_attachment=True,
    )
