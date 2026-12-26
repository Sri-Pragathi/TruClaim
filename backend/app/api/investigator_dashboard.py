"""Investigator-only dashboard analytics API endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, g, jsonify

from app.auth.permissions import Permission
from app.auth.rbac import require_permissions
from app.services.investigator_analytics_service import get_investigator_dashboard_data

investigator_dashboard_bp = Blueprint(
    "investigator_dashboard", __name__, url_prefix="/investigator"
)


@investigator_dashboard_bp.get("/dashboard")
@require_permissions(
    Permission.INVESTIGATION_AREA_ACCESS,
    Permission.CLAIMS_ASSIGNED_VIEW,
)
def get_investigator_dashboard() -> tuple[Response, int]:
    """Return assignment-scoped analytics for the authenticated investigator."""
    data = get_investigator_dashboard_data(investigator_id=g.current_user.id)
    return jsonify({"status": "ok", **data}), 200
