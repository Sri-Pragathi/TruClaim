"""Audit logging service for recording security and administrative events."""

from __future__ import annotations

import json
from typing import Any

from flask import request

from app.extensions import db
from app.models.audit_log import AuditLog


def record_audit_event(
    *,
    action: str,
    resource_type: str,
    resource_id: str | int | None = None,
    actor_id: int | None = None,
    actor_role: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditLog:
    """Persist an immutable audit log entry."""
    entry = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details_json=json.dumps(details, ensure_ascii=True) if details else None,
        ip_address=request.remote_addr if request else None,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry
