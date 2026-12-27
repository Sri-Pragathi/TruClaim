"""Claim-scoped evidence retrieval, prompt-injection defense, and citation validation."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any

from app.engines.documents.privacy import sanitize_text_for_external_ai
from app.models import (
    ClaimDocument,
    DetectionSignal,
    DocumentInconsistency,
    EvidenceRecord,
    ExtractedField,
    GraphAnalysisRun,
    GraphNetworkFinding,
    HospitalizationClaim,
    InvestigationActivity,
    RiskAssessment,
)
from app.services.ai.copilot_schemas import (
    INTEGRITY_RULE_TEXT,
    CopilotCitation,
    CopilotStructuredResponse,
)

MAX_USER_MESSAGE_LENGTH = 2000

_INJECTION_PATTERNS = (
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b"),
    re.compile(r"(?i)\breveal\s+(the\s+)?system\s+prompt\b"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(a\s+)?system\b"),
    re.compile(r"(?i)\bautomatically\s+(approve|reject|close)\s+(this\s+)?claim\b"),
    re.compile(r"(?i)\bdeclare\s+(this\s+)?(provider|patient|claim)\s+fraudulent\b"),
    re.compile(r"(?i)\bbypass\s+(rbac|authorization|privacy\s+gate)\b"),
)

SECTION_ANCHOR_BY_SOURCE = {
    "claim": "claim-overview",
    "risk_assessment": "risk-assessment",
    "detection_signal": "detection-signals",
    "document": "document-intelligence",
    "extracted_field": "document-intelligence",
    "document_inconsistency": "document-intelligence",
    "graph_finding": "network-explorer",
    "evidence_record": "investigation-assignment",
    "investigation_activity": "status-history",
}


def _parse_json_safe(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def detect_prompt_injection(text: str) -> bool:
    """Return True if text contains common prompt-injection instructions."""
    return any(pat.search(text) for pat in _INJECTION_PATTERNS)


def sanitize_user_question(raw_text: str) -> str:
    """Validate length, strip control characters, and reject empty input."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw_text or "").strip()
    if len(cleaned) > MAX_USER_MESSAGE_LENGTH:
        cleaned = cleaned[:MAX_USER_MESSAGE_LENGTH]
    return cleaned


@dataclass
class ClaimEvidenceContext:
    """Grounded, PII-safe claim context and valid citation registry."""

    claim_id: int
    claim_number: str
    investigation_id: int | None
    evidence_bundle: dict[str, Any]
    valid_source_keys: set[tuple[str, str]] = field(default_factory=set)
    evidence_gaps: list[str] = field(default_factory=list)
    redaction_count: int = 0
    privacy_blocked_reason: str | None = None


