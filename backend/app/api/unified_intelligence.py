"""Unified Fraud Intelligence, Explainability & Admin Config APIs (Phase 20 + P2)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import require_auth, require_permissions
from app.services.batch_processing_service import (
    get_dataset_readiness_summary,
    run_batch_intelligence_pipeline,
)
from app.services.claims_service import ClaimServiceError
from app.services.unified_intelligence_service import (
    compare_unified_assessments,
    generate_unified_assessment,
    get_intelligence_admin_overview,
    get_latest_unified_assessment,
    list_unified_assessment_history,
    rollback_intelligence_config,
    update_intelligence_config,
)

unified_intelligence_bp = Blueprint("unified_intelligence", __name__)


@unified_intelligence_bp.post("/claims/<int:claim_id>/intelligence/assess")
@require_auth
def claim_intelligence_assess(claim_id: int):
    payload = request.get_json(silent=True) or {}
    use_ai = bool(payload.get("use_ai", False))
    try:
        result = generate_unified_assessment(g.current_user, claim_id, use_ai=use_ai)
        return jsonify(result), 201
    except ClaimServiceError as exc:
        return jsonify({"error": exc.error, "message": exc.message}), exc.status_code


@unified_intelligence_bp.get("/claims/<int:claim_id>/intelligence/latest")
@require_auth
def claim_intelligence_latest(claim_id: int):
    try:
        latest = get_latest_unified_assessment(g.current_user, claim_id)
        return jsonify({"assessment": latest}), 200
    except ClaimServiceError as exc:
        return jsonify({"error": exc.error, "message": exc.message}), exc.status_code


@unified_intelligence_bp.get("/claims/<int:claim_id>/intelligence/history")
@require_auth
def claim_intelligence_history(claim_id: int):
    try:
        items = list_unified_assessment_history(g.current_user, claim_id)
        return jsonify({"items": items}), 200
    except ClaimServiceError as exc:
        return jsonify({"error": exc.error, "message": exc.message}), exc.status_code


@unified_intelligence_bp.get("/claims/<int:claim_id>/intelligence/compare")
@require_auth
def claim_intelligence_compare(claim_id: int):
    v1_raw = request.args.get("v1")
    v2_raw = request.args.get("v2")
    try:
        v1 = int(v1_raw) if v1_raw is not None else 0
        v2 = int(v2_raw) if v2_raw is not None else 0
    except ValueError:
        return jsonify({"error": "validation_error", "message": "v1 and v2 must be integers."}), 400
    if v1 <= 0 or v2 <= 0:
        return jsonify({"error": "validation_error", "message": "v1 and v2 must be positive integers."}), 400
    try:
        return jsonify(compare_unified_assessments(g.current_user, claim_id, v1, v2)), 200
    except ClaimServiceError as exc:
        return jsonify({"error": exc.error, "message": exc.message}), exc.status_code


@unified_intelligence_bp.get("/admin/intelligence/config")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_intelligence_overview():
    return jsonify(get_intelligence_admin_overview()), 200


@unified_intelligence_bp.put("/admin/intelligence/config")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_intelligence_update():
    payload = request.get_json(silent=True) or {}
    weights = payload.get("weights")
    thresholds = payload.get("thresholds")
    if not isinstance(weights, dict) or not isinstance(thresholds, dict):
        return (
            jsonify({"error": "validation_error", "message": "weights and thresholds objects are required."}),
            400,
        )
    try:
        updated = update_intelligence_config(
            g.current_user,
            weights=weights,
            thresholds=thresholds,
            methodology_notes=payload.get("methodology_notes"),
            reason=payload.get("reason"),
        )
        return jsonify(updated), 200
    except ClaimServiceError as exc:
        return jsonify({"error": exc.error, "message": exc.message}), exc.status_code


@unified_intelligence_bp.post("/admin/intelligence/config/rollback")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_intelligence_rollback():
    payload = request.get_json(silent=True) or {}
    try:
        target_version = int(payload.get("target_version"))
    except (TypeError, ValueError):
        return jsonify({"error": "validation_error", "message": "target_version must be an integer."}), 400
    try:
        rolled = rollback_intelligence_config(
            g.current_user,
            target_version=target_version,
            reason=payload.get("reason"),
        )
        return jsonify(rolled), 200
    except ClaimServiceError as exc:
        return jsonify({"error": exc.error, "message": exc.message}), exc.status_code


@unified_intelligence_bp.get("/admin/intelligence/readiness")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_intelligence_readiness():
    return jsonify(get_dataset_readiness_summary()), 200


@unified_intelligence_bp.post("/admin/intelligence/process-batch")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
def admin_intelligence_process_batch():
    payload = request.get_json(silent=True) or {}
    limit_raw = payload.get("limit")
    try:
        limit = int(limit_raw) if limit_raw is not None else None
    except (TypeError, ValueError):
        return jsonify({"error": "validation_error", "message": "limit must be an integer."}), 400
    result = run_batch_intelligence_pipeline(
        g.current_user,
        force=bool(payload.get("force", False)),
        retrain_ml=bool(payload.get("retrain_ml", False)),
        limit=limit,
    )
    return jsonify(result), 200
