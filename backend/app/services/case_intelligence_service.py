"""Case Intelligence, Cross-Claim Evidence Correlation & Case Risk Service (Phase 21)."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import (
    CaseObjective,
    CaseRiskAssessment,
    ClaimDocument,
    ClaimProviderLink,
    DetectionSignal,
    DocumentInconsistency,
    EvidenceCorrelation,
    EvidenceRecord,
    GraphAnalysisRun,
    GraphNetworkFinding,
    Hospital,
    HospitalizationClaim,
    HealthcareProvider,
    InsurancePolicy,
    Investigation,
    InvestigationActivity,
    InvestigationCaseClaim,
    InvestigationFinding,
    InvestigationNote,
    Patient,
    RiskAssessment,
    UnifiedIntelligenceAssessment,
    User,
)
from app.models.base import utc_now
from app.models.case_intelligence import (
    CORRELATION_VERIFICATION_STATUSES,
    OBJECTIVE_STATUSES,
)
from app.services.ai import AIProviderError, GeminiProvider
from app.services.audit_service import record_audit_event
from app.services.copilot_grounding import (
    detect_prompt_injection,
    sanitize_user_question,
)
from app.services.investigation_service import InvestigationServiceError
from app.services.reporting_exporters import (
    export_report_csv,
    export_report_pdf,
    export_report_xlsx,
    sanitize_download_filename,
)

CASE_METHODOLOGY_VERSION = "case-unified-v1.0"
SEVERITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}


def _parse_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _get_authorized_investigation(user: User, inv_id: int) -> Investigation:
    inv = (
        Investigation.query.options(
            selectinload(Investigation.claim),
            selectinload(Investigation.evidence_records),
            selectinload(Investigation.findings),
            selectinload(Investigation.notes),
            selectinload(Investigation.activities),
        )
        .filter_by(id=inv_id)
        .first()
    )
    if inv is None:
        raise InvestigationServiceError("Investigation not found.", 404)
    if user.role == "admin":
        return inv
    if user.role == "investigator" and inv.assigned_investigator_id == user.id:
        return inv
    raise InvestigationServiceError(
        "You are only authorized to access investigations assigned to you.", 403
    )


def _get_case_claim_ids(inv: Investigation) -> list[int]:
    linked_rows = InvestigationCaseClaim.query.filter_by(investigation_id=inv.id).all()
    ids = [inv.claim_id]
    for row in linked_rows:
        if row.claim_id not in ids:
            ids.append(row.claim_id)
    return ids


def _can_access_claim(user: User, claim: HospitalizationClaim) -> bool:
    if user.role == "admin":
        return True
    if claim.investigation and claim.investigation.assigned_investigator_id == user.id:
        return True
    # Also allow if claim is already linked to an investigation assigned to this investigator
    linked = (
        InvestigationCaseClaim.query.join(Investigation)
        .filter(
            InvestigationCaseClaim.claim_id == claim.id,
            Investigation.assigned_investigator_id == user.id,
        )
        .first()
    )
    return linked is not None


def _serialize_correlation(c: EvidenceCorrelation) -> dict[str, Any]:
    return {
        "id": c.id,
        "investigation_id": c.investigation_id,
        "correlation_uid": c.correlation_uid,
        "correlation_type": c.correlation_type,
        "related_claim_ids": _parse_json(c.related_claim_ids_json, []),
        "related_investigation_ids": _parse_json(c.related_investigation_ids_json, []),
        "supporting_evidence": _parse_json(c.supporting_evidence_json, []),
        "detection_source": c.detection_source,
        "severity": c.severity,
        "explanation": c.explanation,
        "verification_status": c.verification_status,
        "verified_by_id": c.verified_by_id,
        "verified_at": c.verified_at.isoformat() if c.verified_at else None,
        "detected_at": c.detected_at.isoformat() if c.detected_at else None,
    }


def _serialize_case_risk(r: CaseRiskAssessment) -> dict[str, Any]:
    return {
        "id": r.id,
        "investigation_id": r.investigation_id,
        "assessment_version": r.assessment_version,
        "methodology_version": r.methodology_version,
        "overall_score": float(r.overall_score),
        "risk_category": r.risk_category,
        "contributing_claims": _parse_json(r.contributing_claims_json, []),
        "correlations_summary": _parse_json(r.correlations_summary_json, []),
        "repeated_indicators": _parse_json(r.repeated_indicators_json, []),
        "evidence_gaps": _parse_json(r.evidence_gaps_json, []),
        "mitigating_factors": _parse_json(r.mitigating_factors_json, []),
        "explanation": _parse_json(r.explanation_json, {}),
        "assessed_by_id": r.assessed_by_id,
        "assessed_at": r.assessed_at.isoformat() if r.assessed_at else None,
    }


def get_case_intelligence_overview(user: User, inv_id: int) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    claim_ids = _get_case_claim_ids(inv)
    claims = (
        HospitalizationClaim.query.options(
            selectinload(HospitalizationClaim.patient),
            selectinload(HospitalizationClaim.hospital),
            selectinload(HospitalizationClaim.policy),
            selectinload(HospitalizationClaim.provider_links).selectinload(
                ClaimProviderLink.provider
            ),
        )
        .filter(HospitalizationClaim.id.in_(claim_ids))
        .all()
    )
    link_map = {
        r.claim_id: r
        for r in InvestigationCaseClaim.query.filter_by(investigation_id=inv.id).all()
    }

    patients: dict[int, dict[str, Any]] = {}
    hospitals: dict[int, dict[str, Any]] = {}
    providers: dict[int, dict[str, Any]] = {}
    policies: dict[int, dict[str, Any]] = {}
    related_claims: list[dict[str, Any]] = []

    for c in claims:
        link = link_map.get(c.id)
        related_claims.append(
            {
                "claim_id": c.id,
                "claim_number": c.claim_number,
                "status": c.status,
                "total_billed_amount": float(c.total_billed_amount),
                "length_of_stay_days": c.length_of_stay_days,
                "primary_diagnosis_code": c.primary_diagnosis_code,
                "relationship_role": "primary"
                if c.id == inv.claim_id
                else (link.relationship_role if link else "related"),
                "link_reason": link.link_reason if link else "Primary investigation claim",
            }
        )
        if c.patient and c.patient.id not in patients:
            patients[c.patient.id] = {
                "id": c.patient.id,
                "external_patient_ref": c.patient.external_patient_ref,
                "age_band": c.patient.age_band,
                "region": c.patient.region,
            }
        if c.hospital and c.hospital.id not in hospitals:
            hospitals[c.hospital.id] = {
                "id": c.hospital.id,
                "hospital_code": c.hospital.hospital_code,
                "name": c.hospital.name,
                "city": c.hospital.city,
            }
        if c.policy and c.policy.id not in policies:
            policies[c.policy.id] = {
                "id": c.policy.id,
                "policy_number": c.policy.policy_number,
                "plan_type": c.policy.plan_type,
            }
        for pl in c.provider_links:
            if pl.provider and pl.provider.id not in providers:
                providers[pl.provider.id] = {
                    "id": pl.provider.id,
                    "provider_code": pl.provider.provider_code,
                    "full_name": pl.provider.full_name,
                    "specialty": pl.provider.specialty,
                }

    objectives = (
        CaseObjective.query.filter_by(investigation_id=inv.id)
        .order_by(CaseObjective.id.asc())
        .all()
    )
    correlations = (
        EvidenceCorrelation.query.filter_by(investigation_id=inv.id)
        .order_by(EvidenceCorrelation.detected_at.desc(), EvidenceCorrelation.id.desc())
        .all()
    )
    risk_history = (
        CaseRiskAssessment.query.filter_by(investigation_id=inv.id)
        .order_by(CaseRiskAssessment.assessment_version.desc())
        .all()
    )

    return {
        "investigation_id": inv.id,
        "status": inv.status,
        "priority": inv.priority,
        "primary_claim_id": inv.claim_id,
        "related_claims": related_claims,
        "entities": {
            "patients": list(patients.values()),
            "hospitals": list(hospitals.values()),
            "providers": list(providers.values()),
            "policies": list(policies.values()),
        },
        "objectives": [
            {
                "id": o.id,
                "title": o.title,
                "description": o.description,
                "status": o.status,
                "completed_at": o.completed_at.isoformat() if o.completed_at else None,
            }
            for o in objectives
        ],
        "correlations": [_serialize_correlation(c) for c in correlations],
        "latest_case_risk": _serialize_case_risk(risk_history[0]) if risk_history else None,
        "case_risk_history": [_serialize_case_risk(r) for r in risk_history],
    }


def link_claim_to_case(
    user: User,
    inv_id: int,
    *,
    claim_id: int,
    relationship_role: str = "related",
    link_reason: str | None = None,
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise InvestigationServiceError("Claim not found.", 404)
    if not _can_access_claim(user, claim):
        raise InvestigationServiceError(
            "You are not authorized to link this claim.", 403
        )
    if claim.id == inv.claim_id:
        raise InvestigationServiceError(
            "Claim is already the primary claim of this investigation.", 400
        )

    existing = InvestigationCaseClaim.query.filter_by(
        investigation_id=inv.id, claim_id=claim.id
    ).first()
    if existing is not None:
        raise InvestigationServiceError(
            "Claim is already linked to this investigation case.", 409
        )

    link = InvestigationCaseClaim(
        investigation_id=inv.id,
        claim_id=claim.id,
        relationship_role=(relationship_role or "related").strip()[:32],
        link_reason=(link_reason or "Linked for cross-claim case analysis").strip(),
        added_by_id=user.id,
    )
    db.session.add(link)
    db.session.add(
        InvestigationActivity(
            investigation_id=inv.id,
            actor_id=user.id,
            activity_type="case_claim_linked",
            description=f"Linked claim {claim.claim_number} ({link.relationship_role}) to case.",
        )
    )
    db.session.commit()

    record_audit_event(
        action="case.claim_linked",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation",
        resource_id=str(inv.id),
        details={"claim_id": claim.id, "claim_number": claim.claim_number},
    )
    return {
        "id": link.id,
        "investigation_id": inv.id,
        "claim_id": claim.id,
        "claim_number": claim.claim_number,
        "relationship_role": link.relationship_role,
        "link_reason": link.link_reason,
    }


def create_case_objective(
    user: User, inv_id: int, *, title: str, description: str | None = None
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    clean_title = (title or "").strip()
    if not clean_title:
        raise InvestigationServiceError("Objective title is required.", 400)
    obj = CaseObjective(
        investigation_id=inv.id,
        title=clean_title[:200],
        description=(description or "").strip() or None,
        status="pending",
        created_by_id=user.id,
    )
    db.session.add(obj)
    db.session.commit()
    return {
        "id": obj.id,
        "investigation_id": inv.id,
        "title": obj.title,
        "description": obj.description,
        "status": obj.status,
    }


def update_case_objective_status(
    user: User, inv_id: int, objective_id: int, *, status: str
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if status not in OBJECTIVE_STATUSES:
        raise InvestigationServiceError(
            f"Invalid objective status. Allowed: {', '.join(OBJECTIVE_STATUSES)}.",
            400,
        )
    obj = CaseObjective.query.filter_by(
        id=objective_id, investigation_id=inv.id
    ).first()
    if obj is None:
        raise InvestigationServiceError("Case objective not found.", 404)
    obj.status = status
    obj.completed_at = utc_now() if status == "completed" else None
    db.session.commit()
    return {
        "id": obj.id,
        "investigation_id": inv.id,
        "title": obj.title,
        "status": obj.status,
        "completed_at": obj.completed_at.isoformat() if obj.completed_at else None,
    }


def _upsert_correlation(
    *,
    inv_id: int,
    correlation_type: str,
    key_material: str,
    claim_ids: list[int],
    investigation_ids: list[int],
    supporting_evidence: list[dict[str, Any]],
    detection_source: str,
    severity: str,
    explanation: str,
) -> tuple[EvidenceCorrelation, bool]:
    digest = hashlib.sha256(
        f"{inv_id}:{correlation_type}:{key_material}".encode("utf-8")
    ).hexdigest()[:24]
    uid = f"CORR-{inv_id}-{digest}"
    existing = EvidenceCorrelation.query.filter_by(correlation_uid=uid).first()
    if existing is not None:
        return existing, False

    row = EvidenceCorrelation(
        investigation_id=inv_id,
        correlation_uid=uid,
        correlation_type=correlation_type,
        related_claim_ids_json=json.dumps(sorted(set(claim_ids))),
        related_investigation_ids_json=json.dumps(sorted(set(investigation_ids))),
        supporting_evidence_json=json.dumps(supporting_evidence),
        detection_source=detection_source,
        severity=severity,
        explanation=explanation,
        verification_status="unverified",
    )
    db.session.add(row)
    return row, True


def run_cross_claim_correlation(user: User, inv_id: int) -> dict[str, Any]:
    """Identify deduplicated cross-claim correlations across authorized claims."""
    inv = _get_authorized_investigation(user, inv_id)
    case_claim_ids = _get_case_claim_ids(inv)

    # Candidate pool: all claims for Admin, or claims authorized for this investigator
    all_claims = HospitalizationClaim.query.options(
        selectinload(HospitalizationClaim.provider_links).selectinload(
            ClaimProviderLink.provider
        ),
        selectinload(HospitalizationClaim.items),
    ).all()
    authorized_claims = [c for c in all_claims if _can_access_claim(user, c)]
    case_claims = [c for c in authorized_claims if c.id in case_claim_ids]
    peer_claims = authorized_claims

    created_count = 0
    correlations: list[EvidenceCorrelation] = []

    def _add(
        ctype: str,
        key: str,
        cids: list[int],
        ev: list[dict[str, Any]],
        source: str,
        sev: str,
        expl: str,
    ) -> None:
        nonlocal created_count
        inv_ids = [
            c.investigation.id
            for c in authorized_claims
            if c.id in cids and c.investigation is not None
        ]
        row, is_new = _upsert_correlation(
            inv_id=inv.id,
            correlation_type=ctype,
            key_material=key,
            claim_ids=cids,
            investigation_ids=inv_ids,
            supporting_evidence=ev,
            detection_source=source,
            severity=sev,
            explanation=expl,
        )
        if is_new:
            created_count += 1
        correlations.append(row)

    # 1. Shared providers
    provider_claims: dict[int, list[HospitalizationClaim]] = defaultdict(list)
    for c in peer_claims:
        for pl in c.provider_links:
            provider_claims[pl.provider_id].append(c)
    for cc in case_claims:
        for pl in cc.provider_links:
            group = provider_claims.get(pl.provider_id, [])
            if len(group) >= 2:
                cids = [g.id for g in group]
                _add(
                    "shared_provider",
                    f"prov:{pl.provider_id}:{sorted(cids)}",
                    cids,
                    [{"source_type": "provider", "record_id": pl.provider_id}],
                    "cross_claim_correlator",
                    "Medium" if len(cids) < 3 else "High",
                    (
                        f"Provider #{pl.provider_id} is linked across {len(cids)} authorized claims. "
                        "Shared provider attribution is an investigative lead, not proof of fraud."
                    ),
                )

    # 2. Shared hospital (contextual lead)
    hosp_claims: dict[int, list[HospitalizationClaim]] = defaultdict(list)
    for c in peer_claims:
        hosp_claims[c.hospital_id].append(c)
    for cc in case_claims:
        group = hosp_claims.get(cc.hospital_id, [])
        if len(group) >= 2:
            cids = [g.id for g in group]
            _add(
                "shared_hospital",
                f"hosp:{cc.hospital_id}:{sorted(cids)}",
                cids,
                [{"source_type": "hospital", "record_id": cc.hospital_id}],
                "cross_claim_correlator",
                "Low",
                (
                    f"Hospital #{cc.hospital_id} appears across {len(cids)} claims. "
                    "A shared facility alone is normal operational overlap, not evidence of fraud."
                ),
            )

    # 3. Shared patient or policy
    pat_claims: dict[int, list[HospitalizationClaim]] = defaultdict(list)
    pol_claims: dict[int, list[HospitalizationClaim]] = defaultdict(list)
    for c in peer_claims:
        pat_claims[c.patient_id].append(c)
        if c.policy_id:
            pol_claims[c.policy_id].append(c)
    for cc in case_claims:
        if len(pat_claims[cc.patient_id]) >= 2:
            cids = [g.id for g in pat_claims[cc.patient_id]]
            _add(
                "shared_patient_policy",
                f"pat:{cc.patient_id}:{sorted(cids)}",
                cids,
                [{"source_type": "patient", "record_id": cc.patient_id}],
                "cross_claim_correlator",
                "Medium",
                f"Patient ref #{cc.patient_id} has {len(cids)} hospitalization claims in authorized scope.",
            )
        if cc.policy_id and len(pol_claims[cc.policy_id]) >= 2:
            cids = [g.id for g in pol_claims[cc.policy_id]]
            _add(
                "shared_patient_policy",
                f"pol:{cc.policy_id}:{sorted(cids)}",
                cids,
                [{"source_type": "policy", "record_id": cc.policy_id}],
                "cross_claim_correlator",
                "Medium",
                f"Policy #{cc.policy_id} is billed across {len(cids)} claims.",
            )

    # 4. Repeated diagnosis / procedure & similar hospitalization & financial patterns
    for cc in case_claims:
        for peer in peer_claims:
            if peer.id == cc.id:
                continue
            pair = sorted([cc.id, peer.id])
            if cc.primary_diagnosis_code == peer.primary_diagnosis_code:
                _add(
                    "repeated_diagnosis_procedure",
                    f"diag:{cc.primary_diagnosis_code}:{pair}",
                    pair,
                    [
                        {"source_type": "claim", "record_id": cc.id, "diagnosis": cc.primary_diagnosis_code},
                        {"source_type": "claim", "record_id": peer.id, "diagnosis": peer.primary_diagnosis_code},
                    ],
                    "cross_claim_correlator",
                    "Medium",
                    f"Claims #{pair[0]} and #{pair[1]} share primary diagnosis {cc.primary_diagnosis_code}.",
                )
            if (
                cc.length_of_stay_days == peer.length_of_stay_days
                and cc.admission_type == peer.admission_type
            ):
                _add(
                    "similar_hospitalization",
                    f"los:{cc.length_of_stay_days}:{cc.admission_type}:{pair}",
                    pair,
                    [
                        {"source_type": "claim", "record_id": cc.id, "los": cc.length_of_stay_days},
                        {"source_type": "claim", "record_id": peer.id, "los": peer.length_of_stay_days},
                    ],
                    "cross_claim_correlator",
                    "Low",
                    (
                        f"Claims #{pair[0]} and #{pair[1]} have identical {cc.length_of_stay_days}-day "
                        f"{cc.admission_type} stay."
                    ),
                )
            b1 = float(cc.total_billed_amount)
            b2 = float(peer.total_billed_amount)
            if b1 > 0 and abs(b1 - b2) / max(b1, b2) <= 0.02:
                _add(
                    "financial_pattern",
                    f"bill:{pair}",
                    pair,
                    [
                        {"source_type": "claim", "record_id": cc.id, "billed": b1},
                        {"source_type": "claim", "record_id": peer.id, "billed": b2},
                    ],
                    "cross_claim_correlator",
                    "High" if b1 == b2 else "Medium",
                    f"Claims #{pair[0]} ({b1:.2f}) and #{pair[1]} ({b2:.2f}) show nearly identical billed totals.",
                )

    # 5. Document SHA-256 duplicate content across claims
    docs_by_sha: dict[str, list[ClaimDocument]] = defaultdict(list)
    auth_ids = {c.id for c in authorized_claims}
    for doc in ClaimDocument.query.filter(ClaimDocument.claim_id.in_(auth_ids)).all():
        if doc.file_sha256:
            docs_by_sha[doc.file_sha256].append(doc)
    for sha, dgroup in docs_by_sha.items():
        distinct_claims = sorted({d.claim_id for d in dgroup})
        if len(distinct_claims) >= 2 and any(cid in case_claim_ids for cid in distinct_claims):
            _add(
                "document_similarity",
                f"docsha:{sha}:{distinct_claims}",
                distinct_claims,
                [{"source_type": "document", "record_id": d.id, "claim_id": d.claim_id} for d in dgroup],
                "document_intelligence",
                "Critical",
                f"Identical document SHA-256 ({sha[:12]}...) uploaded across {len(distinct_claims)} claims.",
            )

    # 6. Graph network findings involving case claims
    latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    if latest_run:
        for gf in latest_run.findings:
            cids = _parse_json(gf.related_claim_ids_json, [])
            if any(cid in case_claim_ids for cid in cids):
                _add(
                    "graph_network_cluster",
                    f"graph:{gf.finding_uid}",
                    [cid for cid in cids if cid in auth_ids] or case_claim_ids,
                    [{"source_type": "graph_finding", "record_id": gf.id, "finding_uid": gf.finding_uid}],
                    "graph_engine",
                    gf.risk_category,
                    gf.explanation,
                )

    db.session.commit()
    if created_count > 0:
        record_audit_event(
            action="case.correlations_generated",
            actor_id=user.id,
            actor_role=user.role,
            resource_type="investigation",
            resource_id=str(inv.id),
            details={"created_count": created_count},
        )

    all_case_corrs = (
        EvidenceCorrelation.query.filter_by(investigation_id=inv.id)
        .order_by(EvidenceCorrelation.detected_at.desc(), EvidenceCorrelation.id.desc())
        .all()
    )
    return {
        "investigation_id": inv.id,
        "newly_detected_count": created_count,
        "items": [_serialize_correlation(c) for c in all_case_corrs],
    }


def verify_correlation(
    user: User, inv_id: int, correlation_id: int, *, verification_status: str
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if verification_status not in CORRELATION_VERIFICATION_STATUSES:
        raise InvestigationServiceError(
            f"Invalid verification_status. Allowed: {', '.join(CORRELATION_VERIFICATION_STATUSES)}.",
            400,
        )
    corr = EvidenceCorrelation.query.filter_by(
        id=correlation_id, investigation_id=inv.id
    ).first()
    if corr is None:
        raise InvestigationServiceError("Evidence correlation not found.", 404)
    corr.verification_status = verification_status
    corr.verified_by_id = user.id
    corr.verified_at = utc_now()
    db.session.commit()

    record_audit_event(
        action="case.correlation_reviewed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="evidence_correlation",
        resource_id=str(corr.id),
        details={"verification_status": verification_status},
    )
    return _serialize_correlation(corr)


def build_case_relationship_graph(
    user: User,
    inv_id: int,
    *,
    relationship_type: str | None = None,
    severity: str | None = None,
) -> dict[str, Any]:
    """Build Cytoscape-compatible graph of authorized case entities & evidence."""
    inv = _get_authorized_investigation(user, inv_id)
    claim_ids = _get_case_claim_ids(inv)
    claims = (
        HospitalizationClaim.query.options(
            selectinload(HospitalizationClaim.patient),
            selectinload(HospitalizationClaim.hospital),
            selectinload(HospitalizationClaim.policy),
            selectinload(HospitalizationClaim.provider_links).selectinload(
                ClaimProviderLink.provider
            ),
        )
        .filter(HospitalizationClaim.id.in_(claim_ids))
        .all()
    )

    nodes_map: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    def add_node(nid: str, label: str, entity_type: str, link_url: str | None = None) -> None:
        if nid not in nodes_map:
            nodes_map[nid] = {
                "data": {
                    "id": nid,
                    "label": label,
                    "entity_type": entity_type,
                    "link_url": link_url,
                }
            }

    def add_edge(src: str, tgt: str, rel: str, sev: str = "Informational") -> None:
        if relationship_type and rel != relationship_type:
            return
        if severity and sev != severity:
            return
        edges.append(
            {
                "data": {
                    "id": f"{src}->{tgt}:{rel}:{len(edges)}",
                    "source": src,
                    "target": tgt,
                    "label": rel,
                    "relationship_type": rel,
                    "severity": sev,
                }
            }
        )

    inv_nid = f"investigation:{inv.id}"
    add_node(inv_nid, f"Case #{inv.id}", "investigation", f"/investigations/{inv.id}")

    for c in claims:
        c_nid = f"claim:{c.id}"
        add_node(c_nid, c.claim_number, "claim", f"/claims/{c.id}")
        add_edge(inv_nid, c_nid, "case_claim", "Medium")

        if c.patient:
            p_nid = f"patient:{c.patient.id}"
            add_node(p_nid, c.patient.external_patient_ref, "patient")
            add_edge(c_nid, p_nid, "claim_patient")
        if c.hospital:
            h_nid = f"hospital:{c.hospital.id}"
            add_node(h_nid, c.hospital.name, "hospital")
            add_edge(c_nid, h_nid, "claim_hospital")
        if c.policy:
            pol_nid = f"policy:{c.policy.id}"
            add_node(pol_nid, c.policy.policy_number, "policy")
            add_edge(c_nid, pol_nid, "claim_policy")
        for pl in c.provider_links:
            if pl.provider:
                pr_nid = f"provider:{pl.provider.id}"
                add_node(pr_nid, pl.provider.full_name, "provider")
                add_edge(c_nid, pr_nid, "claim_provider")

        for doc in ClaimDocument.query.filter_by(claim_id=c.id).all():
            d_nid = f"document:{doc.id}"
            add_node(d_nid, doc.original_filename[:24], "document", f"/claims/{c.id}#document-intelligence")
            add_edge(c_nid, d_nid, "claim_document")

        latest_ra = (
            RiskAssessment.query.options(selectinload(RiskAssessment.signals))
            .filter_by(claim_id=c.id)
            .order_by(RiskAssessment.id.desc())
            .first()
        )
        if latest_ra:
            for sig in latest_ra.signals[:5]:
                s_nid = f"signal:{sig.id}"
                add_node(s_nid, sig.signal_code, "signal", f"/claims/{c.id}")
                add_edge(c_nid, s_nid, "detection_signal", sig.severity)

    for ev in inv.evidence_records:
        e_nid = f"evidence:{ev.id}"
        add_node(e_nid, ev.title[:24], "evidence", f"/investigations/{inv.id}")
        add_edge(inv_nid, e_nid, "case_evidence")

    for corr in EvidenceCorrelation.query.filter_by(investigation_id=inv.id).all():
        cids = [cid for cid in _parse_json(corr.related_claim_ids_json, []) if cid in claim_ids]
        if len(cids) >= 2:
            add_edge(
                f"claim:{cids[0]}",
                f"claim:{cids[1]}",
                corr.correlation_type,
                corr.severity,
            )

    return {
        "investigation_id": inv.id,
        "elements": {"nodes": list(nodes_map.values()), "edges": edges},
        "node_count": len(nodes_map),
        "edge_count": len(edges),
    }


def generate_case_risk_assessment(user: User, inv_id: int) -> dict[str, Any]:
    """Consolidate claim-level risk + cross-claim correlations into a versioned CaseRiskAssessment."""
    inv = _get_authorized_investigation(user, inv_id)
    claim_ids = _get_case_claim_ids(inv)
    claims = HospitalizationClaim.query.filter(HospitalizationClaim.id.in_(claim_ids)).all()

    contributing_claims: list[dict[str, Any]] = []
    claim_scores: list[float] = []
    evidence_gaps: list[str] = []
    mitigating_factors: list[dict[str, Any]] = []

    for c in claims:
        latest_unified = (
            UnifiedIntelligenceAssessment.query.filter_by(claim_id=c.id)
            .order_by(UnifiedIntelligenceAssessment.assessment_version.desc())
            .first()
        )
        if latest_unified:
            sc = float(latest_unified.overall_score)
            claim_scores.append(sc)
            contributing_claims.append(
                {
                    "claim_id": c.id,
                    "claim_number": c.claim_number,
                    "score": sc,
                    "risk_category": latest_unified.risk_category,
                    "source": f"unified_v{latest_unified.assessment_version}",
                }
            )
        else:
            latest_ra = (
                RiskAssessment.query.filter_by(claim_id=c.id)
                .order_by(RiskAssessment.id.desc())
                .first()
            )
            if latest_ra:
                sc = float(latest_ra.overall_score)
                claim_scores.append(sc)
                contributing_claims.append(
                    {
                        "claim_id": c.id,
                        "claim_number": c.claim_number,
                        "score": sc,
                        "risk_category": latest_ra.risk_category,
                        "source": f"risk_assessment#{latest_ra.id}",
                    }
                )
            else:
                evidence_gaps.append(
                    f"Claim {c.claim_number} has no unified or rule/ML risk assessment."
                )

    correlations = EvidenceCorrelation.query.filter_by(investigation_id=inv.id).all()
    active_corrs = [c for c in correlations if c.verification_status != "dismissed"]
    dismissed_corrs = [c for c in correlations if c.verification_status == "dismissed"]

    for dc in dismissed_corrs:
        mitigating_factors.append(
            {
                "source_type": "evidence_correlation",
                "record_id": dc.id,
                "summary": f"Correlation {dc.correlation_uid} ({dc.correlation_type}) dismissed by investigator.",
            }
        )

    verified_ev = [e for e in inv.evidence_records if e.status == "verified"]
    if verified_ev:
        mitigating_factors.append(
            {
                "source_type": "evidence_record",
                "record_id": verified_ev[0].id,
                "summary": f"{len(verified_ev)} verified evidence record(s) logged in case.",
            }
        )

    # Deduplicated correlation boost (max +20, avoiding double-counting same correlation_type)
    seen_types: set[str] = set()
    corr_boost = 0.0
    correlations_summary: list[dict[str, Any]] = []
    repeated_indicators: list[dict[str, Any]] = []
    for c in sorted(active_corrs, key=lambda x: SEVERITY_RANK.get(x.severity, 0), reverse=True):
        correlations_summary.append(_serialize_correlation(c))
        if c.correlation_type not in seen_types:
            seen_types.add(c.correlation_type)
            corr_boost += {"Critical": 10.0, "High": 7.0, "Medium": 4.0, "Low": 1.5}.get(
                c.severity, 2.0
            )
            repeated_indicators.append(
                {
                    "indicator_type": c.correlation_type,
                    "severity": c.severity,
                    "correlation_uid": c.correlation_uid,
                }
            )
    corr_boost = min(20.0, corr_boost)

    base_score = (
        max(claim_scores) * 0.65 + (sum(claim_scores) / len(claim_scores)) * 0.35
        if claim_scores
        else 0.0
    )
    overall_score = round(min(100.0, base_score + corr_boost), 2)
    if overall_score >= 75.0:
        risk_category = "Critical"
    elif overall_score >= 50.0:
        risk_category = "High"
    elif overall_score >= 25.0:
        risk_category = "Medium"
    else:
        risk_category = "Low"

    if not correlations:
        evidence_gaps.append("Cross-claim correlation engine has not been run for this case.")

    explanation = {
        "verified_facts": [
            {
                "statement": (
                    f"Case #{inv.id} encompasses {len(claims)} claim(s) and {len(active_corrs)} "
                    f"active cross-claim correlation(s), scoring {overall_score:.2f}/100 ({risk_category})."
                ),
                "citations": [{"source_type": "investigation", "record_id": inv.id}],
            }
        ],
        "ai_generated_hypotheses": [
            {
                "hypothesis": (
                    "Cross-claim correlations and claim-level signals suggest potential recurring "
                    "patterns requiring investigator verification."
                ),
                "uncertainty": "Analytical correlations are investigative leads, not confirmed fraud.",
            }
        ],
        "recommendations": [
            {
                "action": "Verify unreviewed cross-claim correlations and resolve documented evidence gaps.",
                "addresses": "Case-level evidence completeness",
            }
        ],
    }

    max_ver = (
        db.session.query(func.max(CaseRiskAssessment.assessment_version))
        .filter_by(investigation_id=inv.id)
        .scalar()
        or 0
    )
    row = CaseRiskAssessment(
        investigation_id=inv.id,
        assessment_version=int(max_ver) + 1,
        methodology_version=CASE_METHODOLOGY_VERSION,
        overall_score=Decimal(str(overall_score)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        risk_category=risk_category,
        contributing_claims_json=json.dumps(contributing_claims),
        correlations_summary_json=json.dumps(correlations_summary),
        repeated_indicators_json=json.dumps(repeated_indicators),
        evidence_gaps_json=json.dumps(evidence_gaps),
        mitigating_factors_json=json.dumps(mitigating_factors),
        explanation_json=json.dumps(explanation),
        assessed_by_id=user.id,
    )
    db.session.add(row)
    db.session.commit()

    record_audit_event(
        action="case.risk_assessed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation",
        resource_id=str(inv.id),
        details={"assessment_version": row.assessment_version, "overall_score": overall_score},
    )
    return _serialize_case_risk(row)


def generate_case_ai_summary(user: User, inv_id: int, *, question: str | None = None) -> dict[str, Any]:
    """Generate a strictly grounded case intelligence summary reusing GeminiProvider & safety gates."""
    inv = _get_authorized_investigation(user, inv_id)
    cleaned_q = sanitize_user_question(question or "Summarize this investigation case, cross-claim correlations, and next verification steps.")
    if detect_prompt_injection(cleaned_q):
        raise InvestigationServiceError(
            "Input rejected by AI safety guardrails (prompt-injection pattern detected).", 400
        )

    overview = get_case_intelligence_overview(user, inv_id)
    grounded_payload = json.dumps(
        {
            "investigation_id": inv.id,
            "status": inv.status,
            "priority": inv.priority,
            "related_claims": overview["related_claims"],
            "correlations": overview["correlations"][:10],
            "objectives": overview["objectives"],
            "latest_case_risk": overview["latest_case_risk"],
        }
    )

    deterministic = {
        "source": "deterministic",
        "verified_facts": [
            {
                "statement": f"Investigation #{inv.id} ({inv.status}, {inv.priority}) covers {len(overview['related_claims'])} claim(s) and {len(overview['correlations'])} correlation(s).",
                "citations": [{"source_type": "investigation", "record_id": inv.id}],
            }
        ],
        "ai_generated_hypotheses": [
            {
                "hypothesis": "Cross-claim links and entity overlaps may indicate coordinated patterns if corroborated by billing/document records.",
                "uncertainty": "Correlations alone do not prove fraud; human verification is required.",
            }
        ],
        "recommendations": [
            {
                "action": "Review unverified correlations and complete open case objectives.",
                "addresses": "Case verification",
            }
        ],
        "suggested_questions": [
            "Which cross-claim correlations have High or Critical severity?",
            "What evidence gaps remain before closing this investigation?",
            "Summarize the timeline of linked claims and findings.",
        ],
    }

    provider = GeminiProvider()
    if provider.is_configured():
        try:
            ai_resp = provider.generate_copilot_response(
                claim_evidence_json=grounded_payload,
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
                "suggested_questions": deterministic["suggested_questions"],
            }
        except AIProviderError:
            pass

    return deterministic


def build_case_report(user: User, inv_id: int) -> dict[str, Any]:
    overview = get_case_intelligence_overview(user, inv_id)
    inv = _get_authorized_investigation(user, inv_id)

    columns = ["Section", "Reference", "Status / Severity", "Summary"]
    rows: list[list[Any]] = []
    for c in overview["related_claims"]:
        rows.append(["Related Claim", c["claim_number"], c["status"], f"Billed {c['total_billed_amount']:.2f} ({c['relationship_role']})"])
    for corr in overview["correlations"]:
        rows.append(["Cross-Claim Correlation", corr["correlation_uid"], f"{corr['severity']} / {corr['verification_status']}", corr["explanation"]])
    for ev in inv.evidence_records:
        rows.append(["Evidence", f"EV-{ev.id}", ev.status, ev.title])
    for f in inv.findings:
        rows.append(["Finding", f"FND-{f.id}", f"{f.severity} / {f.status}", f.title])
    for act in inv.activities:
        rows.append(["Timeline", act.activity_type, act.created_at.isoformat() if act.created_at else "", act.description])

    return {
        "title": f"TruClaim Case Intelligence Report — Investigation #{inv.id}",
        "category": "case_intelligence",
        "generated_at": utc_now().isoformat(),
        "generated_by": user.email,
        "integrity_notice": "Advisory investigative report. Investigators retain full responsibility for conclusions.",
        "overview": overview,
        "columns": columns,
        "rows": rows,
    }


def export_case_report(user: User, inv_id: int, fmt: str) -> tuple[bytes, str, str]:
    clean_fmt = fmt.lower().strip()
    if clean_fmt not in ("pdf", "csv", "xlsx"):
        raise InvestigationServiceError("Format must be pdf, csv, or xlsx.", 400)
    report_data = build_case_report(user, inv_id)
    if clean_fmt == "csv":
        content = export_report_csv(report_data)
        mime = "text/csv; charset=utf-8"
    elif clean_fmt == "xlsx":
        content = export_report_xlsx(report_data)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = export_report_pdf(report_data)
        mime = "application/pdf"

    record_audit_event(
        action="case.report_exported",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation",
        resource_id=str(inv_id),
        details={"format": clean_fmt},
    )
    filename = sanitize_download_filename(f"truclaim_case_{inv_id}_report", clean_fmt)
    return content, mime, filename
