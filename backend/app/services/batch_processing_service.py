"""Operator-controlled idempotent batch intelligence processing workflow (P2)."""

from __future__ import annotations

from typing import Any

from app.extensions import db
from app.models import (
    DetectionSignal,
    Hospital,
    HealthcareProvider,
    HospitalizationClaim,
    MLModelRegistry,
    Patient,
    RiskAssessment,
    UnifiedIntelligenceAssessment,
    User,
)
from app.services.anomaly_service import (
    evaluate_claim_anomaly,
    train_and_register_anomaly_model,
)
from app.services.audit_service import record_audit_event
from app.services.detection_service import evaluate_claim_rules
from app.services.graph_service import run_graph_analysis
from app.services.unified_intelligence_service import generate_unified_assessment


def get_dataset_readiness_summary() -> dict[str, Any]:
    """Return honest counts distinguishing CMS DE-SynPUF and synthetic claims."""
    total_claims = HospitalizationClaim.query.count()
    cms_claims = HospitalizationClaim.query.filter(
        HospitalizationClaim.claim_number.like("CMS-%")
    ).count()
    synthetic_claims = HospitalizationClaim.query.filter(
        HospitalizationClaim.claim_number.like("SYN-CLM-%")
    ).count()
    return {
        "total_claims": total_claims,
        "cms_claims": cms_claims,
        "synthetic_scenario_claims": synthetic_claims,
        "other_claims": max(0, total_claims - cms_claims - synthetic_claims),
        "patients": Patient.query.count(),
        "hospitals": Hospital.query.count(),
        "providers": HealthcareProvider.query.count(),
        "ready": total_claims > 0,
    }


def run_batch_intelligence_pipeline(
    actor: User,
    *,
    force: bool = False,
    retrain_ml: bool = False,
    limit: int | None = None,
) -> dict[str, Any]:
    """
    Safely execute Rules, Isolation Forest ML, Graph Analysis, and Unified Intelligence
    over existing stored claims without fabricating fraud labels or overwriting history.
    """
    readiness = get_dataset_readiness_summary()
    if not readiness["ready"]:
        return {
            "status": "insufficient_data",
            "readiness": readiness,
            "message": "No hospitalization claims exist in the database to process.",
        }

    claims_q = HospitalizationClaim.query.order_by(HospitalizationClaim.id.asc())
    if limit is not None and limit > 0:
        claims_q = claims_q.limit(limit)
    claims = claims_q.all()

    # 1. Rule-based evaluation
    rules_evaluated = 0
    rules_skipped = 0
    rules_failures: list[dict[str, Any]] = []
    for c in claims:
        if not force:
            has_any_ra = RiskAssessment.query.filter_by(claim_id=c.id).first() is not None
            if has_any_ra:
                # Delegate to evaluate_claim_rules' fingerprint check or skip if already assessed
                res = evaluate_claim_rules(claim_id=c.id, actor=actor)
                if res.get("reused_existing"):
                    rules_skipped += 1
                else:
                    rules_evaluated += 1
                continue
        try:
            res = evaluate_claim_rules(claim_id=c.id, actor=actor)
            if res.get("reused_existing"):
                rules_skipped += 1
            else:
                rules_evaluated += 1
        except Exception as exc:
            db.session.rollback()
            rules_failures.append({"claim_id": c.id, "error": str(exc)})

    # 2. ML model training (only if no active model or retrain_ml=True)
    active_model = MLModelRegistry.query.filter_by(is_active=True).first()
    ml_training_info: dict[str, Any] | None = None
    ml_training_error: str | None = None
    if active_model is None or retrain_ml:
        try:
            ml_training_info = train_and_register_anomaly_model(actor=actor)
            active_model = MLModelRegistry.query.filter_by(is_active=True).first()
        except Exception as exc:
            db.session.rollback()
            ml_training_error = str(exc)

    # 3. ML Anomaly scoring
    ml_scored = 0
    ml_skipped = 0
    ml_failures: list[dict[str, Any]] = []
    if active_model is not None:
        for c in claims:
            has_ml = (
                DetectionSignal.query.join(RiskAssessment)
                .filter(
                    RiskAssessment.claim_id == c.id,
                    RiskAssessment.ml_model_id == active_model.id,
                )
                .first()
                is not None
            )
            if has_ml and not force:
                ml_skipped += 1
                continue
            try:
                evaluate_claim_anomaly(claim_id=c.id, actor=actor)
                ml_scored += 1
            except Exception as exc:
                db.session.rollback()
                ml_failures.append({"claim_id": c.id, "error": str(exc)})

    # 4. Graph analysis (idempotent run_key deduplication)
    graph_summary: dict[str, Any]
    try:
        graph_res = run_graph_analysis(actor, force=force)
        graph_summary = {
            "deduplicated": graph_res.get("deduplicated", False),
            "run_key": graph_res["run"]["run_key"],
            "node_count": graph_res["run"]["node_count"],
            "edge_count": graph_res["run"]["edge_count"],
            "finding_count": graph_res["run"]["finding_count"],
        }
    except Exception as exc:
        db.session.rollback()
        graph_summary = {"error": str(exc)}

    # 5. Unified Intelligence assessment
    unified_created = 0
    unified_skipped = 0
    unified_failures: list[dict[str, Any]] = []
    for c in claims:
        has_unified = (
            UnifiedIntelligenceAssessment.query.filter_by(claim_id=c.id).first()
            is not None
        )
        if has_unified and not force:
            unified_skipped += 1
            continue
        try:
            generate_unified_assessment(actor, c.id, use_ai=False)
            unified_created += 1
        except Exception as exc:
            db.session.rollback()
            unified_failures.append({"claim_id": c.id, "error": str(exc)})

    summary = {
        "status": "completed",
        "readiness": readiness,
        "claims_in_scope": len(claims),
        "rules": {
            "evaluated": rules_evaluated,
            "skipped_existing": rules_skipped,
            "failed": len(rules_failures),
        },
        "ml_anomaly": {
            "active_model": f"{active_model.model_name}:{active_model.version}"
            if active_model
            else None,
            "trained_now": ml_training_info is not None,
            "training_error": ml_training_error,
            "scored": ml_scored,
            "skipped_existing": ml_skipped,
            "failed": len(ml_failures),
        },
        "graph": graph_summary,
        "unified_intelligence": {
            "created": unified_created,
            "skipped_existing": unified_skipped,
            "failed": len(unified_failures),
        },
        "integrity_note": (
            "All scores and signals reflect statistical/rule indicators only, not confirmed fraud labels."
        ),
    }

    record_audit_event(
        action="intelligence.batch_processed",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="system",
        resource_id="batch_pipeline",
        details={
            "claims_in_scope": len(claims),
            "rules_evaluated": rules_evaluated,
            "ml_scored": ml_scored,
            "unified_created": unified_created,
        },
    )
    return summary
