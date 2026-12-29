"""Unified Fraud Intelligence, Explainability & Decision Support Service (Phase 20)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
import json
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import (
    ClaimDocument,
    DetectionSignal,
    DocumentInconsistency,
    EvidenceRecord,
    GraphAnalysisRun,
    GraphNetworkFinding,
    GraphRelationshipRef,
    HospitalizationClaim,
    IntelligenceConfig,
    Investigation,
    InvestigationFinding,
    MLModelRegistry,
    RiskAssessment,
    UnifiedIntelligenceAssessment,
    User,
)
from app.services.ai import AIProviderError, GeminiProvider
from app.services.audit_service import record_audit_event
from app.services.claims_service import ClaimServiceError, _ensure_claim_access
from app.services.notification_service import notify_claim_risk_detected

METHODOLOGY_VERSION = "unified-v1.0"

DEFAULT_WEIGHTS: dict[str, float] = {
    "rules": 0.30,
    "ml_anomaly": 0.22,
    "graph": 0.18,
    "document_ocr": 0.15,
    "data_validation": 0.08,
    "investigation_history": 0.07,
}

DEFAULT_THRESHOLDS: dict[str, float] = {
    "Medium": 25.0,
    "High": 50.0,
    "Critical": 75.0,
    "overlap_dampening": 0.15,
}

DEFAULT_METHODOLOGY_NOTES = (
    "Evidence-aware weighted aggregation across 6 intelligence sources. "
    "Missing or failed engines are excluded from the normalization denominator (never treated as zero risk) "
    "and reduce coverage confidence. Overlapping evidence across engines is dampened to prevent double-counting."
)

SEVERITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1, "Informational": 0}


def _parse_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 2)


def _classify_score(score: float, thresholds: dict[str, float]) -> str:
    if score >= float(thresholds.get("Critical", 75.0)):
        return "Critical"
    if score >= float(thresholds.get("High", 50.0)):
        return "High"
    if score >= float(thresholds.get("Medium", 25.0)):
        return "Medium"
    return "Low"


def _severity_from_score(score: float) -> str:
    if score >= 75.0:
        return "Critical"
    if score >= 50.0:
        return "High"
    if score >= 25.0:
        return "Medium"
    return "Low"


def ensure_active_intelligence_config() -> IntelligenceConfig:
    """Return active IntelligenceConfig, auto-seeding v1 if none exists."""
    active = (
        IntelligenceConfig.query.filter_by(is_active=True)
        .order_by(IntelligenceConfig.version.desc())
        .first()
    )
    if active is not None:
        return active

    max_ver = db.session.query(func.max(IntelligenceConfig.version)).scalar() or 0
    cfg = IntelligenceConfig(
        version=int(max_ver) + 1,
        is_active=True,
        weights_json=json.dumps(DEFAULT_WEIGHTS),
        thresholds_json=json.dumps(DEFAULT_THRESHOLDS),
        methodology_notes=DEFAULT_METHODOLOGY_NOTES,
        change_reason="Initial Phase 20 default methodology configuration",
    )
    db.session.add(cfg)
    db.session.commit()
    return cfg


def _serialize_config(cfg: IntelligenceConfig) -> dict[str, Any]:
    return {
        "id": cfg.id,
        "version": cfg.version,
        "is_active": cfg.is_active,
        "weights": _parse_json(cfg.weights_json, DEFAULT_WEIGHTS),
        "thresholds": _parse_json(cfg.thresholds_json, DEFAULT_THRESHOLDS),
        "methodology_notes": cfg.methodology_notes,
        "change_reason": cfg.change_reason,
        "created_by_id": cfg.created_by_id,
        "created_at": cfg.created_at.isoformat() if cfg.created_at else None,
    }


@dataclass
class _FactorCandidate:
    factor_id: str
    factor_name: str
    severity: str
    contributing_engine: str
    evidence_refs: list[dict[str, Any]]
    raw_score: float
    explanation: str
    verification_action: str
    evidence_key: str
    contribution: float = 0.0
    corroborated_by: list[str] = field(default_factory=list)


def _extract_rule_engine(
    claim: HospitalizationClaim,
) -> tuple[dict[str, Any], list[_FactorCandidate], list[dict[str, Any]], list[str]]:
    latest_rule_ra = (
        RiskAssessment.query.options(selectinload(RiskAssessment.signals))
        .filter(
            RiskAssessment.claim_id == claim.id,
            RiskAssessment.ml_model_id.is_(None),
            RiskAssessment.signals.any(DetectionSignal.engine_type == "rule"),
        )
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .first()
    )
    if latest_rule_ra is None:
        latest_rule_ra = (
            RiskAssessment.query.options(selectinload(RiskAssessment.signals))
            .filter(
                RiskAssessment.claim_id == claim.id,
                RiskAssessment.ml_model_id.is_(None),
                ~RiskAssessment.signals.any(DetectionSignal.engine_type.in_(("anomaly", "ml"))),
            )
            .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
            .first()
        )
    if latest_rule_ra is None:
        return (
            {
                "engine": "rules",
                "label": "Rule-Based FWA Detection",
                "status": "missing",
                "raw_score": None,
                "version": "rules-unrun",
                "signal_count": 0,
            },
            [],
            [],
            ["Rule-based FWA detection has not been executed for this claim."],
        )

    rule_signals = [s for s in latest_rule_ra.signals if s.engine_type == "rule"]
    factors: list[_FactorCandidate] = []
    for sig in rule_signals:
        ev = _parse_json(sig.evidence_ref_json, {})
        ev_key = f"rule_evidence:{sig.signal_code}"
        if "total_billed_amount" in str(ev):
            ev_key = f"claim:{claim.id}:billed_amount"
        elif "length_of_stay" in str(ev) or "admission_date" in str(ev):
            ev_key = f"claim:{claim.id}:hospitalization_dates"

        factors.append(
            _FactorCandidate(
                factor_id=f"rule:{sig.signal_code}:{sig.id}",
                factor_name=sig.signal_name,
                severity=sig.severity,
                contributing_engine="rules",
                evidence_refs=[
                    {
                        "source_type": "detection_signal",
                        "record_id": sig.id,
                        "signal_code": sig.signal_code,
                        "risk_assessment_id": latest_rule_ra.id,
                    }
                ],
                raw_score=float(sig.score),
                explanation=sig.explanation,
                verification_action=(
                    f"Verify underlying claim records for rule {sig.signal_code} ({sig.signal_name})."
                ),
                evidence_key=ev_key,
            )
        )

    mitigating: list[dict[str, Any]] = []
    if not rule_signals:
        mitigating.append(
            {
                "source_type": "risk_assessment",
                "record_id": latest_rule_ra.id,
                "summary": "Rule-based detection completed with zero triggered FWA rules.",
            }
        )

    return (
        {
            "engine": "rules",
            "label": "Rule-Based FWA Detection",
            "status": "available",
            "raw_score": _clamp_score(float(latest_rule_ra.overall_score)),
            "version": f"assessment#{latest_rule_ra.id}",
            "signal_count": len(rule_signals),
        },
        factors,
        mitigating,
        [],
    )


def _extract_ml_engine(
    claim: HospitalizationClaim,
) -> tuple[dict[str, Any], list[_FactorCandidate], list[dict[str, Any]], list[str]]:
    ml_signals = (
        DetectionSignal.query.join(RiskAssessment)
        .filter(
            RiskAssessment.claim_id == claim.id,
            DetectionSignal.engine_type.in_(("anomaly", "ml")),
        )
        .order_by(DetectionSignal.created_at.desc(), DetectionSignal.id.desc())
        .all()
    )
    if not ml_signals:
        return (
            {
                "engine": "ml_anomaly",
                "label": "ML Anomaly Detection (Isolation Forest)",
                "status": "missing",
                "raw_score": None,
                "version": "ml-unrun",
                "signal_count": 0,
            },
            [],
            [],
            ["ML anomaly scoring (Isolation Forest) has not been executed for this claim."],
        )

    latest = ml_signals[0]
    ra = db.session.get(RiskAssessment, latest.risk_assessment_id)
    model = db.session.get(MLModelRegistry, ra.ml_model_id) if ra and ra.ml_model_id else None
    version_str = f"{model.model_name}:{model.version}" if model else f"signal#{latest.id}"

    raw_score = _clamp_score(float(latest.score))
    ev = _parse_json(latest.evidence_ref_json, {})
    ev_key = f"claim:{claim.id}:billed_amount" if "billed" in json.dumps(ev).lower() else f"ml:{latest.id}"

    factors: list[_FactorCandidate] = []
    mitigating: list[dict[str, Any]] = []
    if raw_score >= 25.0:
        factors.append(
            _FactorCandidate(
                factor_id=f"ml:{latest.signal_code}:{latest.id}",
                factor_name=latest.signal_name,
                severity=latest.severity,
                contributing_engine="ml_anomaly",
                evidence_refs=[
                    {
                        "source_type": "detection_signal",
                        "record_id": latest.id,
                        "signal_code": latest.signal_code,
                        "model_version": version_str,
                    }
                ],
                raw_score=raw_score,
                explanation=latest.explanation,
                verification_action=(
                    "Review top SHAP/feature contributions against clinical and billing documentation; "
                    "anomaly score is statistical, not fraud probability."
                ),
                evidence_key=ev_key,
            )
        )
    else:
        mitigating.append(
            {
                "source_type": "detection_signal",
                "record_id": latest.id,
                "summary": f"ML anomaly score ({raw_score:.1f}/100) is within normal statistical baseline.",
            }
        )

    return (
        {
            "engine": "ml_anomaly",
            "label": "ML Anomaly Detection (Isolation Forest)",
            "status": "available",
            "raw_score": raw_score,
            "version": version_str,
            "signal_count": len(ml_signals),
        },
        factors,
        mitigating,
        [],
    )


def _extract_graph_engine(
    claim: HospitalizationClaim,
) -> tuple[dict[str, Any], list[_FactorCandidate], list[dict[str, Any]], list[str]]:
    latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    if latest_run is None:
        return (
            {
                "engine": "graph",
                "label": "Graph Fraud Network Analysis",
                "status": "missing",
                "raw_score": None,
                "version": "graph-unrun",
                "signal_count": 0,
            },
            [],
            [],
            ["NetworkX graph analysis has not been run across the claims repository."],
        )

    provider_ids = {link.provider_id for link in claim.provider_links}
    relevant_findings: list[GraphNetworkFinding] = []
    for f in latest_run.findings:
        cids = set(_parse_json(f.related_claim_ids_json, []))
        entities = _parse_json(f.involved_entities_json, [])
        matches_entity = any(
            (e.get("entity_type") == "patient" and e.get("entity_id") == claim.patient_id)
            or (e.get("entity_type") == "hospital" and e.get("entity_id") == claim.hospital_id)
            or (e.get("entity_type") == "provider" and e.get("entity_id") in provider_ids)
            for e in entities
            if isinstance(e, dict)
        )
        if claim.id in cids or matches_entity:
            relevant_findings.append(f)

    factors: list[_FactorCandidate] = []
    mitigating: list[dict[str, Any]] = []
    max_score = 0.0
    for f in relevant_findings:
        sev_score = {"Critical": 90.0, "High": 70.0, "Medium": 45.0, "Low": 20.0}.get(
            f.risk_category, 20.0
        )
        max_score = max(max_score, sev_score)
        factors.append(
            _FactorCandidate(
                factor_id=f"graph:{f.finding_uid}",
                factor_name=f"Network Pattern: {f.pattern_type}",
                severity=f.risk_category,
                contributing_engine="graph",
                evidence_refs=[
                    {
                        "source_type": "graph_finding",
                        "record_id": f.id,
                        "finding_uid": f.finding_uid,
                        "run_key": latest_run.run_key,
                    }
                ],
                raw_score=sev_score,
                explanation=f.explanation,
                verification_action=(
                    "Inspect shared patient/provider/hospital edges in Network Explorer; "
                    "shared relationships alone are investigative leads, not proof of collusion."
                ),
                evidence_key=f"graph_finding:{f.finding_uid}",
            )
        )

    if not relevant_findings:
        ref_count = GraphRelationshipRef.query.filter_by(claim_id=claim.id).count()
        mitigating.append(
            {
                "source_type": "graph_analysis_run",
                "record_id": latest_run.id,
                "summary": (
                    f"Latest graph run ({latest_run.run_key}) found no suspicious network clusters "
                    f"involving this claim ({ref_count} relationship ref(s) checked)."
                ),
            }
        )

    return (
        {
            "engine": "graph",
            "label": "Graph Fraud Network Analysis",
            "status": "available",
            "raw_score": _clamp_score(max_score),
            "version": latest_run.run_key,
            "signal_count": len(relevant_findings),
        },
        factors,
        mitigating,
        [],
    )


def _extract_document_engine(
    claim: HospitalizationClaim,
) -> tuple[dict[str, Any], list[_FactorCandidate], list[dict[str, Any]], list[str]]:
    docs = ClaimDocument.query.filter_by(claim_id=claim.id).all()
    inconsistencies = DocumentInconsistency.query.filter_by(claim_id=claim.id).all()
    if not docs:
        return (
            {
                "engine": "document_ocr",
                "label": "Document OCR & Cross-Document Intelligence",
                "status": "missing",
                "raw_score": None,
                "version": "docs-none",
                "signal_count": 0,
            },
            [],
            [],
            ["No supporting hospitalization documents have been uploaded for OCR/AI verification."],
        )

    factors: list[_FactorCandidate] = []
    mitigating: list[dict[str, Any]] = []
    missing_gaps: list[str] = []

    unprocessed = [d for d in docs if d.processing_status in ("uploaded", "queued", "failed")]
    if unprocessed:
        missing_gaps.append(
            f"{len(unprocessed)} uploaded document(s) have not completed OCR/extraction."
        )

    max_score = 0.0
    for inc in inconsistencies:
        sev_score = {"Critical": 92.0, "High": 72.0, "Medium": 48.0, "Low": 20.0}.get(
            inc.severity, 30.0
        )
        max_score = max(max_score, sev_score)
        factors.append(
            _FactorCandidate(
                factor_id=f"doc_inc:{inc.finding_uid}",
                factor_name=f"Document Inconsistency: {inc.finding_category}",
                severity=inc.severity,
                contributing_engine="document_ocr",
                evidence_refs=[
                    {
                        "source_type": "document_inconsistency",
                        "record_id": inc.id,
                        "finding_uid": inc.finding_uid,
                        "pages": _parse_json(inc.page_references_json, []),
                    }
                ],
                raw_score=sev_score,
                explanation=inc.explanation,
                verification_action=(
                    "Inspect cited document pages and verify extracted fields against the itemized hospital bill."
                ),
                evidence_key=f"doc_inc:{inc.finding_category}:{claim.id}",
            )
        )

    verified_docs = [d for d in docs if d.processing_status == "verified"]
    if verified_docs and not inconsistencies:
        mitigating.append(
            {
                "source_type": "claim_document",
                "record_id": verified_docs[0].id,
                "summary": f"{len(verified_docs)} document(s) verified with zero cross-document inconsistencies.",
            }
        )

    return (
        {
            "engine": "document_ocr",
            "label": "Document OCR & Cross-Document Intelligence",
            "status": "available",
            "raw_score": _clamp_score(max_score),
            "version": f"docs:{len(docs)}",
            "signal_count": len(inconsistencies),
        },
        factors,
        mitigating,
        missing_gaps,
    )


def _extract_data_validation_engine(
    claim: HospitalizationClaim,
) -> tuple[dict[str, Any], list[_FactorCandidate], list[dict[str, Any]], list[str]]:
    factors: list[_FactorCandidate] = []
    mitigating: list[dict[str, Any]] = []
    gaps: list[str] = []
    score = 0.0

    # 1. Admission vs discharge date coherence
    if claim.discharge_date < claim.admission_date:
        score = max(score, 85.0)
        factors.append(
            _FactorCandidate(
                factor_id=f"data:dates:{claim.id}",
                factor_name="Contradictory Hospitalization Dates",
                severity="Critical",
                contributing_engine="data_validation",
                evidence_refs=[{"source_type": "claim", "record_id": claim.id, "field": "discharge_date"}],
                raw_score=85.0,
                explanation="Discharge date precedes admission date.",
                verification_action="Verify admission/discharge timestamps with hospital medical records.",
                evidence_key=f"claim:{claim.id}:hospitalization_dates",
            )
        )

    # 2. Itemized sum vs total_billed_amount
    if claim.items:
        item_sum = sum((Decimal(str(i.total_price)) for i in claim.items), Decimal("0.00"))
        billed = Decimal(str(claim.total_billed_amount))
        diff = abs(item_sum - billed)
        if diff > Decimal("1.00"):
            score = max(score, 65.0)
            factors.append(
                _FactorCandidate(
                    factor_id=f"data:item_sum:{claim.id}",
                    factor_name="Line-Item Total Mismatch",
                    severity="High",
                    contributing_engine="data_validation",
                    evidence_refs=[{"source_type": "claim", "record_id": claim.id, "field": "total_billed_amount"}],
                    raw_score=65.0,
                    explanation=f"Line-item sum ({item_sum:.2f}) differs from total billed ({billed:.2f}) by {diff:.2f}.",
                    verification_action="Reconcile itemized billing lines against claim header total.",
                    evidence_key=f"claim:{claim.id}:billed_amount",
                )
            )
    else:
        gaps.append("No itemized claim line items are attached to validate header total.")

    if not claim.provider_links:
        gaps.append("No attending/billing provider links are recorded on this claim.")

    if not factors:
        mitigating.append(
            {
                "source_type": "claim",
                "record_id": claim.id,
                "summary": "Core hospitalization dates and financial totals passed structural data validation.",
            }
        )

    return (
        {
            "engine": "data_validation",
            "label": "Claim & Hospitalization Data Validation",
            "status": "available",
            "raw_score": _clamp_score(score),
            "version": "validator-v1.0",
            "signal_count": len(factors),
        },
        factors,
        mitigating,
        gaps,
    )


def _extract_investigation_history_engine(
    claim: HospitalizationClaim,
) -> tuple[dict[str, Any], list[_FactorCandidate], list[dict[str, Any]], list[str]]:
    inv = Investigation.query.filter_by(claim_id=claim.id).first()
    if inv is None:
        return (
            {
                "engine": "investigation_history",
                "label": "Historical Investigation Findings",
                "status": "missing",
                "raw_score": None,
                "version": "inv-none",
                "signal_count": 0,
            },
            [],
            [],
            ["No formal investigation case has been opened for this claim."],
        )

    findings = InvestigationFinding.query.filter_by(investigation_id=inv.id).all()
    ev_records = EvidenceRecord.query.filter_by(investigation_id=inv.id).all()

    factors: list[_FactorCandidate] = []
    mitigating: list[dict[str, Any]] = []
    max_score = 0.0

    for f in findings:
        if f.status == "confirmed":
            sev_score = {"Critical": 95.0, "High": 78.0, "Medium": 52.0, "Low": 25.0}.get(
                f.severity, 50.0
            )
            max_score = max(max_score, sev_score)
            factors.append(
                _FactorCandidate(
                    factor_id=f"inv_finding:{f.id}",
                    factor_name=f"Confirmed Finding: {f.title}",
                    severity=f.severity,
                    contributing_engine="investigation_history",
                    evidence_refs=[{"source_type": "investigation_finding", "record_id": f.id}],
                    raw_score=sev_score,
                    explanation=f.description,
                    verification_action="Review investigator disposition notes and linked evidence records.",
                    evidence_key=f"inv_finding:{f.id}",
                )
            )
        elif f.status == "dismissed":
            mitigating.append(
                {
                    "source_type": "investigation_finding",
                    "record_id": f.id,
                    "summary": f"Finding '{f.title}' was reviewed and dismissed by investigator.",
                }
            )

    verified_ev = [e for e in ev_records if e.status == "verified"]
    if verified_ev:
        mitigating.append(
            {
                "source_type": "evidence_record",
                "record_id": verified_ev[0].id,
                "summary": f"{len(verified_ev)} verified evidence record(s) logged in investigation #{inv.id}.",
            }
        )

    return (
        {
            "engine": "investigation_history",
            "label": "Historical Investigation Findings",
            "status": "available",
            "raw_score": _clamp_score(max_score),
            "version": f"investigation#{inv.id}",
            "signal_count": len(findings),
        },
        factors,
        mitigating,
        [],
    )


def _serialize_assessment(row: UnifiedIntelligenceAssessment) -> dict[str, Any]:
    return {
        "id": row.id,
        "claim_id": row.claim_id,
        "assessment_version": row.assessment_version,
        "config_version": row.config_version,
        "overall_score": float(row.overall_score),
        "risk_category": row.risk_category,
        "confidence_score": float(row.confidence_score) if row.confidence_score is not None else None,
        "methodology_version": row.methodology_version,
        "engine_contributions": _parse_json(row.engine_contributions_json, []),
        "ranked_factors": _parse_json(row.ranked_factors_json, []),
        "evidence_refs": _parse_json(row.evidence_refs_json, []),
        "missing_evidence": _parse_json(row.missing_evidence_json, []),
        "mitigating_factors": _parse_json(row.mitigating_factors_json, []),
        "explanation": _parse_json(row.explanation_json, {}),
        "engine_failures": _parse_json(row.engine_failures_json, []),
        "assessed_by_id": row.assessed_by_id,
        "assessed_at": row.assessed_at.isoformat() if row.assessed_at else None,
    }


def _build_deterministic_explanation(
    *,
    claim: HospitalizationClaim,
    overall_score: float,
    risk_category: str,
    confidence_score: float,
    engine_contributions: list[dict[str, Any]],
    ranked_factors: list[dict[str, Any]],
    missing_evidence: list[str],
    mitigating_factors: list[dict[str, Any]],
    engine_failures: list[dict[str, Any]],
) -> dict[str, Any]:
    verified_facts: list[dict[str, Any]] = [
        {
            "statement": (
                f"Claim {claim.claim_number} (total billed {float(claim.total_billed_amount):.2f}, "
                f"LOS {claim.length_of_stay_days} days, status '{claim.status}') received a unified score of "
                f"{overall_score:.2f}/100 ({risk_category} risk) across available engines."
            ),
            "citations": [{"source_type": "claim", "record_id": claim.id}],
        }
    ]
    for factor in ranked_factors[:5]:
        verified_facts.append(
            {
                "statement": f"[{factor['contributing_engine']}] {factor['factor_name']}: {factor['explanation']}",
                "citations": factor["evidence_refs"],
            }
        )
    for mit in mitigating_factors[:3]:
        verified_facts.append(
            {
                "statement": f"Mitigating context: {mit['summary']}",
                "citations": [{"source_type": mit["source_type"], "record_id": mit["record_id"]}],
            }
        )

    hypotheses: list[dict[str, Any]] = []
    if ranked_factors:
        hypotheses.append(
            {
                "hypothesis": (
                    f"Elevated indicators led by '{ranked_factors[0]['factor_name']}' suggest potential "
                    "billing, utilization, or documentation irregularities requiring human verification."
                ),
                "uncertainty": (
                    "Detection signals, anomaly scores, and graph links indicate statistical or structural patterns, "
                    "not confirmed fraud."
                ),
            }
        )
    else:
        hypotheses.append(
            {
                "hypothesis": "No major risk anomalies were triggered across currently available engines.",
                "uncertainty": (
                    "Missing or unrun engines reduce coverage; absence of signals does not guarantee validity."
                ),
            }
        )

    recommendations: list[dict[str, Any]] = [
        {
            "action": f["verification_action"],
            "addresses": f["factor_name"],
        }
        for f in ranked_factors[:4]
    ]
    for gap in missing_evidence[:3]:
        recommendations.append(
            {
                "action": f"Resolve evidence gap: {gap}",
                "addresses": "Incomplete engine coverage",
            }
        )

    limitations: list[str] = [
        f"Engine coverage confidence is {confidence_score * 100:.0f}% (reflects data availability, NOT fraud probability).",
    ]
    limitations.extend(missing_evidence)
    for fail in engine_failures:
        limitations.append(f"Engine failure ({fail['engine']}): {fail['error']}")

    return {
        "explanation_source": "deterministic",
        "verified_facts": verified_facts,
        "ai_generated_hypotheses": hypotheses,
        "recommendations": recommendations,
        "limitations": limitations,
        "integrity_notice": (
            "Advisory intelligence only. Investigators retain full responsibility for conclusions and claim decisions."
        ),
    }


def generate_unified_assessment(
    user: User,
    claim_id: int,
    *,
    use_ai: bool = False,
    simulated_failures: set[str] | None = None,
) -> dict[str, Any]:
    """Orchestrate all 6 intelligence sources into a versioned UnifiedIntelligenceAssessment."""
    claim = (
        HospitalizationClaim.query.options(
            selectinload(HospitalizationClaim.items),
            selectinload(HospitalizationClaim.provider_links),
        )
        .filter_by(id=claim_id)
        .first()
    )
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Claim not found.")
    _ensure_claim_access(claim, user)

    cfg = ensure_active_intelligence_config()
    weights: dict[str, float] = _parse_json(cfg.weights_json, DEFAULT_WEIGHTS)
    thresholds: dict[str, float] = _parse_json(cfg.thresholds_json, DEFAULT_THRESHOLDS)
    overlap_dampening = float(thresholds.get("overlap_dampening", 0.15))

    extractors = [
        ("rules", _extract_rule_engine),
        ("ml_anomaly", _extract_ml_engine),
        ("graph", _extract_graph_engine),
        ("document_ocr", _extract_document_engine),
        ("data_validation", _extract_data_validation_engine),
        ("investigation_history", _extract_investigation_history_engine),
    ]

    engine_contributions: list[dict[str, Any]] = []
    all_candidates: list[_FactorCandidate] = []
    mitigating_factors: list[dict[str, Any]] = []
    missing_evidence: list[str] = []
    engine_failures: list[dict[str, Any]] = []

    available_weight_sum = 0.0
    total_weight_sum = sum(float(weights.get(k, 0.0)) for k, _ in extractors) or 1.0
    weighted_score_sum = 0.0

    for engine_key, fn in extractors:
        w = float(weights.get(engine_key, 0.0))
        try:
            if simulated_failures and engine_key in simulated_failures:
                raise RuntimeError(f"Simulated failure in {engine_key} engine")
            summary, factors, mit, gaps = fn(claim)
            summary["weight"] = w
            if summary["status"] == "available" and summary["raw_score"] is not None:
                available_weight_sum += w
                summary["weighted_contribution"] = round(float(summary["raw_score"]) * w, 2)
                weighted_score_sum += float(summary["raw_score"]) * w
            else:
                summary["weighted_contribution"] = None
            engine_contributions.append(summary)
            all_candidates.extend(factors)
            mitigating_factors.extend(mit)
            missing_evidence.extend(gaps)
        except Exception as exc:
            engine_failures.append({"engine": engine_key, "error": str(exc)})
            engine_contributions.append(
                {
                    "engine": engine_key,
                    "label": engine_key,
                    "status": "failed",
                    "raw_score": None,
                    "weight": w,
                    "weighted_contribution": None,
                    "version": "error",
                    "signal_count": 0,
                }
            )
            missing_evidence.append(f"Engine '{engine_key}' failed during orchestration: {exc}")

    # Evidence-aware normalization: missing/failed engines are NOT treated as zero risk
    if available_weight_sum > 0:
        overall_score = _clamp_score(weighted_score_sum / available_weight_sum)
    else:
        overall_score = 0.0

    # Overlap dampening & factor ranking (prevent double-counting same evidence_key)
    seen_evidence_keys: dict[str, _FactorCandidate] = {}
    deduped_factors: list[_FactorCandidate] = []
    for cand in sorted(all_candidates, key=lambda c: c.raw_score, reverse=True):
        w = float(weights.get(cand.contributing_engine, 0.1))
        norm_w = w / available_weight_sum if available_weight_sum > 0 else w
        if cand.evidence_key in seen_evidence_keys:
            primary = seen_evidence_keys[cand.evidence_key]
            primary.corroborated_by.append(cand.contributing_engine)
            # Merge citations without double-counting full score
            for ref in cand.evidence_refs:
                if ref not in primary.evidence_refs:
                    primary.evidence_refs.append(ref)
            primary.contribution = round(
                primary.contribution + (cand.raw_score * norm_w * (1.0 - overlap_dampening)) * 0.25,
                2,
            )
        else:
            cand.contribution = round(cand.raw_score * norm_w, 2)
            seen_evidence_keys[cand.evidence_key] = cand
            deduped_factors.append(cand)

    deduped_factors.sort(
        key=lambda f: (f.contribution, SEVERITY_RANK.get(f.severity, 0)),
        reverse=True,
    )

    ranked_factors = [
        {
            "rank": idx + 1,
            "factor_id": f.factor_id,
            "factor_name": f.factor_name,
            "severity": f.severity,
            "contributing_engine": f.contributing_engine,
            "corroborated_by": f.corroborated_by,
            "evidence_refs": f.evidence_refs,
            "contribution": f.contribution,
            "explanation": f.explanation,
            "verification_action": f.verification_action,
        }
        for idx, f in enumerate(deduped_factors)
    ]

    all_evidence_refs: list[dict[str, Any]] = []
    for f in ranked_factors:
        for ref in f["evidence_refs"]:
            if ref not in all_evidence_refs:
                all_evidence_refs.append(ref)

    risk_category = _classify_score(overall_score, thresholds)
    confidence_score = round(min(1.0, available_weight_sum / total_weight_sum), 4)

    explanation = _build_deterministic_explanation(
        claim=claim,
        overall_score=overall_score,
        risk_category=risk_category,
        confidence_score=confidence_score,
        engine_contributions=engine_contributions,
        ranked_factors=ranked_factors,
        missing_evidence=missing_evidence,
        mitigating_factors=mitigating_factors,
        engine_failures=engine_failures,
    )

    if use_ai:
        provider = GeminiProvider()
        if provider.is_configured():
            try:
                grounded_payload = json.dumps(
                    {
                        "claim_number": claim.claim_number,
                        "overall_score": overall_score,
                        "risk_category": risk_category,
                        "ranked_factors": ranked_factors[:8],
                        "missing_evidence": missing_evidence,
                        "mitigating_factors": mitigating_factors,
                    }
                )
                ai_resp = provider.generate_unified_risk_explanation(
                    grounded_assessment_json=grounded_payload
                )
                explanation = {
                    "explanation_source": f"gemini:{provider.model_name}",
                    "verified_facts": [f.model_dump() for f in ai_resp.verified_facts],
                    "ai_generated_hypotheses": [
                        {
                            "hypothesis": h.hypothesis,
                            "uncertainty": h.uncertainty_note,
                        }
                        for h in ai_resp.hypotheses
                    ],
                    "recommendations": [
                        {
                            "action": r.action,
                            "addresses": r.addresses_gap,
                        }
                        for r in ai_resp.recommendations
                    ],
                    "limitations": list(ai_resp.evidence_gaps) + explanation["limitations"],
                    "integrity_notice": ai_resp.integrity_notice,
                }
            except AIProviderError as exc:
                explanation["limitations"].append(
                    f"Gemini explanation unavailable ({exc.message}); deterministic grounded explanation used."
                )

    max_ver = (
        db.session.query(func.max(UnifiedIntelligenceAssessment.assessment_version))
        .filter_by(claim_id=claim.id)
        .scalar()
        or 0
    )

    record = UnifiedIntelligenceAssessment(
        claim_id=claim.id,
        assessment_version=int(max_ver) + 1,
        config_version=cfg.version,
        overall_score=Decimal(str(overall_score)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        risk_category=risk_category,
        confidence_score=Decimal(str(confidence_score)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        methodology_version=METHODOLOGY_VERSION,
        engine_contributions_json=json.dumps(engine_contributions),
        ranked_factors_json=json.dumps(ranked_factors),
        evidence_refs_json=json.dumps(all_evidence_refs),
        missing_evidence_json=json.dumps(missing_evidence),
        mitigating_factors_json=json.dumps(mitigating_factors),
        explanation_json=json.dumps(explanation),
        engine_failures_json=json.dumps(engine_failures),
        assessed_by_id=user.id,
    )
    db.session.add(record)
    db.session.commit()

    record_audit_event(
        action="unified_intelligence.assessed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim",
        resource_id=str(claim.id),
        details={
            "assessment_id": record.id,
            "assessment_version": record.assessment_version,
            "config_version": cfg.version,
            "overall_score": overall_score,
            "risk_category": risk_category,
        },
    )

    notify_claim_risk_detected(
        claim,
        risk_category=risk_category,
        overall_score=overall_score,
    )

    return _serialize_assessment(record)


def get_latest_unified_assessment(user: User, claim_id: int) -> dict[str, Any] | None:
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Claim not found.")
    _ensure_claim_access(claim, user)
    row = (
        UnifiedIntelligenceAssessment.query.filter_by(claim_id=claim_id)
        .order_by(UnifiedIntelligenceAssessment.assessment_version.desc())
        .first()
    )
    return _serialize_assessment(row) if row else None


def list_unified_assessment_history(user: User, claim_id: int) -> list[dict[str, Any]]:
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Claim not found.")
    _ensure_claim_access(claim, user)
    rows = (
        UnifiedIntelligenceAssessment.query.filter_by(claim_id=claim_id)
        .order_by(UnifiedIntelligenceAssessment.assessment_version.desc())
        .all()
    )
    return [_serialize_assessment(r) for r in rows]


def compare_unified_assessments(
    user: User, claim_id: int, v1: int, v2: int
) -> dict[str, Any]:
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Claim not found.")
    _ensure_claim_access(claim, user)

    a1 = UnifiedIntelligenceAssessment.query.filter_by(
        claim_id=claim_id, assessment_version=v1
    ).first()
    a2 = UnifiedIntelligenceAssessment.query.filter_by(
        claim_id=claim_id, assessment_version=v2
    ).first()
    if a1 is None or a2 is None:
        raise ClaimServiceError(404, "not_found", "Requested assessment version(s) not found.")

    f1 = {f["factor_id"]: f for f in _parse_json(a1.ranked_factors_json, [])}
    f2 = {f["factor_id"]: f for f in _parse_json(a2.ranked_factors_json, [])}

    newly_detected = [f for fid, f in f2.items() if fid not in f1]
    resolved = [f for fid, f in f1.items() if fid not in f2]

    return {
        "claim_id": claim_id,
        "from_version": v1,
        "to_version": v2,
        "score_delta": round(float(a2.overall_score) - float(a1.overall_score), 2),
        "from_category": a1.risk_category,
        "to_category": a2.risk_category,
        "newly_detected_factors": newly_detected,
        "resolved_factors": resolved,
        "from_config_version": a1.config_version,
        "to_config_version": a2.config_version,
    }


def get_intelligence_admin_overview() -> dict[str, Any]:
    active_cfg = ensure_active_intelligence_config()
    history = (
        IntelligenceConfig.query.order_by(IntelligenceConfig.version.desc()).all()
    )
    total_assessments = UnifiedIntelligenceAssessment.query.count()
    partial_assessments = UnifiedIntelligenceAssessment.query.filter(
        UnifiedIntelligenceAssessment.engine_failures_json != "[]"
    ).count()

    cat_rows = (
        db.session.query(
            UnifiedIntelligenceAssessment.risk_category,
            func.count(UnifiedIntelligenceAssessment.id),
        )
        .group_by(UnifiedIntelligenceAssessment.risk_category)
        .all()
    )
    risk_breakdown = {cat: count for cat, count in cat_rows}

    return {
        "methodology_version": METHODOLOGY_VERSION,
        "active_config": _serialize_config(active_cfg),
        "config_history": [_serialize_config(c) for c in history],
        "statistics": {
            "total_assessments": total_assessments,
            "partial_or_failed_engine_assessments": partial_assessments,
            "risk_category_distribution": risk_breakdown,
        },
        "engine_availability": {
            "rule_assessments_count": RiskAssessment.query.filter_by(ml_model_id=None).count(),
            "active_ml_models_count": MLModelRegistry.query.filter_by(is_active=True).count(),
            "graph_runs_count": GraphAnalysisRun.query.count(),
            "documents_count": ClaimDocument.query.count(),
            "investigations_count": Investigation.query.count(),
        },
    }


def update_intelligence_config(
    actor: User,
    *,
    weights: dict[str, float],
    thresholds: dict[str, float],
    methodology_notes: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    required_keys = set(DEFAULT_WEIGHTS.keys())
    if set(weights.keys()) != required_keys:
        raise ClaimServiceError(
            400,
            "validation_error",
            f"weights must contain exact keys: {sorted(required_keys)}.",
        )
    for k, v in weights.items():
        if float(v) < 0.0 or float(v) > 1.0:
            raise ClaimServiceError(400, "validation_error", f"Weight for '{k}' must be in [0, 1].")
    weight_sum = sum(float(v) for v in weights.values())
    if abs(weight_sum - 1.0) > 0.01:
        raise ClaimServiceError(
            400,
            "validation_error",
            f"Weights must sum to 1.0 (got {weight_sum:.4f}).",
        )

    med = float(thresholds.get("Medium", 25.0))
    high = float(thresholds.get("High", 50.0))
    crit = float(thresholds.get("Critical", 75.0))
    damp = float(thresholds.get("overlap_dampening", 0.15))
    if not (0.0 < med < high < crit <= 100.0):
        raise ClaimServiceError(
            400,
            "validation_error",
            "Thresholds must satisfy 0 < Medium < High < Critical <= 100.",
        )
    if not (0.0 <= damp <= 0.5):
        raise ClaimServiceError(
            400,
            "validation_error",
            "overlap_dampening must be between 0.0 and 0.5.",
        )

    active = ensure_active_intelligence_config()
    active.is_active = False
    new_ver = active.version + 1
    new_cfg = IntelligenceConfig(
        version=new_ver,
        is_active=True,
        weights_json=json.dumps({k: round(float(v), 4) for k, v in weights.items()}),
        thresholds_json=json.dumps(
            {"Medium": med, "High": high, "Critical": crit, "overlap_dampening": damp}
        ),
        methodology_notes=(methodology_notes or active.methodology_notes).strip(),
        change_reason=(reason or "Admin intelligence config update").strip(),
        created_by_id=actor.id,
    )
    db.session.add(new_cfg)
    db.session.commit()

    record_audit_event(
        action="intelligence_config.updated",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="intelligence_config",
        resource_id=str(new_cfg.version),
        details={"previous_version": active.version, "new_version": new_ver, "reason": new_cfg.change_reason},
    )
    return _serialize_config(new_cfg)


def rollback_intelligence_config(
    actor: User, *, target_version: int, reason: str | None = None
) -> dict[str, Any]:
    target = IntelligenceConfig.query.filter_by(version=target_version).first()
    if target is None:
        raise ClaimServiceError(404, "not_found", f"Config version {target_version} not found.")

    active = ensure_active_intelligence_config()
    active.is_active = False
    new_ver = active.version + 1
    rolled = IntelligenceConfig(
        version=new_ver,
        is_active=True,
        weights_json=target.weights_json,
        thresholds_json=target.thresholds_json,
        methodology_notes=target.methodology_notes,
        change_reason=(reason or f"Rollback to configuration v{target_version}").strip(),
        created_by_id=actor.id,
    )
    db.session.add(rolled)
    db.session.commit()

    record_audit_event(
        action="intelligence_config.rolled_back",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="intelligence_config",
        resource_id=str(rolled.version),
        details={"target_version": target_version, "new_version": new_ver},
    )
    return _serialize_config(rolled)
