"""Predictive Claim-Risk Intelligence, Provider Profiles, Pattern Discovery & Prioritization (Phase 22)."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any

from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import (
    ClaimProviderLink,
    DetectionSignal,
    DocumentInconsistency,
    EmergingPattern,
    EvidenceCorrelation,
    GraphAnalysisRun,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    Investigation,
    InvestigationCaseClaim,
    MLModelRegistry,
    RiskAssessment,
    UnifiedIntelligenceAssessment,
    User,
)
from app.models.base import RISK_CATEGORIES, utc_now
from app.models.predictive_intelligence import PATTERN_VERIFICATION_STATUSES
from app.services.ai import AIProviderError, GeminiProvider
from app.services.audit_service import record_audit_event
from app.services.copilot_grounding import (
    detect_prompt_injection,
    sanitize_user_question,
)
from app.services.system_admin_service import _check_model_artifact_integrity

PREDICTIVE_INTEGRITY_NOTICE = (
    "Predictive indicators and anomaly trends reflect statistical deviations and historical patterns, "
    "NOT calibrated fraud probabilities. CMS DE-SynPUF contains no verified fraud labels; human review is required."
)


class PredictiveServiceError(Exception):
    """Domain error for predictive intelligence operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _window_start(range_key: str | None) -> datetime | None:
    now = utc_now()
    mapping = {"7d": 7, "30d": 30, "90d": 90, "12m": 365}
    if range_key in mapping:
        return now - timedelta(days=mapping[range_key])
    return None


def _authorized_claims_query(user: User):
    query = HospitalizationClaim.query.options(
        selectinload(HospitalizationClaim.hospital),
        selectinload(HospitalizationClaim.provider_links).selectinload(
            ClaimProviderLink.provider
        ),
        selectinload(HospitalizationClaim.investigation),
    )
    if user.role == "admin":
        return query
    linked_ids = [
        cid
        for (cid,) in db.session.query(InvestigationCaseClaim.claim_id)
        .join(Investigation)
        .filter(Investigation.assigned_investigator_id == user.id)
        .all()
    ]
    assigned_ids = [
        cid
        for (cid,) in db.session.query(Investigation.claim_id)
        .filter(Investigation.assigned_investigator_id == user.id)
        .all()
    ]
    allowed_ids = list(set(linked_ids + assigned_ids))
    if not allowed_ids:
        return query.filter(HospitalizationClaim.id == -1)
    return query.filter(HospitalizationClaim.id.in_(allowed_ids))


def _serialize_pattern(p: EmergingPattern) -> dict[str, Any]:
    return {
        "id": p.id,
        "pattern_uid": p.pattern_uid,
        "pattern_category": p.pattern_category,
        "title": p.title,
        "methodology": p.methodology,
        "observation_period": p.observation_period,
        "frequency": p.frequency,
        "severity": p.severity,
        "trend": p.trend,
        "supporting_claim_ids": _parse_json(p.supporting_claim_ids_json, []),
        "supporting_evidence": _parse_json(p.supporting_evidence_json, []),
        "explanation": p.explanation,
        "verification_status": p.verification_status,
        "verified_by_id": p.verified_by_id,
        "verified_at": p.verified_at.isoformat() if p.verified_at else None,
        "detected_at": p.detected_at.isoformat() if p.detected_at else None,
    }


