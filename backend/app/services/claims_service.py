"""Hospitalization claims management service with strict RBAC and auditability."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from typing import Any
import uuid

from sqlalchemy import asc, desc
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (
    CLAIM_STATUSES,
    ClaimDocument,
    ClaimItem,
    ClaimProviderLink,
    ClaimStatusHistory,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Investigation,
    InvestigationActivity,
    InvestigationAssignment,
    Notification,
    Patient,
    RiskAssessment,
    User,
)
from app.services.audit_service import record_audit_event

VALID_CLAIM_TRANSITIONS: dict[str, set[str]] = {
    "submitted": {"under_review", "flagged", "rejected", "closed"},
    "under_review": {"flagged", "escalated", "approved", "rejected", "closed"},
    "flagged": {"under_review", "escalated", "approved", "rejected", "closed"},
    "escalated": {"under_review", "approved", "rejected", "closed"},
    "approved": {"closed"},
    "rejected": {"closed"},
    "closed": set(),
}

INVESTIGATOR_ALLOWED_TARGET_STATUSES = {"under_review", "flagged", "escalated"}

PROTECTED_CLAIM_FIELDS = {"id", "claim_number", "status", "created_at", "updated_at", "is_synthetic"}


class ClaimServiceError(Exception):
    """Domain error with HTTP status and machine-readable error code."""

    def __init__(self, status_code: int, error: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error = error
        self.message = message


def _parse_iso_datetime(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ClaimServiceError(400, "validation_error", f"'{field_name}' must be an ISO-8601 date/time string.")
    raw = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ClaimServiceError(400, "validation_error", f"Invalid ISO-8601 format for '{field_name}'.") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _parse_decimal(value: Any, field_name: str, *, allow_none: bool = False) -> Decimal | None:
    if value is None:
        if allow_none:
            return None
        raise ClaimServiceError(400, "validation_error", f"'{field_name}' is required.")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ClaimServiceError(400, "validation_error", f"'{field_name}' must be a valid decimal amount.") from exc
    if dec < 0:
        raise ClaimServiceError(400, "validation_error", f"'{field_name}' cannot be negative.")
    return dec.quantize(Decimal("0.01"))


def _generate_claim_number() -> str:
    year = datetime.now(timezone.utc).year
    suffix = uuid.uuid4().hex[:6].upper()
    return f"CLM-{year}-{suffix}"


def _get_allowed_transitions(current_status: str, role: str) -> list[str]:
    targets = VALID_CLAIM_TRANSITIONS.get(current_status, set())
    if role == "investigator":
        targets = targets & INVESTIGATOR_ALLOWED_TARGET_STATUSES
    return sorted(targets)


def _ensure_claim_access(claim: HospitalizationClaim, user: User) -> None:
    if user.role == "admin":
        return
    if (
        claim.investigation is None
        or claim.investigation.assigned_investigator_id != user.id
    ):
        raise ClaimServiceError(
            403,
            "forbidden",
            "You are only authorized to access claims assigned to you.",
        )


def _serialize_claim_summary(
    claim: HospitalizationClaim,
    latest_risk: RiskAssessment | None,
    investigator_map: dict[int, User],
) -> dict[str, Any]:
    assigned_inv: dict[str, Any] | None = None
    if claim.investigation and claim.investigation.assigned_investigator_id:
        inv_user = investigator_map.get(claim.investigation.assigned_investigator_id)
        if inv_user:
            assigned_inv = {"id": inv_user.id, "full_name": inv_user.full_name}

    return {
        "id": claim.id,
        "claim_number": claim.claim_number,
        "patient_ref": claim.patient.external_patient_ref if claim.patient else None,
        "hospital": (
            {"id": claim.hospital.id, "name": claim.hospital.name, "hospital_code": claim.hospital.hospital_code}
            if claim.hospital
            else None
        ),
        "admission_date": claim.admission_date.isoformat() if claim.admission_date else None,
        "discharge_date": claim.discharge_date.isoformat() if claim.discharge_date else None,
        "length_of_stay_days": claim.length_of_stay_days,
        "primary_diagnosis_code": claim.primary_diagnosis_code,
        "total_billed_amount": f"{claim.total_billed_amount:.2f}",
        "status": claim.status,
        "risk_category": latest_risk.risk_category if latest_risk else None,
        "overall_score": f"{latest_risk.overall_score:.2f}" if latest_risk else None,
        "assigned_investigator": assigned_inv,
        "updated_at": claim.updated_at.isoformat() if claim.updated_at else None,
    }


def list_claims(
    *,
    user: User,
    search: str = "",
    status: str = "",
    risk_category: str = "",
    hospital_id: int | None = None,
    provider_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    sort_by: str = "updated_at",
    sort_dir: str = "desc",
    page: int = 1,
    per_page: int = 10,
) -> dict[str, Any]:
    """List hospitalization claims with filtering, sorting, pagination, and RBAC scoping."""
    query = HospitalizationClaim.query.options(
        joinedload(HospitalizationClaim.patient),
        joinedload(HospitalizationClaim.hospital),
        joinedload(HospitalizationClaim.investigation),
    )

    if user.role != "admin":
        query = query.join(
            Investigation, Investigation.claim_id == HospitalizationClaim.id
        ).filter(Investigation.assigned_investigator_id == user.id)

    if search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(HospitalizationClaim.claim_number.ilike(term))

    if status.strip():
        if status not in CLAIM_STATUSES:
            raise ClaimServiceError(400, "validation_error", f"Unsupported claim status '{status}'.")
        query = query.filter(HospitalizationClaim.status == status)

    if hospital_id is not None:
        query = query.filter(HospitalizationClaim.hospital_id == hospital_id)

    if provider_id is not None:
        query = query.join(
            ClaimProviderLink, ClaimProviderLink.claim_id == HospitalizationClaim.id
        ).filter(ClaimProviderLink.provider_id == provider_id)

    if date_from.strip():
        dt_from = _parse_iso_datetime(date_from, "date_from")
        query = query.filter(HospitalizationClaim.admission_date >= dt_from)

    if date_to.strip():
        dt_to = _parse_iso_datetime(date_to, "date_to")
        query = query.filter(HospitalizationClaim.admission_date <= dt_to)

    if risk_category.strip():
        query = query.join(
            RiskAssessment, RiskAssessment.claim_id == HospitalizationClaim.id
        ).filter(RiskAssessment.risk_category == risk_category.strip())

    sort_columns = {
        "updated_at": HospitalizationClaim.updated_at,
        "created_at": HospitalizationClaim.created_at,
        "admission_date": HospitalizationClaim.admission_date,
        "total_billed_amount": HospitalizationClaim.total_billed_amount,
        "claim_number": HospitalizationClaim.claim_number,
    }
    sort_col = sort_columns.get(sort_by, HospitalizationClaim.updated_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc
    query = query.order_by(order_fn(sort_col), desc(HospitalizationClaim.id))

    page = max(1, page)
    per_page = min(max(1, per_page), 50)
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    claims_list: list[HospitalizationClaim] = pagination.items
    claim_ids = [c.id for c in claims_list]

    latest_risk_map: dict[int, RiskAssessment] = {}
    if claim_ids:
        risks = (
            RiskAssessment.query.filter(RiskAssessment.claim_id.in_(claim_ids))
            .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
            .all()
        )
        for r in risks:
            latest_risk_map.setdefault(r.claim_id, r)

    inv_user_ids = {
        c.investigation.assigned_investigator_id
        for c in claims_list
        if c.investigation and c.investigation.assigned_investigator_id
    }
    investigator_map: dict[int, User] = {}
    if inv_user_ids:
        for u in User.query.filter(User.id.in_(inv_user_ids)).all():
            investigator_map[u.id] = u

    return {
        "claims": [
            _serialize_claim_summary(c, latest_risk_map.get(c.id), investigator_map)
            for c in claims_list
        ],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "total_pages": pagination.pages,
        },
    }


def get_claim_details(*, claim_id: int, user: User) -> dict[str, Any]:
    """Retrieve complete 12-section claim workspace payload with RBAC enforcement."""
    claim: HospitalizationClaim | None = (
        HospitalizationClaim.query.options(
            joinedload(HospitalizationClaim.patient),
            joinedload(HospitalizationClaim.hospital),
            joinedload(HospitalizationClaim.policy),
            selectinload(HospitalizationClaim.items),
            selectinload(HospitalizationClaim.provider_links).joinedload(
                ClaimProviderLink.provider
            ),
            selectinload(HospitalizationClaim.status_history),
            selectinload(HospitalizationClaim.documents),
            joinedload(HospitalizationClaim.investigation),
        )
        .filter_by(id=claim_id)
        .first()
    )
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    _ensure_claim_access(claim, user)

    latest_risk: RiskAssessment | None = (
        RiskAssessment.query.options(selectinload(RiskAssessment.signals))
        .filter_by(claim_id=claim.id)
        .order_by(RiskAssessment.assessed_at.desc(), RiskAssessment.id.desc())
        .first()
    )

    user_ids: set[int] = set()
    for hist in claim.status_history:
        if hist.changed_by_id:
            user_ids.add(hist.changed_by_id)
    if claim.investigation and claim.investigation.assigned_investigator_id:
        user_ids.add(claim.investigation.assigned_investigator_id)
    user_map: dict[int, User] = (
        {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )

    secondary_dx = []
    if claim.secondary_diagnosis_codes_json:
        try:
            secondary_dx = json.loads(claim.secondary_diagnosis_codes_json)
        except json.JSONDecodeError:
            secondary_dx = []

    procedures = []
    if claim.procedure_codes_json:
        try:
            procedures = json.loads(claim.procedure_codes_json)
        except json.JSONDecodeError:
            procedures = []

    assigned_inv_data: dict[str, Any] | None = None
    if claim.investigation:
        inv_user = (
            user_map.get(claim.investigation.assigned_investigator_id)
            if claim.investigation.assigned_investigator_id
            else None
        )
        assigned_inv_data = {
            "investigation_id": claim.investigation.id,
            "status": claim.investigation.status,
            "priority": claim.investigation.priority,
            "escalated_to_admin": claim.investigation.escalated_to_admin,
            "opened_at": claim.investigation.opened_at.isoformat()
            if claim.investigation.opened_at
            else None,
            "assigned_investigator": (
                {"id": inv_user.id, "full_name": inv_user.full_name, "email": inv_user.email}
                if inv_user
                else None
            ),
        }

    return {
        "claim": {
            "id": claim.id,
            "claim_number": claim.claim_number,
            "status": claim.status,
            "allowed_transitions": _get_allowed_transitions(claim.status, user.role),
            "is_synthetic": claim.is_synthetic,
            "created_at": claim.created_at.isoformat() if claim.created_at else None,
            "updated_at": claim.updated_at.isoformat() if claim.updated_at else None,
            "patient": claim.patient.to_safe_dict() if claim.patient else None,
            "hospital": (
                {
                    "id": claim.hospital.id,
                    "hospital_code": claim.hospital.hospital_code,
                    "name": claim.hospital.name,
                    "facility_type": claim.hospital.facility_type,
                    "city": claim.hospital.city,
                    "region": claim.hospital.region,
                }
                if claim.hospital
                else None
            ),
            "providers": [
                {
                    "id": link.provider.id,
                    "provider_code": link.provider.provider_code,
                    "full_name": link.provider.full_name,
                    "specialty": link.provider.specialty,
                    "provider_role": link.provider_role,
                }
                for link in claim.provider_links
                if link.provider
            ],
            "hospitalization": {
                "admission_date": claim.admission_date.isoformat(),
                "discharge_date": claim.discharge_date.isoformat(),
                "length_of_stay_days": claim.length_of_stay_days,
                "admission_type": claim.admission_type,
                "primary_diagnosis_code": claim.primary_diagnosis_code,
                "secondary_diagnosis_codes": secondary_dx,
                "procedure_codes": procedures,
            },
            "financials": {
                "total_billed_amount": f"{claim.total_billed_amount:.2f}",
                "approved_amount": (
                    f"{claim.approved_amount:.2f}" if claim.approved_amount is not None else None
                ),
                "policy": (
                    {
                        "id": claim.policy.id,
                        "policy_number": claim.policy.policy_number,
                        "insurer_name": claim.policy.insurer_name,
                        "plan_type": claim.policy.plan_type,
                        "coverage_limit": f"{claim.policy.coverage_limit:.2f}",
                    }
                    if claim.policy
                    else None
                ),
            },
            "items": [
                {
                    "id": item.id,
                    "item_code": item.item_code,
                    "category": item.category,
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit_price": f"{item.unit_price:.2f}",
                    "total_price": f"{item.total_price:.2f}",
                }
                for item in claim.items
            ],
            "status_history": [
                {
                    "id": hist.id,
                    "previous_status": hist.previous_status,
                    "new_status": hist.new_status,
                    "reason": hist.reason,
                    "changed_at": hist.changed_at.isoformat() if hist.changed_at else None,
                    "changed_by": (
                        {
                            "id": user_map[hist.changed_by_id].id,
                            "full_name": user_map[hist.changed_by_id].full_name,
                            "role": user_map[hist.changed_by_id].role,
                        }
                        if hist.changed_by_id and hist.changed_by_id in user_map
                        else None
                    ),
                }
                for hist in claim.status_history
            ],
            "investigation_assignment": assigned_inv_data,
            "documents": [
                {
                    "id": doc.id,
                    "document_type": doc.document_type,
                    "original_filename": doc.original_filename,
                    "mime_type": doc.mime_type,
                    "file_size_bytes": doc.file_size_bytes,
                    "processing_status": doc.processing_status,
                    "created_at": doc.created_at.isoformat() if doc.created_at else None,
                }
                for doc in claim.documents
                if not doc.is_deleted
            ],
            "risk_assessment": (
                {
                    "id": latest_risk.id,
                    "overall_score": f"{latest_risk.overall_score:.2f}",
                    "risk_category": latest_risk.risk_category,
                    "model_confidence": (
                        f"{latest_risk.model_confidence:.4f}"
                        if latest_risk.model_confidence is not None
                        else None
                    ),
                    "explanation_summary": latest_risk.explanation_summary,
                    "assessed_at": latest_risk.assessed_at.isoformat(),
                }
                if latest_risk
                else None
            ),
            "detection_signals": (
                [
                    {
                        "id": sig.id,
                        "engine_type": sig.engine_type,
                        "signal_code": sig.signal_code,
                        "signal_name": sig.signal_name,
                        "score": f"{sig.score:.2f}",
                        "severity": sig.severity,
                        "explanation": sig.explanation,
                        **(
                            json.loads(sig.evidence_ref_json)
                            if sig.evidence_ref_json
                            else {}
                        ),
                    }
                    for sig in latest_risk.signals
                    if sig.engine_type == "rule"
                ]
                if latest_risk
                else []
            ),
            "anomaly_assessment": (
                next(
                    (
                        {
                            "signal_id": sig.id,
                            "engine_type": sig.engine_type,
                            "severity": sig.severity,
                            "explanation_summary": sig.explanation,
                            "evaluated_at": sig.created_at.isoformat() if sig.created_at else None,
                            **(
                                json.loads(sig.evidence_ref_json)
                                if sig.evidence_ref_json
                                else {}
                            ),
                        }
                        for sig in latest_risk.signals
                        if sig.engine_type == "anomaly"
                    ),
                    None,
                )
                if latest_risk
                else None
            ),
        }
    }


def create_claim(*, data: dict[str, Any], actor: User) -> dict[str, Any]:
    """Create a new hospitalization claim with full validation, duplicate check, and audit."""
    patient_id = data.get("patient_id")
    hospital_id = data.get("hospital_id")
    policy_id = data.get("policy_id")

    if not isinstance(patient_id, int) or not isinstance(hospital_id, int):
        raise ClaimServiceError(400, "validation_error", "'patient_id' and 'hospital_id' must be valid integers.")

    patient = db.session.get(Patient, patient_id)
    if patient is None or patient.is_deleted:
        raise ClaimServiceError(404, "patient_not_found", "Referenced patient was not found.")

    hospital = db.session.get(Hospital, hospital_id)
    if hospital is None or not hospital.is_active:
        raise ClaimServiceError(404, "hospital_not_found", "Referenced hospital was not found.")

    if policy_id is not None:
        if not isinstance(policy_id, int):
            raise ClaimServiceError(400, "validation_error", "'policy_id' must be an integer.")
        policy = db.session.get(InsurancePolicy, policy_id)
        if policy is None or policy.patient_id != patient.id:
            raise ClaimServiceError(400, "invalid_policy", "Referenced policy does not belong to the selected patient.")

    admission_dt = _parse_iso_datetime(data.get("admission_date"), "admission_date")
    discharge_dt = _parse_iso_datetime(data.get("discharge_date"), "discharge_date")
    if discharge_dt < admission_dt:
        raise ClaimServiceError(400, "validation_error", "Discharge date cannot precede admission date.")

    los_days = (discharge_dt.date() - admission_dt.date()).days
    admission_type = str(data.get("admission_type") or "emergency").strip().lower()
    primary_dx = str(data.get("primary_diagnosis_code") or "").strip().upper()
    if not primary_dx:
        raise ClaimServiceError(400, "validation_error", "'primary_diagnosis_code' is required.")

    total_billed = _parse_decimal(data.get("total_billed_amount"), "total_billed_amount")
    assert total_billed is not None

    # Duplicate submission protection
    duplicate = HospitalizationClaim.query.filter_by(
        patient_id=patient.id,
        hospital_id=hospital.id,
        admission_date=admission_dt,
        discharge_date=discharge_dt,
        primary_diagnosis_code=primary_dx,
    ).first()
    if duplicate is not None:
        raise ClaimServiceError(
            409,
            "duplicate_claim",
            f"A matching hospitalization claim ({duplicate.claim_number}) already exists.",
        )

    secondary_dx = data.get("secondary_diagnosis_codes") or []
    procedures = data.get("procedure_codes") or []

    claim = HospitalizationClaim(
        claim_number=_generate_claim_number(),
        patient_id=patient.id,
        hospital_id=hospital.id,
        policy_id=policy_id,
        admission_date=admission_dt,
        discharge_date=discharge_dt,
        length_of_stay_days=los_days,
        admission_type=admission_type,
        primary_diagnosis_code=primary_dx,
        secondary_diagnosis_codes_json=json.dumps(secondary_dx) if secondary_dx else None,
        procedure_codes_json=json.dumps(procedures) if procedures else None,
        total_billed_amount=total_billed,
        status="submitted",
        is_synthetic=True,
    )
    db.session.add(claim)
    db.session.flush()

    # Optional provider links
    for link_data in data.get("provider_links") or []:
        if not isinstance(link_data, dict):
            raise ClaimServiceError(400, "validation_error", "Invalid provider_links entry.")
        prov_id = link_data.get("provider_id")
        prov_role = str(link_data.get("provider_role") or "attending").strip().lower()
        provider = db.session.get(HealthcareProvider, prov_id) if isinstance(prov_id, int) else None
        if provider is None:
            raise ClaimServiceError(404, "provider_not_found", f"Provider {prov_id} not found.")
        db.session.add(
            ClaimProviderLink(claim_id=claim.id, provider_id=provider.id, provider_role=prov_role)
        )

    # Optional claim items
    for item_data in data.get("items") or []:
        if not isinstance(item_data, dict):
            raise ClaimServiceError(400, "validation_error", "Invalid claim item entry.")
        qty = item_data.get("quantity", 1)
        if not isinstance(qty, int) or qty <= 0:
            raise ClaimServiceError(400, "validation_error", "Item quantity must be a positive integer.")
        unit_price = _parse_decimal(item_data.get("unit_price"), "unit_price")
        assert unit_price is not None
        db.session.add(
            ClaimItem(
                claim_id=claim.id,
                item_code=str(item_data.get("item_code") or "ITEM").strip(),
                category=str(item_data.get("category") or "hospital_service").strip(),
                description=str(item_data.get("description") or "Inpatient service").strip(),
                quantity=qty,
                unit_price=unit_price,
                total_price=(unit_price * qty).quantize(Decimal("0.01")),
            )
        )

    db.session.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            previous_status=None,
            new_status="submitted",
            changed_by_id=actor.id,
            reason="Initial hospitalization claim submission",
        )
    )
    record_audit_event(
        action="claim.created",
        resource_type="claim",
        resource_id=claim.id,
        actor_id=actor.id,
        actor_role=actor.role,
        details={"claim_number": claim.claim_number, "total_billed_amount": str(total_billed)},
        commit=False,
    )
    db.session.commit()
    return get_claim_details(claim_id=claim.id, user=actor)


def update_claim(*, claim_id: int, data: dict[str, Any], actor: User) -> dict[str, Any]:
    """Update permitted hospitalization claim fields while protecting audit/system fields."""
    attempted_protected = set(data.keys()) & PROTECTED_CLAIM_FIELDS
    if attempted_protected:
        raise ClaimServiceError(
            400,
            "protected_field",
            f"Protected fields cannot be modified directly: {', '.join(sorted(attempted_protected))}.",
        )

    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    changes: dict[str, Any] = {}

    new_adm = _parse_iso_datetime(data["admission_date"], "admission_date") if "admission_date" in data else claim.admission_date
    new_dis = _parse_iso_datetime(data["discharge_date"], "discharge_date") if "discharge_date" in data else claim.discharge_date
    if new_dis < new_adm:
        raise ClaimServiceError(400, "validation_error", "Discharge date cannot precede admission date.")

    if "admission_date" in data or "discharge_date" in data:
        claim.admission_date = new_adm
        claim.discharge_date = new_dis
        claim.length_of_stay_days = (new_dis.date() - new_adm.date()).days
        changes["admission_date"] = new_adm.isoformat()
        changes["discharge_date"] = new_dis.isoformat()

    if "admission_type" in data:
        claim.admission_type = str(data["admission_type"]).strip().lower()
        changes["admission_type"] = claim.admission_type

    if "primary_diagnosis_code" in data:
        dx = str(data["primary_diagnosis_code"] or "").strip().upper()
        if not dx:
            raise ClaimServiceError(400, "validation_error", "'primary_diagnosis_code' cannot be empty.")
        claim.primary_diagnosis_code = dx
        changes["primary_diagnosis_code"] = dx

    if "total_billed_amount" in data:
        billed = _parse_decimal(data["total_billed_amount"], "total_billed_amount")
        assert billed is not None
        claim.total_billed_amount = billed
        changes["total_billed_amount"] = str(billed)

    if "approved_amount" in data:
        approved = _parse_decimal(data["approved_amount"], "approved_amount", allow_none=True)
        claim.approved_amount = approved
        changes["approved_amount"] = str(approved) if approved is not None else None

    if changes:
        record_audit_event(
            action="claim.updated",
            resource_type="claim",
            resource_id=claim.id,
            actor_id=actor.id,
            actor_role=actor.role,
            details={"updated_fields": changes},
            commit=False,
        )
        db.session.commit()

    return get_claim_details(claim_id=claim.id, user=actor)


def transition_claim_status(
    *, claim_id: int, new_status: str, reason: str, actor: User
) -> dict[str, Any]:
    """Execute a validated claim status transition and record history + audit log."""
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    _ensure_claim_access(claim, actor)

    target = new_status.strip().lower()
    if target not in CLAIM_STATUSES:
        raise ClaimServiceError(400, "validation_error", f"Unsupported claim status '{target}'.")

    allowed = _get_allowed_transitions(claim.status, actor.role)
    if target not in allowed:
        raise ClaimServiceError(
            400 if target in VALID_CLAIM_TRANSITIONS.get(claim.status, set()) else 400,
            "invalid_transition",
            f"Transition from '{claim.status}' to '{target}' is not permitted for your role.",
        )

    clean_reason = reason.strip()
    if not clean_reason:
        raise ClaimServiceError(400, "validation_error", "A reason is required for status transitions.")

    previous_status = claim.status
    claim.status = target

    db.session.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            previous_status=previous_status,
            new_status=target,
            changed_by_id=actor.id,
            reason=clean_reason,
        )
    )
    record_audit_event(
        action="claim.status_updated",
        resource_type="claim",
        resource_id=claim.id,
        actor_id=actor.id,
        actor_role=actor.role,
        details={"previous_status": previous_status, "new_status": target, "reason": clean_reason},
        commit=False,
    )
    db.session.commit()
    return get_claim_details(claim_id=claim.id, user=actor)


def assign_claim_investigator(
    *, claim_id: int, investigator_id: int, actor: User, priority: str = "medium"
) -> dict[str, Any]:
    """Assign or reassign an active investigator to a claim's investigation case."""
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise ClaimServiceError(404, "not_found", "Hospitalization claim not found.")

    investigator = db.session.get(User, investigator_id)
    if investigator is None or not investigator.is_active or investigator.role != "investigator":
        raise ClaimServiceError(
            400,
            "invalid_investigator",
            "Target user must be an active Investigator account.",
        )

    now = datetime.now(timezone.utc)
    investigation = claim.investigation
    action_name = "claim.reassigned" if investigation else "claim.assigned"

    if investigation is None:
        investigation = Investigation(
            claim_id=claim.id,
            assigned_investigator_id=investigator.id,
            status="open",
            priority=priority if priority in ("low", "medium", "high", "critical") else "medium",
        )
        db.session.add(investigation)
        db.session.flush()
    else:
        for prior in investigation.assignments:
            if prior.is_active:
                prior.is_active = False
                prior.unassigned_at = now
        investigation.assigned_investigator_id = investigator.id

    db.session.add(
        InvestigationAssignment(
            investigation_id=investigation.id,
            investigator_id=investigator.id,
            assigned_by_id=actor.id,
            is_active=True,
        )
    )
    db.session.add(
        InvestigationActivity(
            investigation_id=investigation.id,
            actor_id=actor.id,
            activity_type=action_name,
            description=f"Claim {claim.claim_number} assigned to {investigator.full_name}.",
        )
    )
    db.session.add(
        Notification(
            recipient_id=investigator.id,
            claim_id=claim.id,
            notification_type="claim_assigned",
            title=f"Claim {claim.claim_number} Assigned",
            message=f"You have been assigned to investigate hospitalization claim {claim.claim_number}.",
        )
    )
    record_audit_event(
        action=action_name,
        resource_type="claim",
        resource_id=claim.id,
        actor_id=actor.id,
        actor_role=actor.role,
        details={"investigator_id": investigator.id, "investigation_id": investigation.id},
        commit=False,
    )
    db.session.commit()
    return get_claim_details(claim_id=claim.id, user=actor)


