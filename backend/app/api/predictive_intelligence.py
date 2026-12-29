"""Predictive Intelligence, Pattern Discovery, Prioritization & Governance APIs (Phase 22)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import require_auth, require_permissions
from app.services.predictive_intelligence_service import (
    PredictiveServiceError,
    discover_emerging_patterns,
    generate_predictive_narrative,
    get_model_governance_summary,
    get_predictive_intelligence_dashboard,
    verify_emerging_pattern,
)

predictive_intelligence_bp = Blueprint(
    "predictive_intelligence", __name__, url_prefix="/predictive"
)


@predictive_intelligence_bp.get("/dashboard")
@require_auth
def predictive_dashboard():
    range_key = request.args.get("range", "all")
    risk_category = request.args.get("risk_category") or None
    pattern_type = request.args.get("pattern_type") or None
    try:
        provider_id = (
            int(request.args.get("provider_id"))
            if request.args.get("provider_id")
            else None
        )
        hospital_id = (
            int(request.args.get("hospital_id"))
            if request.args.get("hospital_id")
            else None
        )
    except ValueError:
        return jsonify({"error": "provider_id and hospital_id must be integers."}), 400

    return (
        jsonify(
            get_predictive_intelligence_dashboard(
                g.current_user,
                range_key=range_key,
                risk_category=risk_category,
                provider_id=provider_id,
                hospital_id=hospital_id,
                pattern_type=pattern_type,
            )
        ),
        200,
    )


@predictive_intelligence_bp.post("/patterns/discover")
@require_auth
def predictive_patterns_discover():
    payload = request.get_json(silent=True) or {}
    period = str(payload.get("observation_period") or "all")
    return jsonify(discover_emerging_patterns(g.current_user, observation_period=period)), 200


@predictive_intelligence_bp.post("/patterns/<int:pattern_id>/verify")
@require_auth
def predictive_pattern_verify(pattern_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        res = verify_emerging_pattern(
            g.current_user,
            pattern_id,
            verification_status=str(payload.get("verification_status") or ""),
        )
        return jsonify(res), 200
    except PredictiveServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@predictive_intelligence_bp.post("/narrative")
@require_auth
def predictive_narrative():
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                generate_predictive_narrative(
                    g.current_user,
                    question=payload.get("question"),
                    range_key=str(payload.get("range") or "all"),
                )
            ),
            200,
        )
    except PredictiveServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@predictive_intelligence_bp.get("/admin/model-governance")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def predictive_model_governance():
    return jsonify(get_model_governance_summary()), 200
