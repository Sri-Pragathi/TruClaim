"""Hospitalization Claims Management REST API endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import error_json, require_auth, require_permissions
from app.services.claims_service import (
    ClaimServiceError,
    assign_claim_investigator,
    create_claim,
    get_claim_details,
    get_claims_metadata,
    list_claims,
    transition_claim_status,
    update_claim,
)

claims_bp = Blueprint("claims", __name__, url_prefix="/claims")


def _require_claim_view_permission() -> tuple[Response, int] | None:
    perms = set(g.current_user.to_dict()["permissions"])
    if Permission.CLAIMS_ALL_VIEW in perms or Permission.CLAIMS_ASSIGNED_VIEW in perms:
        return None
    return error_json(403, "forbidden", "You do not have permission to view claims.")


@claims_bp.get("")
@require_auth
def list_claims_endpoint() -> tuple[Response, int]:
    """List, search, filter, sort, and paginate hospitalization claims."""
    perm_err = _require_claim_view_permission()
    if perm_err is not None:
        return perm_err

    try:
        hospital_id = request.args.get("hospital_id", type=int)
        provider_id = request.args.get("provider_id", type=int)
        page = request.args.get("page", default=1, type=int)
        per_page = request.args.get("per_page", default=10, type=int)
        result = list_claims(
            user=g.current_user,
            search=request.args.get("search", ""),
            status=request.args.get("status", ""),
            risk_category=request.args.get("risk_category", ""),
            hospital_id=hospital_id,
            provider_id=provider_id,
            date_from=request.args.get("date_from", ""),
            date_to=request.args.get("date_to", ""),
            sort_by=request.args.get("sort_by", "updated_at"),
            sort_dir=request.args.get("sort_dir", "desc"),
            page=page,
            per_page=per_page,
        )
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.get("/metadata")
@require_auth
def claims_metadata_endpoint() -> tuple[Response, int]:
    """Return reference lists for filtering, creation, and assignment."""
    perm_err = _require_claim_view_permission()
    if perm_err is not None:
        return perm_err
    return jsonify({"status": "ok", **get_claims_metadata(g.current_user)}), 200


@claims_bp.get("/<int:claim_id>")
@require_auth
def get_claim_endpoint(claim_id: int) -> tuple[Response, int]:
    """Retrieve complete claim details workspace payload."""
    perm_err = _require_claim_view_permission()
    if perm_err is not None:
        return perm_err

    try:
        result = get_claim_details(claim_id=claim_id, user=g.current_user)
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.get("/<int:claim_id>/history")
@require_auth
def get_claim_history_endpoint(claim_id: int) -> tuple[Response, int]:
    """Retrieve claim status transition history."""
    perm_err = _require_claim_view_permission()
    if perm_err is not None:
        return perm_err
    try:
        details = get_claim_details(claim_id=claim_id, user=g.current_user)
        return jsonify({"status": "ok", "status_history": details["claim"]["status_history"]}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.get("/<int:claim_id>/items")
@require_auth
def get_claim_items_endpoint(claim_id: int) -> tuple[Response, int]:
    """Retrieve itemized hospitalization charges for a claim."""
    perm_err = _require_claim_view_permission()
    if perm_err is not None:
        return perm_err
    try:
        details = get_claim_details(claim_id=claim_id, user=g.current_user)
        return jsonify({"status": "ok", "items": details["claim"]["items"]}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.get("/<int:claim_id>/documents")
@require_auth
def get_claim_documents_endpoint(claim_id: int) -> tuple[Response, int]:
    """Retrieve available uploaded documents for a claim."""
    perm_err = _require_claim_view_permission()
    if perm_err is not None:
        return perm_err
    try:
        details = get_claim_details(claim_id=claim_id, user=g.current_user)
        return jsonify({"status": "ok", "documents": details["claim"]["documents"]}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.post("")
@require_permissions(Permission.CLAIMS_CREATE)
def create_claim_endpoint() -> tuple[Response, int]:
    """Create a new hospitalization claim."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON request body is required.")
    try:
        result = create_claim(data=data, actor=g.current_user)
        return jsonify({"status": "ok", **result}), 201
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.patch("/<int:claim_id>")
@require_permissions(Permission.CLAIMS_EDIT)
def update_claim_endpoint(claim_id: int) -> tuple[Response, int]:
    """Update permitted claim fields."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON request body is required.")
    try:
        result = update_claim(claim_id=claim_id, data=data, actor=g.current_user)
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.post("/<int:claim_id>/status")
@require_permissions(Permission.CLAIMS_STATUS_UPDATE)
def transition_status_endpoint(claim_id: int) -> tuple[Response, int]:
    """Transition a claim to a new lifecycle status."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON request body is required.")
    new_status = str(data.get("new_status") or "")
    reason = str(data.get("reason") or "")
    try:
        result = transition_claim_status(
            claim_id=claim_id,
            new_status=new_status,
            reason=reason,
            actor=g.current_user,
        )
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)


@claims_bp.post("/<int:claim_id>/assign")
@require_permissions(Permission.CLAIMS_ASSIGN)
def assign_claim_endpoint(claim_id: int) -> tuple[Response, int]:
    """Assign or reassign an investigator to a claim."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("investigator_id"), int):
        return error_json(400, "validation_error", "Integer 'investigator_id' is required.")
    priority = str(data.get("priority") or "medium").strip().lower()
    try:
        result = assign_claim_investigator(
            claim_id=claim_id,
            investigator_id=data["investigator_id"],
            actor=g.current_user,
            priority=priority,
        )
        return jsonify({"status": "ok", **result}), 200
    except ClaimServiceError as err:
        return error_json(err.status_code, err.error, err.message)