def get_claims_metadata(user: User) -> dict[str, Any]:
    """Return reference lists for claim filtering, creation, and assignment."""
    hospitals = Hospital.query.filter_by(is_active=True).order_by(Hospital.name.asc()).all()
    providers = HealthcareProvider.query.filter_by(is_active=True).order_by(HealthcareProvider.full_name.asc()).all()

    patients_data = []
    policies_data = []
    investigators_data = []

    if user.role == "admin":
        patients_data = [
            p.to_safe_dict()
            for p in Patient.query.filter_by(is_deleted=False).order_by(Patient.id.asc()).all()
        ]
        policies_data = [
            {
                "id": pol.id,
                "policy_number": pol.policy_number,
                "patient_id": pol.patient_id,
                "insurer_name": pol.insurer_name,
            }
            for pol in InsurancePolicy.query.order_by(InsurancePolicy.id.asc()).all()
        ]
        investigators_data = [
            {"id": u.id, "full_name": u.full_name, "email": u.email}
            for u in User.query.filter_by(role="investigator", is_active=True)
            .order_by(User.full_name.asc())
            .all()
        ]

    return {
        "hospitals": [
            {"id": h.id, "hospital_code": h.hospital_code, "name": h.name}
            for h in hospitals
        ],
        "providers": [
            {"id": p.id, "provider_code": p.provider_code, "full_name": p.full_name}
            for p in providers
        ],
        "patients": patients_data,
        "policies": policies_data,
        "investigators": investigators_data,
        "statuses": list(CLAIM_STATUSES),
    }
