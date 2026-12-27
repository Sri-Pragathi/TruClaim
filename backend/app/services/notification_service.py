"""Centralized Intelligent Notification & Alert Engine (Phase 19)."""

from __future__ import annotations

from typing import Any, Iterable

from app.extensions import db
from app.models import HospitalizationClaim, Notification, User
from app.models.base import NOTIFICATION_SEVERITIES, utc_now


def _normalize_severity(severity: str | None) -> str:
    if severity in NOTIFICATION_SEVERITIES:
        return severity
    return "Informational"


def create_notification(
    *,
    recipient_id: int,
    notification_type: str,
    title: str,
    message: str,
    claim_id: int | None = None,
    investigation_id: int | None = None,
    severity: str = "Informational",
    target_url: str | None = None,
    dedup_key: str | None = None,
    commit: bool = False,
) -> Notification:
    """Create a notification with optional (recipient_id, dedup_key) deduplication."""
    if dedup_key:
        existing = Notification.query.filter_by(
            recipient_id=recipient_id,
            dedup_key=dedup_key,
            is_dismissed=False,
        ).first()
        if existing is not None:
            return existing

    notif = Notification(
        recipient_id=recipient_id,
        claim_id=claim_id,
        investigation_id=investigation_id,
        notification_type=notification_type,
        severity=_normalize_severity(severity),
        title=title[:200],
        message=message,
        target_url=target_url,
        dedup_key=dedup_key,
        is_read=False,
        is_dismissed=False,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def emit_notification_event(
    *,
    recipient_ids: Iterable[int],
    notification_type: str,
    title: str,
    message: str,
    severity: str = "Informational",
    claim_id: int | None = None,
    investigation_id: int | None = None,
    target_url: str | None = None,
    dedup_key: str | None = None,
    commit: bool = False,
) -> list[Notification]:
    created: list[Notification] = []
    seen: set[int] = set()
    for rid in recipient_ids:
        if rid in seen:
            continue
        seen.add(rid)
        created.append(
            create_notification(
                recipient_id=rid,
                notification_type=notification_type,
                title=title,
                message=message,
                claim_id=claim_id,
                investigation_id=investigation_id,
                severity=severity,
                target_url=target_url,
                dedup_key=dedup_key,
                commit=False,
            )
        )
    if commit and created:
        db.session.commit()
    return created


def _active_admin_ids() -> list[int]:
    return [
        uid
        for (uid,) in db.session.query(User.id)
        .filter(User.role == "admin", User.is_active.is_(True))
        .all()
    ]


def notify_claim_risk_detected(
    claim: HospitalizationClaim, *, risk_category: str, overall_score: float
) -> list[Notification]:
    """Emit deduplicated alerts for High and Critical risk claims (suppresses Low/Medium noise)."""
    if risk_category not in ("High", "Critical"):
        return []
    recipients = _active_admin_ids()
    if claim.investigation and claim.investigation.assigned_investigator_id:
        recipients.append(claim.investigation.assigned_investigator_id)
    return emit_notification_event(
        recipient_ids=recipients,
        notification_type=f"claim_{risk_category.lower()}_risk",
        severity=risk_category,
        title=f"{risk_category} Risk Detected: {claim.claim_number}",
        message=f"Claim {claim.claim_number} scored {overall_score:.1f}/100 ({risk_category} risk).",
        claim_id=claim.id,
        investigation_id=claim.investigation.id if claim.investigation else None,
        target_url=f"/claims/{claim.id}",
        dedup_key=f"claim_risk:{claim.id}:{risk_category}",
        commit=True,
    )


def notify_document_inconsistencies(
    claim: HospitalizationClaim, *, inconsistency_count: int, max_severity: str = "High"
) -> list[Notification]:
    if inconsistency_count <= 0:
        return []
    recipients = _active_admin_ids()
    if claim.investigation and claim.investigation.assigned_investigator_id:
        recipients.append(claim.investigation.assigned_investigator_id)
    return emit_notification_event(
        recipient_ids=recipients,
        notification_type="document_inconsistencies_detected",
        severity=max_severity,
        title=f"Document Inconsistencies: {claim.claim_number}",
        message=f"{inconsistency_count} cross-document inconsistency finding(s) detected.",
        claim_id=claim.id,
        target_url=f"/claims/{claim.id}",
        dedup_key=f"doc_inconsistency:{claim.id}:{inconsistency_count}",
        commit=True,
    )


def notify_graph_high_risk_findings(
    *, run_key: str, high_critical_count: int
) -> list[Notification]:
    if high_critical_count <= 0:
        return []
    return emit_notification_event(
        recipient_ids=_active_admin_ids(),
        notification_type="graph_suspicious_pattern",
        severity="High",
        title=f"Graph Network Alert ({run_key})",
        message=f"{high_critical_count} High/Critical network cluster lead(s) identified.",
        target_url="/network",
        dedup_key=f"graph_run:{run_key}",
        commit=True,
    )


def serialize_notification(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "recipient_id": n.recipient_id,
        "claim_id": n.claim_id,
        "investigation_id": n.investigation_id,
        "notification_type": n.notification_type,
        "severity": n.severity,
        "title": n.title,
        "message": n.message,
        "target_url": n.target_url or (f"/claims/{n.claim_id}" if n.claim_id else None),
        "is_read": n.is_read,
        "read_at": n.read_at.isoformat() if n.read_at else None,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


def list_user_notifications(
    user: User,
    *,
    unread_only: bool = False,
    status_filter: str = "all",
    severity: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    query = Notification.query.filter_by(recipient_id=user.id, is_dismissed=False)
    if unread_only or status_filter == "unread":
        query = query.filter(Notification.is_read.is_(False))
    elif status_filter == "read":
        query = query.filter(Notification.is_read.is_(True))

    if severity and severity in NOTIFICATION_SEVERITIES:
        query = query.filter(Notification.severity == severity)

    total = query.count()
    items = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(max(0, (page - 1) * per_page))
        .limit(max(1, min(100, per_page)))
        .all()
    )
    unread_count = Notification.query.filter_by(
        recipient_id=user.id, is_read=False, is_dismissed=False
    ).count()
    return {
        "unread_count": unread_count,
        "items": [serialize_notification(n) for n in items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
    }


def mark_notification_read(user: User, notification_id: int) -> dict[str, Any] | None:
    notif = Notification.query.filter_by(
        id=notification_id, recipient_id=user.id, is_dismissed=False
    ).first()
    if notif is None:
        return None
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = utc_now()
        db.session.commit()
    return serialize_notification(notif)


def mark_all_notifications_read(user: User) -> int:
    now = utc_now()
    rows = Notification.query.filter_by(
        recipient_id=user.id, is_read=False, is_dismissed=False
    ).all()
    for r in rows:
        r.is_read = True
        r.read_at = now
    if rows:
        db.session.commit()
    return len(rows)


def dismiss_notification(user: User, notification_id: int) -> bool:
    notif = Notification.query.filter_by(
        id=notification_id, recipient_id=user.id, is_dismissed=False
    ).first()
    if notif is None:
        return False
    notif.is_dismissed = True
    db.session.commit()
    return True
