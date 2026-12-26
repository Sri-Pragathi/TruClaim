"""SQLAlchemy aggregate analytics service for the TruClaim Admin Dashboard."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func

from app.extensions import db
from app.models import (
    AuditLog,
    DetectionSignal,
    HospitalizationClaim,
    Investigation,
    Notification,
    RISK_CATEGORIES,
    INVESTIGATION_STATUSES,
    RiskAssessment,
    SIGNAL_ENGINE_TYPES,
)

VALID_RANGES: dict[str, int | None] = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "all": None,
}


def get_admin_dashboard_data(
    *,
    admin_user_id: int,
    date_range: str = "30d",
) -> dict[str, Any]:
    """Compute real aggregate administrative metrics from SQLAlchemy models."""
    days = VALID_RANGES.get(date_range, 30)
    cutoff = (
        datetime.now(timezone.utc) - timedelta(days=days)
        if days is not None
        else None
    )

    claims_query = db.session.query(HospitalizationClaim)
    if cutoff is not None:
        claims_query = claims_query.filter(HospitalizationClaim.created_at >= cutoff)

    total_claims = claims_query.count()

    claims_under_investigation = (
        claims_query.join(
            Investigation, Investigation.claim_id == HospitalizationClaim.id
        )
        .filter(Investigation.status.in_(("open", "in_progress", "pending_review", "escalated")))
        .count()
    )

    total_billed_raw = (
        db.session.query(
            func.coalesce(func.sum(HospitalizationClaim.total_billed_amount), 0)
        )
        .filter(
            HospitalizationClaim.created_at >= cutoff if cutoff is not None else True
        )
        .scalar()
    )
    total_billed_amount = f"{Decimal(str(total_billed_raw or 0)):.2f}"

    # Risk assessments (filter by assessed_at when cutoff is set)
    risk_query = db.session.query(
        RiskAssessment.risk_category, func.count(RiskAssessment.id)
    )
    if cutoff is not None:
        risk_query = risk_query.filter(RiskAssessment.assessed_at >= cutoff)
    risk_rows = dict(risk_query.group_by(RiskAssessment.risk_category).all())

    risk_distribution = [
        {"category": cat, "count": int(risk_rows.get(cat, 0))}
        for cat in RISK_CATEGORIES
    ]
    high_critical_risk_claims = int(risk_rows.get("High", 0)) + int(
        risk_rows.get("Critical", 0)
    )

    # Detection signals by engine
    signal_query = db.session.query(
        DetectionSignal.engine_type, func.count(DetectionSignal.id)
    )
    if cutoff is not None:
        signal_query = signal_query.filter(DetectionSignal.created_at >= cutoff)
    signal_rows = dict(signal_query.group_by(DetectionSignal.engine_type).all())

    detection_overview = [
        {"engine": eng, "count": int(signal_rows.get(eng, 0))}
        for eng in SIGNAL_ENGINE_TYPES
    ]
    total_detection_signals = sum(item["count"] for item in detection_overview)

    # Investigation workload by status
    inv_query = db.session.query(
        Investigation.status, func.count(Investigation.id)
    )
    if cutoff is not None:
        inv_query = inv_query.filter(Investigation.opened_at >= cutoff)
    inv_rows = dict(inv_query.group_by(Investigation.status).all())

    investigation_workload = [
        {"status": st, "count": int(inv_rows.get(st, 0))}
        for st in INVESTIGATION_STATUSES
    ]
    investigations_in_progress = int(inv_rows.get("in_progress", 0))

    # Daily claim trends
    trend_query = db.session.query(
        func.date(HospitalizationClaim.created_at).label("day"),
        func.count(HospitalizationClaim.id).label("total"),
    )
    if cutoff is not None:
        trend_query = trend_query.filter(HospitalizationClaim.created_at >= cutoff)
    trend_rows = (
        trend_query.group_by(func.date(HospitalizationClaim.created_at))
        .order_by(func.date(HospitalizationClaim.created_at).asc())
        .all()
    )

    flagged_query = db.session.query(
        func.date(HospitalizationClaim.created_at).label("day"),
        func.count(HospitalizationClaim.id).label("flagged"),
    ).filter(HospitalizationClaim.status.in_(("flagged", "escalated")))
    if cutoff is not None:
        flagged_query = flagged_query.filter(HospitalizationClaim.created_at >= cutoff)
    flagged_map = {
        str(row.day): int(row.flagged)
        for row in flagged_query.group_by(func.date(HospitalizationClaim.created_at)).all()
    }

    claim_trends = [
        {
            "date": str(row.day),
            "claims": int(row.total),
            "flagged": flagged_map.get(str(row.day), 0),
        }
        for row in trend_rows
    ]

    # Recent system activity from AuditLog
    recent_logs = (
        AuditLog.query.order_by(AuditLog.id.desc()).limit(8).all()
    )
    recent_system_activity = [log.to_dict() for log in recent_logs]

    # Notifications for current admin user
    notif_rows = (
        Notification.query.filter_by(recipient_id=admin_user_id)
        .order_by(Notification.id.desc())
        .limit(6)
        .all()
    )
    notifications = [
        {
            "id": n.id,
            "notification_type": n.notification_type,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in notif_rows
    ]

    return {
        "range": date_range,
        "kpis": {
            "total_claims": total_claims,
            "claims_under_investigation": claims_under_investigation,
            "high_critical_risk_claims": high_critical_risk_claims,
            "investigations_in_progress": investigations_in_progress,
            "total_detection_signals": total_detection_signals,
            "total_billed_amount": total_billed_amount,
        },
        "risk_distribution": risk_distribution,
        "detection_overview": detection_overview,
        "claim_trends": claim_trends,
        "investigation_workload": investigation_workload,
        "recent_system_activity": recent_system_activity,
        "notifications": notifications,
    }
