"""Graph-based fraud network analysis REST API endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import require_auth, require_permissions
from app.utils.rate_limiter import rate_limit
from app.engines.graph import GraphThresholds
from app.services.graph_service import (
    GraphServiceError,
    get_entity_neighborhood,
    get_finding_detail,
    get_graph_overview,
    get_network_detail,
    list_findings,
    list_networks,
    run_graph_analysis,
)

graph_bp = Blueprint("graph", __name__, url_prefix="/graph")


def _parse_int_arg(name: str, default: int, *, minimum: int = 1, maximum: int = 100) -> int:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        val = int(raw)
    except ValueError as exc:
        raise GraphServiceError(f"Query parameter '{name}' must be an integer.", 400) from exc
    return max(minimum, min(maximum, val))


@graph_bp.get("/overview")
@require_auth
def graph_overview():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return jsonify({"error": "Insufficient permissions."}), 403
    return jsonify(get_graph_overview(user)), 200


@graph_bp.get("/networks")
@require_auth
def graph_networks_list():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return jsonify({"error": "Insufficient permissions."}), 403
    try:
        page = _parse_int_arg("page", 1, minimum=1, maximum=1000)
        per_page = _parse_int_arg("per_page", 20, minimum=1, maximum=100)
        min_risk = request.args.get("min_risk") or None
        return jsonify(list_networks(user, page=page, per_page=per_page, min_risk=min_risk)), 200
    except GraphServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@graph_bp.get("/networks/<string:cluster_id>")
@require_auth
def graph_network_detail(cluster_id: str):
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return jsonify({"error": "Insufficient permissions."}), 403
    try:
        return jsonify(get_network_detail(user, cluster_id)), 200
    except GraphServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@graph_bp.get("/entities/<string:entity_type>/<int:entity_id>")
@require_auth
def graph_entity_detail(entity_type: str, entity_id: int):
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return jsonify({"error": "Insufficient permissions."}), 403
    try:
        return jsonify(get_entity_neighborhood(user, entity_type, entity_id)), 200
    except GraphServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@graph_bp.post("/analyze")
@require_permissions(Permission.ADMIN_CONFIG_MANAGE)
@rate_limit(limit=10, window_seconds=60, scope="graph_analyze")
def graph_run_analysis():
    actor = g.current_user
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "JSON object body expected."}), 400

    force = bool(payload.get("force", False))
    try:
        thresholds = GraphThresholds(
            provider_patient_threshold=int(payload.get("provider_patient_threshold", 3)),
            provider_claim_threshold=int(payload.get("provider_claim_threshold", 4)),
            multi_provider_threshold=int(payload.get("multi_provider_threshold", 3)),
            multi_claim_threshold=int(payload.get("multi_claim_threshold", 4)),
            dense_cluster_min_nodes=int(payload.get("dense_cluster_min_nodes", 4)),
            dense_cluster_min_density=float(payload.get("dense_cluster_min_density", 0.35)),
            repeated_pair_threshold=int(payload.get("repeated_pair_threshold", 3)),
            betweenness_threshold=float(payload.get("betweenness_threshold", 0.15)),
        )
    except (TypeError, ValueError) as exc:
        return jsonify({"error": f"Invalid threshold parameter: {exc}"}), 400

    result = run_graph_analysis(
        actor,
        thresholds=thresholds,
        force=force,
        ip_address=request.remote_addr,
        user_agent=request.headers.get("User-Agent"),
    )
    return jsonify(result), 200 if result["deduplicated"] else 201


@graph_bp.get("/findings")
@require_auth
def graph_findings_list():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return jsonify({"error": "Insufficient permissions."}), 403
    try:
        page = _parse_int_arg("page", 1, minimum=1, maximum=1000)
        per_page = _parse_int_arg("per_page", 20, minimum=1, maximum=100)
        risk_category = request.args.get("risk_category") or None
        pattern_type = request.args.get("pattern_type") or None
        return (
            jsonify(
                list_findings(
                    user,
                    page=page,
                    per_page=per_page,
                    risk_category=risk_category,
                    pattern_type=pattern_type,
                )
            ),
            200,
        )
    except GraphServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@graph_bp.get("/findings/<string:finding_id>")
@require_auth
def graph_finding_detail(finding_id: str):
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return jsonify({"error": "Insufficient permissions."}), 403
    try:
        return (
            jsonify(
                get_finding_detail(
                    user,
                    finding_id,
                    ip_address=request.remote_addr,
                    user_agent=request.headers.get("User-Agent"),
                )
            ),
            200,
        )
    except GraphServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
