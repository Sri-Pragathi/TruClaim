"""Shared SQLAlchemy base mixins and validated domain constants."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db

RISK_CATEGORIES = ("Low", "Medium", "High", "Critical")
NOTIFICATION_SEVERITIES = ("Critical", "High", "Medium", "Low", "Informational")

CLAIM_STATUSES = (
    "submitted",
    "under_review",
    "flagged",
    "escalated",
    "approved",
    "rejected",
    "closed",
)

DOCUMENT_PROCESSING_STATUSES = (
    "uploaded",
    "queued",
    "ocr_completed",
    "extracted",
    "verified",
    "failed",
)

INVESTIGATION_STATUSES = (
    "open",
    "assigned",
    "in_progress",
    "pending_evidence",
    "pending_review",
    "under_review",
    "completed",
    "escalated",
    "closed",
)

EVIDENCE_STATUSES = ("collected", "under_review", "verified", "rejected")
FINDING_STATUSES = ("draft", "under_review", "confirmed", "dismissed")

INVESTIGATION_PRIORITIES = ("low", "medium", "high", "critical")

SIGNAL_ENGINE_TYPES = ("rule", "ml", "anomaly", "graph")

AI_HYPOTHESIS_TYPES = ("hypothesis", "recommendation")


def utc_now() -> datetime:
    """Return the current UTC-aware timestamp."""
    return datetime.now(timezone.utc)


def sql_in_list(values: tuple[str, ...]) -> str:
    """Format a tuple of string constants for SQL CheckConstraint IN clauses."""
    return ", ".join(f"'{v}'" for v in values)


class TimestampMixin:
    """Reusable UTC created_at and updated_at columns."""

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )
