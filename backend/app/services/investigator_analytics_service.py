"""Assignment-scoped SQLAlchemy analytics service for the Investigator Dashboard."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func

from app.extensions import db
from app.models import (
    HospitalizationClaim,
    INVESTIGATION_STATUSES,
    Investigation,
    InvestigationActivity,
    Notification,
    RISK_CATEGORIES,
    RiskAssessment,
)

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def get_investigator_dashboard_data(*, investigator_id: int) -> dict[str, Any]:
    """
    Compute dashboard metrics strictly scoped to investigations assigned
    to the authenticated investigator_id.
    """
    # Investigation counts by status for this investigator only
    status_rows = dict(
        db.session.query(Investigation.status, func.count(Investigation.id))
        .filter(Investigation.assigned_investigator_id == investigator_id)
        .group_by(Investigation.status)
        .all()
    )

    investigation_progress = [
        {"status": st, "count": int(status_rows.get(st, 0))}
        for st in INVESTIGATION_STATUSES
    ]

    total_assigned_claims = sum(item["count"] for item in investigation_progress)
    pending_investigations = int(status_rows.get("open", 0)) + int(
        status_rows.get("pending_review", 0)
    )
    active_investigations = int(status_rows.get("in_progress", 0)) + int(
        status_rows.get("escalated", 0)
    )
    completed_investigations = int(status_rows.get("closed", 0))

    # Latest risk category per assigned claim
    assigned_investigations = (
        Investigation.query.filter(
            Investigation.assigned_investigator_id == investigator_id
        )
        .order_by(Investigation.opened_at.desc())
        .all()
    )

    risk_counts: dict[str, int] = {cat: 0 for cat in RISK_CATEGORIES}
    queue_items: list[dict[str, Any]] = []

    for inv in assigned_investigations:
        claim: HospitalizationClaim | None = inv.claim
        if claim is None:
            continue

        latest_risk: RiskAssessment | None = (
            RiskAssessment.query.filter_by(claim_id=claim.id)
            .order_by(RiskAssessment.assessed_at.desc())
            .first()
        )
        risk_category = latest_risk.risk_category if latest_risk else None
        overall_score = (
            f"{latest_risk.overall_score:.2f}" if latest_risk else None
        )
        if risk_category in risk_counts:
            risk_counts[risk_category] += 1

        queue_items.append(
            {
                "investigation_id": inv.id,
                "claim_id": claim.id,
                "claim_number": claim.claim_number,
                "admission_date": (
                    claim.admission_date.isoformat() if claim.admission_date else None
                ),
                "discharge_date": (
                    claim.discharge_date.isoformat() if claim.discharge_date else None
                ),
                "length_of_stay_days": claim.length_of_stay_days,
                "primary_diagnosis_code": claim.primary_diagnosis_code,
                "total_billed_amount": f"{claim.total_billed_amount:.2f}",
                "claim_status": claim.status,
                "investigation_status": inv.status,
                "priority": inv.priority,
                "escalated_to_admin": inv.escalated_to_admin,
                "risk_category": risk_category,
                "overall_score": overall_score,
                "opened_at": inv.opened_at.isoformat() if inv.opened_at else None,
            }
        )

    queue_items.sort(
        key=lambda item: (
            PRIORITY_ORDER.get(item["priority"], 99),
            -(item["investigation_id"]),
        )
    )
    assigned_queue = queue_items[:10]

    risk_breakdown = [
        {"category": cat, "count": risk_counts[cat]} for cat in RISK_CATEGORIES
    ]

    # Recent activity strictly within this investigator's assigned investigations
    activity_rows = (
        db.session.query(InvestigationActivity)
        .join(
            Investigation,
            Investigation.id == InvestigationActivity.investigation_id,
        )
        .filter(Investigation.assigned_investigator_id == investigator_id)
        .order_by(InvestigationActivity.created_at.desc(), InvestigationActivity.id.desc())
        .limit(8)
        .all()
    )
    recent_activity = [
        {
            "id": act.id,
            "investigation_id": act.investigation_id,
            "activity_type": act.activity_type,
            "description": act.description,
            "created_at": act.created_at.isoformat() if act.created_at else None,
        }
        for act in activity_rows
    ]

    # Notifications strictly for this investigator
    notif_rows = (
        Notification.query.filter_by(recipient_id=investigator_id)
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
        "kpis": {
            "total_assigned_claims": total_assigned_claims,
            "pending_investigations": pending_investigations,
            "active_investigations": active_investigations,
            "high_risk_assigned_claims": risk_counts["High"],
            "critical_risk_assigned_claims": risk_counts["Critical"],
            "completed_investigations": completed_investigations,
        },
        "investigation_progress": investigation_progress,
        "risk_breakdown": risk_breakdown,
        "assigned_queue": assigned_queue,
        "recent_activity": recent_activity,
        "notifications": notifications,
    }
