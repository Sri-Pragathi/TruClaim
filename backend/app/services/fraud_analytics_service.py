"""SQL-aggregated Unified Fraud Intelligence Analytics Service (Phase 16)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func

from app.extensions import db
from app.models import (
    ClaimDocument,
    ClaimProviderLink,
    DetectionSignal,
    DocumentInconsistency,
    EvidenceRecord,
    ExtractedField,
    GraphAnalysisRun,
    GraphNetworkFinding,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    Investigation,
    InvestigationActivity,
    InvestigationFinding,
    RiskAssessment,
    User,
)
from app.models.base import RISK_CATEGORIES, utc_now

ANALYTICS_RANGES = ("7d", "30d", "90d", "12m", "custom", "all")
HIGH_VALUE_THRESHOLD = Decimal("25000.00")

INTEGRITY_DISCLAIMER = (
    "Analytics distinguish statistical anomalies, detection signals, and investigative "
    "leads from investigator-reviewed findings. CMS DE-SynPUF contains no verified fraud "
    "labels; no metric represents confirmed fraud probability."
)


class AnalyticsServiceError(Exception):
    """Domain error for analytics validation and authorization."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class AnalyticsWindow:
    range_key: str
    start_dt: datetime | None
    end_dt: datetime
    prev_start_dt: datetime | None
    prev_end_dt: datetime | None


