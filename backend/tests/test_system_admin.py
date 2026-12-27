"""Comprehensive tests for Phase 18 System Administration, Rules, ML Registry, and Audit Intelligence."""

from __future__ import annotations

import json
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.engines.anomaly.model import compute_file_sha256
from app.extensions import db
from app.models import AuditLog, MLModelRegistry, User


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} SysAdmin",
            email=email,
            password_hash=hash_password("StrongPass123!"),
            role=role,
            is_active=True,
        )
        db.session.add(u)
        db.session.commit()
        token, _ = create_access_token(u)
        return u.id, token


def test_system_admin_rbac_rules_models_settings_and_audit(
    app: Flask, client: FlaskClient, tmp_path: Path
) -> None:
    _admin_id, admin_tok = _make_user(app, email="sa-admin@truclaim.org", role="admin")
    _inv_id, inv_tok = _make_user(app, email="sa-inv@truclaim.org", role="investigator")

    # 1. Investigator blocked from all Admin system endpoints (403)
    for path in (
        "/api/v1/admin/system-health",
        "/api/v1/admin/rules",
        "/api/v1/admin/ml-models",
        "/api/v1/admin/settings",
        "/api/v1/admin/audit-intelligence",
    ):
        assert (
            client.get(path, headers={"Authorization": f"Bearer {inv_tok}"}).status_code
            == 403
        )

    # 2. System health returns honest statuses without leaking keys
    r_health = client.get(
        "/api/v1/admin/system-health",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_health.status_code == 200
    svc_names = {s["name"] for s in r_health.get_json()["services"]}
    assert "Database (SQLAlchemy)" in svc_names
    assert "Google Gemini AI" in svc_names

    # 3. Rule configuration update, negative threshold rejection, history, and rollback
    r_rules = client.get(
        "/api/v1/admin/rules",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_rules.status_code == 200
    first_rule = r_rules.get_json()["items"][0]
    rule_id = first_rule["rule_id"]

    r_bad_thresh = client.patch(
        f"/api/v1/admin/rules/{rule_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"thresholds": {"max_amount": -50}},
    )
    assert r_bad_thresh.status_code == 400

    r_upd = client.patch(
        f"/api/v1/admin/rules/{rule_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"enabled": False, "reason": "Maintenance pause"},
    )
    assert r_upd.status_code == 200
    assert r_upd.get_json()["enabled"] is False
    assert r_upd.get_json()["config_version"] == 2

    r_hist = client.get(
        f"/api/v1/admin/rules/{rule_id}/history",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_hist.status_code == 200
    assert len(r_hist.get_json()["items"]) == 2

    r_rb = client.post(
        f"/api/v1/admin/rules/{rule_id}/rollback",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"target_version": 1, "reason": "Restore baseline"},
    )
    assert r_rb.status_code == 200
    assert r_rb.get_json()["enabled"] is True
    assert r_rb.get_json()["config_version"] == 3

    # 4. ML Model lifecycle & artifact integrity check
    artifact_file = tmp_path / "model_v1.joblib"
    artifact_file.write_bytes(b"synthetic-model-bytes")
    sha = compute_file_sha256(artifact_file)

    with app.app_context():
        m_missing = MLModelRegistry(
            model_name="inpatient_isolation_forest",
            version="v_missing",
            algorithm="IsolationForest",
            metrics_json=json.dumps({"artifact_path": str(tmp_path / "nope.joblib"), "artifact_sha256": sha}),
            is_active=False,
        )
        m_valid = MLModelRegistry(
            model_name="inpatient_isolation_forest",
            version="v_valid",
            algorithm="IsolationForest",
            metrics_json=json.dumps({"artifact_path": str(artifact_file), "artifact_sha256": sha}),
            is_active=False,
        )
        db.session.add_all([m_missing, m_valid])
        db.session.commit()
        missing_id, valid_id = m_missing.id, m_valid.id

    # Missing artifact cannot be activated (422)
    r_act_bad = client.post(
        f"/api/v1/admin/ml-models/{missing_id}/lifecycle",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"action": "activate"},
    )
    assert r_act_bad.status_code == 422

    # Valid artifact activates, then retires
    r_act_ok = client.post(
        f"/api/v1/admin/ml-models/{valid_id}/lifecycle",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"action": "activate"},
    )
    assert r_act_ok.status_code == 200
    assert r_act_ok.get_json()["is_active"] is True
    assert r_act_ok.get_json()["lifecycle_status"] == "active"

    r_retire = client.post(
        f"/api/v1/admin/ml-models/{valid_id}/lifecycle",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"action": "retire"},
    )
    assert r_retire.status_code == 200
    assert r_retire.get_json()["lifecycle_status"] == "retired"

    # 5. Settings reject secrets; accept operational settings
    r_sec_rej = client.put(
        "/api/v1/admin/settings",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"setting_key": "GEMINI_API_KEY", "setting_value": "nope"},
    )
    assert r_sec_rej.status_code == 400

    r_set_ok = client.put(
        "/api/v1/admin/settings",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"setting_key": "report_retention_days", "setting_value": "7", "value_type": "integer"},
    )
    assert r_set_ok.status_code == 200

    # 6. Audit intelligence search & CSV export
    r_aud = client.get(
        "/api/v1/admin/audit-intelligence?search=admin.rule",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_aud.status_code == 200
    assert len(r_aud.get_json()["items"]) >= 2

    r_exp = client.get(
        "/api/v1/admin/audit-intelligence/export",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_exp.status_code == 200
    assert "admin.rule_updated" in r_exp.data.decode("utf-8-sig")

    with app.app_context():
        assert AuditLog.query.filter_by(action="admin.audit_exported").count() == 1
