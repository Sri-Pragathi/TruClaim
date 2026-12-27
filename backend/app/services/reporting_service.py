"""Service layer for Reporting Centre data retrieval, generation, history, and templates."""

from __future__ import annotations

from datetime import timedelta
import hashlib
import json
from pathlib import Path
from typing import Any
import uuid

from app.extensions import db
from app.models import (
    AIHypothesis,
    ClaimDocument,
    DetectionSignal,
    DocumentInconsistency,
    EvidenceRecord,
    GeneratedReport,
    GraphAnalysisRun,
    HospitalizationClaim,
    Investigation,
    InvestigationFinding,
    ReportTemplate,
    RiskAssessment,
    User,
)
from app.models.base import RISK_CATEGORIES, utc_now
from app.models.reporting import REPORT_CATEGORIES, REPORT_FORMATS
from app.services.audit_service import record_audit_event
from app.services.fraud_analytics_service import (
    AnalyticsServiceError,
    get_executive_analytics,
    get_provider_intelligence,
    parse_analytics_window,
)
from app.services.reporting_exporters import (
    export_report_csv,
    export_report_pdf,
    export_report_xlsx,
    sanitize_download_filename,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REPORTS_DIR = REPO_ROOT / "data" / "reports"
MAX_EXPORT_ROWS = 5000
RETENTION_DAYS = 7

ADMIN_ONLY_CATEGORIES = {
    "executive_analytics",
    "provider_intelligence",
    "investigator_performance",
}

CATEGORY_TITLES = {
    "claim_reports": "Claim Reports",
    "investigation_reports": "Investigation Reports",
    "evidence_reports": "Evidence Reports",
    "provider_intelligence": "Provider Intelligence Reports",
    "risk_assessment": "Risk Assessment Reports",
    "fraud_indicators": "Fraud Indicator Reports",
    "network_analysis": "Network Analysis Reports",
    "document_intelligence": "Document Intelligence Reports",
    "executive_analytics": "Executive Analytics Reports",
    "investigator_performance": "Investigator Performance Reports",
}

REPORT_INTEGRITY_NOTICE = (
    "Generated strictly from authorized TruClaim database records. Verified facts and "
    "investigator-reviewed findings are distinguished from AI-generated hypotheses and "
    "detection signals. CMS DE-SynPUF has no verified fraud labels; scores do not represent "
    "confirmed fraud probability."
)


class ReportingServiceError(Exception):
    """Domain error for Reporting Centre operations."""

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


def _authorized_claim_ids(user: User) -> set[int] | None:
    if user.role == "admin":
        return None
    return {
        cid
        for (cid,) in db.session.query(Investigation.claim_id)
        .filter(Investigation.assigned_investigator_id == user.id)
        .all()
    }


def _check_category_permission(user: User, category: str) -> None:
    if category not in REPORT_CATEGORIES:
        raise ReportingServiceError(
            f"Unsupported report category '{category}'.", 400
        )
    if category in ADMIN_ONLY_CATEGORIES and user.role != "admin":
        raise ReportingServiceError(
            f"Report category '{category}' requires Admin privileges.", 403
        )


def build_report_data(
    user: User,
    *,
    category: str,
    filters: dict[str, Any] | None = None,
    sections: list[str] | None = None,
) -> dict[str, Any]:
    """Retrieve authorized, verified database records for the requested report category."""
    _check_category_permission(user, category)
    flt = filters or {}

    try:
        window = parse_analytics_window(
            str(flt.get("range") or "all"),
            start_date=flt.get("start_date"),
            end_date=flt.get("end_date"),
        )
    except AnalyticsServiceError as exc:
        raise ReportingServiceError(exc.message, exc.status_code) from exc

    risk_cat = flt.get("risk_category")
    if risk_cat and risk_cat not in RISK_CATEGORIES:
        raise ReportingServiceError("Invalid risk_category filter.", 400)

    allowed_cids = _authorized_claim_ids(user)
    claim_id_filter = int(flt["claim_id"]) if flt.get("claim_id") else None
    inv_id_filter = int(flt["investigation_id"]) if flt.get("investigation_id") else None
    hospital_id_filter = int(flt["hospital_id"]) if flt.get("hospital_id") else None
    status_filter = flt.get("status") or None

    if allowed_cids is not None and claim_id_filter is not None and claim_id_filter not in allowed_cids:
        raise ReportingServiceError("You are not authorized to report on this claim.", 403)

    columns: list[str] = []
    rows: list[list[Any]] = []
    summary_metrics: dict[str, Any] = {}
    narrative_sections: list[tuple[str, list[str]]] = []

    if category == "claim_reports":
        q = HospitalizationClaim.query
        if allowed_cids is not None:
            q = q.filter(HospitalizationClaim.id.in_(allowed_cids)) if allowed_cids else q.filter(False)
        if claim_id_filter:
            q = q.filter(HospitalizationClaim.id == claim_id_filter)
        if hospital_id_filter:
            q = q.filter(HospitalizationClaim.hospital_id == hospital_id_filter)
        if status_filter:
            q = q.filter(HospitalizationClaim.status == status_filter)
        if window.start_dt is not None:
            q = q.filter(HospitalizationClaim.created_at >= window.start_dt)
        claims = q.order_by(HospitalizationClaim.id.desc()).limit(MAX_EXPORT_ROWS).all()
        columns = ["Claim ID", "Claim Number", "Patient Ref", "Hospital", "Status", "LOS Days", "Billed Amount"]
        rows = [
            [
                c.id,
                c.claim_number,
                c.patient.external_patient_ref if c.patient else "",
                c.hospital.name if c.hospital else "",
                c.status,
                c.length_of_stay_days,
                float(c.total_billed_amount),
            ]
            for c in claims
        ]
        summary_metrics = {
            "Claims Included": len(rows),
            "Total Billed ($)": round(sum(float(c.total_billed_amount) for c in claims), 2),
        }

    elif category == "investigation_reports":
        q = Investigation.query
        if user.role != "admin":
            q = q.filter(Investigation.assigned_investigator_id == user.id)
        if inv_id_filter:
            q = q.filter(Investigation.id == inv_id_filter)
        if status_filter:
            q = q.filter(Investigation.status == status_filter)
        invs = q.order_by(Investigation.id.desc()).limit(MAX_EXPORT_ROWS).all()
        columns = ["Investigation ID", "Claim Number", "Status", "Priority", "Due Date", "Completion Summary"]
        rows = [
            [
                i.id,
                i.claim.claim_number if i.claim else "",
                i.status,
                i.priority,
                i.due_date.isoformat() if i.due_date else "",
                i.completion_summary or "",
            ]
            for i in invs
        ]
        summary_metrics = {"Investigations Included": len(rows)}

    elif category == "evidence_reports":
        q = EvidenceRecord.query.join(Investigation)
        if user.role != "admin":
            q = q.filter(Investigation.assigned_investigator_id == user.id)
        if inv_id_filter:
            q = q.filter(EvidenceRecord.investigation_id == inv_id_filter)
        evs = q.order_by(EvidenceRecord.id.desc()).limit(MAX_EXPORT_ROWS).all()
        columns = ["Evidence ID", "Investigation ID", "Title", "Type", "Status", "Version", "Verified", "SHA256"]
        rows = [
            [e.id, e.investigation_id, e.title, e.evidence_type, e.evidence_status, e.version, e.is_verified, e.sha256_hash or ""]
            for e in evs
        ]
        summary_metrics = {
            "Evidence Items": len(rows),
            "Verified Items": sum(1 for e in evs if e.is_verified),
        }

    elif category == "provider_intelligence":
        prov_data = get_provider_intelligence(window=window, page=1, per_page=100, hospital_id=hospital_id_filter)
        columns = ["Provider Code", "Provider Name", "Specialty", "Claims", "Distinct Patients", "Avg Billed ($)", "High-Value Claims"]
        rows = [
            [
                p["provider_code"],
                p["full_name"],
                p["specialty"],
                p["claim_count"],
                p["distinct_patients"],
                p["avg_billed"],
                p["high_value_claims"],
            ]
            for p in prov_data["items"]
        ]
        summary_metrics = {"Providers Included": len(rows)}

    elif category in ("risk_assessment", "fraud_indicators"):
        q = RiskAssessment.query
        if allowed_cids is not None:
            q = q.filter(RiskAssessment.claim_id.in_(allowed_cids)) if allowed_cids else q.filter(False)
        if claim_id_filter:
            q = q.filter(RiskAssessment.claim_id == claim_id_filter)
        if risk_cat:
            q = q.filter(RiskAssessment.risk_category == risk_cat)
        assessments = q.order_by(RiskAssessment.id.desc()).limit(MAX_EXPORT_ROWS).all()
        if category == "risk_assessment":
            columns = ["Assessment ID", "Claim ID", "Risk Category", "Score", "Summary", "Assessed At"]
            rows = [
                [a.id, a.claim_id, a.risk_category, float(a.overall_score), a.explanation_summary, a.assessed_at.isoformat()]
                for a in assessments
            ]
            summary_metrics = {"Assessments Included": len(rows)}
        else:
            assessment_ids = [a.id for a in assessments]
            sigs = (
                DetectionSignal.query.filter(DetectionSignal.risk_assessment_id.in_(assessment_ids))
                .order_by(DetectionSignal.id.desc())
                .limit(MAX_EXPORT_ROWS)
                .all()
                if assessment_ids
                else []
            )
            columns = ["Signal ID", "Assessment ID", "Engine", "Code", "Name", "Severity", "Score", "Explanation"]
            rows = [
                [s.id, s.risk_assessment_id, s.engine_type, s.signal_code, s.signal_name, s.severity, float(s.score), s.explanation]
                for s in sigs
            ]
            summary_metrics = {"Detection Signals": len(rows)}

    elif category == "network_analysis":
        latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
        columns = ["Finding UID", "Pattern Type", "Risk Category", "Score", "Cluster ID", "Related Claims", "Explanation"]
        if latest_run:
            for gf in latest_run.findings:
                cids = _parse_json_safe(gf.related_claim_ids_json, [])
                if allowed_cids is not None and not (set(cids) & allowed_cids):
                    continue
                if risk_cat and gf.risk_category != risk_cat:
                    continue
                rows.append([gf.finding_uid, gf.pattern_type, gf.risk_category, float(gf.network_score), gf.cluster_id or "", str(cids), gf.explanation])
        summary_metrics = {"Network Findings": len(rows)}

    elif category == "document_intelligence":
        q = ClaimDocument.query.filter(ClaimDocument.is_deleted.is_(False))
        if allowed_cids is not None:
            q = q.filter(ClaimDocument.claim_id.in_(allowed_cids)) if allowed_cids else q.filter(False)
        if claim_id_filter:
            q = q.filter(ClaimDocument.claim_id == claim_id_filter)
        docs = q.order_by(ClaimDocument.id.desc()).limit(MAX_EXPORT_ROWS).all()
        inc_q = DocumentInconsistency.query
        if allowed_cids is not None:
            inc_q = inc_q.filter(DocumentInconsistency.claim_id.in_(allowed_cids)) if allowed_cids else inc_q.filter(False)
        incs = inc_q.all()
        columns = ["Document ID", "Claim ID", "Filename", "Type", "Status", "Pages"]
        rows = [
            [d.id, d.claim_id, d.original_filename, d.document_type, d.processing_status, d.page_count or 0]
            for d in docs
        ]
        summary_metrics = {"Documents": len(rows), "Cross-Document Inconsistencies": len(incs)}

    elif category == "executive_analytics":
        exec_data = get_executive_analytics(window=window, risk_category=risk_cat, hospital_id=hospital_id_filter)
        summary_metrics = exec_data["kpis"]
        columns = ["Metric", "Value"]
        rows = [[k, v] for k, v in exec_data["kpis"].items()]
        narrative_sections.append(
            ("Risk Category Breakdown", [f"{k}: {v}" for k, v in exec_data["risk_intelligence"]["category_breakdown"].items()])
        )
        narrative_sections.append(
            ("Detection Signals by Engine", [f"{k}: {v}" for k, v in exec_data["risk_intelligence"]["signals_by_engine"].items()])
        )

    elif category == "investigator_performance":
        investigators = User.query.filter_by(role="investigator").order_by(User.full_name.asc()).all()
        columns = ["Investigator ID", "Full Name", "Total Assigned", "Completed/Closed", "Findings Authored"]
        for inv_user in investigators:
            cases = Investigation.query.filter_by(assigned_investigator_id=inv_user.id).all()
            f_count = InvestigationFinding.query.filter_by(author_id=inv_user.id).count()
            rows.append(
                [
                    inv_user.id,
                    inv_user.full_name,
                    len(cases),
                    sum(1 for c in cases if c.status in ("completed", "closed")),
                    f_count,
                ]
            )
        summary_metrics = {"Investigators Evaluated": len(rows)}

    # Include AI Hypotheses separation notice if claim_id is specified
    if claim_id_filter:
        hyps = AIHypothesis.query.filter_by(claim_id=claim_id_filter).all()
        if hyps:
            narrative_sections.append(
                (
                    "AI-Generated Hypotheses & Recommendations (Unverified)",
                    [f"[{h.entry_type}] {h.content}" for h in hyps],
                )
            )

    return {
        "title": f"TruClaim — {CATEGORY_TITLES[category]}",
        "category": category,
        "generated_at": utc_now().isoformat(),
        "generated_by": user.full_name,
        "filters": flt,
        "sections": sections or [],
        "summary_metrics": summary_metrics,
        "narrative_sections": narrative_sections,
        "columns": columns,
        "rows": rows,
        "integrity_notice": REPORT_INTEGRITY_NOTICE,
    }


def generate_and_persist_report(
    user: User,
    *,
    category: str,
    output_format: str,
    filters: dict[str, Any] | None = None,
    sections: list[str] | None = None,
    template_id: int | None = None,
    reports_dir: Path | None = None,
) -> dict[str, Any]:
    fmt = (output_format or "pdf").strip().lower()
    if fmt not in REPORT_FORMATS:
        raise ReportingServiceError(f"Unsupported output_format '{output_format}'.", 400)

    report_data = build_report_data(user, category=category, filters=filters, sections=sections)
    report_uid = f"RPT-{uuid.uuid4().hex[:10].upper()}"

    try:
        if fmt == "csv":
            payload_bytes = export_report_csv(report_data)
        elif fmt == "xlsx":
            payload_bytes = export_report_xlsx(report_data)
        else:
            payload_bytes = export_report_pdf(report_data)
    except Exception as exc:
        failed = GeneratedReport(
            report_uid=report_uid,
            category=category,
            title=report_data["title"],
            output_format=fmt,
            status="failed",
            filters_json=json.dumps(filters or {}),
            sections_json=json.dumps(sections or []),
            row_count=0,
            error_message=str(exc),
            generated_by_id=user.id,
            template_id=template_id,
        )
        db.session.add(failed)
        db.session.commit()
        raise ReportingServiceError("Report export generation failed.", 500) from exc

    base_dir = (reports_dir or DEFAULT_REPORTS_DIR).resolve()
    user_dir = (base_dir / f"user_{user.id}").resolve()
    if not str(user_dir).startswith(str(base_dir)):
        raise ReportingServiceError("Unsafe report storage path.", 400)
    user_dir.mkdir(parents=True, exist_ok=True)

    safe_name = sanitize_download_filename(f"{category}_{report_uid}", fmt)
    target_path = (user_dir / safe_name).resolve()
    target_path.write_bytes(payload_bytes)
    sha256_hex = hashlib.sha256(payload_bytes).hexdigest()

    rec = GeneratedReport(
        report_uid=report_uid,
        category=category,
        title=report_data["title"],
        output_format=fmt,
        status="completed",
        filters_json=json.dumps(filters or {}),
        sections_json=json.dumps(sections or []),
        row_count=len(report_data["rows"]),
        file_path=str(target_path),
        file_size_bytes=len(payload_bytes),
        sha256_hash=sha256_hex,
        generated_by_id=user.id,
        template_id=template_id,
        expires_at=utc_now() + timedelta(days=RETENTION_DAYS),
    )
    db.session.add(rec)
    db.session.commit()

    record_audit_event(
        action="report.generated",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="generated_report",
        resource_id=str(rec.id),
        details={"report_uid": report_uid, "category": category, "format": fmt, "rows": rec.row_count},
    )

    return _serialize_generated_report(rec)


def _serialize_generated_report(rec: GeneratedReport) -> dict[str, Any]:
    author = db.session.get(User, rec.generated_by_id)
    return {
        "id": rec.id,
        "report_uid": rec.report_uid,
        "category": rec.category,
        "title": rec.title,
        "output_format": rec.output_format,
        "status": rec.status,
        "filters": _parse_json_safe(rec.filters_json, {}),
        "sections": _parse_json_safe(rec.sections_json, []),
        "row_count": rec.row_count,
        "file_size_bytes": rec.file_size_bytes,
        "sha256_hash": rec.sha256_hash,
        "error_message": rec.error_message,
        "generated_by_id": rec.generated_by_id,
        "generated_by_name": author.full_name if author else "Unknown",
        "expires_at": rec.expires_at.isoformat() if rec.expires_at else None,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }


def list_generated_reports(
    user: User, *, page: int = 1, per_page: int = 20
) -> dict[str, Any]:
    q = GeneratedReport.query
    if user.role != "admin":
        q = q.filter(GeneratedReport.generated_by_id == user.id)
    q = q.order_by(GeneratedReport.created_at.desc(), GeneratedReport.id.desc())
    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    return {
        "items": [_serialize_generated_report(r) for r in items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
    }


def get_report_file_for_download(user: User, report_id: int) -> tuple[Path, str, str]:
    rec = db.session.get(GeneratedReport, report_id)
    if rec is None:
        raise ReportingServiceError("Generated report not found.", 404)
    if user.role != "admin" and rec.generated_by_id != user.id:
        raise ReportingServiceError("You are not authorized to download this report.", 403)
    if not rec.file_path:
        raise ReportingServiceError("Report file is unavailable.", 404)
    path = Path(rec.file_path).resolve()
    if not path.exists() or not path.is_file():
        raise ReportingServiceError("Report file has expired or been removed.", 404)

    mime_map = {
        "pdf": "application/pdf",
        "csv": "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    record_audit_event(
        action="report.downloaded",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="generated_report",
        resource_id=str(rec.id),
        details={"report_uid": rec.report_uid, "format": rec.output_format},
    )
    return path, mime_map.get(rec.output_format, "application/octet-stream"), path.name


def _serialize_template(t: ReportTemplate) -> dict[str, Any]:
    return {
        "id": t.id,
        "template_uid": t.template_uid,
        "name": t.name,
        "category": t.category,
        "description": t.description,
        "filters": _parse_json_safe(t.filters_json, {}),
        "sections": _parse_json_safe(t.sections_json, []),
        "output_format": t.output_format,
        "created_by_id": t.created_by_id,
        "is_shared": t.is_shared,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


def list_templates(user: User) -> list[dict[str, Any]]:
    q = ReportTemplate.query.filter(
        (ReportTemplate.created_by_id == user.id) | (ReportTemplate.is_shared.is_(True))
    ).order_by(ReportTemplate.created_at.desc())
    items = q.all()
    if user.role != "admin":
        items = [t for t in items if t.category not in ADMIN_ONLY_CATEGORIES]
    return [_serialize_template(t) for t in items]


def create_template(
    user: User,
    *,
    name: str,
    category: str,
    output_format: str = "pdf",
    description: str | None = None,
    filters: dict[str, Any] | None = None,
    sections: list[str] | None = None,
    is_shared: bool = False,
) -> dict[str, Any]:
    _check_category_permission(user, category)
    if output_format not in REPORT_FORMATS:
        raise ReportingServiceError("Invalid output_format.", 400)
    if not name or not name.strip():
        raise ReportingServiceError("Template name is required.", 400)

    tpl = ReportTemplate(
        template_uid=f"TPL-{uuid.uuid4().hex[:10].upper()}",
        name=name.strip()[:160],
        category=category,
        description=description.strip() if description else None,
        filters_json=json.dumps(filters or {}),
        sections_json=json.dumps(sections or []),
        output_format=output_format,
        created_by_id=user.id,
        is_shared=bool(is_shared) if user.role == "admin" else False,
    )
    db.session.add(tpl)
    db.session.commit()
    return _serialize_template(tpl)


def duplicate_template(user: User, template_id: int) -> dict[str, Any]:
    src = db.session.get(ReportTemplate, template_id)
    if src is None:
        raise ReportingServiceError("Template not found.", 404)
    if src.created_by_id != user.id and not src.is_shared and user.role != "admin":
        raise ReportingServiceError("Not authorized to duplicate this template.", 403)
    _check_category_permission(user, src.category)
    return create_template(
        user,
        name=f"{src.name} (Copy)",
        category=src.category,
        output_format=src.output_format,
        description=src.description,
        filters=_parse_json_safe(src.filters_json, {}),
        sections=_parse_json_safe(src.sections_json, []),
        is_shared=False,
    )


def delete_template(user: User, template_id: int) -> dict[str, Any]:
    tpl = db.session.get(ReportTemplate, template_id)
    if tpl is None:
        raise ReportingServiceError("Template not found.", 404)
    if tpl.created_by_id != user.id and user.role != "admin":
        raise ReportingServiceError("Not authorized to delete this template.", 403)
    db.session.delete(tpl)
    db.session.commit()
    return {"deleted": True, "id": template_id}
