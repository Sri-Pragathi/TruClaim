"""Rule-based FWA detection and risk assessment API endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, g, jsonify

from app.auth.permissions import Permission
from app.auth.rbac import error_json, require_auth
from app.engines.rules import default_rule_registry
from app.services.claims_service import ClaimServiceError
from app.services.detection_service import (
    evaluate_claim_rules,
    get_claim_risk_assessment,
)

detection_bp = Blueprint("detection", __name__)


def _require_detection_access() -> tuple[Response, int] | None:
    perms = set(g.current_user.to_dict()["permissions"])
    if Permission.CLAIMS_ALL_VIEW in perms or Permission.CLAIMS_ASSIGNED_VIEW in perms:
        return None
    return error_json(403, "forbidden", "You do not have permission to access claim detection.")


@detection_bp.get("/rules")
@require_auth
def list_registered_rules() -> tuple[Response, int]:
    """Return metadata for all registered FWA detection rules."""
    perm_err = _require_detection_access()
    if perm_err is not None:
        return perm_err
    rules = [r.to_metadata_dict() for r in default_rule_registry.list_rules()]
    return jsonify({"status": "ok", "rules": rules}), 200


@detection_bp.post("/claims/<int:claim_id>/evaluate")
@require_auth
def evaluate_claim_endpoint(claim_id: int) -> tuple[Response, int]:
    """Execute rule-based FWA detection on a hospitalization claim."""
    perm_err = _require_detection_access()
    if perm_err is not None:
        return perm_err
    try:
        result = evaluate_claim_rules(claim_id=claim_id, actor=g.current_user)
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@detection_bp.get("/claims/<int:claim_id>/risk-assessment")
@require_auth
def get_claim_risk_endpoint(claim_id: int) -> tuple[Response, int]:
    """Retrieve the latest risk assessment and detection signals for a claim."""
    perm_err = _require_detection_access()
    if perm_err is not None:
        return perm_err
    try:
        result = get_claim_risk_assessment(claim_id=claim_id, actor=g.current_user)
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)