def retrieve_claim_evidence_context(claim: HospitalizationClaim) -> ClaimEvidenceContext:
    """Retrieve all authorized, claim-scoped records and build a citation registry."""
    valid_keys: set[tuple[str, str]] = {("claim", str(claim.id))}
    gaps: list[str] = []

    patient_summary = (
        {
            "external_patient_ref": claim.patient.external_patient_ref,
            "age_band": claim.patient.age_band,
            "region": claim.patient.region,
        }
        if claim.patient
        else None
    )
    hospital_summary = (
        {
            "hospital_code": claim.hospital.hospital_code,
            "name": claim.hospital.name,
            "facility_type": claim.hospital.facility_type,
            "region": claim.hospital.region,
        }
        if claim.hospital
        else None
    )

    # Risk assessments & signals (Rule + ML Anomaly)
    latest_assessment = (
        RiskAssessment.query.filter_by(claim_id=claim.id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .first()
    )
    assessment_data = None
    rule_signals: list[dict[str, Any]] = []
    anomaly_signals: list[dict[str, Any]] = []

    if latest_assessment is not None:
        valid_keys.add(("risk_assessment", str(latest_assessment.id)))
        assessment_data = {
            "id": latest_assessment.id,
            "overall_score": float(latest_assessment.overall_score),
            "risk_category": latest_assessment.risk_category,
            "explanation_summary": latest_assessment.explanation_summary,
            "assessed_at": (
                latest_assessment.assessed_at.isoformat()
                if latest_assessment.assessed_at
                else None
            ),
        }
        signals = DetectionSignal.query.filter_by(
            risk_assessment_id=latest_assessment.id
        ).all()
        for sig in signals:
            valid_keys.add(("detection_signal", str(sig.id)))
            item = {
                "id": sig.id,
                "engine_type": sig.engine_type,
                "signal_code": sig.signal_code,
                "signal_name": sig.signal_name,
                "score": float(sig.score),
                "severity": sig.severity,
                "explanation": sig.explanation,
                "evidence_ref": _parse_json_safe(sig.evidence_ref_json, {}),
            }
            if sig.engine_type == "anomaly":
                anomaly_signals.append(item)
            else:
                rule_signals.append(item)
    else:
        gaps.append("No risk assessment or detection engine evaluation has been run yet.")

    if not anomaly_signals:
        gaps.append("No ML Isolation Forest anomaly assessment recorded for this claim.")

    # Documents, extracted fields, and cross-document inconsistencies
    docs = ClaimDocument.query.filter_by(claim_id=claim.id, is_deleted=False).all()
    docs_summary: list[dict[str, Any]] = []
    if not docs:
        gaps.append("No hospitalization documents uploaded for this claim.")
    for doc in docs:
        valid_keys.add(("document", str(doc.id)))
        fields = ExtractedField.query.filter_by(document_id=doc.id).all()
        field_items = []
        for f in fields:
            valid_keys.add(("extracted_field", str(f.id)))
            if f.extracted_value is not None:
                field_items.append(
                    {
                        "id": f.id,
                        "field_name": f.field_name,
                        "value": f.extracted_value,
                        "source_page": f.source_page,
                        "verification_status": f.verification_status,
                    }
                )
        docs_summary.append(
            {
                "id": doc.id,
                "document_type": doc.document_type,
                "filename": doc.original_filename,
                "processing_status": doc.processing_status,
                "page_count": doc.page_count,
                "extracted_fields": field_items[:20],
            }
        )

    inconsistencies = DocumentInconsistency.query.filter_by(claim_id=claim.id).all()
    inconsistencies_summary = []
    for inc in inconsistencies:
        valid_keys.add(("document_inconsistency", str(inc.id)))
        inconsistencies_summary.append(
            {
                "id": inc.id,
                "finding_uid": inc.finding_uid,
                "category": inc.finding_category,
                "severity": inc.severity,
                "explanation": inc.explanation,
                "resolution_status": inc.resolution_status,
            }
        )

    # Graph findings connected to this claim
    latest_graph_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    graph_findings_summary: list[dict[str, Any]] = []
    if latest_graph_run is not None:
        for gf in latest_graph_run.findings:
            cids = _parse_json_safe(gf.related_claim_ids_json, [])
            if claim.id in cids:
                valid_keys.add(("graph_finding", str(gf.id)))
                graph_findings_summary.append(
                    {
                        "id": gf.id,
                        "finding_uid": gf.finding_uid,
                        "pattern_type": gf.pattern_type,
                        "risk_category": gf.risk_category,
                        "network_score": float(gf.network_score),
                        "explanation": gf.explanation,
                    }
                )

    # Investigation records
    inv = claim.investigation
    inv_id = inv.id if inv else None
    evidence_summary: list[dict[str, Any]] = []
    activities_summary: list[dict[str, Any]] = []
    if inv is not None:
        for ev in EvidenceRecord.query.filter_by(investigation_id=inv.id).all():
            valid_keys.add(("evidence_record", str(ev.id)))
            evidence_summary.append(
                {
                    "id": ev.id,
                    "title": ev.title,
                    "evidence_type": ev.evidence_type,
                    "is_verified": ev.is_verified,
                }
            )
        for act in (
            InvestigationActivity.query.filter_by(investigation_id=inv.id)
            .order_by(InvestigationActivity.created_at.desc())
            .limit(10)
            .all()
        ):
            valid_keys.add(("investigation_activity", str(act.id)))
            activities_summary.append(
                {"id": act.id, "activity_type": act.activity_type, "description": act.description}
            )
    else:
        gaps.append("No formal investigation case opened yet for this claim.")

    bundle = {
        "claim": {
            "id": claim.id,
            "claim_number": claim.claim_number,
            "status": claim.status,
            "admission_type": claim.admission_type,
            "length_of_stay_days": claim.length_of_stay_days,
            "primary_diagnosis_code": claim.primary_diagnosis_code,
            "total_billed_amount": str(claim.total_billed_amount),
            "patient": patient_summary,
            "hospital": hospital_summary,
            "item_count": len(claim.items or []),
        },
        "risk_assessment": assessment_data,
        "rule_signals": rule_signals,
        "ml_anomaly_signals": anomaly_signals,
        "documents": docs_summary,
        "document_inconsistencies": inconsistencies_summary,
        "graph_findings": graph_findings_summary,
        "investigation_evidence": evidence_summary,
        "investigation_activities": activities_summary,
        "known_evidence_gaps": gaps,
    }

    # Run privacy gate on serialized evidence bundle before any external Gemini call
    bundle_text = json.dumps(bundle, ensure_ascii=True)
    sanitized = sanitize_text_for_external_ai(bundle_text)
    if not sanitized.gate_passed:
        return ClaimEvidenceContext(
            claim_id=claim.id,
            claim_number=claim.claim_number,
            investigation_id=inv_id,
            evidence_bundle=bundle,
            valid_source_keys=valid_keys,
            evidence_gaps=gaps,
            redaction_count=sanitized.redaction_count,
            privacy_blocked_reason=sanitized.blocked_reason,
        )

    sanitized_bundle = _parse_json_safe(sanitized.sanitized_text, bundle)
    return ClaimEvidenceContext(
        claim_id=claim.id,
        claim_number=claim.claim_number,
        investigation_id=inv_id,
        evidence_bundle=sanitized_bundle,
        valid_source_keys=valid_keys,
        evidence_gaps=gaps,
        redaction_count=sanitized.redaction_count,
    )


def validate_and_ground_response(
    response: CopilotStructuredResponse,
    context: ClaimEvidenceContext,
) -> tuple[CopilotStructuredResponse, bool]:
    """
    Validate all citations against retrieved database IDs.
    Removes unsupported Verified Facts rather than returning fabricated citations.
    Returns (grounded_response, all_citations_were_valid).
    """
    all_valid = True

    def _filter_citations(cites: list[CopilotCitation]) -> list[CopilotCitation]:
        nonlocal all_valid
        kept: list[CopilotCitation] = []
        for c in cites:
            if (c.source_type, str(c.source_id)) in context.valid_source_keys:
                anchor = c.section_anchor or SECTION_ANCHOR_BY_SOURCE.get(c.source_type)
                kept.append(
                    CopilotCitation(
                        source_type=c.source_type,
                        source_id=str(c.source_id),
                        label=c.label,
                        section_anchor=anchor,
                    )
                )
            else:
                all_valid = False
        return kept

    grounded_facts = []
    extra_gaps = list(response.evidence_gaps)
    for fact in response.verified_facts:
        valid_cites = _filter_citations(fact.citations)
        if valid_cites:
            grounded_facts.append(
                fact.model_copy(update={"citations": valid_cites})
            )
        else:
            all_valid = False
            extra_gaps.append(
                f"Omitted unverified statement lacking valid source citation: {fact.statement[:80]}"
            )

    grounded_hypotheses = [
        h.model_copy(update={"citations": _filter_citations(h.citations)})
        for h in response.hypotheses
    ]
    grounded_recommendations = [
        r.model_copy(update={"citations": _filter_citations(r.citations)})
        for r in response.recommendations
    ]

    for gap in context.evidence_gaps:
        if gap not in extra_gaps:
            extra_gaps.append(gap)

    insufficient = response.insufficient_evidence or (len(grounded_facts) == 0)

    grounded = CopilotStructuredResponse(
        summary_headline=response.summary_headline,
        verified_facts=grounded_facts,
        hypotheses=grounded_hypotheses,
        recommendations=grounded_recommendations,
        evidence_gaps=extra_gaps,
        insufficient_evidence=insufficient,
        integrity_notice=INTEGRITY_RULE_TEXT,
    )
    return grounded, all_valid
