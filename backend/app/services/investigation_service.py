"""Service layer for Phase 15 Investigation Workflow, Evidence, Findings, Notes, and Reports."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any
import uuid

import pymupdf
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import (
    AIHypothesis,
    ClaimDocument,
    DetectionSignal,
    DocumentInconsistency,
    EvidenceRecord,
    GraphAnalysisRun,
    HospitalizationClaim,
    Investigation,
    InvestigationActivity,
    InvestigationAssignment,
    InvestigationFinding,
    InvestigationNote,
    RiskAssessment,
    User,
)
from app.models.base import (
    EVIDENCE_STATUSES,
    FINDING_STATUSES,
    INVESTIGATION_PRIORITIES,
    INVESTIGATION_STATUSES,
    RISK_CATEGORIES,
    utc_now,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_EVIDENCE_UPLOADS_DIR = REPO_ROOT / "data" / "uploads" / "evidence"
MAX_EVIDENCE_BYTES = 10 * 1024 * 1024
ALLOWED_EVIDENCE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt", ".csv"}

ALLOWED_INVESTIGATION_TRANSITIONS: dict[str, set[str]] = {
    "open": {"assigned", "in_progress", "escalated", "closed"},
    "assigned": {"in_progress", "pending_evidence", "under_review", "escalated", "closed"},
    "in_progress": {"pending_evidence", "pending_review", "under_review", "completed", "escalated"},
    "pending_evidence": {"in_progress", "under_review", "escalated"},
    "pending_review": {"under_review", "in_progress", "completed", "escalated", "closed"},
    "under_review": {"in_progress", "pending_evidence", "completed", "escalated", "closed"},
    "completed": {"closed", "under_review"},
    "escalated": {"under_review", "in_progress", "completed", "closed"},
    "closed": {"under_review"},
}


class InvestigationServiceError(Exception):
    """Domain error for investigation workflow operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_json_safe(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _parse_due_date(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    cleaned = str(raw).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise InvestigationServiceError("Invalid ISO-8601 due_date format.", 400) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _is_overdue(inv: Investigation) -> bool:
    if not inv.due_date or inv.status in ("completed", "closed"):
        return False
    due = inv.due_date
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return due < utc_now()


def _ensure_investigation_access(inv: Investigation, user: User) -> None:
    if user.role == "admin":
        return
    if inv.assigned_investigator_id != user.id:
        raise InvestigationServiceError(
            "You are only authorized to access investigations assigned to you.", 403
        )


def _get_authorized_investigation(user: User, inv_id: int) -> Investigation:
    inv = db.session.get(Investigation, inv_id)
    if inv is None:
        raise InvestigationServiceError("Investigation not found.", 404)
    _ensure_investigation_access(inv, user)
    return inv


def _add_activity(
    inv_id: int,
    *,
    actor_id: int | None,
    activity_type: str,
    description: str,
    is_system_generated: bool = False,
    metadata: dict[str, Any] | None = None,
) -> InvestigationActivity:
    act = InvestigationActivity(
        investigation_id=inv_id,
        actor_id=actor_id,
        activity_type=activity_type,
        description=description,
        metadata_json=json.dumps(metadata) if metadata else None,
        is_system_generated=is_system_generated,
    )
    db.session.add(act)
    return act


def _serialize_investigation_summary(inv: Investigation) -> dict[str, Any]:
    claim = inv.claim
    assignee = db.session.get(User, inv.assigned_investigator_id) if inv.assigned_investigator_id else None
    return {
        "id": inv.id,
        "claim_id": inv.claim_id,
        "claim_number": claim.claim_number if claim else None,
        "claim_status": claim.status if claim else None,
        "total_billed_amount": float(claim.total_billed_amount) if claim else None,
        "assigned_investigator_id": inv.assigned_investigator_id,
        "assigned_investigator": (
            {"id": assignee.id, "full_name": assignee.full_name, "email": assignee.email}
            if assignee
            else None
        ),
        "status": inv.status,
        "priority": inv.priority,
        "escalated_to_admin": inv.escalated_to_admin,
        "due_date": inv.due_date.isoformat() if inv.due_date else None,
        "is_overdue": _is_overdue(inv),
        "completion_summary": inv.completion_summary,
        "opened_at": inv.opened_at.isoformat() if inv.opened_at else None,
        "closed_at": inv.closed_at.isoformat() if inv.closed_at else None,
        "updated_at": inv.updated_at.isoformat() if inv.updated_at else None,
    }


def _serialize_evidence(ev: EvidenceRecord) -> dict[str, Any]:
    return {
        "id": ev.id,
        "investigation_id": ev.investigation_id,
        "document_id": ev.document_id,
        "recorded_by_id": ev.recorded_by_id,
        "evidence_type": ev.evidence_type,
        "title": ev.title,
        "summary": ev.summary,
        "source_reference": ev.source_reference,
        "evidence_status": ev.evidence_status,
        "sha256_hash": ev.sha256_hash,
        "mime_type": ev.mime_type,
        "file_size_bytes": ev.file_size_bytes,
        "has_file": bool(ev.file_path),
        "version": ev.version,
        "parent_evidence_id": ev.parent_evidence_id,
        "reviewed_by_id": ev.reviewed_by_id,
        "reviewed_at": ev.reviewed_at.isoformat() if ev.reviewed_at else None,
        "review_note": ev.review_note,
        "is_verified": ev.is_verified,
        "created_at": ev.created_at.isoformat() if ev.created_at else None,
    }


def _serialize_finding(f: InvestigationFinding) -> dict[str, Any]:
    return {
        "id": f.id,
        "investigation_id": f.investigation_id,
        "author_id": f.author_id,
        "title": f.title,
        "finding_category": f.finding_category,
        "severity": f.severity,
        "disposition": f.disposition,
        "finding_status": f.finding_status,
        "rationale": f.rationale,
        "supporting_evidence_ids": _parse_json_safe(f.supporting_evidence_ids_json, []),
        "related_signal_ids": _parse_json_safe(f.related_signal_ids_json, []),
        "review_reason": f.review_reason,
        "approved_by_id": f.approved_by_id,
        "approved_at": f.approved_at.isoformat() if f.approved_at else None,
        "created_at": f.created_at.isoformat() if f.created_at else None,
    }


def _serialize_note(n: InvestigationNote) -> dict[str, Any]:
    author = db.session.get(User, n.author_id) if n.author_id else None
    return {
        "id": n.id,
        "investigation_id": n.investigation_id,
        "author_id": n.author_id,
        "author_name": author.full_name if author else "System",
        "note_type": n.note_type,
        "content": n.content,
        "is_internal": n.is_internal,
        "revision_number": n.revision_number,
        "parent_note_id": n.parent_note_id,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


def list_investigations(
    user: User,
    *,
    status: str | None = None,
    priority: str | None = None,
    overdue_only: bool = False,
    unassigned_only: bool = False,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    query = Investigation.query.join(HospitalizationClaim)
    if user.role != "admin":
        query = query.filter(Investigation.assigned_investigator_id == user.id)
    if status:
        query = query.filter(Investigation.status == status)
    if priority:
        query = query.filter(Investigation.priority == priority)
    if unassigned_only and user.role == "admin":
        query = query.filter(Investigation.assigned_investigator_id.is_(None))
    if search and search.strip():
        like = f"%{search.strip()}%"
        query = query.filter(HospitalizationClaim.claim_number.ilike(like))

    all_rows = query.order_by(Investigation.updated_at.desc(), Investigation.id.desc()).all()
    if overdue_only:
        all_rows = [inv for inv in all_rows if _is_overdue(inv)]

    total = len(all_rows)
    start = max(0, (page - 1) * per_page)
    page_rows = all_rows[start : start + per_page]

    return {
        "items": [_serialize_investigation_summary(inv) for inv in page_rows],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
    }


def get_investigator_workload(user: User) -> dict[str, Any]:
    if user.role != "admin":
        raise InvestigationServiceError("Admin privileges required for workload analytics.", 403)
    investigators = User.query.filter_by(role="investigator", is_active=True).order_by(User.full_name.asc()).all()
    rows = []
    for inv_user in investigators:
        cases = Investigation.query.filter_by(assigned_investigator_id=inv_user.id).all()
        rows.append(
            {
                "investigator_id": inv_user.id,
                "full_name": inv_user.full_name,
                "email": inv_user.email,
                "total_assigned": len(cases),
                "active_count": sum(1 for c in cases if c.status not in ("completed", "closed")),
                "overdue_count": sum(1 for c in cases if _is_overdue(c)),
                "completed_count": sum(1 for c in cases if c.status in ("completed", "closed")),
            }
        )
    unassigned_count = Investigation.query.filter(
        Investigation.assigned_investigator_id.is_(None)
    ).count()
    return {"investigators": rows, "unassigned_count": unassigned_count}


def create_investigation(
    user: User,
    *,
    claim_id: int,
    priority: str = "medium",
    due_date: str | None = None,
    assigned_investigator_id: int | None = None,
) -> dict[str, Any]:
    if user.role != "admin":
        raise InvestigationServiceError("Only Admins can open new investigations.", 403)
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise InvestigationServiceError("Claim not found.", 404)
    if claim.investigation is not None:
        raise InvestigationServiceError("An investigation already exists for this claim.", 409)
    if priority not in INVESTIGATION_PRIORITIES:
        raise InvestigationServiceError("Invalid priority value.", 400)

    parsed_due = _parse_due_date(due_date)
    status = "open"
    if assigned_investigator_id is not None:
        assignee = User.query.filter_by(
            id=assigned_investigator_id, role="investigator", is_active=True
        ).first()
        if assignee is None:
            raise InvestigationServiceError("Assigned investigator not found or inactive.", 404)
        status = "assigned"

    inv = Investigation(
        claim_id=claim.id,
        assigned_investigator_id=assigned_investigator_id,
        status=status,
        priority=priority,
        due_date=parsed_due,
    )
    db.session.add(inv)
    db.session.flush()

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="investigation_opened",
        description=f"Investigation opened for claim {claim.claim_number}.",
        is_system_generated=False,
    )

    if assigned_investigator_id is not None:
        db.session.add(
            InvestigationAssignment(
                investigation_id=inv.id,
                investigator_id=assigned_investigator_id,
                assigned_by_id=user.id,
                is_active=True,
                reason="Initial assignment",
            )
        )
        create_notification(
            recipient_id=assigned_investigator_id,
            claim_id=claim.id,
            notification_type="investigation_assigned",
            title=f"New Investigation Assigned: {claim.claim_number}",
            message=f"You have been assigned investigation #{inv.id} (priority: {priority}).",
        )

    db.session.commit()
    record_audit_event(
        action="investigation.created",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation",
        resource_id=str(inv.id),
        details={"claim_id": claim.id, "priority": priority},
    )
    return _serialize_investigation_summary(inv)


def get_investigation_detail(user: User, inv_id: int) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    assignments = InvestigationAssignment.query.filter_by(
        investigation_id=inv.id
    ).order_by(InvestigationAssignment.assigned_at.desc()).all()
    evidence = EvidenceRecord.query.filter_by(
        investigation_id=inv.id
    ).order_by(EvidenceRecord.created_at.desc(), EvidenceRecord.id.desc()).all()
    findings = InvestigationFinding.query.filter_by(
        investigation_id=inv.id
    ).order_by(InvestigationFinding.created_at.desc(), InvestigationFinding.id.desc()).all()
    notes = InvestigationNote.query.filter_by(
        investigation_id=inv.id
    ).order_by(InvestigationNote.created_at.desc(), InvestigationNote.id.desc()).all()
    activities = InvestigationActivity.query.filter_by(
        investigation_id=inv.id
    ).order_by(InvestigationActivity.created_at.desc(), InvestigationActivity.id.desc()).all()

    return {
        "investigation": _serialize_investigation_summary(inv),
        "assignments": [
            {
                "id": a.id,
                "investigator_id": a.investigator_id,
                "assigned_by_id": a.assigned_by_id,
                "is_active": a.is_active,
                "reason": a.reason,
                "assigned_at": a.assigned_at.isoformat() if a.assigned_at else None,
                "unassigned_at": a.unassigned_at.isoformat() if a.unassigned_at else None,
            }
            for a in assignments
        ],
        "evidence": [_serialize_evidence(e) for e in evidence],
        "findings": [_serialize_finding(f) for f in findings],
        "notes": [_serialize_note(n) for n in notes],
        "activities": [
            {
                "id": act.id,
                "actor_id": act.actor_id,
                "activity_type": act.activity_type,
                "description": act.description,
                "is_system_generated": act.is_system_generated,
                "metadata": _parse_json_safe(act.metadata_json, {}),
                "created_at": act.created_at.isoformat() if act.created_at else None,
            }
            for act in activities
        ],
    }


def transition_investigation_status(
    user: User,
    inv_id: int,
    *,
    new_status: str,
    reason: str | None = None,
    completion_summary: str | None = None,
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if new_status not in INVESTIGATION_STATUSES:
        raise InvestigationServiceError(f"Unsupported investigation status '{new_status}'.", 400)

    if new_status == inv.status:
        raise InvestigationServiceError(f"Investigation is already '{new_status}'.", 400)

    allowed = ALLOWED_INVESTIGATION_TRANSITIONS.get(inv.status, set())
    if new_status not in allowed:
        raise InvestigationServiceError(
            f"Invalid transition from '{inv.status}' to '{new_status}'.", 400
        )

    if inv.status == "closed" and user.role != "admin":
        raise InvestigationServiceError("Only Admins can reopen a closed investigation.", 403)
    if inv.status == "closed" and (not reason or not reason.strip()):
        raise InvestigationServiceError("A reason is required to reopen a closed investigation.", 400)

    if new_status in ("completed", "closed"):
        summary = (completion_summary or inv.completion_summary or "").strip()
        if not summary:
            raise InvestigationServiceError(
                "A completion_summary is required before completing or closing an investigation.",
                400,
            )
        inv.completion_summary = summary

    prev_status = inv.status
    inv.status = new_status
    if new_status == "closed":
        inv.closed_at = utc_now()
        inv.closed_by_id = user.id
    elif prev_status == "closed":
        inv.closed_at = None
        inv.closed_by_id = None

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="status_changed",
        description=f"Status changed from {prev_status} to {new_status}"
        + (f" ({reason.strip()})" if reason else ""),
        is_system_generated=False,
        metadata={"previous_status": prev_status, "new_status": new_status},
    )

    if new_status in ("completed", "closed") and inv.assigned_investigator_id:
        create_notification(
            recipient_id=inv.assigned_investigator_id,
            claim_id=inv.claim_id,
            notification_type=f"investigation_{new_status}",
            title=f"Investigation #{inv.id} {new_status.title()}",
            message=f"Investigation for claim {inv.claim.claim_number} moved to {new_status}.",
        )

    db.session.commit()
    record_audit_event(
        action="investigation.status_changed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation",
        resource_id=str(inv.id),
        details={"previous_status": prev_status, "new_status": new_status, "reason": reason},
    )
    return _serialize_investigation_summary(inv)


def reassign_investigation(
    user: User,
    inv_id: int,
    *,
    investigator_id: int,
    reason: str | None = None,
) -> dict[str, Any]:
    if user.role != "admin":
        raise InvestigationServiceError("Only Admins can assign or reassign investigations.", 403)
    inv = _get_authorized_investigation(user, inv_id)
    assignee = User.query.filter_by(
        id=investigator_id, role="investigator", is_active=True
    ).first()
    if assignee is None:
        raise InvestigationServiceError("Target investigator not found or inactive.", 404)

    prev_id = inv.assigned_investigator_id
    for active in InvestigationAssignment.query.filter_by(
        investigation_id=inv.id, is_active=True
    ).all():
        active.is_active = False
        active.unassigned_at = utc_now()

    inv.assigned_investigator_id = assignee.id
    if inv.status == "open":
        inv.status = "assigned"

    db.session.add(
        InvestigationAssignment(
            investigation_id=inv.id,
            investigator_id=assignee.id,
            assigned_by_id=user.id,
            is_active=True,
            reason=(reason or "Assigned by Admin").strip(),
        )
    )
    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="reassigned" if prev_id else "assigned",
        description=f"Assigned to {assignee.full_name}" + (f": {reason.strip()}" if reason else ""),
        is_system_generated=False,
        metadata={"previous_investigator_id": prev_id, "new_investigator_id": assignee.id},
    )
    create_notification(
        recipient_id=assignee.id,
        claim_id=inv.claim_id,
        notification_type="investigation_reassigned" if prev_id else "investigation_assigned",
        title=f"Investigation Assigned: {inv.claim.claim_number}",
        message=f"Investigation #{inv.id} was assigned to you."
        + (f" Reason: {reason.strip()}" if reason else ""),
    )

    db.session.commit()
    record_audit_event(
        action="investigation.reassigned",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation",
        resource_id=str(inv.id),
        details={"previous_investigator_id": prev_id, "new_investigator_id": assignee.id},
    )
    return _serialize_investigation_summary(inv)


def register_evidence(
    user: User,
    inv_id: int,
    *,
    evidence_type: str,
    title: str,
    summary: str,
    source_reference: str | None = None,
    document_id: int | None = None,
    parent_evidence_id: int | None = None,
    file_storage: FileStorage | None = None,
    uploads_dir: Path | None = None,
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if not title or not title.strip() or not summary or not summary.strip():
        raise InvestigationServiceError("Evidence title and summary are required.", 400)

    version = 1
    if parent_evidence_id is not None:
        parent = EvidenceRecord.query.filter_by(
            id=parent_evidence_id, investigation_id=inv.id
        ).first()
        if parent is None:
            raise InvestigationServiceError("Parent evidence record not found.", 404)
        version = parent.version + 1

    stored_path_str = None
    sha256_hash = None
    mime_type = None
    size_bytes = None

    if file_storage is not None and file_storage.filename:
        safe_name = secure_filename(file_storage.filename)
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
            raise InvestigationServiceError(f"Unsupported evidence extension '{ext}'.", 400)
        raw_bytes = file_storage.read()
        size_bytes = len(raw_bytes)
        if size_bytes == 0 or size_bytes > MAX_EVIDENCE_BYTES:
            raise InvestigationServiceError("Evidence file size must be between 1 byte and 10 MB.", 400)
        sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
        dup = EvidenceRecord.query.filter_by(
            investigation_id=inv.id, sha256_hash=sha256_hash
        ).first()
        if dup is not None and parent_evidence_id is None:
            raise InvestigationServiceError(
                f"Duplicate evidence file detected (matches evidence #{dup.id}).", 409
            )
        base_dir = (uploads_dir or DEFAULT_EVIDENCE_UPLOADS_DIR).resolve()
        inv_dir = (base_dir / f"inv_{inv.id}").resolve()
        if not str(inv_dir).startswith(str(base_dir)):
            raise InvestigationServiceError("Unsafe storage path rejected.", 400)
        inv_dir.mkdir(parents=True, exist_ok=True)
        target = (inv_dir / f"{uuid.uuid4().hex}{ext}").resolve()
        target.write_bytes(raw_bytes)
        stored_path_str = str(target)
        mime_type = (file_storage.mimetype or "application/octet-stream").lower()

    ev = EvidenceRecord(
        investigation_id=inv.id,
        document_id=document_id,
        recorded_by_id=user.id,
        evidence_type=evidence_type.strip() or "documentary",
        title=title.strip()[:200],
        summary=summary.strip(),
        source_reference=source_reference.strip() if source_reference else None,
        evidence_status="collected",
        sha256_hash=sha256_hash,
        file_path=stored_path_str,
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        version=version,
        parent_evidence_id=parent_evidence_id,
        is_verified=False,
    )
    db.session.add(ev)
    db.session.flush()

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="evidence_registered",
        description=f"Registered evidence '{ev.title}' (v{ev.version}).",
        is_system_generated=False,
        metadata={"evidence_id": ev.id, "version": ev.version},
    )
    db.session.commit()

    record_audit_event(
        action="investigation.evidence_registered",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="evidence_record",
        resource_id=str(ev.id),
        details={"investigation_id": inv.id, "version": ev.version},
    )
    return _serialize_evidence(ev)


def get_evidence_file_path(user: User, inv_id: int, ev_id: int) -> tuple[Path, str, str]:
    inv = _get_authorized_investigation(user, inv_id)
    ev = EvidenceRecord.query.filter_by(id=ev_id, investigation_id=inv.id).first()
    if ev is None or not ev.file_path:
        raise InvestigationServiceError("Evidence file not found.", 404)
    path = Path(ev.file_path).resolve()
    if not path.exists() or not path.is_file():
        raise InvestigationServiceError("Stored evidence file missing.", 404)
    return path, ev.mime_type or "application/octet-stream", path.name


def review_evidence(
    user: User,
    inv_id: int,
    ev_id: int,
    *,
    new_status: str,
    review_note: str | None = None,
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if new_status not in EVIDENCE_STATUSES:
        raise InvestigationServiceError(f"Invalid evidence status '{new_status}'.", 400)
    ev = EvidenceRecord.query.filter_by(id=ev_id, investigation_id=inv.id).first()
    if ev is None:
        raise InvestigationServiceError("Evidence record not found.", 404)
    if new_status in ("verified", "rejected") and (not review_note or not review_note.strip()):
        raise InvestigationServiceError("A review_note is required to verify or reject evidence.", 400)

    ev.evidence_status = new_status
    ev.is_verified = new_status == "verified"
    ev.reviewed_by_id = user.id
    ev.reviewed_at = utc_now()
    if review_note:
        ev.review_note = review_note.strip()

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="evidence_reviewed",
        description=f"Evidence '{ev.title}' marked {new_status}.",
        is_system_generated=False,
        metadata={"evidence_id": ev.id, "evidence_status": new_status},
    )

    if ev.recorded_by_id and ev.recorded_by_id != user.id:
        create_notification(
            recipient_id=ev.recorded_by_id,
            claim_id=inv.claim_id,
            notification_type=f"evidence_{new_status}",
            title=f"Evidence {new_status.replace('_', ' ').title()}: {ev.title}",
            message=f"Evidence #{ev.id} on investigation #{inv.id} was marked {new_status}.",
        )

    db.session.commit()
    record_audit_event(
        action="investigation.evidence_reviewed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="evidence_record",
        resource_id=str(ev.id),
        details={"investigation_id": inv.id, "evidence_status": new_status},
    )
    return _serialize_evidence(ev)


def create_finding(
    user: User,
    inv_id: int,
    *,
    title: str,
    finding_category: str,
    severity: str,
    disposition: str,
    rationale: str,
    supporting_evidence_ids: list[int],
    related_signal_ids: list[int] | None = None,
    submit_for_review: bool = False,
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if severity not in RISK_CATEGORIES:
        raise InvestigationServiceError("Invalid severity.", 400)
    if not title.strip() or not rationale.strip():
        raise InvestigationServiceError("Finding title and rationale are required.", 400)
    if not supporting_evidence_ids:
        raise InvestigationServiceError(
            "At least one supporting_evidence_id is required to create a finding.", 400
        )

    valid_ev_ids = {
        e.id
        for e in EvidenceRecord.query.filter(
            EvidenceRecord.investigation_id == inv.id,
            EvidenceRecord.id.in_(supporting_evidence_ids),
        ).all()
    }
    if len(valid_ev_ids) != len(set(supporting_evidence_ids)):
        raise InvestigationServiceError(
            "All supporting_evidence_ids must belong to this investigation.", 400
        )

    status = "under_review" if submit_for_review else "draft"
    finding = InvestigationFinding(
        investigation_id=inv.id,
        author_id=user.id,
        title=title.strip()[:200],
        finding_category=finding_category.strip(),
        severity=severity,
        disposition=disposition.strip(),
        finding_status=status,
        rationale=rationale.strip(),
        supporting_evidence_ids_json=json.dumps(sorted(valid_ev_ids)),
        related_signal_ids_json=json.dumps(related_signal_ids or []),
    )
    db.session.add(finding)
    db.session.flush()

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="finding_created",
        description=f"Created finding '{finding.title}' ({status}).",
        is_system_generated=False,
        metadata={"finding_id": finding.id, "finding_status": status},
    )
    db.session.commit()

    record_audit_event(
        action="investigation.finding_created",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation_finding",
        resource_id=str(finding.id),
        details={"investigation_id": inv.id, "finding_status": status},
    )
    return _serialize_finding(finding)


def review_finding(
    user: User,
    inv_id: int,
    finding_id: int,
    *,
    finding_status: str,
    review_reason: str,
) -> dict[str, Any]:
    if user.role != "admin":
        raise InvestigationServiceError("Only Admins can confirm or dismiss formal findings.", 403)
    inv = _get_authorized_investigation(user, inv_id)
    if finding_status not in FINDING_STATUSES:
        raise InvestigationServiceError("Invalid finding_status.", 400)
    if not review_reason or not review_reason.strip():
        raise InvestigationServiceError("A review_reason is required when reviewing a finding.", 400)

    finding = InvestigationFinding.query.filter_by(
        id=finding_id, investigation_id=inv.id
    ).first()
    if finding is None:
        raise InvestigationServiceError("Finding not found.", 404)

    finding.finding_status = finding_status
    finding.review_reason = review_reason.strip()
    finding.approved_by_id = user.id
    finding.approved_at = utc_now()

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="finding_reviewed",
        description=f"Finding '{finding.title}' marked {finding_status}: {finding.review_reason}",
        is_system_generated=False,
        metadata={"finding_id": finding.id, "finding_status": finding_status},
    )

    if finding.author_id and finding.author_id != user.id:
        create_notification(
            recipient_id=finding.author_id,
            claim_id=inv.claim_id,
            notification_type=f"finding_{finding_status}",
            title=f"Finding {finding_status.title()}: {finding.title}",
            message=f"Your finding on investigation #{inv.id} was marked {finding_status}.",
        )

    db.session.commit()
    record_audit_event(
        action="investigation.finding_reviewed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="investigation_finding",
        resource_id=str(finding.id),
        details={"investigation_id": inv.id, "finding_status": finding_status},
    )
    return _serialize_finding(finding)


def add_investigation_note(
    user: User,
    inv_id: int,
    *,
    content: str,
    note_type: str = "general",
    is_internal: bool = True,
    parent_note_id: int | None = None,
) -> dict[str, Any]:
    inv = _get_authorized_investigation(user, inv_id)
    if not content or not content.strip():
        raise InvestigationServiceError("Note content cannot be empty.", 400)

    rev = 1
    if parent_note_id is not None:
        parent = InvestigationNote.query.filter_by(
            id=parent_note_id, investigation_id=inv.id
        ).first()
        if parent is None:
            raise InvestigationServiceError("Parent note not found.", 404)
        rev = parent.revision_number + 1

    note = InvestigationNote(
        investigation_id=inv.id,
        author_id=user.id,
        note_type=note_type.strip() or "general",
        content=content.strip(),
        is_internal=bool(is_internal),
        revision_number=rev,
        parent_note_id=parent_note_id,
    )
    db.session.add(note)
    db.session.flush()

    _add_activity(
        inv.id,
        actor_id=user.id,
        activity_type="note_added",
        description=f"Added {note.note_type} note (rev {rev}).",
        is_system_generated=False,
        metadata={"note_id": note.id, "revision_number": rev},
    )
    db.session.commit()
    return _serialize_note(note)


def build_investigation_report(user: User, inv_id: int) -> dict[str, Any]:
    detail = get_investigation_detail(user, inv_id)
    inv = _get_authorized_investigation(user, inv_id)
    claim = inv.claim

    assessment = (
        RiskAssessment.query.filter_by(claim_id=claim.id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .first()
    )
    rule_signals = []
    anomaly_signals = []
    if assessment:
        for sig in DetectionSignal.query.filter_by(risk_assessment_id=assessment.id).all():
            item = {
                "id": sig.id,
                "signal_code": sig.signal_code,
                "signal_name": sig.signal_name,
                "score": float(sig.score),
                "severity": sig.severity,
                "explanation": sig.explanation,
            }
            if sig.engine_type == "anomaly":
                anomaly_signals.append(item)
            else:
                rule_signals.append(item)

    latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    graph_findings = []
    if latest_run:
        for gf in latest_run.findings:
            if claim.id in _parse_json_safe(gf.related_claim_ids_json, []):
                graph_findings.append(
                    {
                        "finding_uid": gf.finding_uid,
                        "pattern_type": gf.pattern_type,
                        "risk_category": gf.risk_category,
                        "network_score": float(gf.network_score),
                        "explanation": gf.explanation,
                    }
                )

    docs = ClaimDocument.query.filter_by(claim_id=claim.id, is_deleted=False).all()
    inconsistencies = DocumentInconsistency.query.filter_by(claim_id=claim.id).all()
    hypotheses = AIHypothesis.query.filter_by(claim_id=claim.id).all()

    return {
        "generated_at": utc_now().isoformat(),
        "investigation": detail["investigation"],
        "claim": {
            "id": claim.id,
            "claim_number": claim.claim_number,
            "status": claim.status,
            "total_billed_amount": float(claim.total_billed_amount),
            "length_of_stay_days": claim.length_of_stay_days,
            "primary_diagnosis_code": claim.primary_diagnosis_code,
            "patient_ref": claim.patient.external_patient_ref if claim.patient else None,
            "hospital_name": claim.hospital.name if claim.hospital else None,
        },
        "assignments": detail["assignments"],
        "timeline": detail["activities"],
        "verified_evidence": [e for e in detail["evidence"] if e["is_verified"]],
        "all_evidence": detail["evidence"],
        "findings": detail["findings"],
        "rule_detection_results": rule_signals,
        "ml_anomaly_results": anomaly_signals,
        "graph_analysis_findings": graph_findings,
        "document_intelligence": {
            "documents": [
                {
                    "id": d.id,
                    "filename": d.original_filename,
                    "document_type": d.document_type,
                    "processing_status": d.processing_status,
                }
                for d in docs
            ],
            "inconsistencies": [
                {
                    "finding_uid": i.finding_uid,
                    "category": i.finding_category,
                    "severity": i.severity,
                    "explanation": i.explanation,
                    "resolution_status": i.resolution_status,
                }
                for i in inconsistencies
            ],
        },
        "ai_generated_hypotheses_and_recommendations": [
            {
                "entry_type": h.entry_type,
                "content": h.content,
                "requires_verification": h.requires_verification,
            }
            for h in hypotheses
        ],
        "report_integrity_notice": (
            "Verified evidence and investigator-confirmed findings are strictly separated from "
            "AI-generated hypotheses and detection signals. This report does not constitute an "
            "automated fraud determination."
        ),
    }


def render_investigation_report_pdf(report: dict[str, Any]) -> bytes:
    """Render a clean PDF summary of the investigation report using PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page()
    inv = report["investigation"]
    claim = report["claim"]
    lines = [
        f"TruClaim Investigation Report — {claim['claim_number']}",
        f"Generated: {report['generated_at']}",
        f"Investigation #{inv['id']} | Status: {inv['status']} | Priority: {inv['priority']}",
        f"Patient Ref: {claim['patient_ref']} | Hospital: {claim['hospital_name']}",
        f"Total Billed: ${claim['total_billed_amount']:.2f} | LOS: {claim['length_of_stay_days']} days",
        "",
        f"Verified Evidence Count: {len(report['verified_evidence'])}",
        f"Formal Findings Count: {len(report['findings'])}",
        f"Rule Signals: {len(report['rule_detection_results'])} | ML Anomalies: {len(report['ml_anomaly_results'])}",
        f"Graph Findings: {len(report['graph_analysis_findings'])} | Doc Inconsistencies: {len(report['document_intelligence']['inconsistencies'])}",
        "",
        "Formal Findings:",
    ]
    for f in report["findings"][:10]:
        lines.append(f"- [{f['finding_status']}] {f['title']} ({f['severity']}): {f['rationale'][:120]}")
    lines.append("")
    lines.append(f"Conclusion Summary: {inv.get('completion_summary') or 'Pending completion'}")
    lines.append("")
    lines.append(report["report_integrity_notice"])

    y = 54
    for line in lines:
        page.insert_text((48, y), line[:105], fontsize=10)
        y += 16
        if y > 760:
            page = doc.new_page()
            y = 54

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