def _latest_claim_risk(claim_id: int) -> tuple[float | None, str | None, str]:
    unified = (
        UnifiedIntelligenceAssessment.query.filter_by(claim_id=claim_id)
        .order_by(UnifiedIntelligenceAssessment.assessment_version.desc())
        .first()
    )
    if unified is not None:
        return float(unified.overall_score), unified.risk_category, f"unified_v{unified.assessment_version}"
    ra = (
        RiskAssessment.query.filter_by(claim_id=claim_id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .first()
    )
    if ra is not None:
        return float(ra.overall_score), ra.risk_category, f"assessment#{ra.id}"
    return None, None, "unassessed"


def get_prioritized_queue(
    user: User,
    *,
    claims: list[HospitalizationClaim] | None = None,
    risk_category: str | None = None,
    limit: int = 15,
) -> list[dict[str, Any]]:
    """Transparently rank claims/cases for investigation priority without auto-assigning."""
    if claims is None:
        claims = _authorized_claims_query(user).all()

    now = utc_now()
    items: list[dict[str, Any]] = []
    for c in claims:
        score, cat, source = _latest_claim_risk(c.id)
        if risk_category and cat != risk_category:
            continue

        base = score if score is not None else 20.0
        factors: list[str] = []
        if score is not None:
            factors.append(f"Risk score {score:.1f}/100 ({cat}) from {source}")
        else:
            factors.append("Unassessed claim (requires initial detection run)")

        corr_count = EvidenceCorrelation.query.filter(
            EvidenceCorrelation.related_claim_ids_json.contains(str(c.id)),
            EvidenceCorrelation.verification_status != "dismissed",
        ).count()
        corr_boost = min(15.0, corr_count * 5.0)
        if corr_count > 0:
            factors.append(f"{corr_count} active cross-claim correlation(s)")

        inc_count = DocumentInconsistency.query.filter_by(
            claim_id=c.id, resolution_status="open"
        ).count()
        inc_boost = min(12.0, inc_count * 6.0)
        if inc_count > 0:
            factors.append(f"{inc_count} open document inconsistency lead(s)")

        urgency_boost = 0.0
        inv = c.investigation
        if inv is not None:
            if inv.priority == "critical":
                urgency_boost += 10.0
            elif inv.priority == "high":
                urgency_boost += 6.0
            if inv.due_date is not None:
                due = inv.due_date if inv.due_date.tzinfo else inv.due_date.replace(tzinfo=timezone.utc)
                if due < now and inv.status not in ("completed", "closed"):
                    urgency_boost += 12.0
                    factors.append("Overdue investigation due date")

        priority_score = round(min(100.0, base * 0.72 + corr_boost + inc_boost + urgency_boost), 2)
        if priority_score >= 75.0:
            p_cat = "Critical"
        elif priority_score >= 50.0:
            p_cat = "High"
        elif priority_score >= 25.0:
            p_cat = "Medium"
        else:
            p_cat = "Low"

        next_action = (
            "Open investigation and run Unified Assessment"
            if inv is None
            else "Review top ranked risk factors and verify supporting documents"
        )
        items.append(
            {
                "claim_id": c.id,
                "claim_number": c.claim_number,
                "investigation_id": inv.id if inv else None,
                "investigation_status": inv.status if inv else "unopened",
                "risk_category": cat or "Unassessed",
                "priority_score": priority_score,
                "priority_category": p_cat,
                "contributing_factors": factors,
                "explanation": "; ".join(factors),
                "suggested_next_action": next_action,
            }
        )

    items.sort(key=lambda x: x["priority_score"], reverse=True)
    return items[:limit]


def get_model_governance_summary() -> dict[str, Any]:
    """Return MLModelRegistry governance, artifact integrity, and anomaly drift indicators."""
    models = MLModelRegistry.query.order_by(
        MLModelRegistry.trained_at.desc(), MLModelRegistry.id.desc()
    ).all()
    model_items: list[dict[str, Any]] = []
    for m in models:
        meta = _parse_json(m.metrics_json, {})
        integrity = _check_model_artifact_integrity(m)
        model_items.append(
            {
                "id": m.id,
                "model_name": m.model_name,
                "version": m.version,
                "algorithm": m.algorithm,
                "lifecycle_status": m.lifecycle_status,
                "is_active": m.is_active,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
                "feature_schema_version": meta.get("feature_schema_version", "unknown"),
                "training_stats": meta.get("training_stats", {}),
                "integrity": integrity,
            }
        )

    anomaly_signals = (
        DetectionSignal.query.filter(DetectionSignal.engine_type.in_(("anomaly", "ml")))
        .order_by(DetectionSignal.created_at.asc())
        .all()
    )
    drift_info: dict[str, Any]
    if len(anomaly_signals) < 6:
        drift_info = {
            "status": "insufficient_data",
            "sample_size": len(anomaly_signals),
            "mean_shift": None,
            "warning": "Insufficient historical ML anomaly samples (< 6) to compute reliable score drift.",
        }
    else:
        mid = len(anomaly_signals) // 2
        older_avg = sum(float(s.score) for s in anomaly_signals[:mid]) / mid
        recent_avg = sum(float(s.score) for s in anomaly_signals[mid:]) / (len(anomaly_signals) - mid)
        shift = round(recent_avg - older_avg, 2)
        drift_info = {
            "status": "elevated_shift" if abs(shift) >= 10.0 else "stable",
            "sample_size": len(anomaly_signals),
            "older_mean_score": round(older_avg, 2),
            "recent_mean_score": round(recent_avg, 2),
            "mean_shift": shift,
            "warning": (
                "Significant anomaly score distribution shift detected; review recent claim cohort."
                if abs(shift) >= 10.0
                else None
            ),
        }

    return {
        "models": model_items,
        "drift_indicators": drift_info,
        "governance_notice": "Models require explicit Admin review before activation; never auto-promoted.",
    }


def discover_emerging_patterns(user: User, *, observation_period: str = "all") -> dict[str, Any]:
    """Discover and persist deduplicated emerging patterns across authorized claims."""
    claims = _authorized_claims_query(user).all()
    created_count = 0

    def _record(
        category: str,
        key: str,
        title: str,
        methodology: str,
        claim_ids: list[int],
        evidence: list[dict[str, Any]],
        severity: str,
        trend: str,
        explanation: str,
    ) -> None:
        nonlocal created_count
        digest = hashlib.sha256(f"{category}:{key}".encode("utf-8")).hexdigest()[:24]
        uid = f"PAT-{digest}"
        existing = EmergingPattern.query.filter_by(pattern_uid=uid).first()
        if existing is not None:
            existing.frequency = len(set(claim_ids))
            existing.supporting_claim_ids_json = json.dumps(sorted(set(claim_ids)))
            return
        row = EmergingPattern(
            pattern_uid=uid,
            pattern_category=category,
            title=title[:200],
            methodology=methodology,
            observation_period=observation_period,
            frequency=len(set(claim_ids)),
            severity=severity if severity in RISK_CATEGORIES else "Medium",
            trend=trend,
            supporting_claim_ids_json=json.dumps(sorted(set(claim_ids))),
            supporting_evidence_json=json.dumps(evidence),
            explanation=explanation,
            verification_status="unverified",
        )
        db.session.add(row)
        created_count += 1

    # 1. Repeated billing / diagnosis combinations
    by_diag: dict[str, list[HospitalizationClaim]] = defaultdict(list)
    by_prov: dict[int, list[HospitalizationClaim]] = defaultdict(list)
    for c in claims:
        by_diag[c.primary_diagnosis_code].append(c)
        for pl in c.provider_links:
            by_prov[pl.provider_id].append(c)

    for diag, group in by_diag.items():
        if len(group) >= 2:
            cids = [g.id for g in group]
            _record(
                "repeated_billing_combination",
                f"diag:{diag}",
                f"Recurring Diagnosis Cluster: {diag}",
                "Diagnosis frequency grouping across authorized claims",
                cids,
                [{"diagnosis_code": diag, "claim_count": len(cids)}],
                "Medium" if len(cids) < 4 else "High",
                "emerging",
                f"{len(cids)} claims share primary diagnosis {diag}; review clinical necessity and billing consistency.",
            )

    for pid, group in by_prov.items():
        if len(group) >= 2:
            cids = [g.id for g in group]
            _record(
                "provider_patient_cluster",
                f"prov:{pid}",
                f"Concentrated Provider Activity (Provider #{pid})",
                "Provider claim volume aggregation",
                cids,
                [{"provider_id": pid, "claim_count": len(cids)}],
                "Medium" if len(cids) < 3 else "High",
                "increasing",
                f"Provider #{pid} appears in {len(cids)} claims. Volume concentration is an analytical indicator, not proof of fraud.",
            )

    # 2. High-value financial outliers
    high_val = [c for c in claims if float(c.total_billed_amount) >= 25000.0]
    if len(high_val) >= 2:
        _record(
            "financial_behaviour",
            "high_value_cohort",
            f"High-Value Inpatient Cohort (>= $25,000)",
            "Financial threshold cohort analysis",
            [c.id for c in high_val],
            [{"threshold": 25000.0, "claim_count": len(high_val)}],
            "High",
            "emerging",
            f"{len(high_val)} claims exceed $25,000 billed amount.",
        )

    # 3. Repeated document inconsistencies
    auth_cids = {c.id for c in claims}
    if auth_cids:
        inc_by_cat: dict[str, list[int]] = defaultdict(list)
        for inc in DocumentInconsistency.query.filter(DocumentInconsistency.claim_id.in_(auth_cids)).all():
            inc_by_cat[inc.finding_category].append(inc.claim_id)
        for cat, cids in inc_by_cat.items():
            if len(set(cids)) >= 1:
                _record(
                    "document_inconsistency",
                    f"doc_inc:{cat}",
                    f"Document Inconsistency Pattern: {cat}",
                    "Cross-document comparison aggregation",
                    list(set(cids)),
                    [{"finding_category": cat, "claim_count": len(set(cids))}],
                    "High",
                    "emerging",
                    f"Cross-document inconsistency '{cat}' observed across {len(set(cids))} claim(s).",
                )

    # 4. Graph network clusters
    latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    if latest_run and auth_cids:
        for gf in latest_run.findings:
            cids = [cid for cid in _parse_json(gf.related_claim_ids_json, []) if cid in auth_cids]
            if cids:
                _record(
                    "network_structure",
                    f"graph:{gf.finding_uid}",
                    f"Network Cluster: {gf.pattern_type}",
                    f"NetworkX graph run {latest_run.run_key}",
                    cids,
                    [{"finding_uid": gf.finding_uid}],
                    gf.risk_category,
                    "emerging",
                    gf.explanation,
                )

    db.session.commit()
    if created_count > 0:
        record_audit_event(
            action="predictive.patterns_discovered",
            actor_id=user.id,
            actor_role=user.role,
            resource_type="emerging_pattern",
            resource_id="batch",
            details={"created_count": created_count},
        )

    patterns = EmergingPattern.query.order_by(
        EmergingPattern.frequency.desc(), EmergingPattern.id.desc()
    ).all()
    if user.role != "admin":
        patterns = [
            p
            for p in patterns
            if any(cid in auth_cids for cid in _parse_json(p.supporting_claim_ids_json, []))
        ]
    return {
        "newly_discovered_count": created_count,
        "items": [_serialize_pattern(p) for p in patterns],
    }


def verify_emerging_pattern(
    user: User, pattern_id: int, *, verification_status: str
) -> dict[str, Any]:
    if verification_status not in PATTERN_VERIFICATION_STATUSES:
        raise PredictiveServiceError(
            f"Invalid verification_status. Allowed: {', '.join(PATTERN_VERIFICATION_STATUSES)}.",
            400,
        )
    p = db.session.get(EmergingPattern, pattern_id)
    if p is None:
        raise PredictiveServiceError("Emerging pattern not found.", 404)
    if user.role != "admin":
        auth_cids = {c.id for c in _authorized_claims_query(user).all()}
        if not any(cid in auth_cids for cid in _parse_json(p.supporting_claim_ids_json, [])):
            raise PredictiveServiceError("Not authorized to review this pattern.", 403)
    p.verification_status = verification_status
    p.verified_by_id = user.id
    p.verified_at = utc_now()
    db.session.commit()

    record_audit_event(
        action="predictive.pattern_reviewed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="emerging_pattern",
        resource_id=str(p.id),
        details={"verification_status": verification_status},
    )
    return _serialize_pattern(p)


def get_predictive_intelligence_dashboard(
    user: User,
    *,
    range_key: str = "all",
    risk_category: str | None = None,
    provider_id: int | None = None,
    hospital_id: int | None = None,
    pattern_type: str | None = None,
) -> dict[str, Any]:
    """Build consolidated predictive trends, provider/hospital profiles, patterns, and priorities."""
    start_dt = _window_start(range_key)
    claims = _authorized_claims_query(user).all()

    filtered_claims: list[HospitalizationClaim] = []
    for c in claims:
        if start_dt and c.admission_date:
            adm = c.admission_date if c.admission_date.tzinfo else c.admission_date.replace(tzinfo=timezone.utc)
            if adm < start_dt:
                continue
        if hospital_id and c.hospital_id != hospital_id:
            continue
        if provider_id and not any(pl.provider_id == provider_id for pl in c.provider_links):
            continue
        filtered_claims.append(c)

    # Monthly predictive & anomaly trend
    monthly: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"month": "", "claim_count": 0, "total_billed": 0.0, "high_risk_count": 0, "anomaly_scores": []}
    )
    prov_stats: dict[int, dict[str, Any]] = {}
    hosp_stats: dict[int, dict[str, Any]] = {}

    for c in filtered_claims:
        month_key = c.admission_date.strftime("%Y-%m") if c.admission_date else "unknown"
        score, cat, _ = _latest_claim_risk(c.id)
        if risk_category and cat != risk_category:
            continue

        m = monthly[month_key]
        m["month"] = month_key
        m["claim_count"] += 1
        m["total_billed"] = round(m["total_billed"] + float(c.total_billed_amount), 2)
        if cat in ("High", "Critical"):
            m["high_risk_count"] += 1

        ml_sig = (
            DetectionSignal.query.join(RiskAssessment)
            .filter(
                RiskAssessment.claim_id == c.id,
                DetectionSignal.engine_type.in_(("anomaly", "ml")),
            )
            .order_by(DetectionSignal.id.desc())
            .first()
        )
        if ml_sig is not None:
            m["anomaly_scores"].append(float(ml_sig.score))

        # Hospital profile
        h = c.hospital
        if h is not None:
            hs = hosp_stats.setdefault(
                h.id,
                {
                    "hospital_id": h.id,
                    "hospital_code": h.hospital_code,
                    "name": h.name,
                    "claim_count": 0,
                    "total_billed": 0.0,
                    "total_los": 0,
                    "high_risk_count": 0,
                    "diagnoses": Counter(),
                },
            )
            hs["claim_count"] += 1
            hs["total_billed"] += float(c.total_billed_amount)
            hs["total_los"] += c.length_of_stay_days
            if cat in ("High", "Critical"):
                hs["high_risk_count"] += 1
            hs["diagnoses"][c.primary_diagnosis_code] += 1

        # Provider profile
        for pl in c.provider_links:
            pr = pl.provider
            if pr is None:
                continue
            ps = prov_stats.setdefault(
                pr.id,
                {
                    "provider_id": pr.id,
                    "provider_code": pr.provider_code,
                    "full_name": pr.full_name,
                    "specialty": pr.specialty,
                    "claim_count": 0,
                    "total_billed": 0.0,
                    "total_los": 0,
                    "high_risk_count": 0,
                    "diagnoses": Counter(),
                },
            )
            ps["claim_count"] += 1
            ps["total_billed"] += float(c.total_billed_amount)
            ps["total_los"] += c.length_of_stay_days
            if cat in ("High", "Critical"):
                ps["high_risk_count"] += 1
            ps["diagnoses"][c.primary_diagnosis_code] += 1

    trends = []
    for k in sorted(monthly.keys()):
        row = monthly[k]
        scores = row.pop("anomaly_scores")
        row["avg_anomaly_score"] = round(sum(scores) / len(scores), 2) if scores else None
        trends.append(row)

    provider_profiles = [
        {
            "provider_id": p["provider_id"],
            "provider_code": p["provider_code"],
            "full_name": p["full_name"],
            "specialty": p["specialty"],
            "claim_count": p["claim_count"],
            "avg_billed_amount": round(p["total_billed"] / p["claim_count"], 2),
            "avg_los_days": round(p["total_los"] / p["claim_count"], 1),
            "high_risk_count": p["high_risk_count"],
            "top_diagnoses": [d for d, _ in p["diagnoses"].most_common(3)],
            "limitation_note": "Small sample size (< 5 claims)" if p["claim_count"] < 5 else "Statistical profile only; not a fraud determination",
        }
        for p in sorted(prov_stats.values(), key=lambda x: x["claim_count"], reverse=True)
    ]

    hospital_profiles = [
        {
            "hospital_id": h["hospital_id"],
            "hospital_code": h["hospital_code"],
            "name": h["name"],
            "claim_count": h["claim_count"],
            "avg_billed_amount": round(h["total_billed"] / h["claim_count"], 2),
            "avg_los_days": round(h["total_los"] / h["claim_count"], 1),
            "high_risk_count": h["high_risk_count"],
            "top_diagnoses": [d for d, _ in h["diagnoses"].most_common(3)],
            "limitation_note": "Small sample size (< 5 claims)" if h["claim_count"] < 5 else "Statistical profile only; not a fraud determination",
        }
        for h in sorted(hosp_stats.values(), key=lambda x: x["claim_count"], reverse=True)
    ]

    pattern_query = EmergingPattern.query.order_by(
        EmergingPattern.frequency.desc(), EmergingPattern.id.desc()
    )
    if pattern_type:
        pattern_query = pattern_query.filter_by(pattern_category=pattern_type)
    patterns = pattern_query.all()
    if user.role != "admin":
        auth_ids = {c.id for c in claims}
        patterns = [
            p
            for p in patterns
            if any(cid in auth_ids for cid in _parse_json(p.supporting_claim_ids_json, []))
        ]

    assessed_count = sum(1 for c in filtered_claims if _latest_claim_risk(c.id)[0] is not None)
    coverage_pct = round((assessed_count / len(filtered_claims)) * 100, 1) if filtered_claims else 0.0

    return {
        "range": range_key,
        "integrity_notice": PREDICTIVE_INTEGRITY_NOTICE,
        "coverage": {
            "total_claims": len(filtered_claims),
            "assessed_claims": assessed_count,
            "coverage_percentage": coverage_pct,
        },
        "trends": trends,
        "provider_profiles": provider_profiles[:15],
        "hospital_profiles": hospital_profiles[:15],
        "emerging_patterns": [_serialize_pattern(p) for p in patterns],
        "prioritized_queue": get_prioritized_queue(
            user, claims=filtered_claims, risk_category=risk_category
        ),
        "model_governance": get_model_governance_summary() if user.role == "admin" else None,
    }


def generate_predictive_narrative(
    user: User, *, question: str | None = None, range_key: str = "all"
) -> dict[str, Any]:
    """Generate a grounded AI narrative of predictive trends & priorities."""
    cleaned_q = sanitize_user_question(
        question or "Summarize predictive risk trends, emerging patterns, and top investigation priorities."
    )
    if detect_prompt_injection(cleaned_q):
        raise PredictiveServiceError(
            "Input rejected by AI safety guardrails (prompt-injection pattern detected).", 400
        )

    dash = get_predictive_intelligence_dashboard(user, range_key=range_key)
    grounded = json.dumps(
        {
            "coverage": dash["coverage"],
            "trends": dash["trends"][-6:],
            "top_providers": dash["provider_profiles"][:5],
            "top_hospitals": dash["hospital_profiles"][:5],
            "emerging_patterns": dash["emerging_patterns"][:6],
            "prioritized_queue": dash["prioritized_queue"][:5],
        }
    )

    deterministic = {
        "source": "deterministic",
        "verified_facts": [
            {
                "statement": (
                    f"Analyzed {dash['coverage']['total_claims']} authorized claim(s) "
                    f"({dash['coverage']['coverage_percentage']}% assessed) and "
                    f"{len(dash['emerging_patterns'])} emerging pattern(s)."
                ),
                "citations": [],
            }
        ],
        "ai_generated_hypotheses": [
            {
                "hypothesis": "Recurring diagnosis clusters and provider concentrations may reflect specialized referral patterns or potential billing irregularities.",
                "uncertainty": PREDICTIVE_INTEGRITY_NOTICE,
            }
        ],
        "recommendations": [
            {
                "action": "Prioritize top-ranked claims in the investigation queue and verify unreviewed emerging patterns.",
                "addresses": "Predictive triage",
            }
        ],
    }

    provider = GeminiProvider()
    if provider.is_configured():
        try:
            ai_resp = provider.generate_copilot_response(
                claim_evidence_json=grounded,
                conversation_history=[],
                user_question=cleaned_q,
            )
            return {
                "source": f"gemini:{provider.model_name}",
                "verified_facts": [f.model_dump() for f in ai_resp.verified_facts],
                "ai_generated_hypotheses": [
                    {"hypothesis": h.hypothesis, "uncertainty": h.uncertainty_note}
                    for h in ai_resp.hypotheses
                ],
                "recommendations": [
                    {"action": r.action, "addresses": r.addresses_gap}
                    for r in ai_resp.recommendations
                ],
            }
        except AIProviderError:
            pass

    return deterministic
