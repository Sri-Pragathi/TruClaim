"""In-app notification creation, listing, and read-status service."""

from __future__ import annotations

from typing import Any

from app.extensions import db
from app.models import Notification, User
from app.models.base import utc_now


def create_notification(
    *,
    recipient_id: int,
    notification_type: str,
    title: str,
    message: str,
    claim_id: int | None = None,
    commit: bool = False,
) -> Notification:
    notif = Notification(
        recipient_id=recipient_id,
        claim_id=claim_id,
        notification_type=notification_type,
        title=title[:200],
        message=message,
        is_read=False,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def serialize_notification(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "recipient_id": n.recipient_id,
        "claim_id": n.claim_id,
        "notification_type": n.notification_type,
        "title": n.title,
        "message": n.message,
        "is_read": n.is_read,
        "read_at": n.read_at.isoformat() if n.read_at else None,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


def list_user_notifications(
    user: User, *, unread_only: bool = False, limit: int = 50
) -> dict[str, Any]:
    query = Notification.query.filter_by(recipient_id=user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    items = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(max(1, min(100, limit)))
        .all()
    )
    unread_count = Notification.query.filter_by(
        recipient_id=user.id, is_read=False
    ).count()
    return {
        "unread_count": unread_count,
        "items": [serialize_notification(n) for n in items],
    }


def mark_notification_read(user: User, notification_id: int) -> dict[str, Any] | None:
    notif = Notification.query.filter_by(
        id=notification_id, recipient_id=user.id
    ).first()
    if notif is None:
        return None
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = utc_now()
        db.session.commit()
    return serialize_notification(notif)
