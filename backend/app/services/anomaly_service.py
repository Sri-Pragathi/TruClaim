"""Service layer for Isolation Forest training, scoring, and SHAP explanations."""

from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import selectinload

from app.engines.anomaly import (
    build_feature_dataframe,
    extract_claim_feature_dict,
    load_verified_bundle,
    score_and_explain_claim,
    train_isolation_forest_bundle,
)
from app.extensions import db
from app.models import (
    DetectionSignal,
    HospitalizationClaim,
    MLModelRegistry,
    RiskAssessment,
    User,
)
from app.services.audit_service import record_audit_event
from app.services.claims_service import ClaimServiceError, _ensure_claim_access


def _parse_json_safe(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def list_registered_models() -> list[dict[str, Any]]:
    """Return all registered ML/anomaly models with safe metadata."""
    models = MLModelRegistry.query.order_by(MLModelRegistry.trained_at.desc(), MLModelRegistry.id.desc()).all()
    results: list[dict[str, Any]] = []
    for m in models:
        meta = _parse_json_safe(m.metrics_json)
        results.append(
            {
                "id": m.id,
                "model_name": m.model_name,
                "version": m.version,
                "algorithm": m.algorithm,
                "is_active": m.is_active,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
                "feature_schema_version": meta.get("feature_schema_version"),
                "training_stats": meta.get("training_stats", {}),
            }
        )
    return results


def train_and_register_anomaly_model(
    *,
    actor: User,
    contamination: float = 0.1,
    n_estimators: int = 150,
    random_state: int = 42,
    version: str | None = None,
    models_dir: Path | None = None,
) -> dict[str, Any]:
    """Admin-only controlled workflow to train and register an Isolation Forest model."""
    if not (0.0 < contamination <= 0.5):
        raise ClaimServiceError(400, "validation_error", "contamination must be in (0.0, 0.5].")
    if n_estimators < 10 or n_estimators > 1000:
        raise ClaimServiceError(400, "validation_error", "n_estimators must be between 10 and 1000.")

    claims = (
        HospitalizationClaim.query.options(
            selectinload(HospitalizationClaim.items),
            selectinload(HospitalizationClaim.provider_links),
        )
        .order_by(HospitalizationClaim.id.asc())
        .all()
    )
    if len(claims) < 5:
        raise ClaimServiceError(
            400,
            "insufficient_training_data",
            "At least 5 hospitalization claims are required to train the anomaly model.",
        )

    df = build_feature_dataframe(claims)
    train_result = train_isolation_forest_bundle(
        df,
        contamination=contamination,
        n_estimators=n_estimators,
        random_state=random_state,
        version=version,
        models_dir=models_dir,
    )

    # Deactivate prior active models of the same name
    MLModelRegistry.query.filter_by(
        model_name=train_result["model_name"], is_active=True
    ).update({"is_active": False})

    metrics_payload = {
        "artifact_path": train_result["artifact_path"],
        "artifact_sha256": train_result["artifact_sha256"],
        "feature_schema_version": train_result["feature_schema_version"],
        "training_stats": train_result["training_stats"],
    }
    record = MLModelRegistry(
        model_name=train_result["model_name"],
        version=train_result["version"],
        algorithm=train_result["algorithm"],
        metrics_json=json.dumps(metrics_payload, ensure_ascii=True),
        is_active=True,
    )
    db.session.add(record)
    db.session.flush()

    record_audit_event(
        action="ml_model.trained",
        resource_type="ml_model",
        resource_id=record.id,
        actor_id=actor.id,
        actor_role=actor.role,
        details={
            "model_name": record.model_name,
            "version": record.version,
            "sample_count": train_result["training_stats"]["sample_count"],
        },
        commit=False,
    )
    db.session.commit()

    return {
        "id": record.id,
        "model_name": record.model_name,
        "version": record.version,
        "algorithm": record.algorithm,
        "is_active": record.is_active,
        "trained_at": record.trained_at.isoformat() if record.trained_at else None,
        "feature_schema_version": train_result["feature_schema_version"],
        "training_stats": train_result["training_stats"],
    }


def _serialize_anomaly_signal(sig: DetectionSignal) -> dict[str, Any]:
    meta = _parse_json_safe(sig.evidence_ref_json)
    return {
        "signal_id": sig.id,
        "engine_type": sig.engine_type,
        "anomaly_score": float(meta.get("anomaly_score", float(sig.score))),
        "raw_decision_score": meta.get("raw_decision_score"),
        "anomaly_classification": meta.get("anomaly_classification", "Normal Pattern"),
        "severity": sig.severity,
        "model_name": meta.get("model_name"),
        "model_version": meta.get("model_version"),
        "feature_schema_version": meta.get("feature_schema_version"),
        "explanation_method": meta.get("explanation_method"),
        "explanation_summary": sig.explanation,
        "limitations_note": meta.get("limitations_note"),
        "top_contributing_features": meta.get("top_contributing_features", []),
        "evaluated_at": sig.created_at.isoformat() if sig.created_at else None,
    }


def evaluate_claim_anomaly(*, claim_id: int, actor: User) -> dict[str, Any]:
    """Run Isolation Forest + SHAP evaluation on a claim without altering rule signals."""
    claim: HospitalizationClaim | None = (
        HospitalizationClaim.query.options(
            selectinload(HospitalizationClaim.items),
            selectinload(HospitalizationClaim.provider_links),
        )
        .filter_by(id=claim_id)
        .first()
    )
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    _ensure_claim_access(claim, actor)

    active_model: MLModelRegistry | None = (
        MLModelRegistry.query.filter_by(
            model_name="inpatient_isolation_forest", is_active=True
        )
        .order_by(MLModelRegistry.id.desc())
        .first()
    )
    if active_model is None:
        raise ClaimServiceError(
            503,
            "no_active_model",
            "No active Isolation Forest model is currently trained. An administrator must train a model first.",
        )

    meta = _parse_json_safe(active_model.metrics_json)
    artifact_path = meta.get("artifact_path")
    expected_sha = meta.get("artifact_sha256")
    if not artifact_path:
        raise ClaimServiceError(503, "model_artifact_unavailable", "Model artifact path is missing.")

    try:
        bundle = load_verified_bundle(
            artifact_path=Path(artifact_path),
            expected_sha256=expected_sha,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise ClaimServiceError(
            503,
            "model_artifact_unavailable",
            f"Active model artifact could not be loaded: {exc}",
        ) from exc

    feature_row = extract_claim_feature_dict(claim)
    prediction = score_and_explain_claim(bundle=bundle, feature_row=feature_row)

    # Preserve existing latest RiskAssessment & rule signals; attach anomaly signal separately.
    latest_assessment: RiskAssessment | None = (
        RiskAssessment.query.options(selectinload(RiskAssessment.signals))
        .filter_by(claim_id=claim.id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .first()
    )

    if latest_assessment is None:
        latest_assessment = RiskAssessment(
            claim_id=claim.id,
            ml_model_id=active_model.id,
            overall_score=Decimal(str(prediction.anomaly_score)).quantize(Decimal("0.0000")),
            risk_category=prediction.severity,
            model_confidence=None,
            explanation_summary=(
                f"{prediction.explanation_summary} {prediction.limitations_note}"
            ),
        )
        db.session.add(latest_assessment)
        db.session.flush()
    else:
        latest_assessment.ml_model_id = active_model.id

    # Replace only prior anomaly signal on this assessment (avoid duplicate anomaly rows on re-run)
    DetectionSignal.query.filter_by(
        risk_assessment_id=latest_assessment.id, engine_type="anomaly"
    ).delete()

    anomaly_signal = DetectionSignal(
        risk_assessment_id=latest_assessment.id,
        engine_type="anomaly",
        signal_code="ML_ISOLATION_FOREST",
        signal_name=f"Isolation Forest ({prediction.anomaly_classification})",
        score=Decimal(str(prediction.anomaly_score)).quantize(Decimal("0.0000")),
        confidence=None,
        severity=prediction.severity,
        explanation=prediction.explanation_summary,
        evidence_ref_json=json.dumps(
            {
                "anomaly_score": prediction.anomaly_score,
                "raw_decision_score": prediction.raw_decision_score,
                "anomaly_classification": prediction.anomaly_classification,
                "model_name": prediction.model_name,
                "model_version": prediction.model_version,
                "feature_schema_version": prediction.feature_schema_version,
                "explanation_method": prediction.explanation_method,
                "limitations_note": prediction.limitations_note,
                "top_contributing_features": prediction.top_contributing_features,
            },
            ensure_ascii=True,
        ),
    )
    db.session.add(anomaly_signal)

    record_audit_event(
        action="claim.anomaly_evaluated",
        resource_type="claim",
        resource_id=claim.id,
        actor_id=actor.id,
        actor_role=actor.role,
        details={
            "model_version": prediction.model_version,
            "anomaly_score": prediction.anomaly_score,
            "classification": prediction.anomaly_classification,
        },
        commit=False,
    )
    db.session.commit()

    return {"anomaly_assessment": _serialize_anomaly_signal(anomaly_signal)}


def get_claim_anomaly_assessment(*, claim_id: int, actor: User) -> dict[str, Any]:
    """Retrieve the latest ML anomaly assessment and explanations for a claim."""
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    _ensure_claim_access(claim, actor)

    sig: DetectionSignal | None = (
        db.session.query(DetectionSignal)
        .join(RiskAssessment, RiskAssessment.id == DetectionSignal.risk_assessment_id)
        .filter(
            RiskAssessment.claim_id == claim.id,
            DetectionSignal.engine_type == "anomaly",
        )
        .order_by(DetectionSignal.created_at.desc(), DetectionSignal.id.desc())
        .first()
    )
    if sig is None:
        return {"anomaly_assessment": None}

    return {"anomaly_assessment": _serialize_anomaly_signal(sig)}
