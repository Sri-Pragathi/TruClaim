"""Rule evaluation, duplicate signal prevention, and explainable risk aggregation."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import hashlib
import json
from typing import Any

from sqlalchemy.orm import selectinload

from app.engines.rules import RuleContext, RuleHit, RuleRegistry, default_rule_registry
from app.extensions import db
from app.models import (
    ClaimItem,
    ClaimProviderLink,
    DetectionSignal,
    HospitalizationClaim,
    Patient,
    RiskAssessment,
    User,
)
from app.services.audit_service import record_audit_event
from app.services.claims_service import ClaimServiceError, _ensure_claim_access
from app.services.notification_service import notify_claim_risk_detected

HIGH_VALUE_PROVIDER_THRESHOLD = Decimal("40000.00")


def _compute_claim_fingerprint(
    claim: HospitalizationClaim, registry: RuleRegistry
) -> str:
    """Deterministic fingerprint of claim data + enabled rule versions."""
    items_sig = sorted(
        f"{i.item_code}:{i.quantity}:{i.unit_price}:{i.total_price}"
        for i in claim.items
    )
    providers_sig = sorted(
        f"{l.provider_id}:{l.provider_role}" for l in claim.provider_links
    )
    rules_sig = sorted(
        f"{r.rule_id}:{r.version}:{r.enabled}:{json.dumps(r.thresholds, sort_keys=True)}"
        for r in registry.list_rules()
    )
    raw = json.dumps(
        {
            "claim_number": claim.claim_number,
            "patient_id": claim.patient_id,
            "hospital_id": claim.hospital_id,
            "admission_date": claim.admission_date.isoformat(),
            "discharge_date": claim.discharge_date.isoformat(),
            "los": claim.length_of_stay_days,
            "dx": claim.primary_diagnosis_code,
            "total": str(claim.total_billed_amount),
            "items": items_sig,
            "providers": providers_sig,
            "rules": rules_sig,
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_rule_context(claim: HospitalizationClaim) -> RuleContext:
    """Assemble validated relational context for rule evaluation."""
    items_sum = (
        sum((item.total_price for item in claim.items), Decimal("0.00"))
        if claim.items
        else None
    )

    overlapping = HospitalizationClaim.query.filter(
        HospitalizationClaim.patient_id == claim.patient_id,
        HospitalizationClaim.id != claim.id,
        HospitalizationClaim.admission_date <= claim.discharge_date,
        HospitalizationClaim.discharge_date >= claim.admission_date,
    ).count()

    window_start = claim.admission_date - timedelta(days=30)
    admissions_30d = HospitalizationClaim.query.filter(
        HospitalizationClaim.patient_id == claim.patient_id,
        HospitalizationClaim.admission_date >= window_start,
        HospitalizationClaim.admission_date <= claim.admission_date,
    ).count()

    provider_ids = [link.provider_id for link in claim.provider_links]
    max_prov_30d = 0
    max_prov_total = 0
    max_prov_hv_ratio = 0.0

    for pid in provider_ids:
        p_claims = (
            db.session.query(HospitalizationClaim)
            .join(ClaimProviderLink, ClaimProviderLink.claim_id == HospitalizationClaim.id)
            .filter(ClaimProviderLink.provider_id == pid)
            .all()
        )
        total_cnt = len(p_claims)
        cnt_30d = sum(
            1
            for c in p_claims
            if window_start <= c.admission_date <= claim.admission_date
        )
        hv_cnt = sum(
            1 for c in p_claims if c.total_billed_amount >= HIGH_VALUE_PROVIDER_THRESHOLD
        )
        ratio = (hv_cnt / total_cnt) if total_cnt > 0 else 0.0
        max_prov_30d = max(max_prov_30d, cnt_30d)
        if total_cnt > max_prov_total:
            max_prov_total = total_cnt
        max_prov_hv_ratio = max(max_prov_hv_ratio, ratio)

    shared_contact_cnt = 0
    if claim.patient and claim.patient.shared_contact_hash:
        shared_contact_cnt = Patient.query.filter(
            Patient.shared_contact_hash == claim.patient.shared_contact_hash,
            Patient.is_deleted.is_(False),
        ).count()

    return RuleContext(
        claim=claim,
        items_sum=items_sum,
        overlapping_patient_claims=overlapping,
        patient_admissions_30d=admissions_30d,
        provider_claims_30d=max_prov_30d,
        provider_total_claims=max_prov_total,
        provider_high_value_ratio=max_prov_hv_ratio,
        shared_contact_patient_count=shared_contact_cnt,
    )


def aggregate_rule_risk(hits: list[RuleHit]) -> tuple[Decimal, str, str]:
    """Transparently aggregate rule hits into (overall_score, risk_category, explanation)."""
    if not hits:
        return (
            Decimal("0.0000"),
            "Low",
            "No rule-based FWA indicators were triggered on available claim data. "
            "Rule-based signals indicate potential anomalies for human investigator "
            "review and do not constitute confirmed fraud.",
        )

    raw_sum = sum((h.score for h in hits), Decimal("0.0000"))
    overall_score = min(Decimal("100.0000"), raw_sum).quantize(Decimal("0.0000"))

    if overall_score >= Decimal("75"):
        category = "Critical"
    elif overall_score >= Decimal("45"):
        category = "High"
    elif overall_score >= Decimal("20"):
        category = "Medium"
    else:
        category = "Low"

    hit_names = ", ".join(f"{h.rule_name} ({h.severity})" for h in hits)
    explanation = (
        f"Assigned {category} risk (score {overall_score:.2f}/100) based on "
        f"{len(hits)} triggered rule(s): {hit_names}. "
        "Rule-based signals indicate potential anomalies for human investigator "
        "review and do not constitute confirmed fraud."
    )
    return overall_score, category, explanation


def _serialize_assessment(
    assessment: RiskAssessment,
    *,
    history_count: int,
    reused_existing: bool = False,
) -> dict[str, Any]:
    signals_out = []
    for sig in assessment.signals:
        meta: dict[str, Any] = {}
        if sig.evidence_ref_json:
            try:
                meta = json.loads(sig.evidence_ref_json)
            except json.JSONDecodeError:
                meta = {}
        signals_out.append(
            {
                "id": sig.id,
                "engine_type": sig.engine_type,
                "signal_code": sig.signal_code,
                "signal_name": sig.signal_name,
                "score": f"{sig.score:.2f}",
                "severity": sig.severity,
                "explanation": sig.explanation,
                "category": meta.get("category"),
                "observed_value": meta.get("observed_value"),
                "expected_value": meta.get("expected_value"),
                "evidence_references": meta.get("evidence_references", []),
                "rule_version": meta.get("rule_version"),
                "created_at": sig.created_at.isoformat() if sig.created_at else None,
            }
        )

    return {
        "reused_existing": reused_existing,
        "history_count": history_count,
        "risk_assessment": {
            "id": assessment.id,
            "overall_score": f"{assessment.overall_score:.2f}",
            "risk_category": assessment.risk_category,
            "model_confidence": (
                f"{assessment.model_confidence:.4f}"
                if assessment.model_confidence is not None
                else None
            ),
            "explanation_summary": assessment.explanation_summary,
            "assessed_at": assessment.assessed_at.isoformat(),
        },
        "detection_signals": signals_out,
    }


def evaluate_claim_rules(
    *,
    claim_id: int,
    actor: User,
    registry: RuleRegistry | None = None,
) -> dict[str, Any]:
    """Evaluate all enabled rules for a claim, preventing duplicate signals on unchanged data."""
    active_registry = registry or default_rule_registry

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

    fingerprint = _compute_claim_fingerprint(claim, active_registry)

    existing_assessments = (
        RiskAssessment.query.options(selectinload(RiskAssessment.signals))
        .filter_by(claim_id=claim.id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .all()
    )

    if existing_assessments:
        latest = existing_assessments[0]
        latest_fp = None
        if latest.signals:
            try:
                latest_fp = json.loads(latest.signals[0].evidence_ref_json or "{}").get(
                    "claim_fingerprint"
                )
            except json.JSONDecodeError:
                latest_fp = None
        elif f"[fp:{fingerprint[:12]}]" in latest.explanation_summary:
            latest_fp = fingerprint

        if latest_fp == fingerprint:
            return _serialize_assessment(
                latest,
                history_count=len(existing_assessments),
                reused_existing=True,
            )

    ctx = build_rule_context(claim)
    hits = active_registry.evaluate_all(ctx)
    overall_score, category, explanation = aggregate_rule_risk(hits)
    if not hits:
        explanation = f"{explanation} [fp:{fingerprint[:12]}]"

    assessment = RiskAssessment(
        claim_id=claim.id,
        overall_score=overall_score,
        risk_category=category,
        model_confidence=None,
        explanation_summary=explanation,
    )
    db.session.add(assessment)
    db.session.flush()

    for hit in hits:
        db.session.add(
            DetectionSignal(
                risk_assessment_id=assessment.id,
                engine_type="rule",
                signal_code=hit.rule_id,
                signal_name=hit.rule_name,
                score=hit.score,
                confidence=None,
                severity=hit.severity,
                explanation=hit.explanation,
                evidence_ref_json=json.dumps(
                    {
                        "category": hit.category,
                        "description": hit.description,
                        "observed_value": hit.observed_value,
                        "expected_value": hit.expected_value,
                        "evidence_references": hit.evidence_references,
                        "rule_version": hit.version,
                        "claim_fingerprint": fingerprint,
                    },
                    ensure_ascii=True,
                ),
            )
        )

    record_audit_event(
        action="claim.rule_evaluated",
        resource_type="claim",
        resource_id=claim.id,
        actor_id=actor.id,
        actor_role=actor.role,
        details={
            "risk_category": category,
            "overall_score": str(overall_score),
            "triggered_rules": [h.rule_id for h in hits],
        },
        commit=False,
    )
    db.session.commit()

    notify_claim_risk_detected(
        claim,
        risk_category=category,
        overall_score=float(overall_score),
    )

    return _serialize_assessment(
        assessment,
        history_count=len(existing_assessments) + 1,
        reused_existing=False,
    )


def get_claim_risk_assessment(
    *, claim_id: int, actor: User
) -> dict[str, Any]:
    """Retrieve the latest risk assessment and detection signals for a claim."""
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    _ensure_claim_access(claim, actor)

    assessments = (
        RiskAssessment.query.options(selectinload(RiskAssessment.signals))
        .filter_by(claim_id=claim.id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .all()
    )
    if not assessments:
        return {
            "history_count": 0,
            "risk_assessment": None,
            "detection_signals": [],
        }

    return _serialize_assessment(
        assessments[0],
        history_count=len(assessments),
        reused_existing=True,
    )
