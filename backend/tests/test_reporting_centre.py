"""Comprehensive tests for Phase 17 Reporting & Export Centre."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient
import openpyxl

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    AuditLog,
    Hospital,
    HospitalizationClaim,
    Investigation,
    Patient,
    User,
)
from app.services.reporting_exporters import sanitize_csv_cell, sanitize_download_filename


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} Reporter",
            email=email,
            password_hash=hash_password("StrongPass123!"),
            role=role,
            is_active=True,
        )
        db.session.add(u)
        db.session.commit()
        token, _ = create_access_token(u)
        return u.id, token


def _seed_claims(app: Flask, *, assigned_to_id: int) -> tuple[int, int]:
    with app.app_context():
        now = datetime.now(timezone.utc)
        p = Patient(external_patient_ref="SYN-RPT-1", age_band="45-54", gender="F", region="East")
        h = Hospital(
            hospital_code="HOSP-RPT-1",
            name="Mercy Inpatient — Zürich",
            facility_type="General",
            city="Boston",
            region="East",
        )
        db.session.add_all([p, h])
        db.session.flush()

        c1 = HospitalizationClaim(
            claim_number="CLM-RPT-1",
            patient_id=p.id,
            hospital_id=h.id,
            admission_date=now - timedelta(days=4),
            discharge_date=now - timedelta(days=1),
            length_of_stay_days=3,
            admission_type="emergency",
            primary_diagnosis_code="J18.9",
            total_billed_amount=Decimal("18500.00"),
            status="flagged",
            is_synthetic=True,
        )
        c2 = HospitalizationClaim(
            claim_number="CLM-RPT-2",
            patient_id=p.id,
            hospital_id=h.id,
            admission_date=now - timedelta(days=8),
            discharge_date=now - timedelta(days=6),
            length_of_stay_days=2,
            admission_type="elective",
            primary_diagnosis_code="=SUM(A1:A2)",  # Formula injection test value
            total_billed_amount=Decimal("9200.00"),
            status="submitted",
            is_synthetic=True,
        )
        db.session.add_all([c1, c2])
        db.session.flush()
        db.session.add(
            Investigation(
                claim_id=c1.id,
                assigned_investigator_id=assigned_to_id,
                status="open",
                priority="medium",
            )
        )
        db.session.commit()
        return c1.id, c2.id


def test_csv_formula_injection_and_filename_sanitization() -> None:
    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_csv_cell("+123") == "'+123"
    assert sanitize_csv_cell("-456") == "'-456"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("Normal Hospital") == "Normal Hospital"
    assert sanitize_download_filename("../../evil/path?name", "pdf") == "evil_path_name.pdf"


def test_reporting_centre_formats_rbac_templates_and_downloads(
    app: Flask, client: FlaskClient, monkeypatch, tmp_path: Path
) -> None:
    _admin_id, admin_tok = _make_user(app, email="rpt-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="rpt-inv1@truclaim.org", role="investigator")
    _c1_id, _c2_id = _seed_claims(app, assigned_to_id=inv1_id)

    import app.services.reporting_service as rpt_svc

    monkeypatch.setattr(rpt_svc, "DEFAULT_REPORTS_DIR", tmp_path)

    # 1. Investigator only sees authorized categories; blocked from executive_analytics
    r_cats_inv = client.get(
        "/api/v1/reports/categories",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_cats_inv.status_code == 200
    inv_cat_ids = {c["id"] for c in r_cats_inv.get_json()["categories"]}
    assert "executive_analytics" not in inv_cat_ids
    assert "claim_reports" in inv_cat_ids

    r_exec_forbid = client.post(
        "/api/v1/reports/generate",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"category": "executive_analytics", "output_format": "pdf"},
    )
    assert r_exec_forbid.status_code == 403

    # 2. Investigator claim_reports preview only includes assigned claim (1 row, not 2)
    r_prev_inv = client.post(
        "/api/v1/reports/preview",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"category": "claim_reports", "filters": {"range": "all"}},
    )
    assert r_prev_inv.status_code == 200
    assert len(r_prev_inv.get_json()["rows"]) == 1

    # 3. Admin generates PDF, CSV (Unicode), and XLSX
    r_pdf = client.post(
        "/api/v1/reports/generate",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"category": "claim_reports", "output_format": "pdf", "filters": {"range": "all"}},
    )
    assert r_pdf.status_code == 201
    pdf_id = r_pdf.get_json()["id"]

    r_csv = client.post(
        "/api/v1/reports/generate",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"category": "claim_reports", "output_format": "csv", "filters": {"range": "all"}},
    )
    assert r_csv.status_code == 201
    csv_id = r_csv.get_json()["id"]

    r_xlsx = client.post(
        "/api/v1/reports/generate",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"category": "executive_analytics", "output_format": "xlsx", "filters": {"range": "30d"}},
    )
    assert r_xlsx.status_code == 201
    xlsx_id = r_xlsx.get_json()["id"]

    # Investigator cannot download Admin's report (403)
    r_dl_forbid = client.get(
        f"/api/v1/reports/history/{pdf_id}/download",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_dl_forbid.status_code == 403

    # Admin downloads PDF, CSV, XLSX
    dl_pdf = client.get(
        f"/api/v1/reports/history/{pdf_id}/download",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert dl_pdf.status_code == 200
    assert dl_pdf.data.startswith(b"%PDF-")

    dl_csv = client.get(
        f"/api/v1/reports/history/{csv_id}/download",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert dl_csv.status_code == 200
    assert "Zürich" in dl_csv.data.decode("utf-8-sig")

    dl_xlsx = client.get(
        f"/api/v1/reports/history/{xlsx_id}/download",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert dl_xlsx.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(dl_xlsx.data))
    assert "Summary" in wb.sheetnames
    assert "Report_Data" in wb.sheetnames

    # 4. Templates: create, duplicate, re-run, delete
    r_tpl = client.post(
        "/api/v1/reports/templates",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={"name": "My Assigned Claims", "category": "claim_reports", "output_format": "csv"},
    )
    assert r_tpl.status_code == 201
    tpl_id = r_tpl.get_json()["id"]

    r_dup = client.post(
        f"/api/v1/reports/templates/{tpl_id}/duplicate",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_dup.status_code == 201

    r_run = client.post(
        f"/api/v1/reports/templates/{tpl_id}/run",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_run.status_code == 201

    r_del = client.delete(
        f"/api/v1/reports/templates/{tpl_id}",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_del.status_code == 200

    with app.app_context():
        assert AuditLog.query.filter_by(action="report.generated").count() == 4
        assert AuditLog.query.filter_by(action="report.downloaded").count() == 3
