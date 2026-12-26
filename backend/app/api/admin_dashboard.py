"""Admin-only dashboard analytics API endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import error_json, require_permissions
from app.services.admin_analytics_service import VALID_RANGES, get_admin_dashboard_data

admin_dashboard_bp = Blueprint("admin_dashboard", __name__, url_prefix="/admin")


@admin_dashboard_bp.get("/dashboard")
@require_permissions(Permission.ADMIN_ANALYTICS_VIEW, Permission.ADMIN_SYSTEM_VIEW)
def get_dashboard() -> tuple[Response, int]:
    """Return real aggregate administrative analytics for the Admin Dashboard."""
    date_range = request.args.get("range", "30d").strip().lower()
    if date_range not in VALID_RANGES:
        return error_json(
            400,
            "validation_error",
            f"Invalid range '{date_range}'. Expected one of: {', '.join(VALID_RANGES)}.",
        )

    data = get_admin_dashboard_data(
        admin_user_id=g.current_user.id,
        date_range=date_range,
    )
    return jsonify({"status": "ok", **data}), 200