def parse_analytics_window(
    range_key: str = "30d",
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> AnalyticsWindow:
    key = (range_key or "30d").strip().lower()
    if key not in ANALYTICS_RANGES:
        raise AnalyticsServiceError(
            f"Invalid range '{range_key}'. Expected: {', '.join(ANALYTICS_RANGES)}.", 400
        )

    now = utc_now()
    if key == "all":
        return AnalyticsWindow("all", None, now, None, None)

    if key == "custom":
        if not start_date or not end_date:
            raise AnalyticsServiceError(
                "start_date and end_date are required when range='custom'.", 400
            )
        try:
            s_dt = datetime.fromisoformat(start_date.strip().replace("Z", "+00:00"))
            e_dt = datetime.fromisoformat(end_date.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise AnalyticsServiceError("Invalid ISO date in start_date/end_date.", 400) from exc
        if s_dt.tzinfo is None:
            s_dt = s_dt.replace(tzinfo=timezone.utc)
        if e_dt.tzinfo is None:
            e_dt = e_dt.replace(tzinfo=timezone.utc)
        if e_dt.hour == 0 and e_dt.minute == 0 and len(end_date.strip()) <= 10:
            e_dt = e_dt.replace(hour=23, minute=59, second=59)
        if s_dt > e_dt:
            raise AnalyticsServiceError("start_date cannot be after end_date.", 400)
        span = e_dt - s_dt
        return AnalyticsWindow("custom", s_dt, e_dt, s_dt - span, s_dt)

    days_map = {"7d": 7, "30d": 30, "90d": 90, "12m": 365}
    days = days_map[key]
    s_dt = now - timedelta(days=days)
    prev_s = s_dt - timedelta(days=days)
    return AnalyticsWindow(key, s_dt, now, prev_s, s_dt)


def _latest_assessment_subquery():
    """Subquery returning latest RiskAssessment.id per unique claim_id (prevents double counting)."""
    return (
        db.session.query(
            RiskAssessment.claim_id.label("claim_id"),
            func.max(RiskAssessment.id).label("latest_id"),
        )
        .group_by(RiskAssessment.claim_id)
        .subquery()
    )


def get_executive_analytics(
    *,
    window: AnalyticsWindow,
    risk_category: str | None = None,
    hospital_id: int | None = None,
    engine_type: str | None = None,
) -> dict[str, Any]:
    """Return SQL-aggregated executive fraud intelligence for Admins."""
    claims_q = db.session.query(HospitalizationClaim)
    if window.start_dt is not None:
        claims_q = claims_q.filter(
            HospitalizationClaim.created_at >= window.start_dt,
            HospitalizationClaim.created_at <= window.end_dt,
        )
    if hospital_id is not None:
        claims_q = claims_q.filter(HospitalizationClaim.hospital_id == hospital_id)

    total_claims = claims_q.with_entities(func.count(HospitalizationClaim.id)).scalar() or 0
    total_billed = (
        claims_q.with_entities(
            func.coalesce(func.sum(HospitalizationClaim.total_billed_amount), 0)
        ).scalar()
        or 0
    )

    prev_claims = 0
    if window.prev_start_dt is not None and window.prev_end_dt is not None:
        prev_q = db.session.query(func.count(HospitalizationClaim.id)).filter(
            HospitalizationClaim.created_at >= window.prev_start_dt,
            HospitalizationClaim.created_at < window.prev_end_dt,
        )
        if hospital_id is not None:
            prev_q = prev_q.filter(HospitalizationClaim.hospital_id == hospital_id)
        prev_claims = prev_q.scalar() or 0

    delta_pct = (
        round(((total_claims - prev_claims) / prev_claims) * 100.0, 2)
        if prev_claims > 0
        else None
    )

    # Deduplicated latest risk category per claim
    latest_sub = _latest_assessment_subquery()
    risk_q = (
        db.session.query(
            RiskAssessment.risk_category,
            func.count(RiskAssessment.id),
        )
        .join(latest_sub, RiskAssessment.id == latest_sub.c.latest_id)
        .join(HospitalizationClaim, HospitalizationClaim.id == RiskAssessment.claim_id)
    )
    if window.start_dt is not None:
        risk_q = risk_q.filter(
            HospitalizationClaim.created_at >= window.start_dt,
            HospitalizationClaim.created_at <= window.end_dt,
        )
    if hospital_id is not None:
        risk_q = risk_q.filter(HospitalizationClaim.hospital_id == hospital_id)
    if risk_category and risk_category in RISK_CATEGORIES:
        risk_q = risk_q.filter(RiskAssessment.risk_category == risk_category)

    risk_breakdown = {cat: 0 for cat in RISK_CATEGORIES}
    for cat, cnt in risk_q.group_by(RiskAssessment.risk_category).all():
        if cat in risk_breakdown:
            risk_breakdown[cat] = int(cnt)

    high_critical = risk_breakdown["High"] + risk_breakdown["Critical"]

    # Detection signals by engine (event counts, deduplicated to latest assessment per claim)
    sig_q = (
        db.session.query(
            DetectionSignal.engine_type,
            func.count(DetectionSignal.id),
        )
        .join(RiskAssessment, DetectionSignal.risk_assessment_id == RiskAssessment.id)
        .join(latest_sub, RiskAssessment.id == latest_sub.c.latest_id)
    )
    if engine_type:
        sig_q = sig_q.filter(DetectionSignal.engine_type == engine_type)

    signals_by_engine = {"rule": 0, "ml": 0, "anomaly": 0, "graph": 0}
    for eng, cnt in sig_q.group_by(DetectionSignal.engine_type).all():
        if eng in signals_by_engine:
            signals_by_engine[eng] = int(cnt)

    # Monthly / daily claim trends (honest SQL buckets only, no fabricated zeros)
    bucket_fmt = "%Y-%m-%d" if window.range_key in ("7d", "30d") else "%Y-%m"
    trend_rows = (
        claims_q.with_entities(
            func.strftime(bucket_fmt, HospitalizationClaim.created_at).label("period"),
            func.count(HospitalizationClaim.id).label("claim_count"),
            func.coalesce(func.sum(HospitalizationClaim.total_billed_amount), 0).label("billed"),
        )
        .group_by("period")
        .order_by("period")
        .all()
    )
    claim_trends = [
        {
            "period": row.period,
            "claim_count": int(row.claim_count),
            "billed_amount": float(row.billed),
        }
        for row in trend_rows
        if row.period is not None
    ]

    # Investigation Intelligence
    inv_total = db.session.query(func.count(Investigation.id)).scalar() or 0
    inv_status_rows = (
        db.session.query(Investigation.status, func.count(Investigation.id))
        .group_by(Investigation.status)
        .all()
    )
    inv_status_dist = {st: int(cnt) for st, cnt in inv_status_rows}
    completed_or_closed = inv_status_dist.get("completed", 0) + inv_status_dist.get("closed", 0)
    completion_rate = round((completed_or_closed / inv_total) * 100.0, 2) if inv_total > 0 else 0.0
    now = utc_now()
    overdue_inv = (
        db.session.query(func.count(Investigation.id))
        .filter(
            Investigation.due_date.isnot(None),
            Investigation.due_date < now,
            Investigation.status.notin_(("completed", "closed")),
        )
        .scalar()
        or 0
    )

    ev_status_rows = (
        db.session.query(EvidenceRecord.evidence_status, func.count(EvidenceRecord.id))
        .group_by(EvidenceRecord.evidence_status)
        .all()
    )
    finding_status_rows = (
        db.session.query(InvestigationFinding.finding_status, func.count(InvestigationFinding.id))
        .group_by(InvestigationFinding.finding_status)
        .all()
    )

    # Document Intelligence
    doc_status_rows = (
        db.session.query(ClaimDocument.processing_status, func.count(ClaimDocument.id))
        .filter(ClaimDocument.is_deleted.is_(False))
        .group_by(ClaimDocument.processing_status)
        .all()
    )
    doc_type_rows = (
        db.session.query(ClaimDocument.document_type, func.count(ClaimDocument.id))
        .filter(ClaimDocument.is_deleted.is_(False))
        .group_by(ClaimDocument.document_type)
        .all()
    )
    pending_field_reviews = (
        db.session.query(func.count(ExtractedField.id))
        .filter(ExtractedField.verification_status == "pending")
        .scalar()
        or 0
    )
    inc_cat_rows = (
        db.session.query(DocumentInconsistency.finding_category, func.count(DocumentInconsistency.id))
        .group_by(DocumentInconsistency.finding_category)
        .all()
    )

    # Network Intelligence (reuses latest persisted GraphAnalysisRun, no expensive recompute)
    latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    network_summary = {
        "has_run": latest_run is not None,
        "run_key": latest_run.run_key if latest_run else None,
        "node_count": latest_run.node_count if latest_run else 0,
        "edge_count": latest_run.edge_count if latest_run else 0,
        "component_count": latest_run.component_count if latest_run else 0,
        "finding_count": latest_run.finding_count if latest_run else 0,
        "severity_breakdown": (
            {
                sev: int(cnt)
                for sev, cnt in db.session.query(
                    GraphNetworkFinding.risk_category, func.count(GraphNetworkFinding.id)
                )
                .filter(GraphNetworkFinding.analysis_run_id == latest_run.id)
                .group_by(GraphNetworkFinding.risk_category)
                .all()
            }
            if latest_run
            else {}
        ),
    }

    # Hospital patterns
    hosp_rows = (
        db.session.query(
            Hospital.id,
            Hospital.name,
            func.count(HospitalizationClaim.id).label("claim_count"),
            func.coalesce(func.sum(HospitalizationClaim.total_billed_amount), 0).label("total_billed"),
            func.coalesce(func.avg(HospitalizationClaim.total_billed_amount), 0).label("avg_billed"),
        )
        .join(HospitalizationClaim, HospitalizationClaim.hospital_id == Hospital.id)
        .group_by(Hospital.id, Hospital.name)
        .order_by(func.count(HospitalizationClaim.id).desc())
        .limit(10)
        .all()
    )

    return {
        "window": {
            "range": window.range_key,
            "start": window.start_dt.isoformat() if window.start_dt else None,
            "end": window.end_dt.isoformat(),
        },
        "kpis": {
            "total_claims_processed": int(total_claims),
            "previous_period_claims": int(prev_claims),
            "claims_delta_pct": delta_pct,
            "total_billed_amount": float(total_billed),
            "claims_under_investigation": int(inv_total - completed_or_closed),
            "high_critical_risk_claims": int(high_critical),
            "investigation_completion_rate": completion_rate,
            "overdue_investigations": int(overdue_inv),
            "pending_document_fields": int(pending_field_reviews),
        },
        "risk_intelligence": {
            "category_breakdown": risk_breakdown,
            "signals_by_engine": signals_by_engine,
            "claim_trends": claim_trends,
        },
        "investigation_intelligence": {
            "total_investigations": int(inv_total),
            "status_distribution": inv_status_dist,
            "completion_rate": completion_rate,
            "overdue_count": int(overdue_inv),
            "evidence_status_distribution": {st: int(cnt) for st, cnt in ev_status_rows},
            "finding_status_distribution": {st: int(cnt) for st, cnt in finding_status_rows},
        },
        "document_intelligence": {
            "processing_status_distribution": {st: int(cnt) for st, cnt in doc_status_rows},
            "document_type_distribution": {dt: int(cnt) for dt, cnt in doc_type_rows},
            "pending_field_verifications": int(pending_field_reviews),
            "inconsistencies_by_category": {cat: int(cnt) for cat, cnt in inc_cat_rows},
        },
        "network_intelligence": network_summary,
        "hospital_patterns": [
            {
                "hospital_id": r.id,
                "hospital_name": r.name,
                "claim_count": int(r.claim_count),
                "total_billed": float(r.total_billed),
                "avg_billed": round(float(r.avg_billed), 2),
            }
            for r in hosp_rows
        ],
        "integrity_disclaimer": INTEGRITY_DISCLAIMER,
    }


def get_provider_intelligence(
    *,
    window: AnalyticsWindow,
    page: int = 1,
    per_page: int = 20,
    hospital_id: int | None = None,
) -> dict[str, Any]:
    """Return SQL-aggregated provider claim concentration and billing analytics (Admin-only)."""
    query = (
        db.session.query(
            HealthcareProvider.id.label("provider_id"),
            HealthcareProvider.provider_code,
            HealthcareProvider.full_name,
            HealthcareProvider.specialty,
            HealthcareProvider.risk_tier,
            func.count(func.distinct(HospitalizationClaim.id)).label("claim_count"),
            func.count(func.distinct(HospitalizationClaim.patient_id)).label("distinct_patients"),
            func.coalesce(func.sum(HospitalizationClaim.total_billed_amount), 0).label("total_billed"),
            func.coalesce(func.avg(HospitalizationClaim.total_billed_amount), 0).label("avg_billed"),
            func.coalesce(
                func.sum(
                    case(
                        (HospitalizationClaim.total_billed_amount >= HIGH_VALUE_THRESHOLD, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("high_value_claims"),
        )
        .join(ClaimProviderLink, ClaimProviderLink.provider_id == HealthcareProvider.id)
        .join(HospitalizationClaim, HospitalizationClaim.id == ClaimProviderLink.claim_id)
    )
    if window.start_dt is not None:
        query = query.filter(
            HospitalizationClaim.created_at >= window.start_dt,
            HospitalizationClaim.created_at <= window.end_dt,
        )
    if hospital_id is not None:
        query = query.filter(HospitalizationClaim.hospital_id == hospital_id)

    grouped = query.group_by(
        HealthcareProvider.id,
        HealthcareProvider.provider_code,
        HealthcareProvider.full_name,
        HealthcareProvider.specialty,
        HealthcareProvider.risk_tier,
    ).order_by(func.count(func.distinct(HospitalizationClaim.id)).desc())

    all_rows = grouped.all()
    total = len(all_rows)
    start = max(0, (page - 1) * per_page)
    page_rows = all_rows[start : start + per_page]

    return {
        "items": [
            {
                "provider_id": r.provider_id,
                "provider_code": r.provider_code,
                "full_name": r.full_name,
                "specialty": r.specialty,
                "risk_tier": r.risk_tier,
                "claim_count": int(r.claim_count),
                "distinct_patients": int(r.distinct_patients),
                "total_billed": float(r.total_billed),
                "avg_billed": round(float(r.avg_billed), 2),
                "high_value_claims": int(r.high_value_claims),
            }
            for r in page_rows
        ],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
        "integrity_disclaimer": INTEGRITY_DISCLAIMER,
    }


def get_investigator_personal_analytics(
    *,
    investigator_id: int,
    window: AnalyticsWindow,
) -> dict[str, Any]:
    """Return strictly assignment-scoped analytics for an authenticated investigator."""
    inv_q = Investigation.query.filter(
        Investigation.assigned_investigator_id == investigator_id
    )
    if window.start_dt is not None:
        inv_q = inv_q.filter(
            Investigation.opened_at >= window.start_dt,
            Investigation.opened_at <= window.end_dt,
        )
    assigned_cases = inv_q.all()
    assigned_claim_ids = [c.claim_id for c in assigned_cases]
    assigned_inv_ids = [c.id for c in assigned_cases]

    now = utc_now()
    overdue_count = sum(
        1
        for c in assigned_cases
        if c.due_date
        and c.status not in ("completed", "closed")
        and (c.due_date.replace(tzinfo=timezone.utc) if c.due_date.tzinfo is None else c.due_date)
        < now
    )

    risk_dist = {cat: 0 for cat in RISK_CATEGORIES}
    if assigned_claim_ids:
        latest_sub = _latest_assessment_subquery()
        rows = (
            db.session.query(RiskAssessment.risk_category, func.count(RiskAssessment.id))
            .join(latest_sub, RiskAssessment.id == latest_sub.c.latest_id)
            .filter(RiskAssessment.claim_id.in_(assigned_claim_ids))
            .group_by(RiskAssessment.risk_category)
            .all()
        )
        for cat, cnt in rows:
            if cat in risk_dist:
                risk_dist[cat] = int(cnt)

    pending_evidence = (
        db.session.query(func.count(EvidenceRecord.id))
        .filter(
            EvidenceRecord.investigation_id.in_(assigned_inv_ids),
            EvidenceRecord.evidence_status.in_(("collected", "under_review")),
        )
        .scalar()
        or 0
        if assigned_inv_ids
        else 0
    )

    pending_doc_fields = (
        db.session.query(func.count(ExtractedField.id))
        .join(ClaimDocument, ExtractedField.document_id == ClaimDocument.id)
        .filter(
            ClaimDocument.claim_id.in_(assigned_claim_ids),
            ExtractedField.verification_status == "pending",
        )
        .scalar()
        or 0
        if assigned_claim_ids
        else 0
    )

    activity_count = (
        db.session.query(func.count(InvestigationActivity.id))
        .filter(InvestigationActivity.investigation_id.in_(assigned_inv_ids))
        .scalar()
        or 0
        if assigned_inv_ids
        else 0
    )

    return {
        "scope": "assigned",
        "window": {
            "range": window.range_key,
            "start": window.start_dt.isoformat() if window.start_dt else None,
            "end": window.end_dt.isoformat(),
        },
        "assigned_claims_count": len(assigned_claim_ids),
        "active_investigations_count": sum(
            1 for c in assigned_cases if c.status not in ("completed", "closed")
        ),
        "completed_investigations_count": sum(
            1 for c in assigned_cases if c.status in ("completed", "closed")
        ),
        "overdue_count": overdue_count,
        "risk_distribution": risk_dist,
        "pending_evidence_reviews": int(pending_evidence),
        "pending_document_field_reviews": int(pending_doc_fields),
        "activity_events_count": int(activity_count),
        "integrity_disclaimer": INTEGRITY_DISCLAIMER,
    }
