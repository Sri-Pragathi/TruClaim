"""Machine Learning & Isolation Forest Anomaly Detection API endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import error_json, require_auth, require_permissions
from app.utils.rate_limiter import rate_limit
from app.services.anomaly_service import (
    evaluate_claim_anomaly,
    get_claim_anomaly_assessment,
    list_registered_models,
    train_and_register_anomaly_model,
)
from app.services.claims_service import ClaimServiceError

anomaly_bp = Blueprint("anomaly", __name__)


def _require_claim_view() -> tuple[Response, int] | None:
    perms = set(g.current_user.to_dict()["permissions"])
    if Permission.CLAIMS_ALL_VIEW in perms or Permission.CLAIMS_ASSIGNED_VIEW in perms:
        return None
    return error_json(403, "forbidden", "You do not have permission to access claim anomaly detection.")


@anomaly_bp.get("/ml/models")
@require_auth
def list_models_endpoint() -> tuple[Response, int]:
    """List registered ML / anomaly detection model versions and training metadata."""
    perm_err = _require_claim_view()
    if perm_err is not None:
        return perm_err
    return jsonify({"status": "ok", "models": list_registered_models()}), 200


@anomaly_bp.post("/ml/models/train")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
@rate_limit(limit=5, window_seconds=60, scope="ml_model_train")
def train_model_endpoint() -> tuple[Response, int]:
    """Admin-only controlled training of the Isolation Forest anomaly model."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON body required.")

    try:
        contamination = float(data.get("contamination", 0.1))
        n_estimators = int(data.get("n_estimators", 150))
        random_state = int(data.get("random_state", 42))
    except (TypeError, ValueError):
        return error_json(400, "validation_error", "Invalid numeric model parameters.")

    version = data.get("version")
    if version is not None:
        version = str(version).strip() or None

    try:
        model_info = train_and_register_anomaly_model(
            actor=g.current_user,
            contamination=contamination,
            n_estimators=n_estimators,
            random_state=random_state,
            version=version,
        )
        return jsonify({"status": "ok", "model": model_info}), 201
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@anomaly_bp.post("/claims/<int:claim_id>/anomaly-evaluate")
@require_auth
def evaluate_claim_anomaly_endpoint(claim_id: int) -> tuple[Response, int]:
    """Evaluate a hospitalization claim with the active Isolation Forest model."""
    perm_err = _require_claim_view()
    if perm_err is not None:
        return perm_err
    try:
        result = evaluate_claim_anomaly(claim_id=claim_id, actor=g.current_user)
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@anomaly_bp.get("/claims/<int:claim_id>/anomaly-assessment")
@require_auth
def get_claim_anomaly_endpoint(claim_id: int) -> tuple[Response, int]:
    """Retrieve the latest ML anomaly assessment and SHAP explanations for a claim."""
    perm_err = _require_claim_view()
    if perm_err is not None:
        return perm_err
    try:
        result = get_claim_anomaly_assessment(claim_id=claim_id, actor=g.current_user)
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)
