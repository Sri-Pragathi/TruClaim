"""Unified Fraud Intelligence Analytics REST API endpoints (Phase 16)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import require_permissions
from app.services.fraud_analytics_service import (
    AnalyticsServiceError,
    get_executive_analytics,
    get_investigator_personal_analytics,
    get_provider_intelligence,
    parse_analytics_window,
)

analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")


@analytics_bp.get("/executive")
@require_permissions(Permission.ADMIN_ANALYTICS_VIEW)
def analytics_executive():
    try:
        window = parse_analytics_window(
            request.args.get("range", "30d"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        hosp_raw = request.args.get("hospital_id")
        hospital_id = int(hosp_raw) if hosp_raw else None
        return (
            jsonify(
                get_executive_analytics(
                    window=window,
                    risk_category=request.args.get("risk_category") or None,
                    hospital_id=hospital_id,
                    engine_type=request.args.get("engine") or None,
                )
            ),
            200,
        )
    except ValueError:
        return jsonify({"error": "hospital_id must be an integer."}), 400
    except AnalyticsServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@analytics_bp.get("/providers")
@require_permissions(Permission.ADMIN_ANALYTICS_VIEW)
def analytics_providers():
    try:
        window = parse_analytics_window(
            request.args.get("range", "30d"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(100, int(request.args.get("per_page", 20))))
        hosp_raw = request.args.get("hospital_id")
        hospital_id = int(hosp_raw) if hosp_raw else None
        return (
            jsonify(
                get_provider_intelligence(
                    window=window,
                    page=page,
                    per_page=per_page,
                    hospital_id=hospital_id,
                )
            ),
            200,
        )
    except ValueError:
        return jsonify({"error": "Numeric filter parameters must be integers."}), 400
    except AnalyticsServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@analytics_bp.get("/investigator")
@require_permissions(
    Permission.INVESTIGATION_AREA_ACCESS,
    Permission.CLAIMS_ASSIGNED_VIEW,
)
def analytics_investigator():
    try:
        window = parse_analytics_window(
            request.args.get("range", "30d"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        return (
            jsonify(
                get_investigator_personal_analytics(
                    investigator_id=g.current_user.id,
                    window=window,
                )
            ),
            200,
        )
    except AnalyticsServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
