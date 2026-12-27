"""Service layer for Phase 18 System Administration, Rules, ML Registry, and Audit Intelligence."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any

from sqlalchemy import func, or_, text

from app.engines.anomaly.model import compute_file_sha256
from app.engines.rules import default_rule_registry
from app.extensions import db
from app.models import (
    AuditLog,
    ClaimDocument,
    GeneratedReport,
    GraphAnalysisRun,
    HospitalizationClaim,
    MLModelRegistry,
    RuleConfiguration,
    RuleConfigurationHistory,
    SystemSetting,
    User,
)
from app.services.ai import GeminiProvider
from app.services.audit_service import record_audit_event
from app.services.reporting_exporters import sanitize_csv_cell

_FORBIDDEN_SETTING_SUBSTRINGS = ("SECRET", "API_KEY", "PASSWORD", "TOKEN", "PRIVATE_KEY")


class SystemAdminError(Exception):
    """Domain error for system administration operations."""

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


def _check_model_artifact_integrity(model: MLModelRegistry) -> dict[str, Any]:
    metrics = _parse_json_safe(model.metrics_json, {})
    raw_path = metrics.get("artifact_path")
    expected_sha = metrics.get("artifact_sha256")
    if not raw_path or not expected_sha:
        return {
            "integrity_status": "untracked",
            "artifact_exists": False,
            "sha256_match": False,
        }
    path = Path(raw_path)
    if not path.exists() or not path.is_file():
        return {
            "integrity_status": "missing",
            "artifact_exists": False,
            "sha256_match": False,
        }
    actual_sha = compute_file_sha256(path)
    match = actual_sha == expected_sha
    return {
        "integrity_status": "verified" if match else "corrupted",
        "artifact_exists": True,
        "sha256_match": match,
    }


def get_system_health_status() -> dict[str, Any]:
    """Perform real, non-fabricated health checks across all TruClaim subsystems."""
    services: list[dict[str, Any]] = []

    # 1. Database connectivity
    try:
        db.session.execute(text("SELECT 1"))
        services.append(
            {
                "name": "Database (SQLAlchemy)",
                "status": "Healthy",
                "verified": True,
                "detail": "SELECT 1 connectivity check succeeded.",
            }
        )
    except Exception as exc:
        services.append(
            {
                "name": "Database (SQLAlchemy)",
                "status": "Unavailable",
                "verified": True,
                "detail": f"Database check failed: {type(exc).__name__}",
            }
        )

    # 2. Gemini AI status (never exposes key)
    gem_status = GeminiProvider().configuration_status()
    services.append(
        {
            "name": "Google Gemini AI",
            "status": "Healthy" if gem_status["configured"] else "Not Configured",
            "verified": False,
            "detail": (
                f"Configured with model {gem_status['model']} (live API not probed during status poll)."
                if gem_status["configured"]
                else f"GEMINI_API_KEY not set in {gem_status['config_location']}."
            ),
        }
    )

    # 3. OCR / Document Intelligence
    try:
        import pymupdf  # noqa: F401
        from rapidocr_onnxruntime import RapidOCR  # noqa: F401

        failed_docs = ClaimDocument.query.filter_by(processing_status="failed").count()
        services.append(
            {
                "name": "OCR & Document Intelligence",
                "status": "Degraded" if failed_docs > 0 else "Healthy",
                "verified": True,
                "detail": f"PyMuPDF + RapidOCR available. Failed documents: {failed_docs}.",
            }
        )
    except ImportError:
        services.append(
            {
                "name": "OCR & Document Intelligence",
                "status": "Unavailable",
                "verified": True,
                "detail": "OCR dependencies are not installed.",
            }
        )

    # 4. ML & Anomaly Detection
    active_model = MLModelRegistry.query.filter_by(is_active=True).order_by(MLModelRegistry.id.desc()).first()
    if active_model is None:
        services.append(
            {
                "name": "ML & Anomaly Detection",
                "status": "Degraded",
                "verified": True,
                "detail": "Isolation Forest engine ready, but no active model is trained/activated yet.",
            }
        )
    else:
        integrity = _check_model_artifact_integrity(active_model)
        services.append(
            {
                "name": "ML & Anomaly Detection",
                "status": "Healthy" if integrity["integrity_status"] == "verified" else "Unavailable",
                "verified": True,
                "detail": f"Active model {active_model.model_name} ({active_model.version}): artifact {integrity['integrity_status']}.",
            }
        )

    # 5. Graph Analysis Engine
    try:
        import networkx  # noqa: F401

        latest_run = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
        services.append(
            {
                "name": "Graph Analysis Engine (NetworkX)",
                "status": "Healthy" if latest_run else "Degraded",
                "verified": True,
                "detail": (
                    f"Latest run {latest_run.run_key}: {latest_run.node_count} nodes, {latest_run.finding_count} findings."
                    if latest_run
                    else "NetworkX available; no graph analysis run persisted yet."
                ),
            }
        )
    except ImportError:
        services.append(
            {
                "name": "Graph Analysis Engine (NetworkX)",
                "status": "Unavailable",
                "verified": True,
                "detail": "NetworkX is not installed.",
            }
        )

    # 6. Dataset Ingestion & Quality
    total_claims = db.session.query(func.count(HospitalizationClaim.id)).scalar() or 0
    failed_reports = GeneratedReport.query.filter_by(status="failed").count()
    services.append(
        {
            "name": "Dataset & Ingestion Pipeline",
            "status": "Healthy" if total_claims > 0 else "Degraded",
            "verified": True,
            "detail": f"{total_claims} hospitalization claim(s) stored. Failed report exports: {failed_reports}.",
        }
    )

    warnings = []
    for doc in ClaimDocument.query.filter_by(processing_status="failed").order_by(ClaimDocument.id.desc()).limit(5).all():
        warnings.append(f"Document #{doc.id} ({doc.original_filename}) failed OCR/extraction.")
    for rpt in GeneratedReport.query.filter_by(status="failed").order_by(GeneratedReport.id.desc()).limit(5).all():
        warnings.append(f"Report {rpt.report_uid} failed: {rpt.error_message or 'Unknown error'}.")

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "services": services,
        "warnings": warnings,
    }


def list_managed_rules(
    *,
    category: str | None = None,
    severity: str | None = None,
    enabled: bool | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    overrides = {
        rc.rule_id: rc for rc in RuleConfiguration.query.all()
    }
    results: list[dict[str, Any]] = []
    q = (search or "").strip().lower()

    for rule in default_rule_registry.list_rules():
        ov = overrides.get(rule.rule_id)
        is_enabled = ov.enabled if ov is not None else rule.enabled
        thresholds = (
            _parse_json_safe(ov.thresholds_json, rule.thresholds)
            if ov is not None
            else dict(rule.thresholds)
        )
        cfg_version = ov.config_version if ov is not None else 1

        if category and rule.category != category:
            continue
        if severity and rule.severity != severity:
            continue
        if enabled is not None and is_enabled != enabled:
            continue
        if q and q not in rule.rule_id.lower() and q not in rule.name.lower() and q not in rule.description.lower():
            continue

        hist_count = RuleConfigurationHistory.query.filter_by(rule_id=rule.rule_id).count()
        results.append(
            {
                "rule_id": rule.rule_id,
                "name": rule.name,
                "description": rule.description,
                "category": rule.category,
                "severity": rule.severity,
                "version": rule.version,
                "enabled": is_enabled,
                "thresholds": thresholds,
                "config_version": cfg_version,
                "history_count": hist_count,
            }
        )
    return results


def update_rule_configuration(
    actor: User,
    rule_id: str,
    *,
    enabled: bool | None = None,
    thresholds: dict[str, Any] | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    base_rule = next(
        (r for r in default_rule_registry.list_rules() if r.rule_id == rule_id),
        None,
    )
    if base_rule is None:
        raise SystemAdminError(f"Detection rule '{rule_id}' not found.", 404)

    ov = RuleConfiguration.query.filter_by(rule_id=rule_id).first()
    if ov is None:
        ov = RuleConfiguration(
            rule_id=rule_id,
            enabled=base_rule.enabled,
            thresholds_json=json.dumps(base_rule.thresholds),
            config_version=1,
            updated_by_id=actor.id,
        )
        db.session.add(ov)
        db.session.flush()
        # Record baseline v1 before applying v2
        db.session.add(
            RuleConfigurationHistory(
                rule_id=rule_id,
                config_version=1,
                enabled=ov.enabled,
                thresholds_json=ov.thresholds_json,
                change_reason="Baseline rule configuration",
                changed_by_id=actor.id,
            )
        )

    current_thresholds = _parse_json_safe(ov.thresholds_json, dict(base_rule.thresholds))
    if thresholds is not None:
        if not isinstance(thresholds, dict):
            raise SystemAdminError("thresholds must be a JSON object.", 400)
        for k, v in thresholds.items():
            if isinstance(v, (int, float)) and v < 0:
                raise SystemAdminError(f"Threshold '{k}' cannot be negative.", 400)
            current_thresholds[k] = v

    if enabled is not None:
        ov.enabled = bool(enabled)
    ov.thresholds_json = json.dumps(current_thresholds)
    ov.config_version = ov.config_version + 1
    ov.updated_by_id = actor.id

    db.session.add(
        RuleConfigurationHistory(
            rule_id=rule_id,
            config_version=ov.config_version,
            enabled=ov.enabled,
            thresholds_json=ov.thresholds_json,
            change_reason=(reason or "Admin configuration update").strip(),
            changed_by_id=actor.id,
        )
    )
    db.session.commit()

    record_audit_event(
        action="admin.rule_updated",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="rule_configuration",
        resource_id=rule_id,
        details={
            "config_version": ov.config_version,
            "enabled": ov.enabled,
            "thresholds": current_thresholds,
            "reason": reason,
        },
    )
    return {
        "rule_id": rule_id,
        "enabled": ov.enabled,
        "thresholds": current_thresholds,
        "config_version": ov.config_version,
    }


def get_rule_history(rule_id: str) -> list[dict[str, Any]]:
    rows = (
        RuleConfigurationHistory.query.filter_by(rule_id=rule_id)
        .order_by(RuleConfigurationHistory.config_version.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "rule_id": r.rule_id,
            "config_version": r.config_version,
            "enabled": r.enabled,
            "thresholds": _parse_json_safe(r.thresholds_json, {}),
            "change_reason": r.change_reason,
            "changed_by_id": r.changed_by_id,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


def rollback_rule_configuration(
    actor: User,
    rule_id: str,
    *,
    target_version: int,
    reason: str | None = None,
) -> dict[str, Any]:
    target = RuleConfigurationHistory.query.filter_by(
        rule_id=rule_id, config_version=target_version
    ).first()
    if target is None:
        raise SystemAdminError(
            f"Rule '{rule_id}' history version {target_version} not found.", 404
        )
    ov = RuleConfiguration.query.filter_by(rule_id=rule_id).first()
    if ov is None:
        raise SystemAdminError(f"Rule '{rule_id}' has no active override.", 404)

    ov.enabled = target.enabled
    ov.thresholds_json = target.thresholds_json
    ov.config_version = ov.config_version + 1
    ov.updated_by_id = actor.id

    db.session.add(
        RuleConfigurationHistory(
            rule_id=rule_id,
            config_version=ov.config_version,
            enabled=ov.enabled,
            thresholds_json=ov.thresholds_json,
            change_reason=(reason or f"Rolled back to version {target_version}").strip(),
            changed_by_id=actor.id,
        )
    )
    db.session.commit()

    record_audit_event(
        action="admin.rule_rolled_back",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="rule_configuration",
        resource_id=rule_id,
        details={"target_version": target_version, "new_version": ov.config_version},
    )
    return {
        "rule_id": rule_id,
        "enabled": ov.enabled,
        "thresholds": _parse_json_safe(ov.thresholds_json, {}),
        "config_version": ov.config_version,
    }


def list_ml_models_admin() -> list[dict[str, Any]]:
    models = MLModelRegistry.query.order_by(
        MLModelRegistry.trained_at.desc(), MLModelRegistry.id.desc()
    ).all()
    items = []
    for m in models:
        integrity = _check_model_artifact_integrity(m)
        items.append(
            {
                "id": m.id,
                "model_name": m.model_name,
                "version": m.version,
                "algorithm": m.algorithm,
                "is_active": m.is_active,
                "lifecycle_status": m.lifecycle_status or ("active" if m.is_active else "inactive"),
                "metrics": _parse_json_safe(m.metrics_json, {}),
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
                **integrity,
            }
        )
    return items


def transition_ml_model_lifecycle(
    actor: User,
    model_id: int,
    *,
    action: str,
) -> dict[str, Any]:
    model = db.session.get(MLModelRegistry, model_id)
    if model is None:
        raise SystemAdminError("ML model record not found.", 404)
    if action not in ("activate", "deactivate", "retire", "verify"):
        raise SystemAdminError("Action must be activate, deactivate, retire, or verify.", 400)

    integrity = _check_model_artifact_integrity(model)
    if action == "verify":
        record_audit_event(
            action="admin.ml_model_verified",
            actor_id=actor.id,
            actor_role=actor.role,
            resource_type="ml_model",
            resource_id=str(model.id),
            details={"version": model.version, **integrity},
        )
        return {"id": model.id, "version": model.version, **integrity}

    if action == "activate":
        if integrity["integrity_status"] != "verified":
            raise SystemAdminError(
                f"Cannot activate unverified or missing model artifact (status={integrity['integrity_status']}).",
                422,
            )
        for other in MLModelRegistry.query.filter_by(model_name=model.model_name, is_active=True).all():
            other.is_active = False
            if other.lifecycle_status == "active":
                other.lifecycle_status = "inactive"
        model.is_active = True
        model.lifecycle_status = "active"
    elif action == "deactivate":
        model.is_active = False
        model.lifecycle_status = "inactive"
    else:
        model.is_active = False
        model.lifecycle_status = "retired"

    db.session.commit()
    record_audit_event(
        action=f"admin.ml_model_{action}d",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="ml_model",
        resource_id=str(model.id),
        details={"model_name": model.model_name, "version": model.version, "lifecycle_status": model.lifecycle_status},
    )
    return {
        "id": model.id,
        "model_name": model.model_name,
        "version": model.version,
        "is_active": model.is_active,
        "lifecycle_status": model.lifecycle_status,
        **integrity,
    }


def list_system_settings() -> list[dict[str, Any]]:
    rows = SystemSetting.query.order_by(SystemSetting.setting_key.asc()).all()
    return [
        {
            "id": r.id,
            "setting_key": r.setting_key,
            "setting_value": r.setting_value,
            "value_type": r.value_type,
            "description": r.description,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


def upsert_system_setting(
    actor: User,
    *,
    setting_key: str,
    setting_value: str,
    value_type: str = "string",
    description: str | None = None,
) -> dict[str, Any]:
    key = (setting_key or "").strip()
    if not key:
        raise SystemAdminError("setting_key is required.", 400)
    upper_key = key.upper()
    if any(bad in upper_key for bad in _FORBIDDEN_SETTING_SUBSTRINGS):
        raise SystemAdminError(
            "Secrets, API keys, passwords, and tokens cannot be stored in system_settings.",
            400,
        )

    rec = SystemSetting.query.filter_by(setting_key=key).first()
    if rec is None:
        rec = SystemSetting(
            setting_key=key,
            setting_value=str(setting_value),
            value_type=value_type,
            description=description,
            updated_by_id=actor.id,
        )
        db.session.add(rec)
    else:
        rec.setting_value = str(setting_value)
        rec.value_type = value_type
        if description is not None:
            rec.description = description
        rec.updated_by_id = actor.id

    db.session.commit()
    record_audit_event(
        action="admin.setting_updated",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="system_setting",
        resource_id=key,
        details={"value_type": value_type},
    )
    return {
        "id": rec.id,
        "setting_key": rec.setting_key,
        "setting_value": rec.setting_value,
        "value_type": rec.value_type,
        "description": rec.description,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def query_audit_logs(
    *,
    search: str | None = None,
    role: str | None = None,
    action: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    page: int = 1,
    per_page: int = 25,
) -> dict[str, Any]:
    q = AuditLog.query
    if role:
        q = q.filter(AuditLog.actor_role == role)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                AuditLog.action.ilike(like),
                AuditLog.resource_type.ilike(like),
                AuditLog.resource_id.ilike(like),
                AuditLog.details_json.ilike(like),
            )
        )
    if start_date:
        try:
            s_dt = datetime.fromisoformat(start_date.strip().replace("Z", "+00:00"))
            q = q.filter(AuditLog.created_at >= s_dt)
        except ValueError as exc:
            raise SystemAdminError("Invalid start_date.", 400) from exc
    if end_date:
        try:
            e_dt = datetime.fromisoformat(end_date.strip().replace("Z", "+00:00"))
            q = q.filter(AuditLog.created_at <= e_dt)
        except ValueError as exc:
            raise SystemAdminError("Invalid end_date.", 400) from exc

    total = q.count()
    items = (
        q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return {
        "items": [row.to_dict() for row in items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
    }


def export_audit_logs_csv(actor: User, *, search: str | None = None, role: str | None = None) -> bytes:
    data = query_audit_logs(search=search, role=role, page=1, per_page=2000)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Timestamp", "Actor ID", "Actor Role", "Action", "Resource Type", "Resource ID", "IP Address", "Details"])
    for item in data["items"]:
        writer.writerow(
            [
                item["id"],
                sanitize_csv_cell(item["created_at"]),
                item["actor_id"] or "",
                sanitize_csv_cell(item["actor_role"]),
                sanitize_csv_cell(item["action"]),
                sanitize_csv_cell(item["resource_type"]),
                sanitize_csv_cell(item["resource_id"]),
                sanitize_csv_cell(item["ip_address"]),
                sanitize_csv_cell(json.dumps(item["details"]) if item["details"] else ""),
            ]
        )
    record_audit_event(
        action="admin.audit_exported",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="audit_log",
        details={"exported_count": len(data["items"])},
    )
    return buf.getvalue().encode("utf-8-sig")
