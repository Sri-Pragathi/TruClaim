"""Case Intelligence, Cross-Claim Correlation & Case Report REST APIs (Phase 21)."""

from __future__ import annotations

import io
from flask import Blueprint, g, jsonify, request, send_file

from app.auth.rbac import require_auth
from app.services.case_intelligence_service import (
    build_case_relationship_graph,
    build_case_report,
    create_case_objective,
    export_case_report,
    generate_case_ai_summary,
    generate_case_risk_assessment,
    get_case_intelligence_overview,
    link_claim_to_case,
    run_cross_claim_correlation,
    update_case_objective_status,
    verify_correlation,
)
from app.services.investigation_service import InvestigationServiceError

case_intelligence_bp = Blueprint(
    "case_intelligence", __name__, url_prefix="/investigations"
)


@case_intelligence_bp.get("/<int:inv_id>/case-intelligence")
@require_auth
def case_intelligence_overview(inv_id: int):
    try:
        return jsonify(get_case_intelligence_overview(g.current_user, inv_id)), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.post("/<int:inv_id>/case-claims")
@require_auth
def case_link_claim(inv_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        claim_id = int(payload.get("claim_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "claim_id must be an integer."}), 400
    try:
        res = link_claim_to_case(
            g.current_user,
            inv_id,
            claim_id=claim_id,
            relationship_role=str(payload.get("relationship_role") or "related"),
            link_reason=payload.get("link_reason"),
        )
        return jsonify(res), 201
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.post("/<int:inv_id>/objectives")
@require_auth
def case_objective_create(inv_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        res = create_case_objective(
            g.current_user,
            inv_id,
            title=str(payload.get("title") or ""),
            description=payload.get("description"),
        )
        return jsonify(res), 201
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.patch("/<int:inv_id>/objectives/<int:obj_id>")
@require_auth
def case_objective_update(inv_id: int, obj_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        res = update_case_objective_status(
            g.current_user,
            inv_id,
            obj_id,
            status=str(payload.get("status") or ""),
        )
        return jsonify(res), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.post("/<int:inv_id>/correlations/run")
@require_auth
def case_correlations_run(inv_id: int):
    try:
        return jsonify(run_cross_claim_correlation(g.current_user, inv_id)), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.post("/<int:inv_id>/correlations/<int:corr_id>/verify")
@require_auth
def case_correlation_verify(inv_id: int, corr_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        res = verify_correlation(
            g.current_user,
            inv_id,
            corr_id,
            verification_status=str(payload.get("verification_status") or ""),
        )
        return jsonify(res), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.get("/<int:inv_id>/relationship-graph")
@require_auth
def case_relationship_graph(inv_id: int):
    try:
        return (
            jsonify(
                build_case_relationship_graph(
                    g.current_user,
                    inv_id,
                    relationship_type=request.args.get("relationship_type") or None,
                    severity=request.args.get("severity") or None,
                )
            ),
            200,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.post("/<int:inv_id>/case-risk/assess")
@require_auth
def case_risk_assess(inv_id: int):
    try:
        return jsonify(generate_case_risk_assessment(g.current_user, inv_id)), 201
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.post("/<int:inv_id>/ai-summary")
@require_auth
def case_ai_summary(inv_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        return (
            jsonify(
                generate_case_ai_summary(
                    g.current_user, inv_id, question=payload.get("question")
                )
            ),
            200,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.get("/<int:inv_id>/case-report")
@require_auth
def case_report_json(inv_id: int):
    try:
        return jsonify(build_case_report(g.current_user, inv_id)), 200
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@case_intelligence_bp.get("/<int:inv_id>/case-report/export")
@require_auth
def case_report_export(inv_id: int):
    fmt = request.args.get("format", "pdf")
    try:
        content, mime, filename = export_case_report(g.current_user, inv_id, fmt)
        return send_file(
            io.BytesIO(content),
            mimetype=mime,
            as_attachment=True,
            download_name=filename,
        )
    except InvestigationServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code
